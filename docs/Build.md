---
title: Build
tags:
  - tree-sitters
  - guide
---

# Build

The repository has no build system and no linter configuration. The things to run are
[`scripts/build.py`](../scripts/build.py), normally through the `build` workflow, and its tests.

## Tests

[`tests/`](../tests) holds the unit tests of the build script. They need Python 3 and a C compiler
available as `cc`, use only the standard library and do not touch the network:

```sh
python3 -m unittest discover -s tests -v
```

The [`tests`](../.github/workflows/tests.yml) workflow runs them on pushes to `main` and once per
pull request, when it is opened or marked ready for review; it also checks that the workflow files
match `ci/cue`. Drafts and later pushes start nothing: comment `/ci` on the pull request to test
its last commit. The tests do not build the archive.

The SonarCloud workflow runs the same tests under `coverage` 7.10.6
([.coveragerc](../.coveragerc)) and passes the report to the scan. To see the same numbers locally:

```sh
python3 -m pip install coverage==7.10.6
python3 -m coverage run -m unittest discover -s tests
python3 -m coverage report --show-missing
```

## Running the workflow

The workflow runs on its schedule. To run it by hand:

```sh
gh workflow run build -R pyrlyn/tree-sitters
gh workflow run build -R pyrlyn/tree-sitters -f force=true
```

Without `force`, a run whose tarball matches the last entry in `history.json` uploads nothing while
that entry is less than 60 days old. With `force=true` it uploads the artifact and records a new
entry anyway. That is not needed to keep an artifact available: artifacts are kept for 90 days and
the schedule renews them in time. Use it when an artifact was deleted by hand.

Every run that completes the build step commits to the branch it runs on (`main` for the
schedule), also when it skips the upload, because `history.log` gets the run's log.

## Running locally

Requirements:

- Python 3. The script uses only the standard library.
- A C compiler available as `cc`, and `git`.
- Network access to GitHub, for the grammar sources and the license files.
- A checkout of [rtok](https://github.com/pyrlyn/rtok) with `scripts/grammars.py` and
  `libs/treesitter-native/grammars.json`.
- The `tree-sitter` CLI on the path. rtok's fetch step calls it to regenerate `parser.c` for a
  pinned grammar with an old ABI. The workflow installs the version pinned in rtok's `mise.toml`.

```sh
python3 scripts/build.py --rtok ../rtok --out dist --history /tmp/history.json --log /tmp/history.log
```

The result is `dist/ts-grammars-<date>.tar.gz` and `dist/ts-grammars-<date>.tar.gz.sha256`.

> [!warning]
> With the default `--history` and `--log` the script appends to the tracked `history.json` and
> `history.log` in the working directory. Those files record workflow runs only: pass other
> paths, as above, or discard the changes before committing.

> [!note]
> The script also writes into the rtok checkout: rtok's fetch step fills
> `libs/treesitter-native/build/vendor` there.

`dist/` is ignored by Git. The temporary `dist-stage/` is removed at the end of a successful run.

## Checking a result

```sh
(cd dist && shasum -a 256 -c ts-grammars-*.tar.gz.sha256)
```

To use the tarball in rtok, follow the [README](../README.md#use-in-rtok).

## Dependency updates

Renovate is configured by `renovate.json`, which extends the organization preset. The grammar
pins are not updated here: they live in rtok.
