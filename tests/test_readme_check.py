"""readme_check.py: one small README per rule, with the line and the message that a reader gets."""
import builtins
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
from urllib.parse import quote


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugins/md-viz/skills/md-viz/scripts"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPTS))
import readme_check  # noqa: E402


def svg(body="", height=100):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 {height}" fill="#777777">{body}</svg>'


FILES = {
    "docs/guide.md": "# Alpha One\n\n## Two\n",
    "docs/a b.md": "# X\n",
    "docs/a(1).md": "# X\n",
    "docs/설명.md": "# X\n",
    "src/app.py": "print()\n",
    "p.png": "x", "q.png": "x",
    "good.svg": svg('<text font-size="20">a</text>'),
    "unsafe.svg": svg("<script>alert(1)</script>"),
    "outside.svg": svg('<image href="https://example.com/a.png"/>'),
    "broken.svg": "<svg",
    "small.svg": svg('<g font-size="12"><text>a</text></g>'),
    "tall.svg": svg(height=761),
    "styled.svg": svg('<g font-size="20"><text style="fill: red; font-size: 12px">a</text></g>'),
    "scaled.svg": svg('<text font-size="20">a</text>').replace("viewBox", 'width="1280" height="200" viewBox'),
    "limits.svg": svg('<text font-size="20">4096 files</text>'),
    "numbers.svg": svg("<desc>North 1, South 2,000, East 3.5, West 4, Up 5, Down 6</desc>"),
}
TABLE = "| a | b |\n|---|---|\n| 1 | 2000 |\n| 3.5 | 4 |\n| 5 | 6 |\n"


def themed(light, dark="good.svg"):
    return f'<picture><source media="(prefers-color-scheme: dark)" srcset="{dark}"><img src="{light}" alt="x"></picture>\n'


class CheckCase(unittest.TestCase):
    uses_git = False

    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.folder = Path(temporary.name).resolve()
        for name, text in FILES.items():
            path = cls.folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))
        if not cls.uses_git:  # One git process for every link would make these tests slow.
            patch = mock.patch.object(readme_check.core, "git", return_value=None)
            patch.start()
            cls.addClassCleanup(patch.stop)

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(sys, "argv", ["readme_check.py", *map(str, args)]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = readme_check.main()
            except SystemExit as exc:
                code = exc.code
            except (OSError, ValueError) as exc:  # As the last lines of the script do.
                code = 1
                err.write(f"Error: {exc}")
        return code, out.getvalue(), err.getvalue()

    def report(self, text, name="README.md"):
        path = self.folder / name
        path.write_bytes(text.encode("utf-8"))
        code, out, err = self.run_main(path, "--json")
        self.assertEqual(err, "")
        report, = json.loads(out)
        self.assertEqual(code, 1 if report["errors"] else 0)
        return report

    def expect(self, text, errors=(), warnings=(), name="README.md"):
        """Every message has to be announced as (line, part of the message), in this order."""
        report = self.report(text, name)
        for kind, wanted in (("errors", errors), ("warnings", warnings)):
            rows = report[kind]
            self.assertEqual([r["line"] for r in rows], [line for line, _ in wanted], rows)
            for row, (_, part) in zip(rows, wanted):
                self.assertIn(part, row["message"])
        return report


class Links(CheckCase):
    def test_missing_file(self):
        for newline in ("\n", "\r\n", "\r"):
            with self.subTest(newline=newline):
                self.expect(newline.join(["# T", "", "text", "[x](docs/no.md) and [y](p.png)", ""]), [(4, "The link 'docs/no.md' does not exist")])

    def test_wrong_case_of_a_name(self):
        self.expect("[x](Docs/guide.md)\n\n![x](P.png)\n", [
            (1, "'Docs/guide.md' does not exist. There is 'docs', and GitHub treats these as different names"),
            (3, "The picture 'P.png' does not exist. There is 'p.png'")])

    def test_addresses_that_work_on_github(self):
        links = ["docs", "docs/", ".", "./", "src/app.py#L1", "src/app.py?plain=1#L1", "../../issues", "../../releases/latest", "/src/app.py", "/",
                 "docs/a%20b.md", "docs/a(1).md", "docs/%EC%84%A4%EB%AA%85.md", "docs/설명.md", "docs/guide.md?x=1#two", "./src/../p.png",
                 "https://example.com/no.md", "//example.com/no.md", "mailto:a@example.com", "#", ""]
        report = self.expect("\n".join(f"[x]({link})  " for link in links) + "\n[x](<docs/a b.md>) [x](src/app.py \"title\") [x](src/app.py 'title')\n")
        self.assertEqual(report["checked"], {"links": 19, "pictures": 0, "web addresses (not opened)": 4})

    def test_root_path_query_and_encoding_are_checked_too(self):
        self.expect("[x](/src/no.py)\n[x](src/no.py?plain=1#L3)\n[x](docs/a%20c.md)\n[x](<docs/a c.md>)\n[x](src/no.py \"title\")\n[x](docs/b(1).md)\n[x](docs/no/)\n",
                    [(1, "'/src/no.py' does not exist"), (2, "'src/no.py?plain=1#L3' does not exist"), (3, "'docs/a%20c.md' does not exist"),
                     (4, "'docs/a c.md' does not exist"), (5, "'src/no.py' does not exist"), (6, "'docs/b(1).md' does not exist"),
                     (7, "'docs/no/' does not exist")])

    def test_reference_definitions(self):
        self.expect("[x][k] and [y]\n\n[k]: docs/no.md \"title\"\n[y]: <docs/a c.md>\n[z]: docs/guide.md#two\n[^1]: note.md is a footnote\n",
                    [(3, "The link 'docs/no.md' does not exist"), (4, "The link 'docs/a c.md' does not exist")])

    def test_image_in_a_link(self):
        self.expect("text\n[![alt](no.png)](no.md)\n[![](p.png)](docs)\n",
                    [(2, "The picture 'no.png' does not exist"), (2, "The link 'no.md' does not exist")], [(3, "The picture 'p.png' has no alt text")])

    def test_html_addresses(self):
        self.expect("<a href='no.md'>x</a> <A HREF=docs>x</A>\n\n<img\n  src=\"no.png\"\n  alt=\"a > b\">\n\n<picture>\n"
                    "  <source srcset=\"p.png 1x, no2.png 2x\">\n  <img src=\"q.png\" alt=\"x\">\n</picture>\n",
                    [(1, "The link 'no.md' does not exist"), (3, "The picture 'no.png' does not exist"), (8, "The picture 'no2.png' does not exist")])

    def test_code_and_comments_are_not_links(self):
        for name, text in {
            "fence": "```\n[x](no.md)\n<img src='no.png'>\n```\n", "tilde fence": "~~~md\n[x](no.md)\n```\n[x](no.md)\n~~~\n",
            "fence in a list": "- a\n\n  ```\n  [x](no.md)\n  ```\n", "indented": "a\n\n    [x](no.md)\n",
            "span": "`[x](no.md)` and ``[x](no.md) ` [x](no.md)``\n", "span over two lines": "`a\n[x](no.md)`\n",
            "comment": "<!-- [x](no.md)\n[x](no.md) -->\n", "comment in a line": "a <!-- [x](no.md) --> b\n",
            "escaped end": "[x\\](no.md)\n", "both escaped": "\\[x\\](no.md)\n",
            "escaped start": "\\[x](no.md)\n",
        }.items():
            with self.subTest(name):
                self.expect(text)

    def test_links_after_code_and_comments_are_checked(self):
        self.expect("```\ncode\n```\n[x](no1.md)\n`a` [x](no2.md) <!-- c --> [x](no3.md)\n<!--\n-->\n[x](no4.md)\n\na ` b\n\n[x](no5.md) ` c\n",
                    [(4, "no1.md"), (5, "no2.md"), (5, "no3.md"), (8, "no4.md"), (12, "no5.md")])

    def test_line_after_a_comment_inside_a_paragraph(self):
        self.expect("a <!-- b\nc\nd --> e\n[x](no.md)\n", [(4, "The link 'no.md' does not exist")])

    def test_comment_inside_a_paragraph_ends_with_it(self):
        # GitHub shows <!-- and --> here, and all that stands between them.
        for text, line in (("See it. <!-- a\n\n[x](no.md)\n\n-->\n", 3), ("- a <!-- b\n\n  [x](no.md) -->\n", 3), ("> a <!-- b\n>\n> [x](no.md) -->\n", 3),
                           ("a <!-- b\n# T\n[x](no.md) -->\n", 3), ("a <!-- b\n# T [x](no.md) -->\n", 2), ("# T <!-- b\n[x](no.md) -->\n", 2), ("a <!-- b\n- c [x](no.md) -->\n", 2), ("a <!-- b\n> [x](no.md) -->\n", 2),
                           ("a <!-- b --> c <!-- d\n\n[x](no.md) -->\n", 3), ("| a | b |\n|---|---|\n| c <!-- d | [x](no.md) --> |\n", 3),
                           ("| a |\n|---|\n| c <!-- d |\n| [x](no.md) --> |\n", 4), ("a <!-- b\n```\nc\n```\n[x](no.md) -->\n", 5)):
            with self.subTest(text):
                self.expect(text, [(line, "The link 'no.md' does not exist")])
        for text in ("<!-- a\n\n[x](no.md) -->\n", "   <!-- a\n\n[x](no.md) -->\n", "- <!-- a\n\n  [x](no.md) -->\n", "> <!-- a\n>\n> [x](no.md) -->\n", "text\n<!-- a\n\n[x](no.md) -->\n",
                     "a <!-- b\n2. [x](no.md) -->\n", "> a <!-- b\n> [x](no.md) --> c\n", "| a |\n|---|\n| b <!-- [x](no.md) --> |\n", "a <!-- b -- [x](no.md) --> c\n",
                     "a <!--\n| a | b | c |\n|---|---|\n| [x](no.md) | b |\n-->\n", "a <!-- a | b\n--- | --- | ---\n[x](no.md) -->\n"):  # Not a table: its first rows have different lengths.
            with self.subTest(text):
                self.expect(text)
        for table in ("| a | b |\n|---|---|\n| [x](no.md) | b |\n", "a | b\n---|---\n[x](no.md) | b\n", "| a \\| b | c |\n| :-- | --: |\n| [x](no.md) | b |\n"):
            with self.subTest(table):
                self.expect(f"a <!--\n{table}-->\n", [(4, "The link 'no.md' does not exist")])

    def test_escaped_parentheses_in_an_address(self):
        self.expect("[x](docs/a\\(1\\).md)\n")

    def test_address_that_cannot_be_parsed_does_not_stop_the_check(self):
        code, out, err = 0, "", ""
        path = self.folder / "README.md"
        path.write_bytes(b"[x](http://[host)\n\n[y](no.md)\n")
        code, out, err = self.run_main(path)
        self.assertEqual(code, 1)
        self.assertIn("README.md:3: error: The link 'no.md' does not exist", out)


    def test_definition_with_other_words_is_text(self):
        self.expect("[1]: Smith, J. (2020). A paper about things.\n\n[Tip]: use the flag.\n\n[Note]: This text (is no title) at all\n\n[k]: docs/no.md \"t\" x\n")
        self.expect("[a]: no1.md\n[b]: no2.md 'title'\n[c]: no3.md (title)  \n[d]: no4.md\n  \"a title\n  of two lines\"\n[e]: no5.md\nand text\n", [
            (n, f"The link 'no{i}.md' does not exist") for i, n in enumerate((1, 2, 3, 4, 7), 1)])

    def test_definition_inside_a_paragraph_is_text(self):
        self.expect("text\n[a]: no1.md\n\n# T\n[b]: no2.md\n\n- text\n- [c]: no3.md\n\ntext\n> [d]: no4.md\n",
                    [(5, "'no2.md'"), (8, "'no3.md'"), (11, "'no4.md'")])

    def test_address_on_the_next_line_and_titles_with_escaped_quotes(self):
        self.expect("[r]:\n  docs/none7.md\n\n[z](docs/nope11.md \"a \\\"b\\\" c\")\n\n[z](\n  docs/nope12.md\n  'a \\' b')\n\n[z](docs/nope13.md (a \\) b))\n\n[z](\n\ndocs/text.md)\n",
                    [(1, "The link 'docs/none7.md' does not exist"), (4, "The link 'docs/nope11.md' does not exist"),
                     (6, "The link 'docs/nope12.md' does not exist"), (10, "The link 'docs/nope13.md' does not exist")])

    def test_address_with_a_space(self):
        report = self.expect("See [read the guide](docs/my page.md).\n\n![x](img/a b.png)\n[![x](a b.png)](docs)\n[t](docs/my page.md \"title\") [u](#My heading) [v](https://example.com/a b)\n", [
            (1, ""), (3, ""), (4, ""), (5, ""), (5, ""), (5, "")])
        self.assertEqual([row["message"] for row in report["errors"]], [
            "GitHub shows [read the guide](docs/my page.md) as text, because the address has a space. Write docs/my%20page.md",
            "GitHub shows ![x](img/a b.png) as text, because the address has a space. Write img/a%20b.png",
            "GitHub shows ![x](a b.png) as text, because the address has a space. Write a%20b.png",
            "GitHub shows [t](docs/my page.md) as text, because the address has a space. Write docs/my%20page.md",
            "GitHub shows [u](#My heading) as text, because the address has a space. Write #my-heading",
            "GitHub shows [v](https://example.com/a b) as text, because the address has a space. Write https://example.com/a%20b"])
        self.expect("[guide](my page.md)\n", warnings=[(1, "Write my%20page.md if this is a link")])
        self.expect("[a](and other words) [b](see it, e.g. app.js) [c](either/or, as you like) \\[d](docs/my page.md) `[e](docs/my page.md)` f[0](x, y)\n")

    def test_links_with_every_form_of_a_title(self):
        text = ("See [the site](https://example.com 'Example site').\n\n[sec](#titles 'Go up') ![Shot](/p.png 'Screen shot') [g](./docs/guide.md 'Read this')\n\n"
                "[a](https://example.com (Example)) [b](https://example.com (Example two)) [c](./docs/guide.md 'it\\'s') [d](./docs/guide.md 'a (b) c')\n\n"
                "[![Build](https://img.example.com/b.svg 'Build status')](https://ci.example.com 'CI page') [e](./docs/guide.md\t'tab')\n\n"
                "[f](https://example.com/a(b(c)d)e 'title') [g](<./docs/a b.md> 'title') [h](<./docs/a b.md> (title)) [i](./docs/a\\(1\\).md 'title x')\n\n"
                "[j [k] l](./docs/guide.md 'T t') [m \\] n](./docs/guide.md 'T t') [o](./docs/guide.md \"see [p](./d e.md) and [q][r]\")\n\n"
                "a <img alt=\"[s](./d e.md) [t](no.md) [u][v]\" src=\"p.png\"> and [docs](./see docs/)\n\n[docs]: docs\n\n## Titles\n")
        report = self.expect(text)
        self.assertEqual(report["checked"], {"links": 12, "pictures": 2, "web addresses (not opened)": 6})

    def test_cure_for_an_address_with_a_space_is_a_working_link(self):
        for address, cure in {"./docs/a b.md 'The title'": "./docs/a%20b.md", "./docs/a b.md (Title)": "./docs/a%20b.md", "docs/a b.md \"t\"": "docs/a%20b.md",
                              ".\\docs\\a b.md": "./docs/a%20b.md", "#My heading 'up'": "#my-heading", "#My heading (up)": "#my-heading",
                              "https://example.com/a b 'c d'": "https://example.com/a%20b", "https://example.com/a (b c) d": None}.items():
            with self.subTest(address):
                message = self.expect(f"[x]({address})\n\n## My heading\n", [(1, "")] if cure else ())["errors"][0:1]
                if cure:
                    self.assertRegex(message[0]["message"], r"as text, because the address has a space\. Write \S+\Z")
                    self.assertEqual(message[0]["message"].rpartition(" ")[2], cure)
                    self.expect(f"[x]({cure})\n\n## My heading\n")
        report = self.expect("[x](./docs/guide.md 'it's')\n", [(1, "")])
        self.assertEqual(report["errors"][0]["message"],
                         "GitHub shows [x](./docs/guide.md 'it's') as text, because the words after the address are not a title. Write ./docs/guide.md")

    def test_link_with_a_wrong_title(self):
        why = "as text, because the words after the address are not a title. Write"
        text = ("[a](docs/guide.md 'Don't miss')\n\n[b](./docs/guide.md \"the \"big\" one\")\n\n[c](docs/guide.md \"t\" x)\n\n![d](p.png \"a \"b\" c\")\n\n"
                "[e](https://example.com \"b \"c\" d\")\n\n[f](#t \"b \"c\" d\")\n")
        self.assertEqual([(row["line"], row["message"]) for row in self.report(text)["errors"]], [
            (1, f"GitHub shows [a](docs/guide.md 'Don't miss') {why} docs/guide.md"), (3, f"GitHub shows [b](./docs/guide.md \"the \"big\" one\") {why} ./docs/guide.md"),
            (5, f"GitHub shows [c](docs/guide.md \"t\" x) {why} docs/guide.md"), (7, f"GitHub shows ![d](p.png \"a \"b\" c\") {why} p.png"),
            (9, f"GitHub shows [e](https://example.com \"b \"c\" d\") {why} https://example.com"), (11, f"GitHub shows [f](#t \"b \"c\" d\") {why} #t")])
        report = self.expect("[a](guide.md 'Don't miss')\n\n[b](LICENSE.md \"the \"big\" one\") [c](either/or \"a\" b)\n", warnings=[(1, ""), (3, ""), (3, "")])
        self.assertEqual([row["message"] for row in report["warnings"]], [
            f"GitHub shows [a](guide.md 'Don't miss') {why} guide.md if this is a link", f"GitHub shows [b](LICENSE.md \"the \"big\" one\") {why} LICENSE.md if this is a link",
            f"GitHub shows [c](either/or \"a\" b) {why} either/or if this is a link"])

    def test_words_with_quotation_marks_are_no_link(self):
        self.expect("[1] (see \"a\" and \"b\") [1](see \"a\" and \"b\") f(x)[0](a \"b\" c) [2](say 'yes' or 'no') [3](run \"a b\" in ./docs/) [4](a, \"b\" c)\n\n"
                    "[5](docs/guide.md \"a \\\"b\\\" c\") [6](docs/guide.md 'the \"big\" one') [7](docs/guide.md \"it's\")\n")

    def test_footnotes_with_several_paragraphs(self):
        self.expect("Text[^1]\n\n[^1]: A note about it.\n\n    See [more](missing.md).\n\n        [x](code.md)\n\n## T\n\n    [x](code.md)\n",
                    [(5, "The link 'missing.md' does not exist")])

    def test_name_without_a_definition(self):
        report = self.expect("The [API][api-docs] page, [Start][] and\n![logo][Pic].\n\n[![Build][badge]][ci]\n\n[ci]: docs\n",
                             warnings=[(1, ""), (1, ""), (2, "GitHub shows ![logo][Pic] as text"), (4, "GitHub shows ![Build][badge] as text")])
        self.assertEqual([row["message"] for row in report["warnings"][:2]], [
            f"GitHub shows {shown} as text, because no line [{name}]: with an address is on the page. Add that line or put the address in round brackets"
            for shown, name in (("[API][api-docs]", "api-docs"), ("[Start][]", "Start"))])
        self.expect("a[i][j] list[first][second] [1][2] [x][y] tool [--flag][--other] [a|b][name] [][name] [text][^1] [[Page][Name]] [plain] [ ] `[API][api]`\n\n[^1]: Note\n")

    def test_drive_letters_and_backslashes(self):
        self.expect("[x](C:/docs/a.md)\n[x](file:///docs/a.md)\n[x](docs\\guide.md)\n<a href=\"docs\\guide.md\">x</a>\n[x](docs%5Cguide.md)\n", [
            (1, "The link 'C:/docs/a.md' leads to a file of one computer"), (2, "The link 'file:///docs/a.md' leads to a file of one computer"),
            *((n, "has a backslash. Write / in every address") for n in (3, 4, 5))])


class Above(CheckCase):
    """Addresses that lead above the top folder. GitHub reads them below github.com/OWNER/REPO/blob/BRANCH/."""

    @staticmethod
    def forms(what, addresses):
        return "\n".join(f"{'!' * (what == 'picture')}[x]({address})  " for address in addresses)

    def expect_from_git(self, what, name, fine=(), wrong=(), unknown=()):
        """With an answer of git. fine: not opened. wrong: an error. unknown: not opened, with a warning. None of them counts as checked."""
        def git(folder, *args, **options):
            return {"rev-parse": os.fsencode(str(self.folder)), "ls-files": b""}.get(args[0])

        message = "leads out of the repository and does not work on GitHub. Use a path inside the repository"
        with mock.patch.object(readme_check.core, "git", git):
            report = self.expect(self.forms(what, [*fine, *wrong, *unknown]), [
                (number, f"The {what} {address!r} {message}") for number, address in enumerate(wrong, len(fine) + 1)], [
                (number, f"The {what} {address!r} leads out of the repository, and md-viz knows no page {address.split('/')[2]!r} of a repository on GitHub")
                for number, address in enumerate(unknown, len(fine) + len(wrong) + 1)], name=name)
        self.assertEqual(report["checked"], {"links": 0, "pictures": 0, "web addresses (not opened)": len(fine) + len(unknown)})

    def test_one_step_up_is_the_name_of_a_branch(self):
        self.expect_from_git("link", "README.md", ["../main/p.png", "../main/docs/guide.md#two", "../v1/docs", "/../main/p.png"],
                             ["../nothing-there.md", "..", "../", "../main", "../main/no.md", "../docs/guide.md", "/../p.png",
                              "../main/C:/Windows"])
        self.expect_from_git("picture", "README.md", ["../main/p.png"], ["../out.png", "../main/no.png"])

    def test_a_folder_with_the_name_of_the_repository_is_a_branch_too(self):
        self.expect_from_git("link", "README.md", [f"../{self.folder.name}/p.png"], [f"../{self.folder.name}", f"../{self.folder.name}/no.md"])

    def test_two_steps_up_is_a_page_of_the_repository(self):
        self.expect_from_git("link", "README.md", ["../..", "../../", "../../issues", "../../issues/new?labels=bug", "../../actions/workflows/ci.yml",
                                                   "docs/../../../releases/latest", "../main/../../wiki", "../../fork", "../../generate", "../../find/main"],
                             ["../../docs/setup.md", "../../docs", "../../p.png", "../../no.md"], ["../../Issues", "../../new-page", "../../workflows/CI"])
        self.expect_from_git("picture", "README.md", ["../../actions/workflows/ci.yml/badge.svg", "../../workflows/CI/badge.svg", "../../raw/main/p.png",
                                                      "../../blob/main/p.png?raw=true", "../../releases/download/v1/p.png"],
                             ["../..", "../../issues", "../../p.png", "../../new-page"])

    def test_three_steps_up_is_another_repository(self):
        self.expect_from_git("link", "README.md", ["../../..", "../../../other", "../../../../person/repository"])
        self.expect_from_git("picture", "README.md", ["../../../other/raw/main/p.png"])

    def test_steps_are_counted_from_the_top_folder(self):
        self.expect_from_git("link", "docs/README.md", ["../../../issues", "../../main/p.png", "../../../../other"], ["../../issues", "../../p.png"])

    def test_without_git_the_disk_is_asked(self):
        warning = "leads above the folder of the page, and nothing is there. Git gives no answer here"
        report = self.expect("[x](../p.png) ![x](../p.png) [x](../../../issues)\n\n[x](../no.md)\n\n![x](../../issues)\n", warnings=[
            (3, f"The link '../no.md' {warning}"), (5, f"The picture '../../issues' {warning}")], name="docs/README.md")
        self.assertEqual(report["checked"], {"links": 1, "pictures": 1, "web addresses (not opened)": 1})


class Html(CheckCase):
    def test_markdown_inside_html_is_text(self):
        put = "put an empty line before it"
        for text, line, shown, cure in (
            ("<p>[raw](nothing.md)</p>\n", 1, "the link '[raw](nothing.md)'", f"Use <a> or {put}"),
            ("<div>\n<b>a</b>\n![x](no.png)\n</div>\n", 3, "the picture '![x](no.png)'", f"Use <img> or {put}"),
            ("</details>\n[raw][k]\n\n[k]: docs\n", 2, "the link '[raw][k]'", f"Use <a> or {put}"),
            ("<p>\n<i>x</i> **bold** and\n**more**\n</p>\n", 2, "the stars of '**bold**' (and 1 more lines)", f"Use <b> or {put}"),
            ("<details><summary>a</summary>\n```sh\n[x](no.md)\n```\n</details>\n", 2, "the code fence '```sh' (and 2 more lines)", "Put an empty line before it"),
            ("<details><summary>a</summary>\nsrc/\n\u251c\u2500\u2500 a.py\n\u2514\u2500\u2500 b.py\n</details>\n", 3,
             "the file tree '\u251c\u2500\u2500 a.py' (and 1 more lines)", "Put an empty line and a code fence before it"),
            ("<details><summary>a</summary>\n- one\n- two\n</details>\n", 2, "the list item '- one' (and 1 more lines)", "Put an empty line before it"),
            ("<details><summary>a</summary>\n## Title\n</details>\n", 2, "the heading '## Title'", "Put an empty line before it"),
            ("<div>\n| a | b |\n|---|---|\n</div>\n", 3, "the table '|---|---|'", "Put an empty line before it"),
        ):
            with self.subTest(text):
                report = self.expect(text, warnings=[(line, "")])
                self.assertEqual(report["warnings"][0]["message"], f"GitHub shows {shown} as text, because Markdown is not read inside HTML. {cure}")

    def test_html_without_markdown(self):
        self.expect("<p align=\"center\">\n  <a href=\"docs\">a</a>\n  - <a href=\"docs\">b</a>\n  - <a href=\"docs\">c</a>\n</p>\n\n<div>\n<code>[x](no.md)</code> `**a**` <!-- [x](no.md) -->\n"
                    "2 ** 3, a[0](b) and 5 - 3\n<img src=\"p.png\"\n  alt=\"**a** [x](no.md)\">\n</div>\n\n<div>\n\n[x](docs) **a**\n\n</div>\n")


class Disk(CheckCase):
    """Nothing outside the repository is asked for, whatever the page says."""
    FOREIGN = ["//host.example/share/x.svg", "\\\\host.example\\share\\x.svg", "%5C%5Chost.example%5Cshare%5Cx.svg", "%2F%2Fhost.example/share/x.svg",
               "/\\host.example/share/x.svg", "C:/Windows/x.svg", "C:\\Windows\\x.svg", "C%3A/Windows/x.svg", "/C:/Windows/x.svg", "file://host.example/share/x.svg",
               "../../outside/x.svg", "../x.svg", "docs/../../x.svg", "..\\x.svg", "/../x.svg", "//host.example/share/x.md#two", "../x.md#two"]
    FORMS = ["{}", "![a]({})", "![a](<{}>)", "[a]({})", "[a][k] ![a][k]\n\n[k]: {}", '<img src="{}" alt="a">', '<a href="{}">a</a>', "<{}>", "`{}`", "[a]({} b.svg)",
             '<picture><source media="(prefers-color-scheme: dark)" srcset="{0} 1x, {0} 2x"><img src="good.svg" alt="a"></picture>', "<p>\n![a]({})\n</p>"]

    def setUp(self):
        """Git says where the repository begins, and names no file that it ignores."""
        answers = {"rev-parse": os.fsencode(str(self.folder)), "ls-files": b""}
        patch = mock.patch.object(readme_check.core, "git", lambda folder, *args, **options: answers.get(args[0]))
        patch.start()
        self.addCleanup(patch.stop)

    @contextlib.contextmanager
    def watched(self):
        """Every path that is asked for outside of the folder. Such a call gets no answer.

        Three kinds of calls have nothing to do with the page: on Linux and macOS realpath() asks whether a folder above is a link,
        a folder above may hold .git, and argparse looks for its translations next to Python."""
        asked, home = [], os.path.normcase(str(self.folder))
        python = tuple(os.path.normcase(folder) + os.sep for folder in (sys.prefix, sys.base_prefix))

        def watch(real, kind):
            def call(path, *args, **options):
                name = os.path.normcase(os.path.normpath(os.path.join(str(self.folder), os.fsdecode(path)))) if not isinstance(path, int) else home
                folder = os.path.dirname(name) if os.path.basename(name) == ".git" else name
                above = kind in ("lstat", "stat", "readlink", "islink") and home.startswith(folder.rstrip(os.sep) + os.sep) and (kind != "stat" or folder != name)
                if name != home and not name.startswith((home + os.sep, *python)) and not above:
                    asked.append(name)
                    raise FileNotFoundError(name)
                return real(path, *args, **options)
            return call

        with contextlib.ExitStack() as stack:
            for owner, names in ((os, "stat lstat listdir scandir readlink open"), (os.path, "exists isfile isdir islink realpath"), (builtins, "open"), (io, "open"),
                                 (Path, "stat lstat exists is_file is_dir is_symlink open read_bytes read_text iterdir resolve")):
                for name in names.split():
                    stack.enter_context(mock.patch.object(owner, name, watch(getattr(owner, name), name)))
            yield asked

    def test_addresses_outside_the_repository(self):
        old = self.folder / "old.md"
        for form in self.FORMS:
            text = "\n\n".join(form.replace("{0}", "{}").replace("{}", address).replace("[k]", f"[k{i}]") for i, address in enumerate(self.FOREIGN))
            for before, now in ((text, text), ("# T\n", text), (text, "# T\n")):
                with self.subTest(form, now=now[:20]):
                    old.write_text(before, encoding="utf-8")
                    page = self.folder / "README.md"
                    page.write_text(now, encoding="utf-8")
                    with self.watched() as asked:
                        _, out, err = self.run_main(page, "--since", old)
                    self.assertEqual((asked, err), ([], ""))
                    self.assertIn("README.md: ", out)

    def test_without_git_only_the_names_above_are_looked_for(self):
        asked, page = set(), self.folder / "README.md"
        page.write_text("\n\n".join(f"[a]({address}) ![a]({address})" for address in [*self.FOREIGN, "../C%3A/x", "../%2F%2Fhost/x"]),
                        encoding="utf-8")
        with mock.patch.object(readme_check.core, "git", return_value=None), mock.patch.object(Path, "exists", lambda path: asked.add(str(path))):
            self.run_main(page)
        above = "../../outside/x.svg", "../x.svg", "../x.md", "../C:/x", "../host/x"
        self.assertEqual(asked, {os.path.normpath(f"{self.folder}/{name}") for name in above})

    def test_encoded_way_to_another_computer(self):
        for address in ("C%3A/Windows/x.svg", "%2F%2Fhost.example/share/x.svg"):
            if os.name == "nt" or address[0] == "%":
                self.expect(f"[a]({address})\n", [(1, f"The link {address!r} leads to a file of one computer. Use a path inside the repository")])

    def test_the_watch_sees_a_call(self):
        with self.watched() as asked:
            for call in (os.stat, os.lstat, os.listdir, open, os.path.isfile, lambda name: Path(name).is_file(), lambda name: Path(name).read_bytes()):
                for name in ("//host.example/share/x", str(self.folder.parent / "x")):
                    with contextlib.suppress(OSError):
                        call(name)
            self.assertEqual(len(asked), 14)
            for call in (os.listdir, os.stat, lambda name: Path(name).exists()):  # Only the question whether it is a link is free.
                with contextlib.suppress(OSError):
                    call(self.folder.parent)
            self.assertEqual(len(asked), 17)
            os.path.islink(self.folder.parent)
        self.assertEqual(len(asked), 17)

    def test_pictures_inside_an_svg(self):
        for address in self.FOREIGN:
            (self.folder / "holder.svg").write_text(svg(f'<image href="{address}"/>'), encoding="utf-8")
            page = self.folder / "README.md"
            page.write_text(themed("holder.svg"), encoding="utf-8")
            with self.subTest(address), self.watched() as asked:
                code, out, err = self.run_main(page, "--since", page)
                self.assertEqual((code, asked, err), (1, [], ""))
                self.assertIn("holder.svg: The SVG loads something from outside", out)

    def test_symbolic_link_that_leaves_the_repository(self):
        real, home = os.readlink, str(self.folder)
        for lead, warned in (("//host.example/share", True), ("../../x", True), ("/x", True), ("docs", False), ("./docs/../docs", False)):
            def readlink(path, *args, **options):
                return lead if str(path) == os.path.join(home, "src") else real(path, *args, **options)
            with self.subTest(lead), mock.patch.object(os, "readlink", readlink):
                self.expect("[x](src/app.py)\n", warnings=[
                    (1, "The link 'src/app.py' goes through a symbolic link that leaves the repository, so it is not checked")] if warned else ())


class Anchors(CheckCase):
    def check_names(self, text, exist=(), absent=()):
        """Links to the page itself: the first ones have to lead to a heading, the others not."""
        page = self.folder / "anchors.md"
        page.write_bytes(text.encode("utf-8"))
        names = [*exist, *absent]
        report = self.report("".join(f"[x](anchors.md#{quote(name)})\n" for name in names))
        missing = [names[row["line"] - 1] for row in report["errors"] if row["message"].startswith("No heading for ")]
        self.assertEqual(len(missing), len(report["errors"]), report)
        self.assertEqual(missing, list(absent))

    def test_headings_get_the_anchors_of_github(self):
        for source, anchor in {
            "## What's new? (v1.2)": "whats-new-v12", "## A & B / C": "a--b--c", "## C# ##": "c", "## 100%, really!": "100-really",
            "## `snake_case` and __init__": "snake_case-and-init", "## x_y_z *emph* **bo**ld": "x_y_z-emph-bold", "## 2 * 3 * 4": "2--3--4",
            "## ~~old~~ new": "old-new", "## \\*star\\*": "star", "## [Link](https://example.com/a_(b)) end": "link-end", "## [Ref][k] end": "ref-end",
            "## \U0001f680 Features": "-features", "## \u26a0\ufe0f Warning": "\ufe0f-warning", "## :sparkles: Shiny": "sparkles-shiny",
            "## 한국어 설명, 둘": "한국어-설명-둘", "## Über ÄÖ": "über-äö", "## Q&amp;A": "qa", "## a <kbd>b</kbd> c": "a-b-c",
            "Setext\n======": "setext", "Two\n---": "two", "> ## Quoted": "quoted", "- ## Listed": "listed", "###### Six": "six", " ## Moved": "moved",
            "<h2 align=\"center\">HTML <b>head</b></h2>": "html-head",
            # The next ones come from headings and anchors that github.com shows.
            "### `Assign<T, U>`": "assignt-u",
            "## The `<picture>` element": "the-picture-element",
            "#### Notice <!-- omit in toc -->": "notice-",
            "## Contributors ![a](https://example.com/a.svg)": "contributors-",
            "## Phase \u2163": "phase-\u2173",
        }.items():
            with self.subTest(source):
                self.check_names(source + "\n", [anchor], [anchor + "-1", "x" + anchor])

    def test_no_heading(self):
        self.check_names("#hashtag\n\n####### seven\n\n```\n# code\n```\n\n    # indented\n\n\\# escaped\n\n<!--\n# comment\n-->\n\n| cell |\n|---|\n\ntext\n\n---\n",
                         absent=["hashtag", "seven", "code", "indented", "escaped", "comment", "cell", "text"])

    def test_repeated_headings_are_numbered(self):
        self.check_names("# Foo\n\n## foo\n\n<h2>FOO</h2>\n\n## bar\n", ["foo", "foo-1", "foo-2", "bar"], ["foo-3", "foo-0", "bar-1"])

    def test_number_that_is_taken_is_not_given_twice(self):
        # The third heading gets foo-1-1 on GitHub (test fixtures of github-slugger).
        self.check_names("# foo\n\n# foo\n\n# foo 1\n", ["foo", "foo-1", "foo-1-1"], ["foo-2"])

    def test_number_that_a_heading_has_by_itself_is_skipped(self):
        self.check_names("# foo 1\n\n# foo\n\n# foo\n", ["foo-1", "foo", "foo-2"], ["foo-3"])

    def test_id_and_name_attributes(self):
        self.check_names("<a id=\"One\"></a>\n\ntext <a name='two'></a>\n\n<div id=three>\n</div>\n\n```\n<a id=\"four\">\n```\n",
                         ["one", "two", "three"], ["four"])

    def test_attribute_in_a_code_span_is_no_anchor(self):
        self.check_names("Write `<a id=\"code\">` first\n", absent=["code"])

    def test_links_to_headings(self):
        self.expect("# First part\n\n[x](#first-part) [x](#First-Part) [x](#user-content-first-part) <a href=\"#first-part\">x</a>\n"
                    "[x](#frist-part)\n<a href=\"#second\">x</a>\n[x](docs/guide.md#two) [x](docs/guide.md#alpha-one)\n[x](docs/guide.md#three)\n"
                    "[x](README.md#nothing)\n\n## 한국어 제목\n\n[x](#한국어-제목) [x](#%ED%95%9C%EA%B5%AD%EC%96%B4-%EC%A0%9C%EB%AA%A9)\n",
                    [(4, "No heading for '#frist-part'. Closest: #first-part"), (5, "No heading for '#second'"),
                     (7, "No heading for 'docs/guide.md#three'. Closest: #two"), (8, "No heading for 'README.md#nothing'")])

    def test_link_to_a_line_of_the_source(self):
        self.expect("[x](docs/guide.md?plain=1#L1) [x](docs/guide.md?plain=1#L1-L3) <a href=\"docs/guide.md?a=b&amp;plain=1#L1C2\">x</a> [x](src/app.py#L10-L20)\n")
        report = self.expect("[x](docs/guide.md#L10-L20)\n[x](docs/guide.md?plain=10#three)\n", [(1, ""), (2, "No heading for 'docs/guide.md?plain=10#three'. Closest: #two")])
        self.assertEqual(report["errors"][0]["message"], "No heading for 'docs/guide.md#L10-L20'. For a line of the source write ?plain=1#L10-L20")

    def test_linked_file_that_is_not_utf8(self):
        (self.folder / "notes.md").write_bytes(b"# T\n\n# Caf\xe9\n")
        report = self.expect("# T\n\n[n](notes.md#caf) [n](notes.md)\n[n](notes.md#t)\n\n[x](no.md)\n", [(6, "The link 'no.md' does not exist")], [(3, ""), (4, "")])
        self.assertEqual(report["warnings"][0]["message"], "The link 'notes.md#caf': The headings of notes.md are not checked. "
                                                           "The file is not saved as UTF-8 (line 3). Save it again as UTF-8")
        (self.folder / "latin.svg").write_bytes(b"<svg>\xe9</svg>")
        self.expect(themed("latin.svg"), [(1, "latin.svg: The file is not saved as UTF-8 (line 1)")])
        page = self.folder / "latin.md"
        page.write_bytes(b"\xe9\n")
        code, out, err = self.run_main(page, self.folder / "README.md")  # It does not hide what the other page has.
        self.assertEqual((code, err, out.splitlines()[0]), (1, "", f"{page}:1: error: The file is not saved as UTF-8 (line 1). Save it again as UTF-8"))
        self.assertIn("README.md:1: error: latin.svg: The file is not saved", out)

    def test_link_to_the_top_of_the_page(self):
        # Browsers go to the start of the page for #top, and many READMEs end with such a link.
        self.expect("# T\n\n<a href=\"#top\">Back to top</a>\n")

    def test_link_to_the_readme_itself(self):
        # GitHub puts <div id="readme"> around a README, and <div id="file"> around other files.
        text = "# T\n\n<a href=\"#readme\">top</a> [x](#README) [x](?tab=MIT-1-ov-file#readme) [x](README.md#readme)\n"
        self.expect(text)
        self.expect(text.replace("README.md", ""), name="docs/ReadMe.markdown")
        self.expect("# T\n\n[x](#readme)\n", [(3, "No heading for '#readme'")], name="README.ko.md")  # No page shows it as its README.
        self.expect("[x](README.md#readme)\n[x](#readme)\n[x](docs/guide.md#readme)\n[x](README.md#readmes)\n",
                    [(2, "No heading for '#readme'"), (3, "No heading for 'docs/guide.md#readme'"), (4, "No heading for 'README.md#readmes'")], name="other.md")

    def test_address_of_number_signs_only(self):
        self.expect("# T\n\n[320 kbps](## \"1000 bits/sec\") [x](# \"a\") [x](###)\n[x](##t)\n[x](docs/guide.md##)\n",
                    [(4, "No heading for '##t'. Closest: #t"), (5, "No heading for 'docs/guide.md##'")])


class Pictures(CheckCase):
    def test_alt_text(self):
        self.expect("![](p.png)\n\n![ ](q.png)\n\n<img src=\"p.png\">\n\n<img src=\"p.png\" alt=\"\">\n\n![x](p.png)\n", warnings=[
            (1, "The picture 'p.png' has no alt text"), (3, "The picture 'q.png' has no alt text"), (5, "The picture 'p.png' has no alt text")])

    def test_dark_version(self):
        self.expect(themed("good.svg"))
        message = "good.svg has no version for the dark theme"
        self.expect("text\n\n![x](good.svg)\n", warnings=[(3, message)])
        self.expect('<picture><source media="(prefers-reduced-motion: reduce)" srcset="p.png"><img src="good.svg" alt="x"></picture>\n', warnings=[(1, message)])
        self.expect(themed("good.svg") + '\n<img src="good.svg" alt="x">\n', warnings=[(3, message)])
        self.expect('<picture><source media="(prefers-color-scheme: light)" srcset="good.svg"><img src="good.svg" alt="x"></picture>\n', warnings=[(1, message)])
        # A badge is too small to need one.
        (self.folder / "badge.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="90" height="20"/>', encoding="utf-8")
        self.expect("![x](badge.svg)\n")

    def test_small_text_on_a_phone(self):
        self.expect("\n" + themed("small.svg"), warnings=[(2, "On a phone the smallest text of small.svg is 6.7 px high. Use larger text")])

    def test_text_size_with_styles_scales_and_a_given_width(self):
        self.expect(themed("styled.svg"), warnings=[(1, "the smallest text of styled.svg is 6.7 px high")])
        self.expect(themed("scaled.svg"))  # 20 px in a picture that is drawn twice as large.
        self.expect(themed("good.svg").replace('alt="x"', 'alt="x" width="160"'), warnings=[(1, "the smallest text of good.svg is 5.0 px high")])

    def test_picture_that_only_phones_get(self):
        for phone, desktop, warnings in (("good.svg", "small.svg", []), ("small.svg", "good.svg", [(1, "the smallest text of small.svg is 6.7 px high")])):
            with self.subTest(phone):
                self.expect(themed(desktop).replace("<source", f'<source media="(max-width: 600px)" srcset="{phone}"><source', 1), warnings=warnings)

    def test_width_from_which_a_picture_is_for_phones(self):
        for width, warnings in ((390, []), (389, [(1, "the smallest text of small.svg is 6.7 px high")])):
            with self.subTest(width):
                self.expect(themed("small.svg").replace("<source", f'<source media="(max-width: {width}px)" srcset="good.svg"><source', 1), warnings=warnings)

    def test_text_in_a_table_with_several_columns(self):
        row = themed("good.svg").strip()
        self.expect(f"| a |\n|---|\n| {row} |\n")
        self.expect(f"| a | b |\n|---|---|\n| {row} | text |\n",
                    warnings=[(3, "the smallest text of good.svg is 5.6 px high. Use larger text or give the picture a line of its own")])

    def test_text_in_an_html_table_with_several_columns(self):
        # Two pictures next to each other are usually an HTML table.
        cell = f"<td>{themed('good.svg').strip()}</td>"
        self.expect(f"<table><tr>{cell}{cell}</tr></table>\n", warnings=[(1, "is 5.6 px high")] * 2)

    def test_tall_picture(self):
        self.expect(themed("tall.svg"), warnings=[(1, "tall.svg is 761 px high, so readers scroll past the next section")])
        self.expect(themed("tall.svg").replace('alt="x"', 'alt="x" width="600"'))

    def test_unsafe_svg(self):
        self.expect(themed("unsafe.svg") + "\n" + themed("outside.svg") + "\n" + themed("broken.svg"), [
            (1, "unsafe.svg: Forbidden GitHub SVG element: <script>"), (3, "outside.svg: The SVG loads something from outside"),
            (5, "broken.svg: Not valid XML")])

    def test_unsafe_svg_for_the_dark_theme(self):
        self.expect(themed("good.svg", "unsafe.svg"), [(1, "unsafe.svg: Forbidden")])

    def test_picture_with_a_reference(self):
        self.expect("![x][k]\n\n[k]: unsafe.svg\n", [(1, "unsafe.svg: Forbidden")])

    def test_numbers_in_a_table_and_in_a_picture(self):
        text = themed("numbers.svg") + "\n"
        self.expect(text + TABLE, warnings=[(1, "The table on line 3 repeats the numbers of numbers.svg")])
        self.expect(text + f"<details><summary>Numbers</summary>\n\n{TABLE}\n</details>\n")
        self.expect(text + TABLE.replace("| 5 | 6 |", "| 7 | 8 |"))
        self.expect(text + f"<details><summary>Other</summary>\n</details>\n\n{TABLE}", warnings=[(1, "The table on line 6 repeats")])


class PyPI(CheckCase):
    """PyPI shows the README of a project too, but no picture with a relative address."""
    PAGE = ('# T\n\n![a](https://example.com/a.png)\n\n![a](p.png)\n\n<img src="/q.png" alt="a"> <img src="data:image/png;base64,x" alt="a">\n\n'
            '<img src="//example.com/a.png" alt="a">\n')
    BUILD = '[build-system]\nrequires = ["hatchling"]\n'

    def warned(self, project, text, page=PAGE, name="README.md"):
        file = self.folder / project
        file.write_text(f"{text}\n{self.BUILD}" if project == "pyproject.toml" else text, encoding="utf-8")
        self.addCleanup(lambda: file.unlink() if file.exists() else None)
        rows = self.report(page, name)["warnings"]
        file.unlink()
        return [(row["line"], row["message"]) for row in rows]

    def test_page_that_a_project_names(self):
        for project, text in (
            ("pyproject.toml", '[project]\nname = "x"\nreadme = "README.md"\n'), ("pyproject.toml", "readme = './README.md'"),
            ("pyproject.toml", 'readme = {file = "README.md", content-type = "text/markdown"}\n'), ("pyproject.toml", 'readme.file = "README.md"\n'),
            ("setup.cfg", "[metadata]\nlong_description = file: README.md\n"), ("setup.cfg", "long_description = file: NEWS.md, README.md\n"),
            ("setup.py", 'setup(long_description=open("README.md").read())\n'), ("setup.py", "text = (HERE / 'README.md').read_text()\n"),
        ):
            with self.subTest(text):
                self.assertEqual(self.warned(project, text), [(5, f"{project} makes this page the description of a package. 2 pictures have a relative "
                                                                  "address, which PyPI does not show. If you publish the package there, use a full "
                                                                  "address that begins with https://raw.githubusercontent.com/")])
        (line, message), = self.warned("setup.py", 'open("README.md")', "[![a](p.png)](docs)\n")
        self.assertEqual((line, ". 1 picture has a relative address" in message), (1, True))

    def test_page_that_no_project_names(self):
        for project, text in (
            ("pyproject.toml", '[project]\nname = "x"\n'), ("pyproject.toml", '# readme = "README.md"\n'), ("pyproject.toml", 'readme = "docs/README.md"\n'),
            ("pyproject.toml", 'readme = "README.rst"  # not "README.md"\n'), ("pyproject.toml", 'include = ["README.md"]\n'),
            ("setup.cfg", "long_description = file: docs/README.md\n"), ("setup.cfg", "long_description = file: README.md.txt\n"),
            ("setup.py", 'setup(data_files=["README.md"])\n'), ("setup.py", '# open("README.md")\n'), ("setup.py", 'open("README.rst")\n'),
            ("setup.py", 'open("README.md", "w").write(text)\n'),
            ("setup.py", 'text = open("README.md").read().replace("p.png", "https://raw.githubusercontent.com/o/r/main/p.png")\n'),
            ("setup.py", 'text = re.sub("p.png", "https://github.com/o/r/raw/main/p.png",\nopen("README.md").read())\n'),
            ("setup.py", 'text = open("README.md").read()\ntext = "https://raw.githubusercontent.com/o/r/main/docs/".join(text.split("docs/"))\n'),
        ):
            with self.subTest(text):
                self.assertEqual(self.warned(project, text), [])
        self.assertEqual(self.warned("pyproject.toml", 'readme = "README.md"\n', self.PAGE, "docs/README.md"), [])
        self.assertEqual(self.warned("pyproject.toml", 'readme = "README.md"\n', "![a](https://example.com/a.png) [a](p.png)\n"), [])

    def test_project_that_is_not_published_or_writes_full_addresses(self):
        for more, count in (
            ("[tool.uv]\npackage = true\n", 1), ("# package = false\n", 1), ('classifiers = [\n  # "Private :: Do Not Upload",\n]\n', 1),
            ('[project.urls]\nLogo = "https://raw.githubusercontent.com/o/r/main/p.png"\n', 1),  # A link does not change the page.
            ('classifiers = ["Private :: Do Not Upload"]\n', 0), ('classifiers = ["Programming Language :: C#", "Private :: Do Not Upload"]\n', 0), ('classifiers = [\n  "Private :: x",\n]\n', 0), ("[tool.uv]\npackage = false\n", 0),
            ("[tool.poetry]\n  package-mode=false\n", 0), ("[tool.pdm]\ndistribution = false\n", 0),
        ):
            with self.subTest(more):
                self.assertEqual(len(self.warned("pyproject.toml", 'readme = "README.md"\n' + more)), count)
        self.assertEqual(self.warned("setup.py", 'open("README.md")\nclassifiers = ["Private :: x"]'), [])
        for more in ('url = "https://github.com/o/r/blob/main/a.md"\nversion = version.replace("\\n", "")', 'text = text.replace("](", "](https://github.com/o/r/blob/main/")'):
            self.assertEqual(len(self.warned("setup.py", 'text = open("README.md").read()\n' + more)), 1, more)

    def test_program_that_runs_in_its_folder(self):
        """Without a build system it may still be a package, as files-to-prompt on PyPI. Then it has something that only a package needs."""
        self.BUILD = ""
        named = '[project]\nname = "x"\nreadme = "README.md"\nlicense = "MIT"\ndependencies = []\n'
        for more, count in (
            ("", 0), ('[project.urls]\nHomepage = "https://example.com"\n', 0), ("[tool.uv.sources]\n", 0), ("# [build-system]\n", 0),
            ('classifiers = ["Programming Language :: Python :: 3"]\n', 1), ('[project.scripts]\nx = "x:main"\n', 1), ('[project.gui-scripts]\nx = "x:main"\n', 1),
            ("[project.entry-points.llm]\n", 1), ("[tool.setuptools.packages.find]\n", 1), ("[tool.poetry.dependencies]\n", 1), ("[build-system]\n", 1),
        ):
            with self.subTest(more):
                self.assertEqual(len(self.warned("pyproject.toml", named + more)), count)


class LongPages(CheckCase):
    def test_signs_without_a_partner_take_no_time(self):
        for text in ("a <!--" * 10000, "text <!--\n" * 10000, "*a_ " * 20000, "*a " * 20000 + "a* " * 20000):
            started = time.perf_counter()
            self.report(text)
            self.assertLess(time.perf_counter() - started, 5, text[:9])  # Below 0.5 s. With a square of the length it is 8 s or more.

    def test_drawing_with_too_many_groups(self):
        (self.folder / "deep.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9">' + "<g>" * 2000 + "</g>" * 2000 + "</svg>", encoding="utf-8")
        self.expect("![a](deep.svg)\n\n[b](none.md)\n", [(1, "deep.svg: The SVG has too many groups inside each other"), (3, "none.md")])


class Shape(CheckCase):
    def test_long_code_block(self):
        long, short = ("```sh\n" + "x\n" * n + "```\n" for n in (31, 30))
        self.expect("text\n\n" + long + "\n" + short, warnings=[(3, "This code block has 31 lines. Fold it with <details>")])
        self.expect(f"<details><summary>All</summary>\n\n{long}\n</details>\n")
        self.expect(f"<details><summary>All</summary>\n</details>\n\n{long}", warnings=[(4, "31 lines")])
        self.expect(f"```html\n<details>\n```\n\n{long}", warnings=[(5, "31 lines")])

    def test_long_diagram_is_not_a_code_block(self):
        # GitHub draws this block, and a folded diagram is not what the reader needs.
        self.expect("```mermaid\nflowchart TD\n" + "a --> b\n" * 31 + "```\n")

    def test_block_that_ends_with_its_list_item(self):
        self.expect("- ```sh\n  a\n\n" + "text\n" * 31 + "\n```sh\nb\n```\n")
        self.expect("text\n\n- ```sh\n" + "  a\n" * 31 + "\ntext\n", warnings=[(3, "This code block has 32 lines")])

    def test_maps_that_are_not_json(self):
        cannot = "GitHub cannot draw this {} block, because it is not "
        for language, body, message in (
            ("geojson", '{"type":\n  bad}', "valid JSON. Expecting value: line 5, column 3"), ("topojson", "[1]", "an object in { }"),
            ("GeoJSON", '{"a": 1,}', "valid JSON. "), ("geojson", "", "valid JSON. Expecting value: line 4, column 1"),
            ('geojson title="x"', '{"a": NaN}', "valid JSON. NaN is not a value in JSON"), ("geojson", "[" * 100000, "valid JSON. "),
        ):
            with self.subTest(language, body=body[:20]):
                report = self.expect(f"# T\n\n```{language}\n{body}\n```\n", [(3, "")])
                self.assertTrue(report["errors"][0]["message"].startswith(cannot.format(language.split()[0].lower()) + message), report["errors"])
        good = '{"type": "FeatureCollection",\n\n "features": []}'
        listed = good.replace("\n", "\n  ")
        report = self.expect(f"```geojson\n{good}\n```\n\n- ~~~topojson\n  {listed}\n  ~~~\n\n```json\nbad\n```\n\n````md\n```geojson\nbad\n```\n````\n\n    ```geojson\n    bad\n")
        self.assertEqual(report["not_checked"], {})

    def test_diagrams_that_nobody_checked_are_counted(self):
        page = self.folder / "drawn.md"
        end = f"{page}: 0 errors, 0 warnings; checked 0 links, 0 pictures, 0 web addresses (not opened)"
        for text, tail, counts in (
            ("```mermaid\npie\n```\n\n- ```Mermaid\n  pie\n  ```\n", "; 2 Mermaid diagrams not checked (look at them on GitHub)", {"mermaid": 2}),
            ("```math\nx\n```\n", "; 1 math block not checked (look at it on GitHub)", {"math": 1}),
            ("```stl\nx\n```\n```mermaid\npie\n```\n", "; 1 STL model, 1 Mermaid diagram not checked (look at them on GitHub)", {"stl": 1, "mermaid": 1}),
            ("```sh\nmermaid\n```\n\n<!--\n```mermaid\n```\n-->\n", "", {}),
        ):
            with self.subTest(text):
                page.write_bytes(text.encode("utf-8"))
                self.assertEqual(self.run_main(page, "--strict"), (0, f"{end}{tail}\n", ""))
                self.assertEqual(self.report(text)["not_checked"], counts)

    def test_first_word_of_a_mermaid_diagram(self):
        for text in ("graph TD\n  A-->B", "\n  flowchart LR;A-->B", "gitGraph:\n  commit", "stateDiagram-v2\n  [*] --> a", "C4Context",
                     "---\ntitle: x\n---\npie", "%% a remark\n\n%%{init: {'theme': 'dark'}}%%\nsequenceDiagram",
                     "%%{init: {\n  'theme': 'dark'\n}}%%\ngantt", "%%{init: {}}%% mindmap",
                     "  %%{init: {\n    'theme': 'base'\n  }}%%\n  flowchart LR\n    A --> B", "  %%{init: {}}%% graph TD"):
            with self.subTest(text):
                self.assertEqual(self.expect(f"```mermaid\n{text}\n```\n")["not_checked"], {"mermaid": 1})
        lead = "GitHub shows an error in place of this Mermaid diagram, because "
        nothing = "it does not begin with a type of diagram"
        unknown = "md-viz does not know {!r} as a type of Mermaid diagram{}. Look at it on GitHub"  # GitHub may know newer types.
        for text, message in (("sequencediagram", f"{lead}'sequencediagram' is no type of diagram. Closest: sequenceDiagram"),
                              ("---\ntitle: x\n---\nPIE", f"{lead}'PIE' is no type of diagram. Closest: pie"),
                              ("---\ntitle: x\n---", lead + nothing), ("%% graph TD", lead + nothing), ("", lead + nothing),
                              ("flowchrt LR\n  A-->B", unknown.format("flowchrt", ". Closest: flowchart")), ("Sequence", unknown.format("Sequence", ". Closest: sequenceDiagram")),
                              ("sanky-beta", unknown.format("sanky-beta", ". Closest: sankey-beta")),
                              ("venn-beta", unknown.format("venn-beta", "")), ("A --> B", unknown.format("A", ""))):
            with self.subTest(text):
                report = self.report(f"\n```mermaid\n{text}\n```\n")
                self.assertEqual((report["errors"], report["warnings"]), ([], [{"line": 2, "message": message}]))
                self.assertEqual(report["not_checked"], {})

    def test_formulas_between_two_dollar_signs_are_counted(self):
        for text, count in (
            ("$$\nx\n$$\n", 1), ("$$x$$\n", 1), ("a $$x$$ b ($$y$$), $$z$$.\n", 3), ("$$ x $$\n", 1), ("$$a$$ and $$ b $$\n", 2), ("> $$\n> x\n> $$\n", 1), ("- $$x$$\n- a\n", 1),
            ("| $$a$$ | b |\n|---|---|\n| $$x$$ | $$y$$ z |\n", 3), ("## A $$x$$ b\n", 1), ("**$$x$$** a\n", 1), ("<p align=\"center\">\n$$x$$\n</p>\n", 1), ("$$\na $b$ c\n$$\n", 1),
            ("```math\nx\n```\n\n$$\ny\n$$\n\n$$z$$\n", 3), ("$$\nx\n\ny\n$$\n", 0), ("a $x$ b $5 and $6\n", 0), ("`$$x$$` and\n\n```\n$$x$$\n```\n", 0), ("<!-- $$x$$ -->\n", 0),
            ("echo $$ and $$\n", 0), ("a$$x$$ $$y$$b 1$$z$$2\n", 0), ("$$x\n", 0), ("$$$$\n", 0), ("a [$$x$$](docs) b\n", 0), ("a <code>$$x$$</code> b\n", 0), ("$$x `c` y$$\n", 0), ("# $$ x $$\n", 0), ("- $$ x $$\n", 0),
        ):
            with self.subTest(text):
                self.assertEqual(self.report(text)["not_checked"], {"math": count} if count else {})
        page = self.folder / "drawn.md"
        page.write_bytes(b"# T\n\n```math\nx\n```\n\n$$\ny\n$$\n\n$$z$$\n")
        self.assertTrue(self.run_main(page)[1].endswith("; 3 math blocks not checked (look at them on GitHub)\n"))

    def test_three_alerts(self):
        two = "> [!NOTE]\n> a\n\n> [!warning]\n> b\n\n"
        self.expect(two + "```\n> [!TIP]\n```\n\n[!TIP]\n")
        self.expect(two + "> [!TIP]\n> c\n", warnings=[(7, "The page has 3 alerts")])

    def test_marker_errors(self):
        start, end = "<!-- md-viz:start:a -->\n", "<!-- md-viz:end:a -->\n"
        self.expect(f"# T\n\n{start}x\n{end}\n```\n{start}```\n")
        for name, text, line, message in (
            ("open", f"# T\n\n{start}x\n", 3, "The md-viz slot 'a' on line 3 is never closed"),
            ("only end", f"\n{end}", 2, "Unmatched md-viz end on line 2"),
            ("twice", (start + end) * 2, 3, "Nested or duplicate md-viz slot on line 3"),
            ("nested", start + start, 2, "Nested or duplicate md-viz slot on line 2"),
            ("malformed", "a\n\n<!-- md-viz:strat:a -->\n", 3, "Malformed md-viz marker on line 3"),
            ("in a list", f"- a\n\n  {start}", 3, "is inside a list, quotation or footnote"),
        ):
            with self.subTest(name):
                self.expect(text, [(line, message)])

    def test_open_blocks(self):
        self.expect("a\n\n```\ncode\n[x](no.md)\n", [(3, "The code block that opens here never closes")])
        self.expect("a\n\n<!-- b\n\nc\n", [(3, "The HTML comment or raw block that opens here never closes")])


class Bold(CheckCase):
    def test_tildes_beside_stars(self):
        # GitHub looks at the sign or letter behind every ~.
        for text in ("**~~9,900~~**은", "a**~b**c", "a**b~**c", "~~**a(b)**~~", "**~(b)~** c", "a ~**(b)**~ c"):
            with self.subTest(text):
                self.expect(text + "\n")
        for text in ("~~**가(나)**~~다", "a~**(b)**~c", "**~(b)~**c", "**a)~**b", "a**~(b)** c"):
            with self.subTest(text):
                self.expect(text + "\n", warnings=[(1, "GitHub shows the stars")])

    def test_stars_that_github_shows(self):
        for text, line, part in (
            ("# T\n\n**설정(config)**은 여기\n", 3, "은"), ("a\nb **`x`**는 c\n", 2, "는"), ("| a |\n|---|\n| **값(1)**은 |\n", 3, "은"),
            ("- a\n- **b.**c\n", 2, "c"), ("<div>\n**bold**\n</div>\n", 2, "Markdown is not read inside HTML"),
        ):
            with self.subTest(text):
                self.assertIn("GitHub shows the stars", self.expect(text, warnings=[(line, part)])["warnings"][0]["message"])

    def test_bold_text_that_works(self):
        self.expect("**설정**(config)은 **여기** 있고 **값(1)** 은 된다. **a** *b* ***c*** 2 ** 3\n\n**`code`** (**`x`**) and f(\\**options)\n\n`**x(1)**y` \\*\\*a(1)\\*\\*b\n\n"
                    "```\n**a(1)**b\n```\n\n<div>\n\n**bold**\n\n</div>\n\n| **a** | b |\n|---|---|\n")


class CommandLine(CheckCase):
    def test_exit_codes_and_text(self):
        good, warned, wrong = (self.folder / name for name in ("good.md", "warned.md", "wrong.md"))
        good.write_text("# T\n", encoding="utf-8")
        warned.write_text("![](p.png)\n", encoding="utf-8")
        wrong.write_text("\n[x](no.md)\n", encoding="utf-8")
        summary = "checked {} links, {} pictures, 0 web addresses (not opened)\n"
        self.assertEqual(self.run_main(good, "--strict"), (0, f"{good}: 0 errors, 0 warnings; " + summary.format(0, 0), ""))
        shown = f"{warned}:1: warning: The picture 'p.png' has no alt text\n{warned}: 0 errors, 1 warnings; " + summary.format(0, 1)
        self.assertEqual(self.run_main(warned), (0, shown, ""))
        self.assertEqual(self.run_main(warned, "--strict"), (1, shown, ""))
        code, out, err = self.run_main(good, wrong)
        self.assertEqual((code, err), (1, ""))
        self.assertIn(f"{wrong}:2: error: The link 'no.md' does not exist\n{wrong}: 1 errors, 0 warnings; ", out)

    def test_json(self):
        path = self.folder / "report.md"
        path.write_text("\ufeff# T\n\n[x](#t) ![](no.png)\n", encoding="utf-8")
        code, out, err = self.run_main(path, "--json")
        self.assertEqual((code, err), (1, ""))
        report, = json.loads(out)
        self.assertEqual({key: report.get(key) for key in ("file", "errors", "warnings", "checked")}, {
            "file": str(path), "errors": [{"line": 3, "message": "The picture 'no.png' does not exist"}],
            "warnings": [{"line": 3, "message": "The picture 'no.png' has no alt text"}],
            "checked": {"links": 1, "pictures": 1, "web addresses (not opened)": 0}})

    def test_messages_are_sorted_by_line(self):
        self.expect('<img src="no1.png" alt="x">\n\n[x](no2.md)\n\n<a href="no3.md">x</a>\n\n[x](no4.md)\n',
                    [(1, "no1"), (3, "no2"), (5, "no3"), (7, "no4")])

    def test_missing_file_and_folder_do_not_hide_the_others(self):
        wrong, missing, folder = self.folder / "wrong.md", self.folder / "nofile.md", self.folder / "docs"
        wrong.write_text("\n[x](no.md)\n", encoding="utf-8")
        for options in ((), ("--since", wrong)):
            code, out, err = self.run_main(missing, folder, wrong, *options)
            self.assertEqual((code, err), (1, ""))
            self.assertEqual([row for row in out.splitlines() if ": error: " in row], [
                f"{missing}:1: error: This file does not exist. Correct its name",
                f"{folder}:1: error: This is a folder. Name its files, for example {folder.as_posix()}/*.md",
                f"{wrong}:2: error: The link 'no.md' does not exist"])
        self.assertEqual([len(report["errors"]) for report in json.loads(self.run_main(missing, folder, wrong, "--json")[1])], [1, 1, 1])

    def test_pattern_that_the_shell_did_not_expand(self):
        (self.folder / "docs" / "deep.md").write_text("[x](no.md)\n", encoding="utf-8")
        reports = json.loads(self.run_main(self.folder / "docs" / "*.md", "--json")[1])
        self.assertEqual([Path(report["file"]).name for report in reports], sorted(p.name for p in (self.folder / "docs").glob("*.md")))
        self.assertIn("deep.md", [Path(report["file"]).name for report in reports])
        missing = self.folder / "nothing" / "*.md"
        self.assertIn(f"{missing}:1: error: This file does not exist", self.run_main(missing)[1])

    def test_file_that_cannot_be_opened(self):
        page = self.folder / "wrong.md"
        page.write_text("# T\n", encoding="utf-8")
        with mock.patch.object(Path, "read_bytes", side_effect=PermissionError(13, "Permission denied")):
            code, out, err = self.run_main(page)
        self.assertEqual((code, out.splitlines()[0], err), (1, f"{page}:1: error: This file cannot be read. Permission denied", ""))

    def test_real_command_line(self):
        path = self.folder / "real.md"
        path.write_text("[x](없음.md)\n", encoding="utf-8")
        command = [sys.executable, str(SCRIPTS / "readme_check.py")]
        before = sorted(str(p) for p in self.folder.rglob("*"))
        done = subprocess.run([*command, "real.md"], cwd=str(self.folder), capture_output=True, timeout=60, env=dict(os.environ, PYTHONIOENCODING="cp1252"))
        self.assertEqual((done.returncode, done.stderr), (1, b""))
        self.assertIn("real.md:1: error: The link '없음.md' does not exist", done.stdout.decode("utf-8"))
        done = subprocess.run([*command, "absent.md"], cwd=str(self.folder), capture_output=True, timeout=60)
        self.assertEqual((done.returncode, done.stderr), (1, b""))
        self.assertIn(b"absent.md:1: error: This file does not exist", done.stdout)
        self.assertEqual(sorted(str(p) for p in self.folder.rglob("*")), before)


class Since(CheckCase):
    OLD = ("# Tool\n\nIt copies files from one place to another. It never deletes anything at all.\n\n## Install\n\n```sh\npip install tool\n"
           "tool --init\n```\n\n## Limits\n\nThe limit is 4096 files, see [the guide](docs/guide.md).\n")

    def compare(self, new, *args):
        (self.folder / "old.md").write_bytes(self.OLD.encode("utf-8"))
        page = self.folder / "README.md"
        page.write_bytes(new.encode("utf-8"))
        return self.run_main(page, "--since", self.folder / "old.md", *args)

    def test_nothing_is_lost_by_moving_and_folding(self):
        head, install, limits = self.OLD.split("## ")
        code, out, err = self.compare(f"{head}## {limits}\n<details><summary>More</summary>\n\n## {install}\n</details>\n", "--json")
        self.assertEqual((code, err), (0, ""))
        report, = json.loads(out)
        self.assertEqual((report["gone"], report["reworded"]), ([], []))

    def test_lost_parts_are_listed_with_the_line_of_the_old_page(self):
        code, out, err = self.compare("# Tool\n\nIt copies files from one place to another.\n", "--json")
        self.assertEqual((code, err), (0, ""))
        report, = json.loads(out)
        gone = {(row["kind"], row["line"], row["text"]) for row in report["gone"]}
        self.assertEqual(gone, {("heading", 5, "Install"), ("code", 8, "pip install tool"), ("heading", 12, "Limits"),
                                ("number", 14, "4096"), ("link", 14, "docs/guide.md")})
        self.assertEqual([row["lines"] for row in report["gone"] if row["kind"] == "code"], [2])
        self.assertIn({"section": "Tool", "sentences": 1, "of": 2, "texts": ["it never deletes anything at all"]}, report["reworded"])
        self.assertEqual(report["sentences"], {"of": 3, "reworded": 2})
        shown = self.compare("# Tool\n")[1]
        self.assertIn(" sentences in 'Limits'\n  reworded or gone in all: 3 of 3 sentences (100 %)\n", shown)
        self.assertIn("  line 14: link: docs/guide.md\n", shown)
        self.assertIn("  line 8: code: pip install tool and 1 more lines\n", shown)

    def test_numbers_that_are_written_differently_or_drawn_are_not_lost(self):
        self.OLD = "# Tool\n\nThe limit is 4096 files and 1,000 links, not 77.\n"
        report, = json.loads(self.compare("# Tool\n\n![limits](limits.svg)\n\nUp to 1000 links.\n", "--json")[1])
        self.assertEqual([(row["kind"], row["text"]) for row in report["gone"]], [("number", "77")])

    def gone(self, old, new):
        self.OLD = old
        code, out, err = self.compare(new, "--json")
        self.assertEqual(err, "")
        report, = json.loads(out)
        return [(row["kind"], row["line"], row["text"]) for row in report["gone"]]

    def test_link_is_lost_when_only_its_words_are_left(self):
        old = "See [the licence](LICENSE), [setup][s] and\nhttps://example.com/a.\n\n<a href=\"docs/x.md\">x</a> ![p](p.png)\n\n[s]: docs/setup.md\n"
        self.assertEqual(self.gone(old, "The LICENSE file, docs/setup.md, `https://example.com/a`, docs/x.md and p.png. [y](https://example.com/ab)\n\n[s]: docs/setup.md\n"), [
            ("link", 1, "LICENSE"), ("link", 2, "https://example.com/a"), ("link", 4, "p.png"), ("link", 4, "docs/x.md"), ("link", 6, "docs/setup.md")])

    def test_link_in_another_form_is_not_lost(self):
        old = "[a](LICENSE) [b](docs/a%20b.md) ![c](p.png) [d](https://example.com/) <a href=\"q.png\">e</a> [f](docs/a\\(1\\).md)\n"
        new = "<a href=\"./LICENSE\">a</a> [b](<docs/a b.md>) https://example.com. [e] [f](docs/a(1).md)\n\n<picture><source srcset=\"p.png 1x\"></picture>\n\n[e]: q.png\n"
        self.assertEqual(self.gone(old, new), [])

    def test_address_in_the_text_of_a_link_is_no_link(self):
        self.assertEqual(self.gone("[https://example.com/a](https://example.com/b)\n", "[x](https://example.com/b)\n"), [])

    def test_bare_address_with_brackets(self):
        for shown, address in (("https://a.b/Set_(m)", "https://a.b/Set_(m)"), ("(https://a.b/(m))", "https://a.b/(m)"), ("https://a.b/(m).", "https://a.b/(m)"), ("https://a.b/m).", "https://a.b/m"),
                               ("(https://a.b/m)", "https://a.b/m"), ("https://a.b/m(n", "https://a.b/m(n"), ("https://a.b/(m(n)),", "https://a.b/(m(n))"), ("https://a.b/(m)n!?", "https://a.b/(m)n")):
            with self.subTest(shown):
                self.assertEqual(self.gone(f"Read {shown} first.\n", "Text.\n"), [("link", 1, address)])
                self.assertEqual(self.gone(f"Read {shown} first.\n", f"[x](<{address}>)\n"), [])
        self.assertEqual(self.gone("It has 4096 files.\n", "|[x](https://a.b/c)|4096|\n"), [])

    def test_pipe_in_a_table(self):
        table = "| a | b |\n|---|---|\n| Sort | {} |\n"
        self.assertEqual(self.gone("```sh\ncat a.txt | sort\n```\n", table.format("`cat a.txt \\| sort`")), [])
        self.assertEqual(self.gone("```sh\ncat a.txt | sort\n```\n", "`cat a.txt \\| sort`\n"), [("code", 2, "cat a.txt | sort")])
        self.assertEqual(self.gone(table.format("https://a.b/c\\|d"), "[x](https://a.b/c|d)\n"), [])
        self.assertEqual(self.gone(table.format("https://a.b/c\\|d"), "Text.\n"), [("link", 3, "https://a.b/c|d")])
        self.OLD = table.format("`cat notes.txt \\| sort by name`")
        report, = json.loads(self.compare("Text.\n", "--json")[1])
        self.assertEqual(report["reworded"], [{"section": "", "sentences": 4, "of": 4, "texts": ["a", "b", "sort", "cat notes.txt sort by name"]}])

    def test_text_between_the_signs_of_a_visible_comment_is_not_lost(self):
        old = "# T\n\nThe tool needs Python 3.12 and 4096 MB of memory.\n"
        for new in ("# T\n\nSee it. <!-- a\n\nThe tool needs Python 3.12 and 4096 MB of memory.\n\n-->\n", "# T\n\n> See it. <!-- a\n>\n> The tool needs Python 3.12 and 4096 MB of memory. -->\n"):
            with self.subTest(new):
                self.OLD = old
                report, = json.loads(self.compare(new, "--json")[1])
                self.assertEqual((report["gone"], report["reworded"]), ([], []))
        self.assertEqual(self.gone(old, "# T\n\n<!-- a\n\nThe tool needs Python 3.12 and 4096 MB of memory.\n\n-->\n"), [("number", 3, "3.12"), ("number", 3, "4096")])

    def test_heading_in_html(self):
        old = "# T\n\n<h2>Limits</h2>\n\n<h2 align=\"center\">\n  Known\n  <b>faults</b>\n</h2>\n\n<h3>Kept <i>one</i></h3>\n\n`<h2>code</h2>`\n\n## Usage\n\n## Other\n\n<h1><img src=\"p.png\" alt=\"\"></h1>\n"
        self.assertEqual(self.gone(old, "# T\n\n## Kept one\n\n<h2>Usage</h2>\n\n<h2>\n  Other\n</h2>\n\n![x](p.png)\n"),
                         [("heading", 3, "Limits"), ("heading", 5, "Known faults"), ("code", 12, "<h2>code</h2>")])

    def test_sentences_below_a_heading_in_html_belong_to_it(self):
        self.OLD = "<h2>Limits</h2>\n\nThis long sentence is not there any more.\n"
        report, = json.loads(self.compare("<h2>Limits</h2>\n", "--json")[1])
        self.assertEqual(report["reworded"], [{"section": "Limits", "sentences": 1, "of": 1, "texts": ["this long sentence is not there any more"]}])

    def test_line_of_code_is_there_only_as_a_whole(self):
        old = "```\n$ pip install tool\n\ntool --port 80\n\ntool --init\n\nrun\n\nkept --one\n```\n"
        self.assertEqual(self.gone(old, "`pip install tool-extra`\n\n    tool --port 8080\n    ./tool --init\n    runs\n    pre-run\n    run.sh\n\nUse `kept --one`.\n"),
                         [("code", 2, "$ pip install tool"), ("code", 4, "tool --port 80"), ("code", 6, "tool --init"), ("code", 8, "run")])

    def test_short_texts_are_named_and_counted(self):
        self.OLD = ("# Tool\n\n| Option | Meaning |\n|---|---|\n| `--dry-run` | Shows it |\n| `--port` | 5 |\n\n"
                    "- `--retry` tries again\n- **Never** use on `/etc`\n- Requires root\n- Works on Linux\n")
        new = "# Tool\n\n| Option | Meaning |\n|---|---|\n| `--port` | 6 |\n\n- Works on Linux\n"
        report, = json.loads(self.compare(new, "--json")[1])
        self.assertEqual([(row["kind"], row["line"], row["text"]) for row in report["gone"]], [("code", 5, "--dry-run"), ("code", 8, "--retry"), ("code", 9, "/etc")])
        self.assertEqual(report["reworded"], [{"section": "Tool", "sentences": 5, "of": 9, "texts": [
            "--dry-run", "shows it", "--retry tries again", "never use on /etc", "requires root"]}])
        shown = self.compare(new)[1]
        self.assertIn("  line 5: code: --dry-run\n", shown)
        self.assertIn("  reworded or gone: 5 of 9 sentences in 'Tool'\n", shown)

    def reworded(self, old, new):
        self.OLD = old
        report, = json.loads(self.compare(new, "--json")[1])
        return [text for row in report["reworded"] for text in row["texts"]]

    def test_texts_that_only_look_different_are_not_lost(self):
        (self.folder / "words.svg").write_bytes(svg('<style>.a { fill: none }</style><text font-size="14">Reads &lt;CSV&gt; files</text>').encode("utf-8"))
        for old, new in (("Requires root", "It REQUIRES Root."), ("Fast - and small", "Fast \u2013 and small"), ("Never, ever", "**Never**, ever"), ("Don't \"stop\" it", "Don\u2019t \u201cstop\u201d it"),
                         ("\uc11c\ubc84", "\uc11c\ubc84\ub97c \ucf20\ub2e4"), ("Reads CSV files", "![x](words.svg)")):
            with self.subTest(old):
                self.assertEqual(self.reworded(f"- {old}\n", f"{new}\n"), [])
        for old, new in (("No", "Note"), ("Run", "Prune"), ("C++", "C"), ("None", "![x](words.svg)")):
            with self.subTest(old):
                self.assertEqual(self.reworded(f"- {old}\n", f"{new}\n"), [old.lower()])

    def test_signs_that_change_the_meaning(self):
        for old, new in (("Python >= 3.9", "Python < 3.9"), ("Python <= 3.9", "Python = 3.9"), ("It costs $500", "It costs \u20ac500"), ("From -10 degrees", "From 10 degrees"),
                         ("10 degrees", "-10 degrees"), ("Set a == b", "Set a != b"), ("Set a = b", "Set a != b"), ("Use \u2265 5 GB", "Use \u2264 5 GB"),
                         ("Never run it as root", "Do not use it, never. Run it as root"), ("Never run it", "Never! Run it"), ("Never run it", "- Never\n- Run it")):
            with self.subTest(old=old, new=new):
                self.assertNotEqual(self.reworded(f"{old}.\n", f"{new}.\n"), [])
        for text in ("Fast - and small", "A <b", "Wait... then e.g. go on", "Really?! Yes", "a -- b --- c", "Runs in-memory", "Cost: ~5 $ / month"):
            with self.subTest(text):
                self.assertEqual(self.reworded(f"{text}.\n", f"Before. {text}\n\nAfter.\n"), [])

    def test_code_in_the_text_that_is_still_there(self):
        (self.folder / "words.svg").write_bytes(svg('<text font-size="14">tool --init &lt;name&gt;</text>').encode("utf-8"))
        for old, new in (("--port", "```\ntool --port=80\n```"), ("--port", "| a |\n|---|\n| --port |"), ("--port", "![the option --port](p.png)"), ("--init <name>", "![x](words.svg)"),
                         ("-o/--output <file>", "`-o`, `--output`"), ("--level=<n>", "`--level`"), ("a | b", "| x |\n|---|\n| `a \\| b` |"), ("--skip \"*.log\"", "`--skip '*.log'`"), ("find '*.log'", "`find \"*.log\"`"),
                         ("Compression", "`diskv.compression`"), ("docs/", "`docs/a.md`"), ("a <b>", "a &lt;b&gt;"), ("-f /etc/x", "`-f /etc/x`"),
                         ("--size=<w>x<h>", "`--size=<w>x<h>`"), ("--time=<min>m", "`--time 5m`"), ("-L<port>:host:<port>", "`-L 80:host:80`"), ("--<name>-file", "`--<name>-file`"),
                         ("max_open_files", "max\\_open\\_files"), ("Ctrl+C", "<kbd>Ctrl</kbd>+<kbd>C</kbd>"), ("$ npm install", "`npm install`"), ("./app", "`app`")):
            with self.subTest(old):
                self.assertEqual(self.gone(f"Use `{old}`.\n", f"{new}\n"), [])

    def test_code_in_the_text_that_is_gone(self):
        for old, new in (("--<name>-file", "--file"), ("--size=<w>x<h>", "--sizes"), ("--dry", "--dry-run"), ("-v", "-V"), ("-n", "--n"), ("config", "config.yml"), ("port", "export"), ("/etc", "/etc/passwd"), ("-o/--output <file>", "-o")):
            with self.subTest(old):
                self.assertEqual(self.gone(f"Use\n`{old}` or `{old}`.\n", f"Use `{new}`.\n"), [("code", 2, old)])
        self.assertEqual(self.gone("<p>Use <code>--a &lt;b&gt;</code></p>\n\n`x` <!-- `--c` -->\n", "Text.\n"), [("code", 1, "--a <b>")])
        self.assertEqual(self.gone("## `--force`\n", "Text.\n"), [("heading", 1, "--force")])
        self.assertEqual(self.gone('<code class="k">--gone</code>, <CODE>--big</CODE>, <code>--a <i>file</i></code>\n', "Text.\n"),
                         [("code", 1, "--gone"), ("code", 1, "--big"), ("code", 1, "--a file")])

    def test_code_in_a_quotation(self):
        self.assertEqual(self.gone("> Use `git push\n> origin main` now.\n", "> Use `git push origin main` now.\n"), [])
        self.assertEqual(self.gone("> Use `git push\n> origin main` now.\n", "Text.\n"), [("code", 1, "git push origin main")])

    def test_long_page_does_not_take_long(self):
        rows = "".join(f"- Sentence {k} says something about `part-{k}` and `--option-{k}` of the tool.\n" for k in range(4000))
        self.OLD, start = rows, time.perf_counter()
        self.assertEqual(json.loads(self.compare(rows, "--json")[1])[0]["reworded"], [])
        self.assertLess(time.perf_counter() - start, 20)

    def test_numbers_of_one_digit_are_left_out_and_the_help_says_so(self):
        self.assertEqual(self.gone("It has 3 modes and 25 colors.\n", "It has modes.\n"), [("number", 1, "25")])
        self.assertIn("Numbers of one digit are left out", " ".join(self.run_main("--help")[1].split()))

    def test_file_that_is_only_named_is_not_read(self):
        self.OLD = "The limit is 4096 files.\n"
        report, = json.loads(self.compare("The text names limits.svg only.\n", "--json")[1])
        self.assertEqual([row["text"] for row in report["gone"]], ["4096"])

    def test_same_page_has_no_reworded_sentences(self):
        self.OLD = "# T\n\nThe browser skips everything after `<!--` there.\n\n```\na -->\n```\n\nWrite `a <b` first, and then c > d for the rest.\n\nUse `x <y` here.\n\nThen z > w.\n\nUse `--size=<w>x<h>` and `--<name>-file`.\n"
        report, = json.loads(self.compare(self.OLD, "--json")[1])
        self.assertEqual((report["gone"], report["reworded"]), ([], []))
        self.assertEqual(report["sentences"]["reworded"], 0)
        self.assertNotIn("in all", self.compare(self.OLD)[1])
        self.assertIn("  reworded or gone in all: 0 of 1 sentences (0 %)\n", self.counted("# T\n\nOne word.\n\n## Gone\n", "# T\n\nOne word.\n"))
        self.assertIn("  reworded or gone in all: 0 of 0 sentences (0 %)\n", self.counted("# T\n\n## Gone\n", "# T\n"))
        many = [f"Word{number} is here." for number in range(300)]
        self.assertIn(" 1 of 300 sentences (less than 1 %)\n", self.counted(" ".join(many), " ".join(many[1:])))
        self.assertIn(" 299 of 300 sentences (more than 99 %)\n", self.counted(" ".join(many), many[0]))

    def test_sentences_without_a_space_between_them(self):
        """Chinese and Japanese. A sign inside a quotation does not end the sentence around it."""
        old = "# T\n\n" + "".join(f"\u7b2c{sign}\u53e5\u5728\u8fd9\u91cc\u3002" for sign in "\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341") + "\n"
        self.assertIn("  reworded or gone in all: 1 of 10 sentences (10 %)\n", self.counted(old, old.replace("\u4e09\u53e5", "\u4e09\u4e2a")))
        for old, every in (("\u4ed6\u8bf4\u201c\u597d\u3002\u201d\u7136\u540e\u8d70\u4e86\uff01\u771f\u7684\u5417\uff1f\u662f\u7684\u3002", 3), ("\u300c\u306f\u3044\u3002\u300d\u3068\u8a00\u3044\u307e\u3057\u305f\u3002\u7d42\u308f\u308a\u3002", 2)):
            self.assertIn(f"  reworded or gone in all: {every} of {every} sentences (100 %)\n", self.counted(old + "\n", "One word.\n"))

    def test_the_folder_of_the_page_is_code_too(self):
        self.assertEqual(self.gone("Run it in `./` or `$ `.\n", "Run it in `./` or `$ `. More.\n"), [])
        self.assertEqual(self.gone("Run it in `./`.\n", "Run it.\n"), [("code", 1, "./")])

    def counted(self, old, new):
        self.OLD = old
        return self.compare(new)[1]

    def test_what_stands_only_in_a_comment_is_lost(self):
        old = "# T\n\nIt has 25 modes on port 8080.\n\n```\npip install tool\n```\n\n## Limits\n\nOnly [this](docs) works.\n"
        rest = old.partition("\n\n")[2]
        lost = [("number", 3, "25"), ("number", 3, "8080"), ("code", 6, "pip install tool"), ("heading", 9, "Limits"), ("link", 11, "docs")]
        for name, new in {"block": f"# T\n\n<!--\n{rest}-->\n", "never closed": f"# T\n\n<!-- a\n{rest}", "inside a line": "# T\n\na <!-- 25 8080\npip install tool\nLimits --> b\n",
                          "with a backtick": f"# T\n\n<!-- don`t\n{rest}-->\n\na `code`\n", "short one first": f"# T\n\n<!-->\n\n<!--\n{rest}-->\n"}.items():
            with self.subTest(name):
                self.assertEqual(self.gone(old, new), lost)
                self.assertEqual(self.gone(new, "# T\n\na b `code`\n"), [])

    def test_comment_inside_code_is_code(self):
        old = "Write `<!-- 25 -->` or\n\n~~~\n<!-- start 4096 -->\n~~~\n"
        self.assertEqual(self.gone(old, old + "\nMore.\n"), [])
        self.assertEqual(self.gone(old, "Write `<!-- 25 -->` or\n\n<!-- start 4096 -->\n"), [("code", 4, "<!-- start 4096 -->")])
        self.assertEqual(self.gone("The port is 8080.\n", "Write `<!-- 8080 -->` there.\n"), [])
        self.assertEqual(self.gone("The port is 8080.\n", "Write \\<!-- 8080 --> there.\n"), [])
        self.assertEqual(self.gone("The port is 8080.\n", "Don`t\n<!-- 8080 -->\nand don`t.\n"), [("number", 1, "8080")])
        self.assertEqual(self.gone("The port is 8080.\n", "<pre>\n8080 <!-- a -->\n</pre>\n"), [])

    def test_repeated_heading_that_is_gone(self):
        old = "## Get\n\n### Example\n\n## Put\n\n### Example\n"
        self.assertEqual(self.gone(old, "## Get\n\n### Example\n\n## Put\n"), [("heading", 7, "Example")])
        self.assertEqual(self.gone(old, "## Get\n\n## Put\n\n### Example\n"), [("heading", 3, "Example")])
        self.assertEqual(self.gone(old, "## Put\n\n<h3>Example</h3>\n\nExample\n---\n\n# Get\n"), [])
        self.assertEqual(self.gone(old, "## Get\n\n### Example\n\n## Put\n\n<a name=\"example\"></a>\n"), [])
        self.assertEqual(self.gone("# T\n\n## A\n\n## A\n\n## A\n", "# T\n\n## A\n\n# U\n\n## A\n"), [("heading", 7, "A")])
        self.assertEqual(self.gone("# T\n\n## A\n\n## A\n", "# U\n\n## A\n\n# T\n"), [("heading", 5, "A")])
        self.assertEqual(self.gone("# A\n\n# A 1\n", "# A\n\n# A\n"), [("heading", 3, "A 1")])

    def test_titles_and_pictures_of_links_are_no_words(self):
        for old, new in (('[setup guide](docs/a.md "Set up")', '[setup guide](https://e.com/a "Other")'), ("[setup guide](docs/a.md 'Set (up)')", "[setup guide](<b c.md> (Set))"),
                         ('[![setup guide](p.png "one")](docs/a.md "two")', '[![setup guide](p.png)](docs/b.md)')):
            with self.subTest(old):
                self.OLD = f"See the big {old} before you start the tool.\n"
                report, = json.loads(self.compare(f"See the big {new} before you start the tool.\n", "--json")[1])
                self.assertEqual(([row["text"] for row in report["gone"]], report["reworded"]), (["docs/a.md"], []))
        self.OLD = "See the big [setup guide](docs/a.md \"Set up\") before you start the tool.\n"
        report, = json.loads(self.compare("# T\n", "--json")[1])
        self.assertEqual(report["reworded"][0]["texts"], ["see the big setup guide before you start the tool"])

    def test_address_in_the_text_of_a_reference_link_is_no_link(self):
        for text in ("[https://a.b/c][x] is it.", "[see https://a.b/c now][x] is it.", "![https://a.b/c][X] is it."):
            with self.subTest(text):
                self.assertEqual(self.gone(f"{text}\n\n[x]: https://a.b/d\n", "[docs][x] is it.\n\n[x]: https://a.b/d\n"), [])
        for text in ("[https://a.b/c]", "[https://a.b/c][]"):
            with self.subTest(text):
                self.assertEqual(self.gone(f"{text}\n\n[https://a.b/c]: https://a.b/d\n", "[docs](https://a.b/d)\n"), [])
        self.assertEqual(self.gone("[https://a.b/c][y] and https://a.b/e\n", "Text.\n"), [("link", 1, "https://a.b/c"), ("link", 1, "https://a.b/e")])

    def test_footnotes_are_text(self):
        old = "Text[^1]\n\n[^1]: One long note about the tool.\n[^2]: Other long note about it all.\n\n    It never deletes the files of others.\n"
        self.assertEqual(self.gone(old, "Text[^1]\n"), [])
        report, = json.loads(self.compare("Text[^1]\n\n[^3]: Other long note about it all.\n", "--json")[1])
        self.assertEqual(report["reworded"][0]["texts"], ["one long note about the tool", "it never deletes the files of others"])

    def test_unknown_version_is_refused(self):
        page = self.folder / "README.md"
        page.write_bytes(b"# T\n")
        code, out, err = self.run_main(page, "--since", "no-such-version")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("'no-such-version' is neither a file nor a version in git", err)


class Repository(CheckCase):
    uses_git = True

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        settings = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull, "GIT_CEILING_DIRECTORIES": str(cls.folder.parent)}
        environment = mock.patch.dict(os.environ, settings)
        environment.start()
        cls.addClassCleanup(environment.stop)
        for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX"):
            os.environ.pop(name, None)
        subprocess.run(["git", "init", "-q", str(cls.folder)], check=True, capture_output=True, timeout=60)
        (cls.folder / ".gitignore").write_text("q.png\n", encoding="utf-8")

    def test_file_that_git_ignores_is_missing_on_github(self):
        self.expect("![x](p.png)\n![x](q.png)\n", [(2, "The picture 'q.png' is ignored by git, so it is missing on GitHub")])

    def publish_folder(self, name, *files):
        """A folder with files in it, that goes away with the test."""
        for file in files:
            path = self.folder / name / file
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"x")

    def test_paths_in_a_submodule(self):
        self.publish_folder("vendor/lib", "README.md", "a.png")
        (self.folder / "vendor/empty").mkdir()
        for name in ("vendor/lib", "vendor/empty"):
            subprocess.run(["git", "-C", str(self.folder), "update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},{name}"], check=True, capture_output=True, timeout=60)
        ignored = "![x](q.png)\n"
        report = self.expect(ignored + "[a](vendor/lib/README.md) [b](vendor)\n[c](vendor/lib)\n![d](/vendor/lib/a.png)\n[e](vendor/empty)\n[f](vendor/empty/no.md)\n",
                             [(1, "The picture 'q.png' is ignored by git"), *((n, "That is another repository") for n in range(2, 7))])
        self.assertEqual([row["message"] for row in report["errors"][1:4:2]], [
            f"The {what} leads into 'vendor/lib'. That is another repository, so the address does not work on GitHub. Link to the other repository instead"
            for what in ("link 'vendor/lib/README.md'", "picture '/vendor/lib/a.png'")])

    def test_paths_in_a_repository_that_is_no_submodule(self):
        self.publish_folder("inner", "a.md")
        self.publish_folder("stored", "a.md")
        for name in ("inner", "stored"):  # The files of the second one belong to the outer repository.
            if name == "stored":
                subprocess.run(["git", "-C", str(self.folder), "add", "stored/a.md"], check=True, capture_output=True, timeout=60)
            subprocess.run(["git", "init", "-q", str(self.folder / name)], check=True, capture_output=True, timeout=60)
        self.expect("[a](stored/a.md) [b](stored)\n[c](inner/a.md)\n[d](inner/)\n![x](q.png)\n",
                    [(2, "leads into 'inner'"), (3, "leads into 'inner'"), (4, "is ignored by git")])

    def test_path_through_a_symbolic_link_does_not_hide_the_others(self):
        self.publish_folder("real", "a.md")
        try:
            (self.folder / "way").symlink_to("real", target_is_directory=True)
        except OSError:
            self.skipTest("This user may not create symbolic links")
        self.expect("[a](way/a.md) [b](way)\n![x](q.png)\n", [(2, "The picture 'q.png' is ignored by git")])

    def test_git_is_not_asked_for_a_path_through_a_link(self):
        self.publish_folder("lane", "a.md")
        self.publish_folder("goal", "a.md")
        real, asked, lane = os.path.realpath, [], str(self.folder / "lane")

        def git(folder, *args, data=b""):
            asked.extend(os.path.relpath(os.fsdecode(name), self.folder).replace(os.sep, "/") for name in data.split(b"\0") if data)
            return os.fsencode(str(self.folder)) if args[0] == "rev-parse" else b"" if args[0] == "ls-files" else os.fsencode(str(self.folder / "goal/a.md"))

        with mock.patch.object(readme_check.core, "git", git), mock.patch.object(Path, "is_symlink", lambda path: str(path) == lane), \
                mock.patch.object(os.path, "realpath", lambda path, *args, **options: real(os.fspath(path).replace(lane, str(self.folder / "goal")), *args, **options)):
            self.expect("[a](lane/a.md)\n[b](docs)\n", [(1, "The link 'lane/a.md' is ignored by git")])
        self.assertEqual(sorted(asked), ["docs", "goal/a.md", "lane"])

    def test_git_that_gives_no_answer(self):
        real = readme_check.core.git
        for silent in ("rev-parse", "ls-files"):
            with self.subTest(silent), mock.patch.object(readme_check.core, "git", lambda folder, *args, **options: None if args[0] == silent else real(folder, *args, **options)):
                report = self.expect("![x](q.png) [x](docs)\n[y](docs/guide.md)\n", warnings=[(1, "")])
                self.assertEqual(report["warnings"][0]["message"], "Git gives no answer for this repository, so links to files that it ignores are not looked for. "
                                                                   "Run git status here to see why")
                self.expect("[y](guide.md)\n", warnings=[(1, "Git gives no answer")], name="docs/README.md")
                self.expect("# T\n\n[x](https://example.com)\n")
        with tempfile.TemporaryDirectory() as empty:
            page = Path(empty).resolve() / "README.md"
            page.write_bytes(b"[x](README.md)\n")
            self.assertEqual(self.run_main(page, "--strict")[0], 0)

    def test_since_reads_the_page_of_a_commit(self):
        def git(*args):
            subprocess.run(["git", "-C", str(self.folder), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                            *args], check=True, capture_output=True, timeout=60)

        page = self.folder / "docs/page.md"
        page.write_bytes(b"# T\n\n## Old part\n")
        git("add", "docs/page.md")
        git("commit", "-q", "-m", "first")
        page.write_bytes(b"# T\n")
        code, out, err = self.run_main(page, "--since", "HEAD")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("  line 3: heading: Old part\n", out)

    def test_page_that_the_version_does_not_have(self):
        page = self.folder / "src/new.md"
        page.write_bytes(b"# T\n\n[x](nofile.md)\n")
        summary = f"{page}: 1 errors, 0 warnings; checked 1 links, 0 pictures, 0 web addresses (not opened)\n"
        error = f"{page}:3: error: The link 'nofile.md' does not exist\n"
        with tempfile.TemporaryDirectory() as empty:
            subprocess.run(["git", "init", "-q", empty], check=True, capture_output=True, timeout=60)
            fresh = Path(empty).resolve() / "README.md"
            fresh.write_bytes(b"# T\n")
            note = "Git has no version HEAD here (no commit yet, or no repository), so there is nothing to compare"
            code, out, err = self.run_main(fresh, "--since", "HEAD", "--strict")
            self.assertEqual((code, err, out.splitlines()[0]), (0, "", f"{fresh}: {note}"))
            subprocess.run(["git", "-C", empty, "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", "commit", "-q",
                            "--allow-empty", "-m", "first"], check=True, capture_output=True, timeout=60)
            note = "This page does not exist in the version HEAD, so there is nothing to compare"
            self.assertEqual(self.run_main(fresh, "--since", "HEAD")[1].splitlines()[0], f"{fresh}: {note}")
            report, = json.loads(self.run_main(fresh, "--since", "HEAD", "--json")[1])
            self.assertEqual((report["gone"], report["reworded"], report["note"]), ([], [], note))
            code, out, err = self.run_main(fresh, "--since", "HEAD~7")
            self.assertEqual((code, out), (1, ""))
            self.assertIn("'HEAD~7' is neither a file nor a version in git", err)
        with mock.patch.object(readme_check.core, "git", return_value=None):
            note = "Git has no version HEAD here (no commit yet, or no repository), so there is nothing to compare"
            self.assertEqual(self.run_main(page, "--since", "HEAD"), (1, f"{error}{page}: {note}\n{summary}", ""))

    def test_page_that_git_cannot_read_is_not_a_new_page(self):
        page = self.folder / "README.md"
        page.write_bytes(b"# T\n")
        with mock.patch.object(readme_check.core, "git", lambda folder, *args, **options: None if args[0] in ("cat-file", "check-ignore") else str(folder).encode()):
            code, out, err = self.run_main(page, "--since", "HEAD")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("'HEAD' is neither a file nor a version in git", err)

    def test_readme_in_a_folder_uses_the_root_of_the_repository(self):
        self.expect("[x](/src/app.py) [x](../p.png) [x](../../../issues)\n[x](/guide.md)\n[x](../no.md)\n",
                    [(2, "The link '/guide.md' does not exist"), (3, "The link '../no.md' does not exist")], name="docs/README.md")


if __name__ == "__main__":
    unittest.main()
