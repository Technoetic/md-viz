"""Shared parts of the md-viz scripts: colors, text size, number format, README slots and safe files.

Standard library only.
"""
import base64
from difflib import get_close_matches
import html
import json
import os
from decimal import Decimal
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import unicodedata
from urllib.parse import quote, unquote_to_bytes, urlsplit
import xml.etree.ElementTree as ET

SLOT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
# A README column on github.com is about 838 px wide on a desktop and 358 px on a 390 px phone.
PHONE_WIDTH = 358
MIN_PHONE_TEXT = 9.0
SVG_NS = "{http://www.w3.org/2000/svg}"


# --- Sizes and colors of the pictures ----------------------------------------------------------------------------
WIDTH, SMALL = 640, 18  # 18 px on a 640 px picture is 10 px on a phone.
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
             "warn": "#FFBB54", "bad": "#FF2E93", "low": "#141D38", "high": "#FF2E93", "zero": "#1E293B",
             "series": NEON,
             "tints": ("#39221a", "#0a2f2e", "#342a13", "#381d2e", "#0c3019", "#292942", "#392126")},
}


def luminance(color):
    """How light a color is as WCAG 2 defines it, from 0 for black to 1 for white."""
    parts = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    linear = [part / 12.92 if part <= 0.04045 else ((part + 0.055) / 1.055) ** 2.4 for part in parts]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(one, other):
    """The contrast of two colors as WCAG 2 defines it, from 1 to 21."""
    dark, light = sorted((luminance(one), luminance(other)))
    return (light + 0.05) / (dark + 0.05)


def px(value):
    """A number as SVG text: at most two decimals."""
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


# --- Text size ---------------------------------------------------------------------------------------------------
# Advance widths of U+0020 to U+007E in 1/100 em: the wider of Arial and Segoe UI for each character.
_REGULAR = (
    28, 28, 39, 59, 56, 89, 80, 23, 33, 33, 42, 68, 28, 40, 28, 39, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56, 28, 28,
    68, 68, 68, 56, 102, 67, 67, 72, 72, 67, 61, 78, 72, 28, 50, 67, 56, 90, 75, 78, 67, 78, 72, 67, 61, 72, 67, 94,
    67, 67, 61, 30, 38, 30, 68, 56, 33, 56, 59, 50, 59, 56, 31, 59, 57, 24, 24, 50, 24, 86, 57, 59, 59, 59, 35, 50,
    34, 57, 50, 72, 50, 50, 50, 33, 26, 33, 68,
)
_BOLD = (
    28, 33, 49, 59, 58, 89, 85, 29, 37, 37, 46, 71, 28, 40, 28, 44, 58, 58, 58, 58, 58, 58, 58, 58, 58, 58, 33, 33,
    71, 71, 71, 61, 98, 72, 72, 72, 74, 67, 61, 78, 77, 32, 56, 72, 61, 96, 79, 78, 67, 78, 72, 67, 61, 72, 67, 100,
    67, 67, 61, 37, 44, 37, 71, 56, 33, 56, 62, 56, 62, 56, 38, 62, 61, 28, 28, 56, 28, 92, 61, 61, 62, 62, 40, 56,
    39, 61, 56, 80, 56, 56, 50, 39, 33, 39, 71,
)


def char_width(char, bold=False):
    """Width of one character in em."""
    code = ord(char)
    if 32 <= code <= 126:
        return (_BOLD if bold else _REGULAR)[code - 32] / 100
    if unicodedata.category(char) in ("Mn", "Me", "Cf"):
        return 0.0
    if unicodedata.east_asian_width(char) in ("W", "F"):
        return 1.35 if code >= 0x1F000 else 1.0
    # Numbers in black circles, per mille, numero.
    if 0x24EB <= code <= 0x24FF or 0x2776 <= code <= 0x2793 or char in "\u2030\u2116":
        return 1.35
    # Arrows, signs, long dash, dots.
    if 0x2190 <= code <= 0x27BF or char in "\u2014\u2026\u2122\u00a9\u00ae\u00bc\u00bd\u00be":
        return 1.0
    if char.isupper():  # Greek, Cyrillic and Latin letters with accents.
        return 0.9 if bold else 0.85
    return 0.68 if bold else 0.64


def text_width(text, size, bold=False, mono=False):
    """Width in px that is safe on Windows, macOS, Linux and phones.

    It fits Latin, Greek, Cyrillic, Korean, Chinese and Japanese."""
    if mono:
        cells = (1.0 if ord(c) > 0x2122 and char_width(c) >= 1 else 0.61 if char_width(c) else 0 for c in str(text))
        return sum(cells) * size
    return sum(char_width(c, bold) for c in str(text)) * size * 1.04


def display_width(text):
    """Width in terminal cells."""
    return sum(0 if unicodedata.category(c) in ("Mn", "Me", "Cf") else
               2 if unicodedata.east_asian_width(c) in ("F", "W") else 1 for c in str(text))


_CJK = "\u2e80-\u9fff\uf900-\ufaff"  # Ideographs and kana may break anywhere. Hangul breaks at spaces.
_PIECE = re.compile(rf"[{_CJK}]\s*|[^\s/\-_.,\u00b7{_CJK}]*[/\-_.,\u00b7]?\s*")


def _tokens(text):
    """Parts that may start a new line."""
    out = []
    for word in re.findall(r"\S+\s*", text):
        out += [p for p in _PIECE.findall(word) if p] if re.search(f"[{_CJK}]", word) else [word]
    return out


def wrap(text, width, size, bold=False, mono=False, lines=2):
    """Break text into at most `lines` lines. Returns (lines, whole text shown)."""
    def fits(value):
        return text_width(value.rstrip(), size, bold, mono) <= width

    out = []  # Lines with the spaces at their end, so that the rest can be joined again.
    for paragraph in str(text).split("\n"):
        current = ""
        for token in _tokens(paragraph):
            if fits(current + token):
                current += token
                continue
            if current:
                out.append(current)
            current = ""
            # A name that is wider than the line breaks after / - _ . and, if it has to, anywhere.
            for piece in [token] if fits(token) else [p for p in _PIECE.findall(token) if p]:
                if not fits(current + piece) and current:
                    out.append(current)
                    current = ""
                while not fits(piece):
                    cut = next((n for n in range(len(piece) - 1, 1, -1) if fits(piece[:n])), 1)
                    out.append(piece[:cut])
                    piece = piece[cut:]
                current += piece
        out.append(current.rstrip() + " ")
    shown = [line.rstrip() for line in out]
    last = "".join(out[lines - 1:]).rstrip()
    if len(out) <= lines or fits(last):  # Short paragraphs may share the last line.
        return shown if len(out) <= lines else [*shown[:lines - 1], last], True
    while last and not fits(last + "\u2026"):
        last = last[:-1]
    return shown[:lines - 1] + [last.rstrip() + "\u2026"], False


# --- Values and names --------------------------------------------------------------------------------------------
def finite(value, field="value"):
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError):
        raise ValueError(f"{field} must be a finite number, not {value!r}") from None
    if isinstance(value, bool) or number != number or number in (float("inf"), float("-inf")):
        raise ValueError(f"{field} must be a finite number, not {value!r}")
    return number


def exact(value):
    """The number as it was written, so that sums get no rounding errors: 0.1 + 0.2 is 0.3."""
    if isinstance(value, float):
        number = Decimal(repr(value))  # A 16th digit comes from the calculation: 0.30000000000000004 is 0.3.
        return number if len(number.as_tuple().digits) <= 15 or not number.is_finite() else Decimal(f"{value:.15g}")
    return Decimal(str(value).strip())


def number_text(value, sign=False):
    """Every digit that was given, with thousands separators and without an exponent: 1234567.5 -> 1,234,567.5"""
    if isinstance(value, str):
        return value
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError(f"A value must be a number or a text, not {value!r}")
    number = exact(value)
    if not number.is_finite():
        raise ValueError(f"A value must be a finite number, not {value!r}")
    text = f"{number or Decimal(0):{'+' if sign else ''},f}"
    text = text.rstrip("0").rstrip(".") if "." in text else text
    return text.replace("-", "\u2212") if sign else text


def clean_text(value, field="text"):
    """Text for a picture. XML has no way to write control characters."""
    text = str(value)
    bad = next((c for c in text if (ord(c) < 32 and c not in "\n\t") or 0xD800 <= ord(c) <= 0xDFFF
                or ord(c) in (0x7F, 0xFFFE, 0xFFFF)), None)
    if bad is not None:
        raise ValueError(f"{field} contains the control character U+{ord(bad):04X}")
    return text.replace("\t", " ")


def esc(value):
    return html.escape(clean_text(value), quote=True)


# --- Markdown lines ----------------------------------------------------------------------------------------------
_HTML_BLOCK = ("address|article|aside|base|basefont|blockquote|body|caption|center|col|colgroup|dd|details|dialog|dir|"
               "div|dl|dt|fieldset|figcaption|figure|footer|form|frame|frameset|h[1-6]|head|header|hr|html|iframe|"
               "legend|li|link|main|menu|menuitem|nav|noframes|ol|optgroup|option|p|param|search|section|summary|"
               "table|tbody|td|tfoot|th|thead|title|tr|track|ul")
_QUOTE = re.compile(r" {0,3}> ?")
_ITEM = re.compile(r"( {0,3})([-+*]|\d{1,9}[.)])( +|$)")
_FOOTNOTE = re.compile(r" {0,3}\[\^[^\]\s]+\]: *")
_RULE = re.compile(r" {0,3}([-*_])(?: *\1){2,} *$")
_FENCE = re.compile(r" {0,3}(`{3,}(?=[^`]*$)|~{3,}).*$")
_HEADING = re.compile(r" {0,3}#{1,6}(?: |$)")
_UNDERLINE = re.compile(r" {0,3}(?:=+|-+) *$")
_RAW_START = re.compile(r" {0,3}<(?:(script|pre|style|textarea)(?:[ >]|$)|(!--)|(\?)|(!\[CDATA\[)|(![A-Za-z]))", re.I)
_RAW_END = (re.compile(r"</(?:script|pre|style|textarea)>", re.I), re.compile("-->"), re.compile(r"\?>"),
            re.compile(r"\]\]>"), re.compile(">"))
_TAG_LINE = re.compile(rf" {{0,3}}</?(?:{_HTML_BLOCK})(?: |/?>|$)", re.I)
_ATTRIBUTE = r"""(?: +[A-Za-z_:][\w.:-]*(?: *= *(?:[^ "'=<>`]+|'[^']*'|"[^"]*"))?)*"""
_LONE_TAG = re.compile(rf" {{0,3}}(?:<[A-Za-z][A-Za-z0-9-]*{_ATTRIBUTE} */?>|</[A-Za-z][A-Za-z0-9-]* *>) *$")
_NEW_BLOCK = (_QUOTE, _FENCE, _HEADING, _RULE, _RAW_START, _TAG_LINE, _FOOTNOTE, _ITEM)  # They end a paragraph.


class Line:
    """One Markdown line: kind is text, blank, code, raw (comment, <pre>) or html.

    nested: inside a list, quotation or footnote. fence: opens or closes a code block.
    begins: the first line of a raw block, of a code block with a fence, or of a text such as a paragraph."""
    __slots__ = ("kind", "body", "nested", "fence", "begins")

    def __init__(self, kind, body, nested, fence=False, begins=False):
        self.kind, self.body, self.nested, self.fence, self.begins = kind, body, nested, fence, begins


class _Scanner:
    """The lines that scan_markdown has classified, and what is open after the last of them."""

    def __init__(self):
        self.out = []
        self.stack = []  # 0 for a quotation, the content offset for a list item and -4 for a footnote.
        self.fence = None  # (mark, length, first line)
        self.raw = None  # (end pattern, first line)
        self.tag = self.paragraph = False
        self.hollow = False  # The line before opened a list item and had nothing in it.

    def add(self, kind, rest, fence=False, begins=False):
        self.out.append(Line(kind, rest, bool(self.stack), fence, begins))

    def scan(self, source, number):
        """Classify the next line."""
        rest, depth = self.inside_stack(source)
        inside = depth == len(self.stack)
        if not inside:
            self.fence, self.raw, self.tag = None, None, False
        if self.goes_on(rest):
            return
        if not rest.strip():
            del self.stack[depth - (self.hollow and inside):]
            self.paragraph = self.hollow = False
            self.add("blank", rest)
            return
        self.hollow = False
        if self.paragraph and inside and _UNDERLINE.match(rest):
            self.paragraph = False
            self.add("text", rest)
            return
        if not inside:
            if self.paragraph and not any(pattern.match(rest) for pattern in _NEW_BLOCK):
                self.add("text", rest)  # A lazy line continues the paragraph.
                return
            del self.stack[depth:]
            self.paragraph = False
        self.begin_block(self.open_stack(rest), number)

    def inside_stack(self, source):
        """The line without the signs and spaces of what is open, and how many of the open parts it belongs to."""
        rest = source.rstrip("\r\n").expandtabs(4)
        for depth, offset in enumerate(self.stack):
            if offset:  # Only a line without any sign, also without spaces, goes on with a footnote.
                filled = rest.strip() if offset > 0 else source.strip("\r\n")
                if filled and len(rest) - len(rest.lstrip(" ")) < abs(offset):
                    return rest, depth
                rest = rest[abs(offset):]
            else:
                quoted = _QUOTE.match(rest)
                if not quoted:
                    return rest, depth
                rest = rest[quoted.end():]
        return rest, len(self.stack)

    def goes_on(self, rest):
        """Whether the line belongs to a code block with a fence, a raw block or HTML that is open."""
        if self.fence:
            closing = re.fullmatch(r" {0,3}(`{3,}|~{3,}) *", rest)
            ends = bool(closing) and closing[1][0] == self.fence[0] and len(closing[1]) >= self.fence[1]
            self.add("code", rest, ends)
            self.fence = None if ends else self.fence
            return True
        if self.raw:
            self.add("raw", rest)
            self.raw = None if self.raw[0].search(rest) else self.raw
            return True
        self.tag = self.tag and bool(rest.strip())
        if self.tag:
            self.add("html", rest)
        return self.tag

    def open_stack(self, rest):
        """Open the quotations, list items and footnotes that begin here. Returns the rest of the line."""
        while self.paragraph or not rest.startswith("    "):
            quoted, note = _QUOTE.match(rest), _FOOTNOTE.match(rest)
            item = None if _RULE.match(rest) else _ITEM.match(rest)
            filled = item and rest[item.end():].strip()
            if item and self.paragraph and not (filled and item[2] in ("-", "+", "*", "1.", "1)")):
                item = None  # Such an item cannot interrupt a paragraph.
            if quoted or note:
                self.stack.append(0 if quoted else -4)
                rest = rest[(quoted or note).end():]
            elif item:
                spaces = len(item[3])
                offset = len(item[1]) + len(item[2]) + (spaces if 1 <= spaces <= 4 and filled else 1)
                self.stack.append(offset)
                rest = rest[offset:]
            else:
                break
            self.paragraph = False
        return rest

    def begin_block(self, rest, number):
        """Classify a line, or what stands behind the signs of its list or quotation, that no open block holds."""
        opener = _FENCE.match(rest)
        start = _RAW_START.match(rest)
        if not rest.strip():
            self.hollow = bool(self.stack) and self.stack[-1] > 0
            self.add("blank", rest)
        elif not self.paragraph and rest.startswith("    "):
            self.add("code", rest)
        elif opener:
            self.fence, self.paragraph = (opener[1][0], len(opener[1]), number), False
            self.add("code", rest, True, True)
        elif start:
            end = _RAW_END[next(i for i, group in enumerate(start.groups()) if group)]
            # The end may be on the first line, also in <!-->.
            self.raw, self.paragraph = None if end.search(rest) else (end, number), False
            self.add("raw", rest, begins=True)
        elif _TAG_LINE.match(rest) or (not self.paragraph and _LONE_TAG.match(rest)):
            self.tag, self.paragraph = True, False
            self.add("html", rest)
        else:
            alone = bool(_HEADING.match(rest) or _RULE.match(rest))
            self.add("text", rest, begins=alone or not self.paragraph)
            self.paragraph = not alone


def scan_markdown(lines):
    """Classify lines by the block rules of CommonMark. Returns the lines and what is still open at the end."""
    scanner = _Scanner()
    for number, source in enumerate(lines, 1):
        scanner.scan(source, number)
    still_open = None
    if scanner.fence:
        still_open = "code block", scanner.fence[2]
    elif scanner.raw:
        still_open = "HTML comment or raw block", scanner.raw[1]
    return scanner.out, still_open


# --- README slots ------------------------------------------------------------------------------------------------
_MARKER = re.compile(r" {0,3}<!--[ \t]*md-viz:")
_EXACT_MARKER = re.compile(r" {0,3}<!-- md-viz:(start|end):([^ ]+) -->[ \t]*")
_MARKDOWN = re.compile(r" {0,3}(?:#{1,6} |\|)|.*(?:\*\*|`|\]\()")  # Text that reads wrong when HTML swallows it.


def markdown_lines(text):
    """Lines with their ends. Only LF, CRLF and CR end a line in Markdown, unlike in str.splitlines."""
    return re.findall(r"[^\r\n]*(?:\r\n|\n|\r)|[^\r\n]+$", text)


def find_slots(lines):
    """Marker pairs outside code. Returns {slot: (start line index, end line index)} and what is still open."""
    scanned, still_open = scan_markdown(lines)
    pairs, active, begin = {}, None, 0
    for i, line in enumerate(scanned):
        if line.kind == "code" or not _MARKER.match(line.body):
            continue
        if line.kind == "raw" and not line.begins:
            continue  # Inside a longer comment, <pre> or the like.
        marker = _EXACT_MARKER.fullmatch(line.body)
        if not marker or not SLOT_RE.fullmatch(marker[2]):
            raise ValueError(f"Malformed md-viz marker on line {i + 1}")
        if line.nested:
            raise ValueError(f"The md-viz marker on line {i + 1} is inside a list, quotation or footnote. "
                             "Move it to the left margin.")
        kind, key = marker.groups()
        if kind == "start":
            if active or key in pairs:
                raise ValueError(f"Nested or duplicate md-viz slot on line {i + 1}")
            active, begin = key, i
        elif active != key:
            raise ValueError(f"Unmatched md-viz end on line {i + 1}")
        else:
            pairs[key] = (begin, i)
            active = None
    if active:
        raise ValueError(f"The md-viz slot {active!r} on line {begin + 1} is never closed")
    return pairs, still_open


def indented_code(lines):
    """The numbers of the lines that are code only because of the spaces at their start.

    Lists and quotations are Markdown on purpose."""
    found, fenced = [], False
    for number, line in enumerate(lines):
        if line.fence and not line.nested:
            fenced = not fenced
        elif line.kind == "code" and not line.nested and not fenced:
            found.append(number)
    return found


def read_text(path, data=None):
    """The text of a UTF-8 file without its byte order mark. data: the bytes, when they are read already."""
    try:
        text = (path.read_bytes() if data is None else data).decode("utf-8-sig")
    except UnicodeDecodeError:
        text = "\0"
    if "\0" in text:  # UTF-16 without a mark is also valid UTF-8, with a zero in every other place.
        raise ValueError(f"{path} is not UTF-8. Save it as UTF-8.")
    return text


def read_input(path, as_json=True):
    """The content of a JSON file, or the text of another one, that a command was told to read."""
    try:
        text = read_text(path)
        return json.loads(text) if as_json else text
    except OSError as exc:
        raise ValueError(f"{path} cannot be read: {exc.strerror or exc}") from None
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path} is not valid JSON. {exc.msg}: line {exc.lineno}, column {exc.colno}") from None


def is_linked(path):
    """Symbolic links and Windows reparse points, including junctions."""
    mode = os.lstat(path)
    names_other_place = getattr(mode, "st_reparse_tag", 0) & 0x20000000
    return stat.S_ISLNK(mode.st_mode) or bool(names_other_place)


def check_writable(path):
    if path.exists() and not os.access(path, os.W_OK):
        raise ValueError(f"{path} is read-only. Allow writing or choose another file.")


def replace_bytes(path, data):
    """Write next to the target first, so that a failed write leaves the old file. A file that exists keeps its name."""
    staged = None
    try:
        handle, name = tempfile.mkstemp(dir=str(path.parent), prefix=".md-viz-")
        staged = Path(name)
        with os.fdopen(handle, "wb") as stream:
            stream.write(data)
        staged.chmod(path.stat().st_mode if path.exists() else 0o644)
        staged.replace(disk_path(path))
    except OSError as exc:  # Its own text names the file with the unknown name.
        raise type(exc)(f"{path} cannot be written: {exc.strerror or exc}") from exc
    finally:
        if staged and staged.exists():
            staged.chmod(0o600)  # Windows does not delete a file that is read-only.
            staged.unlink()


def meant_file(path):
    """The Markdown file that somebody meant who typed the name of a missing one, or None.

    That is a README for a name such as REDME.md, and the same name in other cases. Any other name that is like one of
    a file, such as part-2.md or guides.md, may differ on purpose.
    """
    def parts(name):  # README.ko.md and README2.md are other files than README.md.
        return re.split(r"(\d+|[\W_])", unicodedata.normalize("NFC", Path(name).stem).lower(), maxsplit=1)

    word, *rest = parts(path.name)
    mistyped = (word != "readme" and word[:1] == "r" and abs(len(word) - len("readme")) < 2
                and get_close_matches(word, ["readme"], cutoff=0.82))
    for file in sorted(path.parent.iterdir()):
        same = file.name.lower() == path.name.lower() or mistyped and parts(file.name) == ["readme", *rest]
        if same and file.suffix.lower() in (".md", ".markdown") and file.is_file():
            return file.name
    return None


def check_outputs(readme, outputs):
    """Refuse pictures that would replace the README or that it could not show on GitHub."""
    top = repository(readme.parent) if outputs else None
    for out in outputs:
        if same_file(readme, out):
            raise ValueError("An asset cannot overwrite the README")
        if relative_path(out, readme.parent) is None:
            raise ValueError(f"{out} is on another drive than the README")
        if top and path_below(top, out) is None:
            raise ValueError(f"{out} is outside the repository of the README. Choose another --out.")
        inner = inner_repository(top, out) if top else None
        if inner:
            raise ValueError(f"{out} is outside the repository of the README, "
                             f"because {inner} is a repository of its own. Choose another --out.")


def slot_at_end(text, slot):
    """What stands before and behind the content of a new slot at the end of a README, and the line end."""
    newline = "\r\n" if text.partition("\n")[0].endswith("\r") else "\n"
    sep = ""
    if text and not text.endswith(newline * 2):
        sep = newline if text.endswith("\n") else newline * 2
    return f"{text}{sep}<!-- md-viz:start:{slot} -->{newline}", f"<!-- md-viz:end:{slot} -->{newline}", newline


def breaks_in_html(line):
    """Whether a line reads wrong when an HTML block above it swallows it, such as a heading or a list."""
    return line.nested or line.kind == "code" or line.kind == "text" and _MARKDOWN.match(line.body)


def prepare_readme_slot(readme_path, slot, append_if_missing=True, outputs=()):
    """Validate before generating assets. The returned writer refuses to overwrite a competing edit."""
    if not slot or not SLOT_RE.fullmatch(slot):
        raise ValueError(f"Invalid slot name {slot!r}")
    path = Path(readme_path)
    if not path.parent.is_dir():
        raise ValueError("README parent directory does not exist")
    if path.is_symlink() or (path.exists() and is_linked(path)):
        raise ValueError("Refusing a linked README")
    other = None if path.exists() else meant_file(path)
    if other:
        raise ValueError(f"{path} does not exist. Did you mean {other}? "
                         f"If you want a new file with the name {path.name}, make an empty one first.")
    check_writable(path)
    check_outputs(path, outputs)
    original = path.read_bytes() if path.exists() else None
    text = read_text(path, original or b"")
    bom = "\ufeff" if (original or b"").startswith(b"\xef\xbb\xbf") else ""
    lines = markdown_lines(text)
    slots, still_open = find_slots(lines)
    match = slots.get(slot)
    if not match and not append_if_missing:
        raise ValueError(f"Slot {slot!r} not found in {path}")
    for out in outputs if slots else ():
        shown = rf"(?<![\w./%-])\.?/?{re.escape(relative_url(out, path.parent))}(?![\w%-])"
        for other, (first, last) in slots.items():
            if other != slot and re.search(shown, "".join(lines[first:last])):
                raise ValueError(f"Slot {other!r} already shows {out.name}. Choose another --out.")
    rest = plain = []  # What stands below the slot now, scanned, and what would stand there when the slot were empty.
    if match:
        begin, end = match
        prefix, suffix = "".join(lines[:begin + 1]), "".join(lines[end:])
        scanned = scan_markdown(lines)[0]
        rest, plain = scanned[end + 1:], scan_markdown(lines[:begin + 1] + lines[end:])[0][begin + 2:]
        newline = "\r\n" if prefix.endswith("\r\n") else "\n"
    else:
        if still_open:
            raise ValueError(f"The {still_open[0]} that opens on line {still_open[1]} never closes. Close it first.")
        prefix, suffix, newline = slot_at_end(text, slot)

    def write(snippet):
        body = snippet.replace("\r\n", "\n").replace("\r", "\n")
        first = next(iter(scan_markdown(markdown_lines(body))[0]), None)
        # HTML goes on until an empty line, and GitHub shows Markdown in it as plain text.
        apart = bool(match) and scanned[begin].kind == "html" and bool(first) and first.kind not in ("html", "raw")

        def page(body):
            """The new README, its lines and the lines below the slot, scanned."""
            updated = prefix + body.replace("\n", newline) + newline + suffix
            lines = markdown_lines(updated)
            return updated, lines, scan_markdown(lines)[0][len(lines) - len(rest):]

        updated, new_lines, below = page(f"\n{body}\n" if apart else body)
        swallowed = any(new.kind == "html" and (breaks_in_html(old) or breaks_in_html(alone))
                        for new, old, alone in zip(below, rest, plain))
        if swallowed and not apart:
            updated, new_lines, below = page(body + "\n")  # The HTML of the slot ends before the Markdown below it.
        after, open_after = find_slots(new_lines)
        if set(after) != set(slots) | {slot}:
            raise ValueError("The new content would break the md-viz markers")
        if match and open_after and not still_open:
            line = open_after[1] - after[slot][1] + end
            raise ValueError(f"The {open_after[0]} that opens on line {line} never closes. Close it first.")
        for number in indented_code(below):
            if rest[number].kind == "html":
                raise ValueError(f"GitHub would show line {end + 2 + number} as code, because it is indented below "
                                 f"the Markdown of slot {slot!r}. Remove the spaces at its start.")
        data = (bom + updated).encode("utf-8")
        if data != original:
            if path.is_symlink() or (path.read_bytes() if path.exists() else None) != original:
                raise ValueError("README changed since validation")
            replace_bytes(path, data)
        if original is None:
            print(f"Warning: {path} did not exist, so a new file was made.", file=sys.stderr)
        return "replaced" if match else "appended"

    return write


def update_readme_slot(readme_path, slot, snippet, append_if_missing=True):
    return prepare_readme_slot(readme_path, slot, append_if_missing)(snippet)


# --- Files, links and pictures -----------------------------------------------------------------------------------
def git_program():
    """The full path of git.

    For the bare name, Windows would first start a git.exe in the current folder, which may be a download."""
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        program = os.path.join(folder.strip('"'), "git.exe" if os.name == "nt" else "git")
        if os.path.isabs(program) and os.path.isfile(program) and os.access(program, os.X_OK):
            return program
    return None


def git(folder, *args, data=b""):
    """Output of a read-only git command, or None without git, a repository or an answer.

    data goes to its standard input."""
    # Variables of a running hook would point to another repository.
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX")}
    # .git/config can name programs: fsmonitor, and the ones that fetch missing files of a partial clone.
    # None of them is started.
    env.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="none")
    program = git_program()
    try:
        done = subprocess.run([program, "-C", str(folder), "-c", "core.fsmonitor=false", *args], input=data,
                              capture_output=True, timeout=30, env=env) if program else None
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout if done and done.returncode == 0 else None


def repository(folder):
    """The top folder of the repository that holds this folder, or None.

    .git/config may name a folder in another place."""
    top = git(folder, "rev-parse", "--show-toplevel")
    top = Path(os.fsdecode(top).rstrip("\r\n")) if top else None
    return top if top and path_below(top, folder) is not None else None


def ignored_by_git(*paths):
    """Those of the paths that git ignores."""
    names = {str(full_path(path)): path for path in paths}
    folder = next((parent for parent in Path(next(iter(names))).parents if parent.exists()), ".")
    listed = git(folder, "check-ignore", "-z", "--stdin", data=b"\0".join(map(os.fsencode, names))) or b""
    return [names[name] for name in map(os.fsdecode, listed.split(b"\0")) if name in names]


def same_name(name, names):
    """Those of the names that differ from a name only in case or in the form of their letters."""
    wanted = unicodedata.normalize("NFC", name).lower()
    return [n for n in names if unicodedata.normalize("NFC", n).lower() == wanted]


def disk_path(path):
    """The same path with the names that the disk has: Windows and macOS also find Flow.gif as flow.gif.

    New names stay as they are."""
    path = Path(path)
    found = Path(path.anchor)
    for part in path.parts[1 if path.anchor else 0:]:
        try:
            names = os.listdir(found) if os.path.lexists(found / part) else [part]
        except OSError:
            names = [part]
        if part not in names:
            part = min(same_name(part, names), key=lambda n: n.lower() != part.lower(), default=part)
        found = found / part
    return found


def full_path(path):
    """The absolute path with the names that the disk has. Links are not followed, and nothing has to exist."""
    return disk_path(os.path.abspath(path))


def same_file(one, other):
    """Whether two paths mean the same place, also when nothing is there yet."""
    try:
        return os.path.samefile(one, other)
    except OSError:
        return os.path.normcase(os.path.realpath(one)) == os.path.normcase(os.path.realpath(other))


def path_below(folder, path):
    """The way from a folder to a path, or None when the path is outside. A link on the way keeps its own name."""
    # The second one is for a link that leads into the folder.
    for full in dict.fromkeys((full_path(path), Path(os.path.realpath(path)))):
        for parent in reversed((full, *full.parents)):
            if same_file(parent, folder):
                return full.relative_to(parent)
    return None


def inner_repository(top, path):
    """The way to the repository inside another one, such as a submodule, that holds a path.

    None when the path belongs to the outer one."""
    way = path_below(top, path)
    for folder in (way, *way.parents) if way else ():
        if folder.parts and os.path.lexists(top / folder / ".git"):
            return folder.as_posix()
    return None


def relative_path(path, base):
    """The way from a folder to a path, with .. where it is needed, or None on another drive of Windows."""
    found = []
    for start in dict.fromkeys((full_path(base), Path(os.path.realpath(base)))):
        for up, folder in enumerate((start, *start.parents)):
            below = path_below(folder, path)
            if below is not None:
                found.append(Path(os.path.normpath("../" * up + below.as_posix())).as_posix())
                break
    return min(found, key=lambda way: way.count("/"), default=None)


def relative_url(path, base):
    way = relative_path(path, base)
    return quote(full_path(path).as_posix(), safe="/:") if way is None else quote(way)


def find_file(root, path):
    """(file or None, message). The names must match exactly, because GitHub tells README from readme."""
    if root != path and root not in path.parents:
        return None, "is outside the folder"
    current = root
    for part in path.relative_to(root).parts:
        try:
            names = os.listdir(current)
        except OSError:
            return None, "does not exist"
        if part not in names:
            other = next(iter(same_name(part, names)), None)
            hint = f". There is {other!r}, and GitHub treats these as different names" if other else ""
            return None, "does not exist" + hint
        current = current / part
    return current, ""


def check_output(path, *suffixes):
    if path.suffix.lower() not in suffixes:
        raise ValueError(f"The output must end with {' or '.join(suffixes)}, not {path.name!r}")
    if path.is_dir():
        raise ValueError(f"The output is a folder: {path}")


def check_link(url):
    parts = urlsplit(url)
    if re.search(r"[\s<>\"'`\\]", url) or parts.scheme.lower() not in ("", "http", "https", "mailto"):
        raise ValueError(f"Unsafe link: {url!r}. Use https, mailto, a relative path or #heading, "
                         "and write spaces as %20.")
    return url


def make_folder(folder, made):
    """Make a folder and the ones above it that are missing, and add them to the list."""
    if folder.is_dir():
        return
    if folder.parent != folder:
        make_folder(folder.parent, made)
    try:
        folder.mkdir()
        made.append(folder)
    except FileExistsError:
        if not folder.is_dir():
            raise


def publish(files, write_readme=None, snippet=""):
    """Write all files, then the README. When anything fails, put the earlier files back and remove the new folders."""
    before = {path: path.read_bytes() if path.exists() else None for path in files}
    for path, data in files.items():
        if before[path] != data:
            check_writable(path)
    done, folders = [], []
    try:
        for path, data in files.items():
            done.append(path)
            if before[path] != data:
                make_folder(path.parent, folders)
                replace_bytes(path, data)
        return write_readme(snippet) if write_readme else None
    except BaseException:
        for path in done:
            if before[path] is None:
                if path.exists():
                    path.unlink()
            elif path.read_bytes() != before[path]:
                replace_bytes(path, before[path])
        for folder in reversed(folders):
            try:
                folder.rmdir()
            except OSError:  # Another program has put a file there.
                pass
        raise


def picture_html(src, alt, width, dark=None, still=None, link=None, still_dark=None):
    """An image for GitHub. dark: file for the dark theme. still: file for readers who turned animation off."""
    alt = html.escape(" ".join(clean_text(alt, "alt text").split()), quote=True)
    lines = []
    if still_dark:  # The first source that fits is used.
        lines.append('  <source media="(prefers-reduced-motion: reduce) and (prefers-color-scheme: dark)" '
                     f'srcset="{html.escape(still_dark)}">')
    if still:
        lines.append(f'  <source media="(prefers-reduced-motion: reduce)" srcset="{html.escape(still)}">')
    if dark:
        lines.append(f'  <source media="(prefers-color-scheme: dark)" srcset="{html.escape(dark)}">')
    lines.append(f'  <img src="{html.escape(src)}" width="{width}" alt="{alt}">')
    lines = ["<picture>", *lines, "</picture>"]
    if link:
        lines = [f'<a href="{html.escape(check_link(link))}">', *lines, "</a>"]
    return "\n".join(lines)


def image_markdown(src, alt, link=None):
    alt = " ".join(clean_text(alt, "alt text").split()).replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")
    image = f"![{alt}]({src})"
    return f"[{image}]({check_link(link)})" if link else image


FORBIDDEN_SVG_TAGS = {"script", "foreignobject", "iframe", "embed", "object", "audio", "video", "handler", "listener"}
MAX_INNER_SVG = 3
XML_NS, XHTML_NS = "{http://www.w3.org/XML/1998/namespace}", "{http://www.w3.org/1999/xhtml}"
# The attributes in which url() works, and those with which an animation sets them.
_CSS_ATTRIBUTES = {"style", "fill", "stroke", "filter", "clip-path", "mask", "cursor",
                   "marker", "marker-start", "marker-mid", "marker-end", "from", "to", "by", "values"}
_DOCTYPE = re.compile(r"""<!DOCTYPE\s+[\w:.-]+(?:\s+(?:SYSTEM|PUBLIC\s+(?:"[^"]*"|'[^']*'))"""
                      r"""\s+["']https?://www\.w3\.org/[^"'<>]*["'])?\s*>""")
_CSS_ESCAPE = re.compile(r"\\(?:([0-9a-f]{1,6})(?:\r\n|[ \t\r\n\f])?|(.))", re.I | re.S)
# Comments, url(...) and texts. Alone at the end: a mark that begins one of them, or a backslash, where the reading
# is not certain.
_CSS_PART = re.compile(r"""/\*.*?\*/|url\((?:[ \t\r\n\f]*(?:"[^"\\\r\n\f]*"|'[^'\\\r\n\f]*')|[^"'()\\*]*\))"""
                       r"""|"[^"\\\r\n\f]*"|'[^'\\\r\n\f]*'"""
                       r"""|(/\*|url\(|["'\\])""", re.I | re.S)
_CSS_LOADS = re.compile(r"@import|\b(?:image|image-set|src)\(|(url\([ \t\r\n\f]*['\"]?[ \t\r\n\f]*)", re.I)
_CSS_INSIDE = re.compile(r"#|data:(?:image/(?!svg)|font/|application/(?:octet-stream|[\w.-]*font))", re.I)

# A space behind an escape is a part of it.
_ESCAPED = r"\\(?:(?:[0-9a-f]{6}|[0-9a-f]{1,5}(?![0-9a-f]))(?:[ \t\r\n\f]|(?![ \t\r\n\f]))|[^0-9a-f\r\n\f])"
_SPACE, _GAP = r"[ \t\r\n\f]", r"(?:[ \t\r\n\f]|/\*[^*]*\*+(?:[^/*][^*]*\*+)*/)"
_QUOTED = "|".join(rf"{mark}(?:[^{mark}\\\r\n\f]|{_ESCAPED}|\\(?:\r\n|[\r\n\f]))*{mark}" for mark in "\"'")
_QUOTED = f"(?:{_QUOTED})"
_BARE = rf"""(?:[^"'()\\\x00-\x20\x7f]|{_ESCAPED})+"""
_ADDRESS = rf"(?:{_QUOTED}|(?<=[ \t\r\n\f/])url\({_SPACE}*(?:(?:{_QUOTED}|{_BARE}){_SPACE}*)?\))"
_PREFIX = rf"""(?:{_GAP}+(?:[a-z0-9_-]|[^\x00-\x7f]|{_ESCAPED})+(?={_GAP}|["']))?"""
# The @namespace rules at the start of a style sheet, the only place where CSS allows them.
# Their address is a name that nobody loads.
_NAMESPACE = rf"{_GAP}*@namespace{_PREFIX}{_GAP}*{_ADDRESS}{_GAP}*(?:;|\Z)"
_CSS_NAMESPACES = re.compile(rf"""\A(?:@charset "[^"\\\r\n\f]*";)?(?:{_NAMESPACE})+""", re.I | re.A)


def style_text(elem):
    """The CSS of a <style> as a browser reads it: also what stands after an element inside it."""
    return (elem.text or "") + "".join(part.tail or "" for part in elem)


def css_code(css):
    """CSS with spaces for its comments and texts, as a browser reads it from left to right.

    None when something in it is unusual."""
    out, end = [], 0
    for found in _CSS_PART.finditer(css):
        if found[1]:
            return None
        out += css[end:found.start()], found[0] if found[0][0] in "uU" else " " * len(found[0])
        end = found.end()
    return "".join(out) + css[end:]


def css_loads(css, one=True):
    """What CSS loads from outside, or an empty text.

    In unusual CSS, and in a list of values (not one), comments and texts count too.
    Escapes are read there first: u\\72l( is url( and @\\69mport is @import.
    """
    def char(found):
        code = int(found[1] or "0", 16)
        value = (chr(code) if 0 < code < 0x110000 else "\ufffd") if found[1] else found[2].strip("\n")
        return "\ufffd" if value in ("'", '"') else value  # An escaped quotation mark does not begin or end a text.
    code = css_code(css) if one else None
    readings = [(code, css)]  # (what is judged, what the message shows)
    # A backslash before a line break joins the lines of a text. Outside of a text the line break still separates
    # two names.
    if code is None:
        plain = [_CSS_ESCAPE.sub(char, text) for text in (css, css.replace("\\\n", "\n"))]
        readings = [(text, text) for text in plain]
    for text, shown in readings:
        for found in _CSS_LOADS.finditer(text):
            if not (found[1] and _CSS_INSIDE.match(text, found.end())):
                return " ".join(re.match(r"[^;{}]*", shown[found.start():found.start() + 60])[0].split())
    return ""


def data_svg(url):
    """The text of an SVG in a data: address, as a browser reads it: without line breaks and what follows a #."""
    head, _, body = re.sub(r"[\t\r\n]", "", url).partition("#")[0].partition(",")
    data = unquote_to_bytes(body)
    if head.lower().replace(" ", "").endswith(";base64"):
        data = b"".join(data.split()).rstrip(b"=")
        data = base64.b64decode(data + b"=" * (-len(data) % 4), validate=True)
    return data.decode("utf-8")


def verify_inner_svg(url, depth):
    """The same check for an SVG inside an SVG."""
    if depth > MAX_INNER_SVG:
        raise ValueError(f"The SVG holds more than {MAX_INNER_SVG} pictures inside each other. Draw them in one SVG")
    try:
        text = data_svg(url)
    except ValueError:
        raise ValueError("An SVG inside the SVG cannot be decoded. Write it as UTF-8 in base64") from None
    try:
        verify_github_safe_svg(text, depth)
    except ValueError as exc:
        raise ValueError(f"In an SVG inside the SVG: {exc}") from None


def verify_github_safe_svg(svg_text, depth=0):
    """Refuse what GitHub blocks or what would run or load something when the file is shown as an image or opened.

    depth: how many other SVG files this one is inside of.
    """
    # Without its DOCTYPE a file cannot use names such as &lpar; that a browser knows and this check would not see.
    text = _DOCTYPE.sub(lambda found: "\n" * found[0].count("\n"), svg_text, count=1)
    if re.search(r"<!(DOCTYPE|ENTITY)", text, re.I):
        raise ValueError("The SVG has a DOCTYPE or ENTITY declaration that defines or loads something. "
                         "Remove it: a drawing works without")
    if re.search(r"<\?xml-stylesheet", text, re.I):
        raise ValueError("The SVG loads a style sheet from outside")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError(f"Not valid XML: {exc}") from None
    if root.tag != "{http://www.w3.org/2000/svg}svg":
        raise ValueError(f"Expected an <svg> root with the SVG namespace, got {root.tag}")
    for elem in root.iter():
        local = elem.tag.rsplit("}", 1)[-1].lower()
        if local in FORBIDDEN_SVG_TAGS:
            raise ValueError(f"Forbidden GitHub SVG element: <{local}>")
        if elem.tag.startswith(XHTML_NS):
            raise ValueError(f"The SVG holds the HTML element <{local}>. Remove it or draw it with SVG elements")
        for attr, val in elem.attrib.items():
            name, low = attr.rsplit("}", 1)[-1].lower(), re.sub(r"[\s\x00-\x1f]", "", val).lower()
            link = name in ("href", "src", "ping")
            inside = low.startswith(("#", "data:image/") if local in ("image", "feimage") else "#")
            script = "javascript:" in low and (link or name in _CSS_ATTRIBUTES)
            if re.fullmatch("on[a-z]{3,}", name) or attr == f"{XML_NS}base" or script:
                raise ValueError(f"Forbidden SVG attribute: {attr.replace(XML_NS, 'xml:')}")
            if name == "href" and local == "a":
                if not low.startswith(("#", "http://", "https://", "mailto:")):
                    raise ValueError(f"The link {val[:60]!r} in the SVG must begin with "
                                     "https://, http://, mailto: or #")
            elif (link and not inside) or (name == "attributename" and low.endswith("href")):
                raise ValueError(f"The SVG loads something from outside: {attr}={val[:60]!r}")
            elif link and low.startswith("data:image/svg"):
                verify_inner_svg(val, depth + 1)
            loaded = css_loads(val, name != "values") if name in _CSS_ATTRIBUTES else ""
            if loaded:
                raise ValueError(f"The SVG loads something from outside: {loaded!r} in {attr}")
        loaded = css_loads(_CSS_NAMESPACES.sub("", style_text(elem))) if local == "style" else ""
        if loaded:
            raise ValueError(f"The SVG style loads something from outside: {loaded!r}")
    return True
