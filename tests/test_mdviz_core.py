"""The shared module: Markdown lines, README slots, text size, numbers, links and files."""
import io
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "plugins/md-viz/skills/md-viz/scripts"
sys.dont_write_bytecode = True
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
import mdviz_core as core  # noqa: E402

try:
    from markdown_it import MarkdownIt
except ImportError:  # Only a second opinion. Nothing is installed for the tests.
    MarkdownIt = None

LETTERS = {"text": "t", "blank": ".", "code": "c", "raw": "r", "html": "h"}


def kinds(text):
    """One letter for each line, in capitals inside a list or quotation."""
    lines, still_open = core.scan_markdown(core.markdown_lines(text))
    return "".join(LETTERS[line.kind].upper() if line.nested else LETTERS[line.kind] for line in lines), still_open


class FolderCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def link(self, alias, target):
        """A link to a folder. Windows gets a junction, which needs no special right."""
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(alias), str(target)], check=True, capture_output=True)
        else:
            alias.symlink_to(target, target_is_directory=True)


class ScanMarkdown(unittest.TestCase):
    # t text, . blank, c code, r comment or <pre>, h HTML. Capitals: inside a list or quotation.
    CASES = {
        "plain text": ("a\nb\n\nc", "tt.t"),
        "empty": ("", ""),
        "backtick fence": ("a\n```sh\nb\n\n# c\n```\nd", "tccccct"),
        "tilde fence": ("~~~\n```\n~~~\nb", "ccct"),
        "a longer fence holds a shorter one": ("````md\n```\na\n```\n````\nb", "ccccct"),
        "a shorter mark does not close": ("````\na\n```\nb\n````\nc", "ccccct"),
        "a closing mark has no words": ("```\na\n``` b\n```\nc", "cccct"),
        "a tilde does not close backticks": ("```\n~~~\n```\nb", "ccct"),
        "backticks in the words are no fence": ("``` a`b\nc", "tt"),
        "tildes in the words are a fence": ("~~~ a~b\nc\n~~~\nd", "ccct"),
        "three spaces before a fence": ("   ```\na\n   ```\nb", "ccct"),
        "four spaces are no fence": ("a\n\n    ```\nb", "t.ct"),
        "a fence that is closed too far to the right": ("```\na\n    ```\nb", "cccc"),
        "a fence interrupts a paragraph": ("a\n```\nb\n```", "tccc"),
        "indented code": ("    a\n\n    b\nc", "c.ct"),
        "no indented code inside a paragraph": ("a\n    b", "tt"),
        "indented code after a heading": ("# a\n    b", "tc"),
        "a tab is indented code": ("\ta\n\n  \tb\n", "c.c"),
        "list": ("- a\n- b\n\n  c\n\nd", "TT.T.t"),
        "list with a fence": ("- ```\n  a\n  ```\nb", "CCCt"),
        "list with a fence that the list ends": ("- ```\n  a\nb", "CCt"),
        "ordered list with a fence": ("1. a\n\n   ```\n   b\n   ```\n2. c", "T.CCCT"),
        "ordered list with a small indentation": ("1. a\n\n  ```\n  b\n  ```", "T.ccc"),
        "indented code in a list": ("- a\n\n      b\n", "T.C"),
        "code right after a bullet": ("-     a\n  b", "CT"),
        "bullet with a tab": ("-\ta\n\n\tb\n", "T.T"),
        "list in a list": ("- a\n  - ```\n    b\n    ```\n- c", "TCCCT"),
        "item without text": ("-\n  a\n", ".T"),
        "item without text and a blank line": ("-\n\n  a\n", "..t"),
        "a number interrupts a paragraph only as 1": ("a\n2. b\n1. c", "ttT"),
        "a bold word is no item": ("*a*\n**b**\n-c", "ttt"),
        "quotation": ("> a\n> b\n\nc", "TT.t"),
        "quotation with a fence": ("> ```\n> a\n> ```\nb", "CCCt"),
        "a quotation ends its fence": ("> ```\n> a\nb\n```\nc", "CCtcc"),
        "quotation in a list": ("- > ```\n  > a\n  > ```\n- b", "CCCT"),
        "list in a quotation": ("> - ```\n>   a\n>   ```\n> b", "CCCT"),
        "lazy line of a quotation": ("> a\nb\n\nc", "TT.t"),
        "lazy line of a list": ("- a\nb\n\nc", "TT.t"),
        "no lazy line after code": ("> ```\nb", "Ct"),
        "heading after a quotation": ("> a\n# b", "Tt"),
        "rule after a list": ("- a\n---\nb", "Ttt"),
        "rule that looks like a list": ("* * *\na\n- - -\nb", "tttt"),
        "setext headings": ("a\n===\n    b\n\nc\n---\n    d", "ttc.ttc"),
        "setext heading after two lines": ("a\nb\n--\n```\n```", "tttcc"),
        "comment in one line": ("<!-- a -->\nb", "rt"),
        "comment over several lines": ("<!-- a\n\n```\n-->\nb", "rrrrt"),
        "comment that ends in the middle": ("<!-- a\nb --> c\nd", "rrt"),
        "comment without content": ("<!-->\na\n\n<!--->\nb", "rt.rt"),
        "pre": ("<pre>\n\n```\n</pre>\nb", "rrrrt"),
        "script and style": ("<script>\n\na</script>\n<style>\n\n</style>\nb", "rrrrrrt"),
        "details": ("<details>\n<summary>a</summary>\n\n```\nb\n```\n\n</details>\nc", "hh.ccc.hh"),
        "a fence inside HTML without a blank line": ("<div>\n```\nb\n```\n\n```\nc\n```", "hhhh.ccc"),
        "a tag of its own": ("<picture>\n<img src=\"a\">\n</picture>\n\n<b>a</b> c", "hhh.t"),
        "an unknown tag does not interrupt a paragraph": ("a\n<picture>\nb\n<div>\nc", "ttthh"),
        "HTML in a list": ("- <div>\n  a\n\n  b\nc", "HH.TT"),
        # The next ones were compared with the pages of GitHub.
        "footnote": ("[^1]: a\n\n    b\n\n        c\n\nd", "T.T.C.t"),
        "footnote with a list and a fence": ("[^1]:\n\n    - a\n\n      b\n\n    ```\n    c\n    ```\nd", "..T.T.CCCt"),
        "footnote right after a paragraph": ("a\n[^1]: b\nc\n    d\n\n   e\n\n    f", "tTTT.t.c"),
        "footnotes in a row": ("[^1]: a\n[^b]:c\n\n    d", "TT.T"),
        "footnote with more spaces": ("[^1]:     a\n\n       b\n\n        c", "T.T.C"),
        "footnote with a tab": ("[^1]: a\n\n\tb", "T.T"),
        "footnote in a list": ("- [^1]: a\n\n      b\n\n  c", "T.T.T"),
        "footnote in a quotation": ("> [^1]: a\n>\n>     b", "T.C"),
        "footnote and a line with only spaces": ("[^1]: a\n  \n    b", "T.c"),
        "footnote right after a quotation": ("> a\n[^1]: b\n\n    c", "TT.T"),
        "no footnote": ("[^a b]: a\n\n    b\n\n[1]: a\n\n    c\n\n    [^1]: d", "t.c.t.c.c"),
    }

    def test_kinds(self):
        for name, (text, expected) in self.CASES.items():
            with self.subTest(name=name, text=text):
                self.assertEqual(kinds(text)[0], expected)

    def test_line_ends_make_no_difference(self):
        for name, (text, _) in self.CASES.items():
            for end in ("\r\n", "\r"):
                with self.subTest(name=name, end=end):
                    self.assertEqual(kinds(text.replace("\n", end)), kinds(text))
        self.assertEqual(core.markdown_lines("a\r\nb\rc\nd\u2028e\x0cf"), ["a\r\n", "b\r", "c\n", "d\u2028e\x0cf"])

    def test_what_is_still_open_at_the_end(self):
        for text, expected in {"a\n```\nb": ("code block", 2), "~~~\n```": ("code block", 1), "<!-- a\n": ("HTML comment or raw block", 1),
                               "a\n\n<pre>\nb": ("HTML comment or raw block", 3), "```\n```": None, "<!-- a -->": None, "- ```\nb": None,
                               "<div>\n": None, "    ```": None}.items():
            with self.subTest(text=text):
                self.assertEqual(kinds(text)[1], expected)

    ATOMS = ["```", "```sh", "````", "~~~", "~~~~ x", "``` a`b", "text", "more words", "", "", "- ```", "- item", "* x", "1. one", "2. two", "1. ```sh",
             "> quote", "> ```", "> - ```", "- > ```", "  ```", "   ```", "    ```", "  text", "    text", "      deep", "# H", "---", "***", "<details>",
             "</details>", "<div>", "<picture>", "</picture>", "<!--", "-->", "<!-- one line -->", "<pre>", "</pre>", "<b>bold</b> text", "- [ ] task",
             "-", "1.", "- a\tb", "\t```", ">", ">> ```", "10) ```", "   - ```", "     ```", "<img src=x>", "<br>", "x ```", "<!-- md-viz:start:a -->",
             "+ ~~~", "  ~~~", "- - ```", "-   ```", "-     ```", "`code`", "| a | b |", "=="]

    @unittest.skipIf(MarkdownIt is None, "markdown-it-py is not installed")
    def test_random_documents_agree_with_commonmark(self):
        parser, maker = MarkdownIt("commonmark"), random.Random(20260601)
        different, compared = [], 0
        for _ in range(3000):
            lines = [maker.choice(self.ATOMS) for _ in range(maker.randint(2, 9))]
            text = "\n".join(lines) + "\n"
            expected = ["text"] * len(lines)
            for token in parser.parse(text):
                kind = {"fence": "code", "code_block": "code", "html_block": "html"}.get(token.type)
                if kind and token.map:
                    expected[token.map[0]:token.map[1]] = [kind] * (min(token.map[1], len(lines)) - token.map[0])
            found = core.scan_markdown(core.markdown_lines(text))[0]
            self.assertEqual(len(found), len(lines))
            compared += 1
            for source, line, kind in zip(lines, found, expected):
                got = {"raw": "html", "blank": "text"}.get(line.kind, line.kind)
                if source.strip(" \t>") and got != kind:  # A line without content looks the same in every block.
                    different.append((text, source, got, kind))
                    break
        self.assertEqual(compared, 3000)
        # Unusual mixtures of lists and tabs may differ. A README has one such line in thousands.
        self.assertLessEqual(len(different), 3, different[:3])


START, END = "<!-- md-viz:start:{} -->", "<!-- md-viz:end:{} -->"


class Slots(FolderCase):
    def find(self, *lines):
        return core.find_slots(core.markdown_lines("\n".join(lines)))

    def test_pairs(self):
        a, b = (START.format("a"), END.format("a")), (START.format("b.1-x_y"), END.format("b.1-x_y"))
        self.assertEqual(self.find("text", *a, "", b[0], "x", "y", b[1])[0], {"a": (1, 2), "b.1-x_y": (4, 7)})
        self.assertEqual(self.find("   " + a[0], a[1] + "  ")[0], {"a": (0, 1)})
        self.assertEqual(self.find("text without markers"), ({}, None))
        self.assertEqual(self.find("- list", "", *a)[0], {"a": (2, 3)})
        self.assertEqual(self.find(a[0], "<picture>", "</picture>", a[1])[0], {"a": (0, 3)})

    def test_mistakes(self):
        a, b = (START.format("a"), END.format("a")), (START.format("b"), END.format("b"))
        for lines, message in (
                ((a[0], b[0], b[1], a[1]), "Nested or duplicate md-viz slot on line 2"), ((a[0], a[0], a[1]), "Nested or duplicate md-viz slot on line 2"),
                ((*a, "", *a), "Nested or duplicate md-viz slot on line 4"), (("x", "", a[0]), "slot 'a' on line 3 is never closed"),
                ((a[1],), "Unmatched md-viz end on line 1"), ((a[0], b[1]), "Unmatched md-viz end on line 2"),
                (("<!-- md-viz:start: a -->",), "Malformed md-viz marker on line 1"), (("<!-- md-viz:begin:a -->",), "Malformed"),
                (("<!--md-viz:start:a-->",), "Malformed"), (("<!-- md-viz:start:-a -->",), "Malformed"), (("<!-- md-viz:start:a/b -->",), "Malformed"),
                ((START.format("a" * 65),), "Malformed"), ((a[0] + " text",), "Malformed"), (("<!-- md-viz:start:a",), "Malformed"),
                (("- item", "  " + a[0], "  " + a[1]), "marker on line 2 is inside a list, quotation or footnote"), (("> " + a[0], "> " + a[1]), "line 1 is inside a list"),
                (("1. " + a[0],), "line 1 is inside a list")):
            with self.subTest(lines=lines), self.assertRaisesRegex(ValueError, message):
                self.find(*lines)

    def test_markers_in_code_and_in_longer_comments_are_text(self):
        a = (START.format("a"), END.format("a"))
        for lines in (("```", a[0], "```"), ("~~~md", a[1], "~~~"), ("    " + a[0],), ("- ```", "  " + a[0], "  ```"), ("> ```", "> " + a[0]),
                      ("<!-- how to use it:", a[0]), ("Write `" + a[0] + "` here",), ("````", "```", a[0], "```", "````")):
            with self.subTest(lines=lines):
                self.assertEqual(self.find(*lines)[0], {})
                self.assertEqual(self.find(*lines, "", "")[0], {})
        # A real pair after the example is found.
        self.assertEqual(self.find("```", a[0], a[1], "```", *a)[0], {"a": (4, 5)})
        for lines in (("<pre>", *a, "</pre>"), ("<!-- b", "x", a[0]), ("<style>", a[0], "</style>"), ("- <!-- b", "  " + a[0])):
            with self.subTest(lines=lines):
                self.assertEqual(self.find(*lines)[0], {})

    def test_a_marker_right_after_the_end_of_a_raw_block(self):
        a = (START.format("a"), END.format("a"))
        for block in (("<pre>", "x", "</pre>"), ("<pre>x</pre>",), ("<script>", "x</script> y"), ("<style>x</style>",), ("<textarea>", "</textarea>"),
                      ("<!DOCTYPE html>",), ("<!DOCTYPE", "html>"), ("<?php", "x ?>"), ("<?x?>",), ("<![CDATA[", "x", "]]>"), ("<![CDATA[x]]>",),
                      ("<!-- x -->",), ("<!-- x", "-->"), ("<!-->",), ("- <!-- a list ends its comment",)):
            with self.subTest(block=block):
                n = len(block)
                self.assertEqual(self.find(*block, *a), ({"a": (n, n + 1)}, None))
                self.assertEqual(self.find(a[0], *block, a[1])[0], {"a": (0, n + 1)})
                readme = self.root / "README.md"
                readme.write_text("\n".join([*block, a[0], *block, a[1], "end"]), encoding="utf-8")
                self.assertEqual(core.update_readme_slot(readme, "a", "new"), "replaced")
                self.assertEqual(readme.read_text(encoding="utf-8"), "\n".join([*block, a[0], "new", a[1], "end"]))

    def test_markdown_inside_html_stands_between_empty_lines(self):
        readme, a = self.root / "README.md", (START.format("a"), END.format("a"))
        code, picture = "```text\nx/\n```", '<picture>\n  <img src="a.svg">\n</picture>'
        for snippet, empty in ((code, "\n"), ("- [`x`](x)", "\n"), ("![x](a.svg)", "\n"), (picture, ""), ("<!-- x -->", ""),
                               ('<a href="x">\n' + picture + "\n</a>", ""), ("<details><summary>x</summary>\n\n" + code + "\n\n</details>", "")):
            for above, below, inside in (("# H\n\n<details><summary>x</summary>\n", "\n</details>\n", True), ("<div>\ntext\n", "\n</div>\n", True),
                                         ("<details>\n\n", "\n\n</details>\n", False), ("text\n", "\ntext\n", False), ("<pre>x</pre>\n", "\n", False)):
                for end in ("\n", "\r\n"):
                    with self.subTest(snippet=snippet, above=above, end=end):
                        gap = empty if inside else ""
                        readme.write_bytes(f"{above}{a[0]}\n{a[1]}{below}".replace("\n", end).encode())
                        wanted = f"{above}{a[0]}\n{gap}{snippet}\n{gap}{a[1]}{below}".replace("\n", end).encode()
                        for _ in range(2):
                            self.assertEqual(core.update_readme_slot(readme, "a", snippet), "replaced")
                            self.assertEqual(readme.read_bytes(), wanted)
        readme.write_text(f"<details>\n{a[0]}\n{a[1]}\n</details>\n", encoding="utf-8")
        core.update_readme_slot(readme, "a", code)
        self.assertEqual(kinds(readme.read_text(encoding="utf-8")), ("hh.ccc.rh", None))  # Code, and the folded part ends.

    def test_html_below_a_slot_does_not_turn_into_code(self):
        readme = self.root / "README.md"
        original = f"<table>\n  <tr><td>\n{START.format('a')}\n{END.format('a')}\n    </td></tr>\n</table>\n".encode()
        readme.write_bytes(original)
        with self.assertRaises(ValueError) as caught:
            core.update_readme_slot(readme, "a", "- x")
        self.assertEqual(str(caught.exception), "GitHub would show line 5 as code, because it is indented below the Markdown of slot 'a'. "
                                                "Remove the spaces at its start.")
        self.assertEqual(readme.read_bytes(), original)
        core.update_readme_slot(readme, "a", "<p>x</p>")  # HTML has no such problem.
        self.assertEqual(readme.read_bytes(), original.replace(b"-->\n<!--", b"-->\n<p>x</p>\n<!--"))
        for below, line in (("\t<p>x</p>", 5), ("```sh\n    npm i\n```\n    </details>", 8), ("# H\n    text", 6), ("- ```\n  x\n  ```\n</div>\n\ntext", None),
                            ("<p>\n    </p>\n</details>", None), ("<pre>x</pre>\n    </details>", 6)):
            with self.subTest(below=below):
                original = f"<details>\n<br>\n{START.format('a')}\n{END.format('a')}\n{below}\n".encode()
                readme.write_bytes(original)
                if line:
                    with self.assertRaisesRegex(ValueError, f"show line {line} as code, because it is indented below"):
                        core.update_readme_slot(readme, "a", "- x")
                    self.assertEqual(readme.read_bytes(), original)
                else:
                    core.update_readme_slot(readme, "a", "- x")

    def test_text_below_a_slot_in_html_is_shown_as_its_author_wanted(self):
        # The lines below the slot after a list was put into it, scanned.
        readme, above = self.root / "README.md", "<details><summary>x</summary>\n"
        for below, wanted in (("```sh\nnpm i\n```\n</details>", "ccch"), ("```sh\nnpm i\n    deep\n\n    deeper\n```\n</details>", "cccccch"),
                              ("~~~\n    x\n~~~\n</details>", "ccch"), ("   ```\n   x\n   ```\n</details>", "ccch"), ("- a\n    - b\n</details>", "TTh"),
                              ("- a\n      more\n</details>", "TTh"), ("-     code\n</details>", "Ch"), ("1. ```\n       x\n   ```\n</details>", "CCCh"),
                              ("| a | b |\n|---|---|\n| 1 | 2 |\n\n</details>", "ttt.h"), ("text\n    more\n</details>", "tth"), ("> a\n> b\n</details>", "TTh"),
                              ("<p>x</p>\n    <b>y</b>\n</details>", "hhh"), ("<pre>\n    x\n</pre>\n</details>", "rrrh"), ("<!--\n    x\n-->\n</details>", "rrrh"),
                              ("</details>", "h"), ("</details>\n# H", "hh"), ("## H\n</details>", "th")):
            for newline in ("\n", "\r\n"):
                with self.subTest(below=below, newline=newline):
                    source = f"{above}{START.format('a')}\n{END.format('a')}\n{below}\n".replace("\n", newline)
                    readme.write_bytes(source.encode())
                    for _ in range(2):
                        core.update_readme_slot(readme, "a", "- x")
                        text = readme.read_bytes().decode()
                        self.assertEqual(text, source.replace(f"-->{newline}<!--", f"-->{newline}{newline}- x{newline}{newline}<!--", 1))
                        self.assertEqual(kinds(text), ("hh.T.r" + wanted, None))

    def test_a_fence_below_a_slot_that_never_closes(self):
        readme = self.root / "README.md"
        original = f"<details>\n{START.format('a')}\n{END.format('a')}\ntext\n```\n</details>\n\n# Rest\n".encode()
        readme.write_bytes(original)
        with self.assertRaises(ValueError) as caught:
            core.update_readme_slot(readme, "a", "- x")
        self.assertEqual(str(caught.exception), "The code block that opens on line 5 never closes. Close it first.")
        self.assertEqual(readme.read_bytes(), original)

    def test_html_in_a_slot_does_not_swallow_the_markdown_below(self):
        readme, picture = self.root / "README.md", '<picture>\n  <img src="a.svg">\n</picture>'
        for below, gap in (("## H", "\n"), ("- a", "\n"), ("> a", "\n"), ("```\nx\n```", "\n"), ("a\n**b**", "\n"), ("[a](b)", "\n"), ("| a |\n|---|", "\n"),
                           ("text", ""), ("\n## H", ""), ("<p>x</p>", ""), ("<!-- x -->", ""), ("", "")):
            for old in ("", "old\n", picture + "\n"):  # The last one: a page of an earlier version, where the heading is lost already.
                with self.subTest(below=below, old=old):
                    readme.write_bytes(f"# T\n\n{START.format('a')}\n{old}{END.format('a')}\n{below}\n".encode())
                    for _ in range(2):
                        core.update_readme_slot(readme, "a", picture)
                        self.assertEqual(readme.read_bytes().decode(), f"# T\n\n{START.format('a')}\n{picture}\n{gap}{END.format('a')}\n{below}\n")
        # A list was in a folded part, and a picture takes its place: the fence below stays a fence.
        readme.write_bytes(f"<details>\n{START.format('a')}\n\n- x\n\n{END.format('a')}\n```\nx\n```\n</details>\n".encode())
        core.update_readme_slot(readme, "a", picture)
        self.assertEqual(kinds(readme.read_text(encoding="utf-8")), ("hhhhh.rccch", None))

    def test_a_readme_that_is_not_utf8(self):
        readme, picture = self.root / "README.md", self.root / "a.svg"
        for data in ("# 한글\n".encode("cp949"), "# T\n".encode("utf-16"), "# T\n".encode("utf-16-le"), "# T\n".encode("utf-16-be"), b"\xef\xbb\xbf# \xff\n"):
            with self.subTest(data=data):
                readme.write_bytes(data)
                with self.assertRaises(ValueError) as caught:
                    core.prepare_readme_slot(readme, "a", outputs=(picture,))
                self.assertEqual(str(caught.exception), f"{readme} is not UTF-8. Save it as UTF-8.")
                self.assertEqual(readme.read_bytes(), data)

    def test_the_new_content_may_not_break_the_markers(self):
        readme = self.root / "README.md"
        original = f"{START.format('a')}\nold\n{END.format('a')}\n".encode()
        readme.write_bytes(original)
        for snippet in ("```\nnever closed", END.format("a"), START.format("b") + "\n" + END.format("b"), "<!-- open"):
            with self.subTest(snippet=snippet), self.assertRaises(ValueError):
                core.update_readme_slot(readme, "a", snippet)
            self.assertEqual(readme.read_bytes(), original)

    def test_a_new_slot_is_separated_from_the_text(self):
        readme = self.root / "README.md"
        for before, expected in ((None, ""), ("", ""), ("a", "a\n\n"), ("a\n", "a\n\n"), ("a\n\n", "a\n\n"), ("- a\n", "- a\n\n"), ("<div>\n", "<div>\n\n")):
            with self.subTest(before=before):
                if before is None:
                    self.assertFalse(readme.exists())
                else:
                    readme.write_bytes(before.encode())
                self.assertEqual(core.update_readme_slot(readme, "a", "new"), "appended")
                self.assertEqual(readme.read_bytes().decode(), f"{expected}{START.format('a')}\nnew\n{END.format('a')}\n")
                self.assertEqual(core.update_readme_slot(readme, "a", "new"), "replaced")

    def test_a_marker_right_after_the_byte_order_mark(self):
        readme = self.root / "README.md"
        text = "\ufeff{}\r\nold\r\n{}\r\n".format(START.format("a"), END.format("a"))
        readme.write_bytes(text.encode())
        self.assertEqual(core.update_readme_slot(readme, "a", "new", append_if_missing=False), "replaced")
        self.assertEqual(readme.read_bytes(), text.replace("old", "new").encode())

    def test_a_readme_that_may_not_be_written(self):
        readme, picture = self.root / "README.md", self.root / "a.svg"
        with self.assertRaisesRegex(ValueError, "parent directory does not exist"):
            core.prepare_readme_slot(self.root / "no/README.md", "a")
        with self.assertRaisesRegex(ValueError, "cannot overwrite the README"):
            core.prepare_readme_slot(readme, "a", outputs=(self.root / "x/../README.md",))
        readme.write_text(f"{START.format('b')}\n![x](a.svg)\n{END.format('b')}\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Slot 'b' already shows a.svg"):
            core.prepare_readme_slot(readme, "a", outputs=(picture,))
        core.prepare_readme_slot(readme, "b", outputs=(picture,))
        with patch.object(core, "relative_path", return_value=None), self.assertRaisesRegex(ValueError, "a.svg is on another drive than the README"):
            core.prepare_readme_slot(readme, "b", outputs=(picture,))
        for slot in (None, "", "a b", "../a", "a" * 65):
            with self.assertRaisesRegex(ValueError, "Invalid slot name"):
                core.prepare_readme_slot(readme, slot)


def set_read_only(case, path):
    path.chmod(0o444)
    case.addCleanup(lambda: path.exists() and path.chmod(0o644))
    if os.access(path, os.W_OK):
        case.skipTest("this user may write to every file")


class NewReadme(FolderCase):
    """--readme with the name of a file that does not exist."""

    def prepare(self, name, *there):
        folder = Path(tempfile.mkdtemp(dir=self.root))
        for other in there:
            (folder / other).write_text("# There\n", encoding="utf-8")
        return core.prepare_readme_slot(folder / name, "a"), folder / name

    def test_a_mistyped_name_stops_and_names_the_file(self):
        for name, there, meant in (
                ("REDME.md", ["README.md", "NOTES.md"], "README.md"),
                ("REAMDE.md", ["README.md", "README.ko.md"], "README.md"),
                ("REDME.ko.md", ["README.md", "README.ko.md"], "README.ko.md"),
                ("readmee.md", ["Readme.markdown"], "Readme.markdown"),
                ("REDME-2.md", ["README-1.md", "README-2.md"], "README-2.md"),
                ("REDME", ["README.md"], "README.md")):
            with self.subTest(name=name), self.assertRaises(ValueError) as caught:
                self.prepare(name, *there)
            self.assertIn(f"{name} does not exist. Did you mean {meant}? If you want a new file", str(caught.exception))

    def test_another_case_is_a_mistake_where_the_disk_tells_them_apart(self):
        self.assertEqual(core.meant_file(self.root / "guide.md"), None)
        (self.root / "GUIDE.md").write_text("", encoding="utf-8")
        self.assertEqual(core.meant_file(self.root / "guide.md"), "GUIDE.md")

    def test_a_name_that_differs_on_purpose_makes_a_new_file_and_says_so(self):
        for name, there in (("README.md", []), ("README.ko.md", ["README.md"]), ("README.md", ["README.ko.md"]),
                            ("README.en.md", ["README.es.md"]), ("part-2.md", ["part-1.md"]), ("guide2.md", ["guide1.md"]),
                            ("20261223.md", ["20261222.md"]), ("projectB.md", ["projectA.md"]), ("guides.md", ["guide.md"]), ("GUDIE.md", ["GUIDE.md"]),
                            ("README2.md", ["README.md"]), ("READMEko.md", ["README.md"]), ("README.txt", ["README.md"]), ("guide.mdx", ["guide.md"]),
                            ("REDME.ko.md", ["README.md"]), ("resume.md", ["README.md"]), ("TREADME.md", ["README.md"]),
                            ("b.md", ["a.md"]), ("c++.md", ["c.md"]), ("uninstall.md", ["install.md"]), ("README.md", ["README.txt", "REDME.py"]),
                            ("CHANGELOG.md", ["README.md"])):
            with self.subTest(name=name, there=there):
                write, path = self.prepare(name, *there)
                self.assertFalse(path.exists())
                with patch("sys.stderr", io.StringIO()) as stderr:
                    self.assertEqual(write("new"), "appended")
                    self.assertEqual(stderr.getvalue(), f"Warning: {path} did not exist, so a new file was made.\n")
                    self.assertEqual(core.update_readme_slot(path, "a", "new"), "replaced")
                self.assertEqual(stderr.getvalue().count("\n"), 1)

    def test_a_file_that_exists_is_used_whatever_its_name_is(self):
        (self.root / "README.md").write_text("# There\n", encoding="utf-8")
        typed = self.root / "REDME.md"
        typed.write_bytes(b"")
        with patch("sys.stderr", io.StringIO()) as stderr:
            self.assertEqual(core.update_readme_slot(typed, "a", "new"), "appended")
        self.assertEqual(stderr.getvalue(), "")

    def test_every_script_with_readme(self):
        """The command stops before it writes a picture, or makes the new file and says so."""
        (self.root / "bar.json").write_text('{"items": [{"label": "a", "value": 1}]}', encoding="utf-8")
        (self.root / "gif.json").write_text('{"tracks": [{"label": "a", "active": [0]}], "steps": 2}', encoding="utf-8")
        docs = self.root / "docs"
        docs.mkdir()
        (docs / "README.md").write_text("# There\n", encoding="utf-8")
        for script, options in (("svg_chart.py", ["--type", "bar", "--spec", "bar.json", "--out", "docs/a.svg"]),
                                ("gif_anim.py", ["--spec", "gif.json", "--out", "docs/a.gif"]),
                                ("tree_gen.py", ["--root", "docs"])):
            def run(name):
                command = [sys.executable, "-B", str(SCRIPTS / script), *options, "--readme", f"docs/{name}", "--slot", "a"]
                return subprocess.run(command, cwd=str(self.root), capture_output=True, encoding="utf-8")

            with self.subTest(script=script):
                there = sorted(docs.iterdir())
                done = run("REDME.md")
                self.assertEqual(done.returncode, 1, done.stderr)
                self.assertIn("Error: ", done.stderr)
                self.assertIn("Did you mean README.md?", done.stderr)
                self.assertEqual(sorted(docs.iterdir()), there)
                new = f"NEW-{script[:3]}.md"
                done = run(new)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertIn(f"{new} did not exist, so a new file was made.\n", done.stderr)
                self.assertTrue((docs / new).is_file())


class TextSize(unittest.TestCase):
    # Width in em of real fonts, the widest of Arial, Segoe UI and Malgun Gothic: (text, regular, bold)
    KNOWN = (("i", 0.24, 0.28), ("W", 0.94, 0.97), ("m", 0.86, 0.90), ("0", 0.556, 0.576), ("1,234,567", 4.44, 4.6), (" ", 0.278, 0.278),
             ("@", 1.015, 0.975), ("%", 0.889, 0.889), ("가", 0.92, 0.94), ("한국어", 2.76, 2.82), ("漢字", 2.0, 2.0),
             ("→", 1.0, 1.0), ("é", 0.556, 0.556), ("The quick brown fox", 8.9, 9.4), ("WWW", 2.8, 2.9), ("😀", 1.3, 1.3))

    def test_the_estimate_is_not_narrower_than_real_fonts(self):
        for text, regular, bold in self.KNOWN:
            for wide, real in ((core.text_width(text, 100), regular), (core.text_width(text, 100, True), bold)):
                with self.subTest(text=text):
                    self.assertGreaterEqual(wide, real * 100)
                    self.assertLess(wide, real * 130 + 5)  # Much too wide would cut texts without need.
        self.assertAlmostEqual(core.text_width("abc", 20), core.text_width("abc", 10) * 2)
        self.assertGreaterEqual(core.text_width("abcdef", 100, mono=True), 6 * 60)  # Fixed-width fonts have 0.6 em.
        self.assertGreaterEqual(core.text_width("한글", 100, mono=True), 200)
        self.assertEqual(core.text_width("e\u0301", 100), core.text_width("e", 100))

    def test_the_mark_of_a_cut_text(self):
        # "…" is 1.0 em wide in Arial.
        self.assertGreaterEqual(core.text_width("\u2026", 100), 100)

    def test_cells_of_a_terminal(self):
        self.assertEqual([core.display_width(t) for t in ("abc", "한글", "a한", "e\u0301", "日本", "é", "\u200b", "")], [3, 4, 3, 1, 4, 1, 0, 0])

    def test_wrap_loses_nothing(self):
        maker = random.Random(7)
        words = "a API configuration-management src/data/file_name.py 안녕하세요 플러그인 日本語の説明、数据库 😀 internationalization 3,173,958 e\u0301 --all".split()
        cut = 0
        for _ in range(800):
            text = maker.choice([" ", " ", "\n"]).join(maker.choice(words) for _ in range(maker.randint(1, 8)))
            width, limit, bold, mono = maker.randint(25, 400), maker.randint(1, 5), maker.random() < 0.5, maker.random() < 0.3
            with self.subTest(text=text, width=width, limit=limit):
                lines, complete = core.wrap(text, width, 18, bold, mono, limit)
                self.assertTrue(1 <= len(lines) <= limit)
                for line in lines:
                    self.assertLessEqual(core.text_width(line, 18, bold, mono), width)
                bare, shown = "".join(text.split()), "".join("".join(lines).split())
                if complete:
                    self.assertEqual(shown, bare)
                    self.assertFalse(lines[-1].endswith("\u2026"))
                else:
                    cut += 1
                    self.assertTrue(shown.endswith("\u2026"))
                    self.assertTrue(bare.startswith(shown[:-1]) and len(shown) - 1 <= len(bare))
                    self.assertGreater(len(core.wrap(text, width, 18, bold, mono, 99)[0]), limit)  # It really did not fit.
        self.assertGreater(cut, 100)
        self.assertLess(cut, 700)

    def test_where_lines_break(self):
        self.assertEqual(core.wrap("one two three", 80, 20), (["one two", "three"], True))
        self.assertEqual(core.wrap("one\ntwo", 500, 20), (["one", "two"], True))
        self.assertEqual(core.wrap("", 100, 20), ([""], True))
        width = core.text_width("long-name/", 20) + 1  # A name breaks after / - _ and only there when that is enough.
        self.assertEqual(core.wrap("long-name/with_parts", width, 20, lines=3)[0], ["long-name/", "with_parts"])
        self.assertEqual(core.wrap("one two three four", core.text_width("one two thr\u2026", 20) + 1, 20, lines=1), (["one two thr…"], False))

    def test_two_short_lines_are_not_called_cut(self):
        self.assertEqual(core.wrap("a\nb", 400, 18, lines=1), (["a b"], True))


class Values(unittest.TestCase):
    def test_numbers_in_full(self):
        for value, text in ((0, "0"), (5, "5"), (5.0, "5"), (-160, "-160"), (1234567.891, "1,234,567.891"), (0.1, "0.1"), (1e-7, "0.0000001"),
                            (0.1 + 0.2, "0.3"), (12345678901234567890, "12,345,678,901,234,567,890"), (1e21, "1," + "000," * 6 + "000"),
                            (1e30, "1," + "000," * 9 + "000"), (-0.5, "-0.5"), (100, "100"), (1200.50, "1,200.5"), ("about 3 GB", "about 3 GB"), ("1e3", "1e3")):
            with self.subTest(value=value):
                self.assertEqual(core.number_text(value), text)
        self.assertEqual([core.number_text(v, sign=True) for v in (5, -5, 0, 1234.5)], ["+5", "\u22125", "+0", "+1,234.5"])

    def test_finite(self):
        self.assertEqual([core.finite(v) for v in (1, -2.5, 0)], [1.0, -2.5, 0.0])
        for value in (None, True, False, float("nan"), float("inf"), float("-inf"), "x", "nan", "1e999", [1], {}, 10 ** 400):
            with self.subTest(value=str(value)[:20]), self.assertRaisesRegex(ValueError, "length must be a finite number, not "):
                core.finite(value, "length")

    def test_text_for_xml(self):
        self.assertEqual(core.esc('<a href="x">\'&\'</a>\t한'), "&lt;a href=&quot;x&quot;&gt;&#x27;&amp;&#x27;&lt;/a&gt; 한")
        self.assertEqual(core.clean_text("a\nb\tc"), "a\nb c")
        for char in "\x00\x08\x0b\r\x1f\x7f\ufffe\uffff\udc00":
            with self.subTest(char=ascii(char)), self.assertRaisesRegex(ValueError, f"label contains the control character U\\+{ord(char):04X}"):
                core.clean_text(f"a{char}b", "label")


class FilesAndLinks(FolderCase):
    def test_links(self):
        for url in ("https://example.com/a?b=c&d#e", "http://example.com", "mailto:a@example.com", "docs/a.md", "../a%20b.md", "#heading", "HTTPS://example.com"):
            with self.subTest(url=url):
                self.assertEqual(core.check_link(url), url)
        for url in ("javascript:x", "JAVASCRIPT:x", "data:text/html,x", "vbscript:x", "file:///a", "ftp://example.com", "a b", "a\tb", "java\nscript:x",
                    "<a>", 'a"b', "a'b", "a`b", "a\\b"):
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, "Unsafe link.*Use https"):
                core.check_link(url)

    def test_relative_urls(self):
        docs = self.root / "guide"
        docs.mkdir()
        for path, base, url in (("a b.svg", ".", "a%20b.svg"), ("docs/그림.svg", ".", "docs/%EA%B7%B8%EB%A6%BC.svg"), ("art/a.svg", "guide", "../art/a.svg"),
                                ("guide/a.svg", "guide", "a.svg"), ("a#b(1)%.svg", ".", "a%23b%281%29%25.svg"), ("x/../a.svg", ".", "a.svg")):
            with self.subTest(path=path):
                self.assertEqual(core.relative_url(self.root / path, self.root / base), url)

    def test_outputs(self):
        core.check_output(self.root / "a.SVG", ".svg")
        with self.assertRaisesRegex(ValueError, "must end with .svg or .png, not 'a.gif'"):
            core.check_output(self.root / "a.gif", ".svg", ".png")
        (self.root / "b.svg").mkdir()
        with self.assertRaisesRegex(ValueError, "is a folder"):
            core.check_output(self.root / "b.svg", ".svg")

    def test_publish_restores_everything_when_a_step_fails(self):
        old, new, nested = self.root / "old.svg", self.root / "new.svg", self.root / "docs/new.svg"
        old.write_bytes(b"old")
        files = {old: b"changed", new: b"new", nested: b"new"}
        seen = []

        def fail(error):
            def write(snippet):
                seen.append((snippet, old.read_bytes(), new.read_bytes(), nested.read_bytes()))
                raise error
            return write
        for error in (ValueError("README changed"), KeyboardInterrupt()):
            with self.subTest(error=error), self.assertRaises(type(error)):
                core.publish(files, fail(error), "text")
            self.assertEqual(old.read_bytes(), b"old")
            self.assertEqual([p.name for p in self.root.rglob("*") if p.is_file()], ["old.svg"])
        self.assertEqual(seen, [("text", b"changed", b"new", b"new")] * 2)  # The files were there when the README step failed.

        self.assertEqual([p.name for p in self.root.iterdir()], ["old.svg"])  # No empty folder is left.

        blocked = self.root / "file"
        blocked.write_bytes(b"")
        with self.assertRaises(OSError):  # A picture that cannot be written.
            core.publish({old: b"changed", blocked / "a.svg": b"x"})
        self.assertEqual(old.read_bytes(), b"old")
        self.assertEqual(core.publish(files, lambda snippet: snippet.upper(), "done"), "DONE")
        self.assertEqual((old.read_bytes(), new.read_bytes(), nested.read_bytes()), (b"changed", b"new", b"new"))
        self.assertEqual([p for p in self.root.rglob(".md-viz-*")], [])

    def test_a_failed_run_removes_only_its_own_folders(self):
        (self.root / "docs/empty").mkdir(parents=True)

        def tree():
            return sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*"))

        def fail(snippet):
            raise ValueError("no")

        def fail_after_somebody_else(snippet):
            (self.root / "n/theirs.txt").write_bytes(b"")
            fail(snippet)
        before = tree()
        files = {self.root / name: b"x" for name in ("docs/empty/a.svg", "docs/new/deep/a.svg", "n/m/a.svg", "n/b.svg")}
        with self.assertRaisesRegex(ValueError, "no"):
            core.publish(files, fail)
        self.assertEqual(tree(), before)
        with patch.object(core.tempfile, "mkstemp", side_effect=PermissionError(13, "Access is denied")), self.assertRaises(PermissionError):
            core.publish({self.root / "n/m/a.svg": b"x"})
        self.assertEqual(tree(), before)
        make = Path.mkdir

        def mkdir(folder, *args, **options):
            if folder.name == "m":
                raise PermissionError(13, "Access is denied", str(folder))
            make(folder, *args, **options)
        with patch.object(Path, "mkdir", mkdir), self.assertRaises(PermissionError):  # The first folder can be made, the second cannot.
            core.publish({self.root / "n/m/a.svg": b"x"})
        self.assertEqual(tree(), before)
        with self.assertRaisesRegex(ValueError, "no"):
            core.publish(files, fail_after_somebody_else)
        self.assertEqual(tree(), sorted([*before, "n", "n/theirs.txt"]))
        core.publish(files)
        self.assertEqual(tree(), sorted([*before, "n", "n/theirs.txt", "docs/new", "docs/new/deep", "n/m", *(p.relative_to(self.root).as_posix() for p in files)]))

    def test_a_file_keeps_the_name_that_it_has(self):
        (self.root / "Docs").mkdir()
        old, readme = self.root / "Docs/Flow.svg", self.root / "README.md"
        old.write_bytes(b"old")
        readme.write_bytes(b"# T\n")
        typed = self.root / "docs/flow.svg"
        same = typed.exists()  # Linux tells upper and lower case apart.
        other = self.root / "readme.md"
        if not same:
            with self.assertRaisesRegex(ValueError, "Did you mean README.md"):
                core.prepare_readme_slot(other, "a", outputs=(typed,))
        core.publish({typed: b"new", self.root / "docs/New.svg": b"new"}, core.prepare_readme_slot(other if same else readme, "a", outputs=(typed,)), "x")
        page = f"# T\n\n{START.format('a')}\nx\n{END.format('a')}\n".encode()
        found = {p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(found, {"Docs/Flow.svg": b"new", "Docs/New.svg": b"new", "README.md": page} if same else {
            "Docs/Flow.svg": b"old", "docs/flow.svg": b"new", "docs/New.svg": b"new", "README.md": page})
        self.assertEqual(core.relative_url(typed, self.root), "Docs/Flow.svg" if same else "docs/flow.svg")

    def test_a_file_is_written_under_the_name_of_the_disk(self):
        with patch.object(core, "disk_path", lambda path: path.with_name("Flow.svg")):  # Also seen where the disk tells the names apart.
            core.replace_bytes(self.root / "flow.svg", b"new")
        self.assertEqual({p.name: p.read_bytes() for p in self.root.iterdir()}, {"Flow.svg": b"new"})

    def test_names_of_the_disk(self):
        # A disk that finds a file under another case and, as macOS does, under another form of the letters.
        def names(folder):
            return {"": ["Docs", "\u0065\u0301.svg", "A.svg", "\u00c9.svg"], "Docs": ["Flow.gif"]}[Path(folder).as_posix().strip(".")]
        with patch.object(core.os, "listdir", names), patch.object(core.os.path, "lexists", lambda path: "new" not in str(path)):
            for typed, shown in (("docs/flow.gif", "Docs/Flow.gif"), ("Docs/Flow.gif", "Docs/Flow.gif"), ("a.svg", "A.svg"), ("new/a.svg", "new/a.svg"),
                                 ("docs/New.gif", "Docs/New.gif"), ("docs/new.gif", "Docs/new.gif"), ("\u00e9.svg", "\u00c9.svg"), ("e\u0301.svg", "e\u0301.svg"),
                                 ("E\u0301.svg", "e\u0301.svg")):
                with self.subTest(typed=ascii(typed)):
                    self.assertEqual(core.disk_path(typed).as_posix(), shown)

    @unittest.skipIf(os.name == "nt", "Windows has no such rights")
    def test_a_file_keeps_its_rights(self):
        path = self.root / "a.svg"
        core.replace_bytes(path, b"new")
        self.assertEqual(path.stat().st_mode & 0o777, 0o644)
        for mode in (0o600, 0o664, 0o755):
            path.chmod(mode)
            core.replace_bytes(path, str(mode).encode())
            self.assertEqual((path.stat().st_mode & 0o777, path.read_bytes()), (mode, str(mode).encode()))

    def test_publish_does_not_touch_equal_files(self):
        path = self.root / "a.svg"
        core.publish({path: b"same"})
        os.utime(path, (1_000_000_000, 1_000_000_000))
        core.publish({path: b"same"})
        self.assertEqual(int(path.stat().st_mtime), 1_000_000_000)
        core.publish({path: b"other"})
        self.assertNotEqual(int(path.stat().st_mtime), 1_000_000_000)

    def test_a_failed_write_keeps_the_old_file(self):
        path = self.root / "a.svg"
        path.write_bytes(b"old")
        with patch.object(Path, "replace", side_effect=PermissionError("locked")), self.assertRaisesRegex(PermissionError, "locked"):
            core.replace_bytes(path, b"new")
        self.assertEqual({p.name: p.read_bytes() for p in self.root.iterdir()}, {"a.svg": b"old"})

    def test_a_failed_write_names_the_file_and_leaves_nothing(self):
        path = self.root / "a.svg"
        path.write_bytes(b"old")
        name = str(self.root / ".md-viz-abc")
        delete = Path.unlink

        def unlink(staged, *args):  # Windows does not delete a file that is read-only. Here no system does.
            if not staged.stat().st_mode & 0o200:
                raise PermissionError(13, "Access is denied", str(staged))
            delete(staged, *args)
        for method in ("replace", "chmod"):
            real = getattr(Path, method)

            def fail(staged, *args):
                if method == "chmod" and args == (0o600,):  # The one before the file is deleted.
                    return real(staged, *args)
                os.chmod(staged, 0o400)
                raise PermissionError(13, "Access is denied", name)
            with self.subTest(method), patch.object(Path, method, fail), patch.object(Path, "unlink", unlink), \
                    self.assertRaises(PermissionError) as caught:
                core.replace_bytes(path, b"new")
            self.assertEqual(str(caught.exception), f"{path} cannot be written: Access is denied")
            self.assertEqual({p.name: p.read_bytes() for p in self.root.iterdir()}, {"a.svg": b"old"})
        with patch.object(core.tempfile, "mkstemp", side_effect=PermissionError(13, "Access is denied", name)), \
                self.assertRaises(PermissionError) as caught:
            core.replace_bytes(path, b"new")
        self.assertEqual(str(caught.exception), f"{path} cannot be written: Access is denied")

    def test_a_read_only_target_is_named_before_anything_is_written(self):
        first, second, readme = (self.root / name for name in ("a.svg", "b.svg", "README.md"))
        for path in (first, second, readme):
            path.write_bytes(b"old")
        set_read_only(self, second)
        before = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.root.iterdir()}
        written = []
        real = core.replace_bytes
        with patch.object(core, "replace_bytes", lambda path, data: (written.append(path), real(path, data))), self.assertRaises(ValueError) as caught:
            core.publish({first: b"new", second: b"new"})
        self.assertEqual(str(caught.exception), f"{second} is read-only. Allow writing or choose another file.")
        core.publish({second: b"old"})  # Nothing to write.
        self.assertEqual(written, [])
        set_read_only(self, readme)
        with self.assertRaises(ValueError) as caught:
            core.prepare_readme_slot(readme, "a")
        self.assertEqual(str(caught.exception), f"{readme} is read-only. Allow writing or choose another file.")
        self.assertEqual({p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.root.iterdir()}, before)

    def repository(self, name):
        """A new repository that no setting of the user changes."""
        settings = patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull, "GIT_CEILING_DIRECTORIES": str(self.root)})
        settings.start()
        self.addCleanup(settings.stop)
        folder = self.root / name
        folder.mkdir()
        subprocess.run(["git", "-C", str(folder), "init", "-q"], check=True, capture_output=True, timeout=60)
        return folder

    def test_files_that_git_ignores(self):
        repo = self.repository("repo")
        (repo / ".gitignore").write_text("*.png\n*-dark.gif\nout/\n", encoding="utf-8")
        files = [repo / name for name in ("a.gif", "a-dark.gif", "그림 1.png", "new/a.gif", "out/a.gif", "x/../b.png")]
        self.assertEqual(core.ignored_by_git(*files), [files[1], files[2], files[4], files[5]])
        self.assertEqual(core.ignored_by_git(files[0]), [])
        self.assertEqual(core.ignored_by_git(self.root / "a.png"), [])

    def test_the_repository_of_a_folder(self):
        repo, other = self.repository("repo"), self.root / "other"
        (repo / "docs").mkdir()
        other.mkdir()
        self.assertTrue(core.repository(repo / "docs").samefile(repo))
        self.assertIsNone(core.repository(other))
        subprocess.run(["git", "-C", str(repo), "config", "core.worktree", str(other)], check=True, capture_output=True, timeout=60)
        self.assertIsNone(core.repository(repo))

    def test_a_picture_outside_the_repository_is_refused(self):
        repo = self.repository("repo")
        readme, outside = repo / "README.md", self.root / "a.svg"
        with self.assertRaises(ValueError) as caught:
            core.prepare_readme_slot(readme, "a", outputs=(outside,))
        self.assertEqual(str(caught.exception), f"{outside} is outside the repository of the README. Choose another --out.")
        core.prepare_readme_slot(readme, "a", outputs=(repo / "docs/a.svg",))
        inner = repo / "libs/vendor"
        (inner / "art").mkdir(parents=True)
        core.prepare_readme_slot(readme, "a", outputs=(inner / "art/a.svg",))  # A plain folder.
        for form in ("folder", "file"):  # The .git of a submodule is a file.
            if form == "folder":
                subprocess.run(["git", "-C", str(inner), "init", "-q"], check=True, capture_output=True, timeout=60)
            else:
                (inner / ".git").rename(self.root / "store")
                (inner / ".git").write_text(f"gitdir: {(self.root / 'store').as_posix()}\n", encoding="utf-8")
            for out in (inner / "a.svg", inner / "art/a.svg", inner / "new/a.svg"):
                with self.subTest(form=form, out=out.name), self.assertRaises(ValueError) as caught:
                    core.prepare_readme_slot(readme, "a", outputs=(out,))
                self.assertEqual(str(caught.exception), f"{out} is outside the repository of the README, because libs/vendor is a repository of its own. "
                                                        "Choose another --out.")
            core.prepare_readme_slot(inner / "README.md", "a", outputs=(inner / "art/a.svg",))
            core.prepare_readme_slot(readme, "a", outputs=(repo / "libs/a.svg",))
        self.assertFalse(readme.exists())

    def test_git_contacts_no_other_repository(self):
        repo, other = self.repository("repo"), self.repository("other")
        for args in (["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", "commit", "-q", "--allow-empty", "-m", "x"],):
            subprocess.run(["git", "-C", str(other), *args], check=True, capture_output=True, timeout=60)
        ask = ("ls-remote", other.as_posix(), "HEAD")
        done = subprocess.run(["git", "-C", str(repo), *ask], check=True, capture_output=True, timeout=60)
        self.assertTrue(done.stdout.endswith(b"\tHEAD\n"))  # Otherwise this test proves nothing.
        self.assertIsNone(core.git(repo, *ask))
        with patch.dict(os.environ, {"GIT_ALLOW_PROTOCOL": "file"}):
            self.assertIsNone(core.git(repo, *ask))

    def test_a_link_on_the_way_keeps_its_name(self):
        repo, outside = self.root / "repo", self.root / "outside"
        for folder in (repo / "docs", outside):
            folder.mkdir(parents=True)
        self.link(repo / "shared", outside)
        self.link(self.root / "way", repo / "docs")
        self.addCleanup(lambda: [os.rmdir(p) if os.name == "nt" else p.unlink() for p in (repo / "shared", self.root / "way")])
        for path, base, way in ((repo / "shared", repo, "shared"), (repo / "shared/a.svg", repo, "shared/a.svg"),
                                (repo / "shared/a.svg", repo / "docs", "../shared/a.svg"), (repo, repo / "docs", ".."), (repo, repo, "."),
                                (repo / "docs/a.svg", self.root / "way", "a.svg"), (repo / "a.svg", self.root / "way", "../a.svg")):
            with self.subTest(path=path, base=base):
                self.assertEqual(core.relative_path(path, base), way)
                self.assertEqual(core.relative_url(path, base), way)
        self.assertEqual(core.path_below(repo, repo / "shared/a.svg"), Path("shared/a.svg"))
        self.assertEqual(core.path_below(repo, self.root / "way/a.svg"), Path("docs/a.svg"))
        self.assertIsNone(core.path_below(repo, outside))

    @unittest.skipUnless(os.name == "nt", "only Windows finds a file under another case")
    def test_names_are_written_as_they_are_on_the_disk(self):
        (self.root / "Docs").mkdir()
        self.assertEqual(core.relative_url(self.root / "DOCS/A.svg", self.root), "Docs/A.svg")
        self.assertEqual(core.full_path(self.root / "docs").name, "Docs")

    def test_relative_names_of_files_that_do_not_exist_yet(self):
        real, here = Path.resolve, os.getcwd()

        def resolve(path, strict=False):
            """As Python 3.9 on Windows: a relative path stays relative when no part of it exists."""
            return real(path, strict) if path.is_absolute() or any(p.exists() for p in (path, *path.parents) if p != Path(".")) else path
        self.addCleanup(os.chdir, here)
        os.chdir(self.root)
        with patch.object(Path, "resolve", resolve):
            self.assertEqual(Path("new/a.svg").resolve(), Path("new/a.svg"))  # Otherwise this test proves nothing.
            for out in ("a.svg", "new/a.svg"):
                for readme in ("README.md", "OTHER.md"):
                    core.prepare_readme_slot(Path(readme), "a", outputs=(Path(out),))("x")
                    self.assertEqual(core.relative_url(Path(out), Path(readme).parent), out)
            with self.assertRaisesRegex(ValueError, "cannot overwrite the README"):
                core.prepare_readme_slot(Path("none.svg"), "a", outputs=(Path("x/../none.svg"),))
        os.chdir(here)

    def test_a_name_outside_the_folder_is_not_found(self):
        self.assertEqual(core.find_file(self.root, self.root.parent / "x"), (None, "is outside the folder"))
        self.assertEqual(core.find_file(self.root, self.root / "x"), (None, "does not exist"))

    def test_a_running_git_hook_does_not_change_the_answers(self):
        # Git sets these variables for the programs that a hook starts. They name the repository of the hook.
        quiet = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
        with patch.dict(os.environ, quiet):
            for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX"):
                os.environ.pop(name, None)
            for name in ("one", "two"):
                (self.root / name).mkdir()
                (self.root / name / f"{name}.txt").write_text("x", encoding="utf-8")
                for args in (["init", "-q"], ["add", "."]):
                    subprocess.run(["git", "-C", str(self.root / name), *args], check=True, capture_output=True, timeout=60)
            other = self.root / "two/.git"
            for hook in ({}, {"GIT_DIR": str(other)}, {"GIT_INDEX_FILE": str(other / "index")}):
                with self.subTest(hook=sorted(hook)), patch.dict(os.environ, hook):
                    self.assertEqual(core.git(self.root / "one", "ls-files"), b"one.txt\n")

    def test_linked_folders(self):
        target = self.root / "target"
        target.mkdir()
        (target / "file.txt").write_text("x", encoding="utf-8")
        alias = self.root / "alias"
        self.link(alias, target)
        self.assertTrue(core.is_linked(alias))
        for path in (target, target / "file.txt", self.root, alias / "file.txt"):
            self.assertFalse(core.is_linked(path), path)

    def test_symbolic_links(self):
        target, alias = self.root / "real.md", self.root / "README.md"
        target.write_text("text\n", encoding="utf-8")
        try:
            alias.symlink_to(target)
        except OSError as exc:  # Windows without developer mode.
            self.skipTest(f"no right to create a symbolic link: {exc}")
        self.assertTrue(core.is_linked(alias))
        self.assertFalse(core.is_linked(target))
        with self.assertRaisesRegex(ValueError, "Refusing a linked README"):
            core.prepare_readme_slot(alias, "a")
        broken = self.root / "broken.md"
        broken.symlink_to(self.root / "missing.md")
        with self.assertRaisesRegex(ValueError, "Refusing a linked README"):
            core.prepare_readme_slot(broken, "a")

    def test_pictures_in_html_and_markdown(self):
        self.assertEqual(core.picture_html("a.gif", 'x "y"\n<z>', 640, "a-dark.gif", "a.png", None, "a-dark.png"),
                         '<picture>\n  <source media="(prefers-reduced-motion: reduce) and (prefers-color-scheme: dark)" srcset="a-dark.png">\n'
                         '  <source media="(prefers-reduced-motion: reduce)" srcset="a.png">\n  <source media="(prefers-color-scheme: dark)" srcset="a-dark.gif">\n'
                         '  <img src="a.gif" width="640" alt="x &quot;y&quot; &lt;z&gt;">\n</picture>')
        self.assertEqual(core.image_markdown("a.svg", "a [b]\n\\c", "#x"), "[![a \\[b\\] \\\\c](a.svg)](#x)")
        for make in (lambda: core.picture_html("a", "b", 1, link="javascript:x"), lambda: core.image_markdown("a", "b", "javascript:x")):
            with self.assertRaisesRegex(ValueError, "Unsafe link"):
                make()


if __name__ == "__main__":
    unittest.main()
