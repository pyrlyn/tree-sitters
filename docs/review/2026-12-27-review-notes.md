---
title: Review notes (Dec 27)
tags:
  - tree-sitters
  - research
---

# Review notes (Dec 27)

Findings of the Dec 27 review of `scripts/build.py`. No bugs were found that need a code change.

## `--out` is deleted recursively

`main()` calls `shutil.rmtree(a.out)` and `shutil.rmtree(a.out + "-stage")` before writing. With
`--out .` or a path that holds other work, the whole directory is removed. The workflow always
passes `--out dist`, so this only matters by hand. Suggestion: refuse an output directory that is
the working directory, the repository or a parent of either, or delete only the files the script
writes.

Settled: the script refuses an output directory that is or contains the working directory, the
repository or the rtok checkout.

## The tarball skips dot-files

`pack()` lists files with `glob.glob(os.path.join(root, "**"), recursive=True)`, which leaves out
names that start with a dot. A kept source or header in a dot-directory would be missing from
the artifact without any message. Suggestion: walk the tree with `os.walk`.

Settled: `pack()` walks the tree with `os.walk`.

## A grammar without sources fails with a compiler message

A `grammars.txt` row whose directory has neither `parser.c` nor `scanner.c` calls `cc -MM` with
no input files, and the run stops with `CalledProcessError` from the compiler. Suggestion: report
the grammar by name and stop with a clear message.

Settled: the run stops with the name of the grammar.

## `grammars.txt` lines are split without a check

`name, src = line.rstrip("\n").split("\t")` raises `ValueError` on a blank or malformed line.
Suggestion: skip blank lines and name the line in the error otherwise.

Settled: blank lines are skipped and a malformed line is named.

## License folders are named by repository name only

`license_for` results are written to `<repo name>/<license file>`. Two pinned repositories with the
same name under different owners would overwrite each other's license (rtok's
`scripts/grammars.py` has the same collision for the vendor folders).

Settled here: such repositories get `<owner>-<name>` folders. The vendor folders are made by rtok.

## History files grow without bound

`history.log` gets a block and `history.json` an entry on every run (every three days), and both
are committed to `main`. That is fine for now; a size cap or a yearly rotation would keep the
repository small.

Settled: the growth is accepted, see [[History Files#Growth]].
