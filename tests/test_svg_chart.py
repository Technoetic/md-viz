"""The pictures of svg_chart.py: honest marks, complete text, refusals, command line, old input and own drawings.

Positions are read from the finished SVG, so that a mistake in the drawing code cannot hide behind its own numbers.
"""
import base64
import contextlib
from datetime import date, timedelta
import io
import json
import math
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.parse import quote
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "plugins/md-viz/skills/md-viz"
SCRIPTS = SKILL / "scripts"
sys.dont_write_bytecode = True
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
import gif_anim  # noqa: E402
import mdviz_core as core  # noqa: E402
import svg_canvas  # noqa: E402
import svg_chart as chart  # noqa: E402
import svg_drawing  # noqa: E402

SVG = "{http://www.w3.org/2000/svg}"
LIGHT, DARK = core.THEMES["light"], core.THEMES["dark"]
HEX = re.compile(r"#[0-9a-fA-F]{6}")
NUMBERS = {1234567.891: "1,234,567.891", 0.1: "0.1", 1e-7: "0.0000001", 12345678901234567890: "12,345,678,901,234,567,890", -160: "-160"}


# --- Reading a finished picture ----------------------------------------------------------------------------------
def draw(kind, theme="light", **spec):
    svg, _, _, canvas = chart.render(kind, spec, theme)
    return ET.fromstring(svg), canvas


def items(*values, **more):
    return [{"label": f"item {i}", "value": value, **more} for i, value in enumerate(values)]


def num(element, name):
    return float(element.get(name, "0"))


def strings(root):
    return [t.text for t in root.iter(f"{SVG}text")]


def squeeze(value):
    """Text without spaces and with one kind of minus: a label may be broken into several lines."""
    return re.sub(r"\s+", "", str(value)).replace("\u2212", "-")


def seen(root):
    return squeeze("".join(strings(root)))


def path_points(d):
    """End points and control points of an absolute path."""
    points, x, y = [], 0.0, 0.0
    for command, rest in re.findall(r"([MLHVQCAZ])([^MLHVQCAZ]*)", d):
        v = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", rest)]
        if command == "H":
            pairs = [(n, y) for n in v]
        elif command == "V":
            pairs = [(x, n) for n in v]
        elif command == "A":
            pairs = [(v[i + 5], v[i + 6]) for i in range(0, len(v), 7)]
        else:
            pairs = list(zip(v[::2], v[1::2]))
        points += pairs
        if pairs:
            x, y = pairs[-1]
    return points


def polygon_points(element):
    return [tuple(float(n) for n in pair.split(",")) for pair in element.get("points").split()]


def extent(element):
    """x0, y0, x1, y1 of a shape."""
    tag = element.tag.replace(SVG, "")
    if tag == "rect":
        x, y = num(element, "x"), num(element, "y")
        return x, y, x + num(element, "width"), y + num(element, "height")
    if tag == "line":
        xs, ys = (num(element, "x1"), num(element, "x2")), (num(element, "y1"), num(element, "y2"))
    elif tag == "circle":
        r = num(element, "r")
        xs, ys = (num(element, "cx") - r, num(element, "cx") + r), (num(element, "cy") - r, num(element, "cy") + r)
    elif tag == "path":
        xs, ys = zip(*path_points(element.get("d")))
    elif tag in ("polygon", "polyline"):
        xs, ys = zip(*polygon_points(element))
    elif tag == "text":
        size = num(element, "font-size")
        wide = core.text_width(element.text, size, element.get("font-weight") == "600", "monospace" in element.get("font-family", ""))
        left = num(element, "x") - {"end": wide, "middle": wide / 2}.get(element.get("text-anchor"), 0)
        return left, num(element, "y") - size * 0.76, left + wide, num(element, "y") + size * 0.2
    else:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def marks(root):
    """(from, to) of every bar, after a comparison with the shape that is really drawn."""
    out = []
    for element in root.iter():
        if element.get("data-from") is None:
            continue
        a, b = num(element, "data-from"), num(element, "data-to")
        box = extent(element)
        low, high = (box[1], box[3]) if element.tag == f"{SVG}rect" else (box[0], box[2])
        # A value next to zero is still one pixel long, so that it can be seen.
        assert abs(low - min(a, b)) <= 0.5 and abs(high - max(a, b)) <= 1.0, ("data and shape differ", a, b, box)
        out.append((a, b))
    return out


def luminance(color):
    def linear(channel):
        x = channel / 255
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    red, green, blue = map(linear, bytes.fromhex(color[1:]))
    return red * 0.2126 + green * 0.7152 + blue * 0.0722


def contrast(a, b):
    low, high = sorted((luminance(a), luminance(b)))
    return (high + 0.05) / (low + 0.05)


# --- Command line ------------------------------------------------------------------------------------------------
def run_main(*args, git=False, module=chart):
    """main() in this process: (exit code, stdout, stderr). Without git=True nothing asks git, which saves time."""
    out, err = io.StringIO(), io.StringIO()
    quiet = contextlib.nullcontext() if git else patch.object(core, "git", return_value=None)
    with quiet, patch.object(sys, "argv", ["tool", *map(str, args)]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            module.main()
            code = 0
        except SystemExit as exc:
            code = exc.code
        except (OSError, ValueError) as exc:  # The lines below "if __name__" of the script print these as one line.
            code = 1
            err.write(f"Error: {exc}\n")
    return code, out.getvalue(), err.getvalue()


def run_command(*args, cwd, **env):
    done = subprocess.run([sys.executable, "-B", str(SCRIPTS / "svg_chart.py"), *map(str, args)], cwd=str(cwd), capture_output=True,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8", **env})
    return done.returncode, done.stdout.decode("utf-8").replace("\r\n", "\n"), done.stderr.decode("utf-8").replace("\r\n", "\n")


class FolderCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.root)  # Without --readme the printed paths start here.
        self.readme = self.root / "README.md"
        self.out = self.root / "docs/picture.svg"

    def spec(self, content, name="spec.json"):
        path = self.root / name
        path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
        return path

    def tree(self):
        return {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob("*") if p.is_file() and ".git" not in p.parts}

    def assert_refused(self, message, *args):
        """The command fails with this message and no file is written or changed."""
        before = self.tree()
        code, out, err = run_main(*args)
        self.assertNotEqual(code, 0, out)
        self.assertRegex(err, message)
        self.assertEqual(out, "")
        self.assertEqual(self.tree(), before)
        self.assertEqual([p for p in self.root.rglob(".md-viz-*")], [])


# --- 1. The documented examples ----------------------------------------------------------------------------------
def documented():
    """(heading, language, body) of the examples in references/pictures.md."""
    text = (SKILL / "references/pictures.md").read_text(encoding="utf-8")
    for part in re.split(r"^## ", text, flags=re.M)[1:]:
        for language, body in re.findall(r"^```(json|svg)\n(.*?)^```", part, re.S | re.M):
            yield part.splitlines()[0].strip(), language, body


class DocumentedExamples(unittest.TestCase):
    def test_every_example_is_drawn_without_a_warning(self):
        drawn = set()
        for name, language, body in documented():
            if name not in chart.CHART_TYPES:
                continue
            drawn.add(name)
            for theme in ("light", "dark", "neon"):
                with self.subTest(name=name, theme=theme):
                    root, canvas = draw(name, theme, **json.loads(body))
                    self.assertEqual(canvas.warnings, [])
                    self.assertGreater(len(strings(root)), 1)
        self.assertEqual(drawn, set(chart.CHART_TYPES))

    def test_the_drawing_example(self):
        (body,) = [body for _, language, body in documented() if language == "svg"]
        drawing = chart.Drawing(body)
        self.assertIn(f'viewBox="0 0 640 {drawing.height}"', body)
        self.assertEqual((drawing.width, drawing.warnings), (640, []))
        self.assertIn(re.search(r"<title>([^<]+?)\.?</title>", body)[1], drawing.describe())
        for theme in ("light", "dark", "neon"):
            self.assertTrue(core.verify_github_safe_svg(drawing.render(theme)))

    def test_the_animation_example(self):
        (body,) = [body for name, _, body in documented() if name == "Animation"]
        for theme in ("light", "dark", "neon"):
            frames, _, canvas = gif_anim.draw_frames(json.loads(body), theme)
            self.assertEqual((len(frames), canvas.warnings), (7, []))

    def test_the_color_table_lists_the_real_colors(self):
        text = (SKILL / "references/pictures.md").read_text(encoding="utf-8")
        table = text.partition("| Use | Light |")[2].partition("```svg")[0]
        for name in ("bg", "panel", "border", "grid", "text", "muted", "rest", "accent", "tint", "good", "warn", "bad"):
            self.assertIn(LIGHT[name], table)
            self.assertIn(DARK[name], table)
        for color in LIGHT["series"]:
            self.assertIn(color, table)


# --- 2. Honest marks ---------------------------------------------------------------------------------------------
class HonestMarks(unittest.TestCase):
    def assert_scale(self, pairs, values, longest=60):
        """All bars start at the same zero and are as long as their numbers."""
        big = max(range(len(values)), key=lambda i: abs(values[i]))
        zero = pairs[big][0]
        scale = (pairs[big][1] - zero) / values[big]
        self.assertGreaterEqual(abs(pairs[big][1] - zero), longest)
        for (start, end), value in zip(pairs, values):
            self.assertAlmostEqual(start, zero, delta=0.01)
            self.assertAlmostEqual(end - start, value * scale, delta=0.5)
        return zero, scale

    def test_bars_show_signed_values_on_one_scale(self):
        for orientation in ("horizontal", "vertical"):
            for values in ((100, -30, 45.5), (-100, -30), (3, 7, 7), (5,), (-5,), (1e-7, 3e-7), (2e9, 5e8)):
                with self.subTest(orientation=orientation, values=values):
                    root, _ = draw("bar", orientation=orientation, items=items(*values))
                    pairs = marks(root)
                    self.assertEqual(len(pairs), len(values))
                    zero, scale = self.assert_scale(pairs, values)
                    self.assertGreater(scale if orientation == "horizontal" else -scale, 0)
                    axis = root.findall(f"{SVG}line")[-1]
                    names = ("x1", "x2") if orientation == "horizontal" else ("y1", "y2")
                    self.assertEqual([num(axis, n) for n in names], [zero, zero])

    def test_a_vertical_bar_chart_has_columns(self):
        root, canvas = draw("bar", orientation="vertical", items=items(4, 2))
        self.assertEqual(canvas.warnings, [])
        columns = [e for e in root.iter(f"{SVG}rect") if e.get("data-from")]
        self.assertEqual([e.get("width") for e in columns], ["56", "56"])
        self.assertNotEqual(columns[0].get("x"), columns[1].get("x"))

    def test_zero_has_a_number_and_no_bar(self):
        for orientation in ("horizontal", "vertical"):
            root, _ = draw("bar", orientation=orientation, items=items(100, 0, -30))
            self.assert_scale(marks(root), (100, -30))
            self.assertIn("0", strings(root))
            root, _ = draw("bar", orientation=orientation, items=items(0, 0))
            self.assertEqual(marks(root), [])
            self.assertEqual(strings(root).count("0"), 2)

    def test_max_is_the_length_of_the_track(self):
        root, _ = draw("bar", max=200, unit="%", items=items(50, 200, 0))
        tracks = [e for e in root.iter(f"{SVG}rect") if e.get("fill") == LIGHT["grid"]]
        self.assertEqual(len(tracks), 3)
        for (start, end), share in zip(marks(root), (0.25, 1.0)):
            self.assertAlmostEqual(start, num(tracks[0], "x"), delta=0.02)
            self.assertAlmostEqual(end - start, num(tracks[0], "width") * share, delta=0.5)

    def test_max_with_a_negative_value(self):
        root, _ = draw("bar", max=100, items=items(100, -50))
        track = extent(next(e for e in root.iter(f"{SVG}rect") if e.get("fill") == LIGHT["grid"]))
        pairs = marks(root)
        self.assert_scale(pairs, (100, -50))
        self.assertAlmostEqual(track[0], pairs[0][0], delta=0.02)
        self.assertAlmostEqual(track[2], pairs[0][1], delta=0.5)

    def test_a_missing_value_in_a_series_is_not_zero(self):
        root, canvas = draw("bar", series=["a", "b"], items=[{"label": "x", "values": [10, None]}, {"label": "y", "values": [0, -5]}])
        self.assert_scale(marks(root), (10, -5))
        self.assertEqual(strings(root).count("–"), 1)
        self.assertEqual(canvas.rows, [["x", "10", "–"], ["y", "0", "-5"]])

    def test_series_share_one_scale_and_keep_their_colors(self):
        root, _ = draw("bar", series=["a", "b"], items=[{"label": "x", "values": [10, 20]}, {"label": "y", "values": [40, 5]}])
        self.assert_scale(marks(root), (10, 20, 40, 5))
        fills = [e.get("fill") for e in root.iter() if e.get("data-from")]
        self.assertEqual(fills, [LIGHT["series"][0], LIGHT["series"][1]] * 2)

    def test_each_panel_has_its_own_scale(self):
        root, _ = draw("bar", panels=[{"title": "A", "items": items(1, 2)}, {"title": "B", "items": items(1000, 500)}])
        pairs = marks(root)
        self.assert_scale(pairs[:2], (1, 2))
        self.assert_scale(pairs[2:], (1000, 500))

    def test_highlight_marks_only_the_named_bar(self):
        root, _ = draw("bar", highlight="item 1", items=items(1, 2, 3))
        fills = [e.get("fill") for e in root.iter() if e.get("data-from")]
        self.assertEqual(fills, [LIGHT["rest"], LIGHT["accent"], LIGHT["rest"]])

    def line_points(self, **spec):
        """The values that a reader takes from the axis, for every series."""
        root, canvas = draw("line", **spec)
        ticks = [(float(t.text.replace(",", "").rstrip("%")), num(t, "y")) for t in root.iter(f"{SVG}text") if t.get("text-anchor") == "end"]
        grid = [num(line, "y1") for line in root.iter(f"{SVG}line")]
        self.assertGreaterEqual(len(ticks), 2)
        self.assertEqual(len(grid), len(ticks))
        for (_, text), line in zip(ticks, grid):
            self.assertAlmostEqual(text - line, 6, delta=0.02)  # Each number stands at its line.
        scale = (grid[-1] - grid[0]) / (ticks[-1][0] - ticks[0][0])
        for (tick, _), line in zip(ticks, grid):
            self.assertAlmostEqual(line, grid[0] + (tick - ticks[0][0]) * scale, delta=0.5)
        out = []
        for polyline in root.iter(f"{SVG}polyline"):
            points = polygon_points(polyline)
            steps = [b[0] - a[0] for a, b in zip(points, points[1:])]
            self.assertLess(max(steps) - min(steps), 0.05)
            out.append([y for _, y in points])
        return root, out, lambda value: grid[0] + (value - ticks[0][0]) * scale

    def test_line_points_agree_with_the_axis(self):
        cases = [
            {"series": [[1, 5, 3]]}, {"series": [[0, 0, 0]]}, {"series": [[7, 7, 7]]}, {"series": [[-5, 10, -2.5]]},
            {"series": [[-5, -10, -2]]}, {"min": 95, "max": 100, "series": [[96, 99.1, 97], [95, 98, 100]]},
            {"min": 97.3, "series": [[98, 99, 97.3]]}, {"series": [[1000000, 1234567.5, 2]]}, {"min": 5, "series": [[5, 5, 5]]},
        ]
        for case in cases:
            with self.subTest(case=case):
                values = case["series"]
                _, lines, at = self.line_points(**{**case, "x": ["a", "b", "c"], "series": [{"name": f"s{i}", "values": v} for i, v in enumerate(values)]})
                self.assertEqual(len(lines), len(values))
                for line, row in zip(lines, values):
                    for y, value in zip(line, row):
                        self.assertAlmostEqual(y, at(value), delta=0.5)

    def test_line_axis_starts_at_zero_unless_min_is_given(self):
        root, _, _ = self.line_points(x=["a", "b"], series=[{"values": [40, 90]}])
        self.assertIn("0", strings(root))
        area = next(e for e in root.iter(f"{SVG}polygon"))
        zero = next(num(e, "y1") for e in root.iter(f"{SVG}line") if e.get("stroke") == LIGHT["rest"])
        self.assertAlmostEqual(polygon_points(area)[-1][1], zero, delta=0.02)
        self.assertEqual(list(draw("line", x=["a", "b"], area=False, series=[{"values": [40, 90]}])[0].iter(f"{SVG}polygon")), [])
        flat = draw("line", x=["a", "b"], series=[{"values": [97, 98]}])[1]
        self.assertRegex(" ".join(flat.warnings), "uses only 1% of the height. Set 'min'")

    def test_waterfall_steps_start_where_the_last_one_ended(self):
        cases = [((540, -210, -140, 25, 215), "total"), ((50, -80, 20, -10), "total"), ((100, 50, 20), "change"), ((0, 5, -5), "change"),
                 ((-20, -30, 60, 10), "total"), ((0.1, 0.2, 0.3), "total")]
        for values, last in cases:
            with self.subTest(values=values):
                rows = items(*values)
                rows[-1]["type"] = last
                root, _ = draw("waterfall", items=rows)
                expected, running = [], 0.0
                for i, value in enumerate(values):
                    if i == 0 or (last == "total" and i == len(values) - 1):
                        expected.append((0.0, value))
                        running = value
                    else:
                        expected.append((running, running + value))
                        running += value
                expected = [pair for pair in expected if pair[0] != pair[1]]
                pairs = marks(root)
                self.assertEqual(len(pairs), len(expected))
                ends = sorted((value, x) for a, b in zip(expected, pairs) for value, x in zip(a, b))
                scale = (ends[-1][1] - ends[0][1]) / (ends[-1][0] - ends[0][0])
                self.assertGreater(ends[-1][1] - ends[0][1], 100)
                for value, x in ends:
                    self.assertAlmostEqual(x, ends[0][1] + (value - ends[0][0]) * scale, delta=0.5)

    def test_a_guessed_total_is_reported(self):
        rows = items(100, -30, 70)
        self.assertRegex(" ".join(draw("waterfall", items=rows)[1].warnings), "'item 2' is drawn as the total")
        rows[-1]["type"] = "total"
        self.assertEqual(draw("waterfall", items=rows)[1].warnings, [])

    def test_a_waterfall_total_in_the_middle(self):
        root, _ = draw("waterfall", items=[{"label": "a", "value": 10}, {"label": "b", "value": 10}, {"label": "sum", "value": 20, "type": "total"},
                                           {"label": "c", "value": -5}, {"label": "end", "value": 15, "type": "total"}])
        pairs = marks(root)
        self.assertAlmostEqual(pairs[2][0], pairs[0][0], delta=0.02)
        self.assertAlmostEqual(pairs[2][1], pairs[1][1], delta=0.02)
        self.assertAlmostEqual(pairs[3][0], pairs[2][1], delta=0.02)
        self.assertIn("+10", strings(root))
        self.assertNotIn("+20", strings(root))

    def test_a_last_step_without_a_type_is_not_silently_a_total(self):
        # 100 and another 100 make 200 and not "100, total 100".
        try:
            root, canvas = draw("waterfall", items=[{"label": "Before", "value": 100}, {"label": "New module", "value": 100}])
        except ValueError:
            return
        pairs = marks(root)
        self.assertTrue(canvas.warnings or abs(pairs[1][0] - pairs[0][1]) < 0.5, "the step starts at zero again and nobody is told")

    def heat(self, **spec):
        """Rows of (color, text) as they stand in the picture."""
        root, canvas = draw("heatmap", **spec)
        cells = [e for e in root.iter(f"{SVG}rect") if e.get("rx") == "4"]
        texts = [t for t in root.iter(f"{SVG}text") if t.get("text-anchor") == "middle"]
        rows = {}
        for cell in cells:
            x0, y0, x1, y1 = extent(cell)
            inside = [t.text for t in texts if x0 <= num(t, "x") <= x1 and y0 <= num(t, "y") <= y1]
            rows.setdefault(y0, []).append((x0, cell.get("fill"), inside))
        return [[cell[1:] for cell in sorted(rows[y])] for y in sorted(rows)], canvas

    def share(self, color, low, high):
        """Where the color lies between two colors, read from the channel that changes most and compared with the others."""
        parts = [[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (color, low, high)]
        part, a, b = max(zip(*parts), key=lambda channel: abs(channel[2] - channel[1]))
        share = (part - a) / (b - a)
        for part, a, b in zip(*parts):
            self.assertAlmostEqual(part, a + (b - a) * share, delta=1.6)
        return share

    def test_heatmap_cells_have_the_place_and_the_color_of_their_number(self):
        matrix = [[10, 20, 50], [100, 5, 75]]
        for bounds, low, high in (({}, 5, 100), ({"vmin": 0, "vmax": 200}, 0, 200), ({"vmax": 105}, 5, 105)):
            rows, _ = self.heat(rows=["a", "b"], columns=["x", "y", "z"], matrix=matrix, **bounds)
            self.assertEqual([[text for _, text in row] for row in rows], [[[str(v)] for v in row] for row in matrix])
            for row, numbers in zip(rows, matrix):
                for (color, _), value in zip(row, numbers):
                    self.assertAlmostEqual(self.share(color, LIGHT["low"], LIGHT["high"]), (value - low) / (high - low), delta=0.02)

    def test_the_color_scale_ends_at_the_largest_value(self):
        ((first, _, last),), _ = self.heat(rows=["a"], columns=["x", "y", "z"], matrix=[[20, 30, 40]])
        self.assertEqual((first[0], last[0]), (LIGHT["low"], LIGHT["high"]))

    def test_a_cell_that_was_not_measured_is_empty(self):
        spec = {"rows": ["a", "b"], "columns": ["x", "y"], "unit": "%"}
        for matrix in ([[10, None], [None, 30]], [[-10, None], [0, 30]]):
            rows, canvas = self.heat(matrix=matrix, **spec)
            self.assertEqual((rows[0][1], canvas.warnings), ((LIGHT["bg"], ["–"]), []))
            self.assertNotIn(LIGHT["bg"], [rows[0][0][0], rows[1][1][0]])
            self.assertEqual(canvas.rows[0], ["a", f"{matrix[0][0]}%", "–"])
            self.assertIn(f"a: x {matrix[0][0]}%, y –", canvas.describe())
        self.assertEqual(self.heat(matrix=[[10, None], [None, 30]], **spec)[0][0][0][0], LIGHT["low"])  # A gap does not move the scale.
        root, _ = draw("heatmap", rows=["a"], columns=list("abcdefghijklmnopqrstuvwxyzabcdefghijklmnopqrstuvwxyz"), matrix=[[None, 5] * 26])
        self.assertNotIn("–", strings(root))  # There is no room for it.

    def test_heatmap_with_two_directions_and_with_equal_values(self):
        (row,), _ = self.heat(rows=["a"], columns=["w", "x", "y", "z"], matrix=[[-50, 0, 50, 100]])
        self.assertEqual(row[1][0], LIGHT["zero"])
        self.assertEqual(row[3][0], LIGHT["series"][0])
        self.assertAlmostEqual(self.share(row[0][0], LIGHT["zero"], LIGHT["series"][7]), 0.5, delta=0.02)
        self.assertAlmostEqual(self.share(row[2][0], LIGHT["zero"], LIGHT["series"][0]), 0.5, delta=0.02)
        (row,), _ = self.heat(rows=["a"], columns=["x", "y"], matrix=[[7, 7]])
        self.assertEqual(row[0][0], row[1][0])
        ((cell,),), _ = self.heat(rows=["a"], columns=["x"], matrix=[[3]])
        self.assertEqual(cell[1], ["3"])

    def test_sankey_widths_and_joints(self):
        links = [("Web", "Cache", 100), ("Web", "Database", 20), ("Mobile", "Database", 15), ("Mobile", "Cache", 0.5)]
        root, _ = draw("sankey", links=[dict(zip(("source", "target", "value"), link)) for link in links])
        ribbons = [e for e in root.iter(f"{SVG}path") if e.get("data-value")]
        nodes = [e for e in root.iter(f"{SVG}rect") if e.get("data-value")]
        self.assertEqual((len(ribbons), len(nodes)), (4, 4))
        scale = num(ribbons[0], "data-value") / 100
        self.assertGreater(scale * 100, 60)
        sums = {}
        for ribbon, (source, target, value) in zip(ribbons, links):
            self.assertAlmostEqual(num(ribbon, "data-value"), value * scale, delta=0.5)
            points = path_points(ribbon.get("d"))
            left, right = min(x for x, _ in points), max(x for x, _ in points)
            for name, x in ((("source", source), left), (("target", target), right)):
                ys = [y for px, y in points if px == x]
                self.assertAlmostEqual(max(ys) - min(ys), value * scale, delta=0.5)
                sums.setdefault(name, []).append((min(ys), max(ys)))
        for node, name in zip(nodes, (("source", "Web"), ("source", "Mobile"), ("target", "Cache"), ("target", "Database"))):
            _, y0, _, y1 = extent(node)
            self.assertAlmostEqual(y1 - y0, num(node, "data-value"), delta=0.02)
            self.assertAlmostEqual(y1 - y0, sum(b - a for a, b in sums[name]), delta=0.5)
            spans = sorted(sums[name])  # The ribbons fill the box from top to bottom without a gap.
            self.assertAlmostEqual(spans[0][0], y0, delta=0.5)
            self.assertAlmostEqual(spans[-1][1], y1, delta=0.5)
            for a, b in zip(spans, spans[1:]):
                self.assertAlmostEqual(a[1], b[0], delta=0.5)

    def test_donut_slices_have_the_angle_of_their_share(self):
        for values in ((62, 24, 8), (90, 10), (1, 1), (5, 0, 5), (1000, 1)):
            with self.subTest(values=values):
                root, _ = draw("donut", items=items(*values))
                slices = [e for e in root.iter(f"{SVG}path") if e.get("data-share")]
                shares = [v / sum(values) for v in values if v]
                self.assertEqual(len(slices), len(shares))
                at = 0.0
                for element, share in zip(slices, shares):
                    self.assertAlmostEqual(num(element, "data-share"), share, delta=1e-6)
                    d = element.get("d")
                    large = int(re.search(r"A100 100 0 (\d) 1", d)[1])
                    (x0, y0), (x1, y1) = path_points(d)[:2]
                    cx, cy = 120, self.donut_center(root)
                    a, b = (math.atan2(y - cy, x - cx) + math.pi / 2 for x, y in ((x0, y0), (x1, y1)))
                    swept = (b - a) % (2 * math.pi)
                    self.assertEqual(large, int(swept > math.pi))
                    # 0.5 px on the outer edge, plus the gap of at most 0.02 between two slices.
                    self.assertAlmostEqual(a % (2 * math.pi), at, delta=0.006)
                    self.assertLessEqual(swept, share * 2 * math.pi + 0.006)
                    self.assertGreaterEqual(swept, share * 2 * math.pi - 0.026)
                    at += share * 2 * math.pi

    @staticmethod
    def donut_center(root):
        first = next(e for e in root.iter(f"{SVG}path") if e.get("data-share"))
        return path_points(first.get("d"))[0][1] + 100  # The first slice starts at the top of the ring.

    def test_a_single_slice_is_a_closed_ring(self):
        for values in ((100,), (100, 0), (0, 100, 0)):
            root, _ = draw("donut", items=items(*values))
            self.assertEqual(len(root.findall(f"{SVG}circle")), 1)
            self.assertEqual([e for e in root.iter(f"{SVG}path") if e.get("data-share")], [])
            self.assertIn("100 · 100.0%", strings(root))

    def test_radar_points_lie_on_their_axis_at_their_value(self):
        for limit, rows in ((5, [[2, 4, 3, 0, 5], [5, 3, 4, 4, 4]]), (None, [[10, 10, 10]]), (10, [[1, 5, 2]]), (200, [[50, 100, 200, 0]])):
            spec = {"max": limit} if limit else {}
            root, _ = draw("radar", axes=[f"a{i}" for i in range(len(rows[0]))], series=[{"name": f"s{i}", "values": r} for i, r in enumerate(rows)], **spec)
            polygons = list(root.iter(f"{SVG}polygon"))
            rings = [polygon_points(p) for p in polygons if p.get("fill") == "none"]
            shapes = [polygon_points(p) for p in polygons if p.get("fill") != "none"]
            outer = rings[-1]
            cx, cy = (sum(axis) / len(outer) for axis in zip(*outer))
            self.assertAlmostEqual(math.hypot(outer[0][0] - cx, outer[0][1] - cy), 140, delta=0.5)
            self.assertEqual(len(shapes), len(rows))
            for shape, row in zip(shapes, rows):
                for (x, y), (ox, oy), value in zip(shape, outer, row):
                    share = value / (limit or max(rows[0]))
                    self.assertAlmostEqual(x, cx + (ox - cx) * share, delta=0.5)
                    self.assertAlmostEqual(y, cy + (oy - cy) * share, delta=0.5)
            self.assertIn(f"0 – {limit or 10}", strings(root))

    def test_timeline_fills_exactly_the_active_steps(self):
        active = [[0, 1], [], [4], [0, 2, 4]]
        root, _ = draw("timeline", steps=5, tracks=[{"label": f"t{i}", "active": a} for i, a in enumerate(active)])
        rows = {}
        for cell in root.iter(f"{SVG}rect"):
            if cell.get("height") == "28":
                rows.setdefault(num(cell, "y"), []).append((num(cell, "x"), cell.get("fill")))
        found = [[i for i, (_, fill) in enumerate(sorted(rows[y])) if fill == LIGHT["accent"]] for y in sorted(rows)]
        self.assertEqual(found, active)
        self.assertEqual({len(row) for row in rows.values()}, {5})

    def test_arrows_of_layers_end_at_the_named_box(self):
        root, _ = draw("layers", layers=[
            {"boxes": [{"label": "a", "to": ["y"]}, {"label": "b", "to": ["x", "z"]}, {"label": "c"}]},
            {"boxes": [{"label": "x"}, {"label": "y"}, {"label": "z"}]}])
        boxes = {}
        for text in root.iter(f"{SVG}text"):
            boxes[text.text] = next(extent(r) for r in root.iter(f"{SVG}rect") if r.get("rx") == "10"
                                    and extent(r)[0] <= num(text, "x") <= extent(r)[2] and extent(r)[1] <= num(text, "y") <= extent(r)[3])
        paths = list(root.iter(f"{SVG}path"))
        ends = []
        for line, head in zip(paths[::2], paths[1::2]):
            (x, y), (tip_x, tip_y) = path_points(line.get("d"))[0], path_points(head.get("d"))[-1]
            start = [n for n, (x0, _, x1, y1) in boxes.items() if x0 <= x <= x1 and 0 <= y - y1 <= 6]
            end = [n for n, (x0, y0, x1, _) in boxes.items() if x0 <= tip_x <= x1 and 0 <= y0 - tip_y <= 6]
            ends.append((start, end))
        self.assertEqual(ends, [(["a"], ["y"]), (["b"], ["x"]), (["b"], ["z"])])


    def test_max_is_used_when_no_value_reaches_it(self):
        root, _ = draw("bar", max=200, items=items(50, 100))
        track = next(e for e in root.iter(f"{SVG}rect") if e.get("fill") == LIGHT["grid"])
        for (start, end), share in zip(marks(root), (0.25, 0.5)):
            self.assertAlmostEqual(end - start, num(track, "width") * share, delta=0.5)

    def test_numbers_stand_beside_their_bars(self):
        for orientation in ("horizontal", "vertical"):
            root, _ = draw("bar", orientation=orientation, items=items(100, -40))
            bars = [extent(e) for e in root.iter() if e.get("data-from")]
            up, down = (extent(next(t for t in root.iter(f"{SVG}text") if t.text == words)) for words in ("100", "-40"))
            with self.subTest(orientation):
                if orientation == "horizontal":
                    self.assertGreaterEqual(up[0], bars[0][2])
                    self.assertLessEqual(down[2], bars[1][0])
                else:
                    self.assertLessEqual(up[3], bars[0][1])
                    self.assertGreaterEqual(down[1], bars[1][3])

    def test_own_texts_belong_to_their_series(self):
        root, canvas = draw("bar", series=["a", "b"], items=[{"label": "x", "values": [1, 2], "text": ["one", "two"]}])
        self.assertEqual([t for t in strings(root) if t in ("one", "two")], ["one", "two"])
        self.assertEqual(canvas.rows, [["x", "one", "two"]])

    def test_panels_are_named_in_the_text(self):
        canvas = draw("bar", panels=[{"title": "A", "items": items(1)}, {"title": "B", "items": items(2)}])[1]
        self.assertEqual(canvas.rows, [["A, item 0", "1"], ["B, item 0", "2"]])
        canvas = draw("bar", title="T", panels=[{"title": "A", "subtitle": "shorter is better.", "items": items(1)}, {"title": "B", "items": items(2)}, {"subtitle": "in all", "items": items(3)}])[1]
        self.assertEqual(canvas.describe(320), "T. A: shorter is better. in all. A, item 0: 1; B, item 0: 2; item 0: 3")

    def test_the_area_of_a_line_ends_at_zero_and_not_at_the_bottom(self):
        root, _, at = self.line_points(x=["a", "b"], series=[{"values": [-50, 90]}])
        base = polygon_points(next(root.iter(f"{SVG}polygon")))[-2:]
        self.assertGreater(at(-50) - at(0), 20)
        self.assertEqual([round(y - at(0)) for _, y in base], [0, 0])

    def test_the_axis_goes_beyond_the_largest_value(self):
        root, _, _ = self.line_points(x=["a", "b"], series=[{"values": [40, 90]}])
        self.assertEqual([t.text for t in root.iter(f"{SVG}text") if t.get("text-anchor") == "end"], ["0", "25", "50", "75", "100"])

    def test_every_line_ends_with_its_own_last_number(self):
        root, lines, _ = self.line_points(x=["a", "b"], series=[{"name": "s", "values": [1, 50]}, {"name": "t", "values": [2, 90]}])
        ends = {t.text: num(t, "y") for t in root.iter(f"{SVG}text") if t.get("font-weight") == "600"}
        self.assertEqual(set(ends), {"50", "90"})
        for words, line in zip(("50", "90"), lines):
            self.assertAlmostEqual(ends[words], line[-1] + 7, delta=0.5)

    def test_a_line_has_a_gap_where_nothing_was_measured(self):
        for count, shown in ((8, 5), (30, 2)):  # More than 20 points have no dots, except for the last one and one without a neighbor.
            values = [None, 10, 20, None, 40, None, 30, 25] + [None] * (count - 8)
            root, canvas = draw("line", x=[str(i) for i in range(count)], unit="s", series=[{"values": values}])
            lines, areas = ([polygon_points(e) for e in root.iter(f"{SVG}{tag}")] for tag in ("polyline", "polygon"))
            dots = [(num(e, "cx"), num(e, "cy")) for e in root.iter(f"{SVG}circle")]
            self.assertEqual(([len(line) for line in lines], [len(area) for area in areas], len(dots)), ([2, 2], [4, 4], shown))
            for line, area in zip(lines, areas):
                self.assertEqual((area[:2], area[2][0], area[3][0]), (line, line[1][0], line[0][0]))
            self.assertEqual(len([x for x, _ in dots if lines[0][1][0] < x < lines[1][0][0]]), 1)
            (end,) = [t for t in root.iter(f"{SVG}text") if t.get("font-weight") == "600"]
            self.assertEqual((end.text, canvas.warnings), ("25 s", []))
            self.assertAlmostEqual(num(end, "x"), lines[1][1][0] + 11, delta=0.02)
            self.assertAlmostEqual(num(end, "y"), lines[1][1][1] + 7, delta=0.02)
            shapes = [e for e in root.iter() if e.tag in (f"{SVG}rect", f"{SVG}line", f"{SVG}text")]
            ground, (x0, y0, x1, _) = shapes[shapes.index(end) - 1], extent(end)
            self.assertEqual(ground.tag == f"{SVG}rect", count > 8)  # At the right edge no line of the grid can cross the number.
            if count > 8:
                a, b, c, d = extent(ground)
                self.assertEqual((ground.get("fill"), a <= x0 and b <= y0 and c >= x1 and d >= num(end, "y")), (LIGHT["bg"], True))
            self.assertEqual((canvas.rows[0], canvas.rows[4]), (["0", "–"], ["4", "40 s"]))
            self.assertTrue(canvas.describe().startswith("0: –; 1: 10 s; 2: 20 s; 3: –; 4: 40 s"))

    def test_a_flat_line_is_reported_up_to_15_percent(self):
        for low, words in ((90, "uses only 10% of the height"), (50, None)):
            warnings = " ".join(draw("line", x=["a", "b"], series=[{"values": [low, 100]}])[1].warnings)
            self.assertEqual(warnings.partition(". ")[0].partition("line ")[2], words or "")

    def test_the_first_and_the_last_label_always_stay(self):
        names = [f"month {i}" for i in range(1, 31)]
        for kind, spec in (("line", {"x": names, "series": [{"values": list(range(30))}]}),
                           ("timeline", {"labels": names, "tracks": [{"label": "a", "active": [0]}]})):
            root, canvas = draw(kind, **spec)
            shown = [t for t in strings(root) if t in names]
            self.assertEqual((shown[0], shown[-1], canvas.warnings), ("month 1", "month 30", []), kind)
            self.assertLess(len(shown), 30)

    def test_waterfall_colors_tell_sums_gains_and_losses_apart(self):
        root, _ = draw("waterfall", items=[*items(100, -30, 10), {"label": "end", "value": 80, "type": "total"}])
        fills = [e.get("fill") for e in root.iter() if e.get("data-from")]
        self.assertEqual(fills, [LIGHT["rest"], LIGHT["series"][1], LIGHT["accent"], LIGHT["rest"]])

    def test_sankey_ribbons_have_the_color_of_their_source(self):
        links = [("Web", "Cache", 3), ("Mobile", "Cache", 2), ("Web", "Database", 1)]
        root, _ = draw("sankey", links=[dict(zip(("source", "target", "value"), link)) for link in links])
        nodes = [e.get("fill") for e in root.iter(f"{SVG}rect") if e.get("data-value")]
        ribbons = [e.get("fill") for e in root.iter(f"{SVG}path") if e.get("data-value")]
        self.assertNotEqual(nodes[0], nodes[1])
        self.assertEqual(ribbons, [nodes[0], nodes[1], nodes[0]])

    def test_donut_numbers(self):
        shown = strings(draw("donut", items=items(62, 24, 8))[0])
        for words in ("94", "62 · 66.0%", "24 · 25.5%", "8 · 8.5%"):
            self.assertIn(words, shown)
        shown = strings(draw("donut", unit="%", items=items(60, 40))[0])  # A second percentage would only confuse.
        self.assertEqual(sorted(t for t in shown if "item" not in t), ["100%", "40%", "60%"])

    def test_percentages_of_a_donut_that_are_not_100_are_reported(self):
        for values, total in (((60, 60), "120"), ((50, 20.5), "70.5"), ((33.3, 33.3, 33.2), "99.8"), ((60, 40), None), ((33, 33, 33), None), ((33.3, 33.3, 33.3), None),
                              ((66.7, 33.4), None), ((100 / 3, 100 / 3, 100 / 3), None), ((60.0, 39), None), ((12.5, 87), None)):
            wanted = [f"The values are percentages, but their sum is {total}% and not 100%. Correct them, or show them with the type bar."] if total else []
            warnings = draw("donut", unit="%", items=items(*values))[1].warnings
            self.assertEqual([w for w in warnings if "too long for the ring" not in w], wanted, values)
        self.assertEqual(draw("donut", unit="s", items=items(60, 60))[1].warnings, [])

    def test_chosen_colors_are_used(self):
        for theme, colors in (("light", LIGHT), ("dark", DARK)):
            root, _ = draw("bar", theme, accent="green", items=items(1))
            self.assertEqual([e.get("fill") for e in root.iter() if e.get("data-from")], [colors["series"][5]])
            rows = [{"name": "a", "values": [1, 2], "color": "teal"}, {"name": "b", "values": [2, 1]}]
            root, _ = draw("line", theme, x=["a", "b"], series=rows)
            self.assertEqual([e.get("stroke") for e in root.iter(f"{SVG}polyline")], [colors["series"][2], colors["series"][1]])

    def test_arrows_of_a_flow_lead_to_the_next_step(self):
        root, _ = draw("flow", steps=[{"label": "a"}, {"label": "b"}, {"label": "c"}])
        dots = [num(c, "cy") for c in root.iter(f"{SVG}circle")]
        paths = [path_points(p.get("d")) for p in root.iter(f"{SVG}path")]
        self.assertEqual((len(dots), len(paths)), (3, 4))
        for line, head, above, below in zip(paths[::2], paths[1::2], dots, dots[1:]):
            self.assertLess(above, line[0][1])
            self.assertLess(line[0][1], head[-1][1])
            self.assertLess(head[-1][1], below)

    def test_a_number_with_a_detail_pushes_the_next_step_down(self):
        root, canvas = draw("flow", steps=[{"label": "a", "value": 5, "detail": "files"}, {"label": "b", "value": 6}])
        self.assertEqual(canvas.warnings, [])
        texts = {t.text: extent(t) for t in root.iter(f"{SVG}text")}
        self.assertLess(texts["files"][3], texts["6"][1])

    def test_parts_outside_the_project_have_a_dashed_border(self):
        for layer, dashed in (({"boxes": [{"label": "a"}, {"label": "b", "outside": True}]}, 1),
                              ({"title": "t", "outside": True, "boxes": [{"label": "a"}]}, 1), ({"boxes": [{"label": "a"}]}, 0)):
            root, _ = draw("layers", layers=[layer])
            self.assertEqual(sum(1 for r in root.iter(f"{SVG}rect") if r.get("stroke-dasharray")), dashed)

    def test_the_text_version_has_every_part(self):
        canvas = draw("kpi", items=[{"label": "Time", "value": "12 ms", "delta": "-20%", "note": "median"}])[1]
        self.assertEqual(canvas.describe(), "Time: 12 ms, -20%, median")
        canvas = draw("hero", title="tool", tagline="Does it", pills=["fast", "small"])[1]
        self.assertEqual(canvas.describe(), "tool. Does it; fast; small")

    def test_the_text_version_says_the_subtitle_once(self):
        for kind, spec, wanted in (("bar", {"title": "Speed", "subtitle": "Jobs per second,\nlonger is better.", "items": items(310)},
                                    "Speed. Jobs per second, longer is better. item 0: 310"),
                                   ("layers", {"subtitle": "Parts", "layers": [{"boxes": [{"label": "a"}]}]}, "Parts. a"),
                                   ("line", {"title": "Up", "subtitle": "Jobs", "x": ["a", "b"], "series": [{"name": "Jobs", "values": [1, 2]}]}, "Up. Jobs. a: 1; b: 2"),
                                   ("hero", {"title": "tool", "subtitle": "Does it", "pills": ["fast"]}, "tool. Does it; fast")):
            root, canvas = draw(kind, **spec)
            self.assertEqual((canvas.describe(320), " ".join(root.find(f"{SVG}desc").text.split())[:len(wanted)]), (wanted, wanted))

    def test_the_title_can_be_left_out_of_the_picture(self):
        root, canvas = draw("bar", title="In the heading", show_title=False, items=items(1))
        self.assertNotIn("In the heading", strings(root))
        self.assertEqual(root.find(f"{SVG}title").text, "In the heading")
        self.assertIn("In the heading", canvas.describe())

    def bar_fills(self, theme="light", **spec):
        return [e.get("fill") for e in draw("bar", theme, **spec)[0].iter() if e.get("data-from")]

    @staticmethod
    def as_shown(value, theme):
        """A color of the input as the picture of this theme shows it."""
        t = core.THEMES[theme]
        if value in core.COLOR_NAMES:
            return t["series"][core.COLOR_NAMES.index(value)]
        return t[value] if value in t else svg_canvas.visible(value, t["bg"])

    @staticmethod
    def apart(a, b):
        return math.dist(*(tuple(bytes.fromhex(color[1:])) for color in (a, b)))

    def row_colors(self, kind, theme, colors, more):
        """The color of every row in a finished picture."""
        def own(color):
            return {"color": color} if color else {}
        if kind == "donut":
            root, _ = draw(kind, theme, items=[{"label": f"n{i}", "value": i + 1, **own(c)} for i, c in enumerate(colors)], **more)
            ring = [e.get("fill") for e in root.iter(f"{SVG}path")] or [root.find(f"{SVG}circle").get("stroke")]
            self.assertEqual(ring, [e.get("fill") for e in root.iter(f"{SVG}rect") if e.get("width") == "14"])
            return ring
        if kind == "sankey":  # Here a color belongs to the flow of the source.
            root, _ = draw(kind, theme, links=[{"source": f"n{i}", "target": "t", "value": i + 1, **own(c)} for i, c in enumerate(colors)], **more)
            return [e.get("fill") for e in root.iter(f"{SVG}rect") if e.get("data-value")][:len(colors)]
        series = [{"name": f"n{i}", "values": [1, 2, 3], **own(c)} for i, c in enumerate(colors)]
        if kind == "line":
            return [e.get("stroke") for e in draw(kind, theme, x=["a", "b", "c"], series=series, **more)[0].iter(f"{SVG}polyline")]
        return [e.get("stroke") for e in draw(kind, theme, axes=["a", "b", "c"], series=series, **more)[0].iter(f"{SVG}polygon")][4:]

    def test_chosen_colors_look_different_from_every_other_color(self):
        """Accents and own colors by name, as any hex color and as one next to a palette color. No chosen color is closer to
        another color than the two closest colors of the palette, and the light and the dark picture choose the same entries."""
        rnd = random.Random(7)
        gaps = {theme: min(self.apart(a, b) for i, a in enumerate(t["series"]) for b in t["series"][:i]) for theme, t in core.THEMES.items()}

        def color():
            k = rnd.random()
            if k < 0.35:
                return rnd.choice([*core.COLOR_NAMES, "accent", "good", "warn", "bad", "rest"])
            if k < 0.5:
                return f"#{rnd.randrange(1 << 24):06X}"
            near = bytes.fromhex(rnd.choice([*LIGHT["series"], *DARK["series"], *core.NEON])[1:])
            return "#" + "".join(f"{max(0, min(255, v + rnd.randint(-30, 30))):02x}" for v in near)

        enough, crowded = 0, 0
        for number in range(600):
            kind, themes = ("donut", "line", "radar", "sankey")[number % 4], rnd.choice((("light", "dark"), ("light", "dark"), ("neon",)))
            colors = [color() if rnd.random() < 0.3 else None for _ in range(rnd.randint(1, 8))]
            main = color() if rnd.random() < 0.7 else "accent"
            more = {} if main == "accent" and rnd.random() < 0.5 else {"accent": main}
            chosen = [i for i, c in enumerate(colors) if c is None or kind == "sankey"]

            def free(taken):
                return sum(all(self.apart(self.as_shown(name, t), self.as_shown(main if c == "accent" else c, t)) >= gaps[t] for c in taken for t in themes)
                           for name in core.COLOR_NAMES)
            all_apart = free({main, *filter(None, colors)}) >= len(chosen)
            sources_apart = all_apart or (kind == "sankey" and free({main}) >= len(chosen))  # The flows of other sources come second.
            enough, crowded = enough + all_apart, crowded + (not all_apart)
            with self.subTest(number=number, kind=kind, themes=themes, accent=main, colors=colors):
                pictures = [self.row_colors(kind, theme, colors, more) for theme in themes]  # Given colors never stop the command.
                for theme, shown in zip(themes, pictures):
                    accent = self.as_shown(main, theme)
                    given = [accent if c == "accent" else c and self.as_shown(c, theme) for c in colors] if all_apart else [None] * len(colors)
                    self.assertEqual((len(shown), len({shown[i] for i in chosen})), (len(colors), len(chosen)))
                    for i in chosen if sources_apart else ():
                        others = [c for k in range(len(colors)) if k != i for c in (shown[k], given[k]) if c] + ([accent] if shown[i] != accent else [])
                        self.assertGreaterEqual(min((self.apart(shown[i], c) for c in others), default=999), gaps[theme], (theme, i, shown))
                places = [[None if shown[i] == self.as_shown(main, theme) else core.THEMES[theme]["series"].index(shown[i]) for i in chosen]
                          for theme, shown in zip(themes, pictures)]
                self.assertEqual(places[0], places[-1])
        self.assertGreater(min(enough, crowded), 50)

    def test_given_colors_never_stop_the_command(self):
        """The places in the palette of what is chosen, when the given colors leave too few that look different."""
        def flows(count, *colors):
            return [{"source": f"s{i}", "target": f"t{j}", "value": 20 - j, "color": c} for i in range(count) for j, c in enumerate(colors)]
        many = {"series": [f"s{i}" for i in range(8)], "items": [{"label": "x", "values": [1] * 8}]}
        for theme in ("light", "dark"):
            series = core.THEMES[theme]["series"]
            for count, colors, places in ((3, ("good", "bad"), (0, 2, 3)), (6, ("good", "bad"), (0, 2, 3, 4, 6, 1)), (8, ("good", "bad"), (0, 2, 3, 4, 6, 1, 5, 7)),
                                          (5, ("good", "bad", "rest", "warn"), (0, 2, 4, 6, 1))):
                with self.subTest(theme=theme, count=count, colors=colors):
                    root, canvas = draw("sankey", theme, links=flows(count, *colors))
                    nodes = [e.get("fill") for e in root.iter(f"{SVG}rect") if e.get("data-value")][:count]
                    self.assertEqual((nodes, canvas.warnings), ([series[i] for i in places], []))
            for accent, places in (("#f05c40", (2, 3, 4, 5, 6, 0, 1)), ("red", (1, 2, 3, 4, 5, 6, 0))):  # #f05c40 lies between orange and red.
                self.assertEqual(self.row_colors("line", theme, [None] * 8, {"accent": accent}), [self.as_shown(accent, theme), *(series[i] for i in places)])
            shown = self.bar_fills(theme, panels=[many, {"items": items(1, 2, 3, color="bad")}])
            self.assertEqual(sorted(shown[:8]), sorted(series))

    def test_a_waterfall_chooses_only_the_colors_that_it_needs(self):
        def fills(theme, *rows):
            rows = [{"label": f"n{i}", "value": value, "color": color, "type": kind} for i, (value, color, kind) in enumerate(rows)]
            root, canvas = draw("waterfall", theme, items=rows)
            self.assertEqual(canvas.warnings, [])
            return [e.get("fill") for e in root.iter() if e.get("data-from")]
        values = (100, -20, 45, -15, -10, 5, 105, 1)
        kinds = ("total", None, None, None, None, None, "total", "change")
        for theme in ("light", "dark"):
            series, rest = core.THEMES[theme]["series"], core.THEMES[theme]["rest"]
            for own in (LIGHT["series"], core.COLOR_NAMES, "#3b82f6 #ef4444 #22c55e #f97316 #8b5cf6 #eab308 #ec4899 #14b8a6".split()):
                with self.subTest(theme=theme, own=own):
                    self.assertEqual(fills(theme, *zip(values, own, kinds)), [self.as_shown(c, theme) for c in own])
            crowded = [*zip(values, core.COLOR_NAMES, kinds), (9, None, None), (-9, None, None), (106, None, "total")]
            self.assertEqual(fills(theme, *crowded)[8:], [series[0], series[1], rest])
            self.assertEqual(fills(theme, (100, "blue", "total"), (-20, None, None), (80, None, "total")), [series[0], series[1], rest])
            self.assertEqual(fills(theme, (100, "blue", "total"), (20, None, None), (120, None, "total")), [series[0], series[1], rest])

    def test_colors_that_look_like_a_color_of_the_palette(self):
        light, dark = LIGHT["series"], DARK["series"]
        for accent, third in (("#f97316", 3), ("#ff6600", 3), ("#ff6b35", 3), ("#fd7e14", 3), ("#ff7f0e", 3), ("#e34c26", 3), ("#14b8a6", 3)):
            for theme, series in (("light", light), ("dark", dark)):
                second = 1 if accent == "#14b8a6" else 2
                for kind in ("line", "radar", "donut", "sankey"):
                    self.assertEqual(self.row_colors(kind, theme, [None] * 3, {"accent": accent}),
                                     [self.as_shown(accent, theme), series[second], series[third]], (kind, accent))
                self.assertEqual(self.row_colors("line", theme, [accent, None], {})[1], series[second], accent)
        two = {"series": ["cold", "warm"], "items": [{"label": "build", "values": [41, 7.9]}, {"label": "test", "values": [63.5, None]}]}
        self.assertEqual(self.bar_fills(accent="#ff6600", **two), [self.as_shown("#ff6600", "light"), light[2], self.as_shown("#ff6600", "light")])
        # Colors that somebody wants close together or twice stay, without a message.
        root, canvas = draw("donut", items=[{**item, "color": c} for item, c in zip(items(1, 2, 3), ("#ff6600", "#ff6b00", "#ff6600"))])
        self.assertEqual(([e.get("fill") for e in root.iter(f"{SVG}path")], canvas.warnings),
                         ([self.as_shown(c, "light") for c in ("#ff6600", "#ff6b00", "#ff6600")], []))

    def test_a_color_of_one_panel_is_not_chosen_in_another_one(self):
        two = {"series": ["a", "b"], "items": [{"label": "x", "values": [1, 2]}]}
        one = {"items": [{"label": "y", "value": 1, "color": "#f97316"}]}
        for panels, places in (([two, one], slice(0, 2)), ([one, two], slice(1, 3))):
            self.assertEqual(self.bar_fills(panels=panels)[places], [LIGHT["series"][0], LIGHT["series"][2]])
        self.assertEqual(self.bar_fills(panels=[two, two]), [LIGHT["series"][0], LIGHT["series"][1]] * 2)

    def test_the_two_ends_of_a_heatmap_are_the_same_in_both_pictures(self):
        rnd = random.Random(3)
        for color in ("purple", "pink", "blue", "red", *(f"#{rnd.randrange(1 << 24):06x}" for _ in range(300))):
            places = [core.THEMES[theme]["series"].index(self.heat(theme=theme, rows=["r"], columns=["a", "b"], matrix=[[-5, 5]], accent=color)[0][0][0][0])
                      for theme in ("light", "dark")]
            self.assertEqual(places[0], places[1], color)

    def test_many_entries_with_few_colors(self):
        rows = [*items(*range(1, 9), color="rest"), *items(3, 4)]
        root, canvas = draw("donut", items=rows)
        self.assertEqual([e.get("fill") for e in root.iter(f"{SVG}path")], [LIGHT["rest"]] * 8 + [LIGHT["series"][1], LIGHT["series"][2]])

    def test_the_next_free_color_of_the_palette_is_taken(self):
        """Colors by their place in the palette, in every type that gives them out."""
        def rows(*colors, **more):
            return [{"name": f"n{i}", "values": [1, 2, 3], **({"color": c} if c else {}), **more} for i, c in enumerate(colors)]
        cases = [  # accent, own colors, expected places in the palette
            (None, (None, None, None), (0, 1, 2)), ("orange", (None, None, None), (1, 2, 3)), ("teal", (None, None, None), (2, 1, 3)),
            (None, ("orange", None, None), (1, 2, 3)), (None, (None, "#0969DA", None), (1, None, 2)), (None, ("red", "red", None), (7, 7, 2)),
            (None, ("#f47230", None), (None, 2)), ("#E76624", (None, None), (None, 2)), ("orange", ("teal", None), (2, 3)),
        ]
        for theme in ("light", "dark"):
            palette = core.THEMES[theme]["series"]
            for accent, own, places in cases:
                expected = [None if place is None else palette[place] for place in places]
                more = {"accent": accent} if accent else {}
                line = [e.get("stroke") for e in draw("line", theme, x=["a", "b", "c"], series=rows(*own), **more)[0].iter(f"{SVG}polyline")]
                radar = [e.get("stroke") for e in draw("radar", theme, axes=["a", "b", "c"], series=rows(*own), **more)[0].iter(f"{SVG}polygon")][4:]
                with self.subTest(theme=theme, accent=accent, own=own):
                    self.assertEqual(line, radar)
                    self.assertEqual([None if place is None else color for color, place in zip(line, places)], expected)
        two = {"series": ["a", "b"], "items": [{"label": "x", "values": [1, 2]}]}
        self.assertEqual(self.bar_fills(accent="orange", **two), [LIGHT["series"][1], LIGHT["series"][2]])
        self.assertEqual(self.bar_fills(accent="orange", panels=[two]), [LIGHT["series"][1], LIGHT["series"][2]])

    def test_colors_of_sankey_and_waterfall_with_an_accent(self):
        for owner, places in (("Mobile", (1, 2, 3)), ("Web", (1, 3, 4))):  # A source may have the color of its own flow.
            links = [{"source": name, "target": "x", "value": 3, **({"color": "teal"} if name == owner else {})} for name in ("Web", "Mobile", "Desk")]
            root, _ = draw("sankey", accent="orange", links=links)
            nodes = [e.get("fill") for e in root.iter(f"{SVG}rect") if e.get("data-value")][:3]
            self.assertEqual(nodes, [LIGHT["series"][i] for i in places])
        root, _ = draw("waterfall", accent="orange", items=[*items(100, 10, -30), {"label": "end", "value": 80, "type": "total"}])
        self.assertEqual([e.get("fill") for e in root.iter() if e.get("data-from")], [LIGHT["rest"], LIGHT["series"][1], LIGHT["series"][2], LIGHT["rest"]])
        # A color that the user gives to one item is not chosen for the others, unless its name says what it means.
        for color, gain, loss in (("orange", 0, 2), ("#f97316", 0, 2), ("blue", 1, 2), ("teal", 0, 1), ("bad", 0, 1), ("accent", 0, 1)):
            with self.subTest(color=color):
                root, _ = draw("waterfall", items=[*items(100, 10, -30), {"label": "end", "value": 80, "type": "total", "color": color}])
                self.assertEqual([e.get("fill") for e in root.iter() if e.get("data-from")][1:3], [LIGHT["series"][gain], LIGHT["series"][loss]])

    def test_a_missing_value_in_a_column(self):
        for rows, count in (([[3], [None]], 1), ([[None], [-5], [4]], 2)):
            root, canvas = draw("bar", orientation="vertical", unit="s", series=["run"],
                                items=[{"label": f"n{i}", "values": v} for i, v in enumerate(rows)])
            self.assertEqual((canvas.warnings, len(marks(root))), ([], count))
            (dash,) = [t for t in root.iter(f"{SVG}text") if t.text == "–"]
            zero = marks(root)[0][0]
            self.assertEqual((num(dash, "y"), dash.get("fill")), (round(zero - 8, 2), LIGHT["muted"]))
            self.assertIn(f"n{0 if rows[0] == [None] else 1}: –", canvas.describe())

    def test_the_text_of_a_missing_value_stands_in_the_place_of_the_dash(self):
        def places(orientation, own, **more):
            rows = [{"label": "build", "values": [3]}, {"label": "test", "values": [None], **({"text": [own]} if own is not None else {})}]
            root, canvas = draw("bar", unit="s", series=["x"], items=rows, orientation=orientation, **more)
            self.assertEqual(canvas.warnings, [])
            (found,) = [t for t in root.iter(f"{SVG}text") if t.text == ("–" if own is None else core.number_text(own))]
            self.assertEqual((canvas.rows[1], len(marks(root))), (["test", found.text], 1))
            return [found.get(key) for key in ("x", "y", "fill", "text-anchor", "font-weight")]
        for orientation in ("horizontal", "vertical"):
            for more in ({}, {"max": 9}):
                for own in ("timeout", 1234567.5, 0):
                    self.assertEqual(places(orientation, own, **more), places(orientation, None, **more))
        root, canvas = draw("bar", unit="s", series=["x", "y"], items=[{"label": "build", "values": [3, 4], "text": ["about 3 s", None]},
                                                                       {"label": "test", "values": [1, None], "text": ["1 s", "timeout after 300 s"]}])
        self.assertEqual((strings(root), canvas.warnings), (["x", "y", "build", "about 3 s", "4 s", "test", "1 s", "timeout after 300 s"], []))

    # The names of an axis: (text, x0, x1, y) in the order of the picture.
    def axis_names(self, kind, names, **more):
        spec = {"timeline": {"labels": names, "tracks": [{"label": more.pop("track", "Build"), "active": [1, 2]}]},
                "line": {"x": names, "series": [{"values": list(range(len(names)))}]},
                "heatmap": {"rows": ["r"], "columns": names, "matrix": [list(range(len(names)))]}}[kind]
        root, canvas = draw(kind, **spec, **more)
        shown = [(t.text, *extent(t)[::2], num(t, "y")) for t in root.iter(f"{SVG}text") if t.get("fill") == LIGHT["muted"] and t.get("text-anchor") != "end"]
        return root, canvas, [s for s in shown if any(s[0] in name for name in names)]

    def test_long_names_of_steps_use_two_lines(self):
        names = ["Requirements", "Design", "Implementation", "Verification", "Rollout"]
        for track in ("Build", "요구 사항 정리와 검토"):
            root, canvas, shown = self.axis_names("timeline", names, track=track)
            self.assertEqual(([s[0] for s in shown], canvas.warnings), (names, []))
            self.assertEqual([s[3] for s in shown], [32, 54, 32, 54, 32])
            cells = [extent(r) for r in root.iter(f"{SVG}rect") if r.get("height") == "28"]
            for (_, x0, x1, _), cell in zip(shown, cells):  # Every name stands above its own step.
                self.assertTrue(x0 - 0.1 <= (cell[0] + cell[2]) / 2 <= x1 + 0.1)
                self.assertGreater(cell[1], 54 + 4)
            for line in (shown[::2], shown[1::2]):
                self.assertTrue(all(b[1] - a[2] >= 11.9 for a, b in zip(line, line[1:])))
        root, canvas, shown = self.axis_names("timeline", ["Collect wishes", "Draw screens", "Write code", "Test it all", "Roll out"])
        self.assertEqual([(s[0], s[3]) for s in shown], [("Collect", 32), ("wishes", 54), ("Draw", 32), ("screens", 54), ("Write code", 54),
                                                         ("Test it all", 54), ("Roll out", 54)])
        self.assertEqual(canvas.warnings, [])

    def test_long_names_below_a_line_and_above_a_heatmap(self):
        names = ["first release", "a", "b", "bug fix", "public"] * 2
        for kind in ("line", "heatmap"):
            root, canvas, shown = self.axis_names(kind, names)
            self.assertEqual(sorted(s[0] for s in shown), sorted(names), kind)
            self.assertEqual({round(s[3] - shown[0][3]) for s in shown}, {0, 22}, kind)
            self.assertFalse([w for w in canvas.warnings if "axis" in w])
        one, two = (draw("line", x=x, series=[{"values": list(range(10))}])[0] for x in ([str(i) for i in range(10)], names))
        self.assertEqual(num(two, "height") - num(one, "height"), 22)

    def test_names_that_have_no_room_on_two_lines_are_named(self):
        names = [f"{word} step of work" for word in "one two three four five six seven eight nine ten".split()]
        for kind in ("timeline", "line", "heatmap"):
            _, canvas, shown = self.axis_names(kind, names)
            kept = [s[0] for s in shown]
            self.assertEqual((kept[0], kept[-1]), (names[0], names[-1]))
            told = "The axis has no room for the names " + ", ".join(f"'{name}'" for name in names if name not in kept) + ". Use shorter or fewer names."
            self.assertEqual([w for w in canvas.warnings if "axis" in w], [told], kind)
            self.assertLess(len(kept), 10)
        _, canvas, shown = self.axis_names("line", [name if i in (0, 5, 9) else "" for i, name in enumerate(names)])
        self.assertEqual(([s[0] for s in shown], canvas.warnings), ([names[0], names[5], names[9]], []))  # Nobody misses an empty name.

    def test_an_even_count_needs_no_warning(self):
        start = date(2026, 1, 20)
        days = [start + timedelta(i) for i in range(400)]
        months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
        even = [
            [str(i) for i in range(60)], [f"W{i}" for i in range(1, 60)], [f"{i % 24:02}" for i in range(0, 200, 4)], [f"{i} km" for i in range(0, 6000, 100)],
            [f"{i:,}" for i in range(0, 60000, 500)], [f"{i / 4:g}" for i in range(60)], [f"{i} °C" for i in range(-30, 30)], [f"v1.{i}.0" for i in range(60)],
            [str(day) for day in days], [str(day) for day in days[::7]], [f"{day.month}/{day.day}" for day in days], [f"{day.day}.{day.month}." for day in days],
            [f"{months[day.month - 1]} {day.day}" for day in days], [f"{day.month}월 {day.day}일" for day in days],
            [f"{2020 + i // 12}-{i % 12 + 1:02}" for i in range(60)], [f"{months[i % 12]} {2020 + i // 12}" for i in range(60)], months * 5,
            [f"Q{i % 4 + 1} {2010 + i // 4}" for i in range(60)], [f"{i // 60 % 24:02}:{i % 60:02}" for i in range(600, 3000, 30)],
            [f"{i}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(i, 'th')}" for i in range(1, 20)],
        ]
        for names in even:
            with self.subTest(names[:4]):
                self.assertTrue(svg_canvas.counts_evenly(names))
                names = names[:60]
                _, canvas, shown = self.axis_names("line", names)
                self.assertEqual(canvas.warnings, [])
                self.assertEqual((shown[0][0], shown[-1][0], len({s[3] for s in shown})), (names[0], names[-1], 1))
        for names in (["1", "10", "100"], ["1", "2", "2", "3"], ["2026-01-01", "2026-01-02", "2026-01-05"], ["Jan", "Feb", "Apr"], ["v1.0", "v1.1", "v1.3"],
                      ["x1", "y2", "z3"], ["market", "marble", "mars"], ["1", "1", "1"], ["1", "5", "2"], [f"{'9' * 30}-1-1", "2-1-1", "3-1-9"], ["a"]):
            with self.subTest(names):
                self.assertFalse(svg_canvas.counts_evenly(names))

    def test_dates_and_times_need_no_warning(self):
        days = [date(2026, 1, 1) + timedelta(i) for i in range(90)]
        work = [day for day in days if day.weekday() < 5]
        ends = [date(2024 + i // 12, i % 12 + 1, 1) - timedelta(1) for i in range(1, 40)]
        dates = [
            [str(day) for day in ends], [f"{i % 12 or 12} {'AM' if i < 12 else 'PM'}" for i in range(24)], [str(day) for day in work[:32]],
            [f"{('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')[day.weekday()]} {day.day:02}" for day in days[:31]],
            [f"{day.month:02}/{day.day:02}({'월화수목금토일'[day.weekday()]})" for day in days[:31]], [f"H{i % 2 + 1} {2010 + i // 2}" for i in range(24)],
            [f"{'오전' if i < 12 else '오후'} {i % 12 or 12}시" for i in range(24)], [f"{day.year}년 {day.month}월 {day.day}일" for day in ends],
            [f"{2010 + i // 2}년 {'상하'[i % 2]}반기" for i in range(24)], [f"{day.month}/{day.day}" for day in work], [f"{day.day}.{day.month}.{day.year}" for day in work],
            [f"{day}T09:30" for day in work], [f"{day.day}/{day.month}" for day in work], [f"January {day.day}, {day.year}" for day in work[:20]],
            [f"2025-W{i:02}" for i in range(1, 53) if i % 5], [f"{i}주" for i in (*range(1, 20), *range(21, 40))],
            [f"Q{i} {year}" for year in range(2010, 2022) for i in (1, 2, 4)],
        ]
        for names in dates:
            with self.subTest(names[:3]):
                self.assertTrue(svg_canvas.dates_or_times(names))
                self.assertFalse(svg_canvas.counts_evenly(names))
                for kind in ("line", "timeline", "heatmap"):
                    _, canvas, shown = self.axis_names(kind, names[:40])
                    self.assertEqual([w for w in canvas.warnings if "axis" in w], [])
                    self.assertTrue(1 < len(shown) < len(names[:40]))
        for names in (["2025-01-31T10:00:00Z"], ["9:30 a.m.", "1 p.m."], ["2025. 1. 31.", "2025. 2. 28."], ["2025.01.31", "2025.02.28"], ["1Q25", "4Q25"], ["Q1'25"], ["12/30", "1/2"], ["2.1.", "5.1."],
                      ["1월 1일 목", "1월 5일 (월)"], ["25년 1분기"], ["Sept 3rd"], ["10:00-11:30"], ["Mon", "Wed"], ["Jan", "Mar"]):
            self.assertTrue(svg_canvas.dates_or_times(names), names)
        others = [[str(2 ** i) for i in range(30)], [f"1.{i + i // 5}" for i in range(60)], [f"gpt-{i * i}" for i in range(40)], [f"2024.{i}" for i in range(1, 60, 1) if i % 7],
                  [f"1/{128 - i * i}" for i in range(11)] * 4, [f"{i * i}시간" for i in range(30)], [f"PM{i * i / 2}" for i in range(30)], [f"H{i * i}" for i in range(1, 30)],
                  [f"{2024 + i // 12}.{i % 12 + 1}.{patch}" for i in range(9, 15) for patch in (1, 2, 4)]]
        for names in others:
            with self.subTest(names[:3]):
                _, canvas, shown = self.axis_names("line", names)
                self.assertEqual(len([w for w in canvas.warnings if w.startswith("The axis has no room for the names ")]), 1)
        for names in (["1", "2", "5"], ["1.9", "1.10", "2.0"], ["2019", "2021"], ["1/8", "1/4", "1/2"], ["16:9", "4:3"], ["18-24", "25-34"], ["1년", "3년"], ["30일", "90일"],
                      ["월", "화"], ["Jan", "total"], ["Q1", "Q7"], ["Marble"], ["May 5000"], ["", "Jan"], ["1.2.3"], ["2024.10.1", "2024.10.4"]):
            self.assertFalse(svg_canvas.dates_or_times(names), names)

    def test_the_name_of_a_line_that_is_not_drawn_is_in_the_text(self):
        def one(*names, **more):
            root, canvas = draw("line", x=["Jan", "Feb"], unit="%", series=[{"values": [1, 2], **({} if name is None else {"name": name})} for name in names], **more)
            self.assertEqual(root.find(f"{SVG}desc").text, canvas.describe())
            return strings(root), canvas.describe(320)
        drawn, text = one("API", title="Up", subtitle="Period")
        self.assertEqual(("API" in drawn, text), (False, "Up. Period. API. Jan: 1%; Feb: 2%"))
        self.assertEqual(one("API", subtitle="Period")[1], "Period. API. Jan: 1%; Feb: 2%")
        for names, more, wanted in ((["API"], {"title": "Up"}, "Up. Jan: 1%; Feb: 2%"), ([None], {"title": "Up", "subtitle": "Period"}, "Up. Period. Jan: 1%; Feb: 2%"),
                                    (["Up"], {"title": "Up", "subtitle": "Period"}, "Up. Period. Jan: 1%; Feb: 2%"),
                                    (["API", "Web"], {"title": "Up", "subtitle": "Period"}, "Up. Period. Jan: API 1%, Web 1%; Feb: API 2%, Web 2%")):
            self.assertEqual(one(*names, **more)[1], wanted)

    def test_an_empty_text_hides_no_number(self):
        for empty in ("", " ", None):
            root, canvas = draw("bar", unit="s", series=["x", "y"], items=[{"label": "a", "values": [18.4, None], "text": [empty, "timeout"]},
                                                                           {"label": "b", "values": [None, 0], "text": [empty, 0]}])
            self.assertEqual((strings(root)[2:], canvas.warnings), (["a", "18.4 s", "timeout", "b", "–", "0"], []))
            self.assertIn("5 s", strings(draw("bar", unit="s", items=[{"label": "a", "value": 5, "text": empty}])[0]))

    def test_null_as_the_target_of_a_box_is_a_missing_key(self):
        def arrows(*more):
            root, canvas = draw("layers", layers=[{"boxes": [{"label": name, **own} for name, own in zip("AB", more)]}, {"boxes": [{"label": "C"}, {"label": "D"}]}])
            self.assertEqual(canvas.warnings, [])
            return [e.get("d") for e in root.iter(f"{SVG}path")]
        self.assertEqual(len(arrows({}, {})), 4)
        self.assertEqual(arrows({"to": None}, {"to": None}), arrows({}, {}))
        self.assertEqual(arrows({"to": ["C"]}, {"to": None}), arrows({"to": ["C"]}, {}))
        self.assertEqual(arrows({"to": []}, {"to": []}), [])

    def test_the_number_0_is_a_text(self):
        cases = [
            ("flow", {"title": 0, "subtitle": 0, "note": 0, "steps": [{"label": "a", "detail": 0}, {"label": "b", "value": 0, "note": 0}]}, ["0", "0", "a", "0", "b", "0", "0", "0"]),
            ("kpi", {"items": [{"label": "Open bugs", "value": 12, "delta": 0, "note": "since May"}, {"label": "b", "value": 1, "note": 0}]},
             ["Open bugs", "12", "0", "since May", "b", "1", "0"]),
            ("bar", {"items": [{"label": "q", "value": 3, "text": 0}]}, ["q", "0"]),
            ("bar", {"panels": [{"title": 0, "subtitle": 0, "items": items(1)}]}, ["0", "0", "item 0", "1"]),
            ("layers", {"layers": [{"title": 0, "boxes": [{"label": "a", "note": 0}]}]}, ["0", "a", "0"]),
            ("donut", {"center_label": 0, "items": items(1)}, ["1", "0", "item 0", "1 · 100.0%"]),
            ("hero", {"title": 0, "kicker": 0, "tagline": 0, "subtitle": 0}, ["0"] * 4),
        ]
        for kind, spec, words in cases:
            root, canvas = draw(kind, **spec)
            self.assertEqual((strings(root), canvas.warnings), (words, []), kind)
        self.assertEqual(draw("flow", **cases[0][1])[0].find(f"{SVG}title").text, "0")
        self.assertEqual(draw("flow", **cases[0][1])[1].describe(), "0. a: 0; b: 0, 0")
        self.assertEqual(draw("kpi", **cases[1][1])[1].rows, [["Open bugs", "12", "0", "since May"], ["b", "1", "", "0"]])
        self.assertEqual(draw("bar", **cases[3][1])[1].rows, [["0, item 0", "1"]])
        self.assertEqual(draw("layers", **cases[4][1], title="t")[1].describe(320), "t. 0: a")
        # An empty text and null stay without a place of their own.
        for empty in ("", None):
            self.assertEqual(strings(draw("flow", title=empty, note=empty, steps=[{"label": "a", "note": empty, "detail": empty, "table": []}, {"label": "b"}])[0]), ["a", "b"])
            self.assertEqual(num(draw("kpi", note=empty, items=items(1, delta=empty, note=empty))[0], "height"), num(draw("kpi", items=items(1))[0], "height"))

    def test_highlight_names_series_when_there_are_some(self):
        spec = {"series": ["x", "y", "z"], "items": [{"label": "build", "values": [3, 4, 5]}]}
        self.assertEqual(self.bar_fills(highlight="y", **spec), [LIGHT["rest"], LIGHT["accent"], LIGHT["rest"]])
        self.assertEqual(self.bar_fills(highlight=["x", "z"], **spec), [LIGHT["accent"], LIGHT["rest"], LIGHT["series"][1]])

    def test_a_layer_without_a_title_can_be_marked(self):
        for keys, fill, border, dash in (({"highlight": True}, "tint", "accent", None), ({"outside": True}, "bg", "border", "7 5"),
                                         ({"highlight": True, "outside": True}, "tint", "accent", "7 5")):
            root, canvas = draw("layers", layers=[{**keys, "boxes": [{"label": "A"}]}, {"boxes": [{"label": "B"}]}])
            (frame,) = [r for r in root.iter(f"{SVG}rect") if r.get("rx") == "12" and r.get("stroke")]
            self.assertEqual((frame.get("fill"), frame.get("stroke"), frame.get("stroke-dasharray")), (LIGHT[fill], LIGHT[border], dash))
            box, other = [extent(r) for r in root.iter(f"{SVG}rect") if r.get("rx") == "10"]
            x0, y0, x1, y1 = extent(frame)
            self.assertEqual((round(box[0] - x0), round(box[1] - y0), round(x1 - box[2]), round(y1 - box[3])), (14, 14, 14, 14))
            self.assertGreater(other[1], y1)
            self.assertEqual(canvas.warnings, [])

    def layer_arrows(self, above, below, **titles):
        """(source, target, vertical pieces) of each arrow, read from the picture, and the canvas."""
        spec = [{"boxes": above, **titles.get("one", {})}, {"boxes": below, **titles.get("two", {})}]
        root, canvas = draw("layers", layers=spec)
        boxes = [extent(r) for r in root.iter(f"{SVG}rect") if r.get("rx") == "10"]
        out = []
        for path in root.iter(f"{SVG}path"):
            if path.get("fill") == "none":
                points = path_points(path.get("d"))
                ends = [[b["label"] for b, (x0, _, x1, _) in zip(row, places) if x0 <= x <= x1]
                        for row, places, x in ((above, boxes[:len(above)], points[0][0]), (below, boxes[len(above):], points[-1][0]))]
                self.assertEqual([len(e) for e in ends], [1, 1])
                out.append((*(e[0] for e in ends), [(a[0], a[1], b[1]) for a, b in zip(points, points[1:]) if a[0] == b[0]]))
        return out, canvas

    @staticmethod
    def too_close(arrows):
        return [(one[:2], two[:2]) for i, one in enumerate(arrows) for two in arrows[i + 1:] if one[0] != two[0] and one[1] != two[1]
                and any(abs(a - b) < 7.98 and min(a1, b1) > max(a0, b0) for a, a0, a1 in one[2] for b, b0, b1 in two[2])]

    def test_arrows_that_do_not_belong_together_stay_apart(self):
        arrows, _ = self.layer_arrows([{"label": "orders", "to": ["cache"]}, {"label": "stock", "to": ["database"]}, {"label": "mail"},
                                       {"label": "search"}], [{"label": "database"}, {"label": "cache"}, {"label": "queue"}])
        self.assertEqual([a[:2] for a in arrows], [("orders", "cache"), ("stock", "database")])
        self.assertEqual(self.too_close(arrows), [])
        # The arrow of stock turns away first, so that the other one can still come down at the nearest place of its box.
        self.assertEqual([[x for x, _, _ in a[2]] for a in arrows], [[89.75, 240.67], [243.25, 194.67]])
        self.assertEqual(arrows[0][2][1][1] - arrows[1][2][0][2], 14)
        rnd = random.Random(5)
        for many in (False, True):
            for left in range(1, 5):
                for right in range(1, 5):
                    for number in range(30):
                        above, below = ([{"label": f"{side}{i}", **({"span": 2} if rnd.random() < 0.1 else {})} for i in range(count)]
                                        for side, count in (("a", left), ("b", right)))
                        for box in above:
                            if rnd.random() < 0.85 or box is above[0]:
                                box["to"] = [f"b{k}" for k in rnd.sample(range(right), rnd.randint(1, right) if many else 1)]
                        titles = {key: {"title": "t"} for key in ("one", "two") if rnd.random() < 0.3}
                        if sum(b.get("span", 1) for b in above) > 5 or sum(b.get("span", 1) for b in below) > 5:
                            continue
                        arrows, canvas = self.layer_arrows(above, below, **titles)
                        with self.subTest(above=above, below=below, titles=titles):
                            self.assertEqual(sorted(a[:2] for a in arrows), sorted((b["label"], t) for b in above for t in b.get("to", [])))
                            self.assertEqual((self.too_close(arrows), canvas.warnings), ([], []))

    def test_arrows_without_room_are_named(self):
        def box(key, x0, x1, *to):
            return {"key": key, "x0": x0, "x1": x1, "to": list(to)}
        canvas = svg_canvas.Canvas("layers", {}, "light")
        # Both ends have room for one place only, and it lies below the start of the other arrow.
        routes = svg_canvas.arrow_routes(canvas, [box("a", 0, 40, "y"), box("b", 60, 100, "x")], [box("x", 4, 36), box("y", 64, 96)], False)
        self.assertEqual(routes, [(20.0, 0, 80), (80.0, 1, 20)])
        self.assertEqual(canvas.warnings, ["The arrows from 'b' to 'x' and from 'a' to 'y' run on top of each other. Change the order of the boxes."])

    def end_values(self, **spec):
        root, canvas = draw("line", **spec)
        ends = [(t.text, num(t, "y")) for t in root.iter(f"{SVG}text") if t.get("font-weight") == "600"]
        lines = [polygon_points(e)[-1][1] for e in root.iter(f"{SVG}polyline")]
        return ends, lines, canvas

    def test_close_end_values_move_apart_in_their_order(self):
        ends, lines, canvas = self.end_values(unit="%", min=95, max=100, x=["Jan", "Feb", "Mar"], series=[
            {"name": "API", "values": [96, 97, 99.1]}, {"name": "Web", "values": [95.5, 96, 98.9]}, {"name": "DB", "values": [97, 98, 99.9]}])
        self.assertEqual(([words for words, _ in ends], canvas.warnings), (["99.1%", "98.9%", "99.9%"], []))
        api, web, db = [y for _, y in ends]
        self.assertAlmostEqual(web - api, 21, delta=0.02)
        self.assertAlmostEqual(db, lines[2] + 7, delta=0.02)  # It has room and stays.
        self.assertAlmostEqual((api + web) / 2, (lines[0] + lines[1]) / 2 + 7, delta=0.02)

    def test_every_line_has_its_end_value_or_is_named(self):
        rnd, left_out = random.Random(11), 0
        for number in range(200):
            count = rnd.randint(1, 8)
            last = [round(rnd.choice((100, 101, 100 * rnd.random())), 2) for _ in range(count)]
            ends, lines, canvas = self.end_values(height=rnd.choice((200, 330)), x=["a", "b"],
                                                  series=[{"name": f"n{i}", "values": [0, v]} for i, v in enumerate(last)])
            words = [core.number_text(v) for v in last]
            with self.subTest(number=number, last=last):
                named = [i for i in range(count) if f"'n{i}'" in " ".join(canvas.warnings)]
                left_out += bool(named)
                self.assertEqual([w for w, _ in ends], [w for i, w in enumerate(words) if i not in named])
                shown = sorted((y, lines[i]) for (_, y), i in zip(ends, [i for i in range(count) if i not in named]))
                self.assertEqual([line for _, line in shown], sorted(line for _, line in shown))
                self.assertTrue(all(b[0] - a[0] >= 20.98 for a, b in zip(shown, shown[1:])))
        self.assertGreater(left_out, 5)
        _, _, canvas = self.end_values(height=200, x=["a", "b"], series=[{"name": f"n{i}", "values": [0, 9]} for i in range(7)])
        self.assertEqual(canvas.warnings, ["The right edge has no room for the last value of 'n5', 'n6'. Show fewer series, or add --table to give the values as text."])

    def test_the_accent_is_the_main_color_of_a_heatmap(self):
        spec = {"rows": ["r"], "columns": ["a", "b"], "matrix": [[1, 2]]}
        for theme in ("light", "dark", "neon"):
            t = core.THEMES[theme]
            fills = [e.get("fill") for e in draw("heatmap", theme, accent="red", **spec)[0].iter(f"{SVG}rect") if e.get("rx") == "4"]
            ramp = [svg_canvas.mix(t["series"][7], "#ffffff", 0.8), svg_canvas.mix(t["series"][7], "#000000", 0.4)]
            self.assertEqual(fills, ramp if theme == "light" else ramp[::-1])
        spec["matrix"] = [[-2, 2]]
        for accent, poles in ((None, (7, 0)), ("teal", (7, 2)), ("red", (0, 7)), ("orange", (0, 1))):
            root, canvas = draw("heatmap", **({"accent": accent} if accent else {}), **spec)
            self.assertEqual([e.get("fill") for e in root.iter(f"{SVG}rect") if e.get("rx") == "4"], [LIGHT["series"][i] for i in poles])
        root, canvas = draw("heatmap", accent="red", rows=["a"], columns=[str(i) for i in range(20)], matrix=[[1000 + i for i in range(20)]])
        self.assertIn("1,019", strings(root))  # The end of the color scale below the cells.

    def test_an_accent_without_effect_is_reported(self):
        start = "'accent' changes nothing in this picture: "
        cases = [("kpi", {"items": items(1, 2)}, "cards have no main color. Give the items a 'color'."),
                 ("layers", {"layers": [{"boxes": [{"label": "a"}]}]}, "only a highlighted box or layer has the main color. Give one of them \"highlight\": true."),
                 ("waterfall", {"items": [*items(5, -2), {"label": "end", "value": 3, "type": "total"}]}, "only an increase has the main color. Give the items a 'color'.")]
        for kind, spec, words in cases:
            self.assertEqual(draw(kind, accent="teal", **spec)[1].warnings, [start + words])
            self.assertEqual(draw(kind, "neon", accent="teal", **spec)[1].warnings, [])  # The frame has the color.
            self.assertEqual(draw(kind, **spec)[1].warnings, [])
        self.assertEqual(draw("layers", accent="teal", layers=[{"boxes": [{"label": "a", "highlight": True}]}])[1].warnings, [])

    def test_max_draws_a_track_behind_each_column(self):
        root, canvas = draw("bar", orientation="vertical", max=100, unit="%", items=items(25, 100, 0))
        self.assertEqual(canvas.warnings, [])
        tracks = [extent(e) for e in root.iter(f"{SVG}rect") if e.get("fill") == LIGHT["grid"]]
        columns = [extent(e) for e in root.iter(f"{SVG}rect") if e.get("data-from")]
        self.assertEqual(len(tracks), 3)
        for track, column, share in zip(tracks, columns, (0.25, 1)):
            self.assertEqual((track[0], track[2]), (column[0], column[2]))
            self.assertAlmostEqual(column[3], track[3], delta=0.02)
            self.assertAlmostEqual(column[3] - column[1], (track[3] - track[1]) * share, delta=0.02)
        self.assertEqual({num(t, "y") for t in root.iter(f"{SVG}text") if t.text in ("25%", "100%", "0%")}, {tracks[0][1] - 8})
        root, _ = draw("bar", orientation="vertical", max=100, items=items(50, -50))
        zero = marks(root)[0][0]
        self.assertEqual({extent(e)[3] for e in root.iter(f"{SVG}rect") if e.get("fill") == LIGHT["grid"]}, {zero})

    def test_columns_of_several_series(self):
        canvas = draw("bar", orientation="vertical", series=["x", "y"], items=[{"label": "a", "values": [3, 4]}, {"label": "b", "values": [1, 2]}])[1]
        self.assertEqual(canvas.warnings, ["Vertical bars show one value for each label, so the bars of several series are horizontal. Leave 'orientation' out."])

    def test_null_is_never_drawn_as_none(self):
        root, canvas = draw("bar", unit="s", series=["x", "y"], items=[{"label": "a", "values": [3, 4], "text": ["about 3 s", None]}])
        self.assertEqual((strings(root), canvas.rows), (["x", "y", "a", "about 3 s", "4 s"], [["a", "about 3 s", "4 s"]]))
        root, canvas = draw("flow", steps=[{"label": "a", "table": [["x", None], [None, 1234567.5], [None, "007"]]}, {"label": "b", "value": 0}])
        self.assertEqual((strings(root), canvas.warnings), (["a", "x", "1,234,567.5", "007", "b", "0"], []))
        for kind, spec in (("line", {"x": ["a", "b"]}), ("radar", {"axes": ["a", "b"], "max": 5})):
            spec[["x", "axes"][kind == "radar"]].append("c")
            root, canvas = draw(kind, series=[{"name": None, "values": [1, 2, 3]}, {"values": [2, 2, 2]}], **spec)
            self.assertEqual([t for t in strings(root) if "e" in t], ["Series 1", "Series 2"])
        draw("layers", layers=[{"boxes": [{"label": "a", "id": None, "to": ["b"]}]}, {"boxes": [{"label": "b", "id": None}]}])


# --- 3. Text -----------------------------------------------------------------------------------------------------
def one_number(kind, value):
    """A small picture of this type with the number in it."""
    return {
        "flow": {"steps": [{"label": "a", "value": value}, {"label": "b", "detail": "a detail that needs room"}]},
        "bar": {"items": items(value)}, "kpi": {"items": items(value)},
        "waterfall": {"items": [*items(value), {"label": "end", "value": value, "type": "total"}]},
        "heatmap": {"rows": ["r"], "columns": ["c"], "matrix": [[value]]},
        "donut": {"items": items(value)}, "sankey": {"links": [{"source": "a", "target": "b", "value": value}]},
        "line": {"x": ["a", "b"], "series": [{"values": [value, value]}]},
        "radar": {"axes": ["a", "b", "c"], "series": [{"values": [value] * 3}]},
    }[kind]


WORDS = ("API Web build cache parallel tests worldcitiespop.csv internationalization configuration-management PostgreSQL npm --everything "
         "안녕 플러그인 데이터베이스 연결 상태 확인 서버 켜기 측정값 요청지연중앙값 日本語の説明 数据库连接 😀 café Größe <b>&\"'").split()


class RandomSpecs:
    """Content that nobody chose: long and short words of several scripts, small and large numbers."""

    def __init__(self, seed):
        self.r = random.Random(seed)

    def text(self, low=1, high=4):
        return " ".join(self.r.choice(WORDS) for _ in range(self.r.randint(low, high)))

    def number(self):
        r, k = self.r, self.r.random()
        if k < 0.15:
            return r.choice([0, 1, 5, 100])
        if k < 0.5:
            return r.randint(0, 100)
        if k < 0.8:
            return round(r.uniform(0, 1000), r.randint(0, 4))
        return r.randint(0, 10 ** r.randint(3, 9)) if k < 0.95 else round(r.uniform(0, 1), 5)

    def signed(self):
        return self.number() * self.r.choice([1, 1, -1])

    def maybe(self, chance, **values):
        return values if self.r.random() < chance else {}

    def make(self, kind):
        r, text = self.r, self.text
        n = r.randint(1, 8)
        unit = {"unit": r.choice(["", "", "%", "ms", "s", "초", "rows", "MB/s"])}
        spec = {**self.maybe(0.9, title=text(1, 6)), **self.maybe(0.3, subtitle=text(1, 8)), **self.maybe(0.3, note=text(1, 10)),
                **self.maybe(0.2, accent=r.choice(["#ff0000", "#ffffff", "#000000", "teal", "purple"]))}
        if kind == "flow":
            spec["steps"] = [{"label": text(), **self.maybe(0.6, note=text(1, 8)), **self.maybe(0.5, value=r.choice([self.number(), text(1, 3)])),
                              **self.maybe(0.3, detail=text(1, 3)), **self.maybe(0.3, code=True),
                              **self.maybe(0.1, table=[[text(1, 2) for _ in range(3)] for _ in range(3)])} for _ in range(r.randint(2, 9))]
        elif kind == "layers":
            spec["layers"] = [{**self.maybe(0.3, title=text()), "boxes": [{"label": f"{text(1, 2)} {k}{i}", **self.maybe(0.6, note=text(1, 5))}
                                                                         for i in range(r.randint(1, 4))]} for k in range(r.randint(1, 4))]
            spec.update(self.maybe(0.3, arrows=False))
        elif kind == "bar" and r.random() < 0.4:
            count = r.randint(1, 4)
            spec.update(unit, series=[f"{text(1, 2)} {i}" for i in range(count)],
                        items=[{"label": text(), "values": [1, *(self.signed() if r.random() < 0.9 else None for _ in range(count - 1))]} for _ in range(n)])
        elif kind == "bar":
            spec.update(unit, items=[{"label": text(), "value": self.signed()} for _ in range(n)], orientation=r.choice(["horizontal", "vertical"]))
        elif kind == "line":
            count = r.choice([2, 5, 12, 40])
            spec.update(unit, x=[text(1, 2) if r.random() < 0.5 else f"2026-{i:02}" for i in range(count)],
                        series=[{"name": f"{text(1, 2)} {i}", "values": [self.signed() for _ in range(count)]} for i in range(r.randint(1, 5))])
        elif kind == "kpi":
            spec["items"] = [{"label": text(), "value": r.choice([self.number(), text(1, 2)]), **self.maybe(0.5, note=text()),
                              **self.maybe(0.4, delta=text(1, 1))} for _ in range(n)]
        elif kind == "timeline":
            count = r.choice([2, 5, 12, 30, 60])
            spec.update(steps=count, tracks=[{"label": text(), "active": sorted(r.sample(range(count), r.randint(0, count)))} for _ in range(n)])
            spec.update(self.maybe(0.5, labels=[text(1, 1) for _ in range(count)]))
        elif kind == "heatmap":
            count = r.randint(1, 24)
            spec.update(unit, rows=[text(1, 3) for _ in range(n)], columns=[text(1, 2) for _ in range(count)],
                        matrix=[[self.signed() for _ in range(count)] for _ in range(n)])
        elif kind == "waterfall":
            spec.update(unit, items=[{"label": text(), "value": self.number()}, *({"label": text(), "value": self.signed(), "type": "change"} for _ in range(n))])
        elif kind == "sankey":
            spec.update(unit, links=[{"source": "s" + text(1, 2), "target": "t" + text(1, 2), "value": self.number() + 0.5} for _ in range(n)])
        elif kind == "donut":
            spec.update(unit, items=[{"label": text(), "value": self.number() + 1} for _ in range(n)])
        elif kind == "radar":
            count = r.randint(3, 12)
            spec.update(axes=[text(1, 3) for _ in range(count)], series=[{"name": f"{text(1, 2)} {i}", "values": [self.number() + 1 for _ in range(count)]}
                                                                         for i in range(r.randint(1, 3))])
        else:
            spec.pop("subtitle", None)
            spec.update(title=text(1, 5), tagline=text(1, 12), pills=[text(1, 3) for _ in range(r.randint(0, 6))])
        return spec


def label_texts(kind, spec):
    """Texts that the picture has to show completely unless it says that it cut them."""
    out = [spec.get("title"), spec.get("subtitle"), spec.get("note"), spec.get("tagline")]
    for row in [*spec.get("items", []), *spec.get("steps", [] if kind == "flow" else [])] if kind != "timeline" else spec["tracks"]:
        out += [row.get("label"), row.get("note"), row.get("detail"), row.get("delta")]
    for layer in spec.get("layers", []):
        out += [layer.get("title"), *(box.get(key) for box in layer["boxes"] for key in ("label", "note"))]
    out += [link[key] for link in spec.get("links", []) for key in ("source", "target")]
    out += [*spec.get("axes", []), *(spec.get("rows", [])), *(spec.get("pills", []))]
    out += [name for key in ("labels", "x", "columns") for name in spec.get(key, [])]
    return [text for text in out if text]


class CompleteText(unittest.TestCase):
    def assert_shown(self, kind, value, words):
        root, canvas = draw(kind, **one_number(kind, value))
        self.assertIn(words, squeeze(canvas.describe()))
        self.assertIn(words, squeeze(root.find(f"{SVG}desc").text))
        self.assertIn(words, seen(root))
        self.assertFalse([w for w in canvas.warnings if "is cut" in w])

    def test_every_digit_of_a_number_is_shown(self):
        for value, words in NUMBERS.items():
            for kind in ("flow", "bar", "kpi", "waterfall", "heatmap", "donut", "sankey", "line", "radar"):
                if value < 0 and kind in ("donut", "sankey", "radar"):
                    continue  # These three refuse negative numbers, see Refusals.
                with self.subTest(kind=kind, value=value):
                    if value == 12345678901234567890 and kind in ("sankey", "line"):
                        # No room for 20 digits. An error is right, a shorter number is not.
                        with self.assertRaisesRegex(ValueError, "does not fit|too much room"):
                            draw(kind, **one_number(kind, value))
                    elif value == 12345678901234567890 and kind == "radar":
                        self.assertIn(words, draw(kind, **one_number(kind, value))[1].describe())
                    else:
                        self.assert_shown(kind, value, words)

    def test_numbers_in_series_in_tracks_and_in_vertical_bars(self):
        root, canvas = draw("bar", orientation="vertical", items=items(1234567.891, -160, 0.1))
        self.assertEqual(canvas.warnings, [])
        root2, canvas2 = draw("bar", series=["a", "b"], items=[{"label": "x", "values": [1234567.891, -160]}, {"label": "y", "values": [0.1, 1e-7]}])
        for words in ("1,234,567.891", "-160", "0.1"):
            for shown in (seen(root), canvas.describe(), seen(root2), canvas2.describe()):
                self.assertIn(words, shown)
        self.assertIn("0.0000001", seen(root2))

    def test_a_number_in_a_flow_stays_on_one_line(self):
        for value, words in {3173958: "3,173,958", 1e-7: "0.0000001"}.items():
            with self.subTest(value=value):
                root, canvas = draw("flow", steps=[{"label": "in", "value": value}, {"label": "out", "value": 10}])
                self.assertIn(words, strings(root))
                self.assertEqual(canvas.warnings, [])

    def test_large_whole_numbers_keep_their_last_digit(self):
        # A float would end in 992.
        for kind in ("bar", "kpi", "heatmap", "waterfall", "donut", "sankey", "radar"):
            with self.subTest(kind=kind):
                self.assert_shown(kind, 9007199254740993, "9,007,199,254,740,993")

    def test_small_numbers_are_not_rounded_to_zero(self):
        for kind in ("bar", "kpi", "heatmap"):
            for value, words in ((1e-12, "0.000000000001"), (0.12345678901234, "0.12345678901234")):
                with self.subTest(kind=kind, value=value):
                    self.assert_shown(kind, value, words)

    def test_numbers_as_details_have_separators_and_names_do_not(self):
        n, words = 1234567.5, "1,234,567.5"
        cases = (("flow", {"note": n, "steps": [{"label": "a", "detail": n, "note": n}, {"label": "b", "detail": "1234567.5"}]}, 3),
                 ("kpi", {"items": items(n, delta=n, note=n)}, 3), ("bar", {"items": items(1, text=n)}, 1),
                 ("bar", {"series": ["x", "y"], "items": [{"label": "a", "values": [1, 2], "text": [n, "1234567.5"]}]}, 1),
                 ("layers", {"layers": [{"boxes": [{"label": "a", "note": n}, {"label": "b", "note": [n, "1234567.5"]}]}]}, 2))
        for kind, spec, count in cases:
            root, canvas = draw(kind, **spec)
            self.assertEqual((strings(root).count(words), canvas.warnings), (count, []), kind)
            self.assertEqual(strings(root).count("1234567.5"), str(spec).count("'1234567.5'"), kind)
            self.assertEqual(str(canvas.rows).count(words), {"flow": 2}.get(kind, count), kind)  # The note below the picture is no row.
        root, _ = draw("line", title=2026, subtitle=2025, x=[2023, 2024], series=[{"name": 2022, "values": [1, 2]}])  # Years are names.
        self.assertLessEqual({"2026", "2025", "2023", "2024"}, set(strings(root)))

    def test_units_and_own_texts(self):
        root, canvas = draw("bar", unit="ms", items=[{"label": "a", "value": 1200}, {"label": "b", "value": 5, "text": "about 5 & more"}])
        self.assertIn("1,200 ms", strings(root))
        self.assertIn("about 5 & more", strings(root))
        self.assertIn("a: 1,200 ms; b: about 5 & more", canvas.describe())
        self.assertIn("88.9%", strings(draw("bar", unit="%", items=items(88.9))[0]))
        self.assertIn("+25 s", strings(draw("waterfall", unit="s", items=[*items(5, 25), {"label": "sum", "value": 30}])[0]))

    def test_the_limited_alt_text_ends_at_a_whole_entry(self):
        _, canvas = draw("bar", title="Many", items=[{"label": f"entry {i}", "value": i * 1000 + 111} for i in range(60)])
        short, whole = canvas.describe(320), canvas.describe()
        self.assertLessEqual(len(short), 323)
        self.assertTrue(short.endswith("; …"))
        self.assertTrue(whole.startswith(short[:-3] + "; "))
        self.assertIn("entry 59: 59,111", whole)
        spec = {"title": "Many", "x": [f"Week {i}" for i in range(23)], "series": [{"values": list(range(100, 123))}]}
        self.assertIn("Week 22: 122", draw("line", **spec)[1].describe(320))
        self.assertIn("Week 22: 122", draw("line", subtitle="How to read it, " * 6, **spec)[1].describe(320))  # The subtitle takes no number away.

    def assert_readable(self, root, background):
        """Every text has a contrast of 4.5:1 to the box below it or to the picture."""
        shapes = []
        for element in root.iter():
            if element.tag == f"{SVG}rect" and element.get("fill-opacity") is None:
                shapes.append((extent(element), element.get("fill")))
            elif element.tag == f"{SVG}text":
                x0, y0, x1, y1 = extent(element)
                x, y = (x0 + x1) / 2, (y0 + y1) / 2
                below = [fill for (a, b, c, d), fill in shapes if a <= x <= c and b <= y <= d]
                ground = below[-1] if below else background
                if contrast(element.get("fill"), ground) < 4.5:
                    self.fail(f"{element.text!r}: {element.get('fill')} on {ground}")

    def test_random_content_stays_inside_complete_and_readable(self):
        maker = RandomSpecs(20260601)
        for kind in chart.CHART_TYPES:
            drawn = 0
            for number in range(25):
                spec = maker.make(kind)
                with self.subTest(kind=kind, number=number):
                    try:
                        svg, width, height, canvas = chart.render(kind, spec, "light")
                    except ValueError as exc:  # Too much for one picture is refused with a hint, never drawn badly.
                        self.assertRegex(str(exc), r"does not fit|too much room|too long|too narrow|Say where the arrows go")
                        continue
                    drawn += 1
                    root = ET.fromstring(svg)
                    self.assertEqual(root.get("viewBox"), f"0 0 {width} {height}")
                    boxes = []
                    for element in root.iter():
                        box = extent(element)
                        if box:
                            self.assertGreaterEqual(min(box[:2]), -0.6, (element.tag, element.text))
                            self.assertLessEqual(box[2], width + 0.6, (element.tag, element.text))
                            self.assertLessEqual(box[3], height + 0.6, (element.tag, element.text))
                        if element.tag == f"{SVG}text":
                            boxes.append((box, element.text))
                    self.assert_readable(root, LIGHT["bg"])
                    told = squeeze(" ".join(canvas.warnings))
                    shown = seen(root)
                    for text in label_texts(kind, spec):
                        self.assertTrue(squeeze(text) in shown or squeeze(repr(text)) in told, f"{text!r} is cut and nobody is told")
                    if "overlap" not in told:
                        for i, (a, one) in enumerate(boxes):
                            for b, two in boxes[i + 1:]:
                                self.assertFalse(min(a[2], b[2]) - max(a[0], b[0]) > 1.5 and min(a[3], b[3]) - max(a[1], b[1]) > 1.5, (one, two))
                    dark = chart.render(kind, spec, "dark")[0]
                    self.assert_readable(ET.fromstring(dark), DARK["bg"])
                    if kind != "heatmap":
                        plain = [HEX.sub("#", s).replace(f"md-viz {kind} {theme}", "") for s, theme in ((svg, "light"), (dark, "dark"))]
                        self.assertEqual(plain[0], plain[1])
                        self.assertNotEqual(svg, dark)
            self.assertGreaterEqual(drawn, 18, kind)

    def test_overlapping_texts_are_reported(self):
        canvas = svg_canvas.Canvas("bar", {}, "light")
        canvas.text(20, 40, "first text")
        canvas.text(60, 44, "second text")
        canvas.finish(60)
        self.assertRegex(" ".join(canvas.warnings), "'first text' and 'second text' overlap")

    def test_a_cut_text_and_a_wide_picture_are_reported(self):
        _, canvas = draw("timeline", tracks=[{"label": "configuration management of every single plugin " * 3, "active": [0]}])
        self.assertRegex(" ".join(canvas.warnings), "is cut to .*Use a shorter text")
        _, canvas = draw("bar", width=1200, items=items(1))
        self.assertRegex(" ".join(canvas.warnings), "At width 1200 the smallest text is 6.0 px high on a phone")

    def test_a_cut_line_is_reported_in_small_places_too(self):
        long = "configuration management of every single plugin and every single host in the world " * 2
        for kind, spec in (("hero", {"title": "a", "pills": [long]}),
                           ("line", {"x": ["a", "b"], "series": [{"name": long, "values": [1, 2]}]}),
                           ("flow", {"steps": [{"label": "a", "table": [["x"], [long]]}, {"label": "b"}]})):
            with self.subTest(kind):
                self.assertRegex(" ".join(draw(kind, **spec)[1].warnings), "is cut to .*Use a shorter text")

    def test_missing_room_is_reported(self):
        _, canvas = draw("bar", orientation="vertical", items=[{"label": "a rather long name for one bar", "value": i + 1} for i in range(9)])
        self.assertEqual(canvas.warnings, ["The vertical bars have no room for all labels, so the bars are horizontal."])
        root, canvas = draw("heatmap", rows=["a"], columns=[str(i) for i in range(20)], matrix=[[1000 + i for i in range(20)]])
        self.assertNotIn("1,005", strings(root))
        self.assertRegex(" ".join(canvas.warnings), "too narrow for the numbers. Add --table")

    def test_text_may_not_leave_the_picture_on_any_side(self):
        for x, y, anchor in ((600, 40, "start"), (20, 40, "end"), (20, 5, "start"), (20, 200, "start")):
            canvas = svg_canvas.Canvas("bar", {}, "light")
            canvas.text(x, y, "a text with several words", anchor=anchor)
            with self.subTest(x=x, y=y), self.assertRaisesRegex(ValueError, "'a text with several words' does not fit into the picture"):
                canvas.finish(100)

    def test_theme_colors_are_readable(self):
        for name, theme in core.THEMES.items():
            for text in ("text", "muted"):
                for ground in ("bg", "panel", "tint"):
                    self.assertGreaterEqual(contrast(theme[text], theme[ground]), 4.5, (name, text, ground))
            for mark in ("accent", "rest", "good", "warn", "bad"):
                self.assertGreaterEqual(contrast(theme[mark], theme["bg"]), 3, (name, mark))
            self.assertEqual(len(set(theme["series"])), len(core.COLOR_NAMES))

    def test_heatmap_numbers_are_readable_at_every_percentage(self):
        for theme in core.THEMES:
            for bounds in ((0, 100), (-50, 50)):
                values = [*range(bounds[0], bounds[1] + 1), bounds[1]]
                rows = [values[i:i + 6] for i in range(0, 102, 6)]
                root, _ = draw("heatmap", theme, rows=list("abcdefghijklmnopq"), columns=list("abcdef"), matrix=rows, vmin=bounds[0], vmax=bounds[1])
                self.assertEqual([t for t in strings(root) if re.fullmatch(r"-?\d+", t)], [str(v) for row in rows for v in row])
                self.assert_readable(root, core.THEMES[theme]["bg"])

        for gray in range(256):
            color = f"#{gray:02x}{gray:02x}{gray:02x}"
            self.assertGreaterEqual(contrast(svg_canvas.ink_on(color), color), 4.5)

    def test_hex_colors_are_moved_until_they_can_be_seen(self):
        for theme, color in (("light", "#ffffee"), ("dark", "#101010"), ("neon", "#101010")):
            for kind in ("bar", "donut", "waterfall", "kpi", "hero"):
                spec = {"title": "x"} if kind == "hero" else {"items": items(2, 2, color=color, **({"delta": "-20%"} if kind == "kpi" else {}))}
                root, _ = draw(kind, theme, accent=color, **spec)
                self.assertNotIn(color, [e.get("fill") for e in root.iter()])
                self.assert_readable(root, core.THEMES[theme]["bg"])
            root, _ = draw("bar", theme, items=items(1, color=color))
            (fill,) = [e.get("fill") for e in root.iter() if e.get("data-from")]
            self.assertGreaterEqual(contrast(fill, core.THEMES[theme]["bg"]), 3)


# --- 4. Refusals -------------------------------------------------------------------------------------------------
class Refusals(FolderCase):
    def refuse(self, kind, spec, message):
        with self.subTest(kind=kind, spec=str(spec)[:90]):
            self.assert_refused(message, "--type", kind, "--spec", self.spec(spec), "--out", self.out)

    def test_two_names_of_the_same_key(self):
        row, both = {"label": "a", "values": [1, 2, 3]}, {"label": "a", "name": "b", "values": [1, 2, 3]}
        for kind, names in (("line", {"labels": ["a", "b", "c"]}), ("radar", {"axes": ["a", "b", "c"]})):
            self.refuse(kind, {**names, "series": [row, both]}, r"series\[1\] has 'label' and 'name', which mean the same")
        self.refuse("line", {"x": ["a", "b"], "labels": ["a", "b"], "series": [{"values": [1, 2]}]}, "line has 'labels' and 'x', which mean the same")

    def test_unknown_keys_at_every_level(self):
        rows = items(1)
        cases = [
            ("bar", {"items": rows, "tittle": "x"}, "'tittle' in bar", "title"),
            ("bar", {"items": [{"label": "a", "value": 1, "colour": "red"}]}, r"'colour' in items\[0\]", "color"),
            ("bar", {"panels": [{"items": rows, "untis": "s"}]}, r"'untis' in panels\[0\]", "unit"),
            ("bar", {"panels": [{"items": [{"label": "a", "value": 1, "txt": "b"}]}]}, r"'txt' in panels\[0\].items\[0\]", "text"),
            ("layers", {"layers": [{"boxes": [{"label": "a"}], "highligt": True}]}, r"'highligt' in layers\[0\]", "highlight"),
            ("layers", {"layers": [{"boxes": [{"label": "a", "notes": "b"}]}]}, r"'notes' in layers\[0\].boxes\[0\]", "note"),
            ("flow", {"steps": [{"label": "a"}, {"label": "b", "detial": "c"}]}, r"'detial' in steps\[1\]", "detail"),
            ("line", {"x": ["a", "b"], "series": [{"value": [1, 2]}]}, r"'value' in series\[0\]", "values"),
            ("radar", {"axes": ["a", "b", "c"], "series": [{"label": "n", "names": "n", "values": [1, 2, 3]}]}, r"'names' in series\[0\]", None),
            ("timeline", {"tracks": [{"label": "a", "activ": [1]}]}, r"'activ' in tracks\[0\]", "active"),
            ("sankey", {"links": [{"target": "b", "value": 1, "sorce": "c"}]}, r"'sorce' in links\[0\]", "source"),
            ("waterfall", {"items": rows, "Unit": "s"}, "'Unit' in waterfall", "unit"),
            ("heatmap", {"rows": ["a"], "columns": ["b"], "matrix": [[1]], "v_min": 0}, "'v_min' in heatmap", "vmin"),
            ("donut", {"items": rows, "centre_label": "x"}, "'centre_label' in donut", "center_label"),
            ("kpi", {"items": rows, "colums": 2}, "'colums' in kpi", "columns"),
            ("hero", {"title": "a", "tag_line": "b"}, "'tag_line' in hero", "tagline"),
        ]
        for kind, spec, place, hint in cases:
            self.refuse(kind, spec, f"Error: Unknown key {place}\\." + (f" Did you mean '{hint}'\\?" if hint else "") + ".*Known keys: ")

    def test_the_hint_knows_other_names_and_no_key_that_is_there(self):
        cases = [("flow", {"steps": [{"title": "a"}]}, "label"), ("flow", {"steps": [{"label": "a", "title": "b"}]}, None),
                 ("timeline", {"tracks": [{"name": "a"}]}, "label"), ("donut", {"items": [{"Text": "a", "value": 1}]}, "label"),
                 ("donut", {"title": "a", "total": 9, "items": items(9)}, None), ("donut", {"items": [{"label": "a", "count": 9}]}, "value"),
                 ("bar", {"items": [{"label": "a", "data": 9}]}, "value"), ("bar", {"items": [{"label": "a", "data": [9]}]}, "values"),
                 ("bar", {"items": items(1, y=9)}, None), ("line", {"series": [{"y": [1, 2]}]}, "values"), ("line", {"series": [{"value": 1, "values": [1]}]}, None),
                 ("flow", {"steps": [{"label": "a", "labels": "b"}]}, None), ("flow", {"steps": [{"label": "a", "value": "b", "values": ["c"]}]}, None),
                 ("bar", {"title": "a", "Title": "a", "items": items(1)}, None), ("bar", {"items": items(1), "item": 1}, None), ("bar", {"Title": "a", "items": items(1)}, "title"),
                 ("radar", {"series": [{"name": "a", "title": "a"}]}, None), ("radar", {"series": [{"label": "a", "names": "a"}]}, None),
                 ("radar", {"series": [{"title": "a"}]}, "label"), ("line", {"x": ["a"], "label": ["a"]}, None),
                 ("line", {"label": ["a"]}, "labels"), ("line", {"name": "a"}, "title"), ("timeline", {"names": ["a"]}, "labels"),
                 ("heatmap", {"col_names": ["a"]}, "columns"), ("heatmap", {"row_names": ["a"]}, "rows"), ("line", {"rows": ["a"]}, None)]
        for kind, spec, hint in cases:
            self.refuse(kind, spec, r"\AError: Unknown key '\w+' in [\w.\[\]]+\." + (f" Did you mean '{hint}'\\?" if hint else "") + " Known keys: ")

    def test_a_list_an_object_or_a_yes_where_a_text_belongs(self):
        rows = items(1)
        cases = [
            ("bar", {"items": rows, "note": ["one", "two"]}, r"note in bar must be a text, not \["),
            ("bar", {"items": rows, "title": {"a": 1}}, r"title in bar must be a text, not \{"),
            ("bar", {"items": rows, "subtitle": True}, "subtitle in bar must be a text, not true"),
            ("bar", {"items": [{"label": ["a"], "value": 1}]}, r"label in items\[0\] must be a text"),
            ("bar", {"items": [{"label": "a", "values": [1, 2], "text": ["x", ["y"]]}], "series": ["b", "c"]}, r"text\[1\] in items\[0\] must be a text"),
            ("bar", {"panels": [{"title": ["a"], "items": rows}]}, r"title in panels\[0\] must be a text"),
            ("flow", {"steps": [{"label": "a"}, {"label": "b", "detail": ["c"]}]}, r"detail in steps\[1\] must be a text"),
            ("layers", {"layers": [{"boxes": [{"label": "a", "note": ["b", ["c"]]}]}]}, r"note\[1\] in layers\[0\]\.boxes\[0\] must be a text"),
            ("line", {"x": ["a", None], "series": [{"values": [1, 2]}]}, r"x\[1\] in line must be a text, not null"),
            ("radar", {"axes": ["a", ["b"], "c"], "series": [{"values": [1, 2, 3]}]}, r"axes\[1\] in radar must be a text"),
            ("heatmap", {"rows": [["a"]], "columns": ["b"], "matrix": [[1]]}, r"rows\[0\] in heatmap must be a text"),
            ("timeline", {"labels": ["a", False], "tracks": [{"label": "a", "active": [0]}]}, r"labels\[1\] in timeline must be a text"),
            ("hero", {"title": "a", "pills": ["b", {"c": 1}]}, r"pills\[1\] in hero must be a text"),
        ]
        for kind, spec, message in cases:
            self.refuse(kind, spec, message)

    def test_keys_that_are_true_or_false(self):
        boxes = [{"label": "a"}]
        cases = [
            (lambda v: ("bar", {"show_title": v, "items": items(1)}), "show_title in bar"), (lambda v: ("hero", {"title": "a", "show_title": v}), "show_title in hero"),
            (lambda v: ("layers", {"arrows": v, "layers": [{"boxes": boxes}]}), "arrows in layers"),
            (lambda v: ("line", {"area": v, "x": ["a", "b"], "series": [{"values": [1, 2]}]}), "area in line"),
            (lambda v: ("flow", {"steps": [{"label": "a", "highlight": v}, {"label": "b"}]}), "highlight in steps[0]"),
            (lambda v: ("flow", {"steps": [{"label": "a"}, {"label": "b", "code": v}]}), "code in steps[1]"),
        ]
        cases += [(lambda v, k=key: ("layers", {"layers": [{"boxes": boxes, k: v}]}), f"{key} in layers[0]") for key in ("highlight", "outside")]
        cases += [(lambda v, k=key: ("layers", {"layers": [{"boxes": [{"label": "a", k: v}]}]}), f"{key} in layers[0].boxes[0]") for key in ("highlight", "outside", "code")]
        for make, place in cases:
            for value in ("false", "no", "", 0, 1, [], [True], {"a": 1}):
                self.refuse(*make(value), r"\AError: " + re.escape(f"{place} must be true or false, not {json.dumps(value)}") + r"\n\Z")
            for value in (True, None) if "hero" in place else (True, False, None):  # null is a missing key.
                kind, spec = make(value)
                self.assertEqual(draw(kind, **spec)[1].warnings, [])
        self.refuse("hero", {"title": "a", "show_title": False}, "always shows it")
        layers = [{"boxes": boxes}, {"boxes": [{"label": "b"}]}]
        for value, count in ((True, 1), (None, 1), (False, 0)):
            root, _ = draw("layers", arrows=value, layers=layers)
            self.assertEqual(len([e for e in root.iter(f"{SVG}path") if e.get("fill") == "none"]), count)
            root, _ = draw("line", area=value, x=["a", "b"], series=[{"values": [1, 2]}])
            self.assertEqual(len(list(root.iter(f"{SVG}polygon"))), count)
            self.assertEqual("t" in strings(draw("bar", title="t", show_title=value, items=items(1))[0]), bool(count))
        # In a bar chart highlight takes names.
        self.assertEqual(draw("bar", highlight=["item 0"], items=items(1, 2))[1].warnings, [])
        self.assertEqual(draw("bar", panels=[{"highlight": 7, "items": [{"label": 7, "value": 1}]}])[1].warnings, [])
        self.refuse("bar", {"highlight": [True], "items": items(1)}, r"highlight\[0\] in bar must be a text, not true")

    def test_numbers_that_cannot_be_a_text(self):
        for value, words in ((float("nan"), "NaN"), (float("inf"), "Infinity")):
            self.refuse("bar", {"items": [{"label": value, "value": 1}]}, rf"label in items\[0\] must be a text, not {words}")
            self.refuse("kpi", {"items": items(1, delta=value)}, rf"delta in items\[0\] must be a text, not {words}")
        self.refuse("bar", {"unit": 5, "items": items(3)}, "unit in bar must be a text, not 5")
        self.refuse("kpi", {"items": items(1, color=0)}, "Unknown color '0'")
        self.refuse("flow", {"steps": [{"label": "a", "table": 0}, {"label": "b"}]}, "table must be a list of rows")

    def test_a_number_as_a_name_and_a_list_where_it_is_allowed(self):
        root, _ = draw("bar", title=2026, items=[{"label": 1, "value": 2}, {"label": "b", "value": 3}])
        self.assertIn("2026", seen(root))
        root, _ = draw("layers", layers=[{"boxes": [{"label": "a", "note": ["first line", "second line"]}]}])
        self.assertIn("firstlinesecondline", seen(root))
        root, _ = draw("bar", series=["x", "y"], items=[{"label": "a", "values": [1, None], "text": ["one", None]}])
        self.assertIn("one", seen(root))

    def test_a_key_that_has_no_effect_is_not_ignored(self):
        panel = [{"items": items(1, 2)}]
        for kind, spec in (("bar", {"panels": panel, "unit": "ms"}), ("bar", {"panels": panel, "highlight": "no such label"}),
                           ("hero", {"title": "xsv", "subtitle": "a subtitle"})):
            with self.subTest(kind=kind, spec=spec):
                try:
                    root, canvas = draw(kind, **spec)
                except ValueError as exc:
                    self.assertRegex(str(exc), "unit|highlight|subtitle")
                    continue
                self.assertTrue(canvas.warnings or "subtitle" in seen(root) or "ms" in seen(root))

    def test_values_that_are_not_finite_numbers(self):
        for invalid in (None, True, False, float("nan"), float("inf"), "-Infinity", "1e999", "12 ms", "1,234", "", [1], {"a": 1}):
            cases = {
                "bar": {"items": items(1, invalid)},
                "waterfall": {"items": items(1, invalid)}, "donut": {"items": items(1, invalid)},
                "line": {"x": ["a", "b"], "series": [{"values": [1, invalid]}]},
                "radar": {"axes": ["a", "b", "c"], "series": [{"values": [1, invalid, 2]}]},
                "sankey": {"links": [{"source": "a", "target": "b", "value": invalid}]},
                "heatmap": {"rows": ["a"], "columns": ["b"], "matrix": [[invalid]]},
            }
            if invalid is None:  # A gap, as in test_a_line_has_a_gap_where_nothing_was_measured.
                del cases["line"], cases["heatmap"]
            for kind, spec in cases.items():
                self.refuse(kind, spec, r"must be a finite number, not (?!None)|\[\d\] in \w+ needs 'value'")
        names = ["a", "b", "c"]
        self.refuse("radar", {"axes": names, "series": [{"values": [1, 2, None]}]}, r"\AError: series\[0\]\.values\[2\] must be a finite number, not null\n")
        self.refuse("bar", {"items": items(1, None)}, r"\AError: items\[1\]\.value must be a finite number, not null\n")
        self.refuse("line", {"x": names, "series": [{"values": [1, 2, "x"]}]}, r"\AError: series\[0\]\.values\[2\] must be a finite number, not 'x'\n")
        self.refuse("heatmap", {"rows": ["a", "b"], "columns": names, "matrix": [[1, 2, 3], [4, 5, "x"]]}, r"\AError: matrix\[1\]\[2\] must be a finite number, not 'x'\n")
        self.refuse("line", {"x": ["a", "b"], "series": [{"values": [1, 2]}, {"values": [None, None]}]}, r"\AError: series\[1\]\.values needs at least one number\n")
        self.refuse("heatmap", {"rows": ["a"], "columns": ["b", "c"], "matrix": [[None, None]]}, r"\AError: matrix needs at least one number\n")
        for invalid in (True, float("nan"), "big"):
            self.refuse("bar", {"series": ["a"], "items": [{"label": "x", "values": [invalid]}]}, "must be a finite number")
            self.refuse("bar", {"max": invalid, "items": items(1)}, "max must be a finite number")
            self.refuse("line", {"min": invalid, "x": ["a", "b"], "series": [{"values": [1, 2]}]}, "min must be a finite number")
        for invalid in (True, float("nan"), float("-inf")):
            self.refuse("kpi", {"items": items(invalid)}, "must be a finite number")

    def test_flow_and_kpi_values_that_are_neither_a_number_nor_a_text(self):
        for invalid in (True, float("nan"), float("inf"), [1, 2], {"a": 1}):
            for kind in ("flow", "kpi"):
                with self.subTest(kind=kind, value=invalid):
                    spec = self.spec(one_number(kind, invalid))
                    self.assert_refused("must be a finite number|must be a number or", "--type", kind, "--spec", spec, "--out", self.out)

    def test_wrong_counts(self):
        for values in ([1, 2], [1, 2, 3, 4], "123", 5):
            self.refuse("line", {"x": ["a", "b", "c"], "series": [{"values": values}]}, r"series\[0\]\.values needs 3 numbers")
            self.refuse("radar", {"axes": ["a", "b", "c"], "series": [{"values": values}]}, r"series\[0\]\.values needs 3 numbers")
            self.refuse("bar", {"series": ["a", "b", "c"], "items": [{"label": "x", "values": values}]}, r"items\[0\] needs 'values' with 3 numbers")
        for matrix in ([[80, 90, 1000], [60]], [[80], [60]], [[1, 2]], ["12", "34"], [[1, 2], [3, 4], [5, 6]]):
            self.refuse("heatmap", {"rows": ["a", "b"], "columns": ["c", "d"], "matrix": matrix}, "matrix needs 2 rows with 2 numbers each")
        self.refuse("bar", {"series": ["a", "b"], "items": [{"label": "x", "values": [1, 2], "text": ["one"]}]}, "text needs one text for each value")
        self.refuse("timeline", {"steps": 3, "labels": ["a", "b"], "tracks": [{"label": "a", "active": []}]}, "labels needs 3 names")
        self.refuse("timeline", {"steps": 3, "labels": ["a", "b", "c", "d"], "tracks": [{"label": "a", "active": []}]}, "labels needs 3 names")
        for wide in (100, 5000, 640.5):
            self.refuse("bar", {"width": wide, "items": items(1)}, "width must be a whole number from 320 to 2000")
        self.refuse("layers", {"layers": [{"boxes": [{"label": "a"}]}, {"boxes": [{"label": "a"}]}]}, "Two boxes are called 'a'")
        for active in ([3], [-1], [True], [1.0], "0", ["0"]):
            self.refuse("timeline", {"steps": 3, "tracks": [{"label": "a", "active": active}]}, r"tracks\[0\]\.active must list step numbers from 0 to 2")
        self.refuse("flow", {"steps": [{"label": "a"}]}, "flow needs 2 to 9 steps")
        self.refuse("flow", {"steps": [{"label": "a"}] * 10}, "flow needs 2 to 9 steps")
        self.refuse("flow", {"steps": [{"label": "a", "table": [["x", "y"], ["1"]]}, {"label": "b"}]}, "rows of the same length")
        self.refuse("line", {"x": ["a"], "series": [{"values": [1]}]}, "line needs at least two entries in 'x'")
        self.refuse("line", {"labels": ["a"], "series": [{"values": [1]}]}, "line needs at least two entries in 'labels'")
        self.refuse("radar", {"axes": ["a", "b"], "series": [{"values": [1, 2]}]}, "3 to 12 axes")
        self.refuse("waterfall", {"items": items(1)}, "at least two items")
        for kind, key in (("bar", "items"), ("flow", "steps"), ("layers", "layers"), ("sankey", "links"), ("timeline", "tracks"), ("line", "labels")):
            for empty in ({}, {key: []}, {key: "text"}):
                self.refuse(kind, empty, f"needs a non-empty list '{key}'")
        self.refuse("line", {"x": []}, "line needs a non-empty list 'x'")
        self.refuse("hero", {"tagline": "a"}, "hero needs a 'title'")
        self.refuse("bar", {"items": [{"value": 1}]}, r"items\[0\] in bar needs 'label'")
        self.refuse("bar", {"items": items(1), "panels": [{"items": items(1)}]}, "either 'items' or 'panels'")
        self.refuse("bar", {"items": items(1), "orientation": "sideways"}, "'vertical' or 'horizontal'")
        self.refuse("bar", {"items": items(1), "highlight": "item 9"}, "highlight names 'item 9', which is not a label")
        self.refuse("bar", [1, 2], "bar must be a JSON object")
        self.refuse("bar", "{", r"\AError: .*spec\.json is not valid JSON\. Expecting property name enclosed in double quotes: line 1, column 2\n\Z")

    def test_two_items_of_a_waterfall_need_a_type(self):
        two = [{"label": "Before", "value": 540}, {"label": "After", "value": 215}]
        self.refuse("waterfall", {"items": two}, r'\AError: The last item is 215, but the item before it is 540\. Add "type": "change" if it is another step\. '
                    r'If it is the total, correct a number and add "type": "total"\. To compare two values, use the type bar\.\n\Z')
        root, canvas = draw("waterfall", items=[two[0], {**two[1], "type": "change"}])
        self.assertEqual((canvas.warnings, canvas.rows), ([], [["Before", "540"], ["After", "+215"]]))
        root, canvas = draw("waterfall", items=[two[0], {**two[1], "value": 540}])
        self.assertEqual(canvas.rows, [["Before", "540"], ["After", "540"]])
        self.assertRegex(" ".join(canvas.warnings), r"\A'After' is drawn as the total")

    def test_a_last_item_that_is_not_the_sum_needs_a_type_whatever_its_sign_is(self):
        ask = r'Add "type": "change" if it is another step\. If it is the total, correct a number and add "type": "total"\.'
        for values, before, shown in (((-20, 30), r"item before it is -20", "+30"), ((540, -215), "item before it is 540", "\u2212215"),
                                      ((10, -30, 20), "changes add up to -20", "+20"), ((540, -210, 25), "changes add up to 330", "+25"),
                                      ((100, 5, 0), "changes add up to 105", "+0"), ((5, -5, 3), "changes add up to 0", "+3")):
            rows = items(*values)
            compare = r" To compare two values, use the type bar\." if len(values) == 2 else ""
            self.refuse("waterfall", {"items": rows}, rf"\AError: The last item is {values[-1]}, but the {before}\. {ask}{compare}\n\Z")
            rows[-1]["type"] = "change"
            _, canvas = draw("waterfall", items=rows)
            self.assertEqual((canvas.warnings, canvas.rows[-1][1]), ([], shown))
        for values in ((-20, -20), (-20, 30, 10), (5, -5, 0)):  # The sum itself is still taken as the total, and said.
            _, canvas = draw("waterfall", items=items(*values))
            self.assertEqual(canvas.rows[-1][1], str(values[-1]))
            self.assertRegex(" ".join(canvas.warnings), r"\A'item \d' is drawn as the total, because it equals the sum\.")

    def test_keys_that_work_only_with_or_without_series(self):
        rows = [{"label": "build", "values": [3, 4]}, {"label": "test", "values": [1, 2]}]
        several = {"series": ["x", "y"], "items": rows}
        for spec in ({**several, "highlight": "build"}, {**several, "highlight": ["x", "build"]}, {"panels": [{**several, "highlight": "build"}]}):
            self.refuse("bar", spec, r"\AError: highlight names 'build', which is not a series\. With 'series' it takes their names: x, y\n\Z")
        self.refuse("bar", {**several, "items": [{**rows[0], "color": "red"}]},
                    r"\AError: items\[0\]\.color works only without 'series'\. Mark a whole series with 'highlight'\n\Z")
        self.refuse("bar", {**several, "items": [rows[0], {**rows[1], "value": 5}]}, r"\AError: items\[1\]\.value works only without 'series'\. Use 'values'\n\Z")
        self.refuse("bar", {"items": [{"label": "a", "value": 1, "values": [1]}]}, r"\AError: items\[0\]\.values works only with 'series'\. Use 'value'\n\Z")

    def test_lists_and_objects_that_were_drawn_with_their_brackets(self):
        rows = [{"label": "build", "values": [3, 4]}]
        for spec, place in (({"series": [{"name": "x"}, {"name": "y"}], "items": rows}, "bar"),
                            ({"panels": [{"series": [{"name": "x"}, {"name": "y"}], "items": rows}]}, r"panels\[0\]")):
            self.refuse("bar", spec, r"\AError: series\[0\] in " + place + r""" must be a text, not \{"name": "x"\}\n\Z""")
        self.refuse("bar", {"series": ["x", None], "items": rows}, r"series\[1\] in bar must be a text, not null")
        self.refuse("layers", {"layers": [{"boxes": [{"label": ["Post", "greSQL"]}]}]},
                    r"""\AError: label in layers\[0\]\.boxes\[0\] must be a text, not \["Post", "greSQL"\]\n\Z""")
        for cell, words in ((["a"], r'\["a"\]'), ({"a": 1}, r'\{"a": 1\}'), (True, "true")):
            self.refuse("flow", {"steps": [{"label": "a", "table": [["x", "y"], ["1", cell]]}, {"label": "b"}]},
                        r"\AError: table\[1\]\[1\] must be a text, a number or null, not " + words + r"\n\Z")
        self.refuse("timeline", {"steps": 3, "labels": "abc", "tracks": [{"label": "a", "active": [0]}]}, "timeline needs a non-empty list 'labels'")

    def test_wrong_sums(self):
        wrong = [{"label": "a", "value": 540}, {"label": "b", "value": -210}]
        self.refuse("waterfall", {"items": [*wrong, {"label": "sum", "value": 215, "type": "total"}]}, "The total 'sum' is 215, but the items before it add up to 330")
        self.refuse("waterfall", {"items": [*wrong, {"label": "sum", "value": 215}]}, 'The last item is 215, but the changes add up to 330.*"type": "change"')
        self.refuse("waterfall", {"items": [*wrong, {"label": "m", "value": 5, "type": "total"}, {"label": "n", "value": 5, "type": "change"}]}, "The total 'm' is 5")
        self.refuse("waterfall", {"items": [*wrong, {"label": "sum", "value": 330, "type": "sum"}]}, r"items\[2\].type is 'sum'. Use \"total\"")
        for last in ({"value": 330}, {"value": 330, "type": "total"}, {"value": 215, "type": "change"}):
            draw("waterfall", items=[*wrong, {"label": "end", **last}])
        rounded = [{"label": str(v), "value": v} for v in (33.3, 33.3, 33.3)]
        draw("waterfall", items=[*rounded, {"label": "sum", "value": 100.0, "type": "total"}])  # Rounded parts may miss the sum a little.
        self.refuse("waterfall", {"items": [*rounded, {"label": "sum", "value": 100.3, "type": "total"}]}, "The total 'sum' is 100.3, but .* add up to 99.9")

    def test_a_total_is_right_when_every_digit_that_it_shows_is_right(self):
        def chain(values, total, **last):
            return draw("waterfall", items=[*items(*values), {"label": "end", "value": total, **last}])[1]
        for values, right, wrong in (((540, 33.333333333333336), (573.33, 573.3, 573), (573.34, 573.4, 574)), ((12.5, 3.25), (15.8, 15.7, 16), (15.6, 15.9, 15, 15.77)),
                                     ((5.2, 6.4), (12,), (11, 11.4)), ((1000, 200.4), (1200, 1200.0), (1201, 1000)),
                                     ((0.25, 0.25), (), (0, 1, 0.6, 2)), ((0.8, -0.2), (), (1, 0, 0.8)), ((540, -210), (), (331, 329, 330.5))):
            for total in right:
                with self.subTest(values=values, total=total):
                    canvas = chain(values, total, type="total")
                    self.assertEqual((canvas.rows[-1], canvas.warnings), (["end", core.number_text(total)], []))
                    # Without a type it may as well be one more step.
                    with self.assertRaisesRegex(ValueError, 'The last item is .* another step. If it is the total, add "type": "total"'):
                        chain(values, total)
            for total in wrong:
                with self.subTest(values=values, wrong=total):
                    with self.assertRaisesRegex(ValueError, "The total 'end' is "):
                        chain(values, total, type="total")
                    with self.assertRaisesRegex(ValueError, "The last item is .* If it is the total, correct a number and add "):
                        chain(values, total)
        for values, total in (((12.5, 3.25), 15.75), ((0.25, 0.25), 0.5), ((540, -210), 330.0)):
            for last in ({"type": "total"}, {}):
                self.assertEqual((chain(values, total, **last).rows[-1], len(chain(values, total, **last).warnings)), (["end", core.number_text(total)], 0 if last else 1))

    def test_a_rounded_total_in_between_does_not_change_the_next_sum(self):
        def year(half, end):
            return draw("waterfall", items=[*items(100, 20.4), {"label": "half", "value": half, "type": "total"}, *items(20.4), {"label": "end", "value": end, "type": "total"}])[1]
        for half, end in ((120, 141), (120, 140.8), (120.4, 140.8), (120, 140)):  # From 120 on the picture shows 140.4.
            with self.subTest(half=half, end=end):
                self.assertEqual((year(half, end).rows[-1], year(half, end).warnings), (["end", core.number_text(end)], []))
        for half, end in ((120, 142), (120.4, 140), (121, 141)):
            with self.subTest(half=half, wrong=end), self.assertRaisesRegex(ValueError, "The total '(end|half)' is "):
                year(half, end)

    def test_a_calculated_total_may_have_a_rounding_error(self):
        chance = random.Random(8)
        cases = [[540.0, 100 / 3], [412.0, -250 / 7, -90 / 7], [0.1] * 10, [1e17 / 3, 1e16 / 7], [1e-5 / 3, 1e-6 / 7], [2e6 / 3, -2e6 / 3 + 1e-3]]
        cases += [[float(chance.randint(50, 900)), *(chance.randint(-90, 90) / chance.choice((3, 6, 7, 9)) for _ in range(chance.randint(2, 5)))]
                  for _ in range(300)]
        for values in cases:
            for last in ({"type": "total"}, {}):
                rows = [*items(*values), {"label": "end", "value": sum(values), **last}]
                with self.subTest(values=values, last=last):
                    _, canvas = draw("waterfall", items=rows)
                    self.assertEqual(canvas.rows[-1], ["end", core.number_text(sum(values))])
                    self.assertEqual(len([w for w in canvas.warnings if "drawn as the total" in w]), 0 if last else 1)
            rows[-1] = {"label": "end", "value": sum(values) + max(map(abs, values)) * 1.2345678e-6, "type": "total"}
            with self.subTest(wrong=values), self.assertRaisesRegex(ValueError, "The total 'end' is .*, but the items before it add up to "):
                draw("waterfall", items=rows)
        excel = [540.0, 33.3333333333333, 573.333333333333]  # 15 digits, as a spreadsheet writes them.
        draw("waterfall", items=[*items(*excel[:2]), {"label": "end", "value": excel[2], "type": "total"}])
        for values, wrong in (((10 ** 12, 10 ** 11), 11 * 10 ** 11 + 5), ((12345678901.23, 1.1), 12345678907.33), ((123456789012345, 1), 123456789012347)):
            with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, "The total 'end' is "):  # Nobody calculated these.
                draw("waterfall", items=[*items(*values), {"label": "end", "value": wrong, "type": "total"}])

    def test_a_wrong_last_sum_is_noticed_when_it_is_negative_or_small(self):
        for values in ((-100, -50, -140), (540, -300, 100)):
            self.refuse("waterfall", {"items": items(*values)}, "The last item is")

    def test_values_outside_the_scale(self):
        self.refuse("bar", {"max": 100, "items": items(120)}, "max 100 is smaller than the value 120")
        self.refuse("bar", {"max": 0, "items": items(0)}, "max 0 is smaller")
        self.refuse("line", {"max": 5, "x": ["a", "b"], "series": [{"values": [1, 6]}]}, "min and max must include all values")
        self.refuse("line", {"min": 2, "x": ["a", "b"], "series": [{"values": [1, 6]}]}, "min and max must include all values")
        self.refuse("radar", {"max": 5, "axes": ["a", "b", "c"], "series": [{"values": [1, 2, 6]}]}, "between zero and a positive max")
        self.refuse("radar", {"max": 0, "axes": ["a", "b", "c"], "series": [{"values": [0, 0, 0]}]}, "between zero and a positive max")
        self.refuse("radar", {"axes": ["a", "b", "c"], "series": [{"values": [1, -2, 6]}]}, "between zero and a positive max")
        self.refuse("heatmap", {"vmin": 5, "vmax": 1, "rows": ["a"], "columns": ["b"], "matrix": [[3]]}, "vmax must not be smaller than vmin")
        for values in ((100, -30), (0, 0), (-1,)):
            self.refuse("donut", {"items": items(*values)}, "donut needs values of zero or more with a positive sum")
        for value in (0, -5):
            self.refuse("sankey", {"links": [{"source": "a", "target": "b", "value": value}]}, "sankey values must be larger than zero")
        self.refuse("bar", {"items": items(1e308, -1e308)}, "axis range must be a finite number")

    def test_colors(self):
        self.refuse("donut", {"items": items(*range(1, 10))}, "More than 8 colors cannot be told apart")
        self.refuse("donut", {"accent": "#123456", "items": items(*range(1, 10))}, "More than 8 colors cannot be told apart")
        self.refuse("line", {"x": ["a", "b"], "series": [{"values": [i, i]} for i in range(9)]}, "More than 8 colors")
        self.refuse("sankey", {"links": [{"source": str(i), "target": "t", "value": 1} for i in range(9)]}, "at most 8 sources")
        eight = [{"label": name, "value": 1, "color": name} for name in core.COLOR_NAMES]
        self.refuse("donut", {"items": [*items(1), *eight]}, "More than 8 colors cannot be told apart")
        for color in ("gray", "#fff", "0969da", "url(#a)", "#0969da\" onload=\"x"):
            self.refuse("bar", {"items": items(1), "accent": color}, "Unknown color .*Use a name")
            self.refuse("bar", {"items": items(1, color=color)}, "Unknown color .*Use a name")

    def test_arrows_that_go_nowhere(self):
        def layers(target, last=None):
            return {"layers": [{"boxes": [{"label": "a", "to": [target]}]}, {"boxes": [{"label": "b"}]}, {"boxes": [{"label": "c", **(last or {})}]}]}
        self.refuse("layers", layers("nobody"), "'a' points to 'nobody', which is not a box")
        self.refuse("layers", layers("c"), "'a' points to 'c', which is not in the next layer")
        self.refuse("layers", layers("b", {"to": ["a"]}), "'c' points to 'a', which is not in the next layer")
        self.refuse("layers", {"layers": [{"boxes": [{"label": "a"}, {"label": "a"}]}]}, "Two boxes are called 'a'. Give one of them an 'id'")
        draw("layers", layers=[{"boxes": [{"label": "a"}, {"label": "a", "id": "a2"}]}])
        self.refuse("sankey", {"links": [{"source": "a", "target": "b", "value": 1}, {"source": "b", "target": "c", "value": 1}]}, "'b' is a source and a target")

    def test_control_characters(self):
        for char, name in (("\x00", "U+0000"), ("\x1b", "U+001B"), ("\x7f", "U+007F"), ("\ufffe", "U+FFFE"), ("\ud800", "U+D800")):
            for kind, spec in (("bar", {"items": [{"label": f"a{char}b", "value": 1}]}), ("bar", {"title": f"a{char}", "items": items(1)}),
                               ("hero", {"title": "a", "pills": [char]}), ("flow", {"steps": [{"label": "a"}, {"label": "b", "note": char}]})):
                self.refuse(kind, spec, f"control character {re.escape(name)}")
        self.assert_refused("control character U\\+0001", "--type", "bar", "--spec", self.spec({"items": items(1)}), "--out", self.out, "--alt", "a\x01b")

    def test_a_text_without_room_is_refused_and_not_cut_off(self):
        self.refuse("bar", {"items": [{"label": "a", "value": 1, "text": "a very long text instead of the number " * 3}]}, "too long for a bar chart")
        self.refuse("layers", {"layers": [{"boxes": [{"label": str(i)} for i in range(6)]}]}, "too many boxes")

    def test_outputs(self):
        spec = self.spec({"items": items(1)})
        for name in ("picture.png", "picture", "picture.svg.txt"):
            self.assert_refused(r"The output must end with \.svg", "--type", "bar", "--spec", spec, "--out", self.root / name)
        folder = self.root / "folder.svg"
        folder.mkdir()
        self.assert_refused("The output is a folder", "--type", "bar", "--spec", spec, "--out", folder)
        drawing = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><title>a</title></svg>'
        for name, theme in (("own.svg", "dark"), ("own.svg", "neon"), ("other-dark.svg", "pair")):
            source = self.spec(drawing, name)
            self.assert_refused("The output cannot replace the input", "--type", "svg", "--spec", source, "--theme", theme,
                                "--out", self.root / name.replace("-dark", ""))
        source = self.spec({"items": items(1)}, "numbers.svg")
        self.assert_refused("The output cannot replace the input", "--type", "bar", "--spec", source, "--out", source)

    def test_the_dark_picture_of_somebody_else_is_kept(self):
        spec = self.spec({"items": items(1)})
        self.out.parent.mkdir()
        dark = self.out.with_name("picture-dark.svg")
        dark.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")
        args = ("--type", "bar", "--spec", spec, "--out", self.out)
        self.assert_refused("picture-dark.svg exists and was not made by md-viz", *args)
        self.assertEqual(run_main(*args, "--theme", "light")[0], 0)
        dark.unlink()
        self.assertEqual(run_main(*args)[0], 0)
        self.assertEqual(run_main(*args)[0], 0)  # Its own dark picture may be replaced.

    def test_unsafe_links(self):
        spec = self.spec({"items": items(1)})
        for link in ("javascript:alert(1)", "JavaScript:x", "data:text/html,x", "vbscript:x", "file:///etc/passwd", "https://example.com/a b",
                     'https://example.com/"x', "java\nscript:x", "<b>"):
            for theme in ("pair", "neon"):
                self.assert_refused("Unsafe link", "--type", "bar", "--spec", spec, "--out", self.out, "--theme", theme, "--link", link)

    def test_options_that_need_each_other(self):
        spec = self.spec({"items": items(1)})
        for extra in (("--slot", "a"), ("--no-append",)):
            self.assert_refused("--slot and --no-append require --readme", "--type", "bar", "--spec", spec, "--out", self.out, *extra)
        self.assert_refused("invalid choice", "--type", "pie", "--spec", spec, "--out", self.out)
        for kind in ("bar", "svg"):
            self.assert_refused(r"\AError: \S+missing\.json cannot be read: No such file or directory\n\Z",
                                "--type", kind, "--spec", self.root / "missing.json", "--out", self.out)


# --- 5. Command line ---------------------------------------------------------------------------------------------
class CommandLine(FolderCase):
    BAR = {"title": "Two values", "items": [{"label": "a", "value": 1}, {"label": "b | c", "value": -2.5}]}

    def args(self, *more, spec=None, kind="bar"):
        return ("--type", kind, "--spec", self.spec(spec or self.BAR), "--out", self.out, *more)

    def test_a_source_that_is_not_utf_8(self):
        source = self.root / "source.svg"
        for kind, text in (("bar", '{"items": [{"label": "빌드", "value": 1}]}'),
                           ("svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 90"><title>그림</title></svg>')):
            for encoding in ("cp949", "utf-16", "utf-16-le"):
                with self.subTest(kind=kind, encoding=encoding):
                    source.write_bytes(text.encode(encoding))
                    self.assert_refused(rf"\AError: {re.escape(str(source))} is not UTF-8\. Save it as UTF-8\.\n\Z", "--type", kind, "--spec", source, "--out", self.out)

    def test_the_report_has_the_names_of_the_disk(self):
        spec = self.spec({"items": [{"label": "a", "value": 1}]})
        for name in ("Bar.svg", "BAR.svg"):  # On Windows and macOS the second run replaces the files of the first one.
            code, out, err = run_main("--type", "bar", "--spec", spec, "--out", self.root / "docs" / name, "--json")
            self.assertEqual((code, err), (0, ""))
            names = [path.name for path in (self.root / "docs").iterdir()]
            for file in json.loads(out)["files"]:
                self.assertIn(Path(file).name, names)

    def test_a_real_command_line(self):
        code, out, err = run_command(*self.args(), cwd=self.root)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, '<picture>\n  <source media="(prefers-color-scheme: dark)" srcset="docs/picture-dark.svg">\n'
                              '  <img src="docs/picture.svg" width="640" alt="Two values. a: 1; b | c: -2.5">\n</picture>\n')
        self.assertEqual(sorted(p.name for p in self.out.parent.iterdir()), ["picture-dark.svg", "picture.svg"])
        before = self.tree()
        code, out, err = run_command("--type", "bar", "--spec", self.spec({"items": [{"label": "a", "valeu": 1}]}), "--out", self.out, cwd=self.root)
        self.assertEqual((code, out), (1, ""))
        self.assertRegex(err, r"\AError: Unknown key 'valeu' in items\[0\]\. Did you mean 'value'\?[^\n]*\n\Z")
        self.assertEqual({k: v for k, v in self.tree().items() if k != "spec.json"}, {k: v for k, v in before.items() if k != "spec.json"})

    def test_themes(self):
        for theme, names in (("pair", {"picture.svg", "picture-dark.svg"}), ("light", {"picture.svg"}), ("dark", {"picture.svg"}), ("neon", {"picture.svg"})):
            with self.subTest(theme=theme):
                shutil.rmtree(self.out.parent, ignore_errors=True)
                code, out, _ = run_main(*self.args("--theme", theme))
                self.assertEqual(code, 0)
                self.assertEqual({p.name for p in self.out.parent.iterdir()}, names)
                first = "light" if theme == "pair" else theme
                text = self.out.read_text(encoding="utf-8")
                self.assertIn(f"<!-- md-viz bar {first} -->", text)
                self.assertIn(f'fill="{core.THEMES[first]["bg"]}"', text)
                self.assertEqual("<picture>" in out, theme == "pair")
                self.assertEqual("![Two values. a: 1; b | c: -2.5](" in out, theme != "pair")
        run_main(*self.args())
        dark = self.out.with_name("picture-dark.svg").read_text(encoding="utf-8")
        self.assertIn("<!-- md-viz bar dark -->", dark)
        self.assertIn(f'fill="{DARK["bg"]}"', dark)

    def test_the_readme_gets_paths_relative_to_itself_and_a_second_run_changes_nothing(self):
        readme = self.root / "guide/README.md"
        readme.parent.mkdir()
        readme.write_bytes(b"# Title\r\n\r\n<!-- md-viz:start:one -->\r\nold\r\n<!-- md-viz:end:one -->\r\n\r\nLast line")
        self.out = self.root / "docs/그림 1.svg"
        args = self.args("--readme", readme, "--slot", "one")
        code, out, err = run_main(*args)
        self.assertEqual((code, err), (0, ""))
        name = "../docs/%EA%B7%B8%EB%A6%BC%201"
        body = (f'<picture>\n  <source media="(prefers-color-scheme: dark)" srcset="{name}-dark.svg">\n'
                f'  <img src="{name}.svg" width="640" alt="Two values. a: 1; b | c: -2.5">\n</picture>')
        self.assertEqual(out, body + "\n")
        self.assertEqual(readme.read_bytes().decode(), ("# Title\n\n<!-- md-viz:start:one -->\n" + body + "\n<!-- md-viz:end:one -->\n\nLast line").replace("\n", "\r\n"))
        files = [readme, *self.out.parent.iterdir()]
        self.assertEqual(len(files), 3)
        for path in files:
            os.utime(path, (1_000_000_000, 1_000_000_000))
        before = self.tree()
        self.assertEqual(run_main(*args)[0], 0)
        self.assertEqual(self.tree(), before)
        self.assertEqual([int(p.stat().st_mtime) for p in files], [1_000_000_000] * 3)

    def test_a_missing_slot_is_added_or_refused(self):
        self.readme.write_text("# Title\n", encoding="utf-8")
        self.assert_refused("Slot 'one' not found", *self.args("--readme", self.readme, "--slot", "one", "--no-append"))
        self.assertEqual(run_main(*self.args("--readme", self.readme, "--slot", "one"))[0], 0)
        self.assertRegex(self.readme.read_text(encoding="utf-8"),
                         r"\A# Title\n\n<!-- md-viz:start:one -->\n<picture>\n(?:.*\n)+</picture>\n<!-- md-viz:end:one -->\n\Z")

    def test_a_readme_problem_leaves_the_old_pictures(self):
        run_main(*self.args())
        self.assertEqual(len(list(self.out.parent.iterdir())), 2)
        for text, extra, message in (("<!-- md-viz:start:one -->\n", ["--slot", "one"], "never closed"), ("text\n", ["--slot", "../x"], "Invalid slot name"),
                                     ("text\n", [], "Invalid slot name None"), ("```\ncode\n", ["--slot", "one"], "code block that opens on line 1 never closes")):
            with self.subTest(text=text, extra=extra):
                self.readme.write_text(text, encoding="utf-8")
                self.assert_refused(message, *self.args("--readme", self.readme, *extra, spec={"items": items(5)}))
        self.readme.write_text("text\n", encoding="utf-8")
        args = self.args("--readme", self.readme, "--slot", "one", spec={"items": items(5)})
        real = Path.replace

        def fail_for_readme(path, target):
            if Path(target).name == "README.md":
                raise PermissionError("README is locked")
            return real(path, target)
        with patch.object(Path, "replace", fail_for_readme):
            self.assert_refused("README is locked", *args)

    def test_two_slots_may_not_share_a_picture(self):
        args = self.args("--readme", self.readme)
        self.assertEqual(run_main(*args, "--slot", "one")[0], 0)
        self.assert_refused("Slot 'one' already shows picture.svg", *args, "--slot", "two")

    def test_a_file_name_that_ends_like_another_one(self):
        self.readme.write_bytes(b"")
        for name, slot in (("sidebar.svg", "one"), ("bar.svg", "two")):
            self.out = self.root / name
            code, _, err = run_main(*self.args("--readme", self.readme, "--slot", slot))
            self.assertEqual((code, err), (0, ""))

    @unittest.skipUnless(os.name == "nt", "only Windows has drives")
    def test_an_output_on_another_drive(self):
        args = self.args()
        with patch.object(Path, "cwd", return_value=Path("Q:/work")):
            code, _, err = run_main(*args)
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(self.out.exists())

    def test_table(self):
        code, out, _ = run_main(*self.args("--table", spec={"title": "t", "items": [{"label": "a | <b>", "value": 1234.5}, {"label": "c\\", "value": -2}]}))
        self.assertEqual(code, 0)
        self.assertTrue(out.endswith("</picture>\n\n<details><summary>Values</summary>\n\n|   | t |\n|:--|--:|\n| a \\| &lt;b> | 1,234.5 |\n| c\\\\ | -2 |\n\n</details>\n"), out)
        spec = {"series": ["x", "y"], "items": [{"label": "a", "values": [1, None]}]}
        self.assertIn("<summary>All &lt;3&gt;</summary>\n\n|   | x | y |\n|:--|--:|--:|\n| a | 1 | – |\n", run_main(*self.args("--table", "All <3>", spec=spec))[1])

    def test_older_and_newer_names_of_a_key_draw_the_same(self):
        rows = [[1, 2, 3], [3, 1, 2]]
        for kind, older, newer in (("line", "x", "labels"), ("radar", "axes", "axes")):
            for count in (1, 2):
                old = {older: ["a", "b", "c"], "series": [{"name": f"n{i}", "values": row} for i, row in enumerate(rows[:count])]}
                new = {newer: ["a", "b", "c"], "series": [{"label": f"n{i}", "values": row} for i, row in enumerate(rows[:count])]}
                with self.subTest(kind=kind, series=count):
                    (before, _, _, one), (after, _, _, other) = chart.render(kind, old), chart.render(kind, new)
                    self.assertEqual((before, one.head, one.rows, one.about), (after, other.head, other.rows, other.about))
                    self.assertEqual(other.head, ["", "n0", "n1"][:count + 1])

    def test_the_values_of_a_table_have_a_name(self):
        rows, link = items(60, 40), {"source": "a", "target": "b", "value": 1}
        for kind, spec, head in (("bar", {"title": "Speed", "subtitle": "Jobs | s", "unit": "/s", "items": rows}, "|   | Jobs \\| s |"),
                                 ("kpi", {"title": "Speed", "subtitle": " ", "items": items(1, note="x", delta="y")}, "|   | Speed |   |   |"),
                                 ("donut", {"unit": "%", "items": rows}, "|   | % |"), ("donut", {"items": rows}, "|   |   |"),
                                 ("sankey", {"title": "Flow", "links": [link]}, "|   |   | Flow |"),
                                 ("line", {"title": "Speed", "x": ["a", "b"], "series": [{"name": "API", "values": [1, None]}]}, "|   | API |"),
                                 ("flow", {"title": "Speed", "steps": [{"label": "a", "value": 1}, {"label": "b"}]}, "| Step |   |")):
            with self.subTest(kind=kind, head=head):
                self.assertIn(f"</summary>\n\n{head}\n|:--|", run_main(*self.args("--table", spec=spec, kind=kind))[1])

    def test_the_first_column_of_a_table_has_the_name_from_the_description(self):
        line = {"title": "Speed", "labels": ["Jan", "Feb"], "series": [{"label": "API", "values": [1, 2]}]}
        for kind, spec, head in (("line", line, "| A \\| b | API |"), ("bar", {"title": "Speed", "items": items(1)}, "| A \\| b | Speed |"),
                                 ("flow", {"steps": [{"label": "a", "value": 1}, {"label": "b"}]}, "| A \\| b |   |")):
            with self.subTest(kind=kind):
                plain, named = (run_main(*self.args("--table", spec={**spec, **more}, kind=kind))[1] for more in ({}, {"row_name": "A | b"}))
                before, after = (text.partition("</summary>\n\n") for text in (plain, named))
                self.assertEqual(before[0], after[0])  # The alt text.
                self.assertEqual(after[2].partition("\n")[0], head)
                self.assertEqual(before[2].partition("\n")[2], after[2].partition("\n")[2])
                self.assertEqual(*(chart.render(kind, {**spec, **more})[0] for more in ({}, {"row_name": "A | b"})))
        for blank in (None, "", " "):
            self.assertIn("\n|   | API |\n", run_main(*self.args("--table", spec={**line, "row_name": blank}, kind="line"))[1])
        self.assert_refused("Unknown key 'row_name' in hero", *self.args(spec={"title": "a", "row_name": "b"}, kind="hero"))
        self.assert_refused("row_name in line must be a text", *self.args(spec={**line, "row_name": ["Month"]}, kind="line"))

    def test_a_table_without_values(self):
        self.assert_refused(r"\AError: This picture has no values for a table\. Leave out --table\.\n\Z",
                            *self.args("--table", spec={"title": "slowlog"}, kind="hero"))

    def test_table_labels_stay_literal(self):
        # Otherwise __init__.py becomes a bold "init" with ".py", and *args* becomes italic.
        spec = {"items": [{"label": "__init__.py", "value": 1}, {"label": "*args*", "value": 2}]}
        table = run_main(*self.args("--table", spec=spec))[1].partition("<details>")[2]
        self.assertNotRegex(table, r"\| (__init__\.py|\*args\*) \|")

    def test_alt_and_link_are_escaped(self):
        alt = 'A "quoted" <b>\n\n& [more]'
        out = run_main(*self.args("--alt", alt, "--link", "https://example.com/?a=1&b=2"))[1]
        self.assertIn('alt="A &quot;quoted&quot; &lt;b&gt; &amp; [more]"', out)
        self.assertTrue(out.startswith('<a href="https://example.com/?a=1&amp;b=2">\n<picture>'))
        self.assertTrue(out.endswith("</picture>\n</a>\n"))
        self.assertIsNotNone(ET.fromstring(out.replace('alt="A', 'x="A').replace("media=", "m=").replace('.svg">', '.svg"/>').replace('more]">', 'more]"/>')))
        out = run_main(*self.args("--alt", "a [b] \\ c", "--link", "#top", "--theme", "neon"))[1]
        self.assertRegex(out, r"\A\[!\[a \\\[b\\\] \\\\ c\]\([^)]*picture\.svg\)\]\(#top\)\n\Z")

    def test_the_json_report(self):
        self.readme.write_bytes(b"")
        args = self.args("--json", "--readme", self.readme, "--slot", "one", spec={**self.BAR, "width": 1200})
        for action in ("appended", "replaced"):
            code, out, err = run_main(*args)
            report = json.loads(out)
            self.assertEqual(code, 0)
            self.assertEqual(set(report), {"type", "files", "width", "height", "github_img_safe", "warnings", "markdown", "readme", "readme_action"})
            self.assertEqual((report["type"], report["width"], report["github_img_safe"], report["readme_action"]), ("bar", 1200, True, action))
            self.assertEqual(report["files"], [str(self.out), str(self.out.with_name("picture-dark.svg"))])
            self.assertEqual(report["readme"], str(self.readme))
            self.assertEqual(ET.parse(str(self.out)).getroot().get("height"), str(report["height"]))
            self.assertIn(report["markdown"], self.readme.read_text(encoding="utf-8"))
            self.assertEqual(len(report["warnings"]), 1)
            self.assertIn("px high on a phone", report["warnings"][0])
            self.assertEqual(err, f"Warning: {report['warnings'][0]}\n")
        self.assertNotIn("readme", json.loads(run_main(*self.args("--json"))[1]))

    @unittest.skipUnless(shutil.which("git"), "git is not installed")
    def test_an_ignored_output_gives_a_warning(self):
        nowhere = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
        with patch.dict(os.environ, nowhere):
            subprocess.run(["git", "init", "-q", str(self.root)], check=True, capture_output=True)
            for pattern, names in (("docs/", ("picture.svg", "picture-dark.svg")), ("*-dark.svg", ("picture-dark.svg",)), ("art/", ())):
                with self.subTest(pattern=pattern):
                    (self.root / ".gitignore").write_text(pattern + "\n", encoding="utf-8")
                    code, out, err = run_main(*self.args("--json"), git=True)
                    wanted = [f"{self.out.with_name(name)} is ignored by git, so the picture will be missing on GitHub." for name in names]
                    self.assertEqual((code, json.loads(out)["warnings"]), (0, wanted))
                    self.assertEqual(err, "".join(f"Warning: {text}\n" for text in wanted))


# --- 6. Input of version 0.5.0 -----------------------------------------------------------------------------------
OLD_KPI = {
    "title": "Zero-Install Visual Stack", "subtitle": "KPI STRIP", "accent": "#00F5D4",
    "items": [{"label": "EXTERNAL DEPS", "value": "0", "delta": "STDLIB", "note": "No npm / pip / browser"},
              {"label": "SVG VISUALS", "value": "10", "delta": "SAFE", "note": "Pure GitHub <img> SVG"},
              {"label": "GITHUB NATIVE", "value": "6", "delta": "LIVE", "note": "Mermaid · MathJax · GeoJSON"},
              {"label": "ANIMATION", "value": "GIF+PNG", "delta": "A11Y", "note": "Reduced-motion <picture>"}],
}
# One small input for each old type with all keys that version 0.5.0 knew.
OLD_SPECS = {
    "hero": {"title": "MD-VIZ", "kicker": "README", "tagline": "Pictures", "accent": "#00F5D4", "accent2": "#FF2E93", "accent3": "#C8FF00",
             "pills": ["ONE", "TWO", "THREE"], "width": 1040, "height": 260},
    "kpi": {**OLD_KPI, "columns": 4, "card_width": 228},
    "bar": {"title": "t", "subtitle": "s", "accent": "#C8FF00", "unit": " pcs", "orientation": "vertical", "width": 640, "height": 360,
            "items": [{"label": "Shirt", "value": 320, "color": "#00F5D4"}, {"label": "Cap", "value": 140}]},
    "line": {"title": "t", "subtitle": "s", "accent": "#00F5D4", "area": True, "width": 840, "height": 370, "x": ["18:00", "18:10", "18:20"],
             "series": [{"name": "North", "values": [120, 340, 560], "color": "#00F5D4"}, {"name": "East", "values": [80, 200, 410], "color": "#FF2E93"}]},
    "donut": {"title": "t", "subtitle": "s", "accent": "#FFBB54", "unit": " kWh", "center_label": "TOTAL", "width": 760, "height": 320,
              "items": [{"label": "Light", "value": 42, "color": "#00F5D4"}, {"label": "Sound", "value": 28}]},
    "heatmap": {"title": "t", "subtitle": "s", "accent": "#FF2E93", "rows": ["East", "West"], "columns": ["T1", "T2"], "vmin": 0, "vmax": 100,
                "cell_width": 96, "matrix": [[72, 88], [64, 91]]},
    "waterfall": {"title": "t", "subtitle": "s", "accent": "#38BDF8", "unit": "", "width": 700, "height": 360,
                  "items": [{"label": "Start", "value": 1200, "type": "total"}, {"label": "Released", "value": 100, "color": "#C8FF00"},
                            {"label": "Sightline", "value": -160}, {"label": "Final", "value": 1140, "type": "total"}]},
    "radar": {"title": "t", "subtitle": "s", "accent": "#C084FC", "max": 100, "width": 760, "height": 420, "axes": ["-60°", "+0°", "+60°"],
              "series": [{"name": "Cyan", "values": [20, 100, 35], "color": "#00F5D4"}, {"name": "Amber", "values": [40, 90, 40]}]},
    "sankey": {"title": "t", "subtitle": "s", "accent": "#FFBB54", "unit": "", "width": 820, "height": 360,
               "links": [{"source": "North", "target": "Floor", "value": 300, "color": "#00F5D4"}, {"source": "East", "target": "Floor", "value": 120}]},
    "timeline": {"title": "t", "subtitle": "s", "accent": "#C8FF00", "steps": 32, "width": 840,
                 "tracks": [{"label": "Wash", "color": "#00F5D4", "active": [0, 1, 2, 3, 31]}, {"label": "Beam", "active": [2, 3]}]},
}


class OldInput(FolderCase):
    def test_the_old_guide_and_the_old_plugin_readme(self):
        """svg_chart.py --type kpi --spec kpi.json --out … --readme … --slot kpi --alt "…" (markdown-patterns.md and README.md of 0.5.0)"""
        self.readme.write_bytes(b"")
        spec = self.spec(OLD_KPI, "kpi.json")
        code, out, err = run_main("--type", "kpi", "--spec", spec.name, "--out", "docs/art/kpi.svg", "--readme", "README.md", "--slot", "kpi",
                                  "--alt", "Zero-install stack KPI strip")
        self.assertEqual((code, err), (0, "Warning: 'accent' changes nothing in this picture: cards have no main color. Give the items a 'color'.\n"))
        text = self.readme.read_text(encoding="utf-8")
        self.assertEqual(text, f"<!-- md-viz:start:kpi -->\n{out}<!-- md-viz:end:kpi -->\n")
        self.assertIn('<img src="docs/art/kpi.svg" width="640" alt="Zero-install stack KPI strip">', text)
        shown = seen(ET.parse(str(self.root / "docs/art/kpi.svg")).getroot())
        for item in OLD_KPI["items"]:
            for value in item.values():
                self.assertIn(squeeze(value), shown)

    def test_a_slot_of_the_old_version_is_replaced(self):
        self.readme.write_text("a\n<!-- md-viz:start:kpi -->\n![old](docs/picture.svg)\n<!-- md-viz:end:kpi -->\nb\n", encoding="utf-8")
        args = ("--type", "kpi", "--spec", self.spec(OLD_KPI), "--out", self.out, "--readme", self.readme, "--slot", "kpi", "--no-append")
        self.assertEqual(run_main(*args)[0], 0)
        self.assertRegex(self.readme.read_text(encoding="utf-8"), r"\Aa\n<!-- md-viz:start:kpi -->\n<picture>\n(?:.*\n)+</picture>\n<!-- md-viz:end:kpi -->\nb\n\Z")

    def test_the_seat_example(self):
        spec = json.loads((ROOT / "examples/data/seat-change.json").read_text(encoding="utf-8"))
        root, canvas = draw("bar", **spec)
        self.assertEqual(canvas.warnings, [])
        HonestMarks.assert_scale(self, marks(root), (100, -160, -40))
        for words in ("100", "-160", "-40", "0"):
            self.assertIn(words, strings(root))

    def test_all_old_types_and_keys(self):
        self.assertLess(set(OLD_SPECS), set(chart.CHART_TYPES))
        self.assertEqual(len(OLD_SPECS), 10)
        for kind, spec in OLD_SPECS.items():
            for theme in ("light", "dark", "neon"):
                with self.subTest(kind=kind, theme=theme):
                    root, canvas = draw(kind, theme, **spec)
                    # The old widths are questioned, and an accent that no part of these two pictures has.
                    told = ["accent" for w in canvas.warnings if w.startswith("'accent' changes nothing")]
                    self.assertEqual(told, ["accent"] if kind in ("kpi", "waterfall") and theme != "neon" else [])
                    self.assertFalse([w for w in canvas.warnings if "phone" not in w and "'accent'" not in w])
                    self.assertIn(squeeze(spec["title"]), seen(root))

    def test_generate_chart_still_writes_a_picture(self):
        report = chart.generate_chart("kpi", OLD_KPI, self.out)
        self.assertEqual({key: report[key] for key in ("type", "out", "github_img_safe")}, {"type": "kpi", "out": str(self.out), "github_img_safe": True})
        self.assertEqual(report["bytes"], sum(p.stat().st_size for p in self.out.parent.iterdir()))
        with self.assertRaisesRegex(ValueError, "Unsupported picture type 'pie'"):
            chart.generate_chart("pie", OLD_KPI, self.out)


# --- 7. Your own drawing -----------------------------------------------------------------------------------------
def wrap_svg(body, attributes='viewBox="0 0 640 300"'):
    return f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" {attributes}><title>T</title><desc>D</desc>{body}</svg>'


class OwnDrawing(FolderCase):
    def args(self, drawing, *more):
        return ("--type", "svg", "--spec", self.spec(drawing, "drawing.svg"), "--out", self.out, *more)

    def test_colors_are_exchanged(self):
        lists = ("series", "tints")
        names = [n for n in LIGHT if n not in (*lists, "low", "high")]
        light, dark = ([theme[n] for n in names] + [c for n in lists for c in theme[n]] for theme in (LIGHT, DARK))
        body = "".join(f'<rect fill="{color.upper() if i % 2 else color}"/>' for i, color in enumerate(light))
        code, out, err = run_main(*self.args(wrap_svg(body)))
        self.assertEqual((code, err), (0, ""))
        self.assertIn('width="640" alt="T. D"', out)
        for path, colors in ((self.out, light), (self.out.with_name("picture-dark.svg"), dark)):
            root = ET.parse(str(path)).getroot()
            self.assertEqual([r.get("fill").lower() for r in root.iter(f"{SVG}rect")], [c.lower() for c in colors])
        self.assertEqual(run_main(*self.args(wrap_svg(body)))[0], 0)  # The marks of md-viz are found in the second run.

    def test_a_drawing_may_be_its_own_light_picture(self):
        source = self.spec(wrap_svg('<rect fill="#ffffff"/>'), "own.svg")
        for _ in range(3):
            self.assertEqual(run_main("--type", "svg", "--spec", source, "--out", source)[::2], (0, ""))
            text = source.read_text(encoding="utf-8")
            self.assertEqual(text.count("<!-- md-viz svg light -->"), 1)  # The mark does not pile up.
            self.assertIn('fill="#ffffff"', text)
            self.assertIn(f'fill="{DARK["bg"]}"', (self.root / "own-dark.svg").read_text(encoding="utf-8"))

    def test_other_colors_are_reported(self):
        for color in ("#123456", "#abc", "rgb(1, 2, 3)", "hsl(1, 2%, 3%)"):
            code, _, err = run_main(*self.args(wrap_svg(f'<rect fill="{color}"/><rect fill="#ffffff"/>')))
            self.assertEqual(code, 0)
            self.assertRegex(err, rf"\AWarning: {re.escape(color)} is not a color of the light theme[^\n]*\n\Z")

    def test_a_color_in_another_notation_is_exchanged(self):
        for white in ("#fff", "#FFF", "#ffff", "#ffffffff", "white", "White", "rgb(255, 255, 255)", "RGB(255 255 255)"):
            for body in ('<rect fill="{}"/>', '<rect style="fill:none;stroke: {} !important"/>', '<rect fill="none" style="background:{}"/>', "<style>g{{--paper:{}; fill:/* a */{}}}</style>",
                         '<rect fill="none"><animate attributeName="fill" values="{};#0969da"/></rect>'):
                with self.subTest(white=white, body=body):
                    made = chart.Drawing(wrap_svg(body.format(white, white)))
                    self.assertEqual(made.warnings, [])
                    for theme, colors in (("light", LIGHT), ("dark", DARK)):
                        self.assertIn(body.format(colors["bg"], colors["bg"]).replace("#0969da", colors["accent"]), made.render(theme))
        self.assertIn(f'fill="{DARK["accent"]}"', chart.Drawing(wrap_svg('<rect fill="rgb(9, 105, 218)"/>')).render("dark"))
        self.assertIn(f"fill/* a **/ : {DARK['bg']}", chart.Drawing(wrap_svg('<rect style="fill/* a **/ : white"/>')).render("dark"))
        chart.Drawing(wrap_svg(f'<rect fill="none" style="fill{"/**/" * 60} white"/>'))  # This must not take minutes.
        for color in ("#fff8", "#ffffff80", "#fffff", "rgb(255, 255, 256)", "rgba(255, 255, 255, .5)", "whitesmoke"):
            with self.subTest(color=color):
                made = chart.Drawing(wrap_svg(f'<rect fill="{color}"/>'))
                self.assertIn(f'fill="{color}"', made.render("dark"))
                self.assertEqual([w.split(" is not ")[0] for w in made.warnings], [color])

    def test_colors_in_a_mask_stay(self):
        # There a color says how much shows: white shows everything and black nothing.
        for white in ("white", "#fff", "#ffffff", "rgb(255, 255, 255)"):
            for body in (f'<mask id="m"><g><rect fill="{white}"/></g><rect fill="black" style="stroke:{white}"/><animate attributeName="fill" to="{white}"/></mask>',
                         f'<linearGradient id="g"><stop stop-color="{white}"/><stop stop-color="black"/></linearGradient><mask id="m"><rect fill="url(#g)"/></mask>',
                         f'<mask id="e"/><mask fill="{white}" id="m"><circle/></mask>'):
                with self.subTest(body=body):
                    made = chart.Drawing(wrap_svg(body + '<rect fill="#ffffff" mask="url(#m)"/>'))
                    self.assertEqual(made.warnings, [])
                    self.assertIn(body + f'<rect fill="{DARK["bg"]}" mask="url(#m)"/>', made.render("dark"))
        for also in ('<rect fill="url(#g)"/>', '<rect fill="none" class="a"/><style>.a{fill:url(#g)}</style>'):  # This gradient also paints.
            body = '<linearGradient id="g"><stop stop-color="#ffffff"/></linearGradient><mask id="m"><rect fill="url(#g)"/></mask>' + also
            self.assertIn(f'stop-color="{DARK["bg"]}"', chart.Drawing(wrap_svg(body)).render("dark"))

    def test_the_word_white_stays_where_it_is_no_color(self):
        body = ("<style>.white, #white:hover, g > white{white-space:pre;font-family:White Rabbit, white;font:18px White;animation:white 2s;fill:url(#white)} @keyframes white{}</style>"
                '<g id="white" class="white" font-family="White" style="font-family:&quot;White Rabbit&quot;,&#39;White&#39;;white-space:nowrap">white <set attributeName="class" to="white"/></g>')
        self.assertIn(body, chart.Drawing(wrap_svg(body)).render("dark"))

    def test_named_colors_are_reported(self):
        # fill="black" would stay black on the dark background.
        err = run_main(*self.args(wrap_svg('<text y="20" fill="black">Hello</text>')))[2]
        self.assertIn("'Hello' can hardly be read in the dark picture: black on #0d1117", err)
        err = run_main(*self.args(wrap_svg('<rect width="9" height="9" fill="black"/>')))[2]
        self.assertIn("black is not a color of the light theme, so it stays the same in the dark picture", err)
        self.assertNotIn("dark", run_main(*self.args(wrap_svg('<text y="20" fill="black">Hello</text>')), "--theme", "light")[2])

    def test_a_drawing_with_a_long_first_tag_can_be_made_again(self):
        spaces = " ".join(f'xmlns:n{i}="http://www.example.com/a/long/name/{i}"' for i in range(20))
        args = self.args(wrap_svg("", f'{spaces} viewBox="0 0 10 10"'))
        self.assertEqual(run_main(*args)[0], 0)
        code, _, err = run_main(*args)
        self.assertEqual((code, err), (0, ""))

    def own_warnings(self, body, attributes='viewBox="0 0 640 300"'):
        code, _, err = run_main(*self.args(wrap_svg(body, attributes)))
        self.assertEqual(code, 0, err)
        return err.splitlines()

    def test_text_that_cannot_be_read_is_reported(self):
        box = '<rect x="20" y="20" width="200" height="60" fill="#f6f8fa"/>'
        good = [
            f'{box}<text x="30" y="55" font-size="20" fill="#1f2328">Short</text>',
            '<g transform="scale(2)"><text x="20" y="40" font-size="10" fill="#1f2328">Scaled</text></g>',
            '<style>.big{font-size:20px}</style><text class="big" x="20" y="40" fill="#1f2328">Styled</text>',
            '<text x="20" y="40" font-size="20" fill="#1f2328">Above</text><text x="20" y="70" font-size="20" fill="#1f2328">Below</text>',
        ]
        for body in good:
            with self.subTest(body=body):
                self.assertEqual(self.own_warnings(body), [])
        for body, message in (
            ('<text x="20" y="40" font-size="12" fill="#1f2328">Tiny</text>', "1 of 1 texts are smaller than 9 px on a phone, the smallest is 'Tiny' with 6.7 px"),
            ('<g transform="scale(0.5)"><text x="20" y="40" font-size="20" fill="#1f2328">Tiny</text></g>', "the smallest is 'Tiny' with 5.6 px"),
            ('<text x="600" y="40" font-size="20" fill="#1f2328">Too far right</text>', "'Too far right' leaves the picture"),
            (f'{box}<text x="30" y="55" font-size="20" fill="#1f2328">Much longer than its box</text>', "'Much longer than its box' is up to .* wider than its box"),
            ('<text x="20" y="40" font-size="20" fill="#1f2328">One</text><text x="25" y="44" font-size="20" fill="#1f2328">Two</text>', "'One' and 'Two' overlap"),
        ):
            with self.subTest(body=body):
                (line,) = self.own_warnings(body)
                self.assertRegex(line, message)

    def test_the_mark_of_md_viz_follows_the_real_first_tag(self):
        inner = '<rect width="640" height="300" fill="#ffffff"/>'
        doctype = '<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN"\n "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">\n'
        long_tag = wrap_svg(inner, 'viewBox="0 0 640 300" aria-label="input -> output" data-a=\'<svg "x">\''.replace("<", "&lt;"))
        plain = wrap_svg(inner)
        for head, drawing in (("", long_tag), ("<!-- Made from <svg> template -->\n", plain), ('<?xml version="1.0"?>\n<?made by="<svg>"?>\n', plain),
                              ('<?xml version="1.0"?>\n' + doctype, plain), ("<!-- 1 > 0 -->" + doctype + "<!-- <svg a='>'> -->", long_tag)):
            source = self.spec(head + drawing, "own.svg")
            first = head + drawing[:drawing.index("<title>")]
            for _ in range(2):  # The second run reads the result of the first one.
                with self.subTest(head=head, drawing=drawing):
                    self.assertEqual(run_main("--type", "svg", "--spec", source, "--out", source)[::2], (0, ""))
                    for path, theme in ((source, "light"), (self.root / "own-dark.svg", "dark")):
                        rest = drawing[drawing.index("<title>"):].replace("#ffffff", core.THEMES[theme]["bg"])
                        self.assertEqual(path.read_text(encoding="utf-8"), f"{first}\n<!-- md-viz svg {theme} -->{rest}")
                        ET.parse(str(path))

    def test_a_damaged_result_does_not_replace_the_source(self):
        source = self.spec(wrap_svg('<rect fill="#ffffff"/>'), "own.svg")
        before = source.read_bytes()
        with patch.object(svg_drawing, "_ROOT", re.compile("<svg")):  # As if the first tag were not found completely.
            code, out, err = run_main("--type", "svg", "--spec", source, "--out", source)
        self.assertNotEqual(code, 0)
        self.assertEqual(out, "")
        self.assertRegex(str(code) + err, "Not valid XML: ")
        self.assertEqual(source.read_bytes(), before)
        self.assertFalse((self.root / "own-dark.svg").exists())

    def test_only_colors_are_read_and_exchanged(self):
        style = '#abc, #fade{fill:#0969da;stroke:rgb(1, 2, 3)} /* #345 */ text::after{content:"#456 #0969da"} @media print{.a{color:#1f2328}}'
        body = ('<defs><linearGradient id="fade"><stop stop-color="#0969da"/></linearGradient></defs><rect id="0969da" fill="url(#fade)" data-color="#0969da"/>'
                '<rect fill="url(#fade) #0969da" style="font-family:\'#567\',&#39;Segoe UI&#39;;stroke: #1F2328 ;mask:url(#abc)"/>'
                '<rect fill="none"><animate attributeName="fill" values="#ffffff;#0969da"/></rect><!-- fill="#789" -->'
                '<text id="abc" x="20" y="60" font-size="18" fill="#1f2328">&#8594; &#128640; Fixes #123 and #4567, accent #0969da rgb(4, 5, 6)</text>')
        drawing = wrap_svg(f"<style>{style}</style><style><![CDATA[#abc > a{{fill:#0969da}}]]></style>{body}")
        blue, ink, white = DARK["series"][0], DARK["text"], DARK["bg"]
        dark = (drawing.replace("fill:#0969da", f"fill:{blue}").replace("color:#1f2328", f"color:{ink}").replace('stop-color="#0969da"', f'stop-color="{blue}"')
                .replace("(#fade) #0969da", f"(#fade) {blue}").replace("#1F2328", ink).replace("#ffffff;#0969da", f"{white};{blue}")
                .replace('fill="#1f2328"', f'fill="{ink}"'))
        made = chart.Drawing(drawing)
        self.assertEqual(made.render("dark"), dark.replace("><title>", ">\n<!-- md-viz svg dark --><title>"))
        self.assertEqual(made.render("light"), drawing.replace("#1F2328", LIGHT["text"]).replace("><title>", ">\n<!-- md-viz svg light --><title>"))
        self.assertEqual([w.split(" is not ")[0] for w in made.warnings], ["rgb(1, 2, 3)", "'text::after'", "'@media'"])

    UNPLACED = ("Warning: The place of {} is not checked, because the text is turned, skewed, stretched, on a path or moved by CSS. "
                "Look at the picture: text may leave it or its box, or lie on other text.")
    SMALL = "smaller than 9 px on a phone, the smallest is 'small one' with {:.1f} px. Draw 640 wide with text of 18 px or more, and leave texts out."

    def test_small_text_is_found_whatever_sets_its_size(self):
        text = '<text {} x="20" y="60" fill="#1f2328">small one</text>'
        for body, size in (
            ('<style>.small{font-size:9px} text{font-size:18px}</style>' + text.format('class="big small"'), 9),
            ('<style>text.small{font-size:9px}</style>' + text.format('class="small"'), 9),
            ('<style>.legend text{font-size:9px} text{font-size:20px}</style><g class="legend"><g>' + text.format("") + "</g></g>", 9),
            ('<style>#a{font-size:9px} .b.c{font-size:20px}</style>' + text.format('id="a" class="b c"'), 9),
            ('<style>g &gt; g > text, rect{font-size:9px}</style><g><g>' + text.format('font-size="20"') + "</g></g>", 9),
            ('<style>*{font-size:9px}</style>' + text.format('font-size="20"'), 9),
            ('<style>text{font-size:9px !important} #a{font-size:20px}</style>' + text.format('id="a" style="font-size:20px"'), 9),
            ('<style>text{font-size:20px} /* text{font-size:30px} */ text{font:600 9px/1.4 monospace}</style>' + text.format(""), 9),
            ('<defs><g id="k">' + text.format('font-size="8"') + '</g></defs><use href="#k" x="9"/>', 8),
            ('<symbol id="k" viewBox="0 0 100 50"><g font-size="20">' + text.format("") + '</g></symbol><use xlink:href="#k" width="50" height="25"/>', 10),
            ('<svg width="320" height="160" viewBox="0 0 640 320">' + text.format('font-size="18"') + "</svg>", 9),
            ('<svg width="50%" height="50%" viewBox="0 0 640 300">' + text.format('font-size="18"') + "</svg>", 9),
            (text.format('font-size="8pt"'), 32 / 3), (text.format('font-size="0.5em"'), 9), (text.format('style="font-size:50%"'), 9),
            ('<g font-size="30">' + text.format('font-size=".5rem"') + "</g>", 9), (text.format('font-size=".1in"'), 9.6),
            (text.format('font-size="3mm"'), 11.3386), (text.format('font-size="0.3cm"'), 11.3386), (text.format('font-size="0.5pc"'), 8),
        ):
            with self.subTest(body=body):
                self.assertEqual(self.own_warnings(body, 'viewBox="0 0 640 300" font-size="18"'),
                                 ["Warning: 1 of 1 texts are " + self.SMALL.format(size * 358 / 640)])

    def test_large_text_is_not_called_small(self):
        for body in ('<text x="20" y="60" font-size="1.2em" fill="#1f2328">Bigger</text>', '<text x="20" y="60" font-size="15pt" fill="#1f2328">Points</text>',
                     '<style>.a{font-size:20px} text{font-size:9px}</style><text class="a" x="20" y="60" fill="#1f2328">Class</text>',
                     '<style>g > text{font-size:9px} .b text{font-size:9px} text.c{font-size:9px}</style><g><a><text x="20" y="60" fill="#1f2328">Other</text></a></g>',
                     '<defs><text id="k" font-size="8" fill="#1f2328">not shown</text></defs><symbol id="s"><path d="M0 0L9 9L0 9z"/></symbol>',
                     '<defs><text id="k" font-size="9" x="1" y="9" fill="#1f2328">twice</text></defs><use href="#k" transform="scale(2)"/>',
                     '<svg width="0" height="9" viewBox="0 0 9 9"><text>not shown</text></svg>',
                     '<text transform="translate(9.5.5)scale(1)" x="20" y="60" fill="#1f2328">short numbers</text>', '<g id="a"><use href="#a"/></g>', '<use href="#missing"/>', "<style>@font-face{font-family:x;src:url(data:font/woff2;base64,AA)}</style>"):
            with self.subTest(body=body):
                self.assertEqual(self.own_warnings(body, 'viewBox="0 0 640 300" font-size="18"'), [])

    def test_sizes_that_cannot_be_read_are_named(self):
        text = '<text x="20" y="60" font-size="18" fill="#1f2328">Text</text>'
        for body, names in (("<style>text:first-child{font-size:9px}</style>" + text, ["text:first-child"]), ("<style>[x] text, text + a{}</style>", ["[x] text", "text + a"]),
                            ("<style>@media (max-width:9px){text{font-size:9px}}</style>" + text, ["@media"]), ("<style>@media(a){@supports(b){text{font-size:9px}}} @media x{}</style>", ["@media"]),
                            ("<style>g{fill:red; text{font-size:9px}}</style>".replace("fill:red", "fill:#ffffff"), ["g"]),
                            (text.replace('"18"', '"2vw"') * 2, ["font-size:2vw"]), (text.replace('"18"', '"var(--a)"'), ["font-size:var(--a)"]),
                            (text.replace('x="20"', 'x="2ch"'), ["x=2ch"])):
            with self.subTest(body=body):
                found = [w for w in self.own_warnings(body) if "overlap" not in w and "phone" not in w]
                self.assertEqual(found, [f"Warning: {name!r} is not read, so the checks of size and color may miss texts. Use tag, *, .class, #id, 'a b' and 'a > b' in <style>, "
                                         "and lengths in px, em, rem or %." for name in names])

    def test_a_use_that_multiplies_itself_ends(self):
        levels = "".join('<g id="g{}">{}</g>'.format(i, '<use href="#g{}"/>'.format(i - 1) * 10) for i in range(1, 12))
        self.assertEqual([w.split(" is not read")[0] for w in self.own_warnings(f'<defs><g id="g0"/>{levels}</defs><use href="#g11"/>')], ["Warning: 'more than 10000 <use>'"])

    def test_texts_without_a_known_place_are_named(self):
        def text(name, more=""):
            return f'<text x="20" y="60" font-size="18" fill="#1f2328"{more}>{name}</text>'
        for names, said in ("a", "'a'"), ("abc", "'a', 'b', 'c'"), ("abcde", "'a', 'b', 'c' and 2 more"):
            inside = "".join(map(text, names))
            for body in (f'<g transform="rotate(-90 20 60)">{inside}</g>', f'<g transform="translate(5) skewX(9)">{inside}</g>', f'<g transform="matrix(0 1 -1 0 9 9)">{inside}</g>',
                         f'<g style="transform:rotate(90deg)">{inside}</g>', f'<g style="rotate:9deg">{inside}</g>',
                         "".join(text(f'<textPath href="#p">{name}</textPath>') for name in names)):
                with self.subTest(body=body):
                    self.assertEqual(self.own_warnings(body), [self.UNPLACED.format(said)])
        for turn in ('transform="rotate(0)"', 'transform="rotate(360 20 60)"', 'transform="rotate(-360) skewX(0)"', 'style="transform:rotate(0)"', 'style="transform:rotate(360deg) skewY(0deg)"',
                     'style="transform:rotateZ(1turn)"', 'style="rotate:0deg"', 'transform="matrix(1 0 0 1 0 0)"',
                     'style="transform:rotate(0rad) skew(0,0)"', 'style="rotate:6.2831853rad"', 'style="translate:0px"', 'style="translate:0 0%"', 'style="translate:none"',
                     'style="transform:translate(0%,0%) translate3d(0,0,0)"', 'transform="matrix(1 -2.4e-16 2.4e-16 1.0000001 0 0)"', 'transform="rotate(-2e-16)"'):
            with self.subTest(turn=turn):  # A normal text: its place is known.
                self.assertEqual(self.lines(f"<g {turn}>{text('a')}</g>"), self.lines(text("a")))
                self.assertEqual(self.own_warnings(f"<g {turn}>{text('a')}</g>"), [])
        self.assertEqual(self.lines(f'<g transform="matrix(2 0 0 2 7 9)">{text("a")}</g>'), self.lines(f'<g transform="translate(7 9) scale(2)">{text("a")}</g>'))
        self.assertEqual(self.own_warnings(f'<g display="none" transform="rotate(9)">{text("a")}</g>'), [])
        for turn in ('style="transform:rotate(1rad)"', 'style="translate:0 2px"', 'style="translate:1%"', 'transform="matrix(1 .01 0 1 0 0)"', 'transform="matrix(1 0 0 1.1 0 0)"'):
            self.assertEqual(self.own_warnings(f"<g {turn}>{text('a')}</g>"), [self.UNPLACED.format("'a'")], turn)
        outside = "".join(f'<text x="{700 + i}" y="{20 + 30 * i}" font-size="18" fill="#1f2328">{i}</text>' for i in range(8))  # This warning takes no place from the others.
        made = self.own_warnings(outside + f'<g transform="rotate(9)">{text("a")}</g>')
        self.assertEqual((sum("leaves the picture" in w for w in made), made[-1]), (8, self.UNPLACED.format("'a'")))

    def lines(self, body):
        """The places of the texts: [(left, top, right, bottom, text, size)]"""
        return [(*(round(v, 2) for v in line[:4]), *line[4:]) for line in svg_drawing.read_drawing(ET.fromstring(wrap_svg(body)))["lines"]]

    def test_places_of_texts(self):
        def wide(text, size=20):
            return core.text_width(text, size)
        one, two, rest = wide("H"), wide("2", 10), wide("O is water")
        formula = '<text x="{}" y="60" font-size="20"{}>H<tspan dy="4" font-size="10">2</tspan><tspan dy="-4">O is <tspan>water</tspan></tspan>\n </text>'
        for x, extra, left in ((20, "", 20), (300, ' text-anchor="end"', 300 - one - two - rest), (300, ' text-anchor="middle"', 300 - (one + two + rest) / 2)):
            self.assertEqual(self.lines(formula.format(x, extra)), [
                (round(left, 2), 44.8, round(left + one, 2), 64, "H", 20), (round(left + one, 2), 56.4, round(left + one + two, 2), 66, "2", 10),
                (round(left + one + two, 2), 44.8, round(left + one + two + rest, 2), 64, "O is water", 20)])
        self.assertEqual(self.lines('<text x="20" y="60" font-size="20">ab <tspan dx="10">cd</tspan> <tspan x="30" dy="1.2em">ef</tspan><tspan y="99">gh</tspan></text>'), [
            (20, 44.8, round(30 + wide("ab cd"), 2), 64, "ab cd", 20), (30, 68.8, round(30 + wide("ef"), 2), 88, "ef", 20),
            (round(30 + wide("ef"), 2), 83.8, round(30 + wide("efgh"), 2), 103, "gh", 20)])
        self.assertEqual(self.lines('<text x="50%" y="1in" font-size="20">a<title>not shown</title></text>'), [(320, 80.8, round(320 + wide("a"), 2), 100, "a", 20)])
        text, w = '<text id="t" x="10" y="20" font-size="20">a</text>', wide("a")
        for body, dx, dy, scale in (
            (f'<defs>{text}</defs><use href="#t" x="100" y="50" transform="translate(5)"/>', 105, 50, 1),
            (f'<svg x="100" y="50" width="200" height="100" viewBox="10 0 100 100">{text}</svg>', 100 + 50 - 10, 50, 1),
            (f'<svg x="100" y="50" width="200" height="100" viewBox="0 0 100 100" preserveAspectRatio="xMaxYMin slice">{text}</svg>', 100, 50, 2),
            (f'<svg width="100" height="200" viewBox="0 0 50 50" preserveAspectRatio="xMinYMax">{text}</svg>', 0, 100, 2),
            (f'<symbol id="s" viewBox="0 0 10 10">{text}</symbol><use href="#s" x="7" width="20" height="20"/>', 7, 0, 2),
        ):
            with self.subTest(body=body):
                self.assertEqual(self.lines(body), [(dx + scale * 10, round(dy + scale * 4.8, 2), round(dx + scale * (10 + w), 2), dy + scale * 24, "a", 20 * scale)])
        self.assertEqual(self.lines(f'<g transform="translate(9.5.5)">{text}</g>'), [(19.5, 5.3, round(19.5 + w, 2), 24.5, "a", 20)])
        self.assertEqual(self.lines(f'<svg width="100" height="200" viewBox="0 0 50 50" preserveAspectRatio="none">{text}</svg>'), [])
        water = '<text x="20" y="60" font-size="18" fill="#1f2328">H<tspan dy="4">2</tspan><tspan dy="-4">O is water</tspan></text>'
        self.assertEqual(self.own_warnings(water), [])

    def test_shapes_without_a_fill_in_definitions(self):
        head = '<path d="M0 0L10 5L0 10z"{}/>'
        line = '<path d="M20 100H300" fill="none" stroke="#59636e" marker-end="url(#a)"/>'
        warning = 'Warning: <path> without a fill: black in both pictures. Add fill="#1f2328" or, for lines, fill="none".'
        for body, found in ((f'<defs><marker id="a">{head}</marker></defs>{line}', 1), (f'<marker id="a">{head}</marker><style>path{{marker-start:url("#a");fill:none}}</style>', 0),
                            (f'<marker id="a">{head}</marker><style>line{{marker-start:url("#a")}}</style>', 1), (f'<defs><marker id="unused">{head}</marker></defs>{line}', 0),
                            (f'<pattern id="p">{head}</pattern><rect width="9" height="9" fill="url(#p)"/>', 1), (f'<symbol id="s">{head}</symbol><use href="#s"/><use href="#s" x="9"/>', 1),
                            (f'<defs>{head}</defs>', 0), (f'<defs><g id="g">{head}</g></defs><use href="#g"/>', 1), (f'<defs><g id="g">{head}</g></defs><use href="#g" fill="#1f2328"/>', 0),
                            (f'<defs fill="#1f2328"><marker id="a">{head}</marker></defs>{line}', 0), (f'<clipPath id="c">{head}</clipPath><mask id="m">{head}</mask>', 0)):
            with self.subTest(body=body):
                self.assertEqual(self.own_warnings(body.replace("{}", "")), [warning] * found)

    def test_a_link_inside_the_picture_is_reported(self):
        for link in ('href="https://example.com/"', 'xlink:href="#a"'):
            self.assertEqual(self.own_warnings(f'<a {link}><rect width="9" height="9" fill="#ffffff"/></a>'), [
                "Warning: A link inside a picture does not work in a README. Take out <a> and use --link, which makes the whole picture a link."])

    def test_unsafe_and_incomplete_drawings_are_refused(self):
        for drawing, message in ((wrap_svg("<script/>"), "Forbidden GitHub SVG element: <script>"), (wrap_svg("", ""), "needs a viewBox"),
                                 (wrap_svg("", 'viewBox="0 0 640"'), "needs a viewBox"), (wrap_svg("", 'viewBox="0 0 0 10"'), "needs a viewBox"),
                                 (wrap_svg('<image href="https://example.com/a.png"/>'), "loads something from outside"),
                                 ("<svg viewBox='0 0 1 1'/>", "SVG namespace"), ("<svg", "Not valid XML"), ('{"items": []}', "Not valid XML")):
            with self.subTest(drawing=drawing):
                self.assert_refused(message, *self.args(drawing))
        self.assert_refused("--table needs the numbers of a JSON file", *self.args(wrap_svg(""), "--table"))

    def test_a_drawing_without_a_description(self):
        bare = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"/>'
        message = r"\AError: The drawing has no <title> and no <desc>\. Add a <title> that says what it shows, or use --alt\.\n\Z"
        self.readme.write_text("# A\n", encoding="utf-8")
        for drawing in (bare, bare.replace("/>", "><title> </title><desc/><g><title>inner</title></g></svg>")):
            with self.subTest(drawing=drawing):
                self.assert_refused(message, *self.args(drawing))
                self.assert_refused(message, *self.args(drawing, "--alt", " "))
                self.assert_refused(message, *self.args(drawing, "--readme", self.readme, "--slot", "a"))
                self.assertFalse(self.out.parent.exists())
        code, out, err = run_main(*self.args(bare, "--alt", "Two boxes"))
        self.assertEqual((code, err), (0, ""))
        self.assertIn('alt="Two boxes"', out)
        for inner, alt in (("<title>One.</title>", "One"), ("<desc>Two</desc>", "Two"), ("<title/><desc>Two</desc>", "Two")):
            code, out, err = run_main(*self.args(bare.replace("/>", f">{inner}</svg>")))
            self.assertEqual((code, err), (0, ""))
            self.assertIn(f'alt="{alt}"', out)

    def test_long_values_take_linear_time(self):
        def made(body, attributes=""):
            drawing = chart.Drawing(wrap_svg(body, f'viewBox="0 0 640 300"{attributes}'))
            return drawing.render("light"), drawing.render("dark")

        text = '<text x="20" y="60" font-size="18" fill="#1f2328">a</text>'
        points = "".join(f"L{i % 640} {i % 300}" for i in range(12000))
        names = "font-family:" + ",".join(["Abcdef"] * 12000)
        cases = {"path morph": f'<path fill="#0969da" d="M0 0{points}"><animate attributeName="d" values="M0 0{points};M0 0{points}"/></path>',
                 "names in a rule": f"<style>text{{fill:#1f2328;{names}}}</style>{text}", "names in an attribute": text.replace("<text", f'<text style="{names}"'),
                 "one long selector": f"<style>{'a' * 80000} b{{fill:#0969da}}</style>{text}", "spaces in a selector": f"<style>a{' ' * 80000}b{{fill:#0969da}}</style>{text}",
                 "a rule without an end": f"<style>text{{fill:#0969da;{'a' * 80000}</style>{text}", "numbers": text.replace("18", "1" * 80000 + "x"),
                 "digits in font": f"<style>text{{font:{'1' * 80000}}}</style>{text}", "words in font": f"<style>text{{font:{'1 ' * 40000}}}</style>{text}",
                 "a function without an end": text.replace("<text", f'<text transform="{"a(" * 40000}"'), "a long name in transform": text.replace("<text", f'<text transform="{"a" * 80000}"'),
                 "a long name in a CSS transform": text.replace("<text", f'<text style="transform:{"a-" * 40000}("'), "addresses without an end": f'<rect fill="{"url(#a" * 12000})"/>',
                 "colors without an end": f'<rect fill="{"rgb(" * 20000}"/>', "comments without an end": f"<style>{'/*' * 40000}</style>{text}",
                 "quotation marks": f"<style>{chr(34) + chr(39) * 80000}</style>{text}", "a long tag": f"<g><{'a' * 80000}/></g>"}
        for name, body in cases.items():
            with self.subTest(name):
                start = time.perf_counter()
                made(body)
                self.assertLess(time.perf_counter() - start, 5)  # 0.02 to 0.3 s. With a square of the length it is a minute or more.
        steps = "g " * 30 + "text"  # A selector may not try every combination of the groups around a text.
        start = time.perf_counter()
        made(f"<style>x {steps}{{font-size:9px}}</style>{'<g>' * 60}{text}{'</g>' * 60}")
        self.assertLess(time.perf_counter() - start, 5)

    def test_colors_in_selectors_comments_and_texts_stay(self):
        head = "<style>#fff, #fade[x='{'] > #abc{fill:#ffffff /* {#ffffff} */;stroke:#ffffff}a{color:#ffffff}/* #ffffff; */b{fill:#ffffff /* a;b */}</style>"
        body = '<rect fill="#ffffff" style="fill:#ffffff"/><rect fill="none" style="fill:#ffffff/* #ffffff"/>'
        dark = chart.Drawing(wrap_svg(head + body)).render("dark")
        white = DARK["bg"]
        self.assertIn(f"<style>#fff, #fade[x='{{'] > #abc{{fill:{white} /* {{#ffffff}} */;stroke:{white}}}a{{color:{white}}}/* #ffffff; */b{{fill:{white} /* a;b */}}</style>"
                      f'<rect fill="{white}" style="fill:{white}"/><rect fill="none" style="fill:{white}/* #ffffff"/>', dark)

    def test_a_css_transform_is_read_like_the_attribute(self):
        text = '<text x="20" y="60" fill="#1f2328" font-size="18">small one</text>'
        small = "Warning: 1 of 1 texts are " + self.SMALL.format(7.2 * 358 / 640)
        for body in (f'<g style="transform:scale(.4)">{text}</g>', f'<style>.s{{transform: scale(.4, .4)}}</style><g class="s">{text}</g>', text.replace("<text", '<text style="transform:SCALE(0.4)"'),
                     f'<g style="transform:scale(.4)" transform="scale(1)">{text}</g>', f'<g transform="scale(.8)"><g style="transform:translate(5px,3px) scale(.5)">{text}</g></g>',
                     f'<g style="transform:matrix(.4,0,0,.4,9,9)">{text}</g>'):
            with self.subTest(body=body):
                self.assertEqual(self.own_warnings(body), [small])
        unplaced = self.UNPLACED.format("'small one'")
        for transform in ("rotate(9deg) scaleY(.4)", "translate(10%) scale(.4)"):
            with self.subTest(transform=transform):
                self.assertEqual(self.own_warnings(f'<g style="transform:{transform}">{text}</g>'), [small, unplaced])
        for body in (f'<g transform="scale(.1)" style="transform:none">{text}</g>', f'<g style="transform:scale(.4)"><g style="transform:scale(2.5)">{text}</g></g>',
                     f'<g style="transform:scale(.4)"><rect width="9" height="9" fill="#ffffff"/></g>{text}',
                     f'<g style="transform:scale(1.5);transform-origin:0 0">{text}</g>', f'<g style="zoom:1;scale:none">{text}</g>'):
            with self.subTest(body=body):
                self.assertEqual(self.own_warnings(body), [])
        for body in (f'<g style="transform:scaleX(.9)">{text}</g>', f'<g transform="scale(-1)">{text}</g>',
                     f'<g style="transform:rotate(.1turn) translate(calc(1px + 2em)) skewX(5deg)">{text}</g>', f'<g style="translate:5px;rotate:5deg;transform-box:fill-box">{text}</g>',
                     f'<g style="transform:rotate(5deg);transform-origin:center">{text}</g>'):
            with self.subTest(body=body):  # The size is right. Only the place is not known.
                self.assertEqual(self.own_warnings(body), [unplaced])
        x, y, right, bottom = self.lines(text)[0][:4]
        for transform, dx, dy, scale in (("translate(30px, 5px)", 30, 5, 1), ("translate(30)", 30, 0, 1), ("translateX(30px) translateY(7px)", 30, 7, 1),
                                         ("translate(10px,20px) scale(2)", 10, 20, 2)):
            for body in (f'<g style="transform:{transform}">{text}</g>', f'<style>.a{{transform:{transform}}}</style><g class="a" transform="translate(99 99)">{text}</g>'):
                with self.subTest(body=body):
                    self.assertEqual(self.lines(body), [(*(round(v, 2) for v in (dx + x * scale, dy + y * scale, dx + right * scale, dy + bottom * scale)), "small one", 18 * scale)])

    def test_what_changes_a_text_and_is_not_read_is_named_once(self):
        text = '<text x="20" y="60" fill="#1f2328" font-size="9">Text</text>'
        tail = " not read, so the size check may miss a text. Set the size with font-size, or with a plain scale(2) in transform."
        for style, name in (("transform:scale(50%)", 0), ("transform:scale(var(--a))", 0), ("transform:scale3d(1,1,1)", 0), ("zoom:2", 0), ("scale:.5 .5", 0), ("transform:var(--b) translate(1px)", 0)):
            for body in (f'<g style="{style}">{text}{text}</g>', f'<style>.a{{{style}}}</style><g class="a">{text}</g>', text.replace("<text", f'<text style="{style}"')):
                with self.subTest(body=body):  # The size is not known, so nothing else is said about it.
                    self.assertEqual(self.own_warnings(body), [f"Warning: {style!r} is{tail}"])
        big = text.replace('"9"', '"18"')
        for body, names in ((f'<g transform="scale(2)" transform-origin="center">{big}</g>', "'transform-origin:center' is"),
                            (f'<g style="transform:scale(2);transform-origin:20px 30px">{big}</g>', "'transform-origin:20px 30px' is"),
                            (f'<g style="transform:scale(2);transform-box:fill-box">{big}</g>', "'transform-box:fill-box' is"),
                            (big.replace("<text", '<text textLength="90" lengthAdjust="spacingAndGlyphs"'), "'textLength' is"),
                            (big.replace("Text", '<tspan textLength="90" lengthAdjust="spacingAndGlyphs">Text</tspan>'), "'textLength' is"),
                            (f'<g style="zoom:2">{big}</g><g style="scale:2">{big}</g>', "'zoom:2', 'scale:2' are")):
            with self.subTest(body=body):
                found = self.own_warnings(body)
                self.assertEqual(found[0], f"Warning: {names}{tail}")
                self.assertEqual(found[1:], [] if "zoom" in body or "textLength" in body else [self.UNPLACED.format("'Text'")])
        self.assertEqual(self.lines(f'<g transform="scale(2)" transform-origin="center">{big}</g>'), [])  # The place is not known either.
        spaced = big.replace("<text", '<text textLength="90"')  # The letters keep their size, only the space between them changes.
        self.assertEqual((self.own_warnings(spaced), self.lines(spaced)), ([], []))
        self.assertEqual(self.own_warnings(f'<g transform="rotate(9)">{spaced}</g>'), [self.UNPLACED.format("'Text'")])
        for body in (f'<g style="zoom:2"><rect width="9" height="9" fill="#ffffff"/></g>{big}', f'<g style="zoom:2;display:none">{big}</g>', f'<defs style="scale:2">{big}</defs>'):
            with self.subTest(body=body):  # No text is concerned.
                self.assertEqual(self.own_warnings(body), [])

    def test_text_that_is_not_shown_does_not_count(self):
        old, new = '<text x="20" y="60" font-size="8"{}>old</text>', '<text x="20" y="60" font-size="18" fill="#1f2328">new</text>'
        rules = "<style>.h{display:none} .v{visibility:hidden} .s{visibility:visible}</style>"
        for hidden in ('display="none"', 'style="display:none"', 'class="h"', 'visibility="hidden"', 'style="visibility:hidden"', 'class="v"', 'visibility="collapse"',
                       'display="inline" style="display: NONE !important"'):
            for body in (f"<g {hidden}>{old.format('')}</g>", f"<g {hidden}><g><path d=\"M0 0L9 9L0 9z\"/>{old.format('')}</g></g>", old.format(f" {hidden}"),
                         f'<text x="20" y="60" font-size="8"><tspan {hidden}>old</tspan></text>', f'<defs><g id="k" {hidden}>{old.format("")}</g></defs><use href="#k"/>',
                         f'<g {hidden}><text x="20" y="60" font-size="2vw">old</text></g>'):
                with self.subTest(body=body):
                    self.assertEqual(self.own_warnings(rules + body + new), [])
        for shown in ('visibility="visible"', 'class="s"', 'style="visibility:visible"'):
            for body in (f'<g class="v">{old.format(" " + shown)}</g>', f'<text class="v" x="20" y="60" font-size="8">not<tspan x="20" {shown}>old</tspan></text>'):
                with self.subTest(body=body):
                    found = self.own_warnings(rules + body.replace('font-size="8"', 'font-size="8" fill="#1f2328"') + new)
                    self.assertEqual(found, ["Warning: 1 of 2 texts are " + self.SMALL.format(8 * 358 / 640).replace("small one", "old"), "Warning: 'old' and 'new' overlap."])
        self.assertEqual(len(self.own_warnings(f'{rules}<g class="h">{old.format(" display=" + chr(34) + "inline" + chr(34))}</g>{new}')), 0)  # It stays away.
        wide = core.text_width("ab ", 20)
        self.assertEqual(self.lines('<text x="20" y="60" font-size="20"><tspan visibility="hidden">ab </tspan>cd<tspan visibility="hidden" dy="9">ab</tspan></text>'),
                         [(round(20 + wide, 2), 44.8, round(20 + wide + core.text_width("cd", 20), 2), 64, "cd", 20)])  # A hidden text keeps its room.
        self.assertEqual(self.lines('<text x="20" y="60" font-size="20"><tspan display="none">ab </tspan>cd</text>'), [(20, 44.8, round(20 + core.text_width("cd", 20), 2), 64, "cd", 20)])
        self.assertEqual(self.own_warnings('<rect width="60" height="60" visibility="hidden"/><text x="20" y="40" font-size="20" fill="#1f2328">Not in a box</text>'), [])
        arrow = '<g display="none"><marker id="a"><path d="M0 0L9 9L0 9z"/></marker></g><path d="M0 0H9" fill="none" marker-end="url(#a)"/>'
        self.assertEqual(len(self.own_warnings(arrow)), 1)  # Its head is still drawn, in black.

    def test_the_parts_of_a_style_sheet(self):
        text = '<text x="20" y="60" fill="#1f2328">Text</text>'
        for style in ("text::after{content:'}'} text{font-size:20px}", "a{b:'/*'} text{font-size:20px} a{b:'*/'}", "a{b:\"it's /*\"} text{font-size:20px} /* \"*/", "text{content:'; font-size:9px';font-size:20px}",
                      "text{font-size:20px", "g{};\n text{font-size:20px} ;", "text{font-size:9px} text{font-size:20px /* } */;}"):
            with self.subTest(style=style):
                self.assertEqual([w for w in self.own_warnings(f"<style>{style}</style>{text}", 'viewBox="0 0 640 300" font-size="9"') if "::after" not in w], [])
        for style, size in (("font:600 .5em x", 9), ("font:18px/1 a, b", 18), ("font:18px / 1.4 a", 18), ("font:bold 1.50em 'A 9px b'", 27), ("font:18px", 16), ("font:600 18 a", 18)):
            with self.subTest(style=style):
                self.assertEqual(svg_drawing.read_drawing(ET.fromstring(wrap_svg(f'<g font-size="{16 if size == 16 else 18}">{text.replace("<text", f"<text style={chr(34)}{style}{chr(34)}")}</g>')))["sizes"],
                                 [(size, "Text")])


# --- 8. Safe files -----------------------------------------------------------------------------------------------
class SafeSvg(unittest.TestCase):
    def test_unsafe_content_is_refused(self):
        cases = {
            "<script>x</script>": "<script>", "<g><SCRIPT/></g>": "<script>", "<foreignObject/>": "<foreignobject>", "<iframe/>": "<iframe>",
            '<rect onclick="x"/>': "attribute: onclick", '<g ONLOAD="x"/>': "attribute: ONLOAD",
            '<a href="javascript:x"/>': "attribute: href", '<a href=" java&#10;script:x"/>': "attribute: href", '<a xlink:href="JavaScript:x"/>': "attribute: ",
            '<image href="https://example.com/a.png"/>': "from outside", '<image xlink:href="http://example.com/a.png"/>': "from outside",
            '<use href="other.svg#a"/>': "from outside", '<image href="//example.com/a.png"/>': "from outside", '<a href="data:text/html,x"/>': "must begin with",
            '<rect fill="url(http://example.com/a.svg#b)"/>': "from outside", '<rect style="fill:url( \'https://example.com/a\')"/>': "from outside",
            "<style>rect{fill:url(http://example.com/a)}</style>": "style loads", "<style>@import 'a.css';</style>": "style loads",
            "<style>@font-face{src:url( \"https://example.com/f.woff\")}</style>": "style loads",
        }
        for body, message in cases.items():
            with self.subTest(body=body), self.assertRaisesRegex(ValueError, re.escape(message)):
                core.verify_github_safe_svg(wrap_svg(body))
        for head in ('<!doctype svg [<!ENTITY a "b">]>', '<!DOCTYPE svg [<!ENTITY a SYSTEM "file:///etc/passwd">]>'):
            with self.subTest(head=head), self.assertRaisesRegex(ValueError, "DOCTYPE or ENTITY"):
                core.verify_github_safe_svg(head + wrap_svg(""))
        for text, message in (("<svg", "Not valid XML"), ("<svg/>", "SVG namespace"), ('<html xmlns="http://www.w3.org/1999/xhtml"/>', "SVG namespace")):
            with self.assertRaisesRegex(ValueError, message):
                core.verify_github_safe_svg(text)

    def test_hidden_ways_to_load_or_run_something(self):
        where = "https://example.com/a"
        cases = {
            "The SVG style loads something from outside": [
                f"<style>@\\69mport '{where}';</style>", f"<style>@i\\mport '{where}';</style>", f"<style>@\\000069mport '{where}';</style>",
                f"<style>@&#92;69 mport '{where}';</style>", f"<style>@im<!-- x -->port '{where}';</style>", f"<style><desc/>@import '{where}';</style>",
                f"<style>@im<g>x</g>port '{where}';</style>", f"<style><![CDATA[@IMPORT/**/'{where}';]]></style>", f"<style>text{{fill:u\\72l({where}#x)}}</style>",
                f"<style>a{{b:'/*'}} g{{fill:url({where})}} a{{b:'*/'}}</style>", f'<style>g{{fill:url("\\\n{where}")}}</style>',
                f"<style>g{{background:-webkit-im\\61ge-set('{where}' 1x)}}</style>", "<style>g{mask:url(data:image/svg+xml,x#m)}</style>",
                "<style>g{mask:url(data:text/html,x)}</style>"],
            "The SVG loads something from outside": [
                f'<rect style="fill:u\\72l({where}#x)"/>', f'<rect fill="u\\72l({where}#x)"/>', '<g mask="url(\\22 #a)"/>', f'<g fill="url(#a) url({where})"/>',
                f'<g cursor="url({where}),auto"/>', f'<rect><set attributeName="fill" to="url({where}#p)"/></rect>',
                f'<rect><animate attributeName="mask" values="none;url({where}#p)"/></rect>', '<use href="data:image/svg+xml;base64,AAAA#x"/>',
                f'<use href="{where}#a"/>', f'<feImage href="{where}"/>', f'<linearGradient xlink:href="{where}#a"/>', '<image href="\\\\example.com\\a"/>',
                f'<a href="#a" ping="{where}"/>', f'<math xmlns="http://www.w3.org/1998/Math/MathML" href="{where}"/>'],
            "Forbidden SVG attribute: ": [f'<g xml:base="{where}"><use href="#a"/></g>', '<animate onend="x"/>', '<g onfocusin="x"/>', '<a href="java&#9;script:x"/>',
                                          '<a><animate attributeName="x" values="#a;javascript:x"/></a>'],
            "Forbidden GitHub SVG element: <script>": ['<x:script xmlns:x="urn:x"/>'],
            "The SVG holds the HTML element <": [f"<h:{tag}/>" for tag in ("p", f'img srcset="{where} 1x"', f'meta http-equiv="refresh" content="0;url={where}"',
                                                                           f'body background="{where}"', "style")],
            "in the SVG must begin with https://, http://, mailto: or #": ['<a href="vbscript:x"/>', '<a href="file:///c:/x"/>', '<a href="data:image/svg+xml,x"/>', '<a href="page.html"/>'],
        }
        for message, bodies in cases.items():
            for body in bodies:
                with self.subTest(body=body), self.assertRaisesRegex(ValueError, re.escape(message)):
                    core.verify_github_safe_svg(wrap_svg(body, 'xmlns:h="http://www.w3.org/1999/xhtml"'))

    def test_a_doctype_without_definitions_is_accepted(self):
        svg11 = '<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN"\n "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">'
        for head in ("<!DOCTYPE svg>", svg11, f'<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n{svg11}\n<!-- Generated by graphviz -->\n'):
            with self.subTest(head=head):
                self.assertTrue(core.verify_github_safe_svg(head + wrap_svg("")))
        message = "The SVG has a DOCTYPE or ENTITY declaration that defines or loads something. Remove it: a drawing works without"
        for head in ('<!DOCTYPE svg [<!ENTITY a "b">]>', f'{svg11[:-1]} [<!ENTITY a "b">]>', "<!DOCTYPE svg []>", '<!DOCTYPE svg SYSTEM "https://example.com/a.dtd">',
                     '<!-- <!DOCTYPE svg> --><!DOCTYPE svg [<!ENTITY a "b">]>'):
            with self.subTest(head=head), self.assertRaises(ValueError) as caught:
                core.verify_github_safe_svg(head + wrap_svg(""))
            self.assertEqual(str(caught.exception), message)
        # Browsers know the names of HTML in such a file: &lpar; is a parenthesis.
        with self.assertRaisesRegex(ValueError, "Not valid XML: undefined entity: line 2"):
            core.verify_github_safe_svg(svg11.replace("SVG 1.1", "XHTML 1.0 Strict") + wrap_svg('<g style="fill:url&lpar;https://example.com/a)"/>'))

    def inner(self, svg, head="data:image/svg+xml;base64,"):
        """An <image> that holds an SVG in its address."""
        return f'<image href="{head}{base64.b64encode(svg.encode()).decode() if "64" in head else quote(svg)}"/>'

    def test_an_svg_inside_the_svg_is_checked_too(self):
        good, bad = wrap_svg('<rect fill="#ffffff"/>'), wrap_svg("<script>x</script>")
        load = wrap_svg('<image href="https://example.com/a.png"/>')
        for head in ("data:image/svg+xml;base64,", "data:image/svg+xml,", "DATA: image/SVG+xml ; charset=utf-8 ; BASE64 ,", "data:image/svg+xml;utf8,"):
            with self.subTest(head=head):
                self.assertTrue(core.verify_github_safe_svg(wrap_svg(self.inner(good, head))))
                for svg, message in ((bad, "In an SVG inside the SVG: Forbidden GitHub SVG element: <script>"), (load, "In an SVG inside the SVG: The SVG loads something from outside: ")):
                    for body in (self.inner(svg, head), self.inner(svg, head).replace("href", "xlink:href"), self.inner(svg, head).replace("image ", "feImage ", 1),
                                 self.inner(wrap_svg(self.inner(svg, head)))):
                        with self.assertRaisesRegex(ValueError, re.escape(message)):
                            core.verify_github_safe_svg(wrap_svg(body))
        plain = "data:image/svg+xml," + bad.replace("<title>T</title><desc>D</desc>", "").replace('"', "'").replace("<", "&lt;")
        for address in (plain, plain.replace("script", "scr&#10;ipt"), plain + "#view"):  # A browser takes out line breaks and what follows a #.
            with self.subTest(address=address), self.assertRaisesRegex(ValueError, "<script>"):
                core.verify_github_safe_svg(wrap_svg(f'<image href="{address}"/>'))
        for spaces in ("", " ", "  "):  # Browsers accept base64 with line breaks and without the = at the end.
            self.assertTrue(core.verify_github_safe_svg(wrap_svg(self.inner(good + spaces).replace("base64,", "base64,\n ").replace('="/>', '"/>').replace('="/>', '"/>'))))
        for address in ("data:image/svg+xml;base64,A", "data:image/svg+xml;base64,PHN2Zz4*", "data:image/svg+xml;base64,H4sIAAAA", "data:image/svg+xml,%ff"):
            with self.subTest(address=address), self.assertRaisesRegex(ValueError, "An SVG inside the SVG cannot be decoded. Write it as UTF-8 in base64"):
                core.verify_github_safe_svg(wrap_svg(f'<image href="{address}"/>'))
        for address in ("data:image/svg+xml", "data:image/svg+xml;base64,AAAA"):
            with self.subTest(address=address), self.assertRaisesRegex(ValueError, "In an SVG inside the SVG: Not valid XML"):
                core.verify_github_safe_svg(wrap_svg(f'<image href="{address}"/>'))

    def test_the_depth_of_inner_svgs_has_a_limit(self):
        svg = wrap_svg("")
        for _ in range(3):
            svg = wrap_svg(self.inner(svg))
        self.assertTrue(core.verify_github_safe_svg(svg))
        with self.assertRaisesRegex(ValueError, "more than 3 pictures inside each other. Draw them in one SVG"):
            core.verify_github_safe_svg(wrap_svg(self.inner(svg)))

    def test_harmless_attributes_and_links_are_accepted(self):
        for body in ('<g aria-label="image (left): before"/>', '<g data-name="src(main)" id="url(a)" class="src(a)"/>', '<g one="1"/>', '<g aria-label="javascript: the good parts"/>',
                     '<a href="https://example.com/"/>', '<a xlink:href="http://example.com/"/>', '<a href="mailto:a@example.com"/>', '<a href="#a"/>',
                     "<style>@font-face{src:url('data:font/woff2;base64,AA')}</style>",
                     "<style>@font-face{src:url(data:application/x-font-woff;base64,AA)} g{background:url(data:image/png;base64,AA)}</style>", '<rect><set attributeName="fill" to="url(#a)"/></rect>'):
            with self.subTest(body=body):
                self.assertTrue(core.verify_github_safe_svg(wrap_svg(body)))

    def test_internal_references_are_accepted(self):
        for body in ('<use href="#a"/>', '<use xlink:href="#a"/>', '<rect fill="url(#a)"/>', "<rect fill=\"url('#a')\"/>", '<rect style="fill: url( #a )"/>',
                     '<image href="data:image/png;base64,AAAA"/>', "<style>rect{fill:url(#a)}</style>", "<style>@media (x){rect{fill:red}}</style>",
                     "<text>javascript is a word, url(http://example.com) too</text>", "<!-- <script> in a comment -->"):
            with self.subTest(body=body):
                self.assertTrue(core.verify_github_safe_svg(wrap_svg(body)))

    def refused(self, body):
        """What the message names, or None for a drawing that is accepted."""
        try:
            core.verify_github_safe_svg(wrap_svg(body))
        except ValueError as exc:
            found = re.fullmatch(r"The SVG (?:style )?loads something from outside: (['\"])(.{1,60})\1(?: in (?:style|values))?", str(exc), re.S)
            self.assertIsNotNone(found, str(exc))
            return found[2]
        return None

    def test_comments_and_texts_of_css_load_nothing(self):
        where = "https://example.com/a"
        for css in (f"/* icons from url({where}) */ text{{fill:#1f2328}}", 'text::after{content:"src(x)"}', f"text::after{{content:'url({where}) @import'}}", f"/* it's */ a{{b:'x'}} /* url({where}) \" */",
                    f"a{{b:'/*'}} g{{fill:url(#a)}} a{{b:'*/ url({where})'}}", f"/* \" */ a{{b:\"url({where}) /* '\"}}", "g{fill:url( '#a' )} /* @import 'x' */", "/**/", "/***/a{b:''}",
                    f"@font-face{{src:url(data:font/woff2;base64,AA//)}} /* image({where}) */"):
            with self.subTest(css=css):
                self.assertIsNone(self.refused(f"<style>{css}</style>"))
                self.assertIsNone(self.refused(f'<g style="{css.replace(chr(34), "&quot;")}"/>'))

    def test_a_comment_or_a_text_of_css_does_not_hide_the_other(self):
        where = "https://example.com/a"
        load = f"g{{fill:url({where})}}"
        for css in (f"a{{b:'/*'}} {load} a{{b:'*/'}}", f'a{{b:"/*"}} {load} /* "*/', f"/* ' */ {load} /* ' */", f'/* " */ {load} a{{b:"x"}}', f"/* '/* */ {load} /* ' */", f"a{{b:\"'\"}} {load} a{{b:\"'\"}}",
                    f"/*/ {where} */ {load}", f"/* \\*/ {load} /* */", f"a{{b:'\\'}} {load} a{{b:'}}", f"a{{b:\\'}} {load} a{{b:\\'}}", f"a{{b:'x\n}} {load} a{{b:'}}", f"a{{b:'x}} {load}", f"/* x {load}",
                    f"a{{b:url(/*)}} {load} /* */", f"a{{b:url(#/*)}} {load} /* */", f"a{{b:url(#')}} {load} a{{b:'x'}}", f"a{{b:xurl(#/*)' */ {load} /* '*/}}", f"a{{b:#url(#')}} {load} a{{b:'}}",
                    f"g{{fill:url(/* */ {where})}}", f"g{{fill:url( '{where}')}}", f"g{{fill:url('/**/{where}')}}", f"g{{fill:url({where}"):
            with self.subTest(css=css):
                self.assertRegex(self.refused(f"<style>{css}</style>") or "accepted", r"\Aurl\(")
                self.assertRegex(self.refused(f'<g style="{css.replace(chr(34), "&quot;").replace(chr(10), "&#10;")}"/>') or "accepted", r"\Aurl\(")
        for css in (f"/* ' */@import '{where}';/* ' */", f"a{{b:'/*'}}@import/* */'{where}'", f"a{{b:'*/'}} g{{mask:image-set('{where}' 1x)}}", f"/*'*/g{{mask:-webkit-image-set(/*'*/'{where}' 1x)}}",
                    f"/* */g{{mask:src('{where}')}}", f"/* */g{{mask:image('{where}')}}", f"g{{mask:a\\\nsrc('{where}')}}"):
            with self.subTest(css=css):
                self.assertIsNotNone(self.refused(f"<style>{css}</style>"))
        # An animation cuts its list of values at every semicolon first, so a text cannot reach over one.
        self.assertIsNotNone(self.refused(f"<rect><animate attributeName='mask' values=\"'; url({where}); '\"/></rect>"))
        self.assertIsNone(self.refused("<rect><animate attributeName='mask' values=\"none; url(#a)\"/></rect>"))

    def test_the_address_of_a_namespace_loads_nothing(self):
        name, where = "http://www.w3.org/2000/svg", "https://example.com/a"
        for css in (f"@namespace svg url({name});", f"@namespace url({name});", f"@namespace svg url( '{name}' );", f'@namespace url("{name}");', f'@namespace "{name}";', f"@namespace svg'{name}';",
                    f"@NameSpace svg URL({name})", f" /* url({where}) */ @namespace/**/svg/* ; */url({name}) /***/ ;", f"@charset \"utf-8\";\n@namespace url({name});\n@namespace x\nurl({name});",
                    f"@namespace s\\76 g url(http\\:\\2f\\2fwww.w3.org\\));", f"@namespace a url('\\'{name}');", "@namespace url();", f"@namespace é url({name});"):
            for after in ("", " svg|g{fill:url(#a)}") if css.endswith(";") else ("",):
                with self.subTest(css=css + after):
                    self.assertIsNone(self.refused(f"<style>{css}{after}</style>"))
        load = f"g{{fill:url({where})}}"
        for css in (f"@namespace url({name}); {load}", f"@namespace url({name});@import '{where}';", f"@namespace url({name});@import url({where});", f"@namespace url({name}) {load}",
                    f"@namespace url({name})\n@import '{where}';", f"@namespace{{{load}}}", f"@namespace svg {{ {load} }}", f"@namespace url({name}) url({where});", f"@namespace a/*;*/{load};",
                    f"@namespace a url({name}/* ); */ {load} /* */;", f"/* */ {load} /* */ @namespace url({name});", f"@namespace a '\\'; {load} a{{b:'x'}}", f"@namespace a '; {load}",
                    f"@namespace a \"x\"; {load} /* \";*/", f"@namespace a url(x\\); {load}", f"@namespace a url(\"x\n); {load}", f"@namespaces url({where});", f"@font-face{{src:url({where})}}",
                    f"@namespace url({name});g{{mask:image-set('{where}' 1x)}}", f"@namespace a;{load}", f"/* @namespace */{load}", f"'@namespace'url({where});"):
            with self.subTest(css=css):
                self.assertIsNotNone(self.refused(f"<style>{css}</style>"))
        self.assertIsNotNone(self.refused(f'<g style="@namespace url({where});"/>'))

    def test_random_style_sheets_with_and_without_a_load(self):
        chance = random.Random(14)
        quiet = ["/* {} */", "/*'{}*/", '/*"{}*/', "/*/{}*/", "a{{b:'{}'}}", 'a{{b:"{}"}}', "a{{b:'/*{}'}}", "a{{b:'*/{}'}}", 'a{{b:"\'{}"}}', "a{{b:'\"{}'}}", "a{{fill:url(#a)}}", "a{{fill:url('#a')}}", " ", "a{{b:c}}"]
        loads = ["url(x.png)", "url( x)", "image(x)", "src(x)", "@import", "URL(//x)"]
        for _ in range(4000):
            parts = [chance.choice(quiet).format(chance.choice(loads)) for _ in range(chance.randint(1, 6))]
            css = "".join(parts)
            self.assertEqual(core.css_loads(css), "", css)
            load = chance.choice(["g{fill:url(x.png)}", "g{fill:url('x.png')}", 'g{fill:url( "x.png")}', "@import 'x';", "g{mask:image-set('x' 1x)}"])
            parts.insert(chance.randint(0, len(parts)), load)
            self.assertNotEqual(core.css_loads("".join(parts)), "", parts)

    def test_the_message_names_what_was_found(self):
        long = "https://example.com/" + "a" * 90
        for body, message in ((f"<style>text{{fill:red}} g{{fill: url({long})}}</style>", f"The SVG style loads something from outside: {('url(' + long)[:60]!r}"),
                              ("<style>g{mask:URL( 'x.svg#a' );fill:red}</style>", "The SVG style loads something from outside: \"URL( 'x.svg#a' )\""),
                              ("<style>@import\n 'a.css'; g{}</style>", "The SVG style loads something from outside: \"@import 'a.css'\""),
                              (f'<g style="{"stroke:red;" * 20}fill:u\\72l(b.svg)"/>', "The SVG loads something from outside: 'url(b.svg)' in style"),
                              ('<g fill="url(#a) url(b.svg)"/>', "The SVG loads something from outside: 'url(b.svg)' in fill"),
                              ('<use href="b.svg#a"/>', "The SVG loads something from outside: href='b.svg#a'")):
            with self.subTest(body=body), self.assertRaises(ValueError) as caught:
                core.verify_github_safe_svg(wrap_svg(body))
            self.assertEqual(str(caught.exception), message)

    def test_long_drawings_are_checked_in_linear_time(self):
        for part in ("/*", "url(", "url( ", "'", "\"'", "\\", "\\\n", " ", "a", "a{", "url(#a", "url(data:application/", "src", "@", "/", "-image"):
            text = part * (150000 // len(part))
            for css in (text, f"url({text}", f"'{text}"):
                with self.subTest(part=part, css=css[:9]):
                    start = time.perf_counter()
                    core.css_loads(css)
                    core._CSS_NAMESPACES.sub("", f"@namespace {css}")
                    svg_canvas.dates_or_times([css])
                    self.assertLess(time.perf_counter() - start, 3)  # Well below 0.2 s. With a square of the length it is minutes.
        for address in ("'{}' x;", "'{}", "url({} x);", "x{} 'a' x;"):
            with self.subTest(address=address):  # A space behind an escape can be read in one way only.
                start = time.perf_counter()
                self.assertIsNone(core._CSS_NAMESPACES.match("@namespace " + address.format("\\20 " * 5000)))
                self.assertLess(time.perf_counter() - start, 3)

    def test_less_common_ways_to_load_something(self):
        cases = ['<?xml version="1.0"?><?xml-stylesheet href="https://example.com/a.css"?>' + wrap_svg(""),
                 wrap_svg('<style>rect{mask-image:image-set("https://example.com/a.png" 1x)}</style>'),
                 wrap_svg('<use href="#a"><set attributeName="href" to="https://example.com/a.svg#b"/></use>')]
        for text in cases:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "outside"):
                core.verify_github_safe_svg(text)


if __name__ == "__main__":
    unittest.main()
