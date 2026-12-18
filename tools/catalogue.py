# GoldenNote - Validate submissions and build the static song catalogue.
# Copyright (C) 2026 GoldenNote contributors
# SPDX-License-Identifier: GPL-3.0-or-later
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import shutil
import unicodedata

INSPECT = Path(__file__).resolve().parents[1] / "build/inspect"
LIMIT = 1 << 20
PACK_SIZE = 128
PACK_LIMIT = 8 << 20
PATH = re.compile(r"songs/([a-z0-9])/\1[a-z0-9]*(?:-[a-z0-9]+)+\.txt")


def git(*args):
    return subprocess.check_output(["git", *args])


def submission(head):
    # Only inspect a blob from the proposed tree. Never check out PR code.
    if not re.fullmatch("[0-9a-f]{40}", head):
        raise ValueError("Expected a full PR commit SHA")
    if subprocess.call(["git", "merge-base", "--is-ancestor", "HEAD", head]):
        raise ValueError("Update this branch to include the latest main")
    changes = git("diff", "--raw", "-z", "--no-renames", "--no-abbrev", "HEAD", head).split(b"\0")
    if len(changes) != 3:
        raise ValueError("Automatic merging requires exactly one added chart")
    info, name, _ = changes
    _, mode, _, blob, status = info.split()
    path = name.decode()
    if status != b"A" or mode != b"100644" or not PATH.fullmatch(path):
        raise ValueError("Only new regular files in songs/a/artist-title.txt format qualify")
    if int(git("cat-file", "-s", blob)) > LIMIT:
        raise ValueError("Chart exceeds 1 MiB")
    return path, git("cat-file", "blob", blob)


def inspect(path, data):
    if not PATH.fullmatch(path) or len(path) > 128:
        raise ValueError("Expected songs/a/artist-title.txt (128 characters maximum)")
    if len(data) > LIMIT:
        raise ValueError("Chart exceeds 1 MiB")
    text = data.decode("utf-8-sig")
    if re.search(r"[\x00-\x09\x0b-\x1f\x7f-\x9f]", text):
        raise ValueError("Use LF newlines and no control characters")
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    if lines.count("E") != 1 or lines[-1] != "E":
        raise ValueError("End the chart with exactly one E")
    headers = set()
    for line in lines:
        if line.startswith("#"):
            key, _, value = line[1:].partition(":")
            key = key.strip().upper()
            if key in headers or key.startswith("ALLKARAOKE_"):
                raise ValueError("Repeated or unsupported header #" + key)
            headers.add(key)
            if key == "VIDEO" and not re.fullmatch(r"v=[a-zA-Z0-9_-]{11}", value.strip()):
                raise ValueError("Expected #VIDEO:v= followed by an 11-character YouTube ID")
        elif line.startswith("P") and line not in ("P1", "P2"):
            raise ValueError("Only P1 and P2 voice markers are supported")
    result = subprocess.run([INSPECT], input=data, capture_output=True, timeout=5)
    if result.returncode:
        raise ValueError(result.stderr[:300].decode(errors="replace").strip() or "Parser failed")
    artist, title, language, year, video, duet, fingerprint, version = (
        result.stdout.decode().rstrip("\n").split("\t"))
    return dict(id=Path(path).stem, artist=artist, title=title, language=language,
                year=int(year) or None, videoId=video, duet=duet == "1",
                fingerprint=fingerprint, fingerprintVersion=int(version),
                path=path, sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))


def sources(root):
    songs = root / "songs"
    if songs.is_symlink() or not songs.is_dir():
        raise ValueError("Expected a songs directory")
    for file in sorted(songs.rglob("*")):
        path = file.relative_to(root).as_posix()
        if file.is_symlink():
            raise ValueError(f"Symlink forbidden: {path}")
        if file.is_dir() or path == "songs/.gitkeep":
            continue
        if not file.is_file() or file.stat().st_size > LIMIT or file.stat().st_mode & 0o111:
            raise ValueError(f"Expected a regular non-executable chart up to 1 MiB: {path}")
        yield path, file.read_bytes()


def generate(files, output=None):
    songs = []
    seen = {}
    for path, data in files:
        try:
            song = inspect(path, data)
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
        identity = tuple(unicodedata.normalize("NFKC", song[key]).casefold()
                         for key in ("artist", "title"))
        for key in (song["id"], song["fingerprint"], (song["videoId"], *identity)):
            if key in seen:
                raise ValueError(f"{path}: duplicate of {seen[key]}")
            seen[key] = path
        songs.append(song)
        if output:
            target = output / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    songs.sort(key=lambda song: song["id"])
    digest = hashlib.sha256(json.dumps(songs, sort_keys=True).encode()).hexdigest()
    manifest = dict(schemaVersion=1, version=digest, totalSongs=len(songs), songs=songs)
    if output:
        # Initial installs can fetch consecutive groups in manifest order. The
        # individual byte counts and hashes also authenticate each slice of a pack.
        manifest["packSize"] = PACK_SIZE
        packs = output / "packs"
        packs.mkdir(exist_ok=True)
        for start in range(0, len(songs), PACK_SIZE):
            group = songs[start:start + PACK_SIZE]
            if sum(item["bytes"] for item in group) > PACK_LIMIT:
                continue
            with (packs / f"{start // PACK_SIZE}.bin").open("wb") as pack:
                for item in group:
                    pack.write((output / item["path"]).read_bytes())
        (output / "catalogue.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main():
    cli = argparse.ArgumentParser()
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--publish", action="store_true")
    mode.add_argument("--pr", metavar="SHA")
    args = cli.parse_args()
    files = sources(Path("."))
    if args.pr:
        from itertools import chain
        files = chain(files, [submission(args.pr)])
    if args.publish:
        with tempfile.TemporaryDirectory(dir=".") as tmp:
            manifest = generate(files, Path(tmp))
            if Path("dist").exists():
                shutil.rmtree("dist")
            Path(tmp).rename("dist")
    else:
        manifest = generate(files)
    print(f"Validated {manifest['totalSongs']} songs. Version {manifest['version']}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print("Validation failed:", ascii(str(error)), file=sys.stderr)
        sys.exit(1)
