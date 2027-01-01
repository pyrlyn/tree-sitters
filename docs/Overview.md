---
title: Overview
tags:
  - tree-sitters
  - overview
---

# Overview

`pyrlyn/tree-sitters` builds a small archive of tree-sitter sources for
[rtok](https://github.com/pyrlyn/rtok). The archive holds exactly the C files that rtok's
`libs/treesitter-native` module compiles: the tree-sitter runtime, the parser and scanner of each
pinned grammar, the headers they include, the upstream licenses, and the generated grammar table.

It exists so that an rtok build can unpack one verified tarball instead of fetching every grammar
repository. The repository holds no grammar sources itself: they are fetched during each run and
published as a GitHub Actions workflow artifact.

## What it produces

- A workflow artifact named `ts-grammars-<YYYY-MM-DD>` with two files:
  `ts-grammars-<YYYY-MM-DD>.tar.gz` and `ts-grammars-<YYYY-MM-DD>.tar.gz.sha256`.
- The tarball unpacks, without a top-level folder, into rtok's
  `libs/treesitter-native/build/vendor`. Its contents are listed in the
  [README](../README.md#artifact-contents).
- The tarball is deterministic: the same input files give the same bytes and the same SHA-256.
  A run whose tarball has the same SHA-256 as the last recorded one uploads nothing while that one
  is less than 60 days old.
- Artifacts are kept for 90 days and renewed after 60, so one is always available.

There are no GitHub releases and no packages: the workflow artifact is the only output, together
with the two history files committed to `main` (see [[History Files]]).

## Relation to rtok

The repository depends on rtok at build time and on nothing else in pyrlyn:

| Taken from rtok `main` | Used for |
| --- | --- |
| `libs/treesitter-native/grammars.json` | The list of pinned repositories and commits. |
| `scripts/grammars.py` | Fetching the pinned sources and generating `rtok_ts_table.c` and `grammars.txt`. |
| `mise.toml` | The version of the tree-sitter CLI to install. |

Which grammars are included is decided entirely by rtok's `grammars.json`. To add, remove or
bump a grammar, change it there; the next run here picks it up.

## Where to go next

- [[Architecture]] for the pipeline.
- [[Build]] to run it.
