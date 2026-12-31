"""Tests of the guards in scripts/build.py: output directory, grammars.txt, licenses and archive contents."""
import contextlib
import importlib.util
import io
import os
import tarfile
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
REPOSITORY = os.path.dirname(HERE)
SPEC = importlib.util.spec_from_file_location("build", os.path.join(REPOSITORY, "scripts", "build.py"))
build = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(build)


class TempDirTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = os.path.realpath(tmp.name)

    def write(self, path, text=""):
        path = os.path.join(self.dir, path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
        return path


class OutputDirectoryTest(TempDirTest):
    def run_main(self, out, cwd):
        """Run the script up to its first read of the rtok checkout; nothing may be deleted before."""
        rtok = os.path.join(self.dir, "work", "rtok")
        os.makedirs(rtok, exist_ok=True)
        before = os.getcwd()
        os.chdir(cwd)
        try:
            with mock.patch.object(build.sys, "argv", ["build.py", "--rtok", rtok, "--out", out]), \
                    mock.patch.object(build.shutil, "rmtree") as rmtree, contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises((SystemExit, FileNotFoundError)) as caught:
                    build.main()
        finally:
            os.chdir(before)
        rmtree.assert_not_called()
        return caught.exception

    def test_dangerous_directories_are_refused(self):
        work = os.path.join(self.dir, "work")
        os.makedirs(os.path.join(work, "tree-stage"))
        os.symlink(work, os.path.join(self.dir, "link"))
        cases = [(".", work), ("", work), ("./", work), ("..", work), ("/", work), (work, work), (self.dir, work),
                 (os.path.join(self.dir, "link"), work),
                 (REPOSITORY, work), (os.path.dirname(REPOSITORY), work),
                 ("rtok", work), ("../tree", os.path.join(work, "tree-stage"))]
        for out, cwd in cases:
            with self.subTest(out=out, cwd=cwd):
                error = self.run_main(out, cwd)
                self.assertIsInstance(error, SystemExit)
                self.assertIn("--out", str(error))

    def test_ordinary_directories_are_accepted(self):
        work = os.path.join(self.dir, "work")
        os.makedirs(work)
        for out in ("dist", "../dist", os.path.join(self.dir, "work-dist"), os.path.join(REPOSITORY, "dist")):
            with self.subTest(out=out):
                # The empty rtok checkout has no grammars.json: the script got past the guard.
                self.assertIsInstance(self.run_main(out, work), FileNotFoundError)


class PackTest(TempDirTest):
    def test_dot_directories_and_files_are_packed(self):
        for path in ("root/b/parser.c", "root/.hidden/scanner.h", "root/b/.config.h"):
            self.write(path, path)
        dest = os.path.join(self.dir, "out.tar.gz")
        build.pack(os.path.join(self.dir, "root"), dest)
        with tarfile.open(dest) as tar:
            self.assertEqual(tar.getnames(), [".hidden/scanner.h", "b/.config.h", "b/parser.c"])


class GrammarsTest(TempDirTest):
    def test_blank_lines_are_skipped(self):
        path = self.write("grammars.txt", "a\t/src/a\n\nb\t/src/b\n")
        self.assertEqual(build.read_grammars(path), [("a", "/src/a"), ("b", "/src/b")])

    def test_malformed_line_is_named(self):
        for line in ("only-a-name", "a\tb\tc", "\t/src", "name\t"):
            with self.subTest(line=line), self.assertRaises(SystemExit) as caught:
                build.read_grammars(self.write("grammars.txt", f"a\t/src/a\n{line}\n"))
            self.assertIn("grammars.txt:2:", str(caught.exception))

    def test_grammar_without_sources_is_named(self):
        self.write("demo/src/README", "")
        with self.assertRaises(SystemExit) as caught:
            build.grammar_sources("demo", os.path.join(self.dir, "demo", "src"))
        self.assertIn("grammar demo", str(caught.exception))

    def test_existing_sources_are_returned(self):
        parser = self.write("demo/src/parser.c")
        self.assertEqual(build.grammar_sources("demo", os.path.dirname(parser)), [parser])


class LicenseDirsTest(unittest.TestCase):
    def test_unique_names_keep_the_vendor_layout(self):
        self.assertEqual(build.license_dirs(["a/tree-sitter-c", "b/tree-sitter-go"]),
                         {"a/tree-sitter-c": "tree-sitter-c", "b/tree-sitter-go": "tree-sitter-go"})

    def test_same_names_get_their_own_folder(self):
        dirs = build.license_dirs(["a/tree-sitter-c", "b/tree-sitter-c", "c/Tree-Sitter-C"])
        self.assertEqual(len({d.lower() for d in dirs.values()}), 3)

    def test_repository_pinned_twice_keeps_its_name(self):
        self.assertEqual(build.license_dirs(["a/x", "a/x"]), {"a/x": "x"})


if __name__ == "__main__":
    unittest.main()
