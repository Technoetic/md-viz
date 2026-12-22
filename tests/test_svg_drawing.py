"""svg_drawing.py: which texts of a drawing can hardly be read, in the picture and on the page that shows it."""
from pathlib import Path
import sys
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "plugins/md-viz/skills/md-viz/scripts"))
import mdviz_core as core  # noqa: E402
import readme_check  # noqa: E402
import svg_chart as chart  # noqa: E402
import svg_drawing  # noqa: E402


def svg(body, attributes=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 300" font-size="20" {attributes}>'
            f"<title>T</title>{body}</svg>")


def text(fill, words="Start", more=""):
    return f'<text x="100" y="100" fill="{fill}" {more}>{words}</text>'


def rect(fill, more="", x=50, width=300):
    return f'<rect x="{x}" y="60" width="{width}" height="80" fill="{fill}" {more}/>'


class Contrast(unittest.TestCase):
    def test_contrast_of_wcag(self):
        for one, other, wanted in (("#000000", "#ffffff", 21), ("#777777", "#ffffff", 4.48),
                                   ("#ffffff", "#0000ff", 8.59), ("#123456", "#123456", 1)):
            self.assertAlmostEqual(core.contrast(one, other), wanted, places=2)
            self.assertAlmostEqual(core.contrast(other, one), wanted, places=2)


class ColorsOfTexts(unittest.TestCase):
    def inks(self, body, attributes=""):
        return svg_drawing.read_drawing(ET.fromstring(svg(body, attributes)))["inks"]

    def test_the_last_rectangle_before_the_text_lies_behind_it(self):
        ink = text("#111111")
        for body, behind in (
                (ink, "page"),
                (rect("#eeeeee") + ink, "#eeeeee"),
                (rect("#eeeeee") + rect("#dddddd") + ink, "#dddddd"),
                (rect("#eeeeee") + ink + rect("#dddddd"), "#eeeeee"),
                (rect("#eeeeee", x=300) + ink, "page"),
                (rect("none", 'stroke="#111111"') + ink, "page"),
                (f'<g transform="translate(400) scale(.5)">{rect("#eeeeee")}</g>{ink}', "page"),
                ('<circle cx="500" cy="100" r="40" fill="red"/>' + ink, "page"),
                (f'<svg x="40" y="50" width="320" height="100">{rect("#eeeeee", x=5, width=300).replace("60", "5")}</svg>{ink}', "#eeeeee"),
                ('<path d="M400 10h50v50h-50z" fill="red"/>' + ink, "page"),
                ('<path d="M400 10L450 10L450 280H400V200Z" fill="red"/>' + ink, "page"),
                ('<line x1="0" y1="95" x2="640" y2="95" stroke="red" stroke-width="2"/>' + ink, "page"),
                (f'<defs>{rect("red")}</defs>{ink}', "page")):
            with self.subTest(body=body):
                self.assertEqual(self.inks(body), [("Start", "#111111", behind)])

    def test_each_part_of_a_line_has_its_color(self):
        words = 'Start <tspan fill="#222222">and end</tspan>'
        inks = self.inks(rect("#eeeeee", x=50, width=95) + text("#111111", words))
        self.assertEqual(inks, [("Start", "#111111", "#eeeeee"), ("and end", "#222222", "page")])

    def test_a_shifted_baseline(self):
        low = '<rect x="50" y="102" width="300" height="20" fill="#eeeeee"/>'
        self.assertEqual(self.inks(low + text("#111111", more='dominant-baseline="hanging"'))[0][2], "#eeeeee")
        self.assertEqual(self.inks(low + text("#111111", more='dominant-baseline="ideographic"')), [])

    def test_nothing_is_said_when_a_color_is_not_known(self):
        ink = text("#111111")
        for body in (
                # Something else may lie behind the text.
                '<circle cx="120" cy="95" r="60" fill="#111111"/>' + ink,
                '<ellipse cx="120" cy="95" rx="60" ry="40" fill="#111111"/>' + ink,
                '<ellipse cx="120" cy="95" rx="60" fill="#111111"/>' + ink,
                '<polygon points="50,50 300,50 300,200 50,200" fill="#111111"/>' + ink,
                '<path d="M50 50H300V200H50Z" fill="#111111"/>' + ink,
                '<path d="M50 50h300v150h-300z" fill="#111111"/>' + ink,
                '<path d="m50 50 300 0 0 150-300 0z" fill="#111111"/>' + ink,
                '<path d="M20 95A80 80 0 0 1 180 95z" fill="#111111"/>' + ink,
                '<path d="M620 95A1 1 0 00100 95z" fill="#111111"/>' + ink,
                '<path d="M0 0Q9 9 9 9T300 300" fill="#111111"/>' + ink,
                '<line x1="0" y1="95" x2="640" y2="95" stroke="#111111" stroke-width="40"/>' + ink,
                '<image x="50" y="50" width="300" height="200" href="data:image/png;base64,AA"/>' + ink,
                '<image href="data:image/png;base64,AA"/>' + ink,
                rect("#eeeeee", 'transform="rotate(5)"') + ink,
                rect("#eeeeee", 'style="width:200px"') + ink,
                rect("#eeeeee", x=110, width=10) + ink,
                rect("#eeeeee", 'opacity=".5"') + ink,
                # A nested <svg> cuts the rectangle off, or nobody knows where.
                f'<svg x="300" y="100" width="100" height="100"><rect x="-300" y="-100" width="500" height="200" fill="#eeeeee"/></svg>{ink}',
                f'<svg width="calc(9px)" height="300"><rect width="500" height="300" fill="#eeeeee"/></svg>{ink}',
                f'<svg x="calc(9px)" width="500" height="300">{rect("#eeeeee")}</svg>{ink}',
                *(f'<style>.icon{{{css}}}</style><symbol id="s" viewBox="0 0 9 9"><rect width="9" height="9" fill="#111111"/></symbol>'
                  f'<svg class="icon" y="80" viewBox="0 0 9 9"><rect width="9" height="9" fill="#111111"/></svg>{ink}'
                  for css in ("width:24px;height:24px", "x:400px", "y:200px")),
                f'<symbol id="s" viewBox="0 0 9 9"><rect width="9" height="9" fill="#111111"/></symbol><use href="#s" style="width:24px"/>{ink}',
                # The outline of a text can lie behind another one.
                text("#ffffff", more='stroke="#ffffff" stroke-width="6"') + ink,
                text("#ffffff", more='stroke="#ffffff" transform="rotate(5)"') + ink,
                f'<g filter="url(#f)">{rect("#eeeeee")}</g>{ink}',
                # The text itself is not only its letters in one color.
                text("#111111", more='opacity=".5"'), text("#111111", more='stroke="#ffffff"'),
                text("#111111", more='transform="rotate(5)"'), text("#111111", more='writing-mode="vertical-rl"'),
                text("#111111", "\U0001f680"),
                # The drawing changes, or a part of it is not read.
                rect("#eeeeee") + ink + '<animate attributeName="fill" values="red;blue"/>',
                *(f"<style>{rule}{{fill:#ffffff}}</style>" + rect("#eeeeee", 'class="hot"') + ink
                  for rule in (".hot + text", "text:last-child", "text:nth-child(3)", "text:not(.a)", "@media print{text"))):
            with self.subTest(body=body):
                self.assertEqual(self.inks(body), [])
        self.assertEqual(self.inks(ink, 'style="background:#eeeeee"'), [])
        self.assertEqual(self.inks(text("#ffffff", more='stroke="#ffffff" dx="300"') + ink), [("Start", "#111111", "page")])

    def test_a_drawing_whose_size_is_not_known(self):
        body = '<rect width="100%" height="100%" fill="#eeeeee"/>' + text("#111111")
        for size, known in (('width="600" height="300"', True), ("", False), ('width="100%"', False), ('width="600" height="50%"', False),
                            ('style="width:600px;height:300px"', False), ('width="600" height="300" style="height:200px"', False)):
            with self.subTest(size=size):
                root = ET.fromstring(f'<svg xmlns="http://www.w3.org/2000/svg" font-size="20" {size}>{body}</svg>')
                self.assertEqual(svg_drawing.read_drawing(root)["inks"], [("Start", "#111111", "#eeeeee")] if known else [])

    def test_a_drawing_with_too_many_groups(self):
        with self.assertRaisesRegex(ValueError, "The SVG has too many groups inside each other"):
            self.inks("<g>" * 2000 + text("#111111") + "</g>" * 2000)

    def test_a_path_with_many_points_takes_no_time(self):
        way = "".join(f"L{n} {n}H{n}V{n}" for n in range(80000))
        started = time.perf_counter()
        self.inks(f'<path fill="#ffffff" d="M0 0{way}"/>' + text("#111111"))
        self.assertLess(time.perf_counter() - started, 4)

    def test_only_colors_that_are_known_for_sure_are_compared(self):
        page = "#0d1117"
        for color in ("black", "BLACK", "#000", "#000000ff", "rgb(0, 0, 0)", "#333", ""):
            found = svg_drawing.hard_to_read([("a", color, "page")], page)
            self.assertEqual([row[1:] for row in found], [("a", color or "black", page)])
            self.assertEqual(svg_drawing.hard_to_read([("a", "#ffffff", color)], "#ffffff"), [])
        for color in ("url(#g)", "rgba(0, 0, 0, .5)", "#0008", "navy", "currentColor", "var(--a)", "none"):
            self.assertEqual(svg_drawing.hard_to_read([("a", color, "page"), ("b", "#111111", color)], page), [])

    def test_the_limit_and_the_order(self):
        inks = [("a", "#949494", "page"), ("b", "#959595", "page"), ("c", "#cccccc", "page")]  # 3.03, 2.99 and 1.6 to 1
        self.assertEqual([row[1] for row in svg_drawing.hard_to_read(inks, "#ffffff")], ["c", "b"])


class OwnDrawing(unittest.TestCase):
    def warnings(self, body, *themes):
        drawing = chart.Drawing(svg(body))
        for theme in themes or ("light", "dark"):
            drawing.render(theme)
        return drawing.warnings

    def test_dark_text_in_the_dark_picture(self):
        for color in ("black", "#000", "#333", "rgb(51, 51, 51)"):
            with self.subTest(color=color):
                self.assertEqual(self.warnings(text(color) + text(color, "End", 'dy="40"')), [
                    f"'End' and 1 more can hardly be read in the dark picture: {color} on #0d1117 ({color} on #ffffff in your drawing). "
                    f"{color} is not a color of the light theme, so it stays the same. "
                    "Use #1f2328 for the text, on the page or on a light box such as #f6f8fa."])

    def test_the_warning_names_the_colors_of_the_drawing(self):
        """Also when the picture has a color of the other theme, as a box that shows a terminal."""
        for box, ink, dark in (("#1f2328", "#f0f6fc", "#f0f6fc"), ("#0d1117", "#ffffff", "#0d1117")):
            with self.subTest(box=box):
                self.assertEqual(self.warnings(rect(box) + text(ink)), [
                    f"'Start' can hardly be read in the dark picture: {dark} on {dark} ({ink} on {box} in your drawing). "
                    f"{dark} is not a color of the light theme, so it stays the same. Use #1f2328 for the text, on the page or on a light box such as #f6f8fa."])

    def test_the_light_picture_has_the_colors_of_the_drawing(self):
        for box, ink, page in (("#f6f8fa", "#FFF", ""), ("#F6F8FA", "rgb(255, 255, 255)", ""), ("", "white", "#ffffff"), ("#D1D9E0", "#f6f8fa", "")):
            with self.subTest(ink=ink):
                self.assertEqual(self.warnings((rect(box) if box else "") + text(ink), "light"), [
                    f"'Start' can hardly be read in the light picture: {ink} on {box or page}. "
                    "Use #1f2328 for the text, on the page or on a light box such as #f6f8fa."])

    def test_a_drawing_that_follows_the_advice_has_no_warning(self):
        found = self.warnings(rect("#1a7f37") + text("#1f2328"))
        self.assertEqual(len(found), 1)
        self.assertIn("#f0f6fc on #3fb950 (#1f2328 on #1a7f37 in your drawing). Use #1f2328 for the text", found[0])
        for behind in ("", rect("#f6f8fa"), *map(rect, core.THEMES["light"]["tints"])):
            self.assertEqual(self.warnings(behind + text("#1f2328")), [])

    def test_each_picture_and_each_color_has_its_warning(self):
        light, dark = "in the light picture: #d1d9e0 on #ffffff", "in the dark picture: #3d444d on #0d1117"
        found = self.warnings(text("#d1d9e0"))
        self.assertEqual([light in found[0], dark in found[1], len(found)], [True, True, 2])
        self.assertEqual(len(self.warnings(text("#d1d9e0"), "light")), 1)
        self.assertEqual(len(self.warnings(text("#333") + text("#222", more='dy="40"'))), 2)

    def test_light_text_on_a_box_that_stays_light(self):
        found = self.warnings(rect("#fffbe6") + text("#1f2328"))
        self.assertEqual(len(found), 1)
        self.assertIn("in the dark picture: #f0f6fc on #fffbe6 (#1f2328 on #fffbe6 in your drawing). #fffbe6 is not a color", found[0])

    def test_a_color_that_hides_no_text_keeps_the_old_message(self):
        found = self.warnings(rect("#336699", x=400, width=100) + text("#1f2328"))
        self.assertEqual(len(found), 1)
        self.assertIn("#336699 is not a color of the light theme, so it stays the same", found[0])

    def test_a_box_of_another_color_is_named_also_when_only_the_light_picture_is_hard_to_read(self):
        found = self.warnings(rect("#60d936") + text("white"))
        self.assertEqual(len(found), 2)
        self.assertIn("#60d936 is not a color of the light theme, so it stays the same in the dark picture", found[0])
        self.assertIn("in the light picture: white on #60d936. Use", found[1])

    def test_text_without_a_fill_has_one_warning(self):
        found = self.warnings('<text x="100" y="100">Start</text>')
        self.assertEqual(len(found), 1)
        self.assertIn("without a fill", found[0])


class PicturesOfAPage(unittest.TestCase):
    FILES = {"black.svg": text("#111111") + text("#444444", "End", 'dy="40"'), "white.svg": text("#eeeeee"),
             "unfilled.svg": '<text x="100" y="100">Start</text>', "good.svg": text("#777777")}
    DARK = '<source media="(prefers-color-scheme: dark)" srcset="{}">'

    def expect(self, page, *wanted):
        with tempfile.TemporaryDirectory() as folder:
            for name, body in self.FILES.items():
                Path(folder, name).write_text(svg(body), encoding="utf-8")
            path = Path(folder, "README.md")
            path.write_text(page, encoding="utf-8")
            rows = [row for row in readme_check.check(path).warnings if "hardly be read" in row["message"]]
        self.assertEqual([row["line"] for row in rows], [line for line, _ in wanted], rows)
        for row, (_, part) in zip(rows, wanted):
            self.assertIn(part, row["message"])

    def picture(self, source, image):
        return f'\n<picture>\n{source}\n<img src="{image}" alt="x">\n</picture>\n'

    def test_each_file_is_checked_on_its_page(self):
        self.expect(self.picture(self.DARK.format("black.svg"), "good.svg"),
                    (3, "black.svg: 'Start' and 1 more can hardly be read on a dark page: #111111 on #0d1117."))
        self.expect(self.picture(self.DARK.format("white.svg"), "black.svg"))
        self.expect(self.picture(self.DARK.format("good.svg"), "white.svg"),
                    (4, "white.svg: 'Start' can hardly be read on a light page: #eeeeee on #ffffff."))
        self.expect(self.picture(self.DARK.format("unfilled.svg"), "good.svg"), (3, "black on #0d1117"))

    def test_a_picture_without_a_dark_version_is_checked_on_the_light_page(self):
        self.expect("\n![x](black.svg)\n\n![x](white.svg)\n\n![x](white.svg)\n", (4, "white.svg: 'Start' can hardly"))

    def test_a_picture_whose_pages_are_hard_to_find(self):
        self.expect('<img alt="a > b" src="white.svg#gh-dark-mode-only">\n')
        self.expect("![x][d]\n\n[d]: white.svg#gh-dark-mode-only\n")
        self.expect(self.picture('<source media="(width > 600px) and (prefers-color-scheme: dark)" srcset="white.svg">', "good.svg"))
        self.expect(self.picture('<source media="not (prefers-color-scheme: dark)" srcset="black.svg">', "white.svg"))
        self.expect(self.picture('<source media="not (prefers-color-scheme: light)" srcset="white.svg">', "good.svg"))

    def test_an_image_that_is_only_shown_on_dark_pages(self):
        light = '<source media="(prefers-color-scheme: light)" srcset="black.svg">'
        self.expect(self.picture(light, "white.svg"))
        self.expect(self.picture(light + self.DARK.format("white.svg"), "white.svg"))
        self.expect("![x](white.svg#gh-dark-mode-only)\n")
        for after in ("![x](white.svg)", '<img alt="x" src="white.svg">'):
            self.expect(self.picture(light, "good.svg") + f"\n{after}\n", (7, "white.svg: 'Start' can hardly"))


if __name__ == "__main__":
    unittest.main()
