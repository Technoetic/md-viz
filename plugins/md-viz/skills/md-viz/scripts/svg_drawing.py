"""Reads an SVG that somebody drew: its texts, their size and place, its colors.
It makes the dark version and names what a reader could not read.

svg_chart.py --type svg uses it for your own drawing, readme_check.py for the pictures of a README.
Python 3.9 or later, standard library only.
"""
import math
from pathlib import Path
import re
import sys
from typing import NamedTuple

sys.dont_write_bytecode = True  # Leave no cache files in the installed plugin.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mdviz_core as core  # noqa: E402
from mdviz_core import SMALL, SVG_NS, THEMES, WIDTH, px, text_width, verify_github_safe_svg  # noqa: E402

COLOR_KEYS = ("fill", "stroke", "color", "stop-color", "flood-color", "lighting-color")
_NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[-+]?\d+)?"
GEOMETRY = ("x", "y", "width", "height", "cx", "cy", "r", "d")  # As CSS properties. Their attributes are read instead.
OWN_KEYS = ("transform", "transform-origin", "transform-box", "display", "zoom", "scale", "translate", "rotate",
            "offset-path", *GEOMETRY)  # Not inherited.
STYLE_ATTRIBUTES = {"font-size", "font-weight", "font-family", "text-anchor", "dominant-baseline", "fill", "stroke",
                    "stroke-width", "visibility", "display", "transform-origin", "opacity", "fill-opacity", "filter",
                    "mask", "clip-path", "writing-mode"}
# With one of these nobody knows the color that a reader sees, or the place of the letters.
VEILS = ("opacity", "fill-opacity", "filter", "mask", "clip-path", "mix-blend-mode", "writing-mode")
_NO_VEIL = re.compile(r"none|normal|1(?:\.0*)?|100%|horizontal-tb|lr(?:-tb)?", re.I)
SHAPES = ("rect", "circle", "ellipse", "polygon", "polyline", "path", "line", "image")
_MOVES = ("animate", "animateTransform", "animateMotion", "set")
_USUAL_ORIGIN = (("transform-origin", r"(?:(?:0(?:px|%)?|left|top)(?:\s+|$))+"), ("transform-box", "view-box"))
# How far below its usual place a text stands, in em.
_BASELINES = {"auto": 0, "alphabetic": 0, "middle": 0.3, "central": 0.35, "hanging": 0.75, "text-before-edge": 0.9}
PAGE = "page"  # The color behind a text that stands on no shape.
HARD_TO_READ = 3  # A contrast below 3:1. WCAG 2 asks for 3:1 for large text and for 4.5:1 for small text.
UNITS = {"": 1, "px": 1, "pt": 96 / 72, "pc": 16, "in": 96, "cm": 96 / 2.54, "mm": 96 / 25.4}
_TAG = r"""<(?![!?])(?:[^<>"']|"[^"]*"|'[^']*')*>"""
_ROOT = re.compile(rf"""(?:\s|<\?.*?\?>|<!--.*?-->|<!DOCTYPE(?:[^<>"']|"[^"]*"|'[^']*')*>)*{_TAG}""", re.S)
_MARKUP = re.compile(rf"<!--.*?-->|<\?.*?\?>|<!\[CDATA\[.*?\]\]>|{_TAG}|[^<]+", re.S)
# Comments, texts and addresses are passed over. What is left can be a color,
# or belongs to a selector when { comes before ; and }.
# The word white is only a color in the value of a property that takes colors: it can also be the name of a font.
_COLOR = re.compile(r"""/\*.*?(?:\*/|\Z)|"[^"]*"|'[^']*'|url\([^)]*|&\w+;|[{};]"""
                    r"""|(?<![\w-])(?P<key>[\w-]+)(?:\s|/\*(?:[^*]|\*(?!/))*\*/)*:"""
                    r"""|(?P<color>(?<![&\w])#[0-9a-f]{3,8}\b|\b(?:rgb|hsl)a?\([^)]*\))"""
                    r"""|(?<![\w-])(?P<white>white)(?![\w-])|\b(?:rgb|hsl)a?\([^)]*\Z""", re.I | re.S)
_TAKES_COLORS = re.compile(r"fill|stroke|filter|background|border[\w-]*|outline"
                           r"|[\w-]*color|[\w-]*shadow|--[\w-]+", re.I)
_URL = re.compile(r"url\(\s*['\"]?#([^)'\"\s]+)")
_ANIMATED = re.compile(r"""\sattributeName\s*=\s*["']\s*([\w-]+)""")
# A text in quotation marks, or a sign that stands for itself.
_CSS_TEXT = r""""(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|\\."""
_COMMENT = re.compile(rf"({_CSS_TEXT})|/\*.*?(?:\*/|\Z)", re.S)
_FUNCTION = re.compile(r"\b(\w+)\s*\(([^()]*)\)")
_TURNS = ("translate", "translatex", "translatey", "translatez", "translate3d", "rotate", "rotatez",
          "skew", "skewx", "skewy")
_BRACE = re.compile(rf"{_CSS_TEXT}|([{{}};])", re.S)
_DECLARATION = re.compile(rf"(?:{_CSS_TEXT}|[^;])+", re.S)


def recolor(svg, change, kept=()):
    """The text of an SVG with change(color) for each color in a color attribute, in style="..." and in <style>.

    Nothing changes in a <mask> and in the elements with the ids of kept.
    """
    def colors(text, key=""):  # key: the attribute or the CSS property that the text belongs to.
        out, end, waiting = [], 0, []  # waiting: places of colors that may still turn out to be a part of a selector.
        for found in _COLOR.finditer(text):
            out += text[end:found.start()], found[0]
            end = found.end()
            key = found["key"] or key
            if found["color"] or found["white"] and _TAKES_COLORS.fullmatch(key):
                waiting.append(len(out) - 1)
            elif found[0] in "{};":
                for i in waiting if found[0] != "{" else ():
                    out[i] = change(out[i])
                waiting = []
        for i in waiting:
            out[i] = change(out[i])
        return "".join(out) + text[end:]

    def attribute(found):
        name = found[1]
        if found[2] and name in ("from", "to", "by", "values"):
            key = animated
        elif found[2] and (name in COLOR_KEYS or name == "style"):
            key = name
        else:  # Also the name of the tag.
            return found[0]
        return f"{name}{found[2]}{found[3]}{colors(found[4], key)}{found[3]}"

    def part(found):
        nonlocal in_style, animated, depth
        text = found[0]
        if text.startswith(("<!--", "<?")):
            return text
        tag = re.match(r"<(/?)(?:[\w.-]+:)?([\w.-]+)", text)
        name = re.search(r"""\sid\s*=\s*["']([^"']*)""", text) if tag else None
        if depth or tag and (tag[2] == "mask" or name and name[1] in kept):
            depth += 0 if not tag or text[-2] == "/" else -1 if tag[1] else 1
            return text
        if text[0] != "<" or text.startswith("<![CDATA["):
            return colors(text) if in_style else text
        if re.match(r"</?(?:[\w.-]+:)?style[\s/>]", text):
            in_style = text[1] != "/" and text[-2] != "/"
        name = _ANIMATED.search(text)
        animated = name[1] if name else ""
        return re.sub(r"""([^\s=]+)(?:(\s*=\s*)(["'])(.*?)\3)?""", attribute, text, flags=re.S)
    # animated: the attribute that an <animate> or <set> changes. depth: open elements that stay as they are.
    in_style, animated, depth = False, "", 0
    return _MARKUP.sub(part, svg)


def long_hex(color):
    """#rrggbb in small letters for a color written as #rgb, with full opacity, as rgb() with whole numbers or as white.

    Others only get small letters.
    """
    color = color.lower()
    numbers = re.fullmatch(r"rgb\(\s*(\d{1,3})[\s,]+(\d{1,3})[\s,]+(\d{1,3})\s*\)", color)
    if numbers:
        return "#" + "".join(f"{int(number):02x}" for number in numbers.groups())
    if color == "white":
        return "#ffffff"
    if color[0] == "#" and len(color) in (4, 5):
        color = "#" + "".join(2 * digit for digit in color[1:])
    return color[:7] if color[0] == "#" and len(color) == 9 and color.endswith("ff") else color


def declarations(css):
    """The parts of a CSS text that decide how large a text is and where it starts."""
    found = {}
    for part in _DECLARATION.findall(without_comments(css)):
        key, _, value = part.partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "font":  # For example "600 18px/1.4 ui-monospace, monospace"
            value, mark, _ = value.partition("!")
            words = value.replace("/", " / ").split()
            for i, word in enumerate(words):  # The size stands before the first name of a font: 600 is a weight.
                family = i + (3 if words[i + 1:i + 2] == ["/"] else 1)
                is_size = re.fullmatch(rf"{_NUMBER}(?:[a-z]+|%)?", word, re.I)
                if is_size and family < len(words) and not re.match(r"\.?\d", words[family]):
                    found.update({"font-size": word + mark, "font-family": " ".join(words[family:]) + mark})
                    break
            found["font-weight"] = ("bold" if re.match(r".*?\b(?:bold|[6-9]00)\b", value) else "normal") + mark
        elif key:
            found[key] = value
    return found


def without_comments(css):
    return _COMMENT.sub(lambda found: found[1] or " ", css)


def style_css(root):
    return " ".join(without_comments(core.style_text(node)) for node in root.iter(f"{SVG_NS}style"))


def css_blocks(css):
    """What stands before the braces of each rule and what stands in them.

    An at-rule without braces has an empty block.
    """
    names, begin, depth = "", 0, 0
    for found in _BRACE.finditer(css):
        mark, at = found[1], found.start()
        depth += {"{": 1, "}": -1}.get(mark, 0)
        if mark == "{" and depth == 1:
            names, begin = css[begin:at], at + 1
        elif mark == "}" and depth < 1:
            if depth == 0:
                yield names, css[begin:at]
            depth, begin = 0, at + 1
        elif mark == ";" and depth == 0:
            yield css[begin:at], ""
            begin = at + 1
    if depth:  # The end of the text closes every brace.
        yield names, css[begin:]


def css_rules(root):
    """(rules, unread): the rules of <style> as (steps of the selector, declarations), the weakest first,
    and the selectors and at-rules that are not read.
    """
    rules, unread = [], []
    for names, block in css_blocks(style_css(root)):
        names = names.strip()
        if not names:
            continue
        if names.startswith("@"):
            name = names.split()[0].partition("(")[0]
            if name.lower() not in ("@font-face", "@charset", "@namespace"):  # These do not choose a text.
                unread.append(name)
            continue
        nested, found = any(mark[1] == "{" for mark in _BRACE.finditer(block)), declarations(block)
        for name in map(str.strip, names.split(",")):
            steps = read_selector(name)
            if steps is None or nested:
                unread.append(name)
            else:
                marks = "".join(mark for _, _, marks in steps for mark in marks)
                weight = marks.count("#"), marks.count("."), sum(tag != "*" for _, tag, _ in steps)
                rules.append((weight, steps, found))
    return [rule[1:] for rule in sorted(rules, key=lambda rule: rule[0])], unread


def read_selector(selector):
    """The steps of a selector such as "g.legend > text": (whether it must be a child, tag, [".class", "#id"]).

    None for other selectors.
    """
    steps = [re.fullmatch(r"(>?)(\*|[^\W\d][\w-]*)?((?:[.#][\w-]+)*)", part)
             for part in re.sub(r">\s*", " >", selector).split()]
    if not steps or steps[0] is None or steps[0][1] or not all(step and (step[2] or step[3]) for step in steps):
        return None
    return [(bool(step[1]), step[2] or "*", re.findall(r"[.#][\w-]+", step[3])) for step in steps]


def marks_of(node):
    return {f"#{node.get('id')}", *(f".{name}" for name in node.get("class", "").split())}


def fits(steps, node, parents):
    """Whether a selector chooses an element."""
    places = [node]  # The elements that a step may choose, from the inside to the outside.
    for left in range(len(steps) - 1, -1, -1):
        child, tag, marks = steps[left]
        places = [part for part in places if tag in ("*", part.tag.rpartition("}")[2])
                  and marks_of(part).issuperset(marks)]
        if not places or not left:
            break
        above, places = places, []
        for part in above if child else above[:1]:
            while part in parents:
                part = parents[part]
                places.append(part)
                if child:
                    break
    return bool(places)


def no_turn(angle, whole=360.0):
    """Whether a turn by this angle changes nothing. Drawing programs write rounding errors such as -2e-16."""
    rest = angle % whole
    return min(rest, whole - rest) < 1e-6


def stays(value):
    """Whether a CSS value such as none, 0px 0 or 360deg neither moves nor turns anything."""
    for part in re.split(r"[\s,]+", value.strip().lower()):
        found = re.fullmatch(rf"({_NUMBER})([a-z]*|%)", part)
        whole = {"": 360, "deg": 360, "grad": 400, "turn": 1, "rad": 2 * math.pi}.get(found[2]) if found else None
        if part != "none" and not (found and (float(found[1]) == 0 or whole and no_turn(float(found[1]), whole))):
            return False
    return True


def keeps_shape(v):
    """Whether a matrix only moves and scales."""
    return (len(v) == 6 and v[0] > 0 and math.isclose(v[0], v[3], rel_tol=1e-6)
            and max(map(abs, v[1:3])) < 1e-6 * v[0])


def simple_steps(steps):
    """The steps of a transform without a turn by 0 or 360 degrees.

    A matrix that only moves and scales becomes these two steps.
    """
    for kind, v in steps:
        if kind == "matrix" and keeps_shape(v):
            yield from (("translate", v[4:]), ("scale", v[:1]))
        elif not (kind in ("rotate", "skewX", "skewY") and v and no_turn(v[0])):
            yield kind, v


def css_transform(value, size, rem):
    """A CSS transform as steps of the attribute (function, numbers). "turn" moves the place only.

    None: it may change the size and is not read.
    """
    steps, value = [], value.lower()
    if "(" not in value:  # none, initial
        return steps
    for kind, inside in _FUNCTION.findall(value):
        if kind in _TURNS and stays(inside):
            continue
        v = [length(part, size, rem, math.nan) for part in re.split(r"[\s,]+", inside.strip())]
        readable = all(number is not None and math.isfinite(number) for number in v)
        if kind in ("translate", "translatex", "translatey") and readable:
            steps.append(("translate", [0.0, *v] if kind == "translatey" else v))
        elif kind in ("scale", "scalex", "scaley") and readable:
            steps.append(("scale", {"scale": v, "scalex": [v[0], 1.0], "scaley": [1.0, v[0]]}[kind]))
        elif kind == "matrix" and readable and len(v) == 6:
            steps.append((kind, v))
        elif kind in _TURNS:
            steps.append(("turn", []))
        else:
            break
    else:
        if not _FUNCTION.sub("", value).strip():
            return steps
    names = {word[:-1] for word in re.findall(r"[\w-]+\(?", value) if word[-1] == "("}
    # For example translate(calc(1px + 2em))
    return [("turn", [])] if names <= {*_TURNS, "calc", "min", "max", "clamp"} else None


def length(value, size=16.0, rem=16.0, whole=0.0):
    """A length in px, or None when it cannot be read. size is 1em, whole is 100 %."""
    found = re.fullmatch(rf"\s*({_NUMBER})([a-z]*|%)\s*", value, re.I)
    factor = {"em": size, "rem": rem, "%": whole / 100, **UNITS}.get(found[2].lower()) if found else None
    return None if factor is None else float(found[1]) * factor


def is_visible(style):
    return style.get("visibility", "").lower() not in ("hidden", "collapse")


def view_box(node):
    box = [float(v) for v in re.findall(_NUMBER, node.get("viewBox", ""))]
    return box if len(box) == 4 and min(box[2:]) > 0 else None


class Place(NamedTuple):
    """Where an element puts its own point (0, 0), how many times larger it draws, and the area that shows it."""
    dx: float
    dy: float
    scale: float
    # 2 shows texts and boxes, 1 has no known places, 0 only paints shapes (arrowheads, patterns), -1 is not shown.
    level: int
    view: tuple  # (width, height) that 100 % stand for.
    seen: tuple = (-math.inf, -math.inf, math.inf, math.inf)  # A nested <svg> cuts off what lies outside of it.

    def shows(self, box):
        left, top, right, bottom = self.seen
        return left - 0.01 <= box[0] and top - 0.01 <= box[1] and box[2] <= right + 0.01 and box[3] <= bottom + 0.01

    def moved(self, x, y):
        return self._replace(dx=self.dx + self.scale * x, dy=self.dy + self.scale * y)

    def at_most(self, level):
        return self if self.level <= level else self._replace(level=level)

    def box(self, left, top, right, bottom):
        return (self.dx + self.scale * left, self.dy + self.scale * top,
                self.dx + self.scale * right, self.dy + self.scale * bottom)


def read_drawing(root):
    """What an SVG shows: lines (left, top, right, bottom, text, size), boxes (left, top, right, bottom),
    sizes (size, text), plain (no fill), unread (what the check does not understand),
    scaled (what changes the size of a text and is not read),
    unplaced (texts in turned, skewed or stretched parts or on a path: only their size is known, they are not in lines),
    inks (text, its color, the color behind it, as they are written: "" without a fill, PAGE for the page.
    A text is left out when one of its two colors is not known for sure).
    """
    reader = Reader(root)
    try:
        reader.walk(root, {}, Place(0.0, 0.0, 1.0, 2, reader.view))
    except RecursionError:
        raise ValueError("The SVG has too many groups inside each other") from None
    return {"lines": reader.lines, "boxes": reader.boxes, "sizes": reader.sizes, "plain": list(reader.plain.values()),
            "unread": list(dict.fromkeys(reader.unread)), "scaled": list(dict.fromkeys(reader.scaled)),
            "unplaced": reader.unplaced, "inks": reader.inks}


class Reader:
    """Goes through an SVG in the order in which it is painted and collects what read_drawing returns."""

    def __init__(self, root):
        self.root = root
        self.rules, self.unread = css_rules(root)
        self.lines, self.boxes, self.sizes, self.scaled, self.unplaced, self.inks = [], [], [], [], [], []
        self.plain = {}
        self.parents = {part: node for node in root.iter() for part in node}
        self.ids, self.uses = {}, iter(range(10000))
        for node in root.iter():
            self.ids.setdefault(node.get("id"), node)
        values = (value for node in root.iter() for value in node.attrib.values())
        self.used = set(_URL.findall(" ".join([style_css(root), *values])))
        self.rem = 16.0
        style = self.style_of(root, {})
        self.rem = style[":size"]
        box = view_box(root)
        sides = (None if key in style else length(root.get(key, ""), whole=math.nan) for key in ("width", "height"))
        self.view = tuple(box[2:]) if box else tuple(math.nan if side is None else side for side in sides)
        # The shapes painted so far, as (box, color). Without a box a shape can be anywhere. None as a color: not known.
        self.painted = [(None, None)] if any(key.startswith("background") for key in style) else []
        # A rule that is not read or an animation can change every color and every place.
        self.sure = not self.unread and not any(node.tag[len(SVG_NS):] in _MOVES for node in root.iter())

    def number(self, node, key, whole, style, default=0.0):
        """The (first) length of an attribute. What cannot be read has no place."""
        first = re.split(r"[\s,]+", node.get(key, "").strip())[0]
        value = length(first, style[":size"], self.rem, whole) if first else default
        if value is None:
            self.unread.append(f"{key}={first}")
        return math.nan if value is None else value

    def style_of(self, node, before):
        # No CSS property begins with a colon.
        style = {":size": 16.0, ":unread": (), ":scaled": (), ":level": 2, ":veiled": False}
        style.update((key, value) for key, value in before.items() if key not in OWN_KEYS)
        pairs = [(key, value) for key, value in node.items() if value and key in STYLE_ATTRIBUTES]
        for steps, found in self.rules:
            if fits(steps, node, self.parents):
                pairs += found.items()
        pairs += declarations(node.get("style", "")).items()
        important_last = sorted(pairs, key=lambda pair: "!" in pair[1])
        new = {key: value.partition("!")[0].strip() for key, value in important_last}
        new = {key: value for key, value in new.items() if value != "inherit"}
        style.update(new)
        if "font-size" in new:
            self.set_size(style, new["font-size"], 16.0 if node is self.root else self.rem)
        if any(key in new and not _NO_VEIL.fullmatch(new[key]) for key in VEILS):
            style[":veiled"] = True
        style[":space"] = node.get(f"{core.XML_NS}space", style.get(":space"))
        self.place(node, style)
        return style

    @staticmethod
    def set_size(style, value, rem):
        size = length(value, style[":size"], rem, style[":size"])
        if size is None:
            style[":unread"] = (f"font-size:{value}",)
        else:
            style[":size"] = size
            style[":unread"] = style[":unread"] if re.search(r"(?<!r)em$|%$", value, re.I) else ()

    def place(self, node, style):
        """Adds the steps of the transform, and what else moves an element or changes its size."""
        css, names, level = style.get("transform"), [], 2
        steps = [(kind, [float(n) for n in re.findall(_NUMBER, values)])
                 for kind, values in _FUNCTION.findall(node.get("transform", ""))]
        if css is not None:
            steps = css_transform(css, style[":size"], self.rem)
            level = 1 if node is self.root else 2  # The whole picture turns around its middle.
        if steps is None:
            names.append(f"transform:{css}")
        else:
            steps = list(simple_steps(steps))
        names += [f"{key}:{style[key]}" for key in ("zoom", "scale")
                  if style.get(key, "1").lower() not in ("1", "1 1", "100%", "none", "normal")]
        if names:  # Neither the size nor the place is known.
            level = 0
        elif any(kind == "matrix" or (kind == "scale" and set(v) != {1.0}) for kind, v in steps):
            names += [f"{key}:{style[key]}" for key, usual in _USUAL_ORIGIN
                      if key in style and not re.fullmatch(usual, style[key], re.I)]
            level = 1 if names else level
        if node.get("textLength"):  # Without lengthAdjust only the space between the letters changes.
            names += ["textLength"] if node.get("lengthAdjust") == "spacingAndGlyphs" else []
        if not all(stays(style.get(key, "none")) for key in ("translate", "rotate", "offset-path")):
            level = min(level, 1)
        style.update({":steps": steps or [], ":scaled": (*style[":scaled"], *names),
                      ":level": min(level, style[":level"])})

    def walk(self, node, before, at, shown=None, chain=()):
        """Reads an element and what is in it.

        shown: the <use> that shows it. chain: what each <use> around it shows.
        """
        tag = node.tag[len(SVG_NS):] if node.tag.startswith(SVG_NS) else ""
        if tag in ("", "title", "desc", "style", "metadata"):
            return
        style = self.style_of(node, before)
        level = self.level_of(node, tag, style, at.level, shown)
        at = self.transformed(at if level == at.level else at._replace(level=level), style[":steps"])
        inner_svg = tag == "svg" and node is not self.root
        if tag == "use" or inner_svg:
            at = at.moved(self.number(node, "x", at.view[0], style), self.number(node, "y", at.view[1], style))
            if any(key in style for key in GEOMETRY) or not math.isfinite(at.dx + at.dy):
                at = at.at_most(1)  # CSS sets its place or its size, or a length is not read.
        if tag == "use":
            self.show(node, style, at, chain)
            return
        if tag == "symbol" and shown is not None or inner_svg:
            at = self.enter(node, shown, style, at)
        if tag == "text":
            if at.level >= 0:
                on_path = node.find(f".//{SVG_NS}textPath") is not None
                self.add_text(node, style, at.at_most(1) if on_path else at)
            return
        if at.level >= 0 and is_visible(style):
            self.add_shape(node, tag, style, at)
        for part in node:
            self.walk(part, style, at, chain=chain)

    def level_of(self, node, tag, style, level, shown):
        if tag in ("marker", "pattern"):
            return 0 if node.get("id") in self.used else -1
        if tag in ("defs", "clipPath", "mask") or (tag == "symbol" and shown is None):
            return -1
        return -1 if style.get("display", "").lower() == "none" else min(level, style[":level"])

    @staticmethod
    def transformed(at, steps):
        for kind, v in steps:
            if kind == "translate" and v:
                at = at.moved(v[0], v[1] if len(v) > 1 else 0)
            elif kind == "scale" and v and v[0] > 0 and (len(v) == 1 or v[0] == v[1]):
                at = at._replace(scale=at.scale * v[0])
            elif kind == "matrix" and len(v) == 6:
                at = at._replace(level=min(at.level, 1), scale=at.scale * math.hypot(*v[2:4]))
            else:
                at = at._replace(level=min(at.level, 1), scale=at.scale * (abs(v[-1]) if kind == "scale" and v else 1))
        return at

    def show(self, node, style, at, chain):
        """Reads what a <use> shows."""
        target = self.ids.get((node.get("href") or node.get("{http://www.w3.org/1999/xlink}href") or "")[1:])
        if target is None or target is self.root or target in chain or at.level < 0:
            return
        if next(self.uses, None) is None:
            self.unread.append("more than 10000 <use>")
        else:
            self.walk(target, style, at, node, (*chain, target))

    def enter(self, node, shown, style, at):
        """The place inside a nested <svg> or a <symbol>. shown: the <use> that shows it."""
        wide, high = (self.number(shown if shown is not None and shown.get(key) else node, key, whole, style, whole)
                      for key, whole in zip(("width", "height"), at.view))
        box, how = view_box(node), node.get("preserveAspectRatio", "")
        if wide <= 0 or high <= 0:  # This shows nothing.
            return at._replace(level=-1)
        area = at.box(0, 0, wide, high)
        at = at._replace(seen=(*map(max, at.seen[:2], area[:2]), *map(min, at.seen[2:], area[2:]))
                         if math.isfinite(wide + high) else (math.nan,) * 4)
        if not box or not math.isfinite(wide + high):
            return (at if box is None else at.at_most(1))._replace(view=(wide, high))
        across, down = wide / box[2], high / box[3]
        if "none" in how and across != down:  # The letters are stretched.
            zoom, at = min(across, down), at.at_most(1)
        else:
            zoom = max(across, down) if "slice" in how else min(across, down)
        words = (re.findall("M(?:in|id|ax)", how) + ["Mid", "Mid"])[:2]
        side = [{"Min": 0, "Max": 1}.get(word, 0.5) for word in words]
        at = at.moved((wide - zoom * box[2]) * side[0] - zoom * box[0],
                      (high - zoom * box[3]) * side[1] - zoom * box[1])
        return at._replace(scale=at.scale * zoom, view=tuple(box[2:]))

    def add_shape(self, node, tag, style, at):
        area = (tag in ("rect", "circle", "ellipse", "polygon")
                or len(re.findall(_NUMBER, node.get("d", node.get("points", "")))) > 4)
        if area and tag != "line" and not style.get("fill"):
            self.plain[node] = f"<{tag}>"
        box = None
        if tag == "rect" and at.level > 1:
            x, y, wide, high = (self.number(node, key, whole, style)
                                for key, whole in zip(("x", "y", "width", "height"), (*at.view, *at.view)))
            if math.isfinite(x + y + wide + high):
                box = x, y, x + wide, y + high
                self.boxes.append(at.box(*box))
        elif tag in SHAPES and at.level > 1:
            box = shape_box(node, tag, at.view, lambda text, whole: length(text, style[":size"], self.rem, whole))
        if tag in SHAPES and at.level > 0:
            self.paint(tag, style, at, None if any(key in style for key in GEOMETRY) else box)

    def paint(self, tag, style, at, box):
        """Remembers a shape that may lie behind the next texts. A thin line does not hide a text."""
        fill, line = style.get("fill", ""), 0.0
        if style.get("stroke", "none").lower() != "none":
            line = length(style.get("stroke-width", "1"), style[":size"], self.rem, math.nan)
            line = math.inf if line is None or math.isnan(line) else line * at.scale
        thick = line >= 8  # A text of the usual size has no room on a thinner line.
        if not thick and (tag == "line" or fill.lower() in ("none", "transparent") and tag != "image"):
            return
        if box is None:
            self.painted.append((None, None))
        elif thick:
            left, top, right, bottom = at.box(*box)
            self.painted.append(((left - line, top - line, right + line, bottom + line), None))
        elif box[0] < box[2] and box[1] < box[3]:
            box = at.box(*box)
            self.painted.append((box, fill if tag == "rect" and at.shows(box) and not style[":veiled"] else None))

    def behind(self, box):
        """The color behind the middle of a text: PAGE when nothing is painted there, None when it is not known."""
        left, top, right, bottom = box
        for shape, color in reversed(self.painted):
            if shape is None:
                return None
            if shape[0] < right and shape[2] > left and shape[1] < bottom and shape[3] > top:
                covers = shape[0] <= left and shape[2] >= right and shape[1] <= top and shape[3] >= bottom
                return color if covers else None
        return PAGE

    def add_ink(self, part, base, at):
        """Remembers the color of a part of a row and what lies behind it, when both are known."""
        text, look, left, right = part
        shift = _BASELINES.get(look.get("dominant-baseline", "auto").lower())
        # A sign without letters can be an emoji, which has its own colors. An outline can make any text readable.
        if (not self.sure or shift is None or look[":veiled"] or look.get("stroke", "none").lower() != "none"
                or not any(char.isalnum() for char in text)):
            return
        size, quarter = look[":size"], (right - left) / 4  # Only the middle counts: every font has other widths.
        base += shift * size
        behind = self.behind(at.box(left + quarter, base - 0.5 * size, right - quarter, base - 0.2 * size))
        if behind is not None:
            self.inks.append((" ".join(text.split()), look.get("fill", ""), behind))

    def add_text(self, node, style, at):
        """The lines of a <text>. A part without x goes on after the previous letters, and dx and dy move it."""
        chunks = []
        self.collect_runs(chunks, node, style, at.view, first=True)
        runs = [run for chunk in chunks for run in chunk[2:] if is_visible(run[1])]
        if any(text.strip() and not look.get("fill") for text, look, _, _ in runs):
            self.plain[node] = repr(" ".join("".join(run[0] for run in runs).split()))
        for text, look, _, _ in runs:
            if text.strip():
                self.unread.extend(look[":unread"])
                self.scaled.extend(look[":scaled"])
                at = at.at_most(look[":level"])
        if at.level < 1:
            return
        # The author has set the width with textLength, so it is not compared with a guess.
        own_width = any(part.get("textLength") for part in node.iter())
        x = y = 0.0
        for new_x, new_y, *runs in chunks:
            x, y = x if new_x is None else new_x, y if new_y is None else new_y
            single_spaces(runs)
            rows, x, y = rows_of(runs, x, y)
            for row in rows:
                self.add_row(row, at, own_width)

    def collect_runs(self, chunks, part, look, view, first=False):
        """Fills chunks with [x, y, [text, style, dx, dy]...]. A new chunk begins where a part has an x or y."""
        x, y = (self.number(part, key, whole, look) if first or part.get(key) else None
                for key, whole in zip("xy", view))
        if x is not None or y is not None:
            chunks.append([x, y])
        moves = (self.number(part, key, whole, look) for key, whole in zip(("dx", "dy"), view))
        chunks[-1].append([part.text or "", look, *moves])
        for inner in part:
            if inner.tag in (f"{SVG_NS}tspan", f"{SVG_NS}a", f"{SVG_NS}textPath"):
                inside = self.style_of(inner, look)
                if inside.get("display", "").lower() != "none":
                    self.collect_runs(chunks, inner, inside, view)
            chunks[-1].append([inner.tail or "", look, 0.0, 0.0])

    def add_row(self, row, at, own_width):
        """Letters at one height, see rows_of."""
        base, *parts = row
        shown = " ".join("".join(text for text, *_ in parts).split())
        if not shown:
            return
        used_sizes = [look[":size"] for text, look, *_ in parts if text.strip()]
        high = max(used_sizes)
        self.sizes.append((min(used_sizes) * at.scale, shown))
        left, right = parts[0][2], parts[-1][3]
        if at.level < 2:
            self.unplaced.append(shown)
        elif not own_width and math.isfinite(left + right + base):
            self.lines.append((*at.box(left, base - high * 0.76, right, base + high * 0.2), shown, high * at.scale))
            for part in parts:
                self.add_ink(part, base, at)
        # Letters with a thick outline are the background of the same letters on them.
        if any(look.get("stroke", "none").lower() != "none" for _, look, *_ in parts):
            known = at.level > 1 and math.isfinite(left + right + base)
            self.painted.append((at.box(left, base - high, right, base + high * 0.3) if known else None, None))


def single_spaces(runs):
    """Takes out the spaces that a browser does not show either."""
    last = None
    for run in runs:
        if "pre" not in run[1].get("white-space", "") and run[1][":space"] != "preserve":
            run[0] = re.sub(r"\s+", " ", run[0])
            run[0] = run[0].lstrip() if last is None or last[0].endswith(" ") else run[0]
            last = run if run[0] else last
    if last:
        last[0] = last[0].rstrip()


def run_width(text, look):
    bold = bool(re.match(r"bold|[6-9]00", look.get("font-weight", "")))
    return text_width(text, look[":size"], bold, "mono" in look.get("font-family", "").lower())


def rows_of(runs, x, y):
    """(rows, x, y): each row is [y, (text, style, left, right)...] with the visible letters at one height.

    x and y are the place where the next text begins.
    """
    wide = [run_width(text, look) for text, look, _, _ in runs]
    anchor = next((look.get("text-anchor") for text, look, _, _ in runs if text.strip()), None)
    x -= (sum(wide) + sum(run[2] for run in runs)) * {"middle": 0.5, "end": 1}.get(anchor, 0)
    rows, new_row = [], True
    for (text, look, move, step), width in zip(runs, wide):
        x, y, new_row = x + move, y + step, new_row or bool(step)
        if not is_visible(look):  # Its room stays empty, also at the beginning of a line.
            x, new_row = x + width, new_row or not any(part[0].strip() for part in rows[-1][1:])
            continue
        if new_row:
            rows.append([y])
            new_row = False
        rows[-1].append((text, look, x, x + width))
        x += width
    return rows, x, y


def path_box(path):
    """A box that surely holds a path. It may be too large. None when nobody knows."""
    xs, ys, reach = [], [], 0.0
    for command, values in re.findall(r"([MLHVCSQTAZ])([^MLHVCSQTAZ]*)", path, re.I):
        v = [float(n) for n in re.findall(_NUMBER, values)]
        # The flags of an arc may stand without a space, as in "0 01.5". S and T bend by numbers of the command before.
        if command in "STst" or command == "A" and len(v) % 7:
            return None
        if command == "A":
            xs += v[5::7]
            ys += v[6::7]
            reach += 2 * max(map(abs, v), default=0)
        elif command == "H":
            xs += v
        elif command == "V":
            ys += v
        elif command.isupper():
            xs += v[::2]
            ys += v[1::2]
        else:  # Steps from a point that was reached before. Only the first m has none.
            if not xs:
                xs, ys, v = v[:1], v[1:2], v[2:]
            reach += sum(map(abs, v)) * (2 if command == "a" else 1)
    return (min(xs) - reach, min(ys) - reach, max(xs) + reach, max(ys) + reach) if xs and ys else None


def shape_box(node, tag, view, read):
    """(left, top, right, bottom) of a shape in its own coordinates, None when nobody knows.

    read(text, whole) makes a number of a length.
    """
    if tag == "path":
        return path_box(node.get("d", ""))
    if tag in ("polygon", "polyline"):
        v = [float(n) for n in re.findall(_NUMBER, node.get("points", ""))]
        return (min(v[::2]), min(v[1::2]), max(v[::2]), max(v[1::2])) if len(v) > 1 else None
    keys = {"line": ("x1", "y1", "x2", "y2"), "circle": ("cx", "cy", "r", "r"), "ellipse": ("cx", "cy", "rx", "ry"),
            "image": ("x", "y", "width", "height")}[tag]
    if tag in ("ellipse", "image") and not all(node.get(key) for key in keys[2:]):  # A browser finds the size itself.
        return None
    a, b, c, d = (read(node.get(key) or "0", whole) for key, whole in zip(keys, (*view, *view)))
    if None in (a, b, c, d) or not math.isfinite(a + b + c + d):
        return None
    if tag == "line":
        return min(a, c), min(b, d), max(a, c), max(b, d)
    return (a, b, a + c, b + d) if tag == "image" else (a - c, b - d, a + c, b + d)


def solid(color):
    """#rrggbb for a color without opacity that is written with numbers or as black or white. None for others."""
    color = long_hex(color) if color else "black"  # Without a fill a shape is black.
    return "#000000" if color == "black" else color if core.HEX_RE.match(color) else None


def hard_to_read(inks, page):
    """The texts with too little contrast on a page of this color, the worst first.

    Each one is (contrast, text, its color, the color behind it).
    """
    found = []
    for text, *colors in inks:
        ink, ground = (page if color == PAGE else color or "black" for color in colors)
        if solid(ink) and solid(ground) and core.contrast(solid(ink), solid(ground)) < HARD_TO_READ:
            found.append((core.contrast(solid(ink), solid(ground)), text, ink, ground))
    return sorted(found)


def mask_parts(root):
    """(ids of the gradients and patterns that only masks use, all elements in them and in masks).

    There a color says how much shows.
    """
    def uses(nodes):
        return set(_URL.findall(" ".join(value for node in nodes for value in node.attrib.values())))
    masked = {part for mask in root.iter(f"{SVG_NS}mask") for part in mask.iter()}
    names = uses(masked) - uses(node for node in root.iter() if node not in masked) - set(_URL.findall(style_css(root)))
    return names, masked | {part for node in root.iter() if node.get("id") in names for part in node.iter()}


def named_colors(root, masked=()):
    """Colors such as black or white that a drawing uses in attributes, styles and CSS, outside of masks."""
    used = [pair for block in re.findall(r"\{([^{}]*)\}", style_css(root)) for pair in declarations(block).items()]
    for node in root.iter():
        if node in masked:
            continue
        used += [*node.attrib.items(), *declarations(node.get("style", "")).items()]
    names = {value.partition("!")[0].strip().lower() for key, value in used if key in COLOR_KEYS}
    no_colors = {"none", "transparent", "inherit", "initial", "unset"}
    return {name for name in names if re.fullmatch("[a-z]+", name)} - no_colors


class Drawing:
    """Your own SVG in the colors of the light theme. The other themes get the same shapes in their colors."""
    rows, head = (), ()

    def __init__(self, svg):
        self.svg, self.warnings = svg.lstrip("\ufeff"), []
        verify_github_safe_svg(self.svg)
        root = core.ET.fromstring(self.svg)
        box = view_box(root)
        if not box:
            raise ValueError('The drawing needs a viewBox such as viewBox="0 0 640 300"')
        self.width, self.height = math.ceil(box[2]), math.ceil(box[3])
        named = [root.find(f"{SVG_NS}{tag}") for tag in ("title", "desc")]
        said = [" ".join("".join(node.itertext()).split()).rstrip(".") for node in named if node is not None]
        self.about = ". ".join(text for text in said if text)
        known = {color.lower() for color in self.colors("light")}
        written, (self.kept, masked) = set(), mask_parts(root)
        recolor(self.svg, lambda color: written.add(color.lower()) or color, self.kept)
        named_later = {color.lower() for theme in ("light", "dark")  # In a warning of render.
                       for _, _, *colors in self.hard_texts(self.recolored(theme), theme) for color in colors}
        foreign = {color for color in written | named_colors(root, masked) if long_hex(color) not in known}
        for color in sorted(foreign - named_later):
            self.warn(f"{color} is not a color of the light theme, so it stays the same in the dark picture, "
                      "while a text on it may change. See references/pictures.md")
        if any(node.get("href") or node.get("{http://www.w3.org/1999/xlink}href") for node in root.iter(f"{SVG_NS}a")):
            self.warn("A link inside a picture does not work in a README. "
                      "Take out <a> and use --link, which makes the whole picture a link.")
        self.inspect(root, box)

    def inspect(self, root, view):
        """Shapes that stay black, and text that is too small for a phone, leaves its place or lies on other text."""
        read = read_drawing(root)
        lines, unplaced = read["lines"], read["unplaced"]
        found = [*self.look_problems(read, core.PHONE_WIDTH / view[2]),
                 *self.place_problems(lines, read["boxes"], view)]
        for i, a in enumerate(lines):
            for b in lines[i + 1:]:
                if min(a[2], b[2]) - max(a[0], b[0]) > 2 and min(a[3], b[3]) - max(a[1], b[1]) > 2:
                    found.append(f"{a[4]!r} and {b[4]!r} overlap.")
        self.warnings += found[:8] + ([f"There are {len(found) - 8} more places like these."] if len(found) > 8 else [])
        if unplaced:
            names = ", ".join(map(repr, unplaced[:3])) + (f" and {len(unplaced) - 3} more" if len(unplaced) > 3 else "")
            self.warn(f"The place of {names} is not checked, "
                      "because the text is turned, skewed, stretched, on a path or moved by CSS. "
                      "Look at the picture: text may leave it or its box, or lie on other text.")

    @staticmethod
    def look_problems(read, phone):
        """Shapes without a fill, small texts, and what the reader did not understand. phone: px on a phone for 1 px."""
        plain, sizes, scaled = read["plain"], read["sizes"], read["scaled"]
        if plain:
            more = f" and {len(plain) - 1} more" if len(plain) > 1 else ""
            yield (f"{plain[0]}{more} without a fill: black in both pictures. "
                   f"Add fill=\"{THEMES['light']['text']}\" or, for lines, fill=\"none\".")
        small = sorted((size * phone, text) for size, text in sizes if size * phone < core.MIN_PHONE_TEXT)
        if small:
            yield (f"{len(small)} of {len(sizes)} texts are smaller than {core.MIN_PHONE_TEXT:g} px on a phone, "
                   f"the smallest is {small[0][1]!r} with {small[0][0]:.1f} px. "
                   f"Draw {WIDTH} wide with text of {SMALL} px or more, and leave texts out.")
        for name in read["unread"]:
            yield (f"{name!r} is not read, so the checks of size and color may miss texts. "
                   "Use tag, *, .class, #id, 'a b' and 'a > b' in <style>, and lengths in px, em, rem or %.")
        if scaled:
            names = ", ".join(repr(name[:60]) for name in scaled)
            yield (f"{names} {'is' if len(scaled) == 1 else 'are'} not read, so the size check may miss a text. "
                   "Set the size with font-size, or with a plain scale(2) in transform.")

    @staticmethod
    def place_problems(lines, boxes, view):
        """Texts that leave the picture or their box."""
        x0, y0, x1, y1 = view[0], view[1], view[0] + view[2], view[1] + view[3]
        for left, top, right, bottom, text, size in lines:
            if left < x0 - 1 or right > x1 + 1 or top < y0 - 1 or bottom > y1 + 1:
                yield f"{text!r} leaves the picture. It needs the space from x={px(left)} to x={px(right)}."
                continue
            middle_y = (top + bottom) / 2
            around = [b for b in boxes if b[1] <= middle_y <= b[3] and b[3] - b[1] >= size * 1.1
                      and (b[0] <= left + 1 < b[2] or b[0] < right - 1 <= b[2])]
            if around:
                box = min(around, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
                over = max(right - box[2], box[0] - left)
                if over > 1:
                    yield f"{text!r} is up to {over:.0f} px wider than its box. Shorten the text or widen the box."

    @staticmethod
    def colors(theme):
        one = [color for name, color in THEMES[theme].items() if name not in ("series", "tints")]
        return [*one, *THEMES[theme]["series"], *THEMES[theme]["tints"]]

    def recolored(self, theme):
        """The drawing in the colors of a theme."""
        table = dict(zip((c.lower() for c in self.colors("light")), self.colors(theme)))
        text = re.sub(r"\n?<!-- md-viz svg \w+ -->", "", self.svg, count=1)
        text = recolor(text, lambda color: table.get(long_hex(color), color), self.kept)
        end = _ROOT.match(text).end()
        text = f"{text[:end]}\n<!-- md-viz svg {theme} -->{text[end:]}"
        verify_github_safe_svg(text)  # A damaged result must not replace the file of the user.
        return text

    def hard_texts(self, svg, theme):
        """The texts that are hard to read in the picture for a theme, the worst first.

        Each one is (contrast, text, its color, the color behind it, and these two colors in the drawing of the user).
        """
        found = []
        for ink, (_, *own) in zip(*(read_drawing(core.ET.fromstring(text))["inks"] for text in (svg, self.svg))):
            if "" not in ink:  # What has no fill gets the warning of look_problems.
                own = [THEMES["light"]["bg"] if color == PAGE else color for color in own]
                found += [(*hard, *own) for hard in hard_to_read([ink], THEMES[theme]["bg"])]
        return sorted(found)

    def render(self, theme):
        """The picture for a theme. Warns about its texts that are hard to read, once for each color."""
        svg, texts, light = self.recolored(theme), {}, THEMES["light"]
        for _, text, color, *others in self.hard_texts(svg, theme):
            texts.setdefault(color, []).append((text, *others))
        for color, found in texts.items():
            text, behind, *own = found[0]
            more, yours = f" and {len(found) - 1} more" if len(found) > 1 else "", ""
            if theme == "light":  # It has the colors of the drawing. They may be written in another way there.
                color, behind = own
            elif own != [color, behind]:
                yours = f" ({own[0]} on {own[1]} in your drawing)"
                same = [before for before, now in zip(own, (color, behind)) if before == now]
                yours += f". {same[0]} is not a color of the light theme, so it stays the same" if same else ""
            self.warn(f"{text!r}{more} can hardly be read in the {theme} picture: {color} on {behind}{yours}. "
                      f"Use {light['text']} for the text, on the page or on a light box such as {light['panel']}.")
        return svg

    def warn(self, message):
        self.warnings.append(message)

    def describe(self, limit=None):
        if not self.about:
            raise ValueError("The drawing has no <title> and no <desc>. "
                             "Add a <title> that says what it shows, or use --alt.")
        if limit and len(self.about) > 1.5 * limit:
            self.warn(f"<title> and <desc> have {len(self.about)} characters. "
                      "Shorten them or give a shorter --alt: it is read aloud in one go.")
        return self.about
