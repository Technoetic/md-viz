"""tree_gen.py: which files are listed, how they are drawn and what a README gets."""
import contextlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugins/md-viz/skills/md-viz/scripts"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPTS))
import readme_check  # noqa: E402
import tree_gen  # noqa: E402

FILES = {
    ".gitignore": "*.log\nnode_modules/\nsecret/\n",
    "README.md": "# Project\n",
    "gone.txt": "tracked, then deleted\n",
    "src/app.py": "", "src/util.py": "", "src/deep/one.py": "", "src/deep/two/three.py": "",
    "docs/a.svg": "", "docs/b.svg": "", "docs/guide.md": "",
    "문서/설명.md": "", "문서/ab.md": "",
    "odd/a b.md": "", "odd/[id].md": "", "odd/tick`s.md": "",
}
IGNORED = {"debug.log": "", "secret/key.txt": "", "node_modules/pkg/index.js": ""}

workspace = repo = environment = None


def git(folder, *args):
    return subprocess.run(["git", "-C", str(folder), "-c", "user.name=t", "-c", "user.email=t@example.com",
                           "-c", "commit.gpgsign=false", *args], check=True, capture_output=True, timeout=60)


def fill(folder, files):
    for name, text in files.items():
        path = Path(folder) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))


NEW = "Warning: Not listed, because git does not track {}: {}. Use \"git add\" first for what belongs to the repository, or --all.\n"


def link_folder(link, target):
    """A symbolic link, or a junction on a Windows computer that does not allow links."""
    try:
        os.symlink(target, link, target_is_directory=True)
    except OSError:
        if os.name != "nt":
            raise
        import _winapi
        _winapi.CreateJunction(str(target), str(link))


def setUpModule():
    global workspace, repo, environment
    workspace = tempfile.TemporaryDirectory()
    base = Path(workspace.name).resolve()
    # Neither the settings of the user nor a repository around the temporary folder may change a result.
    environment = mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull,
                                               "GIT_CEILING_DIRECTORIES": str(base.parent)})
    environment.start()
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX"):
        os.environ.pop(name, None)
    repo = base / "project"
    repo.mkdir()
    git(repo, "init", "-q")
    fill(repo, FILES)
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "first")
    (repo / "gone.txt").unlink()
    fill(repo, IGNORED)


def tearDownModule():
    environment.stop()
    workspace.cleanup()


def run(*args, cwd=None):
    """The command line in this process: (exit code, standard output, standard error)."""
    out, err, code, before = io.StringIO(), io.StringIO(), 0, os.getcwd()
    with mock.patch.object(sys, "argv", ["tree_gen.py", *map(str, args)]), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            os.chdir(str(cwd or before))
            tree_gen.main()
        except SystemExit as exc:
            code = exc.code
        except (OSError, ValueError) as exc:  # As the last lines of the script do.
            code = 1
            err.write(f"Error: {exc}")
        finally:
            os.chdir(before)
    return code, out.getvalue(), err.getvalue()


def names(markdown):
    """Names of a tree without the branches and descriptions."""
    lines = markdown.splitlines()
    assert lines[0].startswith("```") and lines[-1].startswith("```"), markdown
    return [re.sub(r"^[│ ]*[├└]── ", "", line).split("  ←")[0].split(" ← ")[0].rstrip() for line in lines[1:-1]]


class TreeCase(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.tmp = Path(self.temporary.name).resolve()

    def tree(self, *args, root=None, warning=""):
        code, out, err = run("--root", root or repo, *args)
        self.assertEqual(code, 0, err)
        if warning:
            self.assertIn(warning, err)
        else:
            self.assertEqual(err, "")
        return out

    def roles(self, table):
        path = self.tmp / "roles.json"
        path.write_text(json.dumps(table), encoding="utf-8")
        return path


class ListedFiles(TreeCase):
    def test_tree_has_tracked_files_but_no_ignored_or_deleted_ones(self):
        self.assertEqual(names(self.tree("--max-depth", "4")), [
            "project/", "docs/", "a.svg", "b.svg", "guide.md", "odd/", "[id].md", "a b.md", "tick`s.md",
            "src/", "deep/", "two/", "three.py", "one.py", "app.py", "util.py",
            "문서/", "ab.md", "설명.md", ".gitignore", "README.md"])

    def test_branches_connect_every_entry_with_its_folder(self):
        out = self.tree("--max-depth", "2", "--exclude", "odd", "--exclude", "문서", "--exclude", "*.svg", "--name", "p")
        self.assertEqual(out, "```text\np/\n├── docs/\n│   └── guide.md\n├── src/\n│   ├── deep/\n│   ├── app.py\n"
                              "│   └── util.py\n├── .gitignore\n└── README.md\n```\n")

    def test_no_branch_goes_on_below_the_last_folder(self):
        fill(self.tmp / "last", {"a/b/c.txt": "", "a/d.txt": ""})
        self.assertEqual(self.tree("--all", root=self.tmp / "last"),
                         "```text\nlast/\n└── a/\n    ├── b/\n    │   └── c.txt\n    └── d.txt\n```\n")

    def test_all_shows_ignored_files_but_not_git_and_caches(self):
        shown = names(self.tree("--all"))
        for name in ("debug.log", "key.txt", "node_modules/", "index.js"):
            self.assertIn(name, shown)
        self.assertNotIn(".git/", shown)
        self.assertNotIn("gone.txt", shown)

    def test_all_shows_at_least_what_the_normal_run_shows(self):
        work = self.tmp / "work"
        tracked = ["__pycache__/", "x.pyc", "dist/", "index.js", "venv/", "a.py"]
        fill(work, {"dist/index.js": "", "venv/a.py": "", "__pycache__/x.pyc": "", ".gitignore": "out/\nnode_modules/\n.venv/\n.mypy_cache/\n"})
        git(work, "init", "-q")
        git(work, "add", ".")
        fill(work, {".gitignore": "out/\nnode_modules/\n.venv/\n*.pyc\n.mypy_cache/\n", "out/o.txt": "", "node_modules/n.js": "", ".venv/v.py": "", "y.pyc": "",
                    ".mypy_cache/m.json": ""})
        self.assertEqual(names(self.tree(root=work)), ["work/", *tracked, ".gitignore"])
        self.assertEqual(names(self.tree("--all", root=work)),
                         ["work/", ".venv/", "v.py", *tracked[:4], "node_modules/", "n.js", "out/", "o.txt", *tracked[4:], ".gitignore"])
        with mock.patch.object(tree_gen.core, "git", return_value=None):  # Without git nobody knows which caches are tracked.
            self.assertEqual(names(self.tree("--all", root=work)),
                             ["work/", ".venv/", "v.py", *tracked[2:4], "node_modules/", "n.js", "out/", "o.txt", *tracked[4:], ".gitignore"])
        code, out, err = run("--help")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("Also list new files and files that git ignores. Only .git, __pycache__, .pytest_cache, .mypy_cache, *.pyc stay out, unless git tracks them",
                      " ".join(out.split()))

    def test_repository_whose_settings_name_another_folder(self):
        work, home = self.tmp / "work", self.tmp / "home"
        fill(self.tmp, {"work/in.txt": "", "work/node_modules/a.js": "", "home/private.txt": ""})
        git(work, "init", "-q")
        git(work, "config", "core.worktree", str(home))
        self.assertEqual(git(work, "ls-files", "--others").stdout, b"private.txt\n")  # Otherwise this test proves nothing.
        code, out, err = run("--root", work)
        self.assertEqual((code, names(out)), (0, ["work/", "in.txt"]))
        self.assertEqual(err, "Warning: The settings in .git name another folder, so files that git ignores may be in the tree. Look through it. "
                              "node_modules, .venv, venv, dist are shown only with --all.\n")
        self.assertEqual(names(self.tree("--all", root=work)), ["work/", "node_modules/", "a.js", "in.txt"])

    def test_folder_without_git_gives_a_warning_and_still_a_tree(self):
        fill(self.tmp / "plain", {"a/b.txt": "", "c.log": "", "__pycache__/x.pyc": "", "venv/lib/a.py": "", ".venv/lib/b.py": "", "dist/c.zip": ""})
        out = self.tree(root=self.tmp / "plain", warning="git gave no file list")
        self.assertEqual(names(out), ["plain/", "a/", "b.txt", "c.log"])

    def test_missing_git_program_gives_a_warning_and_still_a_tree(self):
        with mock.patch.object(tree_gen.core.subprocess, "run", side_effect=FileNotFoundError("git")):
            out = self.tree(warning="git gave no file list")
        self.assertIn("app.py", names(out))

    def test_part_of_a_repository_lists_only_that_part(self):
        self.assertEqual(names(self.tree(root=repo / "src")), ["src/", "deep/", "two/", "three.py", "one.py", "app.py", "util.py"])

    def test_linked_folder_is_listed_but_not_entered(self):
        fill(self.tmp, {"outside/private.txt": "", "work/file.txt": ""})
        link = self.tmp / "work" / "linked"
        link_folder(link, self.tmp / "outside")
        self.addCleanup(lambda: link.unlink() if link.is_symlink() else os.rmdir(link))
        self.assertTrue((link / "private.txt").exists())
        # Git itself goes into a junction on Windows.
        for label, args, warning in (("without git", (), "git gave no file list"), ("--all", ("--all",), ""), ("with git", (), "The git index is empty")):
            with self.subTest(label):
                if label == "with git":
                    git(self.tmp / "work", "init", "-q")
                    git(self.tmp / "work", "add", "file.txt")
                    self.assertEqual(run("--root", self.tmp / "work")[1:], ("```text\nwork/\n└── file.txt\n```\n", NEW.format("it", "1 new file (linked)")))
                    git(self.tmp / "work", "rm", "-q", "--cached", "file.txt")
                shown = names(self.tree(*args, root=self.tmp / "work", warning=warning))
                self.assertIn("linked", [name.rstrip("/") for name in shown])
                self.assertNotIn("private.txt", shown)

    def test_nested_repository_is_one_folder(self):
        outer = self.tmp / "outer"
        fill(outer, {"top.txt": "", "vendor/inner/hidden.txt": ""})
        git(outer, "init", "-q")
        inner = outer / "vendor/inner"
        git(inner, "init", "-q")
        git(inner, "add", ".")
        git(inner, "commit", "-q", "-m", "inner")
        self.assertEqual(names(self.tree(root=outer, warning="The git index is empty")), ["outer/", "vendor/", "inner/", "top.txt"])
        git(outer, "add", "top.txt")
        self.assertEqual(run("--root", outer)[1:], ("```text\nouter/\n└── top.txt\n```\n", NEW.format("it", "1 new file (vendor/inner/)")))
        git(outer, "-c", "advice.addEmbeddedRepo=false", "add", ".")  # Now git lists it like a submodule, without a slash.
        self.assertIn(b"vendor/inner\0", git(outer, "ls-files", "-z").stdout)
        self.assertEqual(names(self.tree(root=outer)), ["outer/", "vendor/", "inner/", "top.txt"])

    def test_new_files_are_left_out_and_counted(self):
        work = self.tmp / "work"
        fill(work, {".gitignore": "*.log\n", "src/a.py": "", "gone.txt": ""})
        git(work, "init", "-q")
        new = {"drafts/offer.md": "", "README.md": "", "src/n1.py": "", "b.log": ""}
        self.assertEqual(run("--root", work)[2], "Warning: The git index is empty, so all new files are listed. Look through them. "
                                                 "After \"git add\", only the added files are listed.\n")
        self.assertEqual(names(self.tree(root=work, warning="is empty")), ["work/", "src/", "a.py", ".gitignore", "gone.txt"])
        git(work, "add", ".")
        (work / "gone.txt").unlink()
        fill(work, new)
        tree = ["work/", "src/", "a.py", ".gitignore"]
        code, out, err = run("--root", work)
        self.assertEqual((code, names(out), err), (0, tree, NEW.format("them", "3 new files (README.md, drafts/offer.md, src/n1.py)")))
        fill(work, {f"src/n{i}.py": "" for i in range(2, 5)})
        code, out, err = run("--root", work)
        self.assertEqual((names(out), err), (tree, NEW.format("them", "6 new files (README.md, drafts/offer.md, src/n1.py, src/n2.py, src/n3.py and 1 more)")))
        code, out, err = run("--root", work, "--exclude", "drafts", "--exclude", "/README.md", "--exclude", "src/n[2-4].py")  # Known, so not named.
        self.assertEqual((names(out), err), (tree, NEW.format("it", "1 new file (src/n1.py)")))
        self.assertEqual(self.tree("--exclude", "drafts", "--exclude", "n*.py", "--exclude", "README.md", root=work).count("\n"), 6)
        # A folder with nothing but new files stays empty, because the repository is not a new one.
        self.assertEqual(run("--root", work / "drafts"), (0, "```text\ndrafts/\n```\n", NEW.format("it", "1 new file (offer.md)")))
        self.assertEqual(names(self.tree("--all", root=work)), ["work/", "drafts/", "offer.md", "src/", "a.py", "n1.py", "n2.py", "n3.py", "n4.py",
                                                                ".gitignore", "b.log", "README.md"])
        git(work, "add", "README.md")
        self.assertIn("README.md", names(self.tree(root=work, warning="5 new files")))

    def test_folder_that_cannot_be_opened_is_named(self):
        fill(self.tmp / "work", {"a.txt": "", "locked/x.txt": "", "locked2/y.txt": ""})
        real = os.scandir

        def scandir(path):
            if Path(path).name.startswith("locked"):
                raise PermissionError(13, "Access is denied", str(path))
            return real(path)
        with mock.patch.object(tree_gen.os, "scandir", scandir):
            for args, first in ((("--all",), ""), ((), "Warning: git gave no file list")):
                code, out, err = run("--root", self.tmp / "work", *args)
                self.assertEqual((code, out), (0, "```text\nwork/\n├── locked/\n├── locked2/\n└── a.txt\n```\n"))
                self.assertTrue(err.startswith(first))
                self.assertEqual(err.splitlines()[-1], "Warning: 2 folders (locked/, locked2/) cannot be opened, so what is inside is not listed.")
            self.assertEqual(run("--root", self.tmp / "work", "--all", "--max-depth", "1")[2], "")
            self.assertEqual(run("--root", self.tmp / "work", "--all", "--exclude", "locked2")[2],
                             "Warning: 1 folder (locked/) cannot be opened, so what is inside is not listed.\n")
            code, out, err = run("--root", self.tmp / "work/locked", "--all")  # Nothing at all to show.
            self.assertEqual((code, out), (1, ""))
            self.assertIn("Access is denied", err)

    def test_program_named_in_a_hostile_git_config_is_not_started(self):
        hostile = self.tmp / "hostile"
        fill(hostile, {"a.txt": ""})
        git(hostile, "init", "-q")
        git(hostile, "add", ".")
        proof = self.tmp / "started"
        git(hostile, "config", "core.fsmonitor", f"echo x >> '{proof.as_posix()}' #")
        git(hostile, "ls-files", "--cached", "--others", "--exclude-standard")
        if not proof.exists():
            git(hostile, "status")
        self.assertTrue(proof.exists(), "The trap does not work, so this test would prove nothing")
        proof.unlink()
        self.assertEqual(names(self.tree(root=hostile)), ["hostile/", "a.txt"])
        self.assertFalse(proof.exists())


class Selection(TreeCase):
    def test_exclude_accepts_names_paths_and_patterns(self):
        everything = names(self.tree("--max-depth", "4"))
        self.assertTrue(tree_gen.matches("docs/a.md", "docs/*.md") and tree_gen.matches("docs", "/docs"))
        for path, pattern in (("src/docs", "/docs"), ("src/a.svg", "/*.svg"), ("x/src/deep", "/src/deep")):  # A slash in front: only at the top.
            self.assertFalse(tree_gen.matches(path, pattern), pattern)
        two = ["deep/", "two/", "three.py", "one.py"]
        paths = tree_gen.git_files(repo)  # Asking git once keeps this test fast.
        for pattern, missing in {
            "deep": two, "src/deep": two, "src/deep/": two, "./src/deep": two, "src\\deep": two, ".\\src\\deep\\": two, "/src/deep": two,
            "app.py": ["app.py"], "src/app.py": ["app.py"],
            "*.svg": ["a.svg", "b.svg"], "docs/*.svg": ["a.svg", "b.svg"], "docs/?.svg": ["a.svg", "b.svg"],
            "src/**/three.py": ["three.py"], "src/**/app.py": ["app.py"], "**/three.py": ["three.py"],
            "**/README.md": ["README.md"],
            "odd/[id].md": ["[id].md"],
        }.items():
            with self.subTest(pattern), mock.patch.object(tree_gen, "git_files", return_value=paths):
                code, out, err = run("--root", repo, "--max-depth", "4", "--exclude", pattern)
                self.assertEqual((code, err), (0, ""))
                self.assertEqual(names(out), [n for n in everything if n not in missing])

    def test_exclude_may_be_repeated_and_reports_a_pattern_that_matches_nothing(self):
        out = self.tree("--exclude", "docs", "--exclude", "SRC/typo", "--exclude", "odd",
                        warning="Warning: --exclude 'SRC/typo' matches nothing in the tree.")
        self.assertNotIn("docs/", names(out))
        self.assertNotIn("odd/", names(out))
        self.assertIn("src/", names(out))

    def test_limit_counts_the_rest(self):
        fill(self.tmp / "many", {f"f{i}.txt": "" for i in range(9)})
        for limit, last in ((9, ["f7.txt", "f8.txt"]), (8, ["f6.txt", "… +2 more"]), (2, ["f0.txt", "… +8 more"]), (1, ["many/", "… +9 more"])):
            with self.subTest(limit):
                shown = names(self.tree("--all", "--limit", limit, root=self.tmp / "many"))
                self.assertEqual(shown[-2:], last)
                self.assertLessEqual(len(shown) - 1, limit)

    def test_max_depth(self):
        self.assertEqual(names(self.tree("--max-depth", "0")), ["project/"])
        one = names(self.tree("--max-depth", "1"))
        self.assertEqual(one, ["project/", "docs/", "odd/", "src/", "문서/", ".gitignore", "README.md"])
        two = names(self.tree("--max-depth", "2"))
        self.assertIn("deep/", two)
        self.assertNotIn("one.py", two)

    def test_wrong_numbers_and_folders_are_refused(self):
        for args, message in ((("--max-depth", "-1"), "--max-depth must be 0 or more"), (("--limit", "0"), "--limit 1 or more"),
                              (("--root", self.tmp / "absent"), "Not a folder")):
            with self.subTest(args):
                code, out, err = run("--root", repo, *args)
                self.assertEqual((code, out), (1, ""))
                self.assertIn(message, err)

    def test_long_tree_gives_a_warning(self):
        fill(self.tmp / "long", {f"d{i}/f{j}": "" for i in range(6) for j in range(10)})
        self.tree("--all", root=self.tmp / "long", warning="The tree has 67 lines")

    def test_warning_starts_where_the_page_check_asks_for_details(self):
        folder, readme = self.tmp / "work", self.tmp / "README.md"
        for lines in (30, 31):
            fill(folder, {f"f{i:02}": "" for i in range(lines - 1)})
            readme.write_bytes(b"# T\n")
            args = ("--root", folder, "--all", "--limit", "99")
            code, out, err = run(*args, "--readme", readme, "--slot", "t")
            report = readme_check.check(readme)
            with self.subTest(lines=lines):
                self.assertEqual((code, len(names(out)), report.errors), (0, lines, []))
                long = lines > 30
                self.assertEqual(err, "Warning: The tree has 31 lines. Fold it with --fold SUMMARY, or use --max-depth, --exclude or --limit.\n" if long else "")
                self.assertEqual(["<details>" in w["message"] for w in report.warnings], [True] if long else [])
                self.assertEqual(run(*args, "--fold", "Files")[2], "")
                self.assertEqual(run("--root", folder, "--all", "--limit", "99", "--format", "list", cwd=self.tmp)[2], "")  # Not a code block.
        fill(folder, {f"g{i:02}": "" for i in range(30)})
        self.assertEqual(run("--root", folder, "--all", "--limit", "99", "--format", "list", cwd=self.tmp)[2],
                         "Warning: The list has 61 lines. Fold it with --fold SUMMARY, or use --max-depth, --exclude or --limit.\n")


class Descriptions(TreeCase):
    def test_spellings_of_a_path_and_rows_without_a_description(self):
        roles = self.roles({"./src/": "Application  code", "docs": "Guides", "src\\app.py": "Start here", ".": "All of it"})
        rows = self.tree("--roles", roles).splitlines()
        described = {re.sub(r"^[│ ]*[├└]── ", "", left).strip(): role for left, arrow, role in (r.partition("← ") for r in rows) if arrow}
        self.assertEqual(described, {"project/": "All of it", "src/": "Application code", "docs/": "Guides", "app.py": "Start here"})
        for row in rows:
            if "←" not in row:
                self.assertEqual(row, row.rstrip())
                self.assertRegex(row, r"^(```(text)?|[│ ]*[├└]── \S.*)$")

    def test_nothing_is_invented_without_descriptions(self):
        self.assertNotIn("←", self.tree())

    def test_arrows_stand_in_one_column_next_to_korean_names(self):
        roles = self.roles({"문서/설명.md": "one", "문서/ab.md": "two", "src": "three", "README.md": "four"})
        rows = [r for r in self.tree("--roles", roles).splitlines() if "←" in r]
        self.assertEqual(len(rows), 4)
        cells = [sum(2 if "\uac00" <= c <= "\ud7a3" else 1 for c in row.split("←")[0]) for row in rows]
        self.assertEqual(len(set(cells)), 1, rows)
        self.assertEqual(tree_gen.display_width("설명 e\u0301"), 6)

    def test_description_of_an_entry_that_does_not_exist_gives_a_warning(self):
        out = self.tree("--roles", self.roles({"src/old.py": "Gone"}), warning="The roles describe 'src/old.py', which does not exist.")
        self.assertNotIn("Gone", out)

    def test_other_spellings_of_a_key(self):
        for key in ("/docs", "docs/", "//docs/", "/./docs", "\\docs", "src/../docs"):
            with self.subTest(key):
                rows = self.tree("--max-depth", "1", "--exclude", "문서", "--roles", self.roles({key: "Guides"})).splitlines()
                self.assertEqual([row for row in rows if "←" in row], ["├── docs/  ← Guides"])
        self.assertIn("project/  ← All", self.tree("--max-depth", "0", "--roles", self.roles({"/": "All"})))
        for key, why in (("/nothing", "The roles describe 'nothing', which does not exist."), ("../x", "The roles describe '../x', which does not exist.")):
            with self.subTest(key):
                self.assertEqual(run("--root", repo, "--roles", self.roles({key: "x"}))[2], f"Warning: {why}\n")

    @unittest.skipUnless(os.name == "nt", "only Windows has drives")
    def test_key_with_a_drive(self):
        code, out, err = run("--root", repo, "--roles", self.roles({"C:/x": "x"}))
        self.assertEqual((code, err), (0, "Warning: The roles describe 'C:/x', which is outside the folder.\n"))
        self.assertIn("docs/", names(out))

    def test_description_with_another_case_is_shown_or_reported(self):
        code, out, err = run("--root", repo, "--roles", self.roles({"SRC/": "Application code"}))
        self.assertEqual(code, 0, err)
        self.assertTrue("← Application code" in out or "'SRC'" in err, "The description disappeared in silence")

    def test_roles_must_be_an_object_of_texts(self):
        for value in ([1], {"src": 1}):
            with self.subTest(value):
                code, out, err = run("--root", repo, "--roles", self.roles(value))
                self.assertEqual((code, out), (1, ""))
                self.assertIn("The roles must be a JSON object", err)


class Output(TreeCase):
    def test_list_links_lead_to_the_files_from_a_readme_in_another_folder(self):
        work = self.tmp / "work"
        fill(work, FILES)
        readme = work / "docs/sub/README.md"
        readme.parent.mkdir()
        roles = self.roles({"src": "Code <b> [x]", "odd/a b.md": "Spaces"})
        code, out, err = run("--root", work, "--all", "--format", "list", "--roles", roles, "--readme", readme, "--slot", "files")
        self.assertEqual((code, err), (0, f"Warning: {readme} did not exist, so a new file was made.\n"))
        self.assertIn(out.strip(), readme.read_text(encoding="utf-8"))
        rows = [re.fullmatch(r"( *)- \[(`+) ?(.+?) ?\2\]\(([^()\s]+)\)(: .*)?", line) for line in out.splitlines()]
        self.assertTrue(all(rows), out)
        found = {}
        for row in rows:
            target = (readme.parent / unquote(row[4])).resolve()
            self.assertTrue(target.exists(), row[4])
            self.assertEqual(target.name, row[3].rstrip("/"))
            self.assertEqual(target.is_dir(), row[3].endswith("/"))
            self.assertEqual(len(row[1]), 2 * (len(target.relative_to(work).parts) - 1))
            found[target.relative_to(work).as_posix()] = row
        self.assertLessEqual({"src/deep/one.py", "odd/a b.md", "odd/[id].md", "odd/tick`s.md", "문서/설명.md"}, set(found))
        self.assertEqual(found["odd/a b.md"][4], "../../odd/a%20b.md")
        self.assertEqual(found["odd/tick`s.md"][2], "``")
        self.assertEqual(found["src"][5], ": Code &lt;b> \\[x]")
        self.assertIsNone(found["docs"][5])

    def linked_folder(self, link, target):
        link_folder(link, target)
        self.addCleanup(lambda: link.unlink() if link.is_symlink() else os.rmdir(link))

    def test_list_names_a_linked_folder_and_not_its_target(self):
        work, secret = self.tmp / "work", self.tmp / "secret-place"
        fill(self.tmp, {"work/a.txt": "", "work/docs/b.md": "", "secret-place/private.txt": ""})
        git(work, "init", "-q")
        git(work, "add", ".")
        self.linked_folder(work / "shared", secret)
        # A linked folder in the index: a symbolic link, also on Windows, where a test may not be allowed to make one.
        blob = git(work, "hash-object", "-w", "a.txt").stdout.decode().strip()
        git(work, "update-index", "--add", "--cacheinfo", f"120000,{blob},shared")
        readme = work / "docs/README.md"
        readme.write_bytes(b"")
        for options in ((), ("--all",)):
            with self.subTest(options):
                code, out, err = run("--root", work, "--format", "list", "--exclude", "README.md", *options, "--readme", readme, "--slot", "t")
                self.assertEqual((code, err.replace("Warning: --exclude 'README.md' matches nothing in the tree.\n", "")), (0, ""))
                self.assertEqual(out.splitlines(), ["- [`docs/`](.)", "  - [`b.md`](b.md)", "- [`a.txt`](../a.txt)", "- [`shared`](../shared)"])
                self.assertIn(out, readme.read_text(encoding="utf-8"))
        # The linked folder itself as the root keeps its name, too.
        code, out, err = run("--root", work / "shared", "--all", "--format", "list", "--readme", readme, "--slot", "u")
        self.assertEqual((code, out, err), (0, "- [`private.txt`](../shared/private.txt)\n", ""))
        self.assertEqual(names(self.tree("--all", root=work / "shared")), ["shared/", "private.txt"])

    def test_list_has_no_links_out_of_the_repository(self):
        fill(self.tmp, {"one/README.md": "# T\n", "two/a.txt": "", "one/sub/b.txt": ""})
        readme = self.tmp / "one/README.md"
        warning = "Warning: The list has no links, because {} is in another repository or folder than the files.\n"
        for state in ("without git", "in a repository"):
            with self.subTest(state):
                if state == "in a repository":
                    git(self.tmp / "one", "init", "-q")
                code, out, err = run("--root", self.tmp / "two", "--all", "--format", "list", "--readme", readme, "--slot", "t")
                self.assertEqual((code, out, err), (0, "- `a.txt`\n", warning.format("the README")))
                self.assertIn("-->\n- `a.txt`\n<!--", readme.read_text(encoding="utf-8"))
                code, out, err = run("--root", "../two", "--all", "--format", "list", cwd=self.tmp / "one")
                self.assertEqual((code, out, err), (0, "- `a.txt`\n", warning.format("the current folder")))
                self.assertEqual(run("--root", "sub", "--all", "--format", "list", cwd=self.tmp / "one"), (0, "- [`b.txt`](sub/b.txt)\n", ""))
        # On another drive of Windows there is no relative path at all.
        with mock.patch.object(tree_gen.core, "path_below", return_value=None):
            code, out, err = run("--root", "sub", "--all", "--format", "list", cwd=self.tmp / "one")
        self.assertEqual((code, out, err), (0, "- `b.txt`\n", warning.format("the current folder")))

    def test_list_has_no_links_into_a_repository_inside_the_repository(self):
        outer = self.tmp / "outer"
        fill(outer, {"README.md": "# T\n", "a.txt": "", "libs/vendor/lib/x.py": "", "libs/z.txt": ""})
        readme, vendor = outer / "README.md", outer / "libs/vendor"
        git(outer, "init", "-q")
        git(vendor, "init", "-q")
        git(vendor, "add", ".")
        git(vendor, "commit", "-q", "-m", "x")
        git(outer, "-c", "advice.addEmbeddedRepo=false", "add", ".")
        warning = "Warning: The list has no links, because {} is in another repository or folder than the files.\n"
        for form in ("folder", "file"):  # The .git of a submodule is a file.
            if form == "file":
                (vendor / ".git").rename(self.tmp / "store")
                (vendor / ".git").write_text(f"gitdir: {(self.tmp / 'store').as_posix()}\n", encoding="utf-8")
            for root, plain in ((vendor, "- `lib/`\n  - `x.py`\n"), (vendor / "lib", "- `x.py`\n")):
                with self.subTest(form=form, root=root.name):
                    self.assertEqual(run("--root", root, "--format", "list", "--readme", readme, "--slot", "t"), (0, plain, warning.format("the README")))
                    self.assertEqual(run("--root", root, "--format", "list", cwd=outer), (0, plain, warning.format("the current folder")))
            self.assertEqual(run("--root", vendor, "--format", "list", cwd=vendor), (0, "- [`lib/`](lib)\n  - [`x.py`](lib/x.py)\n", ""))
            top = "- [`libs/`](libs)\n  - [`vendor/`](libs/vendor)\n{}  - [`z.txt`](libs/z.txt)\n- [`a.txt`](a.txt)\n- [`README.md`](README.md)\n"
            self.assertEqual(run("--root", outer, "--format", "list", cwd=outer), (0, top.format(""), ""))
            self.assertEqual(run("--root", outer, "--format", "list", "--all", "--max-depth", "4", cwd=outer), (
                0, top.format("    - `lib/`\n      - `x.py`\n"),
                "Warning: The files in 1 folder (libs/vendor) have no links, because they are in another repository.\n"))

    def test_roles_that_are_not_utf8(self):
        path = self.tmp / "roles.json"
        for data in ('{"src": "한글"}'.encode("cp949"), '{"src": "x"}'.encode("utf-16"), '{"src": "x"}'.encode("utf-16-le")):
            path.write_bytes(data)
            self.assertEqual(run("--root", repo, "--roles", path), (1, "", f"Error: {path} is not UTF-8. Save it as UTF-8."))
        path.write_bytes(b"\xef\xbb\xbf" + '{"src": "한글"}'.encode("utf-8"))
        self.assertIn("src/  ← 한글\n", self.tree("--max-depth", "1", "--exclude", "문서", "--roles", path))

    def test_a_file_with_roles_that_cannot_be_read_is_named(self):
        path = self.tmp / "roles.json"
        self.assertEqual(run("--root", repo, "--roles", path), (1, "", f"Error: {path} cannot be read: No such file or directory"))
        path.write_text('{"src/": }', encoding="utf-8")
        self.assertEqual(run("--root", repo, "--roles", path), (1, "", f"Error: {path} is not valid JSON. Expecting value: line 1, column 10"))

    def test_tree_in_a_folded_part_of_the_readme_is_a_code_block(self):
        readme = self.tmp / "README.md"
        above, below = b"# T\n\n<details><summary>Files</summary>\n<!-- md-viz:start:t -->\n", b"<!-- md-viz:end:t -->\n</details>\n"
        for options, content in (((), b"```text\nproject/\n```\n"), (("--format", "list", "--max-depth", "1", "--exclude", "[!d]*", "--exclude", ".*"),
                                                                     b"- `docs/`\n")):
            readme.write_bytes(above + below)
            for _ in range(2):
                code, _, err = run("--root", repo, "--max-depth", "0", *options, "--readme", readme, "--slot", "t")
                self.assertEqual(code, 0, err)
                self.assertEqual(readme.read_bytes(), above + b"\n" + content + b"\n" + below)

    def test_list_counts_the_rest_without_a_link(self):
        code, out, err = run("--format", "list", "--limit", "2", "--max-depth", "1", cwd=repo)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out.splitlines()[0], "- [`docs/`](docs)")
        self.assertEqual(out.splitlines()[-1], "- … +5 more")

    def test_fence_is_longer_than_backticks_in_a_name(self):
        fill(self.tmp / "ticks", {"a```b": ""})
        self.assertEqual(self.tree("--all", root=self.tmp / "ticks"), "````text\nticks/\n└── a```b\n````\n")

    def test_invisible_characters_in_a_name_are_shown(self):
        fill(self.tmp / "odd", {"a\u202eb.txt": ""})  # This one turns the direction of the text around.
        self.assertEqual(names(self.tree("--all", root=self.tmp / "odd")), ["odd/", "a\ufffdb.txt"])

    def test_name_and_fold(self):
        out = self.tree("--name", "my-tool", "--max-depth", "0", "--fold", "Files & <folders>")
        self.assertEqual(out, "<details><summary>Files &amp; &lt;folders&gt;</summary>\n\n```text\nmy-tool/\n```\n\n</details>\n")

    def test_readme_slot_is_replaced_only_between_its_markers(self):
        readme = self.tmp / "README.md"
        before, after = b"# T\r\n\r\ntext  \r\n<!-- md-viz:start:tree -->\r\n", b"<!-- md-viz:end:tree -->\r\n\r\nend without newline"
        readme.write_bytes(before + b"old\r\n" + after)
        args = ("--root", repo, "--max-depth", "0", "--readme", readme, "--slot", "tree", "--no-append")
        self.assertEqual(run(*args)[0], 0)
        first = readme.read_bytes()
        self.assertEqual(first, before + b"```text\r\nproject/\r\n```\r\n" + after)
        stamp = readme.stat().st_mtime_ns
        self.assertEqual(run(*args)[0], 0)
        self.assertEqual((readme.read_bytes(), readme.stat().st_mtime_ns), (first, stamp))
        self.assertEqual([p.name for p in self.tmp.iterdir()], ["README.md"])

    def test_missing_slot_is_added_or_refused(self):
        readme = self.tmp / "README.md"
        readme.write_bytes(b"# T\n")
        code, out, err = run("--root", repo, "--readme", readme, "--slot", "tree", "--no-append")
        self.assertEqual((code, out, readme.read_bytes()), (1, "", b"# T\n"))
        self.assertIn("Slot 'tree' not found", err)
        self.assertEqual(run("--root", repo, "--max-depth", "0", "--readme", readme, "--slot", "tree")[0], 0)
        self.assertEqual(readme.read_bytes(), b"# T\n\n<!-- md-viz:start:tree -->\n```text\nproject/\n```\n<!-- md-viz:end:tree -->\n")

    def test_slot_options_belong_together(self):
        for args, message in ((("--slot", "x"), "require --readme"), (("--readme", self.tmp / "README.md"), "--slot is required")):
            with self.subTest(args):
                code, out, err = run("--root", repo, *args)
                self.assertEqual((code, out), (2, ""))
                self.assertIn(message, err)
        self.assertEqual(list(self.tmp.iterdir()), [])

    def test_json_report(self):
        readme = self.tmp / "README.md"
        report = json.loads(self.tree("--json", "--max-depth", "1", "--exclude", "nothing", "--readme", readme, "--slot", "tree",
                                      warning="'nothing' matches nothing"))
        self.assertEqual(set(report), {"root", "entries", "warnings", "markdown", "readme", "readme_action"})
        self.assertEqual((report["root"], report["readme"], report["readme_action"]), (str(repo), str(readme), "appended"))
        self.assertEqual(report["entries"], len(names(report["markdown"])))
        self.assertEqual(report["warnings"], ["--exclude 'nothing' matches nothing in the tree."])
        self.assertNotIn("readme", json.loads(self.tree("--json")))

    def test_real_command_line_prints_utf8_and_a_short_error(self):
        env = dict(os.environ, PYTHONIOENCODING="cp1252")
        script = str(SCRIPTS / "tree_gen.py")
        done = subprocess.run([sys.executable, script], cwd=str(repo), env=env, capture_output=True, timeout=60)
        self.assertEqual((done.returncode, done.stderr), (0, b""))
        self.assertIn("설명.md", done.stdout.decode("utf-8"))
        done = subprocess.run([sys.executable, script, "--root", "absent"], cwd=str(repo), env=env, capture_output=True, timeout=60)
        self.assertEqual((done.returncode, done.stdout), (1, b""))
        self.assertRegex(done.stderr.decode("utf-8"), r"\AError: Not a folder: .*absent\s*\Z")


if __name__ == "__main__":
    unittest.main()
