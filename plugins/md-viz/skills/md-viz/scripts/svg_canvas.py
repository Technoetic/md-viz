"""What the picture types of svg_chart.py share: reading a description, colors, the canvas, places for texts and arrows.

Python 3.9 or later, standard library only.
"""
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
from mdviz_core import (COLOR_NAMES, SMALL, THEMES, WIDTH, contrast, esc, exact, luminance, number_text,  # noqa: E402
                        px, text_width)

PAD, TITLE, LABEL = 20, 24, 20
ARROW_GAP = 8  # Between the vertical pieces of two arrows that do not belong together.
SANS = ("-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', Helvetica, Arial, 'Apple SD Gothic Neo', "
        "'Malgun Gothic', 'Noto Sans KR', sans-serif")
MONO = ("ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', 'Apple SD Gothic Neo', 'Malgun Gothic', "
        "monospace")
ONE_TEXT = ("title subtitle note accent accent2 accent3 color label detail delta name unit kicker tagline center_label "
            "source target text orientation type row_name").split()
TEXT_LISTS = "labels rows columns axes x pills text".split()
SWITCHES = "show_title arrows area highlight outside code".split()  # In a bar chart 'highlight' takes names.
NEWER_KEYS = {"name": "label", "x": "labels"}  # Two names of the same key. Both work.
OTHER_NAMES = {  # What people write for a key of this script.
    "title": ["label"], "name": ["label", "title"], "text": ["label"],
    "data": ["value", "values"], "y": ["value", "values"], "count": ["value", "values"]}
ACCENT_HINTS = {"kpi": "cards have no main color. Give the items a 'color'.",
                "layers": "only a highlighted box or layer has the main color. Give one of them \"highlight\": true.",
                "waterfall": "only an increase has the main color. Give the items a 'color'."}
MONTHS = "january february march april may june july august september october november december".split()
DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
YEAR, MONTH, DAY = r"(?:19|20)\d\d", r"(?:1[0-2]|0?[1-9])", r"(?:3[01]|[12]\d|0?[1-9])"
MM, DD, WEEK = r"(?:1[0-2]|0[1-9])", r"(?:3[01]|[12]\d|0[1-9])", r"(?:5[0-3]|[1-4]\d|0?[1-9])"
WORDS = "|".join([*MONTHS, "sept", *DAYS, "tues", "thurs?", *(name[:3] for name in (*MONTHS, *DAYS))])
# What only a date or a time has. Bare numbers, versions such as 1.10 and 2025.1, and names such as gpt-4 have nothing
# of it.
CALENDAR = re.compile("|".join([
    rf"(?<![\d./-])(?:{YEAR}(?:- ?{MONTH}- ?|/ ?{MONTH}/ ?|\. {MONTH}\. ){DAY}|{YEAR}\.{MM}\.{DD}|"
    rf"(?:{DAY}[-/.]{MONTH}|{MONTH}[-/.]{DAY})[-/.]{YEAR}|\d\d-{MM}-{DD}|{MM}-{DD}|"
    rf"(?:{MONTH}/{DAY}|{DAY}/{MONTH})(?:/\d\d)?|{YEAR}[-/]{MONTH}|{MONTH}/{YEAR}|{YEAR}\.{MM})(?![\d/-]|\.\d)",
    rf"(?<![\d.])(?:{DAY}\. ?{MONTH}|{YEAR}\. ?{MONTH})\.(?! ?\d)",
    r"(?:(?<=\d)T|(?<![\d:.]))(?:2[0-4]|[01]?\d):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?(?:Z\b)?(?![\d:])",
    r"(?<![^\W\d_])[ap](?:m(?![^\W\d_])|\.m\.)|오전|오후",
    rf"(?<![^\W\d_])(?:{WORDS})(?![^\W\d_])",
    rf"(?<![^\W\d_])(?:q ?[1-4]|h ?[12]|w ?{WEEK})(?!\d)",
    r"(?<!\d)(?:[1-4]q|[12]h)(?=\W|\d\d|\Z)",
    rf"(?<!\d)(?:{YEAR} ?년|\d\d ?년(?= ?(?:\d ?분기|\d\d? ?월|[상하]반기))|{MONTH} ?월|{DAY} ?일|"
    rf"(?:2[0-4]|1\d|0?\d) ?시(?: ?[0-5]?\d ?분)?|[1-4] ?분기|{WEEK} ?주차?)(?![^\W\d_])",
    r"[상하]반기|\([월화수목금토일]\)|(?<=[\d일] )[월화수목금토일](?:요일)?(?!\w)"]), re.I)
# Years, days and separators around it.
BESIDE = re.compile(rf"(?:(?:{YEAR}|\d\d?(?:st|nd|rd|th)?)(?!\w|\.\d)|[\s,./:()\[\]'’~–—-])*", re.I)


# --- Reading a description ---------------------------------------------------------------------------------------
def meant_key(key, row, allowed):
    """The key that the writer of an unknown one probably meant, or None. A key that is there already is not meant."""
    word = str(key).lower()
    there = {NEWER_KEYS.get(name, name) for name in row if name in allowed}
    usual = [name for name in OTHER_NAMES.get(word, ()) if name in allowed]
    if usual:  # An item of a bar chart may have both 'value' and 'values'. The list is 'values'.
        name = usual[-1] if isinstance(row[key], list) else usual[0]
        return None if name in there else name
    # Nobody means row_name, which is new, with a key such as names or rows.
    close = difflib.get_close_matches(word, [name for name in allowed if name != "row_name"], 1, 0.5)
    return close[0] if close and NEWER_KEYS.get(close[0], close[0]) not in there else None


def written_key(row, older, where):
    """Which of two names of the same key the writer used. The newer one when neither is there."""
    newer = NEWER_KEYS[older]
    if older in row and newer in row:
        raise ValueError(f"{where} has {newer!r} and {older!r}, which mean the same. Keep one of them.")
    return older if older in row else newer


def in_json(value):
    """The start of a value as it stands in the description, for a message."""
    return json.dumps(value, ensure_ascii=False)[:60]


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
            raise ValueError(f"{key} in {where} must be true or false, not {in_json(value)}")
        many = isinstance(value, list) and (key in TEXT_LISTS or key in lists.split())
        if many or key in ONE_TEXT:
            for i, entry in enumerate(value if many else [value]):
                if (isinstance(entry, (bool, list, dict)) or (many and entry is None and key != "text")
                        or (isinstance(entry, float) and not math.isfinite(entry))
                        or (key == "unit" and isinstance(entry, (int, float)))):
                    place = f"{key}[{i}]" if many else key
                    raise ValueError(f"{place} in {where} must be a text, not {in_json(entry)}")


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


# --- Colors ------------------------------------------------------------------------------------------------------
def mix(a, b, share):
    share = max(0.0, min(1.0, share))
    pairs = ((int(a[i:i + 2], 16), int(b[i:i + 2], 16)) for i in (1, 3, 5))
    return "#" + "".join(f"{round(one * (1 - share) + other * share):02x}" for one, other in pairs)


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
def path_data(*parts):
    """The d of a path. Letters are the commands, numbers their coordinates."""
    joined = " ".join(part if isinstance(part, str) else px(part) for part in parts)
    return re.sub(" ?([A-Z]) ?", r"\1", joined)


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
            names = ", ".join(COLOR_NAMES)
            raise ValueError(f"Unknown color {name!r}. Use a name ({names}, accent, rest, good, warn, bad), "
                             "which fits both themes, or a 6-digit hex color such as #0969da")
        return visible(name, t["bg"])

    def in_all(self, value):
        """A color in the light and in the dark picture, because both have to choose the same entries of the palette."""
        return tuple(self.color(value, theme) for theme in (("neon",) if self.theme == "neon" else ("light", "dark")))

    def palette(self, rows, more=()):
        """One color for each row: its own, or the next one that looks different from accent and the other rows.

        more holds pairs of a row number and a color that is used somewhere else for this row, or None and a color of
        no row. The other rows avoid it as long as enough colors are left. When every color looks like a given one, the
        most different one is taken.
        """
        shown = {name: self.in_all(name) for name in (*COLOR_NAMES, "accent")}
        # The palette says how close is too close.
        gaps = [closest(colors) for colors in zip(*(shown[name] for name in COLOR_NAMES))]

        def unlike(one, others):
            """How different a color looks from the closest other one: 1 is enough, 0 is the same in one picture."""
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
            looks = {}
            for name in order:
                taken = used if name == "accent" else [*used, shown["accent"]]
                looks[name] = unlike(shown[name], taken), unlike(shown[name], elsewhere)
            name = max(order, key=looks.get)
            if not looks[name][0] or (i >= count and len(set(used)) >= count):
                raise ValueError(f"More than {count} colors cannot be told apart. "
                                 "Combine the small ones in one 'Other' entry.")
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
        place = f'x="{px(x)}" y="{px(y)}" font-size="{px(size)}"'
        self.add(f'<text {place} fill="{self.t.get(fill, fill)}"{extra}>{esc(value)}</text>')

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
        place = f'x="{px(x)}" y="{px(y)}" width="{px(width)}" height="{px(height)}"'
        self.add(f'<rect {place} fill="{self.t.get(fill, fill)}"{extra}/>')

    def line(self, x1, y1, x2, y2, stroke="border", width=1, dash=""):
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<line x1="{px(x1)}" y1="{px(y1)}" x2="{px(x2)}" y2="{px(y2)}" stroke="{self.t.get(stroke, stroke)}" '
                 f'stroke-width="{px(width)}"{extra}/>')

    def dot(self, x, y, color):
        """A point of a line, with a ring in the color of the background."""
        self.add(f'<circle cx="{px(x)}" cy="{px(y)}" r="4.5" fill="{color}" stroke="{self.t["bg"]}" stroke-width="2"/>')

    def bar(self, x0, x1, y, thick, fill):
        """A horizontal bar from the baseline x0 to the value x1, rounded only at the value."""
        if x0 == x1:
            return
        if abs(x1 - x0) < 1:
            x1 = x0 + (1 if x1 > x0 else -1)
        r = min(4, abs(x1 - x0) / 2)
        s = 1 if x1 > x0 else -1
        near, bottom = x1 - s * r, y + thick
        d = path_data("M", x0, y, "H", near, "Q", x1, y, x1, y + r, "V", bottom - r, "Q", x1, bottom, near, bottom,
                      "H", x0, "Z")
        self.add(f'<path data-from="{px(x0)}" data-to="{px(x1)}" d="{d}" fill="{fill}"/>')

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
        wished = self.spec.get("accent") is not None and self.kind in ACCENT_HINTS
        # The frame of neon has the main color.
        if wished and self.theme != "neon" and not any(f'"{self.accent}"' in shape for shape in self.shapes):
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
        sizes = (float(s.split('font-size="')[1].split('"')[0]) for s in self.shapes if s.startswith("<text"))
        on_phone = min(sizes, default=SMALL) * core.PHONE_WIDTH / self.width
        if on_phone < core.MIN_PHONE_TEXT:
            self.warn(f"At width {self.width} the smallest text is {on_phone:.1f} px high on a phone. "
                      f"Leave out 'width' ({WIDTH} is the default).")
        title = said(self.spec, "title") or self.kind
        place = f'x="0.75" y="0.75" width="{px(self.width - 1.5)}" height="{px(height - 1.5)}"'
        frame = f'<rect {place} rx="12" fill="{self.t["bg"]}"'
        frame += f' stroke="{self.t["border"]}" stroke-width="1.5"/>' if self.theme == "neon" else "/>"
        if self.theme == "neon":
            frame += f'<rect x="12" y="0" width="{px(self.width - 24)}" height="4" rx="2" fill="{self.accent}"/>'
        return "\n".join([
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" height="{height}" '
            f'viewBox="0 0 {self.width} {height}" role="img" font-family="{SANS}">',
            f"<!-- md-viz {self.kind} {self.theme} -->",
            f"<title>{esc(title)}</title>",
            f"<desc>{esc(self.describe())}</desc>",
            frame, *self.shapes, "</svg>\n"]), self.width, height

    def describe(self, limit=None):
        """Title, subtitle and numbers in one line. A limited text ends at a whole entry.

        The subtitle does not count, so it takes no number away.
        """
        subtitle = "" if self.kind == "hero" else said(self.spec, "subtitle")  # A hero has it in its rows.
        about = [" ".join(text.split()).rstrip(".") for text in (said(self.spec, "title"), subtitle, self.about)]
        head = ". ".join(dict.fromkeys(filter(None, about)))  # The same text is said once.
        limit = limit and limit + len(head) - len(about[0])
        if limit and self.short:
            return ". ".join(part for part in (head, self.short) if part)
        parts = []
        for row in self.rows:
            cells = [" ".join(str(c).split()) for c in row]
            named = [f"{name} {cell}" if name and len(self.head) > 2 else cell
                     for name, cell in zip(self.head[1:], cells[1:]) if cell]
            parts.append(f"{cells[0]}: {', '.join(named)}" if cells[0] and named else cells[0] or ", ".join(named))
        out = head
        for i, part in enumerate(parts):
            joined = f"{out}. {part}" if out == head and head else f"{out}; {part}" if out else part
            if limit and len(joined) > limit and i:
                return out + "; …"
            out = joined
        return out


# --- Numbers and names along an axis -----------------------------------------------------------------------------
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
        places = (i for names in (MONTHS, DAYS) for i, full in enumerate(names, 1) if name in (full, full[:3]))
        return str(next(places, word[0]))

    def even(values, cycle=None):
        """The same step every time. In a cycle the count starts again: 22, 23, 0, 1."""
        steps = {(b - a) % cycle if cycle else b - a for a, b in zip(values, values[1:])}
        return len(steps) == 1 and 0 not in steps and (not cycle or min(steps) * 2 <= cycle)

    labels = [re.sub(r"[A-Za-z]+", number, label) for label in labels]
    amounts = [re.fullmatch(r"([^\d+-]*)([-+]?\d[\d,]*(?:\.\d+)?)(\D*)", label) for label in labels]
    if all(amounts) and len({amount.group(1, 3) for amount in amounts}) == 1:
        if even([exact(amount[2].replace(",", "")) for amount in amounts]):
            return True
    parts = [re.split(r"(\d+)", label) for label in labels]
    if len({tuple(part[::2]) for part in parts}) > 1:
        return False
    rows = [[int(n) for n in part[1::2]] for part in parts]
    moving = [column for column in zip(*rows) if len(set(column)) > 1]
    if len(moving) == 1:
        cycles = [cycle for cycle in (7, 12, 24, 60) if max(moving[0]) <= cycle]
        if any(even(moving[0], cycle) for cycle in (None, *cycles)):
            return True
    if len(moving) == 2:  # Quarters, months, hours, weeks or minutes with the larger unit before or behind them.
        counts = [([high * base + low for high, low in zip(*pair)], base)
                  for pair in (moving, moving[::-1]) for base in (4, 12, 24, 52, 60)]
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
    """Whether all names are dates or times.

    A reader knows what is missing between Jan 31 and Mar 31, 11 AM and 1 PM or H2 2024 and H2 2025.
    """
    pairs = [re.fullmatch(r"(\d\d?)/(\d\d?)", name) for name in names]
    if all(pairs):  # 1/8, 1/4, 1/2 are no dates: days follow each other and start again only with a new year.
        rows = [[int(n) for n in pair.groups()] for pair in pairs]
        ways = (rows, [row[::-1] for row in rows])
        if not any(all(a < b or a[0] - b[0] > 6 for a, b in zip(way, way[1:])) for way in ways):
            return False
    return all(found and BESIDE.fullmatch(rest) for rest, found in (CALENDAR.subn(" ", name) for name in names))


class NameRow:
    """Places for the names along an axis from left to right. A place is (start, end, lines of the name)."""

    def __init__(self, left, right, pitch):
        self.left, self.right, self.pitch = left, right, pitch

    def place(self, x, *lines):
        wide = max(text_width(line, SMALL) for line in lines)
        start = max(self.left, min(x - wide / 2, self.right - wide))
        return start, start + wide, lines

    def apart(self, spots):
        inside = all(end <= self.right + 0.01 for _, end, _ in spots)
        return inside and all(a[1] + 12 <= b[0] for a, b in zip(spots, spots[1:]))

    def halves(self, name):
        """A name that is wider than its step, in two lines of about the same length."""
        words = name.split() if text_width(name, SMALL) > self.pitch - 12 else [name]
        cuts = [(" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))]
        return min(cuts, key=lambda cut: max(text_width(line, SMALL) for line in cut), default=(name,))

    def rightward(self, starts, wide):
        starts = [max(starts[0], self.left), *starts[1:]]
        for i in range(1, len(starts)):
            starts[i] = max(starts[i], starts[i - 1] + wide[i - 1] + 12)
        return starts

    def leftward(self, starts, wide):
        starts = [*starts[:-1], min(starts[-1], self.right - wide[-1])]
        for i in range(len(starts) - 1, 0, -1):
            starts[i - 1] = min(starts[i - 1], starts[i] - wide[i - 1] - 12)
        return starts

    def settle(self, row):
        """The starts of the names of one line, moved apart where they touch.

        None when a name would not stand at its step.
        """
        wide, starts = [text_width(name, SMALL) for _, name in row], [self.place(x, name)[0] for x, name in row]
        both = (self.leftward(self.rightward(starts, wide), wide), self.rightward(self.leftward(starts, wide), wide))
        # The mean keeps the space as well.
        spots = [((one + other) / 2, w, x) for one, other, w, (x, _) in zip(*both, wide, row)]
        good = all(max(self.left, x - w) - 0.01 <= start <= min(self.right - w, x) + 0.01 for start, w, x in spots)
        return [start for start, _, _ in spots] if good else None


def spread_labels(canvas, xs, labels, y, left, right, above=False):
    """Names along an axis, over two lines when one has no room for all. Returns the height of the second line.

    When two lines have no room either, some names are left out and a warning names them. A count such as 1, 2, 3 needs
    no second line and no warning, and dates and times need no warning. The first and the last name always stay.
    """
    named = [(x, " ".join(label.split())) for x, label in zip(xs, map(core.clean_text, labels)) if label.strip()]
    if not named:
        return 0
    names, room = [name for _, name in named], (right - left) * 0.45
    row = NameRow(left, right, xs[1] - xs[0] if len(xs) > 1 else right - left)
    spots = [row.place(x, core.wrap(name, room, SMALL, lines=1)[0][0]) for x, name in named]
    complete, even = [row.place(x, name) for x, name in named], counts_evenly(names)
    if not even and not (spots == complete and row.apart(spots)):
        folded = [row.place(x, *row.halves(name)) for x, name in named]
        if row.apart(folded):
            for start, end, lines in folded:
                for i, line in enumerate(lines, 2 - len(lines) if above else 0):
                    canvas.text((start + end) / 2, y + 22 * i, line, SMALL, fill="muted", anchor="middle")
            return 22
        turns = [row.settle(named[i::2]) for i in (0, 1)] if len(named) > 1 else [None]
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
        if row.apart([spots[i] for i in chosen]):
            break
    for i in chosen:
        canvas.text(spots[i][0], y, canvas.fit(names[i], room, SMALL, lines=1)[0], SMALL, fill="muted")
    if len(chosen) < count and not even and not dates_or_times(names):
        lost = ", ".join(repr(name) for i, name in enumerate(names) if i not in chosen)
        canvas.warn(f"The axis has no room for the names {lost}. Use shorter or fewer names.")
    return 0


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
                raise ValueError("Say where the arrows go: add \"to\": [\"name of a box in the next layer\"] "
                                 "to the boxes, or \"arrows\": false")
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
                turning.append({"from": a["key"], "to": b["key"], "start": x, "end": end,
                                "room": (b["x0"] + 16, b["x1"] - 16)})
    levels = turn_levels(turning)
    for one, other in on_top(turning, levels):
        starts = [r["start"] for r in turning if r["from"] != other["from"] and r["to"] != other["to"]]
        low, high = other["room"]
        free = [x for x in (low, high, *(s + d for s in starts for d in (-ARROW_GAP, ARROW_GAP)))
                if low <= x <= high and all(abs(x - s) >= ARROW_GAP - 1e-9 for s in starts)]
        other["end"] = min(free, key=lambda x: abs(x - other["end"]), default=other["end"])
    for one, other in on_top(turning, levels):
        pair = " and ".join(f"from {arrow['from']!r} to {arrow['to']!r}" for arrow in (one, other))
        c.warn(f"The arrows {pair} run on top of each other. Change the order of the boxes.")
    return direct + [(r["start"], levels[r["to"]], r["end"]) for r in turning]


def beside(one, other):
    """The first arrow leaves its box where the second one, which shares neither start nor target, comes down."""
    near = abs(one["start"] - other["end"]) < ARROW_GAP - 1e-9
    return near and one["from"] != other["from"] and one["to"] != other["to"]


def on_top(turning, levels):
    """Pairs of arrows that run on top of each other: the first one turns below the turn of the second one."""
    return [(one, other) for one in turning for other in turning
            if levels[one["to"]] > levels[other["to"]] and beside(one, other)]


def turn_levels(turning):
    """A height for the turn of each target. An arrow turns away before another one comes down at its place."""
    levels, waiting = {}, list(dict.fromkeys(r["to"] for r in turning))
    while waiting:
        late = {other["to"] for one in turning for other in turning if one["to"] in waiting and beside(one, other)}
        target = next((t for t in waiting if t not in late), waiting[0])
        waiting.remove(target)
        levels[target] = len(levels)
    return levels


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


# --- The numbers as text -----------------------------------------------------------------------------------------
def markdown_table(canvas, summary):
    """The numbers of the picture as text that can be searched, copied and read aloud."""
    def cell(value):
        text = re.sub(r"([\\|*_`~\[\]])", r"\\\1", " ".join(str(value).split()))
        return text.replace("&", "&amp;").replace("<", "&lt;")
    def numeric(i):
        shown = [str(row[i]) for row in canvas.rows if i < len(row) and str(row[i]).strip()]
        return all(re.match(r"[-+\u2212\u2013]?[\d.]*", text)[0] for text in shown)
    width = max(len(row) for row in canvas.rows)
    used = [i for i in range(width) if i == 0 or any(i < len(row) and str(row[i]).strip() for row in canvas.rows)]
    head = [cell(canvas.head[i]) if i < len(canvas.head) else "" for i in used]
    if len(head) > 1 and not any(head):  # There is one value for each row, and no series that names it.
        names = [said(canvas.spec, key) for key in ("subtitle", "title", "unit")]
        head[2 if canvas.kind == "sankey" else 1] = next((cell(name) for name in names if name.strip()), "")
    head[0] = cell(said(canvas.spec, "row_name")) or head[0]
    lines = ["| " + " | ".join(h or " " for h in head) + " |",
             "|" + "|".join("--:" if i and numeric(i) else ":--" for i in used) + "|"]
    lines += ["| " + " | ".join(cell(row[i]) if i < len(row) else "" for i in used) + " |" for row in canvas.rows]
    return "\n".join([f"<details><summary>{esc(summary)}</summary>", "", *lines, "", "</details>"])
