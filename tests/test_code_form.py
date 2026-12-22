"""Scripts that people can read: short lines and short functions."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = ("plugins/md-viz/skills/md-viz/scripts", "tools", "examples")
LONGEST_LINE, LONGEST_FUNCTION = 120, 80


class CodeForm(unittest.TestCase):
    def test_lines_and_functions_are_short(self):
        for folder in FOLDERS:
            scripts = sorted((ROOT / folder).glob("*.py"))
            self.assertTrue(scripts, folder)
            for path in scripts:
                code = path.read_text(encoding="utf-8")
                functions = [node for node in ast.walk(ast.parse(code)) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
                with self.subTest(script=path.name):
                    wide = [number for number, line in enumerate(code.splitlines(), 1) if len(line) > LONGEST_LINE]
                    self.assertEqual(wide, [], f"Lines with more than {LONGEST_LINE} characters")
                    lengths = [(node.name, node.end_lineno - node.lineno + 1) for node in functions]
                    long = [(name, length) for name, length in lengths if length > LONGEST_FUNCTION]
                    self.assertEqual(long, [], f"Functions with more than {LONGEST_FUNCTION} lines")


if __name__ == "__main__":
    unittest.main()
