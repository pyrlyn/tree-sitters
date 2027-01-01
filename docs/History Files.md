---
title: History Files
tags:
  - tree-sitters
  - reference
---

# History files

Two files at the repository root record what the build did. Both are written by
[`scripts/build.py`](../scripts/build.py) and committed by the workflow after every run.

## history.json

A JSON array, indented by two spaces, with one object per uploaded artifact, oldest first. A run
that is skipped as a duplicate adds nothing. Unchanged content that is uploaded again because the
last artifact is 60 days old gets its own entry with the same `sha256`.

| Field | Type | Meaning |
| --- | --- | --- |
| `date` | string | UTC time of the run, `YYYY-MM-DDTHH:MM:SSZ`. |
| `run_id` | string | GitHub Actions run ID, or `local` for a run outside Actions. |
| `name` | string | Artifact name, `ts-grammars-<YYYY-MM-DD>`. |
| `sha256` | string | SHA-256 of the tarball. |
| `bytes` | number | Size of the tarball. |
| `rtok_commit` | string | Commit of the rtok checkout the pins were read from. |
| `grammars_json_sha256` | string | SHA-256 of rtok's `grammars.json`. |
| `grammar_count` | number | Number of grammars in the tarball. |
| `fetched` | array | Every pinned repository: `{repo, commit}`. |
| `new` | array | Repositories whose commit differs from the previous entry: `{repo, commit, previous}`. `previous` is `null` when the repository was not in the previous entry. |
| `unchanged` | array | Repositories with the same commit as in the previous entry: `{repo, commit}`. |

The last entry is the reference for the next run: its `sha256` and `date` decide whether the new
tarball is skipped as a duplicate, and its `fetched` list is what `new` and `unchanged` are computed against.

`grammar_count` can be larger than the number of repositories in `fetched`, because one
repository can hold more than one grammar and the runtime repository holds none.

> [!note]
> The first entry in the file is named `tree-sitter-grammars-<date>`. The script now always
> writes `ts-grammars-<date>`.

## history.log

A plain-text log of every run, uploaded or skipped, appended in order. Each run starts with a
header line:

```text
=== run <run id> <UTC time> rtok <rtok commit> grammars.json <first 12 hex of its sha256> ===
```

It is followed by one line per event, each prefixed with a UTC timestamp:

| Line | Meaning |
| --- | --- |
| `rtok <commit>, grammars.json sha256 <sha>, <n> repos pinned` | Inputs of the run. |
| `running scripts/grammars.py fetch` | rtok's fetch step starts. |
| `fetched <repo> @ <commit>` | A pinned repository. |
| `new <repo> @ <commit> (was <previous>)` | Its commit differs from the last history entry. |
| `unchanged <repo> @ <commit>` | Its commit is the same as in the last history entry. |
| `kept <n> source files for runtime + <m> grammars` | Size of the selected file set. |
| `license <repo> -> <folder>/<file>` | License file stored. |
| `WARNING no license file found for <repo>` | No license file under any of the tried names. |
| `file <name>.tar.gz (<bytes> bytes, <m> grammars)` | The tarball. |
| `sha256 <sha>` | Its SHA-256. |
| `artifact name <name>` | The artifact name. |
| `same content as <name>, uploading again: it is <n> days old` | The content did not change, but the last artifact is close to its expiry. |
| `outcome: artifact uploaded` or `outcome: skipped as duplicate` | The decision. |

## Growth

The files have no size limit, on purpose. Up to 2026-12-31, 25 runs in 65 days made `history.log`
212 KB (14 KB compressed), and four uploads made `history.json` 33 KB. At a run every three days that is
about 1 MB of log a year, which Git stores compressed. A rotation would add code that rewrites the
record of past builds to save very little. Reconsider it when `history.log` passes 10 MB.

## Rules

- Do not edit either file by hand and do not reformat `history.json`: the workflow appends to
  them and commits them to `main` on every run.
- A pull request should not include changes to these files. A local run changes them unless
  other paths are passed; see [[Build#Running locally]].
