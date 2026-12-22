"""Reads an SVG that somebody drew: its texts, their size and place, its colors. Makes the dark version and names what a reader could not read.

svg_chart.py --type svg uses it for your own drawing, readme_check.py for the pictures of a README.
Python 3.9 or later, standard library only.
"""
import math
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True  # Leave no cache files in the installed plugin.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mdviz_core as core  # noqa: E402
from mdviz_core import SMALL, SVG_NS, THEMES, WIDTH, px, text_width, verify_github_safe_svg  # noqa: E402

COLOR_KEYS = ("fill", "stroke", "color", "stop-color", "flood-color", "lighting-color")
_NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[-+]?\d+)?"
OWN_KEYS = ("transform", "transform-origin", "transform-box", "display", "zoom", "scale", "translate", "rotate", "offset-path")  # Not inherited.
UNITS = {"": 1, "px": 1, "pt": 96 / 72, "pc": 16, "in": 96, "cm": 96 / 2.54, "mm": 96 / 25.4}
_TAG = r"""<(?![!?])(?:[^<>"']|"[^"]*"|'[^']*')*>"""
_ROOT = re.compile(rf"""(?:\s|<\?.*?\?>|<!--.*?-->|<!DOCTYPE(?:[^<>"']|"[^"]*"|'[^']*')*>)*{_TAG}""", re.S)
_MARKUP = re.compile(rf"<!--.*?-->|<\?.*?\?>|<!\[CDATA\[.*?\]\]>|{_TAG}|[^<]+", re.S)
# Comments, texts and addresses are passed over. What is left can be a color, or belongs to a selector when { comes before ; and }.
# The word white is only a color in the value of a property that takes colors: it can also be the name of a font.
_COLOR = re.compile(r"""/\*.*?(?:\*/|\Z)|"[^"]*"|'[^']*'|url\([^)]*|&\w+;|[{};]|(?<![\w-])(?P<key>[\w-]+)(?:\s|/\*(?:[^*]|\*(?!/))*\*/)*:|(?P<color>(?<![&\w])#[0-9a-f]{3,8}\b|\b(?:rgb|hsl)a?\([^)]*\))"""
                    r"""|(?<![\w-])(?P<white>white)(?![\w-])|\b(?:rgb|hsl)a?\([^)]*\Z""", re.I | re.S)
_TAKES_COLORS = re.compile(r"fill|stroke|filter|background|border[\w-]*|outline|[\w-]*color|[\w-]*shadow|--[\w-]+", re.I)
_URL = re.compile(r"url\(\s*['\"]?#([^)'\"\s]+)")
_ANIMATED = re.compile(r"""\sattributeName\s*=\s*["']\s*([\w-]+)""")
_CSS_TEXT = r""""(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|\\."""  # A text in quotation marks, or a sign that stands for itself.
_COMMENT = re.compile(rf"({_CSS_TEXT})|/\*.*?(?:\*/|\Z)", re.S)
_FUNCTION = re.compile(r"\b(\w+)\s*\(([^()]*)\)")
_TURNS = ("translate", "translatex", "translatey", "translatez", "translate3d", "rotate", "rotatez", "skew", "skewx", "skewy")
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
    in_style, animated, depth = False, "", 0  # animated: the attribute that an <animate> or <set> changes. depth: open elements that stay as they are.
    return _MARKUP.sub(part, svg)


def long_hex(color):
    """#rrggbb in small letters for a color written as #rgb, with full opacity, as rgb() with whole numbers or as white. Others only get small letters."""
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
                if family < len(words) and not re.match(r"\.?\d", words[family]) and re.fullmatch(rf"{_NUMBER}(?:[a-z]+|%)?", word, re.I):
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
    """What stands before the braces of each rule and what stands in them. An at-rule without braces has an empty block."""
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
    """(rules of <style> as (steps of the selector, declarations), the weakest first; selectors and at-rules that are not read)."""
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
                rules.append(((marks.count("#"), marks.count("."), sum(tag != "*" for _, tag, _ in steps)), steps, found))
    return [rule[1:] for rule in sorted(rules, key=lambda rule: rule[0])], unread


def read_selector(selector):
    """The steps of a selector such as "g.legend > text": (whether it must be a child, tag, [".class", "#id"]). None for other selectors."""
    steps = [re.fullmatch(r"(>?)(\*|[^\W\d][\w-]*)?((?:[.#][\w-]+)*)", part) for part in re.sub(r">\s*", " >", selector).split()]
    if not steps or steps[0] is None or steps[0][1] or not all(step and (step[2] or step[3]) for step in steps):
        return None
    return [(bool(step[1]), step[2] or "*", re.findall(r"[.#][\w-]+", step[3])) for step in steps]


def fits(steps, node, parents):
    """Whether a selector chooses an element."""
    places = [node]  # The elements that a step may choose, from the inside to the outside.
    for left in range(len(steps) - 1, -1, -1):
        child, tag, marks = steps[left]
        places = [part for part in places if tag in ("*", part.tag.rpartition("}")[2])
                  and {f"#{part.get('id')}", *(f".{name}" for name in part.get("class", "").split())}.issuperset(marks)]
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


def simple_steps(steps):
    """The steps of a transform without a turn by 0 or 360 degrees. A matrix that only moves and scales becomes these two steps."""
    for kind, v in steps:
        if kind == "matrix" and len(v) == 6 and v[0] > 0 and math.isclose(v[0], v[3], rel_tol=1e-6) and max(map(abs, v[1:3])) < 1e-6 * v[0]:
            yield from (("translate", v[4:]), ("scale", v[:1]))
        elif not (kind in ("rotate", "skewX", "skewY") and v and no_turn(v[0])):
            yield kind, v


def css_transform(value, size, rem):
    """A CSS transform as steps of the attribute (function, numbers). "turn" moves the place only. None: it may change the size and is not read."""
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
    return [("turn", [])] if names <= {*_TURNS, "calc", "min", "max", "clamp"} else None  # For example translate(calc(1px + 2em))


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


def read_drawing(root):
    """What an SVG shows: lines (left, top, right, bottom, text, size), boxes (left, top, right, bottom), sizes (size, text), plain (no fill),
    unread (what the check does not understand), scaled (what changes the size of a text and is not read),
    unplaced (texts in turned, skewed or stretched parts or on a path, where only the size is known: they are not in lines).
    """
    rules, unread = css_rules(root)
    lines, boxes, sizes, plain, scaled, unplaced, rem = [], [], [], {}, [], [], 16.0
    parents, ids, uses = {part: node for node in root.iter() for part in node}, {}, iter(range(10000))
    for node in root.iter():
        ids.setdefault(node.get("id"), node)
    used = set(_URL.findall(" ".join([style_css(root), *(v for node in root.iter() for v in node.attrib.values())])))

    def number(node, key, whole, style, default=0.0):
        """The (first) length of an attribute. What cannot be read has no place."""
        first = re.split(r"[\s,]+", node.get(key, "").strip())[0]
        value = length(first, style[":size"], rem, whole) if first else default
        if value is None:
            unread.append(f"{key}={first}")
        return math.nan if value is None else value

    def style_of(node, before):
        style = {":size": 16.0, ":unread": (), ":scaled": (), ":level": 2}  # No CSS property begins with a colon.
        style.update((key, value) for key, value in before.items() if key not in OWN_KEYS)
        pairs = [(key, node.get(key)) for key in ("font-size", "font-weight", "font-family", "text-anchor", "fill", "visibility", "display",
                                                  "transform-origin") if node.get(key)]
        for steps, found in rules:
            if fits(steps, node, parents):
                pairs += found.items()
        pairs += declarations(node.get("style", "")).items()
        new = {key: value.partition("!")[0].strip() for key, value in sorted(pairs, key=lambda pair: "!" in pair[1])}  # !important wins.
        new = {key: value for key, value in new.items() if value != "inherit"}
        style.update(new)
        if "font-size" in new:
            size = length(new["font-size"], style[":size"], 16.0 if node is root else rem, style[":size"])
            if size is None:
                style[":unread"] = (f"font-size:{new['font-size']}",)
            else:
                style[":size"] = size
                style[":unread"] = style[":unread"] if re.search(r"(?<!r)em$|%$", new["font-size"], re.I) else ()
        style[":space"] = node.get(f"{core.XML_NS}space", style.get(":space"))
        place(node, style)
        return style

    def place(node, style):
        """Adds the steps of the transform, and what else moves an element or changes its size."""
        css, names, level = style.get("transform"), [], 2
        steps = [(kind, [float(n) for n in re.findall(_NUMBER, values)]) for kind, values in _FUNCTION.findall(node.get("transform", ""))]
        if css is not None:
            steps = css_transform(css, style[":size"], rem)
            level = 1 if node is root else 2  # The whole picture turns around its middle.
        if steps is None:
            names.append(f"transform:{css}")
        else:
            steps = list(simple_steps(steps))
        names += [f"{key}:{style[key]}" for key in ("zoom", "scale") if style.get(key, "1").lower() not in ("1", "1 1", "100%", "none", "normal")]
        if names:  # Neither the size nor the place is known.
            level = 0
        elif any(kind == "matrix" or (kind == "scale" and set(v) != {1.0}) for kind, v in steps):
            names += [f"{key}:{style[key]}" for key, usual in (("transform-origin", r"(?:(?:0(?:px|%)?|left|top)(?:\s+|$))+"), ("transform-box", "view-box"))
                      if key in style and not re.fullmatch(usual, style[key], re.I)]
            level = 1 if names else level
        if node.get("textLength"):  # Without lengthAdjust only the space between the letters changes.
            names += ["textLength"] if node.get("lengthAdjust") == "spacingAndGlyphs" else []
        if not all(stays(style.get(key, "none")) for key in ("translate", "rotate", "offset-path")):
            level = min(level, 1)
        style.update({":steps": steps or [], ":scaled": (*style[":scaled"], *names), ":level": min(level, style[":level"])})

    def add_text(node, style, dx, dy, scale, level, view):
        """The lines of a <text>. A part without x goes on after the previous letters, and dx and dy move it."""
        chunks = []  # [x, y, [text, style, dx, dy]...]

        def read(part, look):
            x, y = (number(part, key, whole, look) if part is node or part.get(key) else None for key, whole in zip("xy", view))
            if x is not None or y is not None:
                chunks.append([x, y])
            chunks[-1].append([part.text or "", look, number(part, "dx", view[0], look), number(part, "dy", view[1], look)])
            for inner in part:
                inside = style_of(inner, look) if inner.tag in (f"{SVG_NS}tspan", f"{SVG_NS}a", f"{SVG_NS}textPath") else {"display": "none"}
                if inside.get("display", "").lower() != "none":
                    read(inner, inside)
                chunks[-1].append([inner.tail or "", look, 0.0, 0.0])

        read(node, style)
        runs = [run for chunk in chunks for run in chunk[2:] if is_visible(run[1])]
        if any(text.strip() and not look.get("fill") for text, look, _, _ in runs):
            plain[node] = repr(" ".join("".join(run[0] for run in runs).split()))
        for text, look, _, _ in runs:
            if text.strip():
                unread.extend(look[":unread"])
                scaled.extend(look[":scaled"])
                level = min(level, look[":level"])
        if level < 1:
            return
        own_width = any(part.get("textLength") for part in node.iter())  # The author has set the width, so it is not compared with a guess.
        x = y = 0.0
        for new_x, new_y, *runs in chunks:
            x, y, last = x if new_x is None else new_x, y if new_y is None else new_y, None
            for run in runs:
                if "pre" not in run[1].get("white-space", "") and run[1][":space"] != "preserve":
                    run[0] = re.sub(r"\s+", " ", run[0])
                    run[0] = run[0].lstrip() if last is None or last[0].endswith(" ") else run[0]
                    last = run if run[0] else last
            if last:
                last[0] = last[0].rstrip()
            wide = [text_width(text, look[":size"], bool(re.match(r"bold|[6-9]00", look.get("font-weight", ""))),
                               "mono" in look.get("font-family", "").lower()) for text, look, _, _ in runs]
            anchor = next((look.get("text-anchor") for text, look, _, _ in runs if text.strip()), None)
            x -= (sum(wide) + sum(run[2] for run in runs)) * {"middle": 0.5, "end": 1}.get(anchor, 0)
            rows, new_row = [], True  # Letters at one height: [left, right, y, [text, size]...]
            for (text, look, move, step), width in zip(runs, wide):
                x, y, new_row = x + move, y + step, new_row or bool(step)
                if not is_visible(look):  # Its room stays empty, also at the beginning of a line.
                    x, new_row = x + width, new_row or not any(part.strip() for part, _ in rows[-1][3:])
                    continue
                if new_row:
                    rows.append([x, x, y])
                    new_row = False
                x += width
                rows[-1][1] = x
                rows[-1].append((text, look[":size"]))
            for left, right, base, *parts in rows:
                shown = " ".join("".join(text for text, _ in parts).split())
                if not shown:
                    continue
                used_sizes = [size for text, size in parts if text.strip()]
                high = max(used_sizes)
                sizes.append((min(used_sizes) * scale, shown))
                if level < 2:
                    unplaced.append(shown)
                elif not own_width and math.isfinite(left + right + base):
                    lines.append((dx + scale * left, dy + scale * (base - high * 0.76), dx + scale * right, dy + scale * (base + high * 0.2),
                                  shown, high * scale))

    def enter(node, shown, style, dx, dy, scale, level, view):
        """The place inside a nested <svg> or a <symbol>. shown: the <use> that shows it."""
        wide, high = (number(shown if shown is not None and shown.get(key) else node, key, whole, style, whole)
                      for key, whole in zip(("width", "height"), view))
        box, how = view_box(node), node.get("preserveAspectRatio", "")
        if wide <= 0 or high <= 0:  # This shows nothing.
            return dx, dy, scale, -1, view
        if not box or not math.isfinite(wide + high):
            return dx, dy, scale, level if box is None else min(level, 1), (wide, high)
        across, down = wide / box[2], high / box[3]
        if "none" in how and across != down:  # The letters are stretched.
            zoom, level = min(across, down), min(level, 1)
        else:
            zoom = max(across, down) if "slice" in how else min(across, down)
        side = [{"Min": 0, "Max": 1}.get(found, 0.5) for found in (re.findall("M(?:in|id|ax)", how) + ["Mid", "Mid"])[:2]]
        return (dx + scale * ((wide - zoom * box[2]) * side[0] - zoom * box[0]), dy + scale * ((high - zoom * box[3]) * side[1] - zoom * box[1]),
                scale * zoom, level, box[2:])

    def walk(node, before, dx, dy, scale, level, view, shown=None, chain=(root,)):
        """level: 2 shows texts and boxes, 1 has no known places, 0 only paints shapes (arrowheads, patterns), -1 is not shown."""
        tag = node.tag[len(SVG_NS):] if node.tag.startswith(SVG_NS) else ""
        if tag in ("", "title", "desc", "style", "metadata"):
            return
        style = style_of(node, before)
        level = -1 if style.get("display", "").lower() == "none" else min(level, style[":level"])
        if tag in ("marker", "pattern"):
            level = 0 if node.get("id") in used else -1
        elif tag in ("defs", "clipPath", "mask") or (tag == "symbol" and shown is None):
            level = -1
        for kind, v in style[":steps"]:
            if kind == "translate" and v:
                dx, dy = dx + scale * v[0], dy + scale * (v[1] if len(v) > 1 else 0)
            elif kind == "scale" and v and v[0] > 0 and (len(v) == 1 or v[0] == v[1]):
                scale *= v[0]
            else:
                level = min(level, 1)
                scale *= math.hypot(*v[2:4]) if kind == "matrix" and len(v) == 6 else abs(v[-1]) if kind == "scale" and v else 1
        if tag == "use" or (tag == "svg" and node is not root):
            dx, dy = dx + scale * number(node, "x", view[0], style), dy + scale * number(node, "y", view[1], style)
        if tag == "use":
            target = ids.get((node.get("href") or node.get("{http://www.w3.org/1999/xlink}href") or "")[1:])
            if target is not None and target not in chain and level >= 0:
                if next(uses, None) is None:
                    unread.append("more than 10000 <use>")
                else:
                    walk(target, style, dx, dy, scale, level, view, node, (*chain, target))
            return
        if tag == "symbol" and shown is not None or tag == "svg" and node is not root:
            dx, dy, scale, level, view = enter(node, shown, style, dx, dy, scale, level, view)
        if tag == "text":
            if level >= 0:
                add_text(node, style, dx, dy, scale, min(level, 1) if node.find(f".//{SVG_NS}textPath") is not None else level, view)
            return
        area = tag in ("rect", "circle", "ellipse", "polygon") or len(re.findall(_NUMBER, node.get("d", node.get("points", "")))) > 4
        if area and tag != "line" and level >= 0 and is_visible(style) and not style.get("fill"):
            plain[node] = f"<{tag}>"
        if tag == "rect" and level > 1 and is_visible(style):
            x, y, wide, high = (number(node, key, whole, style) for key, whole in zip(("x", "y", "width", "height"), (*view, *view)))
            if math.isfinite(x + y + wide + high):
                boxes.append((dx + scale * x, dy + scale * y, dx + scale * (x + wide), dy + scale * (y + high)))
        for part in node:
            walk(part, style, dx, dy, scale, level, view, chain=chain)

    rem = style_of(root, {})[":size"]
    view = (view_box(root) or [0, 0, *(length(root.get(key, "")) or 0.0 for key in ("width", "height"))])[2:]
    walk(root, {}, 0.0, 0.0, 1.0, 2, view)
    return {"lines": lines, "boxes": boxes, "sizes": sizes, "plain": list(plain.values()), "unread": list(dict.fromkeys(unread)),
            "scaled": list(dict.fromkeys(scaled)), "unplaced": unplaced}


def mask_parts(root):
    """(ids of the gradients and patterns that only masks use, all elements in them and in masks). There a color says how much shows."""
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
    return {name for name in names if re.fullmatch("[a-z]+", name)} - {"none", "transparent", "inherit", "initial", "unset"}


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
        for color in sorted(color for color in written | named_colors(root, masked) if long_hex(color) not in known):
            self.warnings.append(f"{color} is not a color of the light theme, so it stays the same in the dark picture, while a text on it may change. "
                                 "See references/pictures.md")
        if any(node.get("href") or node.get("{http://www.w3.org/1999/xlink}href") for node in root.iter(f"{SVG_NS}a")):
            self.warnings.append("A link inside a picture does not work in a README. Take out <a> and use --link, which makes the whole picture a link.")
        self.inspect(root, box)

    def inspect(self, root, view):
        """Text that is too small for a phone, leaves the picture or its box, or lies on other text. Shapes that stay black."""
        lines, boxes, sizes, plain, unread, scaled, unplaced = read_drawing(root).values()
        x0, y0, x1, y1 = view[0], view[1], view[0] + view[2], view[1] + view[3]
        found, phone = [], core.PHONE_WIDTH / view[2]
        if plain:
            found.append(f"{plain[0]}{f' and {len(plain) - 1} more' if len(plain) > 1 else ''} without a fill: black in both pictures. "
                         f"Add fill=\"{THEMES['light']['text']}\" or, for lines, fill=\"none\".")
        small = sorted((size * phone, text) for size, text in sizes if size * phone < core.MIN_PHONE_TEXT)
        if small:
            found.append(f"{len(small)} of {len(sizes)} texts are smaller than {core.MIN_PHONE_TEXT:g} px on a phone, the smallest is "
                         f"{small[0][1]!r} with {small[0][0]:.1f} px. Draw {WIDTH} wide with text of {SMALL} px or more, and leave texts out.")
        found += [f"{name!r} is not read, so the size check may miss texts. Use tag, *, .class, #id, 'a b' and 'a > b' in <style>, "
                  "and lengths in px, em, rem or %." for name in unread]
        if scaled:
            found.append(f"{', '.join(repr(name[:60]) for name in scaled)} {'is' if len(scaled) == 1 else 'are'} not read, so the size check may miss a text. "
                         "Set the size with font-size, or with a plain scale(2) in transform.")
        for left, top, right, bottom, text, size in lines:
            if left < x0 - 1 or right > x1 + 1 or top < y0 - 1 or bottom > y1 + 1:
                found.append(f"{text!r} leaves the picture. It needs the space from x={px(left)} to x={px(right)}.")
                continue
            middle_y = (top + bottom) / 2
            around = [b for b in boxes if b[1] <= middle_y <= b[3] and b[3] - b[1] >= size * 1.1
                      and (b[0] <= left + 1 < b[2] or b[0] < right - 1 <= b[2])]
            if around:
                box = min(around, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
                over = max(right - box[2], box[0] - left)
                if over > 1:
                    found.append(f"{text!r} is up to {over:.0f} px wider than its box. Shorten the text or widen the box.")
        for i, a in enumerate(lines):
            for b in lines[i + 1:]:
                if min(a[2], b[2]) - max(a[0], b[0]) > 2 and min(a[3], b[3]) - max(a[1], b[1]) > 2:
                    found.append(f"{a[4]!r} and {b[4]!r} overlap.")
        self.warnings += found[:8] + ([f"There are {len(found) - 8} more places like these."] if len(found) > 8 else [])
        if unplaced:
            self.warn(f"The place of {', '.join(map(repr, unplaced[:3]))}{f' and {len(unplaced) - 3} more' if len(unplaced) > 3 else ''} is not checked, "
                      "because the text is turned, skewed, stretched, on a path or moved by CSS. "
                      "Look at the picture: text may leave it or its box, or lie on other text.")

    @staticmethod
    def colors(theme):
        one = [color for name, color in THEMES[theme].items() if name not in ("series", "tints")]
        return [*one, *THEMES[theme]["series"], *THEMES[theme]["tints"]]

    def render(self, theme):
        table = dict(zip((c.lower() for c in self.colors("light")), self.colors(theme)))
        text = re.sub(r"\n?<!-- md-viz svg \w+ -->", "", self.svg, count=1)
        text = recolor(text, lambda color: table.get(long_hex(color), color), self.kept)
        end = _ROOT.match(text).end()
        text = f"{text[:end]}\n<!-- md-viz svg {theme} -->{text[end:]}"
        verify_github_safe_svg(text)  # A damaged result must not replace the file of the user.
        return text

    def warn(self, message):
        self.warnings.append(message)

    def describe(self, limit=None):
        if not self.about:
            raise ValueError("The drawing has no <title> and no <desc>. Add a <title> that says what it shows, or use --alt.")
        if limit and len(self.about) > 1.5 * limit:
            self.warn(f"<title> and <desc> have {len(self.about)} characters. Shorten them or give a shorter --alt: it is read aloud in one go.")
        return self.about
