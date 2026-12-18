# GoldenNote songs

Community UltraStar charts for GoldenNote. Each chart references a YouTube video.
The initial collection comes from AllKaraoke charts in a Windows library.
Original creator and source fields are retained where available. The validator
checks scoring data and file structure. Playback and timing have not been manually
tested for every song. The fixture under tests/ is excluded from publication.

[Submit a song](CONTRIBUTING.md) · [Validation rules](CONTRIBUTING.md#chart-rules)

## Local build

Use Linux or WSL with Git, Make, Python 3.10+ and a C++20 compiler. From this directory run

```sh
make validate
make test
make catalogue
```

The last command rebuilds the generated directory `dist/`. Serve it locally with
`python3 -m http.server 8080 --bind 127.0.0.1 --directory dist` and open
[the catalogue](http://127.0.0.1:8080/catalogue.json).

## Feed contract

A successful build publishes `catalogue.json` and the validated files under `songs/`.
The JSON has `schemaVersion` 1, a deterministic content hash in `version`,
`totalSongs` and a `songs` array sorted by ID. Each entry contains

- `id` (the filename stem), `artist`, `title`, `language` (empty if absent),
  `year` (nullable), `videoId` and `duet`.
- `path` relative to the feed directory, `bytes` and `sha256` of the exact chart bytes.
- `fingerprint` and `fingerprintVersion` for matching online scoring charts.
  Lyrics can change without changing a fingerprint. Use SHA-256 for file updates.

For a first install, `packSize` groups consecutive songs in manifest order.
Each zero-based `packs/0.bin`, `packs/1.bin`, … concatenates those exact files.
Split at the listed byte counts and verify each SHA-256 before use. Groups over
8 MiB are omitted. Fetch individual files for those groups and small updates.

A client can skip unchanged versions, download changed hashes and identify removals by
missing IDs. Keep the last good catalogue until every update verifies. Only manage files
inside a dedicated community directory. Game support requires a build with community sync.

## GitHub setup for maintainers

1. Use a public repository with main as its default branch and squash merging enabled.
   The submission workflow fetches public pull refs without credentials.
2. Enable Actions and select **GitHub Actions** under **Settings → Pages**.
   Restrict the github-pages environment to main. Run **Publish catalogue** manually
   if the first push ran before Pages was enabled. Check the deployment URL followed
   by `catalogue.json`.
3. Open a test PR in draft. Confirm that **Song submission / validate** reads only
   the proposed chart and rejects an extra file. Close the test PR without merging.
4. To enable the bot, set the Actions repository variable `AUTO_MERGE_SONGS` to
   `true`. Enable this only where the repository rules permit the workflow token
   to squash eligible PRs. Required approvals still apply. Remove the variable to pause.
5. Try a real single-chart PR and check its hash in the deployed feed. If another PR
   lands first, update the branch with main to trigger fresh validation.

The read-only submission check runs on `pull_request`. A separate `workflow_run`
job looks up the open PR on GitHub and repeats validation using trusted main code.
It reads a single proposed Git blob without checking out the PR or using its artifacts.
A separate write job skips merging unless the switch is enabled, the PR is ready,
and the base and head still match. It dispatches publication explicitly because
token-driven pushes skip push workflows. Human pushes to main also publish.
If deployment fails, rerun **Publish catalogue** on main.

The eligibility check deliberately fails for maintenance changes. Review these
manually and run `make test catalogue` before merging. Avoid making the song-only
check a universal requirement for maintenance PRs.

## Parser provenance

The tools use GPL-3.0-or-later. See [LICENSE](LICENSE). The files under vendor/
are unchanged copies from GoldenNote commit `245ae331dec8babf4b346183d65d0bd19e550280`,
with src/ mapped to vendor/. The SHA-256 implementation retains its upstream notices.
The original game fixture tests/fixtures/charts/fingerprint_e1.txt is tests/example.txt.
Refresh the parser, fingerprint and SHA-256 files together when game compatibility
changes, then run the tests and verify the fingerprint version before publishing.
