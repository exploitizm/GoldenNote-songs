# GoldenNote - Catalogue and PR policy tests.
# Copyright (C) 2026 GoldenNote contributors
# SPDX-License-Identifier: GPL-3.0-or-later
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools import catalogue

CHART = Path(__file__).with_name("example.txt").read_bytes()
SONG = "songs/f/fixture-fingerprint-example-one.txt"
TOOL = Path(catalogue.__file__).resolve()


class Charts(unittest.TestCase):
    def test_fingerprint(self):
        song = catalogue.inspect(SONG, CHART)
        self.assertEqual(song["fingerprint"], "415022c2788a3a754368b1135bfcf994")
        self.assertEqual(song["sha256"], hashlib.sha256(CHART).hexdigest())
        self.assertFalse(song["duet"])

    def test_duet(self):
        data = CHART.replace(b": 0", b"P1\n: 0").replace(b"\nE", b"\nP2\n: 0 4 3 Test\nE")
        self.assertTrue(catalogue.inspect(SONG, data)["duet"])

    def test_reject_invalid(self):
        for old, new in [(b"One", b"\xff"), (b"One", b"\0"), (b"#TITLE", b"#OTHER"),
                         (b"#ARTIST", b"#OTHER"), (b"300", b"0"), (b"PKfpExampl1", b"short"),
                         (b": 4 4", b": 3 4"), (b": 4 4", b": 4 0"), (b"\nE", b""),
                         (b"\nE", b"\nE\nmore"), (b": 0", b"P3\n: 0"),
                         (b"#BPM", b"#BPM:299\n#BPM"), (b"#BPM", b"#ALLKARAOKE_ID:x\n#BPM")]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                catalogue.inspect(SONG, CHART.replace(old, new))

    def test_duplicates(self):
        for data in [CHART.replace(b"One", b"Two"), CHART.replace(b": 0 4 0", b": 0 4 1")]:
            with self.assertRaisesRegex(ValueError, "duplicate"):
                catalogue.generate([(SONG, CHART), ("songs/a/another-chart.txt", data)])

    def test_paths(self):
        for path in ["../example.txt", "songs/a/b-song.txt", "songs/f/F-Song.txt", "songs/a/a-x.sh"]:
            with self.assertRaises(ValueError):
                catalogue.inspect(path, CHART)


class Repository(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.song = self.root / SONG
        self.song.parent.mkdir(parents=True)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        (self.root / "songs/.gitkeep").touch()
        self.commit()

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root).decode().strip()

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def cli(self, *args, ok=True):
        proc = subprocess.run([sys.executable, TOOL, *args], cwd=self.root, capture_output=True)
        self.assertEqual(proc.returncode, 0 if ok else 1, proc.stderr)
        return proc.stderr

    def pr(self, ok=False):
        head = self.commit()
        self.git("checkout", "-q", "--detach", "HEAD^")
        return self.cli("--pr", head, ok=ok)

    def test_one_addition(self):
        self.song.write_bytes(CHART)
        self.pr(ok=True)
        self.assertFalse(self.song.exists())

    def test_extra_file(self):
        self.song.write_bytes(CHART)
        (self.root / "Makefile").write_text("bad")
        self.assertIn(b"exactly one", self.pr())

    def test_edit(self):
        self.song.write_bytes(CHART)
        self.commit()
        self.song.write_bytes(CHART.replace(b"One", b"Two"))
        self.assertIn(b"Only new", self.pr())

    def test_stale_base(self):
        self.song.write_bytes(CHART)
        head = self.commit()
        self.git("checkout", "-q", "--detach", "HEAD^")
        (self.root / "README.md").write_text("new main")
        self.commit()
        self.assertIn(b"latest main", self.cli("--pr", head, ok=False))

    def test_invalid_pr_chart(self):
        self.song.write_bytes(CHART.replace(b"300", b"-1"))
        self.assertIn(b"BPM", self.pr())

    def test_executable(self):
        self.song.write_bytes(CHART)
        self.song.chmod(0o755)
        self.assertIn(b"Only new", self.pr())

    def test_symlink(self):
        self.song.symlink_to("elsewhere")
        self.assertIn(b"Only new", self.pr())

    def test_size(self):
        self.song.write_bytes(b"x" * (catalogue.LIMIT + 1))
        self.assertIn(b"1 MiB", self.pr())

    def test_packs_follow_manifest_order(self):
        other = CHART.replace(b"PKfpExampl1", b"PKfpExampl2")
        manifest = catalogue.generate([(SONG, CHART), ("songs/a/a-song.txt", other)], self.root)
        self.assertEqual(manifest["packSize"], 128)
        self.assertEqual((self.root / "packs/0.bin").read_bytes(), other + CHART)

    def test_publish(self):
        self.song.write_bytes(CHART)
        self.cli("--publish")
        manifest = self.root / "dist/catalogue.json"
        original = manifest.read_bytes()
        self.assertEqual(json.loads(original)["totalSongs"], 1)
        self.assertEqual((self.root / "dist" / SONG).read_bytes(), CHART)
        self.cli("--publish")
        self.assertEqual(manifest.read_bytes(), original)
        self.song.write_bytes(CHART.replace(b"One", b"Two"))
        self.cli("--publish")
        updated = manifest.read_bytes()
        self.assertNotEqual(json.loads(updated)["version"], json.loads(original)["version"])
        self.assertEqual(json.loads(updated)["songs"][0]["id"], Path(SONG).stem)
        self.song.write_bytes(b"bad")
        self.cli("--publish", ok=False)
        self.assertEqual(manifest.read_bytes(), updated)
        self.song.unlink()
        self.cli("--publish")
        self.assertEqual(json.loads(manifest.read_bytes())["totalSongs"], 0)
        self.assertFalse((self.root / "dist" / SONG).exists())
