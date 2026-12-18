"""Regression tests for scripts/build.py."""
import importlib.util
import io
import os
import shutil
import tempfile
import unittest
import urllib.error
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD_PY = os.path.join(HERE, "..", "scripts", "build.py")
SPEC = importlib.util.spec_from_file_location("build", BUILD_PY)
build = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(build)


class DepsEscapingTest(unittest.TestCase):
    """cc -MM escapes make-special characters in dependency paths."""

    def setUp(self):
        self.dir = os.path.realpath(tempfile.mkdtemp())
        self.src = os.path.join(self.dir, "parser.c")
        self.headers = ["a b.h", "a#b.h", "a$b.h", "plain.h"]
        for h in self.headers:
            with open(os.path.join(self.dir, h), "w") as f:
                f.write("int x;\n")
        with open(self.src, "w") as f:
            f.write("".join(f'#include "{h}"\n' for h in self.headers))

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_escaped_paths_are_found(self):
        found = build.deps([self.src], [self.dir])
        for h in self.headers:
            self.assertIn(os.path.join(self.dir, h), found, f"missing dependency {h!r}")

    def test_no_bogus_fragments(self):
        found = build.deps([self.src], [self.dir])
        for p in found:
            self.assertTrue(os.path.exists(p), f"dependency does not exist: {p!r}")


def http_error(code):
    return urllib.error.HTTPError("https://example.invalid", code, "err", {}, io.BytesIO(b""))


class LicenseForTest(unittest.TestCase):
    def run_with(self, responses):
        calls = []

        def fake(url, timeout=None):
            calls.append(url)
            r = responses.pop(0)
            if isinstance(r, Exception):
                raise r
            return io.BytesIO(r)

        with mock.patch.object(build.urllib.request, "urlopen", side_effect=fake):
            result = build.license_for("owner/repo", "abc")
        return result, calls

    def test_first_existing_name_wins(self):
        (name, data), calls = self.run_with([http_error(404), b"MIT"])
        self.assertEqual((name, data), ("LICENSE.md", b"MIT"))
        self.assertEqual(len(calls), 2)

    def test_all_404_means_missing(self):
        (name, data), calls = self.run_with([http_error(404)] * len(build.LICENSE_NAMES))
        self.assertEqual((name, data), (None, None))

    def test_server_error_is_not_treated_as_missing(self):
        with self.assertRaises(urllib.error.HTTPError):
            self.run_with([http_error(503)])

    def test_rate_limit_is_not_treated_as_missing(self):
        with self.assertRaises(urllib.error.HTTPError):
            self.run_with([http_error(429)])

    def test_network_error_is_not_treated_as_missing(self):
        with self.assertRaises(urllib.error.URLError):
            self.run_with([urllib.error.URLError("timed out")])


if __name__ == "__main__":
    unittest.main()
