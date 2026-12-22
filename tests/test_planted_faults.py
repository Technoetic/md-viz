"""tests/planted_faults.json can be planted. The faults themselves run with: python tools/planted_faults.py"""
from collections import Counter
import importlib.util
from pathlib import Path
import re
import sys
import unittest

TOOL = Path(__file__).resolve().parents[1] / "tools/planted_faults.py"
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("md_viz_planted_faults", TOOL)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


class PlantedFaults(unittest.TestCase):
    def setUp(self):
        self.faults = tool.load_faults()

    def test_every_fault_has_one_place_in_its_script(self):
        # After a change in a script: correct "old" and "new", or remove the fault when its idea is gone.
        self.assertEqual(tool.problems(self.faults, compiled=False), [])

    def test_fields(self):
        for fault in self.faults:
            with self.subTest(fault.get("id")):
                self.assertEqual(list(fault), ["id", "file", "old", "new", "what"])
                self.assertRegex(fault["id"], r"\A[a-z0-9]+(-[a-z0-9]+)+\Z")
                self.assertTrue(fault["what"].strip())

    def test_every_script_has_enough_faults(self):
        scripts = {p.name for p in (tool.ROOT / tool.SCRIPTS).glob("*.py")}
        self.assertEqual(set(tool.MODULES), scripts)
        count = Counter(fault["file"] for fault in self.faults)
        for name in scripts:
            self.assertGreaterEqual(count[name], {"svg_chart.py": 35, "svg_drawing.py": 35, "mdviz_core.py": 10, "readme_check.py": 10}.get(name, 8), name)
        self.assertGreaterEqual(len(self.faults), 90)

    def test_mistakes_in_the_list_are_found(self):
        good = self.faults[0]
        for change, message in (({"old": "no such text"}, "occurs 0 times"), ({"old": "\n"}, r"occurs \d{2,} times"),
                                ({"new": good["old"]}, "are the same"), ({"new": "((("}, "not valid Python"), ({"file": "x.py"}, "unknown script")):
            with self.subTest(message):
                (found,) = tool.problems([{**good, **change}])
                self.assertTrue(found.startswith(good["id"] + ": ") and re.search(message, found), found)
        (found,) = tool.problems([good, good])
        self.assertIn("used twice", found)

    def test_every_test_module_exists(self):
        for name in {module for modules in tool.MODULES.values() for module in modules}:
            self.assertTrue((TOOL.parents[1] / "tests" / f"{name}.py").is_file(), name)


if __name__ == "__main__":
    unittest.main()
