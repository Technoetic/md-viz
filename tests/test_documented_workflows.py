"""Run published examples in temporary directories without Python site packages."""
import json
from pathlib import Path
import re
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/md-viz"
SKILL = PLUGIN / "skills/md-viz"
SCRIPTS = SKILL / "scripts"


def run_python(cwd, *args):
    return subprocess.run([sys.executable, "-B", "-S", *args], cwd=cwd,
                          capture_output=True, encoding="utf-8", timeout=30)


class DocumentationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name)

    def test_both_readmes_offer_the_same_working_preview(self):
        commands = []
        for name in ("README.md", "README.ko.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            command, = re.findall(r"^python (plugins/md-viz/skills/md-viz/scripts/svg_chart\.py .*)$", text, re.M)
            commands.append(command)
            self.assertIn("<kbd>$md-viz:md-viz</kbd>", text)
        self.assertEqual(commands[0], commands[1])
        path, *args = shlex.split(commands[0])
        example = Path("examples/data/seat-change.json")
        self.assertIn(example.as_posix(), args)
        (self.cwd / example).parent.mkdir(parents=True)
        shutil.copyfile(ROOT / example, self.cwd / example)
        result = run_python(self.cwd, ROOT / path, *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        svg = ET.parse(self.cwd / "preview/chart.svg")
        labels = {e.text for e in svg.findall(".//{*}text")}
        self.assertTrue({"-160", "0", "100"} <= labels)

    def test_brackets_in_image_labels_and_spaces_in_paths(self):
        result = run_python(self.cwd, SCRIPTS / "svg_chart.py", "--type", "bar",
                            "--spec", ROOT / "examples/data/seat-change.json",
                            "--out", "charts/seat Δ (1).svg", "--alt", r"[CI] dist\main",
                            "--readme", "README.md", "--slot", "preview")
        self.assertEqual(result.returncode, 0, result.stderr)
        snippet = r"![\[CI\] dist\\main](charts/seat%20%CE%94%20%281%29.svg)"
        self.assertIn(snippet, (self.cwd / "README.md").read_text(encoding="utf-8"))

    def test_install_and_gallery_versions_agree(self):
        version = json.loads((PLUGIN / "plugin.json").read_bytes())["version"]
        for doc in (ROOT / "README.md", ROOT / "README.ko.md", PLUGIN / "README.md"):
            text = doc.read_text(encoding="utf-8")
            pins = re.findall(r"Technoetic/md-viz/tree/v([^/]+)/plugins/md-viz", text)
            self.assertEqual(set(pins), {version})
            if doc.parent == ROOT:
                self.assertIn(f"Technoetic/md-viz/releases/tag/v{version}", text)
        for asset in ("elements/release", "zero-install/hero"):
            body = (ROOT / f"docs/art/{asset}.svg").read_text(encoding="utf-8")
            self.assertIn(f"v{version}", body.lower())

    def test_plugin_quick_commands_work_with_pattern_inputs(self):
        root = self.cwd / "plugin"
        shutil.copytree(PLUGIN, root)
        patterns = (SKILL / "references/markdown-patterns.md").read_text(encoding="utf-8")
        kpi, loop = re.findall(r"```json\n(.*?)\n```", patterns, re.S)
        for name, spec in (("kpi", kpi), ("loop", loop)):
            (root / f"{name}.json").write_text(spec, encoding="utf-8")
        guide = (root / "README.md").read_text(encoding="utf-8")
        commands = re.findall(r"^python (skills/md-viz/scripts/.*)$", guide, re.M)
        self.assertEqual(len(commands), 5)
        for command in commands:
            result = run_python(root, *shlex.split(command))
            self.assertEqual(result.returncode, 0, result.stderr)
        out = self.cwd / "preview"
        for name in ("badge.svg", "kpi.svg", "loop.png", "loop.gif"):
            self.assertTrue((out / name).is_file(), name)
        text = (out / "README.md").read_text(encoding="utf-8")
        for name in ("kpi", "loop"):
            self.assertEqual(text.count(f"<!-- md-viz:start:{name} -->"), 1)

    def test_gallery_uses_inventory_and_tempo_from_the_dataset(self):
        data = json.loads((ROOT / "examples/data/show.json").read_bytes())
        tickets = data["tickets"]
        delta = tickets["released"] - tickets["sightline"] - tickets["reserved"]
        art = ROOT / "docs/art/zero-install"
        labels = {t.text for t in ET.parse(art / "kpi.svg").findall(".//{*}text")}
        self.assertTrue({"AVAILABLE SEATS", f"{delta:+,}", f"{tickets['start'] + delta:,}"} <= labels)
        gif = (art / "cue-loop.gif").read_bytes()
        delays = re.findall(rb"\x21\xf9\x04.(..).\x00", gif, re.S)
        self.assertEqual(len(delays), 16)
        self.assertEqual({struct.unpack("<H", d)[0] for d in delays}, {round(6000 / data["cues"]["tempo"])})

    def test_preflight_reports_missing_and_broken_scripts_without_executing_them(self):
        for script in SCRIPTS.glob("*.py"):
            shutil.copyfile(script, self.cwd / script.name)
        (self.cwd / "tree_gen.py").unlink()
        (self.cwd / "badge.py").write_bytes(b"def invalid(\n")
        (self.cwd / "svg_chart.py").write_bytes(b"raise RuntimeError('must not execute')\n")
        result = run_python(self.cwd, "check_env.py", "--json")
        self.assertEqual(result.returncode, 1, result.stderr)
        info = json.loads(result.stdout)
        self.assertFalse(info["zero_install_ready"])
        states = {x["script"]: x["status"] for x in info["bundled_generators"]}
        self.assertEqual(states["badge.py"], "invalid")
        self.assertEqual(states["tree_gen.py"], "missing")
        self.assertEqual(states["svg_chart.py"], "ready")
        self.assertFalse((self.cwd / "__pycache__").exists())
