"""Exercise the release policy in temporary copies of the plugin and builder, and compare CI and documents with it."""
import ast
from contextlib import contextmanager
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
import zipfile


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugins/md-viz/skills/md-viz/scripts"


@contextmanager
def linked_directory(path, target):
    if os.name == "nt":
        # Unlike Windows symlinks, local junctions do not require developer mode.
        subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(path), str(target)],
                       check=True, capture_output=True, timeout=10)
    else:
        path.symlink_to(target, target_is_directory=True)
    try:
        yield
    finally:
        if os.name == "nt":
            path.rmdir()
        else:
            path.unlink()


class ReleasePolicyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()  # The temporary folder of macOS is a link.
        self.root = self.base / "fixture repo"
        self.plugin = self.root / "plugins/md-viz"
        self.script = self.root / "tools/build_release_zip.py"
        self.script.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "tools/build_release_zip.py", self.script)
        shutil.copyfile(ROOT / "CHANGELOG.md", self.root / "CHANGELOG.md")
        shutil.copytree(ROOT / "plugins/md-viz", self.plugin, symlinks=True,
                        ignore=shutil.ignore_patterns("__pycache__"))
        spec = importlib.util.spec_from_file_location("release_fixture", self.script)
        self.builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.builder)
        self.version = json.loads((self.plugin / "plugin.json").read_bytes())["version"]
        self.out = self.base / "release"
        self.out.mkdir()
        self.archive = self.out / f"md-viz-plugin-{self.version}.zip"
        self.sums = self.out / "SHA256SUMS.txt"
        self.archive.write_bytes(b"prior archive")
        self.sums.write_bytes(b"prior checksum")

    def assert_preserved(self):
        self.assertEqual(self.archive.read_bytes(), b"prior archive")
        self.assertEqual(self.sums.read_bytes(), b"prior checksum")
        self.assertEqual(set(self.out.iterdir()), {self.archive, self.sums})

    def assert_rejected(self, reason):
        with self.assertRaisesRegex(ValueError, reason):
            self.builder.build_zip("auto", self.out)
        self.assert_preserved()

    def test_cli_exact_payload_canonical_order_date_of_the_changelog_and_checksum(self):
        env = os.environ.copy()
        env.pop("SOURCE_DATE_EPOCH", None)
        args = [sys.executable, "-B", str(self.script), "--version", "auto", "--out", str(self.out)]
        result = subprocess.run(args, cwd=self.base, env=env, check=True,
                                capture_output=True, timeout=20)
        meta = json.loads(result.stdout)
        data = self.archive.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        epoch = self.builder.release_epoch(self.version)
        released = time.gmtime(epoch)
        payload = self.builder.read_payload()
        self.assertEqual(len(payload), 19)
        self.assertEqual(set(payload), self.builder.PLUGIN_FILES)
        names = ["md-viz/" + key for key in sorted(payload)]
        self.assertEqual(meta, {
            "zip_name": self.archive.name, "zip_path": str(self.archive),
            "bytes": len(data), "sha256": digest, "entries": names, "sums_path": str(self.sums),
        })
        self.assertEqual(self.sums.read_bytes(), f"{digest}  {self.archive.name}\n".encode())
        with zipfile.ZipFile(self.archive) as zip_file:
            self.assertEqual(zip_file.namelist(), names)
            for key, contents in payload.items():
                info = zip_file.getinfo("md-viz/" + key)
                self.assertEqual(info.date_time, released[:3] + (0, 0, 0))
                self.assertEqual(info.compress_type, zipfile.ZIP_STORED)
                # What else could differ between two computers: the system, the file mode and the version numbers.
                self.assertEqual((info.create_system, info.external_attr >> 16), (3, 0o100644))
                self.assertEqual((info.create_version, info.extract_version, info.flag_bits, info.extra), (20, 20, 0, b""))
                self.assertEqual(zip_file.read(info), contents)
                source = (self.plugin / key).read_bytes()  # The checkout may have CRLF, the ZIP never has.
                self.assertEqual(contents, source if key.endswith(".png") else source.replace(b"\r\n", b"\n"))
        # A CRLF checkout and a tagged release must produce the default ZIP bytes.
        (self.plugin / "README.md").write_bytes(payload["README.md"].replace(b"\n", b"\r\n"))
        self.builder.build_zip("v" + self.version, self.out, epoch=epoch)
        self.assertEqual(data, self.archive.read_bytes())
        with mock.patch.dict(os.environ, {"SOURCE_DATE_EPOCH": "1797984000"}):
            self.builder.build_zip(self.version, self.out)
            with zipfile.ZipFile(self.archive) as zip_file:
                self.assertEqual(zip_file.infolist()[0].date_time, (2026, 12, 23, 0, 0, 0))
            self.builder.build_zip(self.version, self.out, epoch=epoch)
            self.assertEqual(data, self.archive.read_bytes())

    def test_the_date_comes_from_the_heading_of_this_version(self):
        log = self.root / "CHANGELOG.md"
        other = "## [9.9.9] - 2030-01-01\n\n## [{}] - {}\n"
        for ends in ("\n", "\r\n"):
            log.write_bytes(other.format(self.version, "2027-02-03").replace("\n", ends).encode())
            self.assertEqual(self.builder.fixed_zip_time(self.builder.release_epoch(self.version)), (2027, 2, 3, 0, 0, 0))
        env = {key: value for key, value in os.environ.items() if key != "SOURCE_DATE_EPOCH"}
        with mock.patch.dict(os.environ, env, clear=True):
            for version, date, reason in ((self.version, "Unreleased", "CHANGELOG.md has no heading"), (self.version, "2027-13-01", "2027-13-01"),
                                          (self.version.replace(".", "x"), "2027-02-03", "CHANGELOG.md has no heading")):
                with self.subTest(version=version, date=date):
                    log.write_bytes(other.format(version, date).encode())
                    self.assert_rejected(reason)

    def test_a_refusal_is_one_line_and_not_a_traceback(self):
        for args, message in ((["--version", "9.9.9"], f"Version mismatch: requested 9.9.9, plugin manifests have {self.version}"),
                              (["--version", "auto", "--epoch", "0"], "ZIP timestamps must be in 1980-2107"),
                              (["--version", "auto", "--epoch", "1" + "0" * 30], None)):  # The words of this one come from Python.
            with self.subTest(args=args):
                done = subprocess.run([sys.executable, "-B", str(self.script), *args, "--out", str(self.out)], cwd=self.base,
                                      capture_output=True, encoding="utf-8", timeout=60)
                self.assertEqual((done.returncode, done.stdout), (1, ""), done.stderr)
                self.assertRegex(done.stderr, r"\AERROR: .+\n\Z")
                if message:
                    self.assertEqual(done.stderr, f"ERROR: {message}\n")
                self.assert_preserved()

    def test_extra_missing_and_unexpected_directories_are_rejected(self):
        extra = self.plugin / ".local-note"
        extra.write_bytes(b"unlisted")
        self.assert_rejected("unexpected plugin entry")
        extra.unlink()
        extra.mkdir()
        self.assert_rejected("unexpected plugin entry")
        extra.rmdir()
        (self.plugin / "skills/md-viz/SKILL.md").unlink()
        self.assert_rejected("missing plugin files")

    def test_ordinary_cache_files_only_and_no_loose_bytecode(self):
        normal = self.builder.read_payload()
        cache = self.plugin / "skills/md-viz/scripts/__pycache__"
        cache.mkdir()
        pyc = cache / "badge.cpython-312.pyc"
        pyc.write_bytes(b"generated")
        self.assertEqual(normal, self.builder.read_payload())
        pyc.rename(cache.parent / pyc.name)
        self.assert_rejected("unexpected plugin entry")
        (cache.parent / pyc.name).unlink()
        (cache / "unlisted.txt").touch()
        self.assert_rejected("unexpected plugin entry")
        (cache / "unlisted.txt").unlink()
        pyc.mkdir()
        self.assert_rejected("unlinked regular file")
        pyc.rmdir()
        os.link(self.sums, pyc)
        self.assert_rejected("unlinked regular file")

    def test_linked_manifest_rejected_before_read(self):
        manifest = self.plugin / "plugin.json"
        manifest.unlink()
        outside = self.base / "outside"
        outside.write_bytes(b"invalid JSON")
        os.link(outside, manifest)
        self.assert_rejected("unlinked regular file")
        if os.name != "nt":
            manifest.unlink()
            manifest.symlink_to(outside)
            self.assert_rejected("linked path")

    def test_directory_links_rejected_at_every_boundary(self):
        cache = self.plugin / "skills/md-viz/scripts/__pycache__"
        cache.mkdir()
        for path in (cache, self.plugin / "skills", self.plugin, self.plugin.parent, self.root):
            with self.subTest(path=path.name):
                moved = self.base / "linked directory"
                path.rename(moved)
                with linked_directory(path, moved):
                    self.assert_rejected("linked path")
                moved.rename(path)

    def test_manifest_and_cli_versions_must_be_safe_and_agree(self):
        with self.assertRaisesRegex(ValueError, "Version mismatch"):
            self.builder.build_zip("0.0.0-mismatch", self.out)
        manifest = self.plugin / "plugin.json"
        obj = json.loads(manifest.read_bytes())
        for version, error in (("1/../../other", "invalid plugin version"),
                               ("1:alt", "invalid plugin version"),
                               ("0.0.0-mismatch", "Manifest version mismatch")):
            with self.subTest(version=version):
                manifest.write_text(json.dumps(dict(obj, version=version)), encoding="utf-8")
                self.assert_rejected(error)
        manifest.write_text(json.dumps(dict(obj, name="other")), encoding="utf-8")
        self.assert_rejected("invalid plugin identity")

    def test_output_may_not_overlap_payload_or_follow_links(self):
        with self.assertRaisesRegex(ValueError, "filesystem root"):
            self.builder._check_output(Path(self.base.anchor), ())
        for target in (self.plugin, self.plugin / "dist"):
            with self.assertRaisesRegex(ValueError, "inside the plugin"):
                self.builder.build_zip("auto", target)
        self.assertFalse((self.plugin / "dist").exists())
        alias = self.base / "alias"
        with linked_directory(alias, self.out):
            with self.assertRaisesRegex(ValueError, "linked path"):
                self.builder.build_zip("auto", alias / "child")
            self.assertFalse((self.out / "child").exists())
        for target in (self.archive, self.sums):
            external = self.base / "other file"
            os.link(target, external)
            self.assert_rejected("unlinked regular file")
            external.unlink()

    def test_failed_staging_keeps_both_outputs(self):
        with mock.patch.object(zipfile.ZipFile, "writestr", side_effect=OSError("simulated write")):
            with self.assertRaisesRegex(OSError, "simulated write"):
                self.builder.build_zip("auto", self.out)
        self.assert_preserved()

    def test_failed_final_rename_restores_checksum(self):
        replace = Path.replace

        def fail_archive(src, dst):
            if Path(dst) == self.archive:
                raise PermissionError("archive locked")
            return replace(src, dst)

        # Patching os.replace has no effect on Python 3.9, where pathlib keeps its own reference.
        with mock.patch.object(Path, "replace", autospec=True, side_effect=fail_archive):
            with self.assertRaisesRegex(PermissionError, "archive locked"):
                self.builder.build_zip("auto", self.out)
            self.assert_preserved()
            # A first release leaves nothing behind.
            self.archive.unlink()
            self.sums.unlink()
            with self.assertRaisesRegex(PermissionError, "archive locked"):
                self.builder.build_zip("auto", self.out)
            self.assertEqual(list(self.out.iterdir()), [])


def workflow(name="ci.yml"):
    return (ROOT / ".github/workflows" / name).read_text(encoding="utf-8")


def workflow_jobs(name="ci.yml"):
    """{name: its lines} of a workflow."""
    parts = re.split(r"^  ([\w-]+):\n", workflow(name).partition("\njobs:\n")[2], flags=re.M)
    return dict(zip(parts[1::2], parts[2::2]))


class WorkflowTests(unittest.TestCase):
    """The standard library cannot read YAML, so these tests read the lines."""

    def test_every_action_is_pinned_to_a_full_commit_hash(self):
        found = 0
        for path in [*sorted((ROOT / ".github/workflows").glob("*.y*ml")), ROOT / "action.yml"]:
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if line.strip() == "uses: ./":  # The action of this repository.
                    continue
                if not re.match(r"\s*(?:-\s+)?[\"']?uses[\"']?\s*:", line):
                    continue
                found += 1
                with self.subTest(file=path.name, line=number):
                    self.assertRegex(line, r"uses: [\w.-]+/[\w./-]+@[0-9a-f]{40} # v\d+(?:\.\d+)*$")
        self.assertGreaterEqual(found, 8)

    def test_no_plain_value_breaks_the_yaml(self):
        # ": " inside a value without quotes makes the whole file invalid, and GitHub then runs no check at all.
        files = [*(ROOT / ".github").rglob("*.yml"), ROOT / "action.yml"]
        self.assertGreaterEqual(len(files), 6)
        for path in files:
            block = None
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                indent = len(line) - len(line.lstrip(" "))
                if block is not None and (not line.strip() or indent > block):
                    continue
                block = indent if re.search(r": [|>][+-]?$", line) else None
                value = re.match(r" *(?:- )?[\w-]+: +([^'\"{\[|>#].*)", line)
                with self.subTest(file=path.name, line=number):
                    self.assertNotIn("\t", line)
                    self.assertFalse(value and re.search(r":(?: |$)", value[1]), line)

    def test_ci_can_only_read_and_every_job_ends(self):
        signing = ("    ", "", "      contents: read\n      id-token: write\n      attestations: write\n")
        for file, names, more in (("ci.yml", ["verify", "versions", "markdown", "faults", "provenance"], [signing]), ("macos.yml", ["macos"], []), ("agents.yml", ["install"], []),
                                  ("codeql.yml", ["codeql"], [("    ", "", "      contents: read\n      security-events: write\n")])):
            text = workflow(file)
            self.assertEqual(re.findall(r"^( *)permissions:(.*)\n((?:\1 +.*\n)*)", text, re.M), [("", "", "  contents: read\n"), *more])
            self.assertNotIn("pull_request_target", text)
            self.assertNotIn("secrets.", text)
            jobs = workflow_jobs(file)
            self.assertEqual(list(jobs), names)
            for name, job in jobs.items():
                with self.subTest(job=name):
                    self.assertRegex(job, r"(?m)^    timeout-minutes: [1-9]\d?$")
                    self.assertEqual(job.count("actions/checkout@"), 1)
                    self.assertEqual(job.count("persist-credentials: false"), 1)

    def test_the_job_that_signs_runs_after_the_checks_and_never_for_a_pull_request(self):
        job = workflow_jobs()["provenance"]
        self.assertEqual([name for name, text in workflow_jobs().items() if "id-token" in text or "actions/attest" in text], ["provenance"])
        self.assertIn("    needs: [verify]\n    if: github.event_name == 'push' && github.repository == 'Technoetic/md-viz'\n", job)
        # It signs what this commit builds, and nothing else runs in this job.
        self.assertEqual(re.findall(r"^        run: (.*)$", job, re.M), ["python tools/build_release_zip.py --version auto --out dist"])
        self.assertEqual(re.findall(r"uses: ([\w-]+/[\w-]+)@", job), ["actions/checkout", "actions/setup-python", "actions/attest"])
        self.assertTrue(job.endswith("          subject-path: dist/*.zip\n"))

    def test_the_names_that_branch_protection_requires_stay(self):
        job = workflow_jobs()["verify"]
        self.assertIn("    name: Verify plugin, badges, gallery & deterministic release (${{ matrix.os }})\n", job)
        self.assertIn("        os: [ubuntu-latest, windows-latest]\n", job)

    def test_the_required_job_fails_with_every_job_that_it_waits_for(self):
        jobs = workflow_jobs()
        needs = re.search(r"^    needs: \[(.+)\]$", jobs["verify"], re.M)[1].split(", ")
        self.assertEqual(needs, [name for name in jobs if name not in ("verify", "provenance")])
        # Without always() GitHub leaves the job out when another one fails, and that counts as passed.
        self.assertIn("\n    if: always()\n", jobs["verify"])
        first = jobs["verify"].partition("    steps:\n")[2].partition("\n\n")[0]
        self.assertIn("          RESULTS: ${{ join(needs.*.result, ' ') }}\n", first)
        self.assertIn(f'          test "$RESULTS" = "{" ".join(["success"] * len(needs))}"\n', first)
        self.assertNotIn("continue-on-error", first)
        self.assertEqual(re.findall(r"^      - .*\n        if:", jobs["verify"], re.M), [])
        for name in needs:
            self.assertNotIn("macos-", jobs[name], name)

    def test_the_action_checks_the_pages_of_this_repository(self):
        job = workflow_jobs()["verify"]
        self.assertEqual(job.count("        uses: ./\n"), 1)
        self.assertIn("          files: |\n            README.md\n            README.ko.md\n            docs/*.md\n", job)
        self.assertNotIn("continue-on-error", workflow())  # A step that may fail puts a red note on a green run.

    def test_every_package_that_ci_uses_is_looked_after(self):
        text = (ROOT / ".github/dependabot.yml").read_text(encoding="utf-8")
        found = re.findall(r"- package-ecosystem: ([\w-]+)\n    directory: (\S+)\n    schedule:\n      interval: monthly\n", text)
        self.assertEqual(found, [("github-actions", "/"), ("npm", "/tools/agents"), ("pip", "/tests")])
        for _, folder in found[1:]:
            self.assertTrue((ROOT / folder.strip("/")).is_dir(), folder)

    def test_the_oldest_supported_python_is_tested_on_every_system(self):
        rows = re.findall(r"- \{ os: (\w+)-[\w.]+, python: '([\d.]+)' \}", workflow() + workflow("macos.yml"))
        self.assertEqual({system for system, version in rows if version == "3.9"}, {"ubuntu", "macos", "windows"})
        for name in ("CONTRIBUTING.md", "plugins/md-viz/skills/md-viz/SKILL.md"):
            self.assertIn("Python 3.9 or later", (ROOT / name).read_text(encoding="utf-8"), name)

    def test_packages_for_ci_have_a_version_and_a_hash(self):
        self.assertIn("--require-hashes -r tests/requirements-markdown.txt", workflow())
        text = (ROOT / "tests/requirements-markdown.txt").read_text(encoding="utf-8").replace("\\\n", " ")
        lines = [line for line in text.splitlines() if line.strip() and not line.startswith("#")]
        self.assertEqual([line.partition("==")[0] for line in lines], ["markdown-it-py", "mdurl"])
        for line in lines:
            self.assertRegex(line, r"^[\w-]+==[\d.]+(?:\s+--hash=sha256:[0-9a-f]{64})+$")  # Dependabot writes one for each file.
        self.assertIn("npm ci --prefix tools/agents ", workflow("agents.yml"))  # npm ci refuses a lock file that does not fit package.json.
        wanted, lock = (json.loads((ROOT / "tools/agents" / name).read_text(encoding="utf-8")) for name in ("package.json", "package-lock.json"))
        self.assertEqual(lock["packages"].pop("")["dependencies"], wanted["dependencies"])
        self.assertEqual({name for name in wanted["dependencies"]}, {"@anthropic-ai/claude-code", "@openai/codex"})
        for name, package in lock["packages"].items():
            with self.subTest(package=name):
                self.assertRegex(package["version"], r"^\d+\.\d+\.\d+(?:-[a-z0-9-]+)?$")
                self.assertRegex(package["integrity"], r"^sha512-[\w+/]{86}==$")
                self.assertTrue(package["resolved"].startswith("https://registry.npmjs.org/"))

    def test_files_that_ci_runs_exist(self):
        texts = "".join(path.read_text(encoding="utf-8") for path in sorted((ROOT / ".github/workflows").glob("*.y*ml")))
        files = {name for name in re.findall(r"(?:tools|examples|tests|plugins)/[\w./-]+\.\w+", texts) if "node_modules" not in name}
        self.assertIn("tools/build_release_zip.py", files)
        for name in sorted(files):
            with self.subTest(file=name):
                self.assertTrue((ROOT / name).is_file(), name)


# What came after Python 3.9: names, and parameters of functions as {function: names}.
NEW_NAMES = set("pairwise batched bit_count file_digest hardlink_to is_junction full_match from_uri enterContext enterClassContext assertNoLogs add_note cbrt "
                "exp2 tomllib StrEnum ExceptionGroup BaseExceptionGroup stdlib_module_names orig_argv anext aiter EncodingWarning UTC".split())
NEW_PARAMETERS = {"write_text": {"newline"}, "read_text": {"newline"}, "zip": {"strict"}, "map": {"strict"}, "bisect": {"key"}, "bisect_left": {"key"},
                  "bisect_right": {"key"}, "insort": {"key"}, "TemporaryDirectory": {"ignore_cleanup_errors", "delete"}, "rmtree": {"onexc"},
                  "NamedTemporaryFile": {"delete_on_close"}, "glob": {"root_dir", "dir_fd", "include_hidden", "case_sensitive", "recurse_symlinks"},
                  "rglob": {"case_sensitive", "recurse_symlinks"}, "relative_to": {"walk_up"}, "dataclass": {"slots", "kw_only", "match_args"}}


def newer_than_39(source):
    """[(line, what)] of the syntax, names and parameters that Python 3.9 does not have, as far as the text shows them."""
    try:
        tree = ast.parse(source, feature_version=(3, 9))  # Refuses match, except* and type parameters.
    except SyntaxError as exc:
        return [(exc.lineno, exc.msg)]
    types = set("None bool bytes dict float frozenset int list object set str tuple".split())
    found, unread = [], set()  # With this import Python does not evaluate the types behind : and ->.
    if any(isinstance(node, ast.ImportFrom) and node.module == "__future__" and "annotations" in {a.name for a in node.names} for node in tree.body):
        hints = [getattr(node, field, None) for node in ast.walk(tree) for field in ("annotation", "returns")]
        unread = {id(part) for hint in hints if hint for part in ast.walk(hint)}
    for node in ast.walk(tree):
        if id(node) in unread:
            continue
        if isinstance(node, ast.Call):
            name = getattr(node.func, "attr", getattr(node.func, "id", ""))
            found += [(node.lineno, f"{name}({key.arg}=...)") for key in node.keywords if key.arg in NEW_PARAMETERS.get(name, ())]
            if name == "write_text" and len(node.args) > 3:
                found.append((node.lineno, "write_text with 4 values"))
        elif isinstance(node, (ast.Name, ast.Attribute)) and getattr(node, "attr", getattr(node, "id", "")) in NEW_NAMES:
            found.append((node.lineno, getattr(node, "attr", getattr(node, "id", ""))))
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names = {alias.name for alias in node.names} | {getattr(node, "module", None)}
            found += [(node.lineno, name) for name in sorted(names & NEW_NAMES)]
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr) and types & {ast.unparse(node.left), ast.unparse(node.right)}:
            found.append((node.lineno, ast.unparse(node)))
    return found


class OldestPython(unittest.TestCase):
    def test_no_file_needs_a_newer_python_than_3_9(self):
        files = [path for path in ROOT.rglob("*.py") if not {".git", "node_modules", "output", "dist"} & set(path.relative_to(ROOT).parts)]
        self.assertLessEqual({"svg_chart.py", "compare_with_github.py", "test_docs.py", "evaluation.py"}, {path.name for path in files})
        for path in files:
            with self.subTest(file=path.relative_to(ROOT).as_posix()):
                self.assertEqual(newer_than_39(path.read_bytes()), [])

    def test_what_it_finds(self):
        for source in ("p.write_text('a', encoding='utf-8', newline='')", "p.write_text('a', 'utf-8', 'strict', '')", "zip(a, b, strict=True)",
                       "match a:\n    case 1:\n        pass", "try:\n    pass\nexcept* ValueError:\n    pass", "isinstance(a, int | str)",
                       "def f(a: str | None): pass", "from __future__ import annotations\ndef f(a: int | str = int | str): pass", "from itertools import pairwise", "import tomllib", "datetime.UTC", "bisect.bisect(a, 1, key=f)"):
            with self.subTest(source=source):
                self.assertEqual(len(newer_than_39(source)), 1, source)
        for source in ("p.write_text('a', encoding='utf-8', errors='strict')", "open(p, 'w', newline='')", "zip(a, b)", "p.resolve(strict=True)", "f(key=1)",
                       "match = 1", "a | b", "re.M | re.S", "names |= {'pairwise'}", "sorted(a, key=f)",
                       "from __future__ import annotations\nb: int | None = 1\ndef f(a: str | None) -> list | None: pass", "x.removeprefix('a')"):
            with self.subTest(source=source):
                self.assertEqual(newer_than_39(source), [], source)


class DocumentedGuaranteeTests(unittest.TestCase):
    """What SECURITY.md, CONTRIBUTING.md and the release notes promise has to be true for the code."""

    def setUp(self):
        self.version = json.loads((ROOT / "plugins/md-viz/plugin.json").read_bytes())["version"]
        self.security = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
        self.trees = {path.name: ast.parse(path.read_bytes()) for path in sorted(SCRIPTS.glob("*.py"))}

    def test_release_notes_match_the_builder(self):
        spec = importlib.util.spec_from_file_location("release_builder", ROOT / "tools/build_release_zip.py")
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        notes = (ROOT / f"docs/releases/v{self.version}.md").read_text(encoding="utf-8")
        date = "%04d-%02d-%02d %02d:%02d" % builder.fixed_zip_time(builder.release_epoch(self.version))[:5]
        self.assertRegex(notes.splitlines()[0], rf"^# MD-Viz {re.escape(self.version)}: \S")
        self.assertIn(f"The ZIP holds the {len(builder.PLUGIN_FILES)} files of the plugin", notes)
        self.assertIn(f"with the date {date} UTC", notes)
        self.assertEqual(set(re.findall(r"md-viz-plugin-([\d.]+)\.zip", notes)), {self.version})
        self.assertEqual(set(re.findall(r"/(?:tree|blob)/v([\d.]+)/", notes)), {self.version})

    def test_changelog_and_security_policy_name_this_version(self):
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        versions = re.findall(r"^## \[([\d.]+)\] - \d{4}-\d\d-\d\d$", changelog, re.M)
        self.assertEqual(versions[0], self.version)
        self.assertEqual(re.findall(r"^\[([\d.]+)\]: https://", changelog, re.M), versions)
        self.assertIn(f"| {self.version.rpartition('.')[0]}.x | yes |", self.security)

    def test_scripts_run_only_the_documented_git_commands(self):
        used, starts = set(), []
        for name, tree in self.trees.items():
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                target = ast.unparse(node.func)
                if target in ("git", "core.git"):
                    used.add(ast.literal_eval(node.args[1]))
                elif re.match(r"subprocess\.|os\.(?:system|popen|exec|spawn|startfile|posix_spawn)", target):
                    starts.append((name, target, ast.unparse(node.args[0]).partition(",")[0]))
        self.assertEqual(used, {"ls-files", "check-ignore", "rev-parse", "cat-file"})
        self.assertEqual(starts, [("mdviz_core.py", "subprocess.run", "[program")])
        program = next(node for node in self.trees["mdviz_core.py"].body if isinstance(node, ast.FunctionDef) and node.name == "git_program")
        self.assertEqual({node.value for node in ast.walk(program) if isinstance(node, ast.Constant) and "git" in str(node.value)},
                         {ast.get_docstring(program, clean=False), "git", "git.exe"})
        self.assertEqual(set(re.findall(r"`git ([\w-]+)`", self.security)), used)

    def test_scripts_import_nothing_that_opens_a_connection_or_needs_an_installation(self):
        # A new name in this list needs a look at what SECURITY.md says.
        allowed = set("argparse ast base64 bisect collections datetime decimal difflib fnmatch html importlib itertools json math os pathlib re shutil stat struct subprocess sys "
                      "tempfile typing unicodedata urllib.parse xml.etree.ElementTree xml.sax.saxutils zlib".split())
        self.assertEqual(len(self.trees), 9)
        for name, tree in self.trees.items():
            found = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    found.update(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom):
                    found.add(node.module)
                elif isinstance(node, ast.Call):
                    self.assertNotIn(ast.unparse(node.func), ("__import__", "importlib.import_module", "eval", "exec"), name)
            found -= {path[:-3] for path in self.trees}
            self.assertEqual({module for module in found if module not in allowed and module != "importlib.util"}, set(), name)

    # For the bare name "git", Windows looks for git.exe in the current folder first, and that folder is the repository.
    @unittest.skipUnless(os.name == "nt", "only Windows starts programs from the current folder")
    def test_a_program_in_the_repository_is_not_started_instead_of_git(self):
        with tempfile.TemporaryDirectory() as folder:
            shutil.copyfile(Path(os.environ["SystemRoot"]) / "System32/whoami.exe", Path(folder) / "git.exe")
            env = {k: v for k, v in os.environ.items() if k.lower() != "nodefaultcurrentdirectoryinexepath"}
            code = f"import sys; sys.path.insert(0, {str(SCRIPTS)!r}); import mdviz_core; print(mdviz_core.git('.', '--version'))"
            done = subprocess.run([sys.executable, "-B", "-c", code], cwd=folder, env=env, capture_output=True, timeout=30)
        self.assertIn(b"git version", done.stdout, done.stderr)

    # When a version is missing in a partial clone, git cat-file would ask the server for it. The settings of the
    # repository say how to reach the server, and that can be any program.
    def test_reading_an_old_version_does_not_connect_to_a_server(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td).resolve()
            env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull, GIT_CONFIG_NOSYSTEM="1")
            env.pop("GIT_NO_LAZY_FETCH", None)

            def git(*args):
                return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=folder, env=env,
                                      check=True, capture_output=True, timeout=30).stdout.decode().strip()

            git("init", "-q")
            (folder / "README.md").write_bytes(b"# Old\n")
            git("add", "README.md")
            git("commit", "-q", "-m", "old")
            blob = git("rev-parse", "HEAD:README.md")
            stored = folder / ".git/objects" / blob[:2] / blob[2:]
            stored.chmod(0o600)  # Windows does not delete a file that is read-only.
            stored.unlink()
            for key, value in (("core.repositoryformatversion", "1"), ("extensions.partialClone", "origin"),
                               ("remote.origin.promisor", "true"), ("remote.origin.url", "ssh://example.invalid/x"),
                               ("core.sshCommand", "echo started > started.txt; false")):
                git("config", key, value)
            done = subprocess.run([sys.executable, "-B", str(SCRIPTS / "readme_check.py"), "README.md", "--since", "HEAD"],
                                  cwd=folder, env=env, capture_output=True, timeout=30)
            self.assertIn(b"neither a file nor a version in git", done.stderr)
            self.assertEqual(done.returncode, 1)
            self.assertFalse((folder / "started.txt").exists(), "git started the program that connects to the server")


if __name__ == "__main__":
    unittest.main()
