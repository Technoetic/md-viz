"""action.yml: how other repositories use readme_check.py in their pull requests."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = "plugins/md-viz/skills/md-viz/scripts/readme_check.py"
MATCHER = ".github/readme-check-matcher.json"
GOOD, BROKEN = "# Page\n", "# Page\n\n[Guide](missing.md)\n"
NO_ALT = '# Page\n\n<img src="a.png">\n'


def find_bash():
    """The bash that GitHub uses. On Windows it belongs to git, and the one in System32 is another system."""
    if os.name != "nt":
        return shutil.which("bash")
    git = shutil.which("git")
    return next((str(path) for folder in (Path(git).parents if git else ()) for path in [folder / "bin/bash.exe"] if path.is_file()
                 and (folder / "cmd/git.exe").is_file()), None)


def matcher():
    (entry,) = json.loads((ROOT / MATCHER).read_text(encoding="utf-8"))["problemMatcher"]
    return entry


def note(line):
    """What GitHub makes of a line of output: (file, line, severity, message), or None."""
    (pattern,) = matcher()["pattern"]
    found = re.search(pattern["regexp"], line)
    return found and tuple(found[pattern[key]] for key in ("file", "line", "severity", "message"))


class ActionText(unittest.TestCase):
    """The standard library cannot read YAML, so these tests read the lines."""

    def setUp(self):
        self.text = (ROOT / "action.yml").read_text(encoding="utf-8")
        self.head, _, self.run_part = self.text.partition("      run: |\n")

    def test_inputs_reach_the_shell_only_as_variables(self):
        self.assertIn("  using: composite\n", self.head)
        self.assertIn("      shell: bash\n", self.head)
        self.assertEqual(re.findall(r"^ +(\w+): (\$\{\{.*)$", self.text, re.M),
                         [("MD_VIZ_FILES", "${{ inputs.files }}"), ("MD_VIZ_STRICT", "${{ inputs.strict }}")])
        self.assertEqual(self.text.count("${{"), 2)
        self.assertNotIn("${{", self.run_part)
        self.assertTrue(all(not line or line.startswith(" " * 8) for line in self.run_part.splitlines()))  # Nothing comes after run.

    def test_inputs_and_defaults(self):
        self.assertEqual(re.findall(r"^  (\w+):\n    description: .+\n    default: (.+)$", self.text, re.M),
                         [("files", "README.md"), ("strict", "'false'")])

    def test_the_files_that_it_uses_exist(self):
        self.assertEqual(re.findall(r"\$GITHUB_ACTION_PATH/([^\"]+)\"", self.run_part), [MATCHER, SCRIPT])
        for name in (MATCHER, SCRIPT):
            self.assertTrue((ROOT / name).is_file(), name)
        self.assertIn(f"::remove-matcher owner={matcher()['owner']}::", self.run_part)


class MatcherTests(unittest.TestCase):
    def test_real_output(self):
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder) / "my page.md"
            page.write_bytes((BROKEN + '\n<img src="a.png">\n').encode("utf-8"))
            (Path(folder) / "a.png").write_bytes(b"")
            for name in (page.name, str(page)):  # On Windows the second one starts with a drive.
                with self.subTest(name=name):
                    done = subprocess.run([sys.executable, "-B", str(ROOT / SCRIPT), name], cwd=folder, capture_output=True, encoding="utf-8", timeout=120)
                    lines = done.stdout.splitlines()
                    self.assertEqual([found and found[:3] for found in map(note, lines)], [(name, "3", "error"), (name, "5", "warning"), None], done)
                    for line in lines[:2]:
                        self.assertEqual("{}:{}: {}: {}".format(*note(line)), line)

    def test_other_lines(self):
        self.assertEqual(note(r"D:\a\tool\my docs\README.md:12: error: No heading for '#a:3: error: b'"),
                         (r"D:\a\tool\my docs\README.md", "12", "error", "No heading for '#a:3: error: b'"))
        for line in ("README.md: 1 errors, 0 warnings; checked 1 links, 0 pictures, 0 web addresses (not opened)", "Error: README.md is missing",
                     "  line 12: heading: error: x", "README.md:3: note: x"):
            with self.subTest(line=line):
                self.assertIsNone(note(line))


@unittest.skipUnless(find_bash(), "needs bash")
class RunTests(unittest.TestCase):
    """The commands of action.yml in a bash, as GitHub starts them."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name).resolve()
        self.repository = self.folder / "repository"
        (self.repository / "my docs/deep").mkdir(parents=True)
        for name, text in (("README.md", GOOD), ("my docs/a b.md", GOOD), ("my docs/broken.md", BROKEN), ("my docs/deep/c.md", GOOD),
                           ("my docs/[1].md", GOOD), ("my docs/notes.txt", BROKEN), ("no alt.md", NO_ALT), ("a.png", "")):
            (self.repository / name).write_bytes(text.encode("utf-8"))
        self.script = self.folder / "run.sh"
        self.script.write_bytes(textwrap.dedent((ROOT / "action.yml").read_text(encoding="utf-8").partition("      run: |\n")[2]).encode("utf-8"))

    def action(self, files="README.md", strict="false"):
        """(exit code, checked files, lines of errors and warnings, all output)"""
        env = {**os.environ, "MD_VIZ_FILES": files, "MD_VIZ_STRICT": strict, "GITHUB_ACTION_PATH": str(ROOT),
               "PATH": os.pathsep.join([str(Path(sys.executable).parent), os.environ["PATH"]])}
        done = subprocess.run([find_bash(), "--noprofile", "--norc", "-e", "-o", "pipefail", str(self.script)], cwd=self.repository, env=env,
                              capture_output=True, encoding="utf-8", timeout=120)
        lines = done.stdout.splitlines()
        checked = [line.partition(": ")[0].replace("\\", "/") for line in lines if "; checked " in line]
        return done.returncode, checked, [note(line)[:3] for line in lines if note(line)], done.stdout + done.stderr

    def test_names_with_spaces_and_patterns(self):
        code, checked, notes, output = self.action("\n  my docs/a*.md \r\n\t\nREADME.md\nmy docs/[1].md\nmy docs/deep/*\n")
        self.assertEqual((code, checked, notes), (0, ["my docs/a b.md", "README.md", "my docs/[1].md", "my docs/deep/c.md"], []), output)

    def test_a_pattern_for_all_folders(self):
        code, checked, _, output = self.action("my docs/**/[ac]*.md")
        if checked:
            self.assertEqual((code, checked), (0, ["my docs/a b.md", "my docs/deep/c.md"]), output)
        else:  # The bash of macOS is from 2007.
            self.assertEqual(code, 1)
            self.assertIn("::error::md-viz: The bash of this computer is too old for ** in files.", output)

    def test_an_error_fails_and_becomes_a_note(self):
        code, checked, notes, output = self.action("my docs/*.md")
        self.assertEqual((code, len(checked)), (1, 3), output)
        self.assertEqual([(file.replace("\\", "/"), *rest) for file, *rest in notes], [("my docs/broken.md", "3", "error")])
        lines = output.splitlines()
        token = lines[1].partition("::stop-commands::")[2]
        self.assertRegex(token, r"^md-viz-\d{3,}$")
        self.assertEqual((lines[0], lines[-2], lines[-1]), (f"::add-matcher::{ROOT}/{MATCHER}", f"::{token}::", "::remove-matcher owner=md-viz-readme-check::"))

    def test_strict(self):
        for strict, expected in (("false", 0), ("true", 1)):
            with self.subTest(strict=strict):
                code, checked, notes, output = self.action("no alt.md", strict)
                self.assertEqual((code, checked, notes), (expected, ["no alt.md"], [("no alt.md", "3", "warning")]), output)
        code, checked, _, output = self.action(strict="yes")
        self.assertEqual((code, checked, output), (1, [], "::error::md-viz: The input strict must be true or false.\n"))

    def test_nothing_to_check_is_an_error(self):
        # A folder is no file, and --json is no option here.
        for files, message in ((" \n\n", "The input files is empty."), ("README.md\nmissing.md", "No file is called 'missing.md' or fits this pattern."),
                               ("my docs/deep*", "No file is called 'my docs/deep*' or fits this pattern."), ("--json", "No file is called '--json'")):
            with self.subTest(files=files):
                code, checked, _, output = self.action(files)
                self.assertEqual((code, checked), (1, []), output)
                self.assertTrue(output.startswith(f"::error::md-viz: {message}"), output)

    def test_text_of_an_input_is_never_a_command(self):
        for change in ({"files": "$(touch made)`touch made`; touch made"}, {"strict": '"; touch made; "$(touch made)'}):
            with self.subTest(change=change):
                self.assertEqual(self.action(**change)[0], 1)
        self.assertFalse((self.repository / "made").exists())
        for change in ({"files": "README.md\n::warning::x"}, {"files": "::warning::x\r\nREADME.md"}, {"strict": "x\n::warning::x\n"}, {"strict": "true\r\n::warning::x"}):
            with self.subTest(change=change):
                code, checked, _, output = self.action(**change)
                self.assertEqual((code, checked, len(output.splitlines())), (1, [], 1), output)
                self.assertTrue(output.startswith("::error::md-viz: "), output)


if __name__ == "__main__":
    unittest.main()
