"""badge.py: the picture, the printed Markdown and what is refused."""
import contextlib
import io
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from urllib.parse import quote, unquote
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugins/md-viz/skills/md-viz/scripts"
GENERATOR = SCRIPTS / "badge.py"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPTS))
import badge  # noqa: E402


def run(*args):
    """The command line in this process: (exit code, standard output, standard error)."""
    out, err, code = io.StringIO(), io.StringIO(), 0
    with mock.patch.object(sys, "argv", ["badge.py", *map(str, args)]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            badge.main()
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


def contrast(first, second):
    """Contrast of WCAG 2, calculated here and not by the script."""
    def light(color):
        parts = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        return sum(k * (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for k, c in zip((0.2126, 0.7152, 0.0722), parts))
    low, high = sorted((light(first), light(second)))
    return (high + 0.05) / (low + 0.05)


class BadgeGeneratorTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.tmp = Path(self.temporary.name)

    def test_picture_has_the_given_text_and_colors(self):
        output = self.tmp / "assets" / "badge.svg"
        for color, ink in (("#152038", "#ffffff"), ("#F7DC61", "#000000")):
            with self.subTest(color=color):
                code, _, err = run("도구 & 예제", "<25>", output, "--color", color, "--label-bg", "#ffffff")
                self.assertEqual((code, err), (0, ""))
                svg = ET.parse(output).getroot()
                self.assertEqual(svg.tag, "{http://www.w3.org/2000/svg}svg")
                self.assertEqual(svg.get("height"), "28")
                self.assertEqual(svg.find("{*}title").text, "도구 & 예제 · <25>")
                left, right = svg.findall("{*}rect")
                self.assertEqual((left.get("fill"), right.get("fill")), ("#ffffff", color))
                self.assertEqual(int(right.get("x")), int(left.get("width")))
                self.assertEqual(int(left.get("width")) + int(right.get("width")), int(svg.get("width")))
                self.assertEqual(svg.get("viewBox"), f"0 0 {svg.get('width')} 28")
                label, value = svg.findall(".//{*}text")
                self.assertEqual((label.text, value.text), ("도구 & 예제", "<25>"))
                self.assertEqual((label.get("fill"), value.get("fill")), ("#000000", ink))
                for text, box in ((label, left), (value, right)):  # Centered, with room at both ends.
                    self.assertEqual(float(text.get("x")), float(box.get("x", 0)) + float(box.get("width")) / 2)
                    self.assertLessEqual(float(text.get("textLength")), float(box.get("width")) - 16)

    def test_text_stands_out_on_every_background(self):
        for color in ["#%02x%02x%02x" % (r, g, b) for r in range(0, 256, 51) for g in range(0, 256, 51) for b in range(0, 256, 51)] + ["#767676", "#777777"]:
            self.assertGreaterEqual(contrast(badge.ink_color(color), color), 4.5, color)
        for color in (badge.DEFAULT_COLOR, badge.DEFAULT_LABEL_BG):  # One file serves both themes.
            self.assertGreaterEqual(contrast(color, "#ffffff"), 3, color)
            self.assertGreaterEqual(contrast(color, "#0d1117"), 3, color)

    def test_korean_text_gets_more_room(self):
        # 11 px letters with 0.7 px between them: a Korean letter needs 11.7 px, a bold Latin capital about 9 px at most.
        self.assertGreaterEqual(badge.text_width("한국어"), 3 * 11.7)
        self.assertEqual(badge.text_width("한국어"), badge.text_width("abcdef"))
        self.assertEqual(badge.text_width("e\u0301e\u0301e\u0301"), badge.text_width("eee"))
        widths = [int(ET.fromstring(badge.badge_svg("a", text, "#0969da")).get("width")) for text in ("ab", "한국", "한국어")]
        self.assertEqual(widths, sorted(set(widths)))

    def test_printed_markdown_shows_the_file(self):
        output = self.tmp / "my (new) badge.svg"
        code, out, err = run("build [x]", "a\\b", output)
        self.assertEqual((code, err), (0, ""))
        found = re.fullmatch(r"!\[(.*)\]\(([^()\s]+)\)\n", out)
        self.assertTrue(found, out)
        self.assertEqual(found[1], r"build \[x\]: a\\b")
        self.assertEqual(Path(unquote(found[2])), output)
        self.assertTrue(output.is_file())

    def test_an_old_badge_keeps_its_name(self):
        (self.tmp / "Docs").mkdir()
        old = self.tmp / "Docs/License.svg"
        old.write_bytes(b"old")
        typed = self.tmp / "docs/license.svg"
        same = typed.exists()  # Linux tells upper and lower case apart.
        code, out, err = run("license", "MIT", typed)
        self.assertEqual((code, err), (0, ""))
        shown = old if same else typed
        self.assertEqual(out, f"![license: MIT]({quote(shown.as_posix(), safe='/:')})\n")
        self.assertEqual({p.relative_to(self.tmp).as_posix(): p.read_bytes() == b"old" for p in self.tmp.rglob("*.svg")},
                         {"Docs/License.svg": False} if same else {"Docs/License.svg": True, "docs/license.svg": False})
        with mock.patch.object(badge.core, "disk_path", lambda path: Path("Docs/License.svg") if path.name == "x.svg" else path), \
                mock.patch.object(badge.core, "publish"):  # Also seen where the disk tells the names apart.
            self.assertEqual(run("license", "MIT", self.tmp / "x.svg"), (0, "![license: MIT](Docs/License.svg)\n", ""))

    def test_wrong_colors_and_texts_are_refused(self):
        color, text = "Use a six-digit hex color such as #32C7A2.", "Use a non-empty, printable label on a single line."
        for name, args, message in (
            ("color injection", ["label", "val", "--color", '#ff0000" onload="alert(1)'], color),
            ("short hex", ["label", "val", "--color", "#f0a"], color),
            ("word", ["label", "val", "--color", "red"], color),
            ("line end after the color", ["label", "val", "--color", "#ff0000\n"], color),
            ("label background", ["label", "val", "--label-bg", "bad"], color),
            ("empty label", ["", "val"], text), ("empty value", ["label", ""], text), ("only spaces", ["   ", "val"], text),
            ("two lines", ["a\nb", "val"], text), ("tab", ["label", "a\tb"], text), ("bell", ["label", "a\x07"], text),
            ("null", ["a\0b", "val"], text), ("delete", ["label", "a\x7f"], text), ("text direction", ["label", "a\u202eb"], text),
            ("surrogate", ["label", "a\ud800"], text), ("no character", ["label", "a\uffff"], text),
        ):
            with self.subTest(name):
                out = self.tmp / "badge.svg"
                code, printed, err = run(args[0], args[1], out, *args[2:])
                self.assertEqual((code, printed), (2, ""))
                self.assertIn(message, err)
                self.assertFalse(out.exists())
        for args in (("ok", "val", '#ff0000" onload="alert(1)'), ("ok", "val", "#32C7A2", "not-hex"), ("a\nb", "val", "#32C7A2"), ("ok", 5, "#32C7A2")):
            with self.subTest(args), self.assertRaisesRegex(ValueError, "Use a "):
                badge.badge_svg(*args)

    def test_output_that_is_not_an_svg_file_is_refused(self):
        readme = self.tmp / "README.md"
        readme.write_bytes(b"# Mine\n")
        (self.tmp / "folder.svg").mkdir()
        for name in ("README.md", "badge", "badge.svg.md", "badge.png", "folder.svg"):
            with self.subTest(name):
                code, out, err = run("a", "b", self.tmp / name)
                self.assertEqual((code, out), (2, ""))
                self.assertIn("The output must be an .svg file, not ", err)
        self.assertEqual(sorted(p.name for p in self.tmp.iterdir()), ["README.md", "folder.svg"])
        self.assertEqual(readme.read_bytes(), b"# Mine\n")
        self.assertEqual(list((self.tmp / "folder.svg").iterdir()), [])

    def test_a_file_that_cannot_be_written_gives_one_line(self):
        def command(name):
            done = subprocess.run([sys.executable, str(GENERATOR), "a", "b", name], cwd=str(self.tmp), capture_output=True, timeout=60)
            return done.returncode, done.stdout, done.stderr.decode("utf-8", "replace").splitlines()
        (self.tmp / "f").write_bytes(b"mine")
        code, out, err = command("f/b.svg")
        self.assertEqual((code, out, len(err)), (1, b"", 1), err)
        self.assertTrue(err[0].startswith("Error: "), err)
        old = self.tmp / "b.svg"
        old.write_bytes(b"old")
        old.chmod(0o444)
        self.addCleanup(old.chmod, 0o644)
        if os.access(old, os.W_OK):
            self.skipTest("this user may write to every file")
        self.assertEqual(command("b.svg"), (1, b"", ["Error: b.svg is read-only. Allow writing or choose another file."]))
        self.assertEqual({p.name: p.read_bytes() for p in self.tmp.iterdir()}, {"f": b"mine", "b.svg": b"old"})

    def test_markup_in_a_text_stays_text(self):
        svg = badge.badge_svg("👨‍👩‍👧 가족", "<script>alert(1)</script>", "#00F5D4")
        root = ET.fromstring(svg)
        self.assertEqual({e.tag.split("}")[1] for e in root.iter()}, {"svg", "title", "rect", "g", "text"})
        self.assertEqual([t.text for t in root.findall(".//{*}text")], ["👨‍👩‍👧 가족", "<script>alert(1)</script>"])

    def test_real_command_line(self):
        done = subprocess.run([sys.executable, str(GENERATOR), "라이선스", "MIT", "docs/license.svg"], cwd=str(self.tmp),
                              env=dict(os.environ, PYTHONIOENCODING="cp1252"), capture_output=True, timeout=60)
        self.assertEqual((done.returncode, done.stderr), (0, b""))
        self.assertEqual(done.stdout.decode("utf-8").splitlines(), ["![라이선스: MIT](docs/license.svg)"])
        data = (self.tmp / "docs/license.svg").read_bytes()
        self.assertEqual(data.decode("utf-8"), badge.badge_svg("라이선스", "MIT", badge.DEFAULT_COLOR))
        self.assertNotIn(b"\r", data)


if __name__ == "__main__":
    unittest.main()
