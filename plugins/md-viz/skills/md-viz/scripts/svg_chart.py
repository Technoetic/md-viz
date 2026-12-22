"""Draw README pictures as plain SVG from a JSON file, for the light and the dark theme of GitHub and readable on a phone.

Python 3.9 or later, standard library only. The JSON keys of every type: references/pictures.md.
"""
import argparse
from datetime import date
import difflib
from itertools import combinations, permutations
import json
import math
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True  # Leave no cache files in the installed plugin.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mdviz_core as core  # noqa: E402
from mdviz_core import esc, exact, finite, number_text, prepare_readme_slot, text_width, update_readme_slot, verify_github_safe_svg  # noqa: E402,F401

WIDTH, PAD = 640, 20
TITLE, LABEL, SMALL = 24, 20, 18  # 18 px on a 640 px picture is 10 px on a phone.
ARROW_GAP = 8  # Between the vertical pieces of two arrows that do not belong together.
SANS = ("-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', Helvetica, Arial, 'Apple SD Gothic Neo', "
        "'Malgun Gothic', 'Noto Sans KR', sans-serif")
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', 'Apple SD Gothic Neo', 'Malgun Gothic', monospace"

# Eight colors that stay apart for color-blind readers when they are used in this order.
COLOR_NAMES = ("blue", "orange", "teal", "yellow", "pink", "green", "purple", "red")
NEON = ("#00F5D4", "#FF2E93", "#C8FF00", "#FFBB54", "#C084FC", "#38BDF8", "#FF6B6B", "#A3E635")
THEMES = {
    "light": {"bg": "#ffffff", "panel": "#f6f8fa", "border": "#d1d9e0", "grid": "#e6eaef", "text": "#1f2328",
              "muted": "#59636e", "rest": "#8c959f", "accent": "#0969da", "tint": "#ddf4ff", "good": "#1a7f37",
              "warn": "#9a6700", "bad": "#cf222e", "low": "#cce3fd", "high": "#0e3d7e", "zero": "#efefef",
              "series": ("#0969da", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"),
              "tints": ("#fff1e5", "#d6f6ee", "#fff8c5", "#ffeff7", "#dafbe1", "#f1ebff", "#ffebe9")},
    "dark": {"bg": "#0d1117", "panel": "#151b23", "border": "#3d444d", "grid": "#262c36", "text": "#f0f6fc",
             "muted": "#9198a1", "rest": "#767e89", "accent": "#4493f8", "tint": "#172840", "good": "#3fb950",
             "warn": "#d29922", "bad": "#f85149", "low": "#0e3d7e", "high": "#cce3fd", "zero": "#383838",
             "series": ("#4493f8", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"),
             "tints": ("#39221a", "#0a2f2e", "#342a13", "#381d2e", "#0c3019", "#292942", "#392126")},
    "neon": {"bg": "#0B0F1A", "panel": "#131621", "border": "#27304A", "grid": "#1E293B", "text": "#F8FAFC",
             "muted": "#94A3B8", "rest": "#64748B", "accent": "#00F5D4", "tint": "#0E2A33", "good": "#C8FF00",
             "warn": "#FFBB54", "bad": "#FF2E93", "low": "#141D38", "high": "#FF2E93", "zero": "#1E293B", "series": NEON,
             "tints": ("#39221a", "#0a2f2e", "#342a13", "#381d2e", "#0c3019", "#292942", "#392126")},
}

COMMON_KEYS = "title show_title subtitle note accent width height"
KEYS = {
    "flow": ("steps", {"steps": "label note value detail code highlight table"}),
    "layers": ("layers arrows", {"layers": "title boxes highlight outside"}),
    "bar": ("items unit orientation max highlight series panels", {"items": "label value values text color"}),
    "line": ("x series unit area min max", {"series": "name values color"}),
    "kpi": ("items columns card_width", {"items": "label value delta note color"}),
    "timeline": ("tracks steps labels", {"tracks": "label active color"}),
    "heatmap": ("rows columns matrix vmin vmax unit cell_width", {}),
    "waterfall": ("items unit", {"items": "label value type color"}),
    "sankey": ("links unit", {"links": "source target value color"}),
    "donut": ("items unit center_label", {"items": "label value color"}),
    "radar": ("axes series max unit", {"series": "name values color"}),
    "hero": ("kicker tagline pills accent2 accent3", {}),
}
BOX_KEYS = "label note id to span highlight outside code"
PANEL_KEYS = "title subtitle items unit max highlight series"
ONE_TEXT = ("title subtitle note accent accent2 accent3 color label detail delta name unit kicker tagline center_label source target text "
            "orientation type").split()
TEXT_LISTS = "labels rows columns axes x pills text".split()
SWITCHES = "show_title arrows area highlight outside code".split()  # In a bar chart 'highlight' takes names.
ACCENT_HINTS = {"kpi": "cards have no main color. Give the items a 'color'.",
                "layers": "only a highlighted box or layer has the main color. Give one of them \"highlight\": true.",
                "waterfall": "only an increase has the main color. Give the items a 'color'."}
CHART_TYPES = tuple(KEYS)
MONTHS = "january february march april may june july august september october november december".split()
DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
SVG_NS = "{http://www.w3.org/2000/svg}"
YEAR, MONTH, DAY = r"(?:19|20)\d\d", r"(?:1[0-2]|0?[1-9])", r"(?:3[01]|[12]\d|0?[1-9])"
MM, DD, WEEK = r"(?:1[0-2]|0[1-9])", r"(?:3[01]|[12]\d|0[1-9])", r"(?:5[0-3]|[1-4]\d|0?[1-9])"
WORDS = "|".join([*MONTHS, "sept", *DAYS, "tues", "thurs?", *(name[:3] for name in (*MONTHS, *DAYS))])
# What only a date or a time has. Bare numbers, versions such as 1.10 and 2025.1, and names such as gpt-4 have nothing of it.
CALENDAR = re.compile("|".join([
    rf"(?<![\d./-])(?:{YEAR}(?:- ?{MONTH}- ?|/ ?{MONTH}/ ?|\. ?{MONTH}\. ?){DAY}|(?:{DAY}[-/.]{MONTH}|{MONTH}[-/.]{DAY})[-/.]{YEAR}|\d\d-{MM}-{DD}|{MM}-{DD}|"
    rf"(?:{MONTH}/{DAY}|{DAY}/{MONTH})(?:/\d\d)?|{YEAR}[-/]{MONTH}|{MONTH}/{YEAR}|{YEAR}\.{MM})(?![\d/-]|\.\d)",
    rf"(?<![\d.])(?:{DAY}\. ?{MONTH}|{YEAR}\. ?{MONTH})\.(?! ?\d)",
    r"(?:(?<=\d)T|(?<![\d:.]))(?:2[0-4]|[01]?\d):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?(?:Z\b)?(?![\d:])",
    r"(?<![^\W\d_])[ap](?:m(?![^\W\d_])|\.m\.)|오전|오후",
    rf"(?<![^\W\d_])(?:{WORDS})(?![^\W\d_])", rf"(?<![^\W\d_])(?:q ?[1-4]|h ?[12]|w ?{WEEK})(?!\d)", r"(?<!\d)(?:[1-4]q|[12]h)(?=\W|\d\d|\Z)",
    rf"(?<!\d)(?:{YEAR} ?년|\d\d ?년(?= ?(?:\d ?분기|\d\d? ?월|[상하]반기))|{MONTH} ?월|{DAY} ?일|(?:2[0-4]|1\d|0?\d) ?시(?: ?[0-5]?\d ?분)?|"
    rf"[1-4] ?분기|{WEEK} ?주차?)(?![^\W\d_])", r"[상하]반기|\([월화수목금토일]\)|(?<=[\d일] )[월화수목금토일](?:요일)?(?!\w)"]), re.I)
BESIDE = re.compile(rf"(?:(?:{YEAR}|\d\d?(?:st|nd|rd|th)?)(?!\w|\.\d)|[\s,./:()\[\]'’~–—-])*", re.I)  # Years, days and separators around it.


# --- Checks of the input -----------------------------------------------------------------------------------------
def check_keys(row, allowed, where, lists=""):
    """A key that is spelled wrong must not be ignored in silence, and a list must not be drawn with its brackets."""
    if not isinstance(row, dict):
        raise ValueError(f"{where} must be a JSON object")
    allowed = allowed.split()
    for key in row:
        if key not in allowed:
            close = difflib.get_close_matches(str(key).lower(), allowed, 1, 0.5)
            hint = f" Did you mean {close[0]!r}?" if close else ""
            raise ValueError(f"Unknown key {key!r} in {where}.{hint} Known keys: {', '.join(allowed)}")
    for key, value in row.items():
        if key in SWITCHES and key not in lists.split() and value is not None and not isinstance(value, bool):
            raise ValueError(f"{key} in {where} must be true or false, not {json.dumps(value, ensure_ascii=False)[:60]}")
        many = isinstance(value, list) and (key in TEXT_LISTS or key in lists.split())
        if many or key in ONE_TEXT:
            for i, entry in enumerate(value if many else [value]):
                if (isinstance(entry, (bool, list, dict)) or (many and entry is None and key != "text")
                        or (isinstance(entry, float) and not math.isfinite(entry)) or (key == "unit" and isinstance(entry, (int, float)))):
                    raise ValueError(f"{key}{f'[{i}]' if many else ''} in {where} must be a text, not {json.dumps(entry, ensure_ascii=False)[:60]}")


def rows_of(spec, key, where, *required):
    values = spec.get(key)
    if not isinstance(values, list) or not values:
        raise ValueError(f"{where} needs a non-empty list {key!r}")
    for i, row in enumerate(values):
        missing = [name for name in required if not isinstance(row, dict) or row.get(name) is None]
        if missing:
            raise ValueError(f"{key}[{i}] in {where} needs {', '.join(repr(m) for m in missing)}")
    return values


def whole(value, field, low, high):
    number = finite(value, field)
    if not number.is_integer() or not low <= number <= high:
        raise ValueError(f"{field} must be a whole number from {low} to {high}")
    return int(number)


def texts(value, show=str):
    """One text or a list of texts. show is number_text where a number is an amount and not a name."""
    return [show(v) for v in value] if isinstance(value, list) else [] if value is None else [show(value)]


def said(row, key, show=str):
    """The text of a key, or "" when it is missing. The number 0 is not missing."""
    return "" if row.get(key) is None else show(row[key])


def check_spec(kind, spec):
    if kind not in KEYS:
        raise ValueError(f"Unsupported picture type {kind!r}. Choose from {', '.join(CHART_TYPES)}")
    keys, inner = KEYS[kind]
    check_keys(spec, f"{keys} {COMMON_KEYS}", kind, "series highlight" if kind == "bar" else "")
    for key, allowed in inner.items():
        for i, row in enumerate(spec.get(key) if isinstance(spec.get(key), list) else []):
            check_keys(row, allowed, f"{key}[{i}]")


# --- Colors ------------------------------------------------------------------------------------------------------
def luminance(color):
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
              for v in (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a, b):
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def mix(a, b, share):
    share = max(0.0, min(1.0, share))
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - share) + int(b[i:i + 2], 16) * share):02x}" for i in (1, 3, 5))


def visible(color, background):
    """Move a color toward black or white until it has the 3:1 contrast that marks need."""
    end = "#ffffff" if luminance(background) < 0.18 else "#000000"
    return next(c for c in (mix(color, end, step / 20) for step in range(21)) if contrast(c, background) >= 3)


def distance(a, b):
    """How far two colors are apart: 0 for the same one, 441 for black and white."""
    return math.dist(*([int(color[i:i + 2], 16) for i in (1, 3, 5)] for color in (a, b)))


def closest(colors):
    """The smallest distance between two of the colors."""
    return min(distance(a, b) for a, b in combinations(colors, 2))


def ink_on(fill):
    return "#ffffff" if contrast("#ffffff", fill) >= contrast("#000000", fill) else "#000000"


# --- Drawing -----------------------------------------------------------------------------------------------------
def px(value):
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


class Canvas:
    """Shapes of one picture. It remembers where every text is and reports texts that leave the picture or collide."""

    def __init__(self, kind, spec, theme):
        self.kind, self.spec, self.theme, self.t = kind, spec, theme, THEMES[theme]
        self.width = whole(spec.get("width", WIDTH), "width", 320, 2000)
        self.inner = self.width - 2 * PAD
        self.shapes, self.boxes, self.warnings = [], [], []
        self.head, self.rows = [], []  # The numbers as text: for the alt text, <desc> and the table.
        self.short = ""  # A shorter text for alt, when the numbers do not read well in one line.
        self.about = ""  # What the numbers belong to, when the picture has no room for it.
        self.accent = self.color("accent")

    def color(self, value, theme=None):
        """A color by its name or hex value, as this picture shows it, or the picture in another theme."""
        if value is None:
            return None
        name, t = str(value), THEMES[theme or self.theme]
        if name in COLOR_NAMES:
            return t["series"][COLOR_NAMES.index(name)]
        if name == "accent":
            main = self.spec.get("accent")
            return t["accent"] if main in (None, "accent") else self.color(main, theme)
        if name in ("rest", "good", "warn", "bad"):
            return t[name]
        if not core.HEX_RE.fullmatch(name):
            raise ValueError(f"Unknown color {name!r}. Use a name ({', '.join(COLOR_NAMES)}, accent, rest, good, warn, bad), "
                             "which fits both themes, or a 6-digit hex color such as #0969da")
        return visible(name, t["bg"])

    def in_all(self, value):
        """A color in the light and in the dark picture, because both have to choose the same entries of the palette."""
        return tuple(self.color(value, theme) for theme in (("neon",) if self.theme == "neon" else ("light", "dark")))

    def palette(self, rows, more=()):
        """One color for each row: its own, or the next one that looks different from accent and from the colors of the other rows.

        more holds pairs of a row number and a color that is used somewhere else for this row, or None and a color of no row.
        The other rows avoid it as long as enough colors are left. When every color looks like a given one, the most different one is taken.
        """
        shown = {name: self.in_all(name) for name in (*COLOR_NAMES, "accent")}
        gaps = [closest(colors) for colors in zip(*(shown[name] for name in COLOR_NAMES))]  # The palette says how close is too close.

        def unlike(one, others):
            """How different a color looks from the closest other one: 1 is enough, 0 is the same color in one of the pictures."""
            return min([1, *(distance(a, b) / gap for other in others for a, b, gap in zip(one, other, gaps))])

        count, out = len(COLOR_NAMES), []
        used = [self.in_all(row["color"]) for row in rows if row.get("color") is not None]
        more = [(k, self.in_all(color)) for k, color in more if color is not None]
        for i, row in enumerate(rows):
            if row.get("color") is not None:
                out.append(self.color(row["color"]))
                continue
            order = [*COLOR_NAMES[i:], *COLOR_NAMES[:i]]  # From the place of the row on, then from the start.
            order = ["accent", *order] if i == 0 else [*order, "accent"]
            elsewhere = [color for k, color in more if k != i]
            looks = {name: (unlike(shown[name], used if name == "accent" else [*used, shown["accent"]]), unlike(shown[name], elsewhere)) for name in order}
            name = max(order, key=looks.get)
            if not looks[name][0] or (i >= count and len(set(used)) >= count):
                raise ValueError(f"More than {count} colors cannot be told apart. Combine the small ones in one 'Other' entry.")
            used.append(shown[name])
            out.append(self.color(name))
        return out

    def add(self, shape):
        self.shapes.append(shape)

    def text(self, x, y, value, size=LABEL, bold=False, fill="text", anchor="start", mono=False):
        value = core.clean_text(value)
        if not value.strip():
            return
        wide = text_width(value, size, bold, mono)
        left = x - (wide if anchor == "end" else wide / 2 if anchor == "middle" else 0)
        self.boxes.append((left, y - size * 0.76, left + wide, y + size * 0.2, value))
        extra = f' text-anchor="{anchor}"' if anchor != "start" else ""
        extra += ' font-weight="600"' if bold else ""
        extra += f' font-family="{MONO}" xml:space="preserve"' if mono else ""
        self.add(f'<text x="{px(x)}" y="{px(y)}" font-size="{px(size)}" fill="{self.t.get(fill, fill)}"{extra}>{esc(value)}</text>')

    def fit(self, value, width, size=LABEL, bold=False, mono=False, lines=2):
        """Lines that fit into the width. Text that is cut is reported."""
        out, complete = core.wrap(core.clean_text(value), max(width, size), size, bold, mono, lines)
        if not complete:
            self.warn(f"{value!r} is cut to {' '.join(out)!r}. Use a shorter text.")
        return out

    def warn(self, message):
        if message not in self.warnings:
            self.warnings.append(message)

    def block(self, x, y, lines, size=LABEL, step=None, **style):
        """Lines of text below each other. y is the top. Returns the new y."""
        step = step or size * 1.32
        for line in lines:
            self.text(x, y + size * 0.98, line, size, **style)
            y += step
        return y

    def rect(self, x, y, width, height, fill, stroke=None, radius=0, dash=False, line=1.5):
        extra = f' rx="{px(radius)}"' if radius else ""
        extra += f' stroke="{self.t.get(stroke, stroke)}" stroke-width="{px(line)}"' if stroke else ""
        extra += ' stroke-dasharray="7 5"' if dash else ""
        self.add(f'<rect x="{px(x)}" y="{px(y)}" width="{px(width)}" height="{px(height)}" fill="{self.t.get(fill, fill)}"{extra}/>')

    def line(self, x1, y1, x2, y2, stroke="border", width=1, dash=""):
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<line x1="{px(x1)}" y1="{px(y1)}" x2="{px(x2)}" y2="{px(y2)}" stroke="{self.t.get(stroke, stroke)}" '
                 f'stroke-width="{px(width)}"{extra}/>')

    def bar(self, x0, x1, y, thick, fill):
        """A horizontal bar from the baseline x0 to the value x1, rounded only at the value."""
        if x0 == x1:
            return
        if abs(x1 - x0) < 1:
            x1 = x0 + (1 if x1 > x0 else -1)
        r = min(4, abs(x1 - x0) / 2)
        s = 1 if x1 > x0 else -1
        self.add(f'<path data-from="{px(x0)}" data-to="{px(x1)}" d="M{px(x0)} {px(y)}H{px(x1 - s * r)}Q{px(x1)} {px(y)} {px(x1)} {px(y + r)}'
                 f'V{px(y + thick - r)}Q{px(x1)} {px(y + thick)} {px(x1 - s * r)} {px(y + thick)}H{px(x0)}Z" fill="{fill}"/>')

    def arrow(self, points, stroke="muted"):
        """A line through the points with a head at the last one."""
        (px0, py0), (x, y) = points[-2], points[-1]
        d = "M" + "L".join(f"{px(a)} {px(b)}" for a, b in points[:-1]) + f"L{px(x)} {px(y - 2)}"
        color = self.t.get(stroke, stroke)
        self.add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round"/>'
                 f'<path d="M{px(x - 6)} {px(y - 8)}H{px(x + 6)}L{px(x)} {px(y)}Z" fill="{color}"/>')

    def header(self):
        y, title, subtitle = PAD - 4, said(self.spec, "title"), said(self.spec, "subtitle")
        if title and self.spec.get("show_title") is not False:
            y = self.block(PAD, y, self.fit(title, self.inner, TITLE, True, lines=3), TITLE, 30, bold=True)
        if subtitle:
            y = self.block(PAD, y + 1, self.fit(subtitle, self.inner, SMALL, lines=2), SMALL, 24, fill="muted")
        return y + (14 if y > PAD else 0)

    def legend(self, y, entries):
        """Color and name of each series, over as many lines as needed."""
        x = PAD
        for color, name in entries:
            name = self.fit(name, self.inner - 24, SMALL, lines=1)[0]
            wide = text_width(name, SMALL)
            if x > PAD and x + 24 + wide > self.width - PAD:
                x, y = PAD, y + 26
            self.rect(x, y + 3, 14, 14, color, radius=3)
            self.text(x + 21, y + 17, name, SMALL, fill="muted")
            x += 24 + wide + 20
        return y + 34

    def finish(self, y):
        note = said(self.spec, "note", number_text)
        if note:
            y = self.block(PAD, y + 4, self.fit(note, self.inner, SMALL, lines=3), SMALL, 24, fill="muted")
        if (self.kind in ACCENT_HINTS and self.theme != "neon" and self.spec.get("accent") is not None
                and not any(f'"{self.accent}"' in shape for shape in self.shapes)):  # The frame of neon has the main color.
            self.warn(f"'accent' changes nothing in this picture: {ACCENT_HINTS[self.kind]}")
        height = math.ceil(y + PAD - 6)
        for x0, y0, x1, y1, value in self.boxes:
            if x0 < -0.5 or y0 < -0.5 or x1 > self.width + 0.5 or y1 > height + 0.5:
                raise ValueError(f"{value!r} does not fit into the picture. Use a shorter text or fewer entries.")
        boxes = sorted(self.boxes, key=lambda box: box[1])
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                if b[1] >= a[3] - 1:
                    break
                if min(a[2], b[2]) - max(a[0], b[0]) > 1:
                    self.warn(f"{a[4]!r} and {b[4]!r} overlap. Use shorter texts or fewer entries.")
        small = min((float(s.split('font-size="')[1].split('"')[0]) for s in self.shapes if s.startswith("<text")), default=SMALL)
        if small * core.PHONE_WIDTH / self.width < core.MIN_PHONE_TEXT:
            self.warn(f"At width {self.width} the smallest text is {small * core.PHONE_WIDTH / self.width:.1f} px high on a phone. "
                      f"Leave out 'width' ({WIDTH} is the default).")
        title = said(self.spec, "title") or self.kind
        frame = f'<rect x="0.75" y="0.75" width="{px(self.width - 1.5)}" height="{px(height - 1.5)}" rx="12" fill="{self.t["bg"]}"'
        frame += f' stroke="{self.t["border"]}" stroke-width="1.5"/>' if self.theme == "neon" else "/>"
        if self.theme == "neon":
            frame += f'<rect x="12" y="0" width="{px(self.width - 24)}" height="4" rx="2" fill="{self.accent}"/>'
        return "\n".join([
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" height="{height}" viewBox="0 0 {self.width} {height}" '
            f'role="img" font-family="{SANS}">',
            f"<!-- md-viz {self.kind} {self.theme} -->",
            f"<title>{esc(title)}</title>",
            f"<desc>{esc(self.describe())}</desc>",
            frame, *self.shapes, "</svg>\n"]), self.width, height

    def describe(self, limit=None):
        """Title and numbers in one line. A limited text ends at a whole entry."""
        head = ". ".join(filter(None, (" ".join(text.split()) for text in (said(self.spec, "title"), self.about))))
        if limit and self.short:
            return ". ".join(part for part in (head, self.short) if part)
        parts = []
        for row in self.rows:
            cells = [" ".join(str(c).split()) for c in row]
            named = [f"{name} {cell}" if name and len(self.head) > 2 else cell for name, cell in zip(self.head[1:], cells[1:]) if cell]
            parts.append(f"{cells[0]}: {', '.join(named)}" if cells[0] and named else cells[0] or ", ".join(named))
        out = head
        for i, part in enumerate(parts):
            joined = f"{out}. {part}" if out == head and head else f"{out}; {part}" if out else part
            if limit and len(joined) > limit and i:
                return out + "; …"
            out = joined
        return out


def unit_text(value, unit, sign=False):
    text = number_text(value, sign)
    unit = str(unit or "")
    return f"{text} {unit}" if unit[:1].isascii() and unit[:1].isalpha() else text + unit


def nice_step(span, count):
    rough = span / count
    power = 10.0 ** math.floor(math.log10(rough))
    return next(m * power for m in (1, 2, 2.5, 5, 10) if m * power >= rough * 0.999)


def ticks_for(low, high, count=4):
    step = nice_step(high - low, count)
    first, last = math.floor(low / step + 1e-9), math.ceil(high / step - 1e-9)
    return [round(i * step, 12) for i in range(first, last + 1)]


def counts_evenly(labels):
    """Whether a reader can fill a gap: 1, 2, 3 or W1, W2 or 00, 04, 08 or 18:50, 19:00 or Jan 31, Feb 1."""
    def number(word):
        name = word[0].lower()
        if name in ("st", "nd", "rd", "th"):
            return ""
        return next((str(i + 1) for names in (MONTHS, DAYS) for i, full in enumerate(names) if name in (full, full[:3])), word[0])

    def even(values, cycle=None):
        """The same step every time. In a cycle the count starts again: 22, 23, 0, 1."""
        steps = {(b - a) % cycle if cycle else b - a for a, b in zip(values, values[1:])}
        return len(steps) == 1 and 0 not in steps and (not cycle or min(steps) * 2 <= cycle)

    labels = [re.sub(r"[A-Za-z]+", number, label) for label in labels]
    amounts = [re.fullmatch(r"([^\d+-]*)([-+]?\d[\d,]*(?:\.\d+)?)(\D*)", label) for label in labels]
    if all(amounts) and len({amount.group(1, 3) for amount in amounts}) == 1 and even([exact(amount[2].replace(",", "")) for amount in amounts]):
        return True
    parts = [re.split(r"(\d+)", label) for label in labels]
    if len({tuple(part[::2]) for part in parts}) > 1:
        return False
    rows = [[int(n) for n in part[1::2]] for part in parts]
    moving = [column for column in zip(*rows) if len(set(column)) > 1]
    if len(moving) == 1 and any(even(moving[0], cycle) for cycle in (None, 7, 12, 24, 60) if not cycle or max(moving[0]) <= cycle):
        return True
    if len(moving) == 2:  # Quarters, months, hours, weeks or minutes with the larger unit before or behind them.
        counts = [([high * base + low for high, low in zip(*pair)], base) for pair in (moving, moving[::-1]) for base in (4, 12, 24, 52, 60)]
        if any(even(count) or (base == 60 and max(count) < 1440 and even(count, 1440)) for count, base in counts):
            return True
    if len(rows[0]) not in (2, 3):
        return False
    for year, days in ((2023, 365), (2024, 366)):  # A date without a year may belong to a leap year.
        for order in permutations(range(3)):
            try:
                dates = [date(*((year, *row)[-3:][i] for i in order)).toordinal() for row in rows]
            except (ValueError, OverflowError):
                continue
            if even(dates) or (len(rows[0]) == 2 and even(dates, days)):
                return True
    return False


def dates_or_times(names):
    """Whether all names are dates or times. A reader knows what is missing between Jan 31 and Mar 31, 11 AM and 1 PM or H2 2024 and H2 2025."""
    pairs = [re.fullmatch(r"(\d\d?)/(\d\d?)", name) for name in names]
    if all(pairs):  # 1/8, 1/4, 1/2 are no dates: days follow each other and start again only with a new year.
        rows = [[int(n) for n in pair.groups()] for pair in pairs]
        if not any(all(a < b or a[0] - b[0] > 6 for a, b in zip(way, way[1:])) for way in (rows, [row[::-1] for row in rows])):
            return False
    return all(found and BESIDE.fullmatch(rest) for rest, found in (CALENDAR.subn(" ", name) for name in names))


def spread_labels(canvas, xs, labels, y, left, right, above=False):
    """Names along an axis, over two lines when one has no room for all. Returns the height of the second line.

    When two lines have no room either, some names are left out and a warning names them. A count such as 1, 2, 3 needs
    no second line and no warning, and dates and times need no warning. The first and the last name always stay.
    """
    named = [(x, " ".join(label.split())) for x, label in zip(xs, map(core.clean_text, labels)) if label.strip()]
    if not named:
        return 0
    names, room, pitch = [name for _, name in named], (right - left) * 0.45, xs[1] - xs[0] if len(xs) > 1 else right - left

    def place(x, *lines):
        wide = max(text_width(line, SMALL) for line in lines)
        start = max(left, min(x - wide / 2, right - wide))
        return start, start + wide, lines

    def apart(spots):
        return all(a[1] + 12 <= b[0] for a, b in zip(spots, spots[1:])) and all(end <= right + 0.01 for _, end, _ in spots)

    def halves(name):
        """A name that is wider than its step, in two lines of about the same length."""
        words = name.split() if text_width(name, SMALL) > pitch - 12 else [name]
        cuts = [(" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))]
        return min(cuts, key=lambda cut: max(text_width(line, SMALL) for line in cut), default=(name,))

    def rightward(starts, wide):
        starts = [max(starts[0], left), *starts[1:]]
        for i in range(1, len(starts)):
            starts[i] = max(starts[i], starts[i - 1] + wide[i - 1] + 12)
        return starts

    def leftward(starts, wide):
        starts = [*starts[:-1], min(starts[-1], right - wide[-1])]
        for i in range(len(starts) - 1, 0, -1):
            starts[i - 1] = min(starts[i - 1], starts[i] - wide[i - 1] - 12)
        return starts

    def settle(row):
        """The starts of the names of one line, moved apart where they touch, or None when a name would not stand at its step."""
        wide, starts = [text_width(name, SMALL) for _, name in row], [place(x, name)[0] for x, name in row]
        both = leftward(rightward(starts, wide), wide), rightward(leftward(starts, wide), wide)
        spots = [((one + other) / 2, w, x) for one, other, w, (x, _) in zip(*both, wide, row)]  # The mean keeps the space as well.
        good = all(max(left, x - w) - 0.01 <= start <= min(right - w, x) + 0.01 for start, w, x in spots)
        return [start for start, _, _ in spots] if good else None

    spots = [place(x, core.wrap(name, room, SMALL, lines=1)[0][0]) for x, name in named]
    complete, even = [place(x, name) for x, name in named], counts_evenly(names)
    if not even and not (spots == complete and apart(spots)):
        folded = [place(x, *halves(name)) for x, name in named]
        if apart(folded):
            for start, end, lines in folded:
                for i, line in enumerate(lines, 2 - len(lines) if above else 0):
                    canvas.text((start + end) / 2, y + 22 * i, line, SMALL, fill="muted", anchor="middle")
            return 22
        turns = [settle(named[i::2]) for i in (0, 1)] if len(named) > 1 else [None]
        if all(turns):  # In turns on the first and on the second line.
            for i, name in enumerate(names):
                canvas.text(turns[i % 2][i // 2], y + 22 * (i % 2), name, SMALL, fill="muted")
            return 22
    count = len(spots)
    for step in range(1, count + 1):
        chosen = list(range(0, count, step))
        if chosen[-1] != count - 1:
            if len(chosen) > 1 and spots[chosen[-1]][1] + 12 > spots[-1][0]:
                chosen.pop()
            chosen.append(count - 1)
        if apart([spots[i] for i in chosen]):
            break
    for i in chosen:
        canvas.text(spots[i][0], y, canvas.fit(names[i], room, SMALL, lines=1)[0], SMALL, fill="muted")
    if len(chosen) < count and not even and not dates_or_times(names):
        canvas.warn(f"The axis has no room for the names {', '.join(repr(name) for i, name in enumerate(names) if i not in chosen)}. "
                    "Use shorter or fewer names.")
    return 0


# --- Pictures ----------------------------------------------------------------------------------------------------
def draw_flow(c, spec):
    """What goes in, what happens to it and what comes out."""
    steps = rows_of(spec, "steps", "flow", "label")
    if not 2 <= len(steps) <= 9:
        raise ValueError("flow needs 2 to 9 steps. Show a longer process as two pictures or a list.")
    c.head = ["Step", "", "", ""]
    y = c.header()
    x = PAD + 30
    values = [number_text(s["value"]) if s.get("value") is not None else "" for s in steps]
    # An amount is the message. A word must not be louder than the name of the step.
    looks = [(TITLE, True) if re.search(r"\d", value) else (LABEL, False) for value in values]
    wide = max([text_width(value, *look) for value, look in zip(values, looks)]
               + [text_width(v, SMALL) for s in steps for v in texts(s.get("detail"), number_text)])
    right = min(wide, c.inner * 0.46)
    left = c.inner - 30 - (right + 16 if right else 0)
    any_highlight = any(s.get("highlight") for s in steps)
    dots = []
    for i, step in enumerate(steps):
        mono = bool(step.get("code"))
        active = step.get("highlight") if any_highlight else i > 0
        dots.append((y + 12, c.accent if active else c.t["rest"]))
        ya = c.block(x, y, c.fit(step["label"], left, LABEL, True, mono, lines=3), LABEL, 26, bold=True, mono=mono)
        note, detail = said(step, "note", number_text), said(step, "detail", number_text)
        if note:
            ya = c.block(x, ya, c.fit(note, left, SMALL, lines=3), SMALL, 24, fill="muted")
        yb = y
        if values[i]:
            size, bold = looks[i]
            yb = c.block(c.width - PAD, yb - (2 if bold else 0), c.fit(values[i], right, size, bold), size, 28 if bold else 26, bold=bold, anchor="end")
        if detail:
            yb = c.block(c.width - PAD, yb, c.fit(detail, right, SMALL), SMALL, 24, fill="muted", anchor="end")
        y = max(ya, yb)
        if step.get("table") not in (None, []):
            y = draw_cells(c, step["table"], x, y + 6, c.width - PAD - x) + 4
        c.rows.append([step["label"], note, values[i], detail])
        y += 16
    for (y0, _), (y1, _) in zip(dots, dots[1:]):
        c.arrow([(PAD + 8, y0 + 9), (PAD + 8, y1 - 9)])
    for yd, color in dots:
        c.add(f'<circle cx="{PAD + 8}" cy="{px(yd)}" r="6" fill="{color}"/>')
    return y - 6


def draw_cells(c, table, x, y, width):
    """A few rows of real output. The first row holds the column names."""
    if not isinstance(table, list) or not all(isinstance(r, list) and r and len(r) == len(table[0]) for r in table):
        raise ValueError("table must be a list of rows of the same length. The first row holds the column names.")
    for i, row in enumerate(table):
        for k, cell in enumerate(row):
            if isinstance(cell, (bool, list, dict)):
                raise ValueError(f"table[{i}][{k}] must be a text, a number or null, not {json.dumps(cell, ensure_ascii=False)[:60]}")
    table = [["" if cell is None else number_text(cell) for cell in row] for row in table]
    columns = [max(text_width(cell, SMALL, mono=True) for cell in col) for col in zip(*table)]
    space = width - 28 - 18 * (len(columns) - 1)
    if sum(columns) > space:
        columns = [w * space / sum(columns) for w in columns]
    c.rect(x, y, width, 25 * len(table) + 14, "panel", "border", 6, line=1)
    at = x + 14
    for col, wide in zip(zip(*table), columns):
        for i, cell in enumerate(col):
            shown = c.fit(cell, wide + 0.5, SMALL, mono=True, lines=1)[0]
            c.text(at, y + 25 * i + 25, shown, SMALL, fill="muted" if i == 0 else "text", mono=True)
        at += wide + 18
    return y + 25 * len(table) + 14


def draw_layers(c, spec):
    """Which parts there are and what they use: boxes in rows, arrows to the row below."""
    layers = rows_of(spec, "layers", "layers", "boxes")
    y = c.header()
    gap, above, names, wanted = 14, [], {}, []
    c.head = ["Part", "", ""]
    for n, layer in enumerate(layers):
        boxes = rows_of(layer, "boxes", f"layers[{n}]", "label")
        for i, box in enumerate(boxes):
            check_keys(box, BOX_KEYS, f"layers[{n}].boxes[{i}]", "note to")
        spans = [whole(b.get("span", 1), "span", 1, 6) for b in boxes]
        framed = bool(said(layer, "title") or layer.get("highlight") or layer.get("outside"))
        x = PAD + (14 if framed else 0)
        unit = (c.width - 2 * x - gap * (sum(spans) - 1)) / sum(spans)
        if unit < 96:
            raise ValueError(f"layers[{n}] has too many boxes next to each other. Use at most 5, or two layers.")
        row = []
        for box, span in zip(boxes, spans):
            key, wide = str(box["label"] if box.get("id") is None else box["id"]), unit * span + gap * (span - 1)
            if key in names:
                raise ValueError(f"Two boxes are called {key!r}. Give one of them an 'id'.")
            names[key] = n
            row.append({"key": key, "x0": x, "x1": x + wide, "to": None if box.get("to") is None else texts(box["to"]), "box": box,
                        "label": c.fit(box["label"], wide - 20, LABEL, True, bool(box.get("code")), lines=3),
                        "notes": [line for note in texts(box.get("note"), number_text) for line in c.fit(note, wide - 20, SMALL, lines=3)]})
            wanted += [(key, target, n + 1) for target in texts(box.get("to"))]
            c.rows.append([str(box["label"]), " ".join(texts(box.get("note"), number_text)), ", ".join(f"\u2192 {t}" for t in texts(box.get("to")))])
            x += wide + gap
        if above:
            routes = arrow_routes(c, above, row, framed) if spec.get("arrows") is not False else []
            start, y = y + 3, y + 34 + 14 * max([level for _, level, _ in routes if level] or [0])
            for x0, level, x1 in routes:
                turn = start + 9 + 14 * (level or 0)
                c.arrow([(x0, start), (x1, y - 4)] if level is None else [(x0, start), (x0, turn), (x1, turn), (x1, y - 4)])
        tall = max(22 + 26 * len(b["label"]) + 24 * len(b["notes"]) for b in row)
        if framed:
            head = c.fit(layer["title"], c.inner - 28, LABEL, True) if said(layer, "title") else []
            top, y = y, y + 14 + 27 * len(head)
            marked = bool(layer.get("highlight"))
            c.rect(PAD, top, c.inner, y - top + tall + 14, "tint" if marked else "bg", c.accent if marked else "border", 12,
                   bool(layer.get("outside")))
            c.block(c.width / 2, top + 10, head, LABEL, 27, bold=True, anchor="middle")
        for b in row:
            box, marked = b["box"], bool(b["box"].get("highlight"))
            c.rect(b["x0"], y, b["x1"] - b["x0"], tall, "tint" if marked else "bg" if framed else "panel",
                   c.accent if marked else "border", 10, bool(box.get("outside")))
            at = y + (tall - 26 * len(b["label"]) - 24 * len(b["notes"])) / 2 - 1
            at = c.block(middle(b), at, b["label"], LABEL, 26, bold=True, anchor="middle", mono=bool(box.get("code")))
            c.block(middle(b), at, b["notes"], SMALL, 24, fill="muted", anchor="middle")
        y += tall + (14 if framed else 0)
        above = row
    for key, target, n in wanted:
        if names.get(target) != n:
            where = "is not in the next layer" if target in names else "is not a box"
            raise ValueError(f"{key!r} points to {target!r}, which {where}. Arrows go to the layer below.")
    c.short = " \u2192 ".join((f"{layer['title']}: " if said(layer, "title") else "") + ", ".join(str(b["label"]) for b in layer["boxes"])
                             for layer in layers)
    return y + 8


def middle(box):
    return (box["x0"] + box["x1"]) / 2


def over(x, boxes, edge=8):
    return any(b["x0"] + edge <= x <= b["x1"] - edge for b in boxes)


def arrow_routes(c, above, below, framed):
    """Arrows between two layers as (x at the start, level of the turn, x at the end). A straight arrow has no level."""
    if all(a["to"] is None for a in above):
        spots = [middle(a) for a in above]
        if not framed and (len(below) > len(above) or not all(over(x, below) for x in spots)):
            spots = [middle(b) for b in below]
            if not all(over(x, above) for x in spots):
                raise ValueError("Say where the arrows go: add \"to\": [\"name of a box in the next layer\"] to the boxes, "
                                 "or \"arrows\": false")
        return [(x, None, x) for x in spots]
    direct, turning = [], []
    for a in above:
        targets = sorted((b for b in below if b["key"] in (a["to"] or [])), key=middle)
        straight = [middle(b) for b in targets if over(middle(b), [a], 16)]
        direct += [(x, None, x) for x in straight]
        bent = [b for b in targets if not over(middle(b), [a], 16)]
        step = min(24, (a["x1"] - a["x0"] - 24) / max(1, len(bent)))
        for i, b in enumerate(bent):
            x = middle(a) + (i - (len(bent) - 1) / 2) * step
            if straight:  # Leave beside the straight arrows, on the side of the target.
                x = min(straight) - step * (i + 1) if middle(b) < middle(a) else max(straight) + step * (len(bent) - i)
                x = max(a["x0"] + 12, min(x, a["x1"] - 12))
            end = max(b["x0"] + 16, min(x, b["x1"] - 16))
            if abs(end - x) < 0.5:
                direct.append((x, None, end))
            else:
                turning.append({"from": a["key"], "to": b["key"], "start": x, "end": end, "room": (b["x0"] + 16, b["x1"] - 16)})
    levels = turn_levels(turning)
    for one, other in on_top(turning, levels):
        starts = [r["start"] for r in turning if r["from"] != other["from"] and r["to"] != other["to"]]
        low, high = other["room"]
        free = [x for x in (low, high, *(s + d for s in starts for d in (-ARROW_GAP, ARROW_GAP)))
                if low <= x <= high and all(abs(x - s) >= ARROW_GAP - 1e-9 for s in starts)]
        other["end"] = min(free, key=lambda x: abs(x - other["end"]), default=other["end"])
    for one, other in on_top(turning, levels):
        c.warn(f"The arrows from {one['from']!r} to {one['to']!r} and from {other['from']!r} to {other['to']!r} run on top of each other. "
               "Change the order of the boxes.")
    return direct + [(r["start"], levels[r["to"]], r["end"]) for r in turning]


def beside(one, other):
    """The first arrow leaves its box where the second one, which shares neither start nor target, comes down."""
    return one["from"] != other["from"] and one["to"] != other["to"] and abs(one["start"] - other["end"]) < ARROW_GAP - 1e-9


def on_top(turning, levels):
    """Pairs of arrows that run on top of each other: the first one turns below the turn of the second one."""
    return [(one, other) for one in turning for other in turning if levels[one["to"]] > levels[other["to"]] and beside(one, other)]


def turn_levels(turning):
    """A height for the turn of each target. An arrow turns away before another one comes down at its place."""
    levels, waiting = {}, list(dict.fromkeys(r["to"] for r in turning))
    while waiting:
        late = {other["to"] for one in turning for other in turning if one["to"] in waiting and beside(one, other)}
        target = next((t for t in waiting if t not in late), waiting[0])
        waiting.remove(target)
        levels[target] = len(levels)
    return levels


def draw_bar(c, spec):
    if "panels" not in spec:
        vertical = spec.get("orientation", "horizontal")
        if vertical not in ("vertical", "horizontal"):
            raise ValueError("orientation must be 'vertical' or 'horizontal'")
        panels = [read_bars(c, spec)]
        y = draw_legend(c, panels[0], c.header())
        if vertical == "vertical":
            single = len(panels[0]["names"]) == 1
            bottom = vertical_bars(c, panels[0], y) if single else None
            if bottom:
                return bottom
            c.warn("The vertical bars have no room for all labels, so the bars are horizontal." if single else
                   "Vertical bars show one value for each label, so the bars of several series are horizontal. Leave 'orientation' out.")
        return horizontal_bars(c, panels[0], y, bar_rooms(c, panels))
    if "items" in spec:
        raise ValueError("Give a bar chart either 'items' or 'panels', not both")
    lost = [key for key in ("unit", "max", "highlight", "series") if key in spec]
    if lost or spec.get("orientation", "horizontal") != "horizontal":
        raise ValueError(f"With 'panels', put {lost[0]!r} into each panel" if lost else "The bars of 'panels' are always horizontal")
    y, given = c.header(), []
    for i, panel in enumerate(rows_of(spec, "panels", "bar", "items")):
        check_keys(panel, PANEL_KEYS, f"panels[{i}]", "series highlight")
        for j, item in enumerate(panel["items"] if isinstance(panel["items"], list) else []):
            check_keys(item, KEYS["bar"][1]["items"], f"panels[{i}].items[{j}]")
        given += [(None, item.get("color")) for item in rows_of(panel, "items", "bar", "label")]
    panels = [read_bars(c, panel, given) for panel in spec["panels"]]
    rooms = bar_rooms(c, panels)
    for i, (panel, bars) in enumerate(zip(spec["panels"], panels)):
        if i:
            c.line(PAD, y + 4, c.width - PAD, y + 4)
            y += 18
        if said(panel, "title"):
            y = c.block(PAD, y, c.fit(panel["title"], c.inner, LABEL, True), LABEL, 26, bold=True)
        if said(panel, "subtitle"):
            y = c.block(PAD, y, c.fit(panel["subtitle"], c.inner, SMALL), SMALL, 24, fill="muted")
        y = horizontal_bars(c, bars, draw_legend(c, bars, y + 6), rooms)
    return y


def read_bars(c, spec, given=()):
    """Check one panel. given holds the colors in all panels. Returns its labels, series names, rows of (number, text, color) and scale."""
    items = rows_of(spec, "items", "bar", "label")
    names = [str(n) for n in rows_of(spec, "series", "bar")] if "series" in spec else [""]
    unit = spec.get("unit", "")
    marked = texts(spec.get("highlight"))
    labels = [str(it["label"]) for it in items]
    several = "series" in spec
    unknown = [m for m in marked if m not in (names if several else labels)]
    if unknown:
        raise ValueError(f"highlight names {unknown[0]!r}, which is not a " + (
            f"series. With 'series' it takes their names: {', '.join(names)}" if several else "label"))
    if several:  # A marked series keeps a color of its own, the others are gray.
        colorful = [k for k, name in enumerate(names) if name in marked or not marked]
        fills = dict(zip(colorful, c.palette([{} for _ in colorful], given)))
    table = []
    for i, it in enumerate(items):
        for key, hint in (("color", "Mark a whole series with 'highlight'"), ("value", "Use 'values'")) if several else (("values", "Use 'value'"),):
            if it.get(key) is not None:
                raise ValueError(f"items[{i}].{key} works only {'without' if several else 'with'} 'series'. {hint}")
        values = it.get("values") if several else [it.get("value")]
        if not isinstance(values, list) or len(values) != len(names):
            raise ValueError(f"items[{i}] needs 'values' with {len(names)} numbers, one for each series")
        shown = it.get("text")
        shown = [None] * len(values) if shown is None else shown if isinstance(shown, list) else [shown]
        if len(shown) != len(values):
            raise ValueError(f"items[{i}].text needs one text for each value")
        row = []
        for k, value in enumerate(values):
            own = "" if shown[k] is None or not str(shown[k]).strip() else number_text(shown[k])
            if value is None and several:
                row.append((None, own or "–", None))  # A missing value is not zero.
                continue
            number = finite(value, f"items[{i}].value")
            if several:
                fill = fills.get(k, c.t["rest"])
            else:
                fill = c.color(it.get("color")) or (c.accent if not marked or labels[i] in marked else c.t["rest"])
            row.append((number, own or unit_text(value, unit), fill))
        table.append(row)
    numbers = [n for row in table for n, _, _ in row if n is not None]
    if not numbers:
        raise ValueError("bar needs at least one number")
    low, high = min(0.0, min(numbers)), max(0.0, max(numbers))
    if spec.get("max") is not None:
        limit = finite(spec["max"], "max")
        if limit <= 0 or limit < high:
            raise ValueError(f"max {number_text(spec['max'])} is smaller than the value {number_text(high)}")
        high = limit
    c.head = ["", *names] if several else ["", ""]
    before = f"{spec['title']}, " if said(spec, "title") and spec is not c.spec else ""
    c.rows += [[before + label, *(shown for _, shown, _ in row)] for label, row in zip(labels, table)]
    return {"labels": labels, "names": names, "table": table, "low": low, "span": finite(high - low, "axis range") or 1.0,
            "limited": spec.get("max") is not None}


def draw_legend(c, bars, y):
    if bars["names"] == [""]:
        return y
    colors = [next((row[k][2] for row in bars["table"] if row[k][2]), c.t["rest"]) for k in range(len(bars["names"]))]
    return c.legend(y, list(zip(colors, bars["names"])))


def bar_rooms(c, panels):
    """(room for the names or 0 when they stand above the bars, start of the bars, their length)"""
    values = max(text_width(shown, LABEL, True) for bars in panels for row in bars["table"] for _, shown, _ in row) + 10
    before = values if any(bars["low"] < 0 for bars in panels) else 0
    names = max(text_width(label, LABEL) for bars in panels for label in bars["labels"]) + 14
    names = names if names <= c.inner * 0.45 and c.inner - names - before - values >= 150 else 0
    left = PAD + names + before
    if c.width - PAD - values - left < 60:
        raise ValueError("The value texts are too long for a bar chart")
    return names, left, c.width - PAD - values - left


def horizontal_bars(c, bars, y, rooms):
    names_wide, left, length = rooms
    low, span, limited = bars["low"], bars["span"], bars["limited"]
    zero, top = left - low / span * length, y
    for label, row in zip(bars["labels"], bars["table"]):
        if names_wide:
            c.text(PAD + names_wide - 14, y + len(row) * 13 + 6, label, LABEL, anchor="end")
        else:
            y = c.block(PAD, y, c.fit(label, c.inner, LABEL), LABEL, 26) + 1
            c.line(zero, y, zero, y + 26 * len(row) - 2, "rest", 1.5)
        for number, shown, fill in row:
            if limited:
                c.rect(zero, y + 2, length + left - zero, 20, "grid", radius=4)
            if number is not None:
                end = zero + number / span * length
                c.bar(zero, end, y + 2, 20, fill)
                at = left + length if limited and number >= 0 else end
                c.text(at - 8 if number < 0 else at + 8, y + 19, shown, LABEL, True, anchor="end" if number < 0 else "start")
            else:
                c.text(zero + 8, y + 19, shown, LABEL, fill="muted")
            y += 26
        y += 11
    if names_wide:
        c.line(zero, top - 2, zero, y - 7, "rest", 1.5)
    return y


def vertical_bars(c, bars, y):
    labels, table, low, span = bars["labels"], bars["table"], bars["low"], bars["span"]
    step = c.inner / len(labels)
    wrapped = [core.wrap(label, step - 10, SMALL, lines=3) for label in labels]
    if not all(complete for _, complete in wrapped) or any(text_width(row[0][1], LABEL, True) > step - 6 for row in table):
        return None
    if any(text_width(word, SMALL) > step - 10 for label in labels for word in label.split()):
        return None
    height = whole(c.spec.get("height", 360), "height", 200, 1200) - 140
    top = y + 26
    zero = top + height * (1 + low / span)
    for i, (label, _) in enumerate(wrapped):
        number, shown, fill = table[i][0]
        x, wide = PAD + step * (i + 0.5), min(56, step * 0.6)
        end = zero - (number or 0) / span * height
        if bars["limited"]:
            c.rect(x - wide / 2, top, wide, zero - top, "grid", radius=3)
        if number:
            c.add(f'<rect data-from="{px(zero)}" data-to="{px(end)}" x="{px(x - wide / 2)}" y="{px(min(zero, end))}" '
                  f'width="{px(wide)}" height="{px(max(1, abs(end - zero)))}" rx="3" fill="{fill}"/>')
        if number is None:
            c.text(x, zero - 8, shown, LABEL, fill="muted", anchor="middle")
        else:
            c.text(x, end + 20 if number < 0 else (top if bars["limited"] else end) - 8, shown, LABEL, True, anchor="middle")
        c.block(x, top + height + (28 if low < 0 else 8), label, SMALL, 22, fill="muted", anchor="middle")
    c.line(PAD, zero, c.width - PAD, zero, "rest", 1.5)
    return top + height + (28 if low < 0 else 8) + 22 * max(len(lines) for lines, _ in wrapped) + 6


def read_series(spec, count, kind):
    out = []
    for i, row in enumerate(rows_of(spec, "series", kind, "values")):
        if not isinstance(row["values"], list) or len(row["values"]) != count:
            raise ValueError(f"series[{i}].values needs {count} numbers, one for each label")
        out.append((f"Series {i + 1}" if row.get("name") is None else str(row["name"]), [finite(v, f"series[{i}].values") for v in row["values"]], row))
    return out


def move_apart(places, gap, low, high):
    """The sorted places, at least a gap apart, each group as near to its places as possible."""
    groups = []  # (first place, count)
    for start in places:
        count = 1
        while True:
            start = max(low, min(start, high - gap * (count - 1)))
            if not groups or groups[-1][0] + gap * groups[-1][1] <= start + 1e-9:
                break
            first, more = groups.pop()
            start, count = (first * more + (start - gap * more) * count) / (more + count), more + count
        groups.append((start, count))
    return [start + gap * i for start, count in groups for i in range(count)]


def draw_line(c, spec):
    labels = [str(v) for v in rows_of(spec, "x", "line")]
    if len(labels) < 2:
        raise ValueError("line needs at least two x labels")
    series = read_series(spec, len(labels), "line")
    unit = spec.get("unit", "")
    values = [v for _, row, _ in series for v in row]
    low = finite(spec["min"], "min") if spec.get("min") is not None else min(0.0, min(values))
    high = finite(spec["max"], "max") if spec.get("max") is not None else max(max(values), 0.0 if low < 0 else low)
    if low > min(values) or high < max(values):
        raise ValueError("min and max must include all values")
    if high == low:
        high = low + (abs(low) or 1.0)
    change = finite(max(values) - min(values), "range") / finite(high - low, "axis range")
    if spec.get("min") is None and 0 < change < 0.15:
        c.warn(f"The line uses only {change:.0%} of the height. Set 'min' near {number_text(min(values))} to show the change, "
               "and say in the subtitle that the axis does not start at zero.")
    ticks = ticks_for(low, high)
    low, high = min(low, ticks[0]) if spec.get("min") is None else low, max(high, ticks[-1]) if spec.get("max") is None else high
    ticks = [t for t in ticks if low <= t <= high]
    y, colors = c.header(), c.palette([row for _, _, row in series])
    if len(series) > 1 or (series[0][2].get("name") is not None and not said(spec, "subtitle")):
        y = c.legend(y, list(zip(colors, (name for name, _, _ in series))))
    else:
        c.about = said(series[0][2], "name")
    whole_ticks = [number_text(int(t) if float(t).is_integer() else t) + (str(unit) if str(unit) in ("%", "°") else "") for t in ticks]
    last = [unit_text(row["values"][-1], unit) for _, _, row in series]
    left = PAD + max(text_width(t, SMALL) for t in whole_ticks) + 10
    right = c.width - PAD - max(text_width(t, LABEL, True) for t in last) - 12
    if right - left < 200:
        raise ValueError("The numbers take too much room. Use a larger unit, for example millions.")
    top = y + 12
    height = whole(spec.get("height", 330), "height", 200, 1200) - 110
    def at(value):
        return top + height * (1 - (value - low) / (high - low))
    for tick, shown in zip(ticks, whole_ticks):
        c.line(left, at(tick), right, at(tick), "rest" if tick == 0 else "grid")
        c.text(left - 10, at(tick) + 6, shown, SMALL, fill="muted", anchor="end")
    xs = [left + (right - left) * i / (len(labels) - 1) for i in range(len(labels))]
    room = int((height - 4) / 21) + 1
    if len(series) > room:
        c.warn(f"The right edge has no room for the last value of {', '.join(repr(name) for name, _, _ in series[room:])}. "
               "Show fewer series, or add --table to give the values as text.")
    order = sorted(range(min(room, len(series))), key=lambda i: at(series[i][1][-1]))
    spots = dict(zip(order, move_apart([at(series[i][1][-1]) + 7 for i in order], 21, top + 11, top + height + 7)))
    for i, (color, (_, row, _)) in enumerate(zip(colors, series)):
        points = " ".join(f"{px(x)},{px(at(v))}" for x, v in zip(xs, row))
        if len(series) == 1 and spec.get("area") is not False:
            base = px(at(max(low, min(high, 0.0))))
            c.add(f'<polygon points="{points} {px(xs[-1])},{base} {px(xs[0])},{base}" fill="{color}" fill-opacity="0.1"/>')
        c.add(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>')
        for k, (x, v) in enumerate(zip(xs, row)):
            if len(row) <= 20 or k == len(row) - 1:
                c.add(f'<circle cx="{px(x)}" cy="{px(at(v))}" r="4.5" fill="{color}" stroke="{c.t["bg"]}" stroke-width="2"/>')
        if i in spots:
            c.text(right + 11, spots[i], last[i], LABEL, True)
    more = spread_labels(c, xs, labels, top + height + 28, 4, c.width - 4)
    c.head = ["", *(name for name, _, _ in series)]
    c.rows = [[label, *(unit_text(row["values"][k], unit) for _, _, row in series)] for k, label in enumerate(labels)]
    return top + height + 38 + more


def draw_kpi(c, spec):
    items = rows_of(spec, "items", "kpi", "label", "value")
    more = [(said(it, "delta", number_text), said(it, "note", number_text)) for it in items]
    for it in items:
        if isinstance(it["value"], (int, float)):
            finite(it["value"])
    y = c.header()
    wanted = whole(spec.get("columns", 4 if len(items) in (4, 8) else 3), "columns", 1, 12)
    value_size = 32
    for columns in range(min(len(items), wanted, 4), 0, -1):
        wide = (c.inner - 12 * (columns - 1)) / columns
        room = wide - 28
        good = all(text_width(number_text(it["value"]), value_size, True) <= room
                   and core.wrap(it["label"], room, SMALL)[1] and core.wrap(note, room, SMALL, lines=3)[1]
                   and core.wrap(delta, room - 16, SMALL, lines=1)[1]
                   and all(text_width(w, SMALL) <= room for w in f"{it['label']} {note}".split()) for it, (delta, note) in zip(items, more))
        if good and (columns <= 3 or c.width > WIDTH):
            break
    c.head = ["", "", "", ""]
    for start in range(0, len(items), columns):
        cards = []
        for it, (delta, note) in list(zip(items, more))[start:start + columns]:
            c.rows.append([it["label"], number_text(it["value"]), delta, note])
            value = c.fit(number_text(it["value"]), room, value_size, True)
            label = c.fit(it["label"], room, SMALL)
            note = c.fit(note, room, SMALL, lines=3) if note else []
            delta = c.fit(delta, room - 16, SMALL, lines=1) if delta else []
            beside = delta and text_width(value[0], value_size, True) + text_width(delta[0], SMALL) + 28 <= room and len(value) == 1
            tall = 12 + 24 * len(label) + 38 * len(value) + (0 if beside or not delta else 32) + 24 * len(note) + 10
            cards.append((it, label, value, delta, note, beside, tall))
        tall = max(card[-1] for card in cards)
        for i, (it, label, value, delta, note, beside, _) in enumerate(cards):
            x = PAD + i * (wide + 12)
            c.rect(x, y, wide, tall, "panel", "border", 10, line=1)
            if it.get("color") is not None:
                c.rect(x, y + 14, 4, tall - 28, c.color(it["color"]), radius=2)
            at = c.block(x + 14, y + 12, label, SMALL, 24, fill="muted")
            chip = at + 9
            at = c.block(x + 14, at, value, value_size, 38, bold=True)
            if delta:
                cx = x + 14 + text_width(value[0], value_size, True) + 12 if beside else x + 14
                chip, at = (chip, at) if beside else (at + 2, at + 32)
                c.rect(cx, chip, text_width(delta[0], SMALL) + 16, 26, "bg", "border", 13, line=1)
                c.text(cx + text_width(delta[0], SMALL) / 2 + 8, chip + 19, delta[0], SMALL, anchor="middle")
            c.block(x + 14, at, note, SMALL, 24, fill="muted")
        y += tall + 12
    return y - 4


def draw_timeline(c, spec):
    tracks = rows_of(spec, "tracks", "timeline", "label", "active")
    steps = whole(spec.get("steps", len(spec["labels"]) if isinstance(spec.get("labels"), list) else 16), "steps", 2, 60)
    names = [str(v) for v in rows_of(spec, "labels", "timeline")] if spec.get("labels") is not None else [str(i + 1) for i in range(steps)]
    if len(names) != steps:
        raise ValueError(f"labels needs {steps} names, one for each step")
    for i, track in enumerate(tracks):
        if not isinstance(track["active"], list) or any(type(s) is not int or not 0 <= s < steps for s in track["active"]):
            raise ValueError(f"tracks[{i}].active must list step numbers from 0 to {steps - 1}")
    y = c.header()
    side = min(max(text_width(t["label"], LABEL) for t in tracks), c.inner * (0.36 if steps <= 30 else 0.28)) + 14
    gap = 4 if steps <= 20 else 2 if steps <= 40 else 1.5
    cell = (c.inner - side - gap * (steps - 1)) / steps
    if cell < 5:
        raise ValueError(f"{steps} steps are too narrow. Combine steps.")
    xs = [PAD + side + i * (cell + gap) for i in range(steps)]
    y += 28 + spread_labels(c, [x + cell / 2 for x in xs], names, y + 16, PAD + side, c.width - PAD, above=True)
    c.head = ["", ""]
    for i, track in enumerate(tracks):
        lines = c.fit(track["label"], side - 14, LABEL)
        tall = max(28, 24 * len(lines))
        c.block(PAD, y + (tall - 24 * len(lines)) / 2 + 1, lines, LABEL, 24)
        color = c.color(track.get("color")) or c.accent
        for s, x in enumerate(xs):
            c.rect(x, y + (tall - 28) / 2, cell, 28, color if s in track["active"] else "grid", radius=min(5, cell / 3))
        c.rows.append([track["label"], ", ".join(names[s] for s in sorted(set(track["active"]))) or "–"])
        y += tall + 10
    return y


def draw_heatmap(c, spec):
    rows = [str(v) for v in rows_of(spec, "rows", "heatmap")]
    cols = [str(v) for v in rows_of(spec, "columns", "heatmap")]
    matrix = rows_of(spec, "matrix", "heatmap")
    if len(matrix) != len(rows) or any(not isinstance(r, list) or len(r) != len(cols) for r in matrix):
        raise ValueError(f"matrix needs {len(rows)} rows with {len(cols)} numbers each")
    numbers = [[finite(v, "matrix cell") for v in r] for r in matrix]
    given = sorted((v for r in matrix for v in r), key=float)
    ends = [spec[key] if spec.get(key) is not None else value for key, value in (("vmin", given[0]), ("vmax", given[-1]))]
    low, high = (finite(value, key) for key, value in zip(("vmin", "vmax"), ends))
    if high < low:
        raise ValueError("vmax must not be smaller than vmin")
    span = finite(high - low, "heatmap range") or 1.0
    reach = max(abs(low), abs(high))
    least, most = c.t["low"], c.t["high"]
    if spec.get("accent") is not None:
        pale, deep = mix(c.accent, "#ffffff", 0.8), mix(c.accent, "#000000", 0.4)
        least, most = (pale, deep) if luminance(c.t["bg"]) > 0.18 else (deep, pale)
    below = c.color(max(("red", "blue"), key=lambda name: min(map(distance, c.in_all(name), c.in_all("accent")))))

    def fill(value):
        if low < 0 < high:  # Two directions: gray at zero.
            return mix(c.t["zero"], c.accent if value > 0 else below, abs(value) / reach)
        return mix(least, most, (value - low) / span)

    y = c.header()
    unit = spec.get("unit", "")
    side = min(max(text_width(r, SMALL) for r in rows), c.inner * 0.32) + 12
    cell = (c.inner - side - 3 * (len(cols) - 1)) / len(cols)
    if cell < 6:
        raise ValueError(f"{len(cols)} columns are too narrow. Swap rows and columns or combine columns.")
    shown = [[unit_text(v, unit) for v in r] for r in matrix]
    readable = max(text_width(v, SMALL) for r in shown for v in r) <= cell - 4
    xs = [PAD + side + i * (cell + 3) for i in range(len(cols))]
    heads = [core.wrap(name, cell, SMALL, lines=2) for name in cols]
    if all(done for _, done in heads) and all(text_width(w, SMALL) <= cell for name in cols for w in name.split()):
        count = max(len(lines) for lines, _ in heads)
        for x, (lines, _) in zip(xs, heads):
            c.block(x + cell / 2, y + 22 * (count - len(lines)), lines, SMALL, 22, fill="muted", anchor="middle")
        y += 22 * count + 6
    else:
        y += 28 + spread_labels(c, [x + cell / 2 for x in xs], cols, y + 18, PAD + side - 12, c.width - 4, above=True)
    for name, row, words in zip(rows, numbers, shown):
        lines = c.fit(name, side - 12, SMALL)
        tall = max(36, 22 * len(lines) + 4)
        c.block(PAD, y + (tall - 22 * len(lines)) / 2 + 1, lines, SMALL, 22)
        for x, value, word in zip(xs, row, words):
            color = fill(value)
            c.rect(x, y, cell, tall, color, radius=4)
            if readable:
                c.text(x + cell / 2, y + tall / 2 + 6, word, SMALL, fill=ink_on(color), anchor="middle")
        y += tall + 3
    if not readable:
        c.warn("The cells are too narrow for the numbers. Add --table to give the values as text.")
        y += 8
        ends = [unit_text(v, unit) for v in ends]
        x = min(PAD + side, c.width - PAD - sum(text_width(t, SMALL) for t in ends) - 188)
        c.text(x, y + 17, ends[0], SMALL, fill="muted")
        x += text_width(ends[0], SMALL) + 10
        for i in range(24):
            c.rect(x + i * 7, y + 4, 7.5, 14, fill(low + span * i / 23))
        c.text(x + 178, y + 17, ends[1], SMALL, fill="muted")
        y += 26
    c.head, c.rows = ["", *cols], [[name, *words] for name, words in zip(rows, shown)]
    return y + 4


def draw_waterfall(c, spec):
    items = rows_of(spec, "items", "waterfall", "label", "value")
    if len(items) < 2:
        raise ValueError("waterfall needs at least two items")
    unit = spec.get("unit", "")
    numbers = [exact(it["value"]) for i, it in enumerate(items) if finite(it["value"], f"items[{i}].value") is not None]
    decimals = max(0, *(-n.normalize().as_tuple().exponent for n in numbers))
    slack = exact(0.5) * len(items) / 10 ** decimals if decimals else 0  # Rounded parts may miss their sum a little.
    if any(len(n.as_tuple().digits) >= 15 and n.as_tuple().exponent for n in numbers):  # Nobody writes so many digits: they were calculated.
        slack = max(slack, max(map(abs, numbers)) * exact(1e-9))
    roles = (None, "accent", "rest", "good", "warn", "bad")  # A loss may look like a bad item, but not like one that is orange by chance.
    running, bars = exact(0), []
    for i, (it, value) in enumerate(zip(items, numbers)):
        kind = it.get("type")
        near = max(slack, exact(0.5) / 10 ** max(0, -value.normalize().as_tuple().exponent))  # A total may be rounded to the digits that it shows.
        if kind not in (None, "total", "change"):
            raise ValueError(f"items[{i}].type is {kind!r}. Use \"total\" for a sum and \"change\" (or nothing) for a step.")
        if kind is None and i == len(items) - 1:  # The last one may be a sum or one more step.
            if abs(value - running) > near:
                before = f"changes add up to {number_text(running)}" if i > 1 else f"item before it is {number_text(running)}"
                raise ValueError(f"The last item is {number_text(it['value'])}, but the {before}. Add \"type\": \"change\" if it is another step. "
                                 "If it is the total, correct a number and add \"type\": \"total\"."
                                 + ("" if i > 1 else " To compare two values, use the type bar."))
            kind = "total"
            c.warn(f"{it['label']!r} is drawn as the total, because it equals the sum. Add \"type\": \"total\" to say so, or \"change\" for a step.")
        kind = kind or ("change" if i else "total")
        if kind == "total" and i and abs(value - running) > near:
            raise ValueError(f"The total {it['label']!r} is {number_text(it['value'])}, but the items before it add up to {number_text(running)}")
        start = 0.0 if kind == "total" else float(running)
        running = value if kind == "total" else running + value
        color = c.color(it.get("color")) or (c.t["rest"] if kind == "total" else None)
        bars.append((str(it["label"]), start, finite(running, "running total"), color, unit_text(it["value"], unit, kind == "change"), kind))
    plain = {end >= start for _, start, end, color, *_ in bars if color is None}  # Only a bar without a color needs one.
    gain, loss = c.palette([{} if True in plain else {"color": "accent"}, {}], [(None, it["color"]) for it in items if it.get("color") not in roles])
    bars = [(label, start, end, color or (gain if end >= start else loss), *more) for label, start, end, color, *more in bars]
    y = c.header()
    low, high = min(0.0, *(min(a, b) for _, a, b, *_ in bars)), max(0.0, *(max(a, b) for _, a, b, *_ in bars))
    span = finite(high - low, "waterfall range") or 1.0
    values_wide = max(text_width(b[4], LABEL, True) for b in bars)
    names_wide = min(max(text_width(b[0], LABEL) for b in bars), c.inner * 0.4)
    left = PAD + names_wide + 14
    length = c.width - PAD - values_wide - 14 - left
    if length < 120:
        raise ValueError("The numbers take too much room. Use a larger unit, for example millions.")
    zero = left - low / span * length
    c.head = ["", ""]
    previous = None
    for label, start, end, color, shown, kind in bars:
        lines = c.fit(label, names_wide + 1, LABEL)
        tall = max(24, 24 * len(lines))
        middle = y + tall / 2
        c.block(PAD, y + (tall - 24 * len(lines)) / 2 + 1, lines, LABEL, 24, bold=kind == "total")
        x0, x1 = zero + start / span * length, zero + end / span * length
        if previous is not None:
            c.line(previous[0], previous[1], previous[0], middle - 11, "muted", 1)
        c.bar(x0, x1, middle - 11, 22, color)
        c.text(c.width - PAD, middle + 7, shown, LABEL, True, anchor="end")
        previous = (x1, middle + 11)
        c.rows.append([label, shown])
        y += tall + 12
    return y


def draw_sankey(c, spec):
    links = rows_of(spec, "links", "sankey", "source", "target", "value")
    unit = spec.get("unit", "")
    sources, targets = {}, {}
    for i, link in enumerate(links):
        value = finite(link["value"], f"links[{i}].value")
        if value <= 0:
            raise ValueError("sankey values must be larger than zero")
        for side, key in ((sources, "source"), (targets, "target")):
            if not str(link[key]).strip():
                raise ValueError(f"links[{i}].{key} is empty")
            side[str(link[key])] = side.get(str(link[key]), 0) + exact(link["value"])
    both = [name for name in sources if name in targets]
    if both:
        raise ValueError(f"{both[0]!r} is a source and a target. This picture has two columns. "
                         "Use a Mermaid sankey-beta block for flows with more stages.")
    y = c.header() + 4
    total = finite(sum(sources.values()), "sankey total")
    scale = 230 / total
    values = [float(link["value"]) for link in links]
    rooms = [min(c.inner * 0.34, 14 + max(text_width(v, LABEL) for name, value in side.items() for v in (name, unit_text(value, unit))))
             for side in (sources, targets)]
    x0, x1 = PAD + rooms[0], c.width - PAD - rooms[1] - 14
    columns = []
    for side, room in zip((sources, targets), rooms):
        at, boxes = y, {}
        for name, value in side.items():
            lines = c.fit(name, room - 10, LABEL)
            tall = float(value) * scale
            need = 25 * len(lines) + 24
            boxes[name] = {"y": at + max(0, need - tall) / 2, "h": tall, "next": at + max(0, need - tall) / 2,
                           "lines": lines, "value": value, "middle": at + max(need, tall) / 2}
            at += max(need, tall) + 14
        columns.append((boxes, at))
    bottom = max(at for _, at in columns)
    for boxes, at in columns:  # Center the shorter column.
        for box in boxes.values():
            for key in ("y", "next", "middle"):
                box[key] += (bottom - at) / 2
    order = list(sources)
    if len(order) > len(COLOR_NAMES):
        raise ValueError(f"sankey shows at most {len(COLOR_NAMES)} sources. Combine the small ones in one 'Other' entry.")
    colors = dict(zip(order, c.palette([{} for _ in order], [(order.index(str(link["source"])), link.get("color")) for link in links])))
    for link, value in zip(links, values):
        a, b = columns[0][0][str(link["source"])], columns[1][0][str(link["target"])]
        tall = value * scale
        ya, yb, middle = a["next"], b["next"], (x0 + 14 + x1) / 2
        a["next"] += tall
        b["next"] += tall
        color = c.color(link.get("color")) or colors[str(link["source"])]
        c.add(f'<path data-value="{px(tall)}" d="M{px(x0 + 14)} {px(ya)}C{px(middle)} {px(ya)} {px(middle)} {px(yb)} {px(x1)} {px(yb)}V{px(yb + tall)}'
              f'C{px(middle)} {px(yb + tall)} {px(middle)} {px(ya + tall)} {px(x0 + 14)} {px(ya + tall)}Z" fill="{color}" fill-opacity="0.35"/>')
    for (boxes, _), x, anchor in ((columns[0], x0, "end"), (columns[1], x1, "start")):
        for name, box in boxes.items():
            color = colors[name] if anchor == "end" else c.t["rest"]
            c.add(f'<rect data-value="{px(box["h"])}" x="{px(x)}" y="{px(box["y"])}" width="14" height="{px(box["h"])}" fill="{color}"/>')
            at = x - 10 if anchor == "end" else x + 24
            top = box["middle"] - (25 * len(box["lines"]) + 24) / 2
            top = c.block(at, top, box["lines"], LABEL, 25, anchor=anchor)
            c.block(at, top, [unit_text(box["value"], unit)], SMALL, 24, fill="muted", anchor=anchor)
    c.head = ["", "", ""]
    c.rows = [[str(link["source"]), f"→ {link['target']}", unit_text(link["value"], unit)] for link in links]
    return bottom - 8


def draw_donut(c, spec):
    items = rows_of(spec, "items", "donut", "label", "value")
    unit = spec.get("unit", "")
    values = [finite(it["value"], f"items[{i}].value") for i, it in enumerate(items)]
    total = finite(sum(values), "donut total")
    if total <= 0 or min(values) < 0:
        raise ValueError("donut needs values of zero or more with a positive sum. Show signed changes as bars.")
    y = c.header()
    x = PAD + 230
    rows, tall = [], 0
    for it, value, color in zip(items, values, c.palette(items)):
        shown = unit_text(it["value"], unit) + ("" if unit == "%" and abs(total - 100) < 0.05 else f" · {value / total:.1%}")
        beside = text_width(it["label"], LABEL) + text_width(shown, SMALL) + 24 + 14 <= c.width - PAD - x
        lines = c.fit(it["label"], c.width - PAD - x - 24, LABEL, lines=1 if beside else 2)
        rows.append((color, lines, shown, beside, value / total))
        tall += 25 * len(lines) + (0 if beside else 24) + 9
        c.rows.append([it["label"], shown])
    c.head = ["", ""]
    height = max(tall, 214)
    cx, cy, outer, inner = PAD + 100, y + height / 2, 100, 62
    angle = -math.pi / 2
    for color, _, _, _, share in rows:
        if share == 1:
            c.add(f'<circle cx="{px(cx)}" cy="{px(cy)}" r="{(outer + inner) / 2}" fill="none" stroke="{color}" stroke-width="{outer - inner}"/>')
        elif share > 0:
            end = angle + share * 2 * math.pi
            a, b = angle, end - min(0.02, (end - angle) * 0.2)
            points = [(cx + r * math.cos(t), cy + r * math.sin(t)) for r, t in ((outer, a), (outer, b), (inner, b), (inner, a))]
            large = 1 if b - a > math.pi else 0
            c.add(f'<path data-share="{share:.6f}" d="M{px(points[0][0])} {px(points[0][1])}A{outer} {outer} 0 {large} 1 {px(points[1][0])} {px(points[1][1])}'
                  f'L{px(points[2][0])} {px(points[2][1])}A{inner} {inner} 0 {large} 0 {px(points[3][0])} {px(points[3][1])}Z" fill="{color}"/>')
            angle = end
    number = sum(exact(it["value"]) for it in items)
    label = c.fit(spec["center_label"], 2 * inner - 14, SMALL, lines=1) if said(spec, "center_label") else []
    whole_text, size = next(((t, s) for t in (unit_text(number, unit), number_text(number)) for s in (28, 24, 20, 18)
                             if text_width(t, s, True) <= 2 * inner - 8), ("", 18))
    if not whole_text:
        c.warn("The total is too long for the ring and is left out. Use a larger unit, for example millions.")
    c.text(cx, cy + (size * 0.36 if not label else 0), whole_text, size, True, anchor="middle")
    if label:
        c.text(cx, cy + 23, label[0], SMALL, fill="muted", anchor="middle")
    at = y + (height - tall) / 2
    for color, lines, shown, beside, _ in rows:
        c.rect(x, at + 5, 14, 14, color, radius=3)
        after = c.block(x + 24, at, lines, LABEL, 25)
        if beside:
            c.text(c.width - PAD, at + 19, shown, SMALL, fill="muted", anchor="end")
        else:
            after = c.block(x + 24, after, [shown], SMALL, 24, fill="muted")
        at = after + 9
    return y + height + 4


def draw_radar(c, spec):
    axes = [str(v) for v in rows_of(spec, "axes", "radar")]
    if not 3 <= len(axes) <= 12:
        raise ValueError("radar needs 3 to 12 axes")
    series = read_series(spec, len(axes), "radar")
    values = [v for _, row, _ in series for v in row]
    top = spec["max"] if spec.get("max") is not None else max((v for _, _, row in series for v in row["values"]), key=float)
    limit = finite(top, "max")
    if limit <= 0 or min(values) < 0 or max(values) > limit:
        raise ValueError("radar values must lie between zero and a positive max")
    unit = spec.get("unit", "")
    y, colors = c.header(), c.palette([row for _, _, row in series])
    if len(series) > 1 or series[0][2].get("name") is not None:
        y = c.legend(y, list(zip(colors, (name for name, _, _ in series))))
    radius, spots = 140, []
    cx = c.width / 2
    for i, axis in enumerate(axes):
        angle = -math.pi / 2 + 2 * math.pi * i / len(axes)
        cos, sin = math.cos(angle), math.sin(angle)
        anchor = "middle" if abs(cos) < 0.3 else "start" if cos > 0 else "end"
        x = cx + (radius + 14) * cos
        room = c.inner * 0.8 if anchor == "middle" else (c.width - 6 - x if anchor == "start" else x - 6)
        lines = c.fit(axis, room, SMALL, lines=2 if anchor == "middle" else 3)
        spots.append((cos, sin, x, anchor, lines))
    above = max(23 * len(lines) + (radius + 14) * -sin for _, sin, _, _, lines in spots if sin < 0.3)
    cy = y + max(above, radius) + 4
    bottom = cy + radius
    for ring in (0.25, 0.5, 0.75, 1.0):
        points = " ".join(f"{px(cx + radius * ring * cos)},{px(cy + radius * ring * sin)}" for cos, sin, *_ in spots)
        c.add(f'<polygon points="{points}" fill="none" stroke="{c.t["border"]}" stroke-width="1"/>')
    for cos, sin, x, anchor, lines in spots:
        c.line(cx, cy, cx + radius * cos, cy + radius * sin)
        yy = cy + (radius + 14) * sin
        yy -= 23 * len(lines) * (1 if sin < -0.9 else 0 if sin > 0.9 else 0.5)
        c.block(x, yy, lines, SMALL, 23, anchor=anchor)
        bottom = max(bottom, yy + 23 * len(lines))
    for color, (_, row, _) in zip(colors, series):
        points = [(cx + radius * v / limit * cos, cy + radius * v / limit * sin) for v, (cos, sin, *_) in zip(row, spots)]
        c.add(f'<polygon points="{" ".join(f"{px(a)},{px(b)}" for a, b in points)}" fill="{color}" fill-opacity="0.14" stroke="{color}" stroke-width="2.5"/>')
        for a, b in points:
            c.add(f'<circle cx="{px(a)}" cy="{px(b)}" r="4.5" fill="{color}" stroke="{c.t["bg"]}" stroke-width="2"/>')
    c.head = ["", *(name for name, _, _ in series)]
    c.rows = [[axis, *(unit_text(row["values"][k], unit) for _, _, row in series)] for k, axis in enumerate(axes)]
    c.block(PAD, bottom + 10, [f"0 – {unit_text(top, unit)}"], SMALL, 24, fill="muted")
    return bottom + 36


def draw_hero(c, spec):
    if not said(spec, "title") or spec.get("show_title") is False:
        raise ValueError("hero needs a 'title' and always shows it")
    y = PAD + 8
    c.rect(PAD, y + 2, 6, 10, c.accent, radius=3)
    mark = len(c.shapes) - 1
    x = PAD + 24
    room = c.width - PAD - x
    if said(spec, "kicker"):
        y = c.block(x, y, c.fit(spec["kicker"], room, SMALL, lines=2), SMALL, 25, fill="muted") + 2
    y = c.block(x, y, c.fit(spec["title"], room, 38, True, lines=3), 38, 46, bold=True) + 2
    lines = [said(spec, key) for key in ("subtitle", "tagline") if said(spec, key)]
    for line in lines:
        y = c.block(x, y, c.fit(line, room, LABEL, lines=4), LABEL, 28, fill="muted")
    c.shapes[mark] = f'<rect x="{PAD}" y="{PAD + 10}" width="6" height="{px(y - PAD - 12)}" rx="3" fill="{c.accent}"/>'
    at = x
    pills = texts(spec.get("pills"))
    y += 10 if pills else 0
    for i, pill in enumerate(pills):
        pill = c.fit(pill, room - 24, SMALL, lines=1)[0]
        wide = text_width(pill, SMALL) + 24
        if at > x and at + wide > c.width - PAD:
            at, y = x, y + 40
        c.rect(at, y, wide, 32, "panel", c.color(spec.get(f"accent{i + 1}") if i in (1, 2) else None) or "border", 16, line=1)
        c.text(at + wide / 2, y + 22, pill, SMALL, anchor="middle")
        at += wide + 10
    c.head, c.rows = ["", ""], [[line, ""] for line in lines + pills if line]
    return y + (40 if pills else 6)


DRAWERS = {"flow": draw_flow, "layers": draw_layers, "bar": draw_bar, "line": draw_line, "kpi": draw_kpi, "timeline": draw_timeline,
           "heatmap": draw_heatmap, "waterfall": draw_waterfall, "sankey": draw_sankey, "donut": draw_donut, "radar": draw_radar, "hero": draw_hero}


# --- Output ------------------------------------------------------------------------------------------------------
def render(kind, spec, theme="light"):
    """Returns (svg text, width, height, canvas)."""
    check_spec(kind, spec)
    canvas = Canvas(kind, spec, theme)
    svg, width, height = canvas.finish(DRAWERS[kind](canvas, spec))
    verify_github_safe_svg(svg)
    return svg, width, height, canvas


# --- Your own drawing --------------------------------------------------------------------------------------------
COLOR_KEYS = ("fill", "stroke", "color", "stop-color", "flood-color", "lighting-color")
_NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[-+]?\d+)?"
OWN_KEYS = ("transform", "transform-origin", "transform-box", "display", "zoom", "scale", "translate", "rotate", "offset-path")  # Not inherited.
UNITS = {"": 1, "px": 1, "pt": 96 / 72, "pc": 16, "in": 96, "cm": 96 / 2.54, "mm": 96 / 25.4}
_TAG = r"""<(?![!?])(?:[^<>"']|"[^"]*"|'[^']*')*>"""
_ROOT = re.compile(rf"""(?:\s|<\?.*?\?>|<!--.*?-->|<!DOCTYPE(?:[^<>"']|"[^"]*"|'[^']*')*>)*{_TAG}""", re.S)
_MARKUP = re.compile(rf"<!--.*?-->|<\?.*?\?>|<!\[CDATA\[.*?\]\]>|{_TAG}|[^<]+", re.S)
# Comments, texts and addresses are passed over. What is left can be a color, or belongs to a selector when { comes before ; and }.
_COLOR = re.compile(r"""/\*.*?(?:\*/|\Z)|"[^"]*"|'[^']*'|url\([^)]*|&\w+;|[{};]|((?<![&\w])#[0-9a-f]{3,8}\b|\b(?:rgb|hsl)a?\([^)]*\))"""
                    r"""|\b(?:rgb|hsl)a?\([^)]*\Z""", re.I | re.S)
_CSS_TEXT = r""""(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|\\."""  # A text in quotation marks, or a sign that stands for itself.
_COMMENT = re.compile(rf"({_CSS_TEXT})|/\*.*?(?:\*/|\Z)", re.S)
_FUNCTION = re.compile(r"\b(\w+)\s*\(([^()]*)\)")
_TURNS = ("translate", "translatex", "translatey", "translatez", "translate3d", "rotate", "rotatez", "skew", "skewx", "skewy")
_BRACE = re.compile(rf"{_CSS_TEXT}|([{{}};])", re.S)
_DECLARATION = re.compile(rf"(?:{_CSS_TEXT}|[^;])+", re.S)


def recolor(svg, change):
    """The text of an SVG with change(color) for each color in a color attribute, in style="..." and in <style>."""
    def colors(text):
        out, end, waiting = [], 0, []  # waiting: places of colors that may still turn out to be a part of a selector.
        for found in _COLOR.finditer(text):
            out += text[end:found.start()], found[0]
            end = found.end()
            if found[1]:
                waiting.append(len(out) - 1)
            elif found[0] in "{};":
                for i in waiting if found[0] != "{" else ():
                    out[i] = change(out[i])
                waiting = []
        for i in waiting:
            out[i] = change(out[i])
        return "".join(out) + text[end:]

    def attribute(found):
        if not found[2]:  # The name of the tag.
            return found[0]
        held = found[1] in COLOR_KEYS or found[1] in ("style", "from", "to", "by", "values")
        return f"{found[1]}{found[2]}{found[3]}{colors(found[4]) if held else found[4]}{found[3]}"

    def part(found):
        nonlocal in_style
        text = found[0]
        if text.startswith(("<!--", "<?")):
            return text
        if text[0] != "<" or text.startswith("<![CDATA["):
            return colors(text) if in_style else text
        if re.match(r"</?(?:[\w.-]+:)?style[\s/>]", text):
            in_style = text[1] != "/" and text[-2] != "/"
        return re.sub(r"""([^\s=]+)(?:(\s*=\s*)(["'])(.*?)\3)?""", attribute, text, flags=re.S)
    in_style = False
    return _MARKUP.sub(part, svg)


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


def css_transform(value, size, rem):
    """A CSS transform as steps of the attribute (function, numbers). "turn" moves the place only. None: it may change the size and is not read."""
    steps, value = [], value.lower()
    if "(" not in value:  # none, initial
        return steps
    for kind, inside in _FUNCTION.findall(value):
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
    unread (what the check does not understand), scaled (what changes the size of a text and is not read).

    Places are left out in turned or skewed parts, where only the size of the text is known.
    """
    rules, unread = css_rules(root)
    lines, boxes, sizes, plain, scaled, rem = [], [], [], {}, [], 16.0
    parents, ids, uses = {part: node for node in root.iter() for part in node}, {}, iter(range(10000))
    for node in root.iter():
        ids.setdefault(node.get("id"), node)
    used = set(re.findall(r"url\(\s*['\"]?#([^)'\"\s]+)", " ".join([style_css(root), *(v for node in root.iter() for v in node.attrib.values())])))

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
        names += [f"{key}:{style[key]}" for key in ("zoom", "scale") if style.get(key, "1").lower() not in ("1", "1 1", "100%", "none", "normal")]
        if names:  # Neither the size nor the place is known.
            level = 0
        elif any(kind == "matrix" or (kind == "scale" and set(v) != {1.0}) for kind, v in steps):
            names += [f"{key}:{style[key]}" for key, usual in (("transform-origin", r"(?:(?:0(?:px|%)?|left|top)(?:\s+|$))+"), ("transform-box", "view-box"))
                      if key in style and not re.fullmatch(usual, style[key], re.I)]
            level = 1 if names else level
        if node.get("textLength"):  # Without lengthAdjust only the space between the letters changes.
            names += ["textLength"] if node.get("lengthAdjust") == "spacingAndGlyphs" else []
            level = min(level, 1)
        if any(style.get(key, "none").lower() != "none" for key in ("translate", "rotate", "offset-path")):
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
                if level > 1 and math.isfinite(left + right + base):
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
            "scaled": list(dict.fromkeys(scaled))}


def named_colors(root):
    """Colors such as black or white that a drawing uses in attributes, styles and CSS."""
    used = [pair for block in re.findall(r"\{([^{}]*)\}", style_css(root)) for pair in declarations(block).items()]
    for node in root.iter():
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
        written = set()
        recolor(self.svg, lambda color: written.add(color.lower()) or color)
        for color in sorted((written | named_colors(root)) - known):
            self.warnings.append(f"{color} is not a color of the light theme, so it stays the same in the dark picture. See references/pictures.md")
        if any(node.get("href") or node.get("{http://www.w3.org/1999/xlink}href") for node in root.iter(f"{SVG_NS}a")):
            self.warnings.append("A link inside a picture does not work in a README. Take out <a> and use --link, which makes the whole picture a link.")
        self.inspect(root, box)

    def inspect(self, root, view):
        """Text that is too small for a phone, leaves the picture or its box, or lies on other text. Shapes that stay black."""
        lines, boxes, sizes, plain, unread, scaled = read_drawing(root).values()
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

    @staticmethod
    def colors(theme):
        one = [color for name, color in THEMES[theme].items() if name not in ("series", "tints")]
        return [*one, *THEMES[theme]["series"], *THEMES[theme]["tints"]]

    def render(self, theme):
        table = dict(zip((c.lower() for c in self.colors("light")), self.colors(theme)))
        text = re.sub(r"\n?<!-- md-viz svg \w+ -->", "", self.svg, count=1)
        text = recolor(text, lambda color: table.get(color.lower(), color))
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


def dark_path(out):
    return out.with_name(f"{out.stem}-dark{out.suffix}")


def draw_files(kind, spec, out, theme="pair"):
    """Returns ({path: bytes}, canvas, height). A pair has the same shapes in two sets of colors."""
    first = "light" if theme == "pair" else theme
    if kind == "svg":
        canvas = Drawing(spec)
        svg, dark, height = canvas.render(first), canvas.render("dark"), canvas.height
    else:
        svg, _, height, canvas = render(kind, spec, first)
        dark = render(kind, spec, "dark")[0] if theme == "pair" else ""
    files = {out: svg.encode("utf-8")}
    if theme == "pair":
        other = dark_path(out)
        if other.exists() and b"<!-- md-viz " not in other.read_bytes():
            raise ValueError(f"{other} exists and was not made by md-viz. Choose another --out.")
        files[other] = dark.encode("utf-8")
    return files, canvas, height


def markdown_table(canvas, summary):
    """The numbers of the picture as text that can be searched, copied and read aloud."""
    def cell(value):
        return re.sub(r"([\\|*_`~\[\]])", r"\\\1", " ".join(str(value).split())).replace("&", "&amp;").replace("<", "&lt;")
    width = max(len(row) for row in canvas.rows)
    used = [i for i in range(width) if i == 0 or any(i < len(row) and str(row[i]).strip() for row in canvas.rows)]
    head = [cell(canvas.head[i]) if i < len(canvas.head) else "" for i in used]
    numeric = [all(re.match(r"[-+\u2212\u2013]?[\d.]*", str(row[i]))[0] for row in canvas.rows if i < len(row) and str(row[i]).strip()) for i in used]
    lines = ["| " + " | ".join(h or " " for h in head) + " |", "|" + "|".join("--:" if n and i else ":--" for i, n in enumerate(numeric)) + "|"]
    lines += ["| " + " | ".join(cell(row[i]) if i < len(row) else "" for i in used) + " |" for row in canvas.rows]
    return "\n".join([f"<details><summary>{esc(summary)}</summary>", "", *lines, "", "</details>"])


def generate_chart(kind, spec, out_path, theme="pair"):
    out = Path(out_path)
    core.check_output(out, ".svg")
    files, canvas, height = draw_files(kind, spec, out, theme)
    core.publish(files)
    return {"type": kind, "out": str(core.disk_path(out).resolve()), "files": [str(core.disk_path(p).resolve()) for p in files], "width": canvas.width,
            "height": height, "bytes": sum(map(len, files.values())), "github_img_safe": True, "warnings": canvas.warnings}


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--type", required=True, choices=(*CHART_TYPES, "svg"), help="svg: your own drawing in the light colors")
    parser.add_argument("--spec", type=Path, required=True, help="JSON file with the content, or the .svg file for --type svg")
    parser.add_argument("--out", type=Path, required=True, help="Output .svg. The dark picture gets the name <out>-dark.svg")
    parser.add_argument("--theme", choices=("pair", "light", "dark", "neon"), default="pair",
                        help="pair: a light and a dark picture (default). neon: one picture in the dark colors of version 0.5")
    parser.add_argument("--readme", type=Path, help="README to put the picture into")
    parser.add_argument("--slot", help="Name of the place in the README: <!-- md-viz:start:NAME -->")
    parser.add_argument("--no-append", action="store_true", help="Fail if the slot is missing instead of adding it at the end")
    parser.add_argument("--alt", default="", help="Text for readers who cannot see the picture (default: title and numbers)")
    parser.add_argument("--link", help="Address that opens when the picture is clicked")
    parser.add_argument("--table", nargs="?", const="Values", metavar="SUMMARY", help="Add the numbers as a folded table")
    parser.add_argument("--json", action="store_true", help="Print a JSON report instead of the Markdown")
    args = parser.parse_args()
    if not args.readme and (args.slot is not None or args.no_append):
        parser.error("--slot and --no-append require --readme")
    if args.type == "svg" and args.table is not None:
        parser.error("--table needs the numbers of a JSON file")
    core.check_output(args.out, ".svg")
    own = args.type == "svg" and args.theme in ("pair", "light")  # The light picture of an own drawing is its source.
    if (core.same_file(args.out, args.spec) and not own) or core.same_file(dark_path(args.out), args.spec):
        parser.error("The output cannot replace the input")
    source = core.read_text(args.spec)
    files, canvas, height = draw_files(args.type, source if args.type == "svg" else json.loads(source), args.out, args.theme)
    write_readme = prepare_readme_slot(args.readme, args.slot, not args.no_append, tuple(files)) if args.readme else None
    base = args.readme.parent if args.readme else Path.cwd()
    alt = args.alt.strip() or canvas.describe(320) or args.out.stem
    urls = [core.relative_url(path, base) for path in files]
    if args.theme == "pair":
        snippet = core.picture_html(urls[0], alt, canvas.width, dark=urls[1], link=args.link)
    else:
        snippet = core.image_markdown(urls[0], alt, args.link)
    if args.table is not None:
        if not canvas.rows:
            raise ValueError("This picture has no values for a table. Leave out --table.")
        snippet += "\n\n" + markdown_table(canvas, args.table)
    for path in core.ignored_by_git(*files):
        canvas.warn(f"{path} is ignored by git, so the picture will be missing on GitHub.")
    action = core.publish(files, write_readme, snippet)
    if args.json:
        print(json.dumps({"type": args.type, "files": [str(core.disk_path(p).resolve()) for p in files], "width": canvas.width, "height": height,
                          "github_img_safe": True, "warnings": canvas.warnings, "markdown": snippet,
                          **({"readme": str(core.disk_path(args.readme).resolve()), "readme_action": action} if args.readme else {})},
                         ensure_ascii=False, indent=2))
    else:
        print(snippet)
    for warning in canvas.warnings:
        print(f"Warning: {warning}", file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Error: {exc}")
