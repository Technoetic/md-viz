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
READMES = ("README.en.md", "README.md")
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


LAST_ROUND = load("evaluation").MAIN  # The version of the last comparison. Later versions may only hold corrections.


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
        own = re.compile(r"zbook|files-|trial|workflow|architecture|before-after|^#|^README")
        targets = [{t for t in re.findall(r'\]\(([^)\s]+)\)|(?:src|srcset)="([^"]+)"', text) for t in t if t and not own.search(t)} for text in (english, korean)]
        self.assertEqual(*targets)
        for text in (english, korean):
            self.assertLessEqual(text.count("\n"), 195)
            self.assertEqual(len(re.findall(r"^<picture>$", text, re.M)), 4)
            self.assertIn("<kbd>$md-viz:md-viz</kbd>", text)

    def test_the_request_is_the_one_that_was_tested(self):
        method = read(EVALUATION)
        request, = re.findall(r'one sentence from its maintainer: "([^"]+)"', method)
        self.assertIn(request, blocks(read("README.en.md"), "text")[0])
        self.assertIn(f'"{request}"', blocks(method, "text")[0])
        for page in ("plugins/md-viz/README.md", f"docs/releases/v{LAST_ROUND}.md"):
            self.assertIn(f'"{request}"', read(page), page)
        self.assertEqual(json.loads(read("plugins/md-viz/plugin.json"))["suggestedPrompts"], [request])

    def test_the_screenshots_show_the_pages_that_the_text_links_to(self):
        """Each README has its picture in four files: light, dark, and both for a phone."""
        for name, picture, page, repository in (("README.en.md", "before-after", "files-7", "simonw/files-to-prompt"),
                                                ("README.md", "before-after-ko", "zbook-9", "Technoetic/zbook-llm-plugin")):
            with self.subTest(page=name):
                text, first = read(name), read(name).partition("</picture>")[0]
                self.assertEqual(re.findall(r'(?:srcset|src)="docs/art/readme/([^"]+)"', first),
                                 [f"{picture}{kind}.png" for kind in ("-phone-dark", "-dark", "-phone", "")])
                self.assertIn(f"](docs/evaluation/pages/{page}/README.md)", text)
                commit = load("evaluation").REPOSITORIES[repository][1]
                self.assertIn(f"](https://github.com/{repository}/blob/{commit}/README.md)", text)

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
        command, = (line for block in blocks(read("README.en.md"), "sh") for line in block.splitlines() if "svg_chart.py" in line)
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
            command, = (line for block in blocks(read("README.en.md"), "sh") for line in block.splitlines() if "readme_check.py" in line)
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
        self.assertLessEqual(section.count("\n"), 38)
        tables = re.findall(r"^\| `(\w+\.py)` \|.*\n\|.*\n((?:\|.*\n)+)", section, re.M)
        self.assertEqual([script for script, _ in tables], ["svg_chart.py", "svg_canvas.py", "svg_drawing.py", "readme_check.py"])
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
        for page in READMES:
            self.assertEqual({name for target, name in sections if target == page}, {"workflow", "trial", "architecture"})
        for (page, name), text in sections.items():
            with self.subTest(page=page, section=name):
                self.assertIn(f"<!-- md-viz:start:{name} -->\n{text}\n<!-- md-viz:end:{name} -->", read(page))

    def test_no_other_file_is_beside_the_charts_of_the_readme(self):
        made = {path.name for path in load("evaluation").build()[0]}
        shots = {f"before-after{language}{kind}.png" for language in ("", "-ko") for kind in ("", "-dark", "-phone", "-phone-dark")}
        self.assertEqual({path.name for path in (ROOT / "docs/art/readme").iterdir()}, made | shots)


class NumbersInTheText(unittest.TestCase):
    """Numbers in sentences are the ones that the data gives, also where md-viz is behind."""

    @classmethod
    def setUpClass(cls):
        cls.data = load("evaluation")
        cls.rows = cls.data.ratings()
        cls.last = cls.data.of_round(cls.rows, LAST_ROUND)
        assert cls.last, f"docs/evaluation/ratings.json has no ratings for {LAST_ROUND!r}, which is MAIN in examples/evaluation.py"
        cls.reports = {report["page"]: report for report in cls.data.load("reports.json")}
        cls.report = " ".join(read(EVALUATION).split())
        cls.notes = " ".join(read(f"docs/releases/v{LAST_ROUND}.md").split())

    def means(self, trial=LAST_ROUND, question="overall"):
        """The mean of every way in one round, as text."""
        rows = self.data.of_round(self.rows, trial)
        return {way: f"{self.data.average(rows, way, question):.2f}" for way in {r["way"] for r in rows}}

    def judged(self, way):
        return [r for r in self.last if r["way"] == way]

    def says(self, text, *sentences):
        for sentence in sentences:
            with self.subTest(sentence=sentence):
                self.assertIn(sentence, text)

    def test_the_result_and_its_price(self):
        data, last = self.data, self.last
        used, keep, plain = (self.means()[way] for way in (data.DEFAULT, data.KEEP, data.PLAIN))
        ahead, compared = data.pairs(last, data.DEFAULT)
        cut, kept, normal = (data.percent(last, way) for way in (data.DEFAULT, data.KEEP, data.PLAIN))
        errors = [f"{data.errors(last, way):.1f}" for way in (data.DEFAULT, data.PLAIN)]
        minutes = [f"{data.minutes(last, way):.1f}" for way in (data.DEFAULT, data.PLAIN)]
        self.says(self.report, f"Pages made with md-viz got **{used}**, pages made without it **{plain}**. In {ahead} of {compared} direct comparisons",
                  f"reworded or cut **{cut:.0f}%** of the author's sentences, without it {normal:.0f}%", f"more errors for such a page, {errors[0]} against {errors[1]}.",
                  f"the rating falls to **{keep}**, below the pages made without md-viz", f"worked longer, {minutes[0]} minutes against {minutes[1]}.",
                  f"The {compared} comparisons stand on {len(data.lists(last))} lists, two on each")
        low, high = (f"{abs(value):.2f}" for value in data.interval(last, data.DEFAULT))
        lead = f"{float(used) - float(plain):.2f}"
        self.says(" ".join(read("README.en.md").split()), f"In {ahead} of {compared} direct comparisons", f"reworded or cut {cut:.0f}% of the old sentences",
                  f"The lead is {lead}, with a 95% interval from {low} to {high}.", f"wrote down {errors[0]} errors for a page made with it and {errors[1]} for a page made without it",
                  f"worked longer, {minutes[0]} minutes against {minutes[1]}")
        self.says(" ".join(read("README.md").split()), f"{compared}번 가운데 {ahead}번", f"원래 문장의 {cut:.0f}%", f"점수 차이는 {lead}이고, 95% 신뢰 구간은 {low}에서 {high}까지",
                  f"평균 {errors[0]}개", f"페이지의 {errors[1]}개", f"{minutes[0]}분", f"{minutes[1]}분")
        self.says(self.notes, f"| md-viz | {used} | {cut:.0f}% |", f"| {keep} | {kept:.1f}% |", f"| no md-viz | {plain} | {normal:.0f}% |", f"{errors[0]} against {errors[1]}")

    def test_what_speaks_against_md_viz_stands_in_every_document(self):
        """When a number gets better, this test has to be changed on purpose."""
        used, keep, plain = (self.means()[way] for way in (self.data.DEFAULT, self.data.KEEP, self.data.PLAIN))
        self.assertLess(keep, plain)
        self.says(" ".join(read("README.en.md").split()), f"no higher than pages made without md-viz ({keep} against {plain}), so we do not recommend it", "version 0.5.0 lost this comparison", "Agents and judges were Claude models", "No people rated the pages")
        self.says(" ".join(read("README.md").split()), f"높지 않아서({keep} 대 {plain}) 권하지 않습니다", "0.5.0은 같은 비교에서 졌습니다", "모두 Claude 모델입니다", "사람이 매긴 점수는 없고")
        self.says(self.notes, "Both missed it", "not people", "still rewrites your text")
        facts = self.means(question="facts")
        self.assertLess(facts[self.data.DEFAULT], facts[self.data.PLAIN])
        used, plain = facts[self.data.DEFAULT], facts[self.data.PLAIN]
        self.says(self.report, "For the facts the pages with md-viz are behind.", "We have no ratings from people.",
                  "With md-viz it is {:.2f} behind, and the interval goes from {} to {}.".format(float(plain) - float(used), *map(self.data.signed, self.data.interval(self.last, self.data.DEFAULT, question="facts"))))
        self.says(" ".join(read("README.en.md").split()), f"gave {used} to pages made with it and {plain} to pages made without it", "The pages with md-viz come from version 0.6.0")
        self.says(" ".join(read("README.md").split()), f"쓴 페이지는 {used}점, 쓰지 않은 페이지는 {plain}점", "md-viz를 쓴 페이지는 0.6.0으로 만들었고")
        self.assertLessEqual({r["way"] for r in self.last}, {"0.6.0", self.data.KEEP, None})  # No page was made with 0.7.0.
        lost = [name for (trial, way), name in self.data.ROUNDS.items() if self.means(trial)[way] < self.means(trial)[None]]
        self.assertEqual(lost, ["Version 0.5.0", "Second draft of 0.6.0", "**\u201cKeep the text\u201d, last round**"])
        self.assertEqual(self.data.pairs(self.data.of_round(self.rows, "0.5.0"), "0.5.0")[0], 0)
        self.says(self.report, "**Version 0.5.0 lost every comparison.**", "**The second draft of 0.6.0 lost.**")

    def test_two_tests_that_missed_their_bar(self):
        data = self.data
        draft, keep = self.means("0.7.0 draft"), self.means()
        self.assertGreater(float(draft[data.DEFAULT]) - float(draft["0.7.0 draft"]), 0.1)
        self.says(self.report, f"Its 16 pages got {draft['0.7.0 draft']}, and the pages of version 0.6.0 on the same lists {draft[data.DEFAULT]}. The bar allowed a difference of 0.1.")
        self.says(self.notes, f"keeps every sentence got {draft['0.7.0 draft']}, and the present ones {draft[data.DEFAULT]} on the same lists")
        for view in data.VIEWS:
            rows = [r for r in self.last if r["view"] == view]
            self.assertLess(data.average(rows, data.KEEP), data.average(rows, data.PLAIN), view)
        gone, every = data.kept(self.last, data.KEEP)
        facts = self.means("0.7.0 draft", "facts"), self.means(question="facts")
        self.assertEqual(facts[0]["0.7.0 draft"], facts[1][data.KEEP])
        rows = [r for r in self.last if r["repository"] == "simonw/files-to-prompt"]
        self.says(self.report, "for files-to-prompt got only {:.2f} for the facts".format(data.average(rows, data.KEEP, "facts")),
                  "and got {:.2f} with md-viz and {:.2f} without".format(*(data.average(rows, way, "facts") for way in (data.DEFAULT, data.PLAIN))))
        self.assertTrue(all("temp.log" in " ".join(r["errors"]) for r in rows if r["way"] == data.KEEP))
        self.says(self.report, f"Only {gone} of {every:,} sentences changed.",
                  f"{facts[1][data.KEEP]} in both tests, against {facts[0][data.DEFAULT]} and {facts[1][data.DEFAULT]} for the pages made with the released text")
        for plan in ("plan-0.7.0.md", "plan-keep-the-text.md"):
            self.assertIn(f"](evaluation/{plan})", self.report)
            self.assertIn("When one of them fails, ", " ".join(read(f"docs/evaluation/{plan}").split()))
        self.assertEqual({way: len({r["page"] for r in data.of_round(self.rows, trial) if r["way"] == way}) for trial, way in (("0.7.0 draft",) * 2, (LAST_ROUND, data.KEEP))},
                         {"0.7.0 draft": 16, data.KEEP: 16})
        self.assertGreater(float(keep[data.DEFAULT]), float(keep[data.PLAIN]))

    def test_how_sure_the_numbers_are(self):
        data = self.data
        used, keep, plain = (float(self.means()[way]) for way in (data.DEFAULT, data.KEEP, data.PLAIN))
        low, high = data.interval(self.last, data.DEFAULT)
        self.says(self.report, f"It is {used - plain:.2f}. When the eight repositories are drawn again and again at random, 95% of the differences lie between {low:.2f} and {high:.2f}.",
                  "It is {:.2f} behind, and the interval goes from {} to {}.".format(plain - keep, *map(data.signed, data.interval(self.last, data.KEEP))))
        for name in data.REPOSITORIES:
            rows = [r for r in self.last if r["repository"] == name]
            self.assertGreater(data.average(rows, data.DEFAULT), data.average(rows, data.PLAIN), name)
        again = {r["page"] for r in data.of_round(self.rows, "0.6.0 again")}
        def mean(trial, way):
            return data.average([r for r in data.of_round(self.rows, trial) if r["page"] in again], way)
        rounds = ("0.6.0 again", "0.7.0 draft", LAST_ROUND)
        self.assertEqual(len({page for page in again if self.reports[page]["way"] == data.DEFAULT}), 6)
        self.says(self.report, "and got {:.2f}, {:.2f} and {:.2f}.".format(*(mean(trial, data.DEFAULT) for trial in rounds)))
        values = [mean(trial, data.PLAIN) for trial in ("0.6.0", *rounds)]
        self.says(self.report, f"got between {min(values):.2f} and {max(values):.2f} in four rounds")

    def test_pages(self):
        folder, data = ROOT / "docs/evaluation/pages", self.data
        judged, last = {r["page"] for r in self.rows}, {r["page"] for r in self.last}
        self.assertEqual({path.name for path in folder.iterdir()}, judged | {"licenses"})
        self.assertEqual(set(self.reports), judged)
        judges = len(data.lists(self.last))
        self.says(self.report, f"These are the {len(last)} pages of the last round", f"holds all {len(self.rows)} ratings", f"{judges} in the last round")
        self.says(" ".join(read("README.en.md").split()), f"{judges} judges who did not know how a page was made rated the {len(last)} results")
        self.says(" ".join(read("README.md").split()), f"AI 심사자 {judges}명이 결과 {len(last)}쪽을")
        names = {name.split("/")[1] for name in data.REPOSITORIES}
        self.assertEqual({path.stem for path in (ROOT / "docs/evaluation/before").iterdir()}, names)
        self.assertEqual({r["repository"] for r in self.last}, set(data.REPOSITORIES))
        self.assertEqual({re.sub(r"-(?:COPYING|LICENSE-MIT|UNLICENSE)$", "", path.stem) for path in (folder / "licenses").iterdir()}, names - {"zbook-llm-plugin"})
        older = {r["page"] for r in self.rows if r["trial"] != LAST_ROUND}
        self.assertEqual({page for page in last if page not in older}, {r["page"] for r in self.judged(data.KEEP)})  # Only these are new.
        used = {name: {r["trial"] for r in self.rows if r["repository"] == name} for name in data.REPOSITORIES}
        late = {name.split("/")[1] for name, trials in used.items() if not trials & {"0.5.0", "first draft", "second draft"}}
        self.assertEqual(late, {"minbpe", "webhook", "reflex", "idb-keyval"})
        self.says(self.report, "minbpe, webhook, reflex and idb-keyval were first used after `SKILL.md` was finished")

    def test_criticism(self):
        rows = self.judged(self.data.DEFAULT)
        first, rewritten = sum(r["rank"] == 1 for r in rows), sum("rewr" in r["worst"].lower() for r in rows)
        found = sum(len(r["errors"]) for r in rows)
        self.says(self.report, f"They stand first on {first} of the {len(rows)} lists. But {rewritten} of the {len(rows)} judges name as the weakest point that the agent rewrote much of the text.",
                  f"They wrote down {found} errors. By our count 44 of these")
        self.assertGreater(44, found / 2)  # README.en.md says: more than half of them.
        for page in {r["page"] for r in rows}:
            self.assertIn(f"- [{page}](evaluation/pages/{page}/README.md) ", self.report)
        best = sorted({r["page"] for r in self.judged(self.data.KEEP)}, key=lambda page: -sum(r["overall"] for r in self.last if r["page"] == page))[:3]
        self.assertEqual(set(re.findall(r"\[([\w-]+)\]", self.report.partition("The best ones are ")[2].partition(". ")[0])), set(best))

    def test_length_of_the_pages_that_keep_the_text(self):
        sys.path.insert(0, str(SCRIPTS))
        self.addCleanup(sys.path.remove, str(SCRIPTS))
        import readme_check
        def words(path):
            """The words that a reader sees: without tags, pictures with their alt texts, and addresses."""
            text = re.sub(r"<[^<>]*>|!\[[^\]]*\]\([^()]*\)", " ", readme_check.shown_text(readme_check.read_page(path))[0])
            return len(re.findall(r"\w+", re.sub(r"\]\([^()]*\)|^ {0,3}\[[^\]]+\]:.*$|https?://\S+", " ", text, flags=re.M)))
        pages = {r["page"]: r["repository"] for r in self.judged(self.data.KEEP)}
        more = [round(100 * words(self.data.PAGES / page / "README.md") / words(self.data.before(name)) - 100) for page, name in pages.items()]
        self.assertEqual(min(more), 0)
        self.says(self.report, f"Their text is as long as on the old page ({more.count(0)} of the {len(more)}) or up to {max(more)}% longer ({len(more) - more.count(0)}).")

    def test_the_skill_text_is_the_one_that_was_tested(self):
        digest = hashlib.sha256((PLUGIN / "skills/md-viz/SKILL.md").read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        self.assertIn(f"The SHA-256 of the tested `SKILL.md` is `{digest}`", self.report,
                      "SKILL.md has changed. A new text needs a new comparison, see CONTRIBUTING.md. For corrected spelling write the new checksum")
        self.assertIn(digest, read("docs/evaluation/plan-keep-the-text.md"))

    def test_ratings_of_two_rounds(self):
        """The report says why numbers of different rounds cannot be compared."""
        before = [r for r in self.data.of_round(self.rows, "second draft") if r["way"] is None]
        again = [r for r in self.data.of_round(self.rows, "0.6.0") if r["page"] in {b["page"] for b in before}]
        self.assertEqual([len({r["page"] for r in rows}) for rows in (before, again)], [8, 8])
        self.says(self.report, "the same eight pages without md-viz got {:.2f} in one round and {:.2f} in the next".format(*(self.data.average(rows, None) for rows in (before, again))))

    def test_no_judge_names_md_viz(self):
        self.assertIn("No judge mentions md-viz", self.report)
        self.assertEqual([r["page"] for r in self.rows for key in ("best", "worst", "errors") if re.search("md-?viz", str(r[key]), re.I)], [])

    def test_headings_compared_with_github(self):
        pages = json.loads(read("docs/evaluation/readmes.json"))
        headings, dead = sum(p["headings"] for p in pages), [p["dead_links"] for p in pages if p["dead_links"]]
        self.assertEqual(sum(p["other_anchor"] for p in pages) + sum(p["not_dead_on_github"] for p in pages), 0)
        self.assertIn(f"README files of {len(pages)} repositories: **{headings:,} headings, no difference.**", self.report)
        self.assertIn(f"found {sum(dead)} links to headings that do not exist, in {len(dead)} of the {len(pages)} files", self.report)
        self.assertIn(f"[{headings:,} headings in {len(pages)} README files, no difference]", read("README.en.md"))
        self.assertIn(f"[README {len(pages)}개의 제목 {headings:,}개에서 차이가 없었습니다]", read("README.md"))

    def test_picture_types(self):
        sys.path.insert(0, str(SCRIPTS))
        self.addCleanup(sys.path.remove, str(SCRIPTS))
        import svg_chart
        self.assertIn(f"[{len(svg_chart.CHART_TYPES)} types](docs/gallery.md)", read("README.en.md"))
        self.assertIn(f"[{len(svg_chart.CHART_TYPES)}가지 유형](docs/gallery.md)", read("README.md"))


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
