"""README safety and repository-boundary regressions for the three generators, through their public functions and commands."""
import codecs
import contextlib
import importlib
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "plugins/md-viz/skills/md-viz/scripts"
sys.dont_write_bytecode = True
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
import tree_gen  # noqa: E402

START = "<!-- md-viz:start:demo -->"
END = "<!-- md-viz:end:demo -->"


def link_folder(alias, target):
    if os.name == "nt":
        # A directory junction needs no developer mode or symlink privilege.
        subprocess.run(["cmd", "/c", "mklink", "/J", str(alias), str(target)], check=True, capture_output=True)
    else:
        alias.symlink_to(target, target_is_directory=True)


class ReadmePreservationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.doc = self.root / "README.md"

    def command(self, tool, spec, out, *more):
        """The whole script as "python tool.py …" runs it, but in this process: (exit code or message, stderr)."""
        argv = [tool, "--spec", str(spec), "--out", str(out), "--readme", str(self.doc), *more]
        err = io.StringIO()
        with patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            try:
                runpy.run_path(str(SCRIPTS / f"{tool}.py"), run_name="__main__")
                code = 0
            except SystemExit as exc:
                code = exc.code
        return code, err.getvalue()

    def test_replace_preserves_surrounding_bytes_and_fenced_examples(self):
        for name in ("svg_chart", "gif_anim", "tree_gen"):
            prepare = importlib.import_module(name).prepare_readme_slot
            for nl, bom in (("\n", b""), ("\r\n", codecs.BOM_UTF8)):
                with self.subTest(script=name, newline=nl):
                    lines = ["# 설명", "````md", START, "```", END, "````", "~~~text",
                             START, "~~~", "[guide](guide.md)", START, "old", END, "footer"]
                    original = bom + nl.join(lines).encode()
                    self.doc.write_bytes(original)
                    for _ in range(2):
                        self.assertEqual(prepare(self.doc, "demo")("one\ntwo"), "replaced")
                        self.assertEqual(self.doc.read_bytes(), original.replace(b"old", f"one{nl}two".encode()))

    def test_append_ignores_fenced_markers_and_keeps_newlines(self):
        original = f"~~~md\r\n{START}\r\n{END}\r\n~~~\r\n".encode()
        self.doc.write_bytes(original)
        self.assertEqual(tree_gen.prepare_readme_slot(self.doc, "demo")("new"), "appended")
        expected = original + f"\r\n{START}\r\nnew\r\n{END}\r\n".encode()
        self.assertEqual(self.doc.read_bytes(), expected)
        self.assertEqual(tree_gen.prepare_readme_slot(self.doc, "demo")("new"), "replaced")
        self.assertEqual(self.doc.read_bytes(), expected)

    def test_malformed_or_nested_markers_never_remove_content(self):
        other = START.replace("demo", "other")
        close = END.replace("demo", "other")
        for markers, message in (
                ([START], "never closed"), ([END], "Unmatched"), ([END, START], "Unmatched"), ([START, close], "Unmatched"),
                ([START, END, START, END], "duplicate"), ([START, "[keep](guide.md)", START, END], "Nested"),
                ([START, other, close, END], "Nested"), (["```md", START, END], "never closes"),
                ([START, "<!-- md-viz:end:bad slot -->"], "Malformed")):
            with self.subTest(markers=markers):
                original = "\n".join(markers).encode()
                self.doc.write_bytes(original)
                with self.assertRaisesRegex(ValueError, message):
                    tree_gen.prepare_readme_slot(self.doc, "demo")("new")
                self.assertEqual(self.doc.read_bytes(), original)

    def test_failed_replace_and_competing_edits_leave_current_bytes_intact(self):
        self.doc.write_bytes(b"original")
        writer = tree_gen.prepare_readme_slot(self.doc, "demo")
        with patch.object(Path, "replace", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                writer("new")
        self.assertEqual(self.doc.read_bytes(), b"original")
        self.doc.write_bytes(b"concurrent edit")
        with self.assertRaisesRegex(ValueError, "changed since validation"):
            writer("new")
        self.assertEqual(self.doc.read_bytes(), b"concurrent edit")
        self.assertEqual(list(self.root.iterdir()), [self.doc])

    def test_invalid_slots_preserve_readme_and_previous_images(self):
        specs = {"svg_chart": {"title": "demo"}, "gif_anim": {"title": "demo", "tracks": [{"label": "a", "active": [0]}]}}
        for tool, ext, options in (("svg_chart", "svg", ["--type", "hero"]), ("gif_anim", "gif", [])):
            spec = self.root / f"{tool}.json"
            spec.write_text(json.dumps(specs[tool]), encoding="utf-8")
            out = self.root / f"art.{ext}"
            # The mark makes these files of md-viz, so that only the slot can be the reason to stop.
            images = [out, out.with_name(f"art-dark.{ext}")]
            images += [] if ext == "svg" else [image.with_suffix(".png") for image in images]
            for image in images:
                image.write_bytes(b"<!-- md-viz original -->")
            for source, flags in ((START, ["--slot", "demo"]), ("no slot", ["--slot", "demo", "--no-append"]),
                                  ("title", ["--slot", "../bad"]), ("title", [])):
                with self.subTest(tool=tool, flags=flags):
                    self.doc.write_bytes(source.encode())
                    code, err = self.command(tool, spec, out, *options, *flags)
                    self.assertRegex(str(code), r"(?i)\AError: .*slot")  # Python prints this text and returns 1.
                    self.assertEqual(err, "")
                    self.assertEqual(self.doc.read_bytes(), source.encode())
                    for image in images:
                        self.assertEqual(image.read_bytes(), b"<!-- md-viz original -->")
            # The same command with a good slot does replace the files. Otherwise the checks above would prove nothing.
            self.doc.write_bytes(b"title")
            self.assertEqual(self.command(tool, spec, out, *options, "--slot", "demo"), (0, ""))
            self.assertIn(START.encode(), self.doc.read_bytes())
            for image in images:
                self.assertNotEqual(image.read_bytes(), b"<!-- md-viz original -->")

    def test_tree_does_not_follow_external_directory_link(self):
        repo = self.root / "repo"
        sibling = self.root / "outside"
        repo.mkdir()
        sibling.mkdir()
        (repo / "included.txt").touch()
        (sibling / "excluded.txt").touch()
        alias = repo / "alias"
        link_folder(alias, sibling)
        self.assertTrue((alias / "excluded.txt").exists())
        with patch.object(tree_gen.core, "git", return_value=None):  # As in a folder without git.
            tree, count = tree_gen.render_tree_fence(repo)
        self.assertIn("included.txt", tree)
        self.assertNotIn("excluded.txt", tree)
        self.assertEqual(count, 3)  # The folder, the link itself as a plain name and the file.


if __name__ == "__main__":
    unittest.main()
