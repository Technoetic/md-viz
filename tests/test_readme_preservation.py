"""README safety and repository-boundary regressions for the three generators."""
import codecs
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
TREE = runpy.run_path(str(SCRIPTS / "tree_gen.py"))
START = "<!-- md-viz:start:demo -->"
END = "<!-- md-viz:end:demo -->"


class ReadmePreservationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.doc = self.root / "README.md"

    def test_replace_preserves_surrounding_bytes_and_fenced_examples(self):
        for name in ("svg_chart", "gif_anim", "tree_gen"):
            update = runpy.run_path(str(SCRIPTS / f"{name}.py"))["update_readme_slot"]
            for nl, bom in (("\n", b""), ("\r\n", codecs.BOM_UTF8)):
                with self.subTest(script=name, newline=nl):
                    lines = ["# 설명", "````md", START, "```", END, "````", "~~~text",
                             START, "~~~", "[guide](guide.md)", START, "old", END, "footer"]
                    original = bom + nl.join(lines).encode()
                    self.doc.write_bytes(original)
                    for _ in range(2):
                        self.assertEqual(update(self.doc, "demo", "one\ntwo"), "replaced")
                        self.assertEqual(self.doc.read_bytes(), original.replace(b"old", f"one{nl}two".encode()))

    def test_append_ignores_fenced_markers_and_keeps_newlines(self):
        original = f"~~~md\r\n{START}\r\n{END}\r\n~~~\r\n".encode()
        self.doc.write_bytes(original)
        update = TREE["update_readme_slot"]
        self.assertEqual(update(self.doc, "demo", "new"), "appended")
        expected = original + f"\r\n{START}\r\nnew\r\n{END}\r\n".encode()
        self.assertEqual(self.doc.read_bytes(), expected)
        self.assertEqual(update(self.doc, "demo", "new"), "replaced")
        self.assertEqual(self.doc.read_bytes(), expected)

    def test_malformed_or_nested_markers_never_remove_content(self):
        other = START.replace("demo", "other")
        close = END.replace("demo", "other")
        for markers in ([START], [END], [END, START], [START, close], [START, END, START, END],
                        [START, "[keep](guide.md)", START, END], [START, other, close, END],
                        ["```md", START, END], [START, "<!-- md-viz:end:bad slot -->"]):
            with self.subTest(markers=markers):
                original = "\n".join(markers).encode()
                self.doc.write_bytes(original)
                with self.assertRaises(ValueError):
                    TREE["update_readme_slot"](self.doc, "demo", "new")
                self.assertEqual(self.doc.read_bytes(), original)

    def test_failed_replace_and_competing_edits_leave_current_bytes_intact(self):
        self.doc.write_bytes(b"original")
        writer = TREE["prepare_readme_slot"](self.doc, "demo")
        with patch.object(Path, "replace", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                writer("new")
        self.assertEqual(self.doc.read_bytes(), b"original")
        self.doc.write_bytes(b"concurrent edit")
        with self.assertRaises(ValueError):
            writer("new")
        self.assertEqual(self.doc.read_bytes(), b"concurrent edit")
        self.assertEqual(list(self.root.iterdir()), [self.doc])

    def test_invalid_slots_preserve_readme_and_previous_images(self):
        spec = self.root / "spec.json"
        spec.write_text(json.dumps({"title": "demo"}), encoding="utf-8")
        for tool, ext, options in (("svg_chart", "svg", ["--type", "hero"]), ("gif_anim", "gif", [])):
            out = self.root / f"art.{ext}"
            images = [out] if ext == "svg" else [out, out.with_suffix(".png")]
            for image in images:
                image.write_bytes(b"original")
            for source, flags in ((START, ["--slot", "demo"]), ("no slot", ["--slot", "demo", "--no-append"]),
                                  ("title", ["--slot", "../bad"]), ("title", [])):
                with self.subTest(tool=tool, flags=flags):
                    self.doc.write_bytes(source.encode())
                    proc = subprocess.run(
                        [sys.executable, "-B", str(SCRIPTS / f"{tool}.py"), "--spec", str(spec),
                         "--out", str(out), "--readme", str(self.doc), *options, *flags],
                        cwd=self.root, capture_output=True,
                    )
                    self.assertNotEqual(proc.returncode, 0)
                    self.assertIn(b"slot", proc.stderr.lower())
                    self.assertEqual(self.doc.read_bytes(), source.encode())
                    for image in images:
                        self.assertEqual(image.read_bytes(), b"original")

    def test_tree_does_not_follow_external_directory_link(self):
        repo = self.root / "repo"
        sibling = self.root / "outside"
        repo.mkdir()
        sibling.mkdir()
        (repo / "included.txt").touch()
        (sibling / "excluded.txt").touch()
        alias = repo / "alias"
        if os.name == "nt":
            # A directory junction needs no developer mode or symlink privilege.
            subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                            "New-Item -ItemType Junction -Path alias -Target ../outside | Out-Null"],
                           cwd=repo, check=True)
            self.assertTrue(alias.is_dir())
        else:
            alias.symlink_to(sibling, target_is_directory=True)
        tree, count = TREE["render_tree_fence"](repo)
        self.assertIn("included.txt", tree)
        self.assertNotIn("excluded.txt", tree)
        self.assertEqual(count, 2)
