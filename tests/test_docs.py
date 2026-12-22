"""The documents say what is true: links, commands, sample output, numbers, versions and pictures."""
import contextlib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/md-viz"
SCRIPTS = PLUGIN / "skills/md-viz/scripts"
READMES = ("README.md", "README.ko.md")
EVALUATION = "docs/evaluation.md"
VERSION = json.loads((PLUGIN / "plugin.json").read_bytes())["version"]


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def run(*args, cwd=ROOT):
    return subprocess.run([sys.executable, "-B", "-S", *map(str, args)], cwd=cwd, capture_output=True, encoding="utf-8",
                          timeout=100, env={**os.environ, "PYTHONUTF8": "1"})


def load(name):
    """A script of examples/ as a module, without its .pyc file."""
    spec = importlib.util.spec_from_file_location(name, ROOT / f"examples/{name}.py")
    module = importlib.util.module_from_spec(spec)
    old, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = old
    return module


LAST_ROUND = load("evaluation").MAIN  # The version of the main comparison. Later versions may only hold corrections.


def blocks(text, language):
    return re.findall(rf"^```{language}\n(.*?)^```", text, re.S | re.M)


def pixels(data):
    """What a PNG shows. Its compressed bytes depend on the zlib of the computer."""
    parts, at = [], 8
    while at < len(data):
        length, kind = struct.unpack(">I4s", data[at:at + 8])
        parts.append((kind, data[at + 8:at + 8 + length]))
        at += 12 + length
    return [p for p in parts if p[0] != b"IDAT"], zlib.decompress(b"".join(body for kind, body in parts if kind == b"IDAT"))


class CheckedPages(unittest.TestCase):
    """readme_check.py on our own pages."""

    def check(self, *names):
        result = run(SCRIPTS / "readme_check.py", "--json", *names)
        self.assertIn(result.returncode, (0, 1), result.stderr)
        return json.loads(result.stdout)

    def test_the_pages_that_visitors_read_first_have_no_error_and_no_warning(self):
        names = [*READMES, "docs/gallery.md", EVALUATION, "plugins/md-viz/README.md", "SECURITY.md"]
        for report in self.check(*names):
            with self.subTest(page=report["file"]):
                self.assertEqual((report["errors"], report["warnings"]), ([], []))

    def test_no_other_page_has_an_error(self):
        names = [path.relative_to(ROOT).as_posix() for path in sorted(ROOT.rglob("*.md")) if ".git" not in path.relative_to(ROOT).parts]
        self.assertGreater(len(names), 40)
        for report in self.check(*names):
            with self.subTest(page=report["file"]):
                self.assertEqual(report["errors"], [])


class ReadmeTests(unittest.TestCase):
    def test_both_languages_have_the_same_commands_links_and_size(self):
        english, korean = map(read, READMES)
        for language in ("sh", "text"):
            with self.subTest(language=language):
                commands = [[b for b in blocks(text, language) if "README easier" not in b and "이 README" not in b] for text in (english, korean)]
                self.assertEqual(*commands)
                self.assertTrue(commands[0])
        self.assertEqual(*(len(re.findall(r"^#+ ", text, re.M)) for text in (english, korean)))
        # Each shows a page in its own language. All other targets are the same.
        own = re.compile(r"zbook|webhook|trial|before-after|^#|^README")
        targets = [{t for t in re.findall(r'\]\(([^)\s]+)\)|(?:src|srcset)="([^"]+)"', text) for t in t if t and not own.search(t)} for text in (english, korean)]
        self.assertEqual(*targets)
        for text in (english, korean):
            self.assertLessEqual(text.count("\n"), 200)
            self.assertEqual(len(re.findall(r"^<picture>$", text, re.M)), 3)
            self.assertIn("<kbd>$md-viz:md-viz</kbd>", text)

    def test_the_request_is_the_one_that_was_tested(self):
        method = read(EVALUATION)
        request, = re.findall(r'one sentence from its maintainer: "([^"]+)"', method)
        self.assertIn(request, blocks(read("README.md"), "text")[0])
        self.assertIn(f'"{request}"', blocks(method, "text")[0])
        for page in ("plugins/md-viz/README.md", f"docs/releases/v{LAST_ROUND}.md"):
            self.assertIn(f'"{request}"', read(page), page)
        self.assertEqual(json.loads(read("plugins/md-viz/plugin.json"))["suggestedPrompts"], [request])
        for name, words in (("before-after", request), ("before-after-ko", blocks(read("README.ko.md"), "text")[0].strip())):
            with self.subTest(picture=name):
                spoken = "".join(re.findall(r">([^<>]*[\u201c\u201d][^<>]*)<", read(f"docs/art/readme/{name}.svg")))
                self.assertEqual(re.sub(r"[\s\u201c\u201d]", "", spoken), re.sub(r"\s", "", words))

    def test_every_install_link_and_heading_names_this_version(self):
        address = re.compile(r"Technoetic/md-viz(?:/(?:tree|blob|releases/tag)/|@)v(\d+(?:\.\d+)*)")  # The last form is for GitHub Actions.
        for name in (*READMES, "plugins/md-viz/README.md"):
            with self.subTest(page=name):
                self.assertEqual(set(address.findall(read(name))), {VERSION})
        for path in sorted((ROOT / "docs").glob("*.md")):  # Links to an old page may stay there.
            with self.subTest(page=path.name):
                self.assertLessEqual(set(re.findall(r"Technoetic/md-viz@v([\d.]+)", read(f"docs/{path.name}"))), {VERSION})
        self.assertTrue(read("plugins/md-viz/README.md").startswith(f"# md-viz {VERSION}\n"))
        for name in READMES:
            labels = re.findall(rf"\[([^\]]*)\]\(https://github\.com/Technoetic/md-viz/releases/tag/v{re.escape(VERSION)}\)", read(name))
            self.assertTrue(labels)
            self.assertLessEqual(set(re.findall(r"\d+(?:\.\d+)+", " ".join(labels))), {VERSION})
            self.assertIn(f"git clone --depth 1 --branch v{VERSION} https://github.com/Technoetic/md-viz ../md-viz\n", read(name))
        self.assertEqual(set(re.findall(r"\d+\.\d+\.\d+", read("SECURITY.md"))), {VERSION})

    def test_the_lines_for_github_actions_name_inputs_and_files_that_exist(self):
        action = read("action.yml")
        english, korean = (blocks(read(name), "yaml") for name in READMES)
        self.assertEqual(english, korean)
        (lines,) = english
        self.assertIn(f"- uses: Technoetic/md-viz@v{VERSION}\n  with:\n", lines)
        given = re.findall(r"^    ([\w-]+):", lines, re.M)
        self.assertTrue(given)
        self.assertLessEqual(set(given), set(re.findall(r"^  ([\w-]+):\n    description: ", action, re.M)))
        for pattern in re.findall(r"^      (\S+)$", lines, re.M):
            self.assertTrue(list(ROOT.glob(pattern)), pattern)

    def test_the_drawing_command_makes_the_chart_of_the_page_again(self):
        command, = (line for block in blocks(read("README.md"), "sh") for line in block.splitlines() if "svg_chart.py" in line)
        _, *args = shlex.split(command)
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / args[args.index("--out") + 1]
            args[args.index("--out") + 1] = str(out)
            result = run(*args)
            self.assertEqual((result.returncode, result.stderr), (0, ""))
            for suffix in ("", "-dark"):
                self.assertEqual(out.with_name(f"trial{suffix}.svg").read_bytes(), (ROOT / f"docs/art/readme/trial{suffix}.svg").read_bytes())

    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_the_sample_output_of_the_check_is_real(self):
        old = ("# slowlog\n\nslowlog keeps the slow requests of a web server log.\n\n## Speed\n\nA log of 2 GB takes 1.5767 seconds.\n\n"
               "## Install\n\n```sh\nbrew install slowlog\n```\n")
        new = ("# slowlog\n\nslowlog keeps the slow requests of a web server log.\n\n![slowlog reads a log of 2 GB in 1.6 seconds](speed.svg)\n\n"
               "## Install\n\nFollow [the setup guide](docs/setup.md).\n")
        picture = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 120"><rect width="900" height="120" fill="#ffffff"/>\n'
                   '<text x="20" y="60" font-size="14" fill="#1f2328">2 GB in 1.6 seconds</text></svg>\n')
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / "docs").mkdir()
            for name, text in (("README.md", old), ("docs/Setup.md", "# Setup\n"), ("speed.svg", picture)):
                (folder / name).write_bytes(text.encode("utf-8"))
            for args in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "x"]):
                subprocess.run(["git", *args], cwd=folder, check=True, capture_output=True)
            (folder / "README.md").write_bytes(new.encode("utf-8"))
            command, = (line for block in blocks(read("README.md"), "sh") for line in block.splitlines() if "readme_check.py" in line)
            _, script, *args = shlex.split(command)
            self.assertTrue(script.startswith("../md-viz/"))  # The copy of this repository that the line above makes.
            result = run(ROOT / script[len("../md-viz/"):], *args, cwd=folder)
        self.assertEqual((result.returncode, result.stderr), (1, ""))
        for name in READMES:
            with self.subTest(page=name):
                sample, = (block for block in blocks(read(name), "text") if block.startswith("README.md:"))
                self.assertEqual(sample, result.stdout)


class PluginReadmeTests(unittest.TestCase):
    def test_every_command_runs(self):
        commands = [line for block in blocks(read("plugins/md-viz/README.md"), "sh") for line in block.splitlines()]
        self.assertEqual(len(commands), 5)
        flow = {"title": "Two in, one out", "steps": [{"label": "in", "value": 2}, {"label": "out", "value": 1}]}
        steps = {"title": "Steps", "tracks": [{"label": "a", "active": [0]}, {"label": "b", "active": [1]}]}
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / "docs").mkdir()
            (folder / "docs/flow.json").write_text(json.dumps(flow), encoding="utf-8")
            (folder / "docs/steps.json").write_text(json.dumps(steps), encoding="utf-8")
            (folder / "README.md").write_text("# Tool\n\nIt turns two into one.\n", encoding="utf-8")
            shutil.copyfile(folder / "README.md", folder / "HEAD")  # --since also takes a file. This folder has no git.
            for command in commands:
                with self.subTest(command=command):
                    result = run(*shlex.split(command.replace("SCRIPTS", SCRIPTS.as_posix()))[1:], cwd=folder)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            made = {path.name for path in (folder / "docs").iterdir()}
            self.assertLessEqual({"flow.svg", "flow-dark.svg", "license.svg", "steps.gif", "steps-dark.gif", "steps.png", "steps-dark.png"}, made)
            self.assertIn("docs/flow.svg", (folder / "README.md").read_text(encoding="utf-8"))


class ContributingTests(unittest.TestCase):
    def test_the_map_of_the_large_scripts_has_their_order(self):
        section = read("CONTRIBUTING.md").partition("### Where to change something\n")[2].partition("\n## ")[0]
        self.assertLessEqual(section.count("\n"), 30)
        tables = re.findall(r"^\| `(\w+\.py)` \|.*\n\|.*\n((?:\|.*\n)+)", section, re.M)
        self.assertEqual([script for script, _ in tables], ["svg_chart.py", "svg_drawing.py", "readme_check.py"])
        for script, rows in tables:
            names = [name for row in rows.splitlines() for name in re.findall(r"`(\w+)`", row.split("|")[1])]
            code = (SCRIPTS / script).read_text(encoding="utf-8")
            places = [found and found.start() for found in (re.search(rf"^(?:(?:def|class) {name}\b|{name} = )", code, re.M) for name in names)]
            with self.subTest(script=script):
                self.assertNotIn(None, places, [name for name, place in zip(names, places) if place is None])
                self.assertEqual(places, sorted(places))


class GeneratedFiles(unittest.TestCase):
    """Pictures and tables in the repository are what their commands write."""

    def assert_same(self, files):
        for path, data in files.items():
            with self.subTest(file=path.relative_to(ROOT).as_posix()):
                kept = path.read_bytes()
                if path.suffix == ".png":
                    self.assertEqual(pixels(kept), pixels(data))
                else:
                    self.assertEqual(kept.replace(b"\r\n", b"\n"), data)

    def test_gallery(self):
        with contextlib.redirect_stdout(None):
            files = load("gallery").build()
        self.assert_same(files)
        kept = {path for path in (ROOT / "docs/art/gallery").iterdir()} | {ROOT / "docs/gallery.md"}
        self.assertEqual(kept, set(files))

    def test_charts_and_tables_of_the_comparison(self):
        files, sections = load("evaluation").build()
        self.assert_same(files)
        self.assertEqual({page for page, _ in sections}, {*READMES, EVALUATION})
        for (page, name), text in sections.items():
            with self.subTest(page=page, section=name):
                self.assertIn(f"<!-- md-viz:start:{name} -->\n{text}\n<!-- md-viz:end:{name} -->", read(page))

    def test_own_drawings_of_the_readme(self):
        sys.path.insert(0, str(SCRIPTS))
        self.addCleanup(sys.path.remove, str(SCRIPTS))
        import svg_chart
        folder, files = ROOT / "docs/art/readme", {}
        for name in ("before-after", "before-after-ko"):
            made, drawing, _ = svg_chart.draw_files("svg", (folder / f"{name}.svg").read_text(encoding="utf-8"), folder / f"{name}.svg")
            self.assertEqual(drawing.warnings, [])
            files.update(made)
        self.assert_same(files)
        charts = {f"trial{language}{suffix}" for language in ("", "-ko") for suffix in (".svg", "-dark.svg", ".json")}
        self.assertEqual({path.name for path in folder.iterdir()}, {path.name for path in files} | charts)


class NumbersInTheText(unittest.TestCase):
    """Numbers in sentences are the ones that the data gives."""

    @classmethod
    def setUpClass(cls):
        cls.data = load("evaluation")
        cls.rows = cls.data.ratings()
        cls.last = [r for r in cls.rows if r["trial"] == LAST_ROUND]
        assert cls.last, f"docs/evaluation/ratings.json has no ratings for {LAST_ROUND!r}, which is MAIN in examples/evaluation.py"
        cls.report = " ".join(read(EVALUATION).split())

    def test_results(self):
        used, plain = self.data.two_means(self.last)
        ahead, compared = self.data.pairs(self.last)
        self.assertGreater(used, plain)
        for text in (f"**{used:.2f} of 5** and the other pages **{plain:.2f}**", f"In {ahead} of {compared} direct comparisons",
                     f"holds all {len(self.rows)} ratings", f"Each number is the mean of {len(self.last) // 2} ratings",
                     f"{len({(r['repository'], r['view'], r['judge']) for r in self.last})} in the main round"):
            self.assertIn(text, self.report)
        self.assertIn(f"In {ahead} of {compared} direct comparisons", read("README.md"))
        notes = read(f"docs/releases/v{LAST_ROUND}.md")
        old = self.data.two_means([r for r in self.rows if r["trial"] == "0.5.0"])
        for text in (f"{used:.2f} of 5 and the others {plain:.2f}", f"{ahead} of {compared} direct comparisons", f"{old[0]:.2f} to {old[1]:.2f}"):
            self.assertIn(text, notes)
        self.assertIn(f"{compared}번 가운데 {ahead}번", read("README.ko.md"))
        lost = [trial for trial in self.data.ROUNDS if self.data.two_means([r for r in self.rows if r["trial"] == trial])[0]
                < self.data.two_means([r for r in self.rows if r["trial"] == trial])[1]]
        self.assertEqual(lost, ["0.5.0", "second draft"])  # Both README files say so.

    def test_pages(self):
        folder = ROOT / "docs/evaluation/pages"
        judged, last = {r["page"] for r in self.rows}, {r["page"] for r in self.last}
        self.assertEqual({path.name for path in folder.iterdir()}, judged | {"licenses"})
        self.assertIn(f"These are the {len(last)} pages of the main round", self.report)
        repeat = {r["page"] for r in self.rows if r["trial"] == self.data.REPEAT}
        self.assertIn(f"The {len(judged - last - repeat)} pages that were judged only in the earlier rounds", self.report)
        self.assertIn(f"[All {len(judged)} pages, all ratings", read("README.md"))
        self.assertIn(f"[페이지 {len(judged)}개, 전체 점수", read("README.ko.md"))
        projects = {name.split("/")[1] for name in {r["repository"] for r in self.last} if not name.startswith("Technoetic/")}
        self.assertEqual({path.stem.replace("-LICENSE-MIT", "").replace("-UNLICENSE", "").replace("-COPYING", "")
                          for path in (folder / "licenses").iterdir()}, projects)

    def test_the_readme_says_how_good_its_examples_are(self):
        means = self.data.page_means([r for r in self.last if r["md_viz"]])
        best, lowest = max(means, key=means.get), min(means, key=means.get)
        self.assertIn(f"the best rated of {len(means)} pages. ", read("README.md"))
        self.assertIn(f"{len(means)}개 페이지 가운데 점수가 가장 높았던", read("README.ko.md"))
        for name, after, low in (("README.md", "after", "page with the lowest rating"), ("README.ko.md", "바꾼 뒤", "점수가 가장 낮았던 페이지")):
            self.assertIn(f"[{after}](docs/evaluation/pages/{best}/README.md)", read(name))
            self.assertIn(f"[{low}](docs/evaluation/pages/{lowest}/README.md)", read(name))

    def test_the_repeat(self):
        """The section about the repeat says how it came out, also where md-viz was behind."""
        rows = [r for r in self.rows if r["trial"] == self.data.REPEAT]
        used, plain = self.data.two_means(rows)
        ahead, compared = self.data.pairs(rows)
        own = [r for r in rows if r["md_viz"]]
        self.assertEqual({r["rank"] for r in own}, {1})
        self.assertIn(f"stood first on all {len(own)} lists: **{used:.2f}** against **{plain:.2f}**, ahead in {ahead} of {compared} comparisons", self.report)
        behind = {self.data.QUESTIONS[q]: self.data.two_means(rows, q) for q in self.data.QUESTIONS if self.data.two_means(rows, q)[0] < self.data.two_means(rows, q)[1]}
        self.assertEqual(list(behind), ["Facts kept and correct"])
        self.assertIn('For "{}" the pages with md-viz got {:.2f} and the others {:.2f}.'.format(*behind, *behind["Facts kept and correct"]), self.report)
        cut = {r["page"] for r in own if re.search("rewr|shorten|cut", r["worst"], re.I)}
        self.assertIn(f"for {len(cut)} of the {len({r['page'] for r in own})} pages", self.report)
        reports = {r["page"]: r["minutes"] for r in json.loads(read("docs/evaluation/reports.json"))}
        minutes = [reports[page] for page in {r["page"] for r in own}]
        self.assertIn(f"these six agents took {sum(minutes) / len(minutes):.1f} minutes on average", self.report)
        self.assertIn(f"in all {compared} of a small repeat", read("README.md"))
        self.assertIn(f"{compared}번 모두 위였습니다", read("README.ko.md"))
        self.assertIn(f"in all {compared} of a small repeat", read(f"docs/releases/v{LAST_ROUND}.md"))
        used, plain = behind["Facts kept and correct"]
        self.assertIn(f"its pages were behind, with {used:.2f} against {plain:.2f}", read("README.md"))
        self.assertIn(f"{used:.2f} 대 {plain:.2f}로 뒤졌습니다", read("README.ko.md"))

    def test_facts_and_time_by_repository(self):
        def means(rows, question="overall"):
            return self.data.two_means(rows, question)
        behind = [name for name in self.data.REPOSITORIES if (lambda m: m[0] < m[1])(means([r for r in self.last if r["repository"] == name], "facts"))]
        words = ("no", "one", "two", "three", "four", "five", "six")
        self.assertIn(f"behind in {words[len(behind)]} of the {words[len(self.data.REPOSITORIES)]} repositories", self.report)
        self.assertGreater(*means(self.last, "facts"))
        used, plain = means([r for r in self.last if r["repository"] != "karpathy/minbpe"], "facts")
        self.assertLess(used, plain)
        self.assertIn(f"Without minbpe the means are {used:.2f} and {plain:.2f}.", self.report)
        drafts = (means([r for r in self.rows if r["trial"] == trial], "facts") for trial in ("first draft", "second draft"))
        self.assertIn("behind in both drafts ({:.2f} against {:.2f}, {:.2f} against {:.2f})".format(*(value for draft in drafts for value in draft)), self.report)
        minutes = {r["page"]: r["minutes"] for r in json.loads(read("docs/evaluation/reports.json"))}
        new = [r for r in self.last if r["repository"] in ("karpathy/minbpe", "adnanh/webhook")]
        self.assertFalse({r["repository"] for r in new} & {r["repository"] for r in self.rows if r["trial"] in ("0.5.0", "first draft", "second draft")})
        times = [[minutes[page] for page in {r["page"] for r in new if r["md_viz"] is used}] for used in (True, False)]
        self.assertIn(f"it was {words[round(sum(times[0]) / len(times[0]) - sum(times[1]) / len(times[1]))]} minutes", self.report)
        leads = [sum(r["overall"] * (1 if r["md_viz"] else -1) for r in rows) * 2 / len(rows) for rows in (new, [r for r in self.last if r not in new])]
        self.assertIn(f"the lead was also larger: {leads[0]:+.2f} against {leads[1]:+.2f} on the other four", self.report)
        self.assertIn(f"The {self.data.pairs(self.last)[1]} comparisons are four pairs on each of {self.data.pairs(self.last)[1] // 4} lists", self.report)

    def test_the_skill_text_is_the_one_that_was_tested(self):
        digest = hashlib.sha256((PLUGIN / "skills/md-viz/SKILL.md").read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        self.assertIn(f"The SHA-256 of the tested `SKILL.md` is `{digest}`", self.report,
                      "SKILL.md has changed. A new text needs a new comparison, see CONTRIBUTING.md. For corrected spelling write the new checksum")

    def test_size_of_the_main_round(self):
        used, plain = (len({r["page"] for r in self.last if r["md_viz"] is with_it}) for with_it in (True, False))
        judges = len({(r["repository"], r["view"], r["judge"]) for r in self.last})
        self.assertIn(f"{used} pages with md-viz and {plain} without. {judges} judges", read("README.md"))
        self.assertIn(f"쓴 페이지가 {used}개, 쓰지 않은 페이지가 {plain}개입니다. 어느 쪽인지 모르는 심사자 {judges}명이", read("README.ko.md"))
        self.assertIn(f"These are {used} pages on each side and {judges} judges", self.report)

    def test_ratings_of_two_rounds(self):
        """The report says why bars of different rounds cannot be compared."""
        def mean(rows):
            return f"{sum(r['overall'] for r in rows) / len(rows) + 1e-9:.2f}"
        before = [r for r in self.rows if r["trial"] == "second draft" and not r["md_viz"]]
        again = {r["page"] for r in before} & {r["page"] for r in self.last}
        self.assertEqual((len(again), len({r["page"] for r in before})), (8, 8))
        self.assertIn(f"the same eight pages without md-viz got {mean(before)} in one round and {mean([r for r in self.last if r['page'] in again])} in the next", self.report)
        shared = {r["repository"] for r in self.rows if r["trial"] == "0.5.0"}
        used, plain = self.data.two_means([r for r in self.last if r["repository"] in shared])
        self.assertIn(f"On the two repositories that both rounds share, version 0.6.0 stands at {used:.2f} against {plain:.2f}", self.report)

    def test_reports_of_the_agents(self):
        reports = {r["page"]: r for r in json.loads(read("docs/evaluation/reports.json"))}
        self.assertEqual({page: r["md_viz"] for page, r in reports.items()}, {r["page"]: r["md_viz"] for r in self.rows})
        for name, page in (("README.md", "files-5"), ("README.ko.md", "zbook-7")):
            quote = "\n".join(("> " + line).rstrip() for line in reports[page]["message"].split("\n"))
            self.assertIn(f"</summary>\n\n{quote}\n\n", read(name))
        minutes = [[reports[page]["minutes"] for page in {r["page"] for r in self.last if r["md_viz"] is used}] for used in (True, False)]
        used, plain = (f"{sum(part) / len(part):.1f}" for part in minutes)
        self.assertIn(f"the agents with md-viz took {used} minutes on average and the others {plain}", self.report)
        self.assertIn(f"The agents without md-viz had taken {plain} in the main round", self.report)

    def test_no_judge_names_md_viz(self):
        self.assertIn("No judge mentions md-viz", self.report)
        self.assertEqual([r["page"] for r in self.rows for key in ("best", "worst", "errors") if re.search("md-?viz", str(r[key]), re.I)], [])

    def test_criticism(self):
        notes = [r for r in self.last if r["md_viz"]]
        small = {r["page"] for r in notes if r["view"] != "dark" and re.search("phone", r["worst"]) and re.search("small|tiny|shrinks", r["worst"], re.I)}
        self.assertIn(f"Named for {len(small)} of the {len({r['page'] for r in notes})} pages", self.report)
        for page in ("xsv-7", "zbook-8"):
            self.assertTrue(all(re.search("dense|study|packs", r["worst"], re.I) for r in notes if r["page"] == page), page)

    def test_headings_compared_with_github(self):
        pages = json.loads(read("docs/evaluation/readmes.json"))
        headings, dead = sum(p["headings"] for p in pages), [p["dead_links"] for p in pages if p["dead_links"]]
        self.assertEqual(sum(p["other_anchor"] for p in pages) + sum(p["not_dead_on_github"] for p in pages), 0)
        self.assertIn(f"README files of {len(pages)} repositories: **{headings:,} headings, no difference.**", self.report)
        self.assertIn(f"found {sum(dead)} links to headings that do not exist, in {len(dead)} of the {len(pages)} files", self.report)
        self.assertIn(f"[{headings:,} headings in {len(pages)} README files, no difference]", read("README.md"))
        self.assertIn(f"[README {len(pages)}개의 제목 {headings:,}개에서 차이가 없었습니다]", read("README.ko.md"))

    def test_picture_types(self):
        sys.path.insert(0, str(SCRIPTS))
        self.addCleanup(sys.path.remove, str(SCRIPTS))
        import svg_chart
        self.assertIn(f"[{len(svg_chart.CHART_TYPES)} types](docs/gallery.md)", read("README.md"))
        self.assertIn(f"[{len(svg_chart.CHART_TYPES)}가지 유형](docs/gallery.md)", read("README.ko.md"))


class ArchivePages(unittest.TestCase):
    def test_25_pictures_of_earlier_versions_have_files_and_descriptions(self):
        for section, expected in (("structure", 9), ("data", 12), ("notation", 4)):
            with self.subTest(section=section):
                images = re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", read(f"docs/{section}.md"))
                self.assertTrue(all(alt.strip() for alt, _ in images))
                self.assertEqual(len(images), expected)
                self.assertEqual({ROOT / "docs" / src for _, src in images}, set((ROOT / "docs/art" / section).glob("*.png")))


if __name__ == "__main__":
    unittest.main()
