"""Inspect SVG geometry, labels and foreground contrast without a browser."""
import importlib.util
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

SCRIPT = Path(__file__).resolve().parents[1] / "plugins/md-viz/skills/md-viz/scripts/svg_chart.py"
module = importlib.util.spec_from_file_location("chart_accuracy", SCRIPT)
chart = importlib.util.module_from_spec(module)
module.loader.exec_module(chart)


def render(kind, **spec):
    svg, _, _ = chart.RENDERERS[kind](spec)
    return ET.fromstring(svg)


def items(*values):
    return [{"label": str(i), "value": value} for i, value in enumerate(values)]


def luminance(color):
    def linear(channel):
        x = channel / 255
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    red, green, blue = map(linear, bytes.fromhex(color[1:]))
    return red * 0.2126 + green * 0.7152 + blue * 0.0722


class ChartAccuracyTests(unittest.TestCase):
    def assert_contrast(self, foreground, background):
        low, high = sorted(map(luminance, (foreground, background)))
        self.assertGreaterEqual((high + 0.05) / (low + 0.05), 4.5, (foreground, background))

    def test_signed_bars_share_a_zero_axis_and_scale(self):
        for orientation, pos, length in (("horizontal", "x", "width"), ("vertical", "y", "height")):
            with self.subTest(orientation=orientation):
                root = render("bar", orientation=orientation, items=items(100, 0, -30))
                bars = [r for r in root.findall("{*}rect")[2:] if r.get("fill") in chart.NEON]
                positive, zero, negative = bars
                axis = float(root.findall("{*}line")[-1].get(pos + "1"))
                self.assertEqual(float(zero.get(length)), 0)
                self.assertEqual(float(zero.get(pos)), axis)
                before, after = (negative, positive) if pos == "x" else (positive, negative)
                self.assertAlmostEqual(float(before.get(pos)) + float(before.get(length)), axis, delta=0.11)
                self.assertEqual(float(after.get(pos)), axis)
                self.assertAlmostEqual(float(negative.get(length)) / float(positive.get(length)), 0.3, places=3)

    def test_all_zero_bars_are_empty(self):
        for orientation, dimension in (("vertical", "height"), ("horizontal", "width")):
            root = render("bar", orientation=orientation, items=items(0, 0))
            bars = [r for r in root.findall("{*}rect")[2:] if r.get("fill") in chart.NEON]
            self.assertEqual([float(b.get(dimension)) for b in bars], [0, 0])

    def test_donut_uses_closed_circle_for_single_positive_slice(self):
        for values in ((100,), (100, 0), (0, 100, 0)):
            root = render("donut", items=items(*values))
            self.assertEqual(len(root.findall("{*}circle")), 1)
            self.assertFalse(root.findall("{*}path"))
            self.assertIn("100 (100.0%)", [t.text for t in root.findall("{*}text")])
        for values in ((0, 0), (100, -30)):
            with self.assertRaises(ValueError):
                render("donut", items=items(*values))

    def test_heatmap_rejects_incomplete_or_overlong_rows(self):
        for matrix in ([[80, 90, 1000], [60]], [[80], [60]], [[1, 2]], ["12", "34"]):
            with self.subTest(matrix=matrix), self.assertRaises(ValueError):
                render("heatmap", rows=["East", "West"], columns=["Jan", "Feb"], matrix=matrix)

    def test_series_lengths_must_match_axis(self):
        for kind, axis in (("line", "x"), ("radar", "axes")):
            for values in ([1, 2], [1, 2, 3, 4], "123"):
                with self.subTest(kind=kind, values=values), self.assertRaises(ValueError):
                    render(kind, **{axis: ["A", "B", "C"]}, series=[{"values": values}])

    def test_invalid_numeric_values_are_not_drawn(self):
        for invalid in (None, False, float("nan"), float("inf"), "-Infinity", "1e999"):
            cases = {
                "bar": {"items": items(1, invalid)},
                "donut": {"items": items(1, invalid)},
                "waterfall": {"items": items(1, invalid)},
                "line": {"x": [1, 2], "series": [{"values": [1, invalid]}]},
                "radar": {"axes": ["A", "B", "C"], "series": [{"values": [1, invalid, 2]}]},
                "sankey": {"links": [{"source": "a", "target": "b", "value": invalid}]},
                "heatmap": {"rows": ["a"], "columns": ["b"], "matrix": [[invalid]]},
            }
            for kind, spec in cases.items():
                with self.subTest(kind=kind, value=invalid), self.assertRaises(ValueError):
                    render(kind, **spec)

    def test_zero_denominators_are_handled_before_drawing(self):
        with self.assertRaises(ValueError):
            render("radar", axes=["A", "B", "C"], series=[{"values": [0, 0, 0]}], max=0)
        with self.assertRaises(ValueError):
            render("sankey", links=[{"source": "Orders", "target": k, "value": v}
                                    for k, v in (("On time", 110), ("Late", 0))])

    def test_heatmap_contrast_at_every_percentage(self):
        root = render("heatmap", rows=["Zone"], columns=list(range(101)), matrix=[list(range(101))])
        cells = root.findall("{*}rect")[2:]
        labels = root.findall("{*}text")[-101:]
        self.assertEqual(len(cells), 101)
        for i, (cell, label) in enumerate(zip(cells, labels)):
            self.assertEqual(label.text, str(i))
            self.assert_contrast(label.get("fill"), cell.get("fill"))

    def test_low_contrast_custom_accents_and_values_use_legible_ink(self):
        dark = "#101010"
        points = [dict(it, color=dark) for it in items(1, 2)]
        for kind in ("bar", "donut", "waterfall"):
            root = render(kind, items=points, accent=dark)
            for text in root.findall("{*}text"):
                self.assert_contrast(text.get("fill"), chart.BG)
        root = render("kpi", items=[dict(points[0], delta="-20%")], accent=dark)
        labels = {text.text: text.get("fill") for text in root.findall("{*}text")}
        self.assert_contrast(labels["1"], chart.PANEL)
        self.assert_contrast(labels["-20%"], chart.GRID)
        for gray in range(256):
            color = f"#{gray:02x}{gray:02x}{gray:02x}"
            self.assert_contrast(chart.pick_ink(color), color)


if __name__ == "__main__":
    unittest.main()
