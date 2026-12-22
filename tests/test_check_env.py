"""check_env.py: it reports complete and damaged installations and changes nothing."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugins/md-viz/skills/md-viz/scripts"
SHARED = ["svg_canvas.py", "svg_drawing.py", "mdviz_core.py"]
NAMES = ["svg_chart.py", "tree_gen.py", "gif_anim.py", "badge.py", "readme_check.py", *SHARED]
sys.dont_write_bytecode = True


def run(folder, *args):
    """check_env.py of a folder in this process: (exit code, standard output)."""
    spec = importlib.util.spec_from_file_location("md_viz_check_env", folder / "check_env.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    out = io.StringIO()
    with mock.patch.object(sys, "argv", ["check_env.py", *map(str, args)]), contextlib.redirect_stdout(out):
        code = module.main()
    return code, out.getvalue()


def snapshot(folder):
    return {str(p): p.read_bytes() if p.is_file() else None for p in folder.rglob("*")}


class CheckEnvTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.tmp = Path(self.temporary.name).resolve()

    def copy(self):
        folder = self.tmp / "scripts"
        shutil.copytree(SCRIPTS, folder, ignore=shutil.ignore_patterns("__pycache__"))
        return folder

    def test_complete_installation_is_ready(self):
        code, out = run(SCRIPTS)
        self.assertEqual(code, 0)
        self.assertIn(f"## md-viz: {len(NAMES)} of {len(NAMES)} scripts ready, Python {sys.version_info[0]}.{sys.version_info[1]}.", out)
        for name in NAMES:
            self.assertIn(f"| ready | `{name}` |", out)
        self.assertNotIn("Mermaid", out)

    def test_folder_that_does_not_exist_is_named_in_full(self):
        with mock.patch.object(Path, "resolve", lambda path, strict=False: path):  # As Python 3.9 on Windows for such a folder.
            code, out = run(SCRIPTS, "--cwd", "no such folder", "--json")
        self.assertEqual((code, json.loads(out)["cwd"]), (0, os.path.join(os.getcwd(), "no such folder")))

    def test_every_script_of_the_folder_is_checked(self):
        self.assertEqual(sorted(p.name for p in SCRIPTS.glob("*.py")), sorted(NAMES + ["check_env.py"]))

    def test_json_keeps_the_fields_of_version_050(self):
        code, out = run(SCRIPTS, "--cwd", self.tmp, "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertLessEqual({"cwd", "python_version", "zero_install_ready", "check_scope", "github_native_capabilities", "bundled_generators",
                              "runtimes", "summary", "engines"}, set(data))
        self.assertEqual((data["cwd"], data["zero_install_ready"]), (str(self.tmp), True))
        self.assertEqual([g["script"] for g in data["bundled_generators"]], NAMES)
        for generator in data["bundled_generators"]:
            self.assertEqual(set(generator), {"script", "kind", "status", "dependencies", "description"})
            self.assertEqual(generator["status"], "ready")
        for capability in data["github_native_capabilities"]:
            self.assertEqual(set(capability), {"name", "kind", "status", "description"})
        summary, engines = data["summary"], data["engines"]
        self.assertEqual((summary["zero_install_generators_ready"], summary["zero_install_generators_total"]), (len(NAMES), len(NAMES)))
        self.assertEqual(summary["github_native_capabilities"], len(data["github_native_capabilities"]))
        self.assertEqual((summary["github_native_libraries"], summary["github_prerender_libraries"], summary["total"]), (2, 23, 25))
        self.assertEqual(len(engines), 25)
        for status in ("ready", "partial", "missing"):
            self.assertEqual(summary[status], sum(e["status"] == status for e in engines))
        self.assertEqual({e["name"] for e in engines if e["github_native"]}, {"Mermaid", "MathJax"})
        self.assertEqual({e["category"] for e in engines}, {"structure", "data", "notation"})
        for engine in engines:
            self.assertEqual(set(engine), {"name", "category", "status", "github_native", "found_clis", "found_python", "found_npm", "note"})
        self.assertIs(data["runtimes"]["python_active"], True)
        self.assertEqual(list(self.tmp.iterdir()), [])

    def test_damaged_and_absent_scripts(self):
        folder = self.copy()
        quick = mock.patch.object(shutil, "which", return_value=None)  # Looking for 25 engines each time is slow.
        quick.start()
        self.addCleanup(quick.stop)
        self.assertEqual(run(folder)[0], 0)
        for name in NAMES:
            whole = (folder / name).read_bytes()
            damages = {"absent": (None, "missing")}
            if name in ("badge.py", "mdviz_core.py"):  # Two of them are enough, compiling all scripts takes time.
                damages.update({"broken": (whole[:len(whole) // 2] + b"\n((", "invalid"), "binary": (b"\0\xff" * 50, "invalid"),
                                "empty": (b"", "invalid")})
            for label, (data, status) in damages.items():
                with self.subTest(script=name, damage=label):
                    (folder / name).unlink()
                    if data is not None:
                        (folder / name).write_bytes(data)
                    code, out = run(folder, "--json") if label == "broken" else run(folder)
                    (folder / name).write_bytes(whole)
                    self.assertEqual(code, 1)
                    if label == "broken":
                        report = json.loads(out)
                        self.assertIs(report["zero_install_ready"], False)
                        self.assertEqual({g["script"]: g["status"] for g in report["bundled_generators"] if g["status"] != "ready"}, {name: status})
                    else:
                        self.assertIn(f"| **{status}** | `{name}` |", out)
                        self.assertIn(f"## md-viz: {len(NAMES) - 1} of {len(NAMES)} scripts ready", out)

    def test_scripts_that_only_look_complete(self):
        folder = self.copy()
        quick = mock.patch.object(shutil, "which", return_value=None)
        quick.start()
        self.addCleanup(quick.stop)
        whole = (folder / "badge.py").read_bytes()
        (folder / "badge.py").write_bytes(b"def main():\n    pass\n\n\nreturn main()\n")  # Only the compiler sees this mistake.
        code, out = run(folder)
        self.assertEqual(code, 1)
        self.assertIn("| **invalid** | `badge.py` |", out)
        (folder / "badge.py").write_bytes(whole)
        with mock.patch.object(Path, "is_symlink", lambda path: path.name == "badge.py"):  # Not every Windows user may make a link.
            code, out = run(folder)
        self.assertEqual(code, 1)
        self.assertIn("| **missing** | `badge.py` |", out)
        self.assertEqual(run(folder)[0], 0)

    def test_engines_are_listed_only_on_request(self):
        (self.tmp / "node_modules/katex").mkdir(parents=True)
        with mock.patch.object(shutil, "which", side_effect=lambda name: "/bin/dot" if name == "dot" else None):
            code, out = run(SCRIPTS, "--engines", "--cwd", self.tmp)
        self.assertEqual(code, 0)
        self.assertIn("### Optional external renderers: ", out)
        rows = {line.split("**")[1]: line for line in out.splitlines() if "| **" in line}
        self.assertEqual(len(rows), 25)
        self.assertTrue(rows["Graphviz"].startswith("| ready | **Graphviz** | `structure` | `dot` |"), rows["Graphviz"])
        self.assertTrue(rows["PlantUML"].startswith("| missing | **PlantUML** | `structure` | `—` |"), rows["PlantUML"])
        self.assertTrue(rows["KaTeX"].startswith("| ready | **KaTeX** | `notation` | `katex` |"), rows["KaTeX"])
        self.assertTrue(rows["Mermaid"].startswith("| ready | **Mermaid** | `structure` | `GitHub native` |"), rows["Mermaid"])

    def test_a_renderer_is_ready_only_with_all_its_parts(self):
        for folder in ("node_modules/@observablehq/plot", "examples/data/node_modules/echarts"):
            (self.tmp / folder).mkdir(parents=True)
        with mock.patch.object(shutil, "which", side_effect=lambda name: name if name in ("node", "Rscript") else None), \
                mock.patch.object(importlib.util, "find_spec", side_effect=lambda name: name if name == "matplotlib" else None):
            data = json.loads(run(SCRIPTS, "--cwd", self.tmp, "--json")[1])
        status = {engine["name"]: engine["status"] for engine in data["engines"]}
        self.assertEqual({name: status[name] for name in (
            "Matplotlib", "seaborn", "Altair", "ggplot2", "Graphviz", "KaTeX", "Observable Plot", "Apache ECharts", "Vega-Lite", "MathJax")}, {
            "Matplotlib": "ready", "seaborn": "partial", "Altair": "missing", "ggplot2": "partial", "Graphviz": "missing", "KaTeX": "partial",
            "Observable Plot": "ready", "Apache ECharts": "ready", "Vega-Lite": "partial", "MathJax": "ready"})

    def test_real_commands_write_no_files_and_no_caches(self):
        folder = self.copy()
        work = self.tmp / "work"
        work.mkdir()
        before = snapshot(self.tmp)
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONDONTWRITEBYTECODE", "PYTHONPYCACHEPREFIX")}
        env["PYTHONIOENCODING"] = "cp1252"
        # Started together, because every Python needs a moment to start.
        commands = [["check_env.py", "--engines"]] + [[name, "--help"] for name in NAMES if name not in SHARED]
        running = [(c, subprocess.Popen([sys.executable, str(folder / c[0]), *c[1:]], cwd=str(work), env=env,
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE)) for c in commands]
        for command, process in running:
            out, err = process.communicate(timeout=60)
            with self.subTest(command):
                self.assertEqual((process.returncode, err), (0, b""))
                self.assertTrue(out.decode("utf-8").strip())
        self.assertEqual(snapshot(self.tmp), before)


if __name__ == "__main__":
    unittest.main()
