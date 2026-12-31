---
title: Remaining work
tags:
  - tree-sitters
  - reference
---

# Remaining work

State as of 2026-12-31: the scheduled build works and is green. The result is a workflow artifact
that is kept for 90 days; there are no releases. The newest artifact is from 2026-12-22 and
expires on 2027-03-22.

## P2: planned scope

- [ ] **Keep an artifact available at all times.** Unchanged content is not uploaded again, so a
  quiet period can leave no artifact at all. Done when the build uploads again before the newest
  artifact expires, or publishes the archive as a release, and the README no longer asks for a
  manual run. Source: [README](../README.md#use-in-rtok), [[Architecture#The workflow]].
- [ ] **Decide how rtok uses the archive.** Inferred: rtok's own
  [tree-sitter notes](https://github.com/pyrlyn/rtok/blob/main/docs/tree-sitter.md) describe
  fetching every grammar itself. Done when rtok's build or CI uses the archive, or this
  repository is retired. Source: [[Overview]].
- [ ] **Run the tests in CI.** Done when pull requests run
  [`tests/test_build.py`](../tests/test_build.py) and [[Build]] no longer says that there is no
  test suite.

## P3: polish

- [ ] **Settle the review remarks on `scripts/build.py`.** They cover the recursive delete of
  `--out`, skipped dot-files, two unclear error messages, license folder names and the growing
  history. Done when each one is fixed with a test or declined.
  Source: [[2026-12-27-review-notes]].

## In progress

- [#15](https://github.com/pyrlyn/tree-sitters/pull/15): adds the Pyrlyn logo to the README,
  which already shows this repository's own logo; needs a choice.
- [#10](https://github.com/pyrlyn/tree-sitters/issues/10): Renovate dashboard with a pending mise
  update.
