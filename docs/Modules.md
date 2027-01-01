---
title: Modules
tags:
  - tree-sitters
  - module
---

# Modules

## scripts/build.py

Path: [`scripts/build.py`](../scripts/build.py). The whole build. It uses only the Python
standard library. It runs `cc`, `git` and rtok's `scripts/grammars.py`.

```text
build.py --rtok DIR [--out dist] [--history history.json] [--log history.log] [--force]
```

| Option | Default | Meaning |
| --- | --- | --- |
| `--rtok DIR` | required | Path to an rtok checkout that has `scripts/grammars.py` and `libs/treesitter-native/grammars.json`. |
| `--out` | `dist` | Output directory for the tarball and its `.sha256`. It is deleted and recreated. `<out>-stage` is used as a temporary directory. The script refuses a value for which either one is, or contains, the working directory, this repository or the rtok checkout. |
| `--history` | `history.json` | History file to read and append to. |
| `--log` | `history.log` | Log file to append to. |
| `--force` | off | Record and upload the result even when its SHA-256 equals a recent last history entry. |

| Function | Purpose |
| --- | --- |
| `log(msg)` | Prints a line with a UTC timestamp and keeps it for `history.log`. |
| `deps(src_files, includes)` | Runs `cc -MM -w` and returns the real paths of every file the compiler reads. |
| `license_for(repo, commit)` | Downloads the first license file that exists at the commit. Tried names: `LICENSE`, `LICENSE.md`, `LICENSE.txt`, `LICENCE`, `COPYING`, `COPYING.txt`, `LICENSE-MIT`. |
| `license_dirs(repos)` | Folder for each repository's license: its name, or `<owner>-<name>` when several share the name. |
| `check_out(out, protected)` | Stops when deleting the output or staging directory would delete a protected one. |
| `read_grammars(path)` | Reads `grammars.txt`, skips blank lines and stops at a malformed one. |
| `grammar_sources(name, src)` | Returns the grammar's `parser.c` and `scanner.c`; stops when it has neither. |
| `pack(root, dest)` | Writes the deterministic `tar.gz` of a directory's contents, dot-files included, and returns its SHA-256. |
| `artifact_age_days(entry, now)` | Full days since the artifact of a history entry was uploaded; from `REFRESH_DAYS` (60) on, `main()` uploads unchanged content again. |
| `main()` | The pipeline described in [[Architecture#The build script]]. |

The script takes the run ID from `GITHUB_RUN_ID` and uses `local` when it is not set.

## .github/workflows/build.yml

Path: [`.github/workflows/build.yml`](../.github/workflows/build.yml). It
schedules the build, provides the rtok checkout and the tree-sitter CLI, uploads the artifact and
commits the history. See [[Architecture#The workflow]].

The actions it uses, `actions/checkout` and `actions/upload-artifact`, are pinned by commit SHA.

## .github/workflows/tests.yml

Path: [`.github/workflows/tests.yml`](../.github/workflows/tests.yml). Runs the tests of
`scripts/build.py` on pull requests and `main`. See [[Build#Tests]].

## tests/test_build.py

Path: [`tests/test_build.py`](../tests/test_build.py). Unit tests of the dependency parsing and the
license download, with the network replaced by fakes.

## History files

`history.json` and `history.log` at the repository root are written by `scripts/build.py` and
committed by the workflow. Do not edit them by hand. Their format is in [[History Files]].

## Other files

| Path | Role |
| --- | --- |
| `brand/` | Logo files in SVG and PNG, described in [`brand/README.md`](../brand/README.md). The root README shows the logo. |
| `renovate.json` | Extends the shared Renovate preset `local>pyrlyn/.github:renovate-config`. |
| `.gitignore` | Ignores the build output `dist/`, the rtok checkout `rtok/` and `__pycache__/`. |
