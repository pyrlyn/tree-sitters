"""Tests of the decision to upload, skip or renew the artifact, with a small fake rtok checkout."""
import contextlib
import datetime
import importlib.util
import io
import json
import os
import re
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD_PY = os.path.join(HERE, "..", "scripts", "build.py")
SPEC = importlib.util.spec_from_file_location("build", BUILD_PY)
build = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(build)

FETCH = '''
import os
vendor = os.path.join("libs", "treesitter-native", "build", "vendor")
def write(path, text):
    path = os.path.join(vendor, path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
write("tree-sitter/lib/include/api.h", "int api;\\n")
write("tree-sitter/lib/src/lib.c", '#include "api.h"\\n')
write("tree-sitter-demo/src/parser.c", "int parser;\\n")
write("rtok_ts_table.c", "int table;\\n")
write("grammars.txt", "demo\\t" + os.path.abspath(os.path.join(vendor, "tree-sitter-demo", "src")) + "\\n")
'''


class RefreshTest(unittest.TestCase):
    START = datetime.datetime(2026, 12, 22, tzinfo=datetime.timezone.utc)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.history = os.path.join(self.dir, "history.json")
        module = os.path.join(self.dir, "rtok", "libs", "treesitter-native")
        os.makedirs(module)
        os.makedirs(os.path.join(self.dir, "rtok", "scripts"))
        with open(os.path.join(module, "grammars.json"), "w") as f:
            json.dump({"repos": [{"repo": "owner/tree-sitter-demo", "commit": "a" * 40}]}, f)
        with open(os.path.join(self.dir, "rtok", "scripts", "grammars.py"), "w") as f:
            f.write(FETCH)

    def run_build(self, day, *args):
        """Run the script `day` days after START and return its GITHUB_OUTPUT values."""
        output = os.path.join(self.dir, "output")
        open(output, "w").close()
        argv = ["build.py", "--rtok", os.path.join(self.dir, "rtok"), "--out", os.path.join(self.dir, "dist"),
                "--history", self.history, "--log", os.path.join(self.dir, "history.log"), *args]
        env = {"GITHUB_OUTPUT": output, "GITHUB_STEP_SUMMARY": ""}
        with mock.patch.object(build, "NOW", self.START + datetime.timedelta(days=day)), \
                mock.patch.object(build, "LINES", []), \
                mock.patch.object(build, "license_for", return_value=("LICENSE", b"MIT")), \
                mock.patch.object(build.sys, "argv", argv), mock.patch.dict(os.environ, env), \
                contextlib.redirect_stdout(io.StringIO()):
            build.main()
        with open(output) as f:
            return dict(line.rstrip("\n").split("=", 1) for line in f)

    def entries(self):
        with open(self.history) as f:
            return json.load(f)

    def test_unchanged_content_is_skipped_while_the_artifact_is_fresh(self):
        self.assertEqual(self.run_build(0)["upload"], "true")
        self.assertEqual(self.run_build(build.REFRESH_DAYS - 1)["upload"], "false")
        self.assertEqual(len(self.entries()), 1)

    def test_unchanged_content_is_uploaded_again_before_the_artifact_expires(self):
        first = self.run_build(0)
        second = self.run_build(build.REFRESH_DAYS)
        self.assertEqual(second["upload"], "true")
        self.assertEqual(second["outcome"], "artifact uploaded")
        self.assertEqual(second["sha256"], first["sha256"])
        self.assertNotEqual(second["name"], first["name"])
        self.assertEqual([e["name"] for e in self.entries()], [first["name"], second["name"]])
        # The renewed artifact is the new reference, so the next run skips again.
        self.assertEqual(self.run_build(build.REFRESH_DAYS + 3)["upload"], "false")

    def test_force_uploads_fresh_content(self):
        self.run_build(0)
        self.assertEqual(self.run_build(3, "--force")["upload"], "true")

    def test_an_artifact_never_expires_between_scheduled_runs(self):
        """Runs every three days for 200 days without a change leaves no day without an artifact."""
        with open(os.path.join(HERE, "..", "ci", "cue", "build.cue")) as f:
            retention = int(re.search(r'"retention-days":\s*(\d+)', f.read()).group(1))
        uploads = [day for day in range(0, 200, 3) if self.run_build(day)["upload"] == "true"]
        gaps = [b - a for a, b in zip(uploads, uploads[1:])]
        self.assertTrue(gaps)
        # At least a week for reruns when a scheduled run fails.
        self.assertLessEqual(max(gaps) + 7, retention)


if __name__ == "__main__":
    unittest.main()
