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
from mdviz_core import (COLOR_NAMES, SMALL, THEMES, WIDTH, esc, exact, number_text, prepare_readme_slot, px, text_width,  # noqa: E402,F401
                        update_readme_slot, verify_github_safe_svg)
from svg_drawing import Drawing  # noqa: E402

PAD, TITLE, LABEL = 20, 24, 20
ARROW_GAP = 8  # Between the vertical pieces of two arrows that do not belong together.
SANS = ("-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', Helvetica, Arial, 'Apple SD Gothic Neo', "
        "'Malgun Gothic', 'Noto Sans KR', sans-serif")
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', 'Apple SD Gothic Neo', 'Malgun Gothic', monospace"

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
OTHER_NAMES = {"title": ["label"], "name": ["label"], "text": ["label"],  # What people write for a key of this script.
               "data": ["value", "values"], "y": ["value", "values"], "count": ["value", "values"]}
ACCENT_HINTS = {"kpi": "cards have no main color. Give the items a 'color'.",
                "layers": "only a highlighted box or layer has the main color. Give one of them \"highlight\": true.",
                "waterfall": "only an increase has the main color. Give the items a 'color'."}
CHART_TYPES = tuple(KEYS)
MONTHS = "january february march april may june july august september october november december".split()
DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
YEAR, MONTH, DAY = r"(?:19|20)\d\d", r"(?:1[0-2]|0?[1-9])", r"(?:3[01]|[12]\d|0?[1-9])"
MM, DD, WEEK = r"(?:1[0-2]|0[1-9])", r"(?:3[01]|[12]\d|0[1-9])", r"(?:5[0-3]|[1-4]\d|0?[1-9])"
WORDS = "|".join([*MONTHS, "sept", *DAYS, "tues", "thurs?", *(name[:3] for name in (*MONTHS, *DAYS))])
# What only a date or a time has. Bare numbers, versions such as 1.10 and 2025.1, and names such as gpt-4 have nothing of it.
CALENDAR = re.compile("|".join([
    rf"(?<![\d./-])(?:{YEAR}(?:- ?{MONTH}- ?|/ ?{MONTH}/ ?|\. {MONTH}\. ){DAY}|{YEAR}\.{MM}\.{DD}|(?:{DAY}[-/.]{MONTH}|{MONTH}[-/.]{DAY})[-/.]{YEAR}|\d\d-{MM}-{DD}|{MM}-{DD}|"
    rf"(?:{MONTH}/{DAY}|{DAY}/{MONTH})(?:/\d\d)?|{YEAR}[-/]{MONTH}|{MONTH}/{YEAR}|{YEAR}\.{MM})(?![\d/-]|\.\d)",
    rf"(?<![\d.])(?:{DAY}\. ?{MONTH}|{YEAR}\. ?{MONTH})\.(?! ?\d)",
    r"(?:(?<=\d)T|(?<![\d:.]))(?:2[0-4]|[01]?\d):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?(?:Z\b)?(?![\d:])",
    r"(?<![^\W\d_])[ap](?:m(?![^\W\d_])|\.m\.)|오전|오후",
    rf"(?<![^\W\d_])(?:{WORDS})(?![^\W\d_])", rf"(?<![^\W\d_])(?:q ?[1-4]|h ?[12]|w ?{WEEK})(?!\d)", r"(?<!\d)(?:[1-4]q|[12]h)(?=\W|\d\d|\Z)",
    rf"(?<!\d)(?:{YEAR} ?년|\d\d ?년(?= ?(?:\d ?분기|\d\d? ?월|[상하]반기))|{MONTH} ?월|{DAY} ?일|(?:2[0-4]|1\d|0?\d) ?시(?: ?[0-5]?\d ?분)?|"
    rf"[1-4] ?분기|{WEEK} ?주차?)(?![^\W\d_])", r"[상하]반기|\([월화수목금토일]\)|(?<=[\d일] )[월화수목금토일](?:요일)?(?!\w)"]), re.I)
BESIDE = re.compile(rf"(?:(?:{YEAR}|\d\d?(?:st|nd|rd|th)?)(?!\w|\.\d)|[\s,./:()\[\]'’~–—-])*", re.I)  # Years, days and separators around it.


# --- Checks of the input -----------------------------------------------------------------------------------------
def meant_key(key, row, allowed):
    """The key that the writer of an unknown one probably meant, or None. A key that is there already is not meant."""
    word = str(key).lower()
    usual = [name for name in OTHER_NAMES.get(word, ()) if name in allowed]
    if usual:
        name = usual[-1] if isinstance(row[key], list) else usual[0]  # An item of a bar chart may have both. The list is 'values'.
        return None if name in row else name
    close = difflib.get_close_matches(word, allowed, 1, 0.5)
    return close[0] if close and close[0] not in row else None


def check_keys(row, allowed, where, lists=""):
    """A key that is spelled wrong must not be ignored in silence, and a list must not be drawn with its brackets."""
    if not isinstance(row, dict):
        raise ValueError(f"{where} must be a JSON object")
    allowed = allowed.split()
    for key in row:
        if key not in allowed:
            meant = meant_key(key, row, allowed)
            hint = f" Did you mean {meant!r}?" if meant else ""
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


def finite(value, field="value"):
    """The number. A missing one has the name that it has in JSON."""
    if value is None:
        raise ValueError(f"{field} must be a finite number, not null")
    return core.finite(value, field)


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
        """Title, subtitle and numbers in one line. A limited text ends at a whole entry. The subtitle does not count, so it takes no number away."""
        subtitle = "" if self.kind == "hero" else said(self.spec, "subtitle")  # A hero has it in its rows.
        about = [" ".join(text.split()).rstrip(".") for text in (said(self.spec, "title"), subtitle, self.about)]
        head = ". ".join(dict.fromkeys(filter(None, about)))  # The same text is said once.
        limit = limit and limit + len(head) - len(about[0])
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
    if value is None:  # It was not measured.
        return "–"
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
    c.about = ". ".join(": ".join(filter(None, (said(panel, "title"), said(panel, "subtitle").rstrip(".")))) for panel in spec["panels"] if said(panel, "subtitle"))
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
    """(name, numbers, row) of each series. In a line, None is a value that was not measured."""
    out = []
    for i, row in enumerate(rows_of(spec, "series", kind, "values")):
        values = row["values"]
        if not isinstance(values, list) or len(values) != count:
            raise ValueError(f"series[{i}].values needs {count} numbers, one for each label")
        numbers = [None if v is None and kind == "line" else finite(v, f"series[{i}].values[{k}]") for k, v in enumerate(values)]
        if all(v is None for v in numbers):
            raise ValueError(f"series[{i}].values needs at least one number")
        out.append((f"Series {i + 1}" if row.get("name") is None else str(row["name"]), numbers, row))
    return out


def measured_parts(row):
    """The positions of the numbers in a row, one list for each part between two gaps."""
    parts = [[]]
    for k, value in enumerate(row):
        if value is None:
            parts.append([])
        else:
            parts[-1].append(k)
    return [part for part in parts if part]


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
    values = [v for _, row, _ in series for v in row if v is not None]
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
        c.about = said(series[0][2], "name") if said(series[0][2], "name") != said(spec, "title") else ""
    whole_ticks = [number_text(int(t) if float(t).is_integer() else t) + (str(unit) if str(unit) in ("%", "°") else "") for t in ticks]
    parts = [measured_parts(row) for _, row, _ in series]
    ends = [part[-1][-1] for part in parts]  # The last measured point of each series.
    last = [unit_text(row["values"][end], unit) for end, (_, _, row) in zip(ends, series)]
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
    order = sorted(range(min(room, len(series))), key=lambda i: at(series[i][1][ends[i]]))
    spots = dict(zip(order, move_apart([at(series[i][1][ends[i]]) + 7 for i in order], 21, top + 11, top + height + 7)))
    for i, (color, (_, row, _)) in enumerate(zip(colors, series)):
        for part in parts[i]:  # A single point between two gaps has no line, only its dot.
            points = " ".join(f"{px(xs[k])},{px(at(row[k]))}" for k in part)
            if len(part) > 1 and len(series) == 1 and spec.get("area") is not False:
                base = px(at(max(low, min(high, 0.0))))
                c.add(f'<polygon points="{points} {px(xs[part[-1]])},{base} {px(xs[part[0]])},{base}" fill="{color}" fill-opacity="0.1"/>')
            if len(part) > 1:
                c.add(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>')
            for k in part:
                if len(row) <= 20 or k == ends[i] or len(part) == 1:
                    c.add(f'<circle cx="{px(xs[k])}" cy="{px(at(row[k]))}" r="4.5" fill="{color}" stroke="{c.t["bg"]}" stroke-width="2"/>')
        if i in spots:
            inside = len(series) == 1 and ends[i] < len(labels) - 1  # Several lines have their numbers in one column.
            beside = xs[ends[i]] if inside else right
            if inside:  # No line of the grid crosses the number.
                c.rect(beside + 8, spots[i] - 17, text_width(last[i], LABEL, True) + 6, 23, "bg")
            c.text(beside + 11, spots[i], last[i], LABEL, True)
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
    numbers = [[None if v is None else finite(v, f"matrix[{i}][{k}]") for k, v in enumerate(r)] for i, r in enumerate(matrix)]
    given = sorted((v for r in matrix for v in r if v is not None), key=float)
    if not given:
        raise ValueError("matrix needs at least one number")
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
            if value is None:  # A frame without a color, so that it does not look like a number.
                c.rect(x, y, cell, tall, "bg", "border", 4, line=1)
                if text_width(word, SMALL) <= cell:
                    c.text(x + cell / 2, y + tall / 2 + 6, word, SMALL, fill="muted", anchor="middle")
                continue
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
    running, true, bars = exact(0), exact(0), []  # true: the sum without the rounding of the totals in between.
    for i, (it, value) in enumerate(zip(items, numbers)):
        kind = it.get("type")
        # A total may be rounded to the digits that it shows, but not so much that its bar has a wrong length.
        near = max(slack, min(exact(0.5) / 10 ** max(0, -value.normalize().as_tuple().exponent), max(map(abs, numbers)) / 20))
        right = min(abs(value - running), abs(value - true)) <= near
        if kind not in (None, "total", "change"):
            raise ValueError(f"items[{i}].type is {kind!r}. Use \"total\" for a sum and \"change\" (or nothing) for a step.")
        if kind is None and i == len(items) - 1:  # The last one may be a sum or one more step.
            if abs(value - running) > slack:
                before = f"changes add up to {number_text(running)}" if i > 1 else f"item before it is {number_text(running)}"
                raise ValueError(f"The last item is {number_text(it['value'])}, but the {before}. Add \"type\": \"change\" if it is another step. "
                                 f"If it is the total, {'' if right else 'correct a number and '}add \"type\": \"total\"."
                                 + ("" if i > 1 else " To compare two values, use the type bar."))
            kind = "total"
            c.warn(f"{it['label']!r} is drawn as the total, because it equals the sum. Add \"type\": \"total\" to say so, or \"change\" for a step.")
        kind = kind or ("change" if i else "total")
        if kind == "total" and i and not right:
            raise ValueError(f"The total {it['label']!r} is {number_text(it['value'])}, but the items before it add up to {number_text(running)}")
        start = 0.0 if kind == "total" else float(running)
        true = true + value if kind == "change" or not i else true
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
    decimals = [max(0, -exact(it["value"]).normalize().as_tuple().exponent) for it in items]
    if unit == "%" and abs(number - 100) > sum(exact(0.5) / 10 ** count for count in decimals):  # 33, 33 and 33 are only rounded.
        c.warn(f"The values are percentages, but their sum is {number_text(number)}% and not 100%. Correct them, or show them with the type bar.")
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


# --- Files and command line -------------------------------------------------------------------------------------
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
    if len(head) > 1 and not any(head):  # There is one value for each row, and no series that names it.
        names = [said(canvas.spec, key) for key in ("subtitle", "title", "unit")]
        head[2 if canvas.kind == "sankey" else 1] = next((cell(name) for name in names if name.strip()), "")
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
    parser.add_argument("--alt", default="", help="Text for readers who cannot see the picture (default: title, subtitle and numbers)")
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
    files, canvas, height = draw_files(args.type, core.read_input(args.spec, as_json=args.type != "svg"), args.out, args.theme)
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
