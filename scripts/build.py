#!/usr/bin/env python3
"""Build the minimal tree-sitter vendor directory for rtok.

Runs rtok's `scripts/grammars.py fetch` in an rtok checkout, then copies only what rtok's
libs/treesitter-native build compiles (found with `cc -MM`), one license per upstream repo,
the pre-generated rtok_ts_table.c and a grammars.txt with module-relative paths. The result in
dist/ts-grammars-<date>.tar.gz unpacks straight into rtok's libs/treesitter-native/build/vendor; build rtok with
`-x :treesitter-native:fetchGrammars`.

Usage: build.py --rtok DIR [--out dist] [--history history.json] [--log history.log] [--force]
Writes KEY=VALUE lines (name, sha256, outcome, ...) to $GITHUB_OUTPUT when set, and a compact report to $GITHUB_STEP_SUMMARY.
"""
import argparse, datetime, glob, gzip, hashlib, io, json, os, re, shutil, subprocess, sys, tarfile
import urllib.error, urllib.request

NOW = datetime.datetime.now(datetime.timezone.utc)
LINES = []
# Artifacts are kept for 90 days (retention-days in ci/cue/build.cue). Unchanged content is uploaded again
# after this many days, which leaves a month of scheduled runs to get a new one up before the old one expires.
REFRESH_DAYS = 60

def log(msg):
    line = f"{datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')} {msg}"
    print(line, flush=True)
    LINES.append(line)

def deps(src_files, includes):
    """Every file the compiler reads for src_files (system headers excluded)."""
    out = subprocess.run(["cc", "-MM", "-w", *[f"-I{i}" for i in includes], *src_files],
                         capture_output=True, text=True, check=True).stdout
    found = set()
    for tok in split_make_deps(out):
        if not tok.endswith(":"):
            found.add(os.path.realpath(tok))
    return found

def split_make_deps(text):
    """Split cc -MM output into tokens, undoing make escaping (\\ space, \\#, \\: and $$)."""
    tokens = []
    for line in text.replace("\\\n", " ").splitlines():
        # Drop the target ("parser.o:"); a ':' inside a path is escaped as '\:'.
        line = re.sub(r"^(?:[^\s:\\]|\\.)*:", "", line, count=1)
        for tok in re.findall(r"(?:[^\s\\]|\\.)+", line):
            tok = tok.replace("$$", "$")
            tokens.append(re.sub(r"\\(.)", r"\1", tok))
    return tokens

LICENSE_NAMES = ("LICENSE", "LICENSE.md", "LICENSE.txt", "LICENCE", "COPYING", "COPYING.txt", "LICENSE-MIT")

def license_for(repo, commit):
    for name in LICENSE_NAMES:
        try:
            data = urllib.request.urlopen(f"https://raw.githubusercontent.com/{repo}/{commit}/{name}", timeout=60).read()
            return name, data
        except urllib.error.HTTPError as e:
            if e.code == 404:
                continue  # this name does not exist at the commit; try the next one
            raise  # 403/429/5xx: do not silently ship the tarball without the license
    return None, None

def license_dirs(repos):
    """Folder for each repository's license: its name, or owner-name when repositories share the name."""
    names = [repo.split("/")[1].lower() for repo in set(repos)]  # some file systems ignore case
    return {repo: repo.replace("/", "-") if names.count(repo.split("/")[1].lower()) > 1 else repo.split("/")[1]
            for repo in repos}

def check_out(out, protected):
    """Stop if deleting `out` or its staging directory would delete one of the protected directories."""
    for path in (out, out.rstrip("/") + "-stage"):
        real = os.path.realpath(path)
        for directory in map(os.path.realpath, protected):
            if os.path.commonpath([real, directory]) == real:
                sys.exit(f"error: --out {out}: {real} is deleted before writing and is or contains {directory}")

def read_grammars(path):
    """(name, source directory) of every line in the grammars.txt that rtok's fetch step writes."""
    rows = []
    with open(path) as f:
        for number, line in enumerate(f, 1):
            if not line.strip():
                continue
            fields = line.rstrip("\n").split("\t")
            if len(fields) != 2 or not all(fields):
                sys.exit(f"error: {path}:{number}: expected 'name<TAB>source directory', got {line.rstrip()!r}")
            rows.append(tuple(fields))
    return rows

def grammar_sources(name, src):
    """parser.c and scanner.c of a grammar, those that exist."""
    srcs = [p for p in (os.path.join(src, "parser.c"), os.path.join(src, "scanner.c")) if os.path.exists(p)]
    if not srcs:
        sys.exit(f"error: grammar {name}: neither parser.c nor scanner.c in {src}")
    return srcs

def pack(root, dest):
    """Deterministic tar.gz of root's contents (no wrapper dir): sorted, mtime 0, uid/gid 0, gzip without name/time."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.PAX_FORMAT) as tf:
        # os.walk, not glob: glob leaves out names that start with a dot.
        for path in sorted(os.path.join(d, name) for d, _, names in os.walk(root) for name in names):
            info = tarfile.TarInfo(os.path.relpath(path, root))
            info.size, info.mtime, info.mode = os.path.getsize(path), 0, 0o644
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            with open(path, "rb") as f:
                tf.addfile(info, f)
    with open(dest, "wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0, compresslevel=9) as gz:
        gz.write(buf.getvalue())
    return hashlib.sha256(open(dest, "rb").read()).hexdigest()

def artifact_age_days(entry, now):
    """Full days since the artifact of a history entry was uploaded."""
    uploaded = datetime.datetime.strptime(entry["date"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    return (now - uploaded).days

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rtok", required=True)
    ap.add_argument("--out", default="dist")
    ap.add_argument("--history", default="history.json")
    ap.add_argument("--log", default="history.log")
    ap.add_argument("--force", action="store_true", help="build even if identical to the last history entry")
    a = ap.parse_args()

    rtok = os.path.realpath(a.rtok)
    repository = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    check_out(a.out, [os.getcwd(), repository, rtok])
    mod = os.path.join(rtok, "libs", "treesitter-native")
    vendor = os.path.join(mod, "build", "vendor")
    pins_path = os.path.join(mod, "grammars.json")
    pins = json.load(open(pins_path))
    rtok_sha = subprocess.run(["git", "-C", rtok, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() or "unknown"
    pins_sha = hashlib.sha256(open(pins_path, "rb").read()).hexdigest()
    history = json.load(open(a.history)) if os.path.exists(a.history) else []
    prev = history[-1] if history else None
    prev_commits = {g["repo"]: g["commit"] for g in (prev or {}).get("fetched", [])}

    run_id = os.environ.get("GITHUB_RUN_ID", "local")
    header = f"=== run {run_id} {NOW.strftime('%Y-%m-%dT%H:%M:%SZ')} rtok {rtok_sha} grammars.json {pins_sha[:12]} ==="
    print(header, flush=True)
    log(f"rtok {rtok_sha}, grammars.json sha256 {pins_sha}, {len(pins['repos'])} repos pinned")

    log("running scripts/grammars.py fetch")
    subprocess.run([sys.executable, os.path.join(rtok, "scripts", "grammars.py"), "fetch"], cwd=rtok, check=True)

    fetched, new, unchanged = [], [], []
    for e in pins["repos"]:
        item = {"repo": e["repo"], "commit": e["commit"]}
        fetched.append(item)
        log(f"fetched {e['repo']} @ {e['commit']}")
        if prev_commits.get(e["repo"]) == e["commit"]:
            unchanged.append(item); log(f"unchanged {e['repo']} @ {e['commit'][:10]}")
        else:
            item = dict(item, previous=prev_commits.get(e["repo"]))
            new.append(item); log(f"new {e['repo']} @ {e['commit'][:10]} (was {(item['previous'] or 'none')[:10]})")

    # Collect exactly what CMake compiles: runtime lib.c and each grammar's parser.c/scanner.c.
    keep = set()
    rt = os.path.join(vendor, "tree-sitter", "lib")
    keep |= deps([os.path.join(rt, "src", "lib.c")], [os.path.join(rt, "include"), os.path.join(rt, "src")])
    keep |= {os.path.realpath(p) for p in glob.glob(os.path.join(rt, "include", "**", "*.h"), recursive=True)}  # cinterop api.h
    rows = []
    for name, src in read_grammars(os.path.join(vendor, "grammars.txt")):
        keep |= deps(grammar_sources(name, src), [src])
        keep |= {os.path.realpath(p) for p in glob.glob(os.path.join(src, "tree_sitter", "*.h"))}
        rows.append((name, os.path.relpath(src, vendor)))
    vendor_real = os.path.realpath(vendor)
    keep = {p for p in keep if p.startswith(vendor_real + os.sep)}  # drop SDK/toolchain files reported by cc

    out = a.out.rstrip("/") + "-stage"  # vendor layout, packed into a.out below
    shutil.rmtree(out, ignore_errors=True)
    shutil.rmtree(a.out, ignore_errors=True)
    for p in sorted(keep):
        dst = os.path.join(out, os.path.relpath(p, vendor_real))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(p, dst)
    shutil.copyfile(os.path.join(vendor, "rtok_ts_table.c"), os.path.join(out, "rtok_ts_table.c"))
    with open(os.path.join(out, "grammars.txt"), "w") as f:
        f.write("".join(f"{n}\tbuild/vendor/{d}\n" for n, d in rows))  # relative to libs/treesitter-native (CMake source dir)
    log(f"kept {len(keep)} source files for runtime + {len(rows)} grammars")

    missing = []
    dirs = license_dirs([e["repo"] for e in pins["repos"]])
    for e in pins["repos"]:
        d = dirs[e["repo"]]
        name, data = license_for(e["repo"], e["commit"])
        if data is None:
            missing.append(e["repo"]); log(f"WARNING no license file found for {e['repo']}")
            continue
        os.makedirs(os.path.join(out, d), exist_ok=True)
        open(os.path.join(out, d, name), "wb").write(data)
        log(f"license {e['repo']} -> {d}/{name}")

    date = NOW.strftime("%Y-%m-%d")
    name = f"ts-grammars-{date}"
    os.makedirs(a.out, exist_ok=True)
    tarball = os.path.join(a.out, f"{name}.tar.gz")
    sha = pack(out, tarball)
    open(tarball + ".sha256", "w").write(f"{sha}  {name}.tar.gz\n")
    size = os.path.getsize(tarball)
    shutil.rmtree(out)
    log(f"file {name}.tar.gz ({size} bytes, {len(rows)} grammars)")
    log(f"sha256 {sha}")
    log(f"artifact name {name}")

    duplicate = prev is not None and prev.get("sha256") == sha and not a.force
    if duplicate and artifact_age_days(prev, NOW) >= REFRESH_DAYS:
        duplicate = False
        log(f"same content as {prev['name']}, uploading again: it is {artifact_age_days(prev, NOW)} days old")
    outcome = "skipped as duplicate" if duplicate else "artifact uploaded"
    log(f"outcome: {outcome}")

    if not duplicate:
        history.append({"date": NOW.strftime("%Y-%m-%dT%H:%M:%SZ"), "run_id": run_id, "name": name, "sha256": sha,
                        "bytes": size, "rtok_commit": rtok_sha, "grammars_json_sha256": pins_sha,
                        "grammar_count": len(rows), "fetched": fetched, "new": new, "unchanged": unchanged})
        json.dump(history, open(a.history, "w"), indent=2); open(a.history, "a").write("\n")
    with open(a.log, "a") as f:
        f.write(header + "\n" + "\n".join(LINES) + "\n")

    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"name={name}\nsha256={sha}\noutcome={outcome}\nupload={'false' if duplicate else 'true'}\n")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        s = [f"## tree-sitter grammars {date}", "",
             f"rtok `{rtok_sha[:12]}` · {len(rows)} grammars · {len(fetched)} repos: {len(new)} new, {len(unchanged)} unchanged", ""]
        if new:
            s += ["| repo | commit | previous |", "|---|---|---|"]
            s += [f"| {g['repo']} | `{g['commit'][:10]}` | `{(g['previous'] or '-')[:10]}` |" for g in new] + [""]
        s += [f"- Artifact: `{name}` (`{name}.tar.gz` + `.sha256`)", f"- sha256: `{sha}`", f"- Outcome: **{outcome}**"]
        open(os.environ["GITHUB_STEP_SUMMARY"], "a").write("\n".join(s) + "\n")

if __name__ == "__main__":
    main()
