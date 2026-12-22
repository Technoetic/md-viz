"""Build the release ZIP through the command line and compare it with an independent list of its files."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "tools/build_release_zip.py"
VERSION = json.loads((ROOT / "plugins/md-viz/plugin.json").read_text(encoding="utf-8"))["version"]
# Written out on purpose: a file that enters or leaves the download has to be changed here too.
EXPECTED = [
    "md-viz/.claude-plugin/icon.png",
    "md-viz/.claude-plugin/plugin.json",
    "md-viz/.codex-plugin/plugin.json",
    "md-viz/LICENSE",
    "md-viz/README.md",
    "md-viz/plugin.json",
    "md-viz/skills/md-viz/SKILL.md",
    "md-viz/skills/md-viz/agents/openai.yaml",
    "md-viz/skills/md-viz/references/markdown-patterns.md",
    "md-viz/skills/md-viz/references/pictures.md",
    "md-viz/skills/md-viz/scripts/badge.py",
    "md-viz/skills/md-viz/scripts/check_env.py",
    "md-viz/skills/md-viz/scripts/gif_anim.py",
    "md-viz/skills/md-viz/scripts/mdviz_core.py",
    "md-viz/skills/md-viz/scripts/readme_check.py",
    "md-viz/skills/md-viz/scripts/svg_canvas.py",
    "md-viz/skills/md-viz/scripts/svg_chart.py",
    "md-viz/skills/md-viz/scripts/svg_drawing.py",
    "md-viz/skills/md-viz/scripts/tree_gen.py",
]


class ReleaseZipTests(unittest.TestCase):
    def test_same_bytes_in_every_time_zone_and_only_the_listed_files(self):
        hashes = {}
        with tempfile.TemporaryDirectory() as td:
            # The builder refuses linked folders, and the temporary folder of macOS is one.
            base = Path(td).resolve()
            for tz in ("KST-9", "EST5"):
                out_dir = base / tz
                env = dict(os.environ, TZ=tz, SOURCE_DATE_EPOCH="1797897600")
                proc = subprocess.run(
                    [sys.executable, "-B", str(BUILDER), "--version", f"v{VERSION}", "--out", str(out_dir)],
                    capture_output=True, encoding="utf-8", env=env, check=True, timeout=30,
                )
                meta = json.loads(proc.stdout)
                zip_path = Path(meta["zip_path"])
                self.assertEqual(zip_path, out_dir / f"md-viz-plugin-{VERSION}.zip")
                digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
                self.assertEqual(digest, meta["sha256"])
                self.assertEqual(Path(meta["sums_path"]).read_bytes(), f"{digest}  {zip_path.name}\n".encode())
                # Everybody who installs the plugin gets these files. A forgotten picture or copy would go over the limit.
                self.assertLess(zip_path.stat().st_size, 680 * 1024)
                hashes[tz] = digest
            with zipfile.ZipFile(zip_path) as zf:
                self.assertEqual(zf.namelist(), EXPECTED)
                self.assertIsNone(zf.testzip())
        self.assertEqual(len(set(hashes.values())), 1, hashes)


if __name__ == "__main__":
    unittest.main()
