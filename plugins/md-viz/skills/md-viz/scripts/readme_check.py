"""Check a README before it is published: links, headings, pictures, text size on a phone, bold text and md-viz markers.

With --since it also lists what the page said before and does not say any more. Python 3.9 or later, standard library
only. It reads files and changes nothing. It does not open web addresses.
"""
import argparse
from bisect import bisect_right
from collections import Counter
import html
import json
import os
from pathlib import Path
import re
import sys
import unicodedata
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True  # Leave no cache files in the installed plugin.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mdviz_core as core  # noqa: E402
from svg_drawing import read_drawing  # noqa: E402

LONG_CODE = 30  # Lines of an open code block.
TALL = 760      # Height in px of a picture on a desktop.
_GAP = r"[ \t]*(?:\n[ \t]*)?"
_TITLE = "(?:" + "|".join(rf"{a}(?:[^{signs}\\\n]|\\.|\\?\n(?![ \t]*\n))*{b}" for a, signs, b in (('"',) * 3, ("'",) * 3, (r"\(", "()", r"\)"))) + ")"
_AFTER = rf"(?:(?:[ \t]+|[ \t]*\n[ \t]*){_TITLE})?"  # A title is all that may follow an address.
_PATH = r"(?:[^\s()\\]|\\\S)*"
for _ in range(3):  # Pairs of brackets inside brackets.
    _PATH = rf"(?:[^\s()\\]|\\\S|\({_PATH}\))*"
_TARGET = rf"\({_GAP}(?P<url><[^<>\n]*>|(?!<){_PATH}){_AFTER}{_GAP}\)"  # What follows the text of a link.
_INLINE = re.compile(rf"(?<!\\)\]{_TARGET}")
_WORD = r"(?:[^\s()<>\"]|\([^\s()]*\))+"
_MORE = r"(?:[^\s()<>]|\([^\s()]*\))+"  # A later word may have quotation marks.
_SPACED = re.compile(rf"(?<!\\)\]\([ \t]*({_WORD}(?:[ \t]+(?!{_TITLE}[ \t]*\)){_MORE})+){_AFTER}[ \t]*\)")
_DEFINITION = re.compile(rf"^ {{0,3}}\[(?!\^)(?P<label>(?:[^\[\]\\\n]|\\.)+)\]:{_GAP}(?P<url><[^<>\n]*>|[^\s<]\S*){_AFTER}[ \t]*$", re.M)
_REFERENCE = re.compile(r"(?<!\\)\]\[((?:[^\[\]\\\n]|\\.)*)\](?![\[(:\w])")
_BY_NAME = re.compile(r"(?<!\\)\[((?:[^\[\]\\]|\\.)+)\](?:\[((?:[^\[\]\\]|\\.)*)\])?")
_PICTURE_BY_NAME = re.compile(r"(?<!\\)!\[(?P<alt>(?:[^\[\]\\]|\\.)*)\](?:\[(?P<label>[^\[\]]*)\])?(?![(\[:])")
_TAG = re.compile(r"<([A-Za-z][A-Za-z0-9-]*)((?:\s+[A-Za-z_:][\w.:-]*(?:\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s\"'=<>`]+))?)*)\s*/?>")
_ATTR = re.compile(r"([A-Za-z_:][\w.:-]*)(?:\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s\"'=<>`]+)))?")
_CLOSING = re.compile(r"</[A-Za-z][A-Za-z0-9-]*\s*>")
_HTML_HEADING = re.compile(r"<h([1-6])\b[^>]*>(.*?)</h\1\s*>", re.S | re.I)
_ITEM = re.compile(r"[\s>]*(?:(?:[-+*]|\d{1,9}[.)])\s|\[\^[^\]\s]+\]:)")  # Of a list, or a footnote.
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
_FIGURE = re.compile(r"\d+(?:[.,:]\d+)*")  # Also versions, addresses and times.
_ADDRESS = re.compile(r"https?://(?:[^\s<>\"'()]|\((?:[^\s<>\"'()]|\([^\s<>\"'()]*\))*\)|\()+")  # A ) belongs to it only after its (.
_ESCAPE = re.compile(r"\\([!-/:-@\[-`{-~])")
_COMMENT = r"(?<!\\)<!--(?:-?>|.*?-->)"
_HIDDEN = re.compile(rf"(?<![`\\])(`+)(?!`)(?:(?!\n[ \t]*\n).)+?(?<!`)\1(?!`)|{_COMMENT}", re.S)  # Code in a line, or a comment.
_UNREAD = {"mermaid": "Mermaid diagram", "stl": "STL model", "math": "math block"}  # Only GitHub knows whether these are right.
_DRAWN = ("geojson", "topojson", *_UNREAD)  # GitHub draws these code blocks.
_CODE = {ord(sign): 0xE000 + number for number, sign in enumerate("<>&*_[]()!~\\`")}  # Signs that mean nothing in code.
_SIGNS = {code: sign for sign, code in _CODE.items()}
_OPEN = "\ufdd0"  # No page may hold this character.
_QUOTES = dict.fromkeys(map(ord, "'\u2018\u2019\u201c\u201d\u201e\u00ab\u00bb"), '"')  # All count as the same sign.
_MARK = re.compile(r"</?[A-Za-z][^<>]*>")  # A tag, also one that _TAG does not take apart.
_HTML_CODE = re.compile(r"<code\b[^<>]*>((?:[^<]|<(?!/?code\b))*)</code>", re.I)
# Words, and the signs that change what a text says. Others, such as quotation marks, do not count. A dot stands for the end of a sentence.
_MEANS = r"\w+%=$\u20ac\u00a3\u00a5\u20a9\u2264\u2265\u2260\u00b1\u2212-"
_PARTS = re.compile(rf"[{_MEANS}]+|[.!?\u3002](?=\s|\Z)|<(?=\s*[\d=])|!(?==)")
# What may not stand before and after a text that is still there. After letters of other languages a word may go on: \uc11c\ubc84\ub97c.
_NO_WORD = (re.compile(rf"[{_MEANS}]", re.A),) * 2
_NO_LINE = re.compile(r"[\w./@:=+~\\-]"), re.compile(r"\w|[-./:=@+~\\]+\w")
_NO_CODE = re.compile(r"[\w-]", re.A), re.compile(r"\w|[-./]\w", re.A)
_PIPE = re.compile(r"(?<!\\)\|")  # Ends a cell of a table. There \| is the sign |, also in code.
_FORMULA = re.compile(r"(?<![^\s(\0\1])\$\$(?![\s$])[^$\0\1]+\$\$(?!\w)", re.A)


class Report:
    def __init__(self, path):
        self.path, self.errors, self.warnings = path, [], []
        self.gone, self.reworded, self.note = [], [], ""  # Filled by compare().
        self.unreadable = False  # Whether there is no page to check.
        self.drawings = set()  # SVG files of the repository that the page names.
        self.counts = {"links": 0, "pictures": 0, "web addresses (not opened)": 0}
        self.unread = {}  # {language: number of blocks} that nobody checked.

    def error(self, line, message):
        self.errors.append({"line": line, "message": message})

    def warn(self, line, message):
        self.warnings.append({"line": line, "message": message})


def read(path):
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        line = data.count(b"\n", 0, exc.start) + 1
        raise ValueError(f"The file is not saved as UTF-8 (line {line}). Save it again as UTF-8") from None


def read_page(path):
    try:
        return read(path)
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from None


def table_rows(scanned):
    """The indexes of the lines that are rows of a table."""
    def cells(line):
        parts = _PIPE.split(line.body.strip().removeprefix("|"))
        return len(parts) - (len(parts) > 1 and not parts[-1].strip())

    found = set()
    for number, line in enumerate(scanned[1:], 1):
        if line.kind == "text" and not line.begins and scanned[number - 1].kind == "text" and "|" in scanned[number - 1].body \
                and re.fullmatch(r"\s*\|?(?:\s*:?-+:?\s*\|)+(?:\s*:?-+:?\s*)?", line.body) and cells(line) == cells(scanned[number - 1]):
            found.add(number - 1)
            while number < len(scanned) and scanned[number].kind == "text" and not scanned[number].begins:
                found.add(number)
                number += 1
    return found


def mark_shown_comments(rows, scanned):
    """The rows with _OPEN in place of the < of every <!-- that GitHub shows: one after other words, with no --> in the same paragraph or cell."""
    rows, tables = list(rows), None
    for number, (row, line) in enumerate(zip(rows, scanned)):
        if line.kind != "text" or "<!--" not in row:
            continue
        tables = table_rows(scanned) if tables is None else tables
        end = number + 1
        while end < len(scanned) and scanned[end].kind == "text" and not scanned[end].begins and end not in tables:
            end += 1
        for found in re.finditer("<!--", row):
            rest = _PIPE.split(row[found.start():])[0] if number in tables else "\n".join([row[found.start():], *rows[number + 1:end]])
            if not re.match(_COMMENT, rest, re.S):
                rows[number] = rows[number][:found.start()] + _OPEN + rows[number][found.start() + 1:]
    return rows


def visible_text(page, code_span=" ", tabs=False):
    """(text without code, comments and code spans but with the same line numbers, scanned lines, open block)"""
    source = core.markdown_lines(page)
    scanned, still_open = core.scan_markdown(source)
    kept = [line.body if line.kind in ("text", "html", "blank") else "" for line in scanned]
    if tabs:
        kept = [raw.rstrip("\r\n") if line.kind == "html" else body.lstrip(" ") for line, raw, body in zip(scanned, source, kept)]
    text = _HIDDEN.sub(lambda m: "\n" * m[0].count("\n") or ("" if m[0][0] == "<" else code_span), "\n".join(mark_shown_comments(kept, scanned)))
    return text.replace(_OPEN, "<"), scanned, still_open


def without_comments(rows, scanned, still_open):
    """The rows of a page without its HTML comments. What looks like a comment in code stays."""
    if still_open and re.match(r" {0,3}<!--", scanned[still_open[1] - 1].body):  # It hides the rest of the page.
        rows = rows[:still_open[1] - 1] + [""] * (len(rows) - still_open[1] + 1)
    raw = re.sub(_COMMENT, lambda m: "\n" * m[0].count("\n"), "\n".join(row if line.kind == "raw" else "" for row, line in zip(rows, scanned)), flags=re.S)
    text = "\n".join("" if line.kind == "raw" else row.translate(_CODE) if line.kind == "code" else row for row, line in zip(mark_shown_comments(rows, scanned), scanned))
    text = _HIDDEN.sub(lambda m: "\n" * m[0].count("\n") if m[0][0] == "<" else m[0], text).translate(_SIGNS).replace(_OPEN, "<")
    return [one or other for one, other in zip(raw.split("\n"), text.split("\n"))]


def blank(found):
    """Spaces of the same length, so that lines and offsets stay."""
    return re.sub(r"[^\n]", " ", found[0])


def markdown_only(text, scanned):
    """The text of visible_text() with spaces in place of HTML blocks and of tags with brackets, where GitHub does not read Markdown."""
    kinds = [line.kind for line in scanned] + ["text"]
    text = "\n".join(" " * len(row) if kind == "html" else row for row, kind in zip(text.split("\n"), kinds))
    return _TAG.sub(lambda found: blank(found) if "]" in found[0] else found[0], text)


def label_name(label):
    return " ".join(label.casefold().split())


def definitions(prose, scanned, source):
    """{name: match} of the lines such as [name]: address. The first one counts. Inside a paragraph such a line is text."""
    found, after = {}, 0
    for match in _DEFINITION.finditer(prose):
        line = prose.count("\n", 0, match.start())
        if line and line != after and scanned[line - 1].kind == "text" and not _ITEM.match(source[line]) \
                and not (source[line].lstrip().startswith(">") and not source[line - 1].lstrip().startswith(">")) \
                and not re.match(r" {0,3}(?:#{1,6}(?:\s|$)|(?:=+|-+) *$|([-*_])(?: *\1){2,} *$)", scanned[line - 1].body):
            continue
        after = prose.count("\n", 0, match.end()) + 1
        found.setdefault(label_name(match["label"]), match)
    return found


def bracketed(pattern, prose):
    """(match, offset of its [, whether it is a picture) for the ] at the start of every match. Text with an escaped [ is left out."""
    breaks = [0] + [found.end() for found in re.finditer(r"\n[ \t]*(?=\n)", prose)]
    for found in pattern.finditer(prose):
        depth, spot, first = 0, found.start(), breaks[bisect_right(breaks, found.start()) - 1]
        while spot >= first:  # The bracket that belongs to this one. An image may stand inside the text of a link.
            if prose[spot] in "[]" and prose[spot - 1:spot] != "\\":
                depth += 1 if prose[spot] == "]" else -1
                if not depth:
                    yield found, spot, prose[spot - 1:spot] == "!" and prose[spot - 2:spot - 1] != "\\"
                    break
            spot -= 1


def written(url):
    """An address of Markdown without its backslashes."""
    return _ESCAPE.sub(r"\1", url)


def srcset(value):
    """The addresses of a srcset."""
    return [entry.split()[0] for entry in value.split(",") if entry.strip()]


def slug(text):
    """The anchor that GitHub gives to a heading. Every space becomes a hyphen, also the one before a picture or a comment."""
    kept = [c for c in text.lower() if c in "- " or unicodedata.category(c)[0] in "LM" or unicodedata.category(c) in ("Nd", "Nl", "Pc")]
    return "".join(kept).replace(" ", "-")


def heading_text(source):
    """The words of a heading without markup and pictures."""
    source = re.sub(r"(?<![`\\])(`+)(?!`)(.+?)(?<!`)\1(?!`)", lambda m: re.sub(r"^ (.*\S.*) $", r"\1", m[2]).translate(_CODE), source)
    source = re.sub(_COMMENT, "", source, flags=re.S)
    address = rf"{_TARGET}|\[[^\]]*\]"
    source = re.sub(rf"(?<!\\)!\[(?:[^\[\]]|\[[^\[\]]*\])*\](?:{address})", "", source)
    source = re.sub(rf"(?<!\\)\[((?:[^\[\]]|\[[^\[\]]*\])*)\](?:{address})", r"\1", source)
    source = re.sub(r"(?<!\\)</?[A-Za-z][^<>]*>", "", source)
    source = re.sub(r"(?<![\\\w])(\*{1,3}|_{1,3}|~~)(?=\S)(.+?)(?<=\S)\1(?!\w)", r"\2", source)
    source = re.sub(r"(?<!\\)(\*{1,3})(?=\S)(.+?)(?<=[^\s\\])\1", r"\2", source)
    return html.unescape(_ESCAPE.sub(r"\1", source)).translate(_SIGNS)


def own_names(text):
    """The anchors that id and name set in the HTML of visible_text()."""
    return {"".join(values).lower() for _, attributes in _TAG.findall(text)
            for name, *values in _ATTR.findall(attributes) if name.lower() in ("id", "name")}


def anchors(page):
    text, scanned, _ = visible_text(page, tabs=True)
    names, used = set(), {}

    def heading(source):
        name = first = slug(heading_text(source))
        while name in used:  # The second one gets -1. A name that is taken is skipped.
            used[first] += 1
            name = f"{first}-{used[first]}"
        used[name] = 0
        names.add(name)

    paragraph = []
    for line in scanned + [core.Line("blank", "", False)]:
        body = line.body.strip()
        if line.kind == "text" and re.match(r"#{1,6}(\s|$)", body):
            heading(re.sub(r"(?:^|\s+)#+\s*$", "", body.lstrip("#").strip()))
            paragraph = []
        elif line.kind == "text" and paragraph and re.fullmatch(r"=+|-+", body):
            heading(" ".join(paragraph))
            paragraph = []
        else:
            paragraph = paragraph + [body] if line.kind == "text" else []
    for found in _HTML_HEADING.finditer(text):
        heading(found[2])
    return names | own_names(text)


def svg_facts(path):
    """(width, height, smallest text in px at this width, text of <desc>) of an SVG file."""
    text = read(path)
    core.verify_github_safe_svg(text)
    root = ET.fromstring(text)
    box = [float(v) for v in re.findall(r"-?[\d.]+", root.get("viewBox", ""))]
    size = [float(m[0]) if m else 0.0 for m in (re.match(r"[\d.]+(?=(?:px)?$)", root.get(k, "")) for k in ("width", "height"))]
    width, height = (size[0] or (box[2] if len(box) == 4 else 0)), (size[1] or (box[3] if len(box) == 4 else 0))
    scale = width / box[2] if len(box) == 4 and box[2] and width else 1
    note = root.find("{http://www.w3.org/2000/svg}desc")
    return width, height, min((size for size, _ in read_drawing(root)["sizes"]), default=0) * scale, (note.text or "") if note is not None else ""


class Picture:
    """A picture of the page: where it stands, its file, how wide it is shown, and the files for the dark theme and for phones."""

    def __init__(self, offset, file, alt, width="", dark=False, phone=None):
        self.offset, self.file, self.alt, self.dark, self.phone = offset, file, alt, dark, phone
        pixels, share = re.match(r"\d+(?=(?:px)?$)", width), re.match(r"(\d+)%$", width)
        self.pixels, self.share = int(pixels[0]) if pixels else None, min(100, int(share[1])) / 100 if share else 1.0

    def shown(self, own, room):
        """The width in px in a column of this width."""
        return min(self.pixels or (room if self.share < 1 else own or room), room) * self.share


def columns_at(text, offset):
    """How many cells stand next to each other here, in a table with pipes or an HTML table."""
    line = text[text.rfind("\n", 0, offset) + 1:].partition("\n")[0]
    if line.lstrip().startswith("|"):
        return max(1, len(re.findall(r"(?<!\\)\|", line)) - 1)
    before = text[:offset].lower()
    if before.rfind("<table") <= before.rfind("</table"):
        return 1
    row = re.split(r"</tr|</table|<tr", text[max(0, before.rfind("<tr")) + 3:], maxsplit=1, flags=re.I)[0]
    return max(1, len(re.findall(r"<t[dh]\b", row, re.I)))


def leaves(root, goal):
    """Whether a symbolic link on the way leads out of the repository. The links are read, and nothing outside is asked for."""
    for _ in range(40):
        step, parts = root, goal.relative_to(root).parts
        for number, part in enumerate(parts, 1):
            step = step / part
            try:
                goal = Path(os.path.normpath(os.path.join(step.parent, os.readlink(step), *parts[number:])))
            except (OSError, ValueError):
                continue  # Not a link.
            if goal != root and root not in goal.parents:
                return True
            break
        else:
            return False
    return True


def has_repository(folder):
    """Whether a folder belongs to a repository, also when git does not say so."""
    for place in (folder, *folder.parents):
        if place.name == ".git":
            return False
        if os.path.lexists(place / ".git"):
            return True
    return False


def other_repository(root, path, listed, modules):
    """The folder on the way to a path that is a repository of its own, such as a submodule. listed: the answer of git ls-files --stage."""
    for way in dict.fromkeys((path, Path(os.path.realpath(path)))):
        for place in reversed((way, *way.parents)):
            if root in place.parents:
                name = place.relative_to(root).as_posix()
                stored = os.fsencode(name)
                if stored in modules or os.path.lexists(place / ".git") and b"\t" + stored + b"/" not in listed:
                    return name
    return None


def check_ignored(report, root, present):
    """Files that git ignores. present: [(file, line, message)] without the files of other repositories, for which git gives no answer at all."""
    asked = {}
    for file, line, message in present:
        link = next((place for place in reversed((file, *file.parents)) if root in place.parents and place.is_symlink()), file)
        for place in {link, Path(os.path.realpath(file))} - {root}:  # Git refuses a path that goes through a symbolic link.
            asked.setdefault(os.fsencode(str(place)), []).append((line, message))
    ignored = core.git(root, "check-ignore", "--stdin", "-z", data=b"\0".join(asked)) if asked else None
    for line, message in sorted({row for name in (ignored or b"").split(b"\0") for row in asked.get(name, ())}):
        report.error(line, message)


def check(path):
    report = Report(path)
    try:
        page = read(path)
    except ValueError as exc:
        report.unreadable = True
        report.error(int(re.search(r"line (\d+)", str(exc))[1]), str(exc))
        return report
    except OSError as exc:
        report.unreadable = True
        report.error(1, f"This is a folder. Name its files, for example {path.as_posix()}/*.md" if path.is_dir()
                     else f"This file cannot be read. {exc.strerror}" if path.exists() else "This file does not exist. Correct its name")
        return report
    folder = path.resolve().parent
    top = core.git(folder, "rev-parse", "--show-toplevel")
    root = Path(os.fsdecode(top.strip())).resolve() if top else folder
    if root != folder and root not in folder.parents:
        root, top = folder, None
    listed = core.git(root, "ls-files", "--stage", "-z") if top else None  # None: git does not answer.
    modules = set(re.findall(rb"(?:\A|\0)160000 \w+ \d\t([^\0]+)", listed or b""))
    try:
        core.find_slots(core.markdown_lines(page))
    except ValueError as exc:
        found = re.search(r"line (\d+)", str(exc))
        report.error(int(found[1]) if found else 1, str(exc))
    text, scanned, still_open = visible_text(page)
    if still_open:
        report.error(still_open[1], f"The {still_open[0]} that opens here never closes, so the rest of the page is part of it")
    known, present = {path.resolve(): anchors(page)}, []
    prose = markdown_only(text, scanned)
    defined = definitions(prose, scanned, core.markdown_lines(page))

    def line_of(offset):
        return text.count("\n", 0, offset) + 1

    def target(url, offset, what):
        """The local file behind an address, or None."""
        url = html.unescape(url.strip("<>").strip())
        try:
            parts = urlsplit(url)
        except ValueError:
            report.error(line_of(offset), f"The {what} {url!r} is not a valid address")
            return None
        if len(parts.scheme) == 1 or parts.scheme == "file":
            report.error(line_of(offset), f"The {what} {url!r} leads to a file of one computer. Use a path inside the repository")
            return None
        if parts.scheme or url.startswith("//"):
            report.counts["web addresses (not opened)"] += parts.scheme in ("http", "https", "") and not url.startswith("data:")
            return None
        report.counts["links" if what == "link" else "pictures"] += 1
        if "\\" in unquote(parts.path):
            report.error(line_of(offset), f"The {what} {url!r} has a backslash. Write / in every address")
            return None
        goal = folder / unquote(parts.path) if not parts.path.startswith("/") else root / unquote(parts.path).lstrip("/")
        goal = Path(os.path.normpath(goal)) if parts.path else path.resolve()
        if goal != root and root not in goal.parents:
            return None  # Such as ../../issues, which is a page on github.com.
        if leaves(root, goal):
            report.warn(line_of(offset), f"The {what} {url!r} goes through a symbolic link that leaves the repository, so it is not checked")
            return None
        other = other_repository(root, goal, listed, modules) if listed is not None else None
        if other:
            report.error(line_of(offset), f"The {what} {url!r} leads into {other!r}. That is another repository, so the address does not work on GitHub. "
                                          "Link to the other repository instead")
            return None
        file, problem = core.find_file(root, goal) if goal != root else (root, "")
        if not file:
            report.error(line_of(offset), f"The {what} {url!r} {problem}")
            return None
        present.append((file, line_of(offset), f"The {what} {url!r} is ignored by git, so it is missing on GitHub"))
        source = "plain=1" in parts.query.split("&")  # Shows the lines of the file, not its headings.
        if parts.fragment and url.strip("#") and file.is_file() and file.suffix.lower() in (".md", ".markdown") and not source:
            wanted = unquote(parts.fragment).lower()
            if file not in known:
                try:
                    known[file] = anchors(read(file))
                except (OSError, ValueError) as exc:
                    known[file] = f"The headings of {file.name} are not checked. {exc}"
            if isinstance(known[file], str):
                report.warn(line_of(offset), f"The {what} {url!r}: {known[file]}")
            elif wanted not in known[file] | {"top"} and not (wanted == "readme" and file.stem.lower() == "readme") \
                    and wanted.removeprefix("user-content-") not in known[file]:
                near = sorted(known[file], key=lambda name: (wanted not in name and name not in wanted, abs(len(name) - len(wanted)), name))[:1]
                hint = f". Closest: #{near[0]}" if near else ""
                if re.fullmatch(r"l\d+(c\d+)?(-l\d+(c\d+)?)?", wanted):
                    hint = f". For a line of the source write ?plain=1#{parts.fragment}"
                report.error(line_of(offset), f"No heading for {url!r}{hint}")
        if file.suffix.lower() == ".svg" and file.is_file():
            report.drawings.add(file)
        return file if file.is_file() else None

    pictures, sources = [], []  # Pictures, and (offset, file) of the other files that <picture> may show.

    def add_picture(url, offset, alt):
        file = target(written(url), offset, "picture")
        if not alt.strip():
            report.warn(line_of(offset), f"The picture {url!r} has no alt text")
        if file:
            pictures.append(Picture(offset, file, alt))

    for found, spot, is_picture in bracketed(_INLINE, prose):
        if is_picture:
            add_picture(found[1], found.start(), prose[spot + 1:found.start()])
        else:
            target(written(found[1]), found.start(), "link")
    by_name = set()
    for found in _PICTURE_BY_NAME.finditer(prose):
        name = label_name(found["label"] or found["alt"])
        by_name.add(name)
        if name in defined:
            add_picture(defined[name]["url"], found.start(), found["alt"])
    for name, found in defined.items():
        if name not in by_name:
            target(written(found["url"]), found.start(), "link")
    check_unread_links(report, prose, defined)
    inside_picture, dark, phone = False, False, None
    for found in re.finditer(rf"{_TAG.pattern}|</picture\s*>", text):
        if not found[1]:
            inside_picture = False
            continue
        tag = found[1].lower()
        attributes = {name.lower(): html.unescape("".join(values)) for name, *values in _ATTR.findall(found[2])}
        if tag == "picture":
            inside_picture, dark, phone = True, False, None
        elif tag == "source" and attributes.get("srcset"):
            media = "".join(attributes.get("media", "").lower().split())
            for entry in srcset(attributes["srcset"]):
                file = target(entry, found.start(), "picture")
                sources += [(found.start(), file)] if file else []
                narrow = re.search(r"max-width:(\d+)", media)
                if file and not phone and narrow and int(narrow[1]) >= 390 and "color-scheme:dark" not in media:
                    phone = file  # What a phone shows instead of the <img>.
            dark |= "prefers-color-scheme:dark" in media
        elif tag == "img" and attributes.get("src"):
            file = target(attributes["src"], found.start(), "picture")
            if "alt" not in attributes:
                report.warn(line_of(found.start()), f"The picture {attributes['src']!r} has no alt text")
            if file:
                pictures.append(Picture(found.start(), file, attributes.get("alt", ""), attributes.get("width", ""),
                                        inside_picture and dark, phone if inside_picture else None))
        elif tag == "a" and attributes.get("href"):
            target(attributes["href"], found.start(), "link")
    if listed is not None:
        check_ignored(report, root, present)
    elif present and has_repository(folder):
        report.warn(1, "Git gives no answer for this repository, so links to files that it ignores are not looked for. Run git status here to see why")
    check_pictures(report, text, pictures, sources)
    check_shape(report, scanned)
    check_drawn(report, page, scanned)
    check_bold(report, page)
    check_html_blocks(report, scanned, defined)
    for rows in (report.errors, report.warnings):
        rows.sort(key=lambda row: row["line"])
    return report


def check_unread_links(report, prose, defined):
    """Links that GitHub shows as text: an address with a space, and a name without a definition."""
    def line_of(offset):
        return prose.count("\n", 0, offset) + 1

    rest = list(prose)
    for found, _, _ in bracketed(_INLINE, prose):  # These are links. Nothing in their address or title is one.
        rest[found.start() + 1:found.end()] = blank(found)[1:]
    rest = "".join(rest)
    for found, spot, is_picture in bracketed(_SPACED, rest):
        address = shown = found[1]
        if label_name(prose[spot + 1:found.start()]) in defined:
            continue  # A link by its name. The brackets after it are text.
        reason, before = "the address has a space", re.split(r"[ \t]+['\"]", address)[0]
        if before != address and ('"' in address or not re.search(r"\.\w+$|/$", address)):  # Such as (a.md 'it's')
            address, reason = before, "the words after the address are not a title"
        sure = re.search(r"^https?://|^\.{0,2}/\S|^#[^\W\d]|\.[A-Za-z][A-Za-z0-9]{0,8}(?:[?#]\S*)?$|/$", address)
        if re.search(r"[,;.:!?] ", address) or not sure and not (address != shown and re.fullmatch(r"\S+(?:/|#\w)\S*", address)):
            continue
        cure = f"#{slug(address[1:])}" if address[0] == "#" else re.sub(r"[ \t]", "%20", re.sub(r"\\(?=\w)", "/", address))
        text = " ".join(prose[spot:found.start() + 1].split())
        message = f"GitHub shows {'!' * is_picture}{text}({shown}) as text, because {reason}. Write {cure}"
        if sure and ("/" in cure or cure[0] == "#") or is_picture:
            report.error(line_of(found.start()), message)
        else:
            report.warn(line_of(found.start()), message + " if this is a link")
    for found, spot, is_picture in bracketed(_REFERENCE, rest):
        text = " ".join(prose[spot + 1:found.start()].split())
        label = " ".join((found[1] or text).split())
        before = prose[spot - 1 - is_picture:spot - is_picture] if spot > is_picture else ""
        if label_name(label) in defined or label.startswith("^") or before.isalnum() or before in ("]", "_") or (before == "[" and not is_picture):
            continue
        if not text and not is_picture or len(text + label) == 2 or (text + label).isdigit() or re.search(r"[|=<>]|\.\.\.|(?:^|\s)-", text + "\n" + label):
            continue  # Such as a[i][j], [1][2] or the options of a command.
        report.warn(line_of(found.start()), f"GitHub shows {'!' * is_picture}[{text}][{found[1]}] as text, because no line [{label}]: with an address "
                                            "is on the page. Add that line or put the address in round brackets")


def check_html_blocks(report, scanned, defined):
    """Markdown inside an HTML block, which GitHub shows as text."""
    first = 0
    while first < len(scanned):
        last = first
        while last < len(scanned) and scanned[last].kind == "html":
            last += 1
        if last > first:
            look_into_html(report, "\n".join(line.body for line in scanned[first:last]), first + 1, defined)
        first = last + 1


def look_into_html(report, block, first, defined):
    def hide(found):  # Not as spaces, because a sign after a tag is not at the start of its line.
        return re.sub(r"[^\n]", "\0", found[0])

    ends = {number for number, row in enumerate(block.split("\n")) if re.search(r"</a>\s*$", row, re.I)}
    block = re.sub(r"<!--.*?(?:-->|\Z)|<(pre|code|samp|kbd|script|style|textarea)\b[^>]*>.*?</\1\s*>|(?<!`)`[^`\n]+`(?!`)", hide, block, flags=re.S | re.I)
    block = _CLOSING.sub(hide, _TAG.sub(hide, block))
    found = []  # (offset, order, what, text, cure)

    def add(pattern, what, cure=""):
        found.extend((m.start(), len(found), what, m[0], cure) for m in re.finditer(pattern, block, re.M))

    add(r"^[ >]*(?:`{3,}|~{3,}).*", "the code fence")
    add(r"^[\0 \t]*[\u251c\u2514\u2502].*", "the file tree")
    add(r"^ {0,3}#{1,6} +[^\s\0].*", "the heading")
    add(r"^ *\|?(?: *:?-+:? *\|)+(?: *:?-+:? *)?$", "the table")
    add(r"\*\*[^\s*\0][^*\n]*\*\*", "the stars of", "Use <b> or ")
    items = [m for m in re.finditer(r"^ *(?:[-*+]|\d{1,9}[.)]) +[^\s\0].*", block, re.M) if block.count("\n", 0, m.start()) - 1 not in ends]
    if len(items) > 1:
        found.extend((m.start(), len(found), "the list item", m[0], "") for m in items)
    for pattern in (_INLINE, _REFERENCE):
        for link, spot, is_picture in bracketed(pattern, block):
            if re.search(r"[/.#]", link[1]) if pattern is _INLINE else label_name(link[1] or block[spot + 1:link.start()]) in defined:
                found.append((spot - is_picture, len(found), "the picture" if is_picture else "the link", block[spot - is_picture:link.end()],
                              "Use <img> or " if is_picture else "Use <a> or "))
    if not found:
        return
    offset, _, what, shown, cure = min(found)
    cure = "Put an empty line and a code fence before it" if what == "the file tree" else (f"{cure}put an empty line before it" if cure else "Put an empty line before it")
    shown = " ".join(shown.replace("\0", " ").split())
    lines = {block.count("\n", 0, row[0]) for row in found}
    more = f" (and {len(lines) - 1} more lines)" if len(lines) > 1 else ""
    report.warn(first + block.count("\n", 0, offset), f"GitHub shows {what} {shown[:60]!r}{more} as text, because Markdown is not read inside HTML. {cure}")


def check_pictures(report, text, pictures, sources):
    """What a reader sees of the SVG files: text size on a phone, height, dark version, numbers that a table repeats."""
    lines = text.split("\n")
    numbers, facts = table_numbers(lines), {}
    for offset, file in [(p.offset, p.file) for p in pictures] + sources:
        if file.suffix.lower() == ".svg" and file not in facts:
            try:
                facts[file] = svg_facts(file)
            except (OSError, ValueError, ET.ParseError) as exc:
                facts[file] = None
                report.error(text.count("\n", 0, offset) + 1, f"{file.name}: {exc}")
    for picture in pictures:
        if not facts.get(picture.file):
            continue
        name, line, columns = picture.file.name, text.count("\n", 0, picture.offset) + 1, columns_at(text, picture.offset)
        width, height, _, note = facts[picture.file]
        phone = picture.phone if facts.get(picture.phone) else picture.file
        own, _, smallest, _ = facts[phone]
        size = smallest * picture.shown(own, core.PHONE_WIDTH / columns) / own if own else smallest
        if smallest and size < core.MIN_PHONE_TEXT:
            report.warn(line, f"On a phone the smallest text of {phone.name} is {size:.1f} px high. Use larger text"
                        + (" or give the picture a line of its own" if columns > 1 or picture.share < 1 else ""))
        full = height * picture.shown(width, 838 / columns) / width if width else height
        if full > TALL:
            report.warn(line, f"{name} is {full:.0f} px high, so readers scroll past the next section. Show less in it")
        if width >= 240 and not picture.dark:
            report.warn(line, f"{name} has no version for the dark theme. Use <picture> with a (prefers-color-scheme: dark) source")
        values = {v.replace(",", "") for v in _NUMBER.findall(note)}
        repeated = next((n for n, cells in numbers if len(values) >= 6 and len(values & cells) >= 0.8 * len(values)), None)
        if repeated:
            report.warn(line, f"The table on line {repeated} repeats the numbers of {name}. Keep one of them or fold the table")


def table_numbers(lines):
    """[(first line, numbers)] of the tables that are not folded."""
    out, folded, start = [], 0, None
    for number, line in enumerate(lines + [""], 1):
        folded = max(0, folded + len(re.findall(r"<details\b", line, re.I)) - len(re.findall(r"</details", line, re.I)))
        if line.lstrip().startswith("|") and not folded:
            if start is None:
                start = number
                out.append((number, set()))
            out[-1][1].update(v.replace(",", "") for v in _NUMBER.findall(line))
        else:
            start = None
    return out


def is_sign(char):
    """Punctuation in the sense of GitHub: ( ) . % + and so on, but not arrows, circled numbers or emoji."""
    return char != "" and (char in "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~" or unicodedata.category(char)[0] == "P")


def visible_stars(text):
    """Offsets of the ** that GitHub does not turn into bold text. The steps follow "process emphasis" of CommonMark."""
    runs = []  # [mark, offset, left, length, may open, may close]
    for found in re.finditer(r"\\.|(\*+|_+)", text, re.S):
        if not found[1]:
            continue
        before, after = text[:found.start()].rstrip("~")[-1:], text[found.end():].lstrip("~")[:1]  # GitHub looks past every ~.
        opens = bool(after.strip()) and (not is_sign(after) or not before.strip() or is_sign(before))
        closes = bool(before.strip()) and (not is_sign(before) or not after.strip() or is_sign(after))
        if found[1][0] == "_":
            opens, closes = opens and (not closes or is_sign(before)), closes and (not opens or is_sign(after))
        runs.append([found[1][0], found.start(), len(found[1]), len(found[1]), opens, closes])
    at = 0
    while at < len(runs):
        closer, partner = runs[at], None
        if closer[5] and closer[2]:
            for i in range(at - 1, -1, -1):
                mark, _, left, length, opens, closes = runs[i]
                odd = (closes or closer[4]) and (length + closer[3]) % 3 == 0 and (length % 3 or closer[3] % 3)
                if mark == closer[0] and opens and left and not odd:
                    partner = i
                    break
        if partner is None:
            at += 1
            continue
        used = 2 if runs[partner][2] > 1 and closer[2] > 1 else 1
        runs[partner][2] -= used
        closer[2] -= used
        for run in runs[partner + 1:at]:  # Marks between a pair stay text.
            run[4] = run[5] = False
    return [run[1] for run in runs if run[0] == "*" and run[2] > 1
            and (text[:run[1]][-1:].strip() or text[run[1] + run[3]:][:1].strip())]


def check_bold(report, page):
    """Stars that stay visible. Common in Korean, Chinese and Japanese, where no space follows the bold words."""
    text, scanned, _ = visible_text(page, "``")
    raw, kept = core.markdown_lines(page), text.split("\n")

    def look(block, first):
        block = _INLINE.sub(lambda m: re.sub(r"[*_]", "x", m[0]), block)
        block = _TAG.sub(lambda m: re.sub(r"[*_]", "x", m[0]), block)
        lines = {}
        for offset in visible_stars(block):
            lines.setdefault(block.count("\n", 0, offset), []).append(offset)
        for down, offsets in list(lines.items())[:1]:
            shown = " ".join(block[max(0, offsets[0] - 2):offsets[-1] + 6].split())[:60].replace("``", "`…`")
            report.warn(first + down, f"GitHub shows the stars of {shown!r}. Between a sign such as ) and a letter they do not make "
                                      "bold text. Put the sign outside the stars or a space next to them")

    block, first = [], 1
    for number, (line, source) in enumerate(zip(scanned + [core.Line("blank", "", False)], raw + [""]), 1):
        body = kept[number - 1] if number <= len(kept) else ""
        starts = _ITEM.match(source) or re.match(r"\s*#{1,6}\s", body)
        if block and (line.kind != "text" or starts):
            if any(re.fullmatch(r"\s*\|?(?:\s*:?-+:?\s*\|)+(?:\s*:?-+:?\s*)?", row) for row in block[1:2]):
                for i, row in enumerate(block):
                    for cell in _PIPE.split(row):
                        look(cell.strip(), first + i)
            else:
                look("\n".join(row.strip() for row in block), first)
            block = []
        if line.kind == "text":
            first = number if not block else first
            block.append(body)
            if re.match(r"\s*#{1,6}\s", body):
                look(body, number)
                block = []


def code_blocks(scanned):
    """{line: (language in small letters, lines of code)} of the closed code blocks with a fence."""
    found, start = {}, None
    for number, line in enumerate(scanned, 1):
        if start and (line.fence or line.kind != "code"):  # The end of a list item closes its block too.
            found[start] = language, rows
            start = None
            if line.fence and not line.begins:
                continue
        if line.fence:
            start, rows, language = number, [], re.match(r"\s*[`~]+\s*([^\s,{]*)", line.body)[1].lower()
        elif start:
            rows.append(line.body)
    return found


def formulas(page):
    """How many formulas between $$ and $$ GitHub draws. A space after the first $$ is right only when the formulas stand alone in a paragraph."""
    text, scanned, _ = visible_text(page, "\1")
    prose, tables, blocks = list(text), table_rows(scanned), []  # blocks: [text, whether it is a paragraph outside of lists]
    for found, spot, _ in bracketed(_INLINE, text):
        prose[spot:found.end()] = re.sub(r"[^\n]", "\1", text[spot:found.end()])
    source, after = core.markdown_lines(page), False
    for number, (line, row) in enumerate(zip(scanned, "".join(prose).split("\n"))):
        if number in tables:
            blocks += [[cell, False] for cell in _PIPE.split(row)]
        elif line.kind in ("text", "html"):
            if after and not line.begins and line.kind == scanned[number - 1].kind:
                blocks[-1][0] += "\n" + row
            else:
                blocks.append([row, not re.match(r" {0,3}#|.*<(?:t[dh]|li|h\d)\b", row, re.I) and (not line.nested or source[number].lstrip().startswith(">"))])
        after = line.kind in ("text", "html") and number not in tables
    count = 0
    for block, paragraph in blocks:
        block = re.sub(r"<(?:a|b|em|div|code)\b[^<>]*>[^<]*", "\0", re.sub(r"<br\s*/?>", " ", block), flags=re.I)  # GitHub draws nothing in these.
        block = written(_CLOSING.sub("\0", _TAG.sub("\0", re.sub(r"(\*\*|__|~~)(\$\$[^$]+\$\$)\1", "\0\\2\0", block))))
        whole = block.strip("\0 \n")
        alone = paragraph and len(whole) > 4 and whole.startswith("$$") and whole.endswith("$$") and "\1" not in whole
        count += len(re.findall(r"\$\$[^\0]+?\$\$", whole) if alone else _FORMULA.findall(block))
    return count


def check_drawn(report, page, scanned):
    """Maps have to be JSON. The other blocks that GitHub draws are only counted."""
    def constant(name):
        raise ValueError(f"{name} is not a value in JSON")

    for start, (language, rows) in code_blocks(scanned).items():
        if language in _UNREAD:
            report.unread[language] = report.unread.get(language, 0) + 1
        elif language in _DRAWN:
            try:
                problem = "" if isinstance(json.loads("\n".join(rows), parse_constant=constant), dict) else "it is not an object in { }"
            except json.JSONDecodeError as exc:
                problem = f"it is not valid JSON. {exc.msg}: line {start + exc.lineno}, column {exc.colno}"
            except (ValueError, RecursionError) as exc:
                problem = f"it is not valid JSON. {exc}"
            if problem:
                report.error(start, f"GitHub cannot draw this {language} block, because {problem}")
    count = formulas(page) if "$$" in page else 0
    if count:
        report.unread["math"] = report.unread.get("math", 0) + count


def check_shape(report, scanned):
    """Long open code blocks and too many alerts."""
    folded, blocks, alerts = 0, code_blocks(scanned), []
    for number, line in enumerate(scanned, 1):
        if line.kind in ("html", "text"):
            folded = max(0, folded + len(re.findall(r"<details\b", line.body, re.I)) - len(re.findall(r"</details", line.body, re.I)))
        if line.kind == "text" and re.fullmatch(r"\s*\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*", line.body, re.I) and line.nested:
            alerts.append(number)
        language, rows = blocks.get(number, ("", ()))
        if len(rows) > LONG_CODE and not folded and language not in _DRAWN:
            report.warn(number, f"This code block has {len(rows)} lines. Fold it with <details> and say in the summary what it shows")
    if len(alerts) > 2:
        report.warn(alerts[2], f"The page has {len(alerts)} alerts. Keep the one or two that prevent damage")


# --- What a new version lost -------------------------------------------------------------------------------------
def old_page(path, since):
    """The page as it was: a copy on disk, or the version of a commit, tag or branch. LookupError: that version has no such page."""
    if Path(since).is_file():
        return read_page(Path(since))
    full = path.resolve()
    name = since if ":" in since else f"{since}:./{full.name}"
    blob = core.git(full.parent, "cat-file", "blob", name)
    if blob is None and ":" not in since:
        known, named = (core.git(full.parent, "rev-parse", "--verify", "-q", wanted) for wanted in (since + "^{tree}", name))
        if known and not named:
            raise LookupError(f"This page does not exist in the version {since}, so there is nothing to compare")
        if since == "HEAD" and not known:
            raise LookupError("Git has no version HEAD here (no commit yet, or no repository), so there is nothing to compare")
    if blob is None:
        raise ValueError(f"{since!r} is neither a file nor a version in git that contains {path}")
    try:
        return blob.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError(f"{path} is not saved as UTF-8 in the version {since}") from None


def plain(markdown):
    """The words of a text without comments: no markup, one space between them, small letters."""
    text = _MARK.sub(" ", markdown)
    for _ in range(2):  # A link, and then a picture in its text.
        text = re.sub(rf"!?\[((?:[^\[\]]|\[[^\[\]]*\])*)\](?:{_TARGET}|\[[^\]]*\])", r"\1", text)
    return " ".join(re.sub(r"[`*_~#>|\\]+", " ", html.unescape(text)).split()).lower()


def only_words(text):
    """The text of plain() as words with a space between them, so that commas and other quotation marks make no difference."""
    return " ".join("." if part in "!?\u3002" else part for part in _PARTS.findall(text) if part.strip("-"))


def contents(page):
    """Headings, sentences and lines of code as (kind, line, section, text). A table cell or a list item counts as a sentence.

    The section of a heading is the heading above its level."""
    source = core.markdown_lines(page)
    scanned, still_open = core.scan_markdown(source)
    bodies = without_comments([line.body for line in scanned], scanned, still_open)
    out, section, words, first, titles, title_end, levels = [], "", [], 0, {}, 0, {}
    shown = visible_text(page)[0]
    for found in _HTML_HEADING.finditer(shown):
        line = shown.count("\n", 0, found.start()) + 1
        titles.setdefault(line, []).append((" ".join(heading_text(found[2]).split()), line + found[0].count("\n"), int(found[1])))

    def close():
        for sentence in re.split(r"(?<=[.!?\u3002])\s+", plain(" ".join(words))):
            if re.search(r"[^\W\d_]", sentence):  # Numbers are compared on their own.
                out.append(("sentence", first, section, sentence.rstrip(".!?:\u3002 ")))
        words.clear()

    def head(line, level, name):
        for other in [other for other in levels if other >= level]:
            del levels[other]
        out.append(("heading", line, levels[max(levels)] if levels else "", name))
        levels[level] = name

    for number, (line, raw, body) in enumerate(zip(scanned, source, bodies), 1):
        body = (_HTML_HEADING.sub(" ", body) if number in titles else body).strip()
        for name, end, level in titles.get(number, ()):
            if name:
                close()
                section, title_end = name, end if end > number else 0
                head(number, level, name)
        if number <= title_end:
            continue
        title = re.match(r"(#{1,6})\s+(.+?)[\s#]*$", body) if line.kind == "text" else None
        if line.kind == "text" and words and re.fullmatch(r"=+|-+", body):
            title = re.match("()(.+)", " ".join(words))
            words.clear()
        row = body.startswith("|")
        if title or row or not body or line.kind not in ("text", "html") or _ITEM.match(raw):
            close()
        if title:
            section = heading_text(title[2]).strip()
            if section:
                head(number, len(title[1]) or (1 if body[0] == "=" else 2), section)
        elif line.kind == "code" and not line.fence and len(body) > 2:
            out.append(("code", number, section, " ".join(body.split())))
        elif line.kind in ("text", "html"):
            for cell in _PIPE.split(body) if row else [body] if body else []:
                first = number if not words else first
                words.append(cell)
                if row:
                    close()
    close()
    return out


def stands(text, part, before, after):
    """Whether a part stands in a text that begins with a space, and not inside of something longer.

    before and after: what may not stand beside it. A regular expression that looks for the part and its sides is ten times slower.
    """
    at = text.find(part)
    while at > 0:
        end = at + len(part)
        if not before.match(text, at - 1) and not (after and after.match(text, end, end + 40)):
            return True
        at = text.find(part, at + 1)
    return False


def has_whole(text, line):
    """Whether a line of code stands in the text, and not as a part of a longer word, number, path or option."""
    return stands(text, line, *_NO_LINE)


def has_words(text, words):
    """Whether these words stand in the text, both from only_words()."""
    return f" {words} " in text or stands(text, words, *_NO_WORD)


def has_code(text, small, code):
    """Whether a piece of code stands in the text. small: the text in small letters.

    Of options such as -o/--output <file> every part may stand somewhere else, and the placeholder may have another name.
    """
    def there(part):
        before, after = _NO_CODE
        after = None if part.endswith("/") else after  # The files of a folder also name the folder.
        exact = re.match(r"-\w", part)  # -v and -V are two options.
        return stands(text if exact else small, part if exact else part.lower(), before, after)

    code = re.sub(r"^(?:\$ |\./)+", "", code)
    parts = re.split(r"[\s,|]+|/(?=-)", re.sub(r"[=:]?<[^<>]*>\S*", " ", code)) if code.startswith("-") else []
    parts = [part for part in parts if re.search(r"\w", part)]
    return there(code) or bool(parts) and all(map(there, parts))


def shown_text(page):
    """(the text of a page as it is written, without comments and the > of a quotation, and with | for the \\| of a table, scanned lines)"""
    source = core.markdown_lines(page)
    scanned, still_open = core.scan_markdown(source)
    shown, tables = without_comments([row.rstrip("\r\n") for row in source], scanned, still_open), table_rows(scanned)
    shown = [re.sub(r"^[ \t]*(?:>[ \t]?)+", "", row) if line.kind in ("text", "html") else row for row, line in zip(shown, scanned)]
    return "\n".join(row.replace("\\|", "|") if number in tables else row for number, row in enumerate(shown)), scanned


def inline_code(page):
    """[(line, text)] of the code inside the text, such as options and file names. One sign alone is left out."""
    shown, scanned = shown_text(page)
    text = "\n".join(row if line.kind in ("text", "html") else "" for row, line in zip(shown.split("\n"), scanned))
    found = [(m.start(), m[0].strip("`")) for m in _HIDDEN.finditer(text) if m[0][0] == "`"]
    found += [(m.start(), html.unescape(_MARK.sub("", m[1]))) for m in _HTML_CODE.finditer(text)]
    rows = [(text.count("\n", 0, offset) + 1, " ".join(code.split())) for offset, code in found]
    return [(line, code) for line, code in rows if len(code) > 1]


def linked(page):
    """[(offset, address, target)] of the links and pictures that GitHub shows. The offsets are those of visible_text()."""
    text, scanned, _ = visible_text(page)
    prose = markdown_only(text, scanned)
    rows = [(found.start(), written(found[1])) for found, _, _ in bracketed(_INLINE, prose)]
    rest, bare = list(_INLINE.sub(blank, prose)), list(prose)
    for found, spot, _ in bracketed(_INLINE, prose):  # An address in the text of a link is no link of its own.
        bare[spot:found.end()] = re.sub(r"[^\n]", " ", prose[spot:found.end()])
    defined = definitions(prose, scanned, core.markdown_lines(page))
    for name, found in defined.items():
        rest[found.start():found.end()] = bare[found.start():found.end()] = blank(found)
        rows.append((found.start(), written(found["url"]), name))
    names = {label_name(label) for label in re.findall(r"(?<!\\)\[((?:[^\[\]\\]|\\.)+)\]", "".join(rest))}
    rows = [row[:2] for row in rows if len(row) < 3 or row[2] in names]  # A definition that nothing uses is no link.
    bare = _BY_NAME.sub(lambda m: blank(m) if label_name(m[2] or m[1]) in defined else m[0], _TAG.sub(blank, "".join(bare)))
    rows += [(found.start(), found[0].partition("][")[0].rstrip("?!.,:;*_~]|")) for found in _ADDRESS.finditer(bare)]
    for tag in _TAG.finditer(text):
        for name, *values in _ATTR.findall(tag[2]):
            value = html.unescape("".join(values))
            rows += [(tag.start(), url) for url in ([value] if name.lower() in ("href", "src") else srcset(value) if name.lower() == "srcset" else [])]
    out = []
    for offset, url in rows:
        url = html.unescape(url.strip("<>").strip()).replace("\\|", "|")
        out.append((offset, url, re.sub(r"^(?:\./)+", "", unquote(url)).rstrip("/")))
    return out


def lost_headings(before, now, names):
    """The entries of contents() for headings that the page had more often. The same one below the same heading is looked for first."""
    def key(value):
        return slug(value).strip("-") or value

    rows = [entry for entry in before if entry[0] == "heading"]
    kept = [(key(section), key(value)) for kind, _, section, value in now if kind == "heading"]
    for exact in (True, False):
        left, still = Counter(kept if exact else (name for _, name in kept)), []
        for entry in rows:
            wanted = (key(entry[2]), key(entry[3])) if exact else key(entry[3])
            if left[wanted]:
                left[wanted] -= 1
                if exact:
                    kept.remove(wanted)
            else:
                still.append(entry)
        rows = still
    return [entry for entry in rows if key(entry[3]) not in names]


def compare(report, since):
    """Fill in what the page said before and does not say now. Moving, folding and drawing are not losses."""
    try:
        before, now = old_page(report.path, since), read_page(report.path)
    except LookupError as exc:
        report.note = exc.args[0]
        return
    drawn = ""
    for file in report.drawings:  # Only what target() allowed.
        try:
            drawn += " " + re.sub(rf"{_COMMENT}|<style\b.*?</style>|<[^>]*>", " ", read(file), flags=re.S)
        except (OSError, ValueError):
            pass  # check_pictures() reports it.
    entries, now_shown = contents(now), shown_text(now)[0]
    letters = f" {' '.join(now_shown.split())} "
    apart = "\n".join(". " + _ITEM.sub("", row, count=1) if _ITEM.match(row) else row for row in now_shown.split("\n"))  # No text goes on in the next item.
    parts = [plain(apart), plain(drawn)] + [value for kind, _, _, value in entries if kind == "sentence"]  # Code may hide parts from plain().
    words = f" {only_words('. '.join(parts))} "
    figures = {f.replace(",", "") for f in _FIGURE.findall(f"{_ADDRESS.sub(' ', now_shown)} {drawn}")}
    sections, old_entries = {}, contents(before)
    lost = lost_headings(old_entries, entries, {name.strip("-") for name in own_names(visible_text(now)[0])})
    for kind, line, section, value in old_entries:
        if kind == "sentence":
            missing, total = sections.setdefault(section, ([], []))
            total.append(value)
            if not has_words(words, only_words(value)):
                missing.append(value)
        elif (kind, line, section, value) in lost:
            report.gone.append({"kind": "heading", "line": line, "text": value})
        elif kind == "code" and not has_whole(letters, value.removeprefix("$ ")):
            last = report.gone[-1] if report.gone else {}
            if last.get("kind") == "code" and last["line"] + last["lines"] == line:
                last["lines"] += 1
            else:
                report.gone.append({"kind": "code", "line": line, "lines": 1, "text": value})
    text, targets = visible_text(before)[0], {target for _, _, target in linked(now)}
    found = [("link", offset, url) for offset, url, target in linked(before) if target not in targets]
    addresses = _ADDRESS.sub(blank, _INLINE.sub(blank, text))
    found += [("number", m.start(), m[0]) for m in _FIGURE.finditer(addresses)
              if len(re.sub(r"\D", "", m[0])) > 1 and m[0].replace(",", "") not in figures]
    seen = set()
    for kind, offset, value in found:
        if value and (kind, value) not in seen:
            seen.add((kind, value))
            report.gone.append({"kind": kind, "line": text.count("\n", 0, offset) + 1, "text": value})
    # Code in the text, such as an option or a file name. It may also stand there without a mark of code, as in max\\_files or <kbd>Ctrl</kbd>+C.
    views = dict.fromkeys([now_shown, _ESCAPE.sub(r"\1", now_shown), html.unescape(_MARK.sub("", now_shown)), html.unescape(drawn)])
    everything = f" {' '.join(' '.join(views).split())} ".translate(_QUOTES)
    small = everything.lower()
    named = {entry["text"] for entry in report.gone}
    for line, code in inline_code(before):
        if code not in named and not has_code(everything, small, code.translate(_QUOTES)):
            named.add(code)
            report.gone.append({"kind": "code", "line": line, "lines": 1, "text": code})
    report.gone.sort(key=lambda entry: entry["line"])
    report.reworded = [{"section": name, "sentences": len(missing), "of": len(total), "texts": missing}
                       for name, (missing, total) in sections.items() if missing]


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("files", type=Path, nargs="+", help="Markdown files")
    parser.add_argument("--since", metavar="VERSION", help="List what the page lost since this commit, tag or copy, for example HEAD. Numbers of one digit are left out")
    parser.add_argument("--strict", action="store_true", help="Exit with 1 for warnings too")
    parser.add_argument("--json", action="store_true", help="Print a JSON report. With --since it also holds the sentences, table cells and list items that are reworded or gone")
    args = parser.parse_args()
    # PowerShell and cmd hand over docs/*.md as it is.
    reports = [check(path) for name in args.files for path in (sorted(name.parent.glob(name.name)) if "*" in name.name else []) or [name]]
    for report in reports:
        if args.since and not report.unreadable:
            compare(report, args.since)
    if args.json:
        print(json.dumps([{"file": str(r.path), "errors": r.errors, "warnings": r.warnings, "checked": r.counts, "not_checked": r.unread,
                           **({"gone": r.gone, "reworded": r.reworded, "note": r.note} if args.since else {})} for r in reports], ensure_ascii=False, indent=2))
    else:
        for report in reports:
            for kind, rows in (("error", report.errors), ("warning", report.warnings)):
                for row in rows:
                    print(f"{report.path}:{row['line']}: {kind}: {row['message']}")
            if report.note:
                print(f"{report.path}: {report.note}")
            if report.gone or report.reworded:
                print(f"{report.path}: in the version {args.since}, but not in this one (line numbers of the old page, --json also names the sentences):")
            for entry in report.gone:
                more = f" and {entry['lines'] - 1} more lines" if entry.get("lines", 1) > 1 else ""
                print(f"  line {entry['line']}: {entry['kind']}: {entry['text'][:100]}{more}")
            for entry in report.reworded:
                print(f"  reworded or gone: {entry['sentences']} of {entry['of']} sentences in {entry['section'] or 'the opening'!r}")
            unread = ", ".join(f"{count} {_UNREAD[name]}{'s' * (count > 1)}" for name, count in report.unread.items())
            print(f"{report.path}: {len(report.errors)} errors, {len(report.warnings)} warnings; checked "
                  + ", ".join(f"{count} {name}" for name, count in report.counts.items())
                  + (f"; {unread} not checked (look at {'them' if sum(report.unread.values()) > 1 else 'it'} on GitHub)" if unread else ""))
    return 1 if any(r.errors or (args.strict and r.warnings) for r in reports) else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Error: {exc}")
