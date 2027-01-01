---
title: Architecture
tags:
  - tree-sitters
  - architecture
---

# Architecture

The GitHub Actions workflow [`build`](../.github/workflows/build.yml) runs one Python script,
[`scripts/build.py`](../scripts/build.py). The script drives rtok's own fetch script, prunes the
result and packs it.

```mermaid
flowchart TD
    Trigger["schedule or manual dispatch"] --> Checkout["checkout this repository"]
    Checkout --> Rtok["sparse checkout of pyrlyn/rtok main into rtok/"]
    Rtok --> Cli["install tree-sitter CLI<br/>(version from rtok/mise.toml)"]
    Cli --> Build["scripts/build.py --rtok rtok --out dist"]
    Build --> Fetch["rtok/scripts/grammars.py fetch<br/>fills rtok/libs/treesitter-native/build/vendor"]
    Fetch --> Prune["keep only compiled files (cc -MM),<br/>add licenses, table and grammars.txt"]
    Prune --> Pack["deterministic tar.gz + .sha256 in dist/"]
    Pack --> Same{"same sha256 as the last<br/>history.json entry, and<br/>that is under 60 days old?"}
    Same -->|"no, or force"| Upload["upload artifact,<br/>append history.json entry"]
    Same -->|yes| Skip["skip upload"]
    Upload --> Commit["commit history.json and history.log, push"]
    Skip --> Commit
```

## The workflow

- **Triggers.** A schedule with the cron expression `0 0 */3 * *` (00:00 UTC on days 1, 4, 7 and
  so on of each month), and manual dispatch with the boolean input `force`.
- **Permissions.** `contents: write`, needed to push the history commit.
- **Concurrency.** Group `build`, without cancelling a run in progress, so two runs never write
  the history at the same time.

Steps:

1. Check out this repository.
2. Sparse-checkout three files of `pyrlyn/rtok` at `main` into `rtok/`: `scripts/grammars.py`,
   `libs/treesitter-native/grammars.json` and `mise.toml`.
3. Read the `tree-sitter` version from `rtok/mise.toml` and download that release of the
   tree-sitter CLI for Linux x64 into `/usr/local/bin`.
4. Run `python3 scripts/build.py --rtok rtok --out dist`, with `--force` when the `force` input
   is set.
5. If the script set the output `upload` to `true`, upload `dist/*.tar.gz` and
   `dist/*.tar.gz.sha256` as an artifact named by the output `name`, with 90 days of retention.
6. Commit `history.json` and `history.log` as `github-actions[bot]` with the message
   `history: <name> (<outcome>)` and push to the checked-out branch.

Step 6 stages only those two files by name. Other files in the repository are neither changed
nor committed by the workflow.

## The build script

`scripts/build.py` works in this order:

1. **Read the pins.** Stops if `--out` is unsafe to delete (see [[Modules]]). Loads `libs/treesitter-native/grammars.json` from the rtok checkout,
   records the rtok commit and the SHA-256 of the pin file, and loads the last entry of
   `history.json`.
2. **Fetch.** Runs rtok's `scripts/grammars.py fetch` in the rtok checkout. That script downloads
   each pinned repository at its commit into `libs/treesitter-native/build/vendor`, regenerates
   `parser.c` with the tree-sitter CLI for grammars whose ABI is older than the runtime loads, and
   writes `rtok_ts_table.c` and `grammars.txt` there.
3. **Compare pins.** Sorts every pinned repository into `new` (commit differs from the last
   history entry) or `unchanged`.
4. **Select files.** Asks the C compiler (`cc -MM`) which files are read when compiling the
   runtime's `lib/src/lib.c` and each grammar's `parser.c` and `scanner.c`. It adds every header
   under the runtime's `lib/include` and each grammar's `src/tree_sitter/*.h`, then drops
   everything outside the vendor directory, which removes system and toolchain headers. A
   malformed line in `grammars.txt` or a grammar without `parser.c` and `scanner.c` stops the run
   with the line or the grammar in the message.
5. **Stage.** Copies the selected files into `<out>-stage` with the vendor layout, copies
   `rtok_ts_table.c`, and rewrites `grammars.txt` so that each source directory is relative to
   `libs/treesitter-native` (`build/vendor/...`).
6. **Licenses.** For each pinned repository, downloads the license file at the pinned commit
   from `raw.githubusercontent.com`, trying a fixed list of file names, and stores it in the
   repository's folder. Repositories with the same name under different owners get
   `<owner>-<name>` folders, so that no license overwrites another. A repository without one is logged with a `WARNING` and the run
   continues.
7. **Pack.** Writes `<out>/ts-grammars-<date>.tar.gz` and its `.sha256` file, then removes the
   staging directory. The tar is in PAX format with sorted paths, mtime 0, uid and gid 0, empty
   user and group names and mode 0644; the gzip stream has no file name and mtime 0.
8. **Decide.** If the SHA-256 equals the one in the last `history.json` entry, that entry is less
   than 60 days old and `--force` was not given, the outcome is `skipped as duplicate`; otherwise it
   is `artifact uploaded` and an entry is appended to `history.json`.
9. **Report.** Appends the run to `history.log` in both cases, writes `name`, `sha256`,
   `outcome` and `upload` to `$GITHUB_OUTPUT` and a short report to `$GITHUB_STEP_SUMMARY` when
   those variables are set.

## Design decisions

- **Deterministic archive.** Fixed metadata makes the SHA-256 depend on content only. That is
  what lets a run detect that nothing changed and skip the upload.
- **A fresh artifact at all times.** Artifacts are kept for 90 days. When the newest one is 60 days
  old (`REFRESH_DAYS` in the script), the next run uploads the same content again under a new name
  and date. With a run every three days that leaves about ten more attempts before the old one
  expires, so failed runs do not leave users without an archive. The limit must stay well below
  `retention-days` in `ci/cue/build.cue`.
- **Compiler-derived file list.** The set of files is not maintained by hand: it is whatever the
  compiler reads for the sources that rtok's build compiles.
- **Licenses ship with the sources.** The README gives the reason: MIT and similar licenses
  require the notice to accompany the source.
- **History in Git.** Artifacts expire, so the record of what was built, from which rtok commit
  and with which pins, is committed to this repository. See [[History Files]].

Function-level detail is in [[Modules]].
