"""Draw README pictures as plain SVG from a JSON file, for the light and the dark theme of GitHub
and readable on a phone.

This file holds the picture types, their keys, the files and the command line. svg_canvas.py holds what the types share.
Python 3.9 or later, standard library only. The JSON keys of every type: references/pictures.md.
"""
import argparse
import json
import math
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True  # Leave no cache files in the installed plugin.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mdviz_core as core  # noqa: E402
from mdviz_core import (COLOR_NAMES, SMALL, WIDTH, exact, number_text, prepare_readme_slot, px,  # noqa: E402
                        text_width, verify_github_safe_svg)
from svg_canvas import (LABEL, PAD, TITLE, Canvas, arrow_routes, check_keys, distance, finite,  # noqa: E402
                        in_json, ink_on, luminance, markdown_table, middle, mix, move_apart,
                        path_data, rows_of, said, spread_labels, texts, ticks_for, unit_text, whole,
                        written_key)
from svg_drawing import Drawing  # noqa: E402

COMMON_KEYS = "title show_title subtitle note accent width height"
KEYS = {  # type: (its own keys, {list: keys of one entry})
    "flow": ("steps", {"steps": "label note value detail code highlight table"}),
    "layers": ("layers arrows", {"layers": "title boxes highlight outside"}),
    "bar": ("items unit orientation max highlight series panels", {"items": "label value values text color"}),
    "line": ("labels x series unit area min max", {"series": "label name values color"}),
    "kpi": ("items columns card_width", {"items": "label value delta note color"}),
    "timeline": ("tracks steps labels", {"tracks": "label active color"}),
    "heatmap": ("rows columns matrix vmin vmax unit cell_width", {}),
    "waterfall": ("items unit", {"items": "label value type color"}),
    "sankey": ("links unit", {"links": "source target value color"}),
    "donut": ("items unit center_label", {"items": "label value color"}),
    "radar": ("axes series max unit", {"series": "label name values color"}),
    "hero": ("kicker tagline pills accent2 accent3", {}),
}
BOX_KEYS = "label note id to span highlight outside code"
PANEL_KEYS = "title subtitle items unit max highlight series"
CHART_TYPES = tuple(KEYS)


def check_spec(kind, spec):
    if kind not in KEYS:
        raise ValueError(f"Unsupported picture type {kind!r}. Choose from {', '.join(CHART_TYPES)}")
    keys, inner = KEYS[kind]
    allowed = f"{keys} {COMMON_KEYS}" + ("" if kind == "hero" else " row_name")  # A hero has no table.
    check_keys(spec, allowed, kind, "series highlight" if kind == "bar" else "")
    for key, allowed in inner.items():
        for i, row in enumerate(spec.get(key) if isinstance(spec.get(key), list) else []):
            check_keys(row, allowed, f"{key}[{i}]")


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
            lines, top = c.fit(values[i], right, size, bold), y - (2 if bold else 0)
            yb = c.block(c.width - PAD, top, lines, size, 28 if bold else 26, bold=bold, anchor="end")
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
                raise ValueError(f"table[{i}][{k}] must be a text, a number or null, not {in_json(cell)}")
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
            targets = None if box.get("to") is None else texts(box["to"])
            label = c.fit(box["label"], wide - 20, LABEL, True, bool(box.get("code")), lines=3)
            notes = texts(box.get("note"), number_text)
            lines = [line for note in notes for line in c.fit(note, wide - 20, SMALL, lines=3)]
            row.append({"key": key, "x0": x, "x1": x + wide, "to": targets, "box": box, "label": label, "notes": lines})
            wanted += [(key, target, n + 1) for target in targets or []]
            c.rows.append([str(box["label"]), " ".join(notes), ", ".join(f"\u2192 {t}" for t in targets or [])])
            x += wide + gap
        if above:
            routes = arrow_routes(c, above, row, framed) if spec.get("arrows") is not False else []
            start, y = y + 3, y + 34 + 14 * max([level for _, level, _ in routes if level] or [0])
            for x0, level, x1 in routes:
                turn = start + 9 + 14 * (level or 0)
                bend = [] if level is None else [(x0, turn), (x1, turn)]
                c.arrow([(x0, start), *bend, (x1, y - 4)])
        tall = max(22 + 26 * len(b["label"]) + 24 * len(b["notes"]) for b in row)
        if framed:
            head = c.fit(layer["title"], c.inner - 28, LABEL, True) if said(layer, "title") else []
            top, y = y, y + 14 + 27 * len(head)
            fill, edge = ("tint", c.accent) if layer.get("highlight") else ("bg", "border")
            c.rect(PAD, top, c.inner, y - top + tall + 14, fill, edge, 12, bool(layer.get("outside")))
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
    names = [", ".join(str(box["label"]) for box in layer["boxes"]) for layer in layers]
    c.short = " \u2192 ".join(f"{layer['title']}: {inside}" if said(layer, "title") else inside
                             for layer, inside in zip(layers, names))
    return y + 8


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
                   "Vertical bars show one value for each label, so the bars of several series are horizontal. "
                   "Leave 'orientation' out.")
        return horizontal_bars(c, panels[0], y, bar_rooms(c, panels))
    if "items" in spec:
        raise ValueError("Give a bar chart either 'items' or 'panels', not both")
    lost = [key for key in ("unit", "max", "highlight", "series") if key in spec]
    if lost:
        raise ValueError(f"With 'panels', put {lost[0]!r} into each panel")
    if spec.get("orientation", "horizontal") != "horizontal":
        raise ValueError("The bars of 'panels' are always horizontal")
    y, given = c.header(), []
    for i, panel in enumerate(rows_of(spec, "panels", "bar", "items")):
        check_keys(panel, PANEL_KEYS, f"panels[{i}]", "series highlight")
        for j, item in enumerate(panel["items"] if isinstance(panel["items"], list) else []):
            check_keys(item, KEYS["bar"][1]["items"], f"panels[{i}].items[{j}]")
        given += [(None, item.get("color")) for item in rows_of(panel, "items", "bar", "label")]
    panels = [read_bars(c, panel, given) for panel in spec["panels"]]
    hints = [(said(panel, "title"), said(panel, "subtitle").rstrip("."))
             for panel in spec["panels"] if said(panel, "subtitle")]
    c.about = ". ".join(": ".join(filter(None, hint)) for hint in hints)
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
    """Check one panel. given holds the colors in all panels.

    Returns its labels, series names, rows of (number, text, color) and scale.
    """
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
    misplaced = [("values", "Use 'value'")]
    if several:
        misplaced = [("color", "Mark a whole series with 'highlight'"), ("value", "Use 'values'")]
    table = []
    for i, it in enumerate(items):
        for key, hint in misplaced:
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
    span = finite(high - low, "axis range") or 1.0
    return {"labels": labels, "names": names, "table": table, "low": low, "span": span,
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
                c.text(at - 8 if number < 0 else at + 8, y + 19, shown, LABEL, True,
                       anchor="end" if number < 0 else "start")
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
    if not all(complete for _, complete in wrapped):
        return None
    if any(text_width(row[0][1], LABEL, True) > step - 6 for row in table):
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
            at = end + 20 if number < 0 else (top if bars["limited"] else end) - 8
            c.text(x, at, shown, LABEL, True, anchor="middle")
        c.block(x, top + height + (28 if low < 0 else 8), label, SMALL, 22, fill="muted", anchor="middle")
    c.line(PAD, zero, c.width - PAD, zero, "rest", 1.5)
    return top + height + (28 if low < 0 else 8) + 22 * max(len(lines) for lines, _ in wrapped) + 6


def read_series(spec, count, kind):
    """(name, numbers, row) of each series. The row has the name as 'label', also when the writer called it 'name'.

    In a line, None is a value that was not measured.
    """
    out = []
    for i, row in enumerate(rows_of(spec, "series", kind, "values")):
        values = row["values"]
        if not isinstance(values, list) or len(values) != count:
            raise ValueError(f"series[{i}].values needs {count} numbers, one for each label")
        numbers = [None if v is None and kind == "line" else finite(v, f"series[{i}].values[{k}]")
                   for k, v in enumerate(values)]
        if all(v is None for v in numbers):
            raise ValueError(f"series[{i}].values needs at least one number")
        name = row.get(written_key(row, "name", f"series[{i}]"))
        out.append((f"Series {i + 1}" if name is None else str(name), numbers, {**row, "label": name}))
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


def line_scale(c, spec, values):
    """The ends of the axis of a line chart and the numbers beside it."""
    low = finite(spec["min"], "min") if spec.get("min") is not None else min(0.0, min(values))
    high = finite(spec["max"], "max") if spec.get("max") is not None else max(max(values), 0.0 if low < 0 else low)
    if low > min(values) or high < max(values):
        raise ValueError("min and max must include all values")
    if high == low:
        high = low + (abs(low) or 1.0)
    change = finite(max(values) - min(values), "range") / finite(high - low, "axis range")
    if spec.get("min") is None and 0 < change < 0.15:
        c.warn(f"The line uses only {change:.0%} of the height. Set 'min' near {number_text(min(values))} "
               "to show the change, and say in the subtitle that the axis does not start at zero.")
    ticks = ticks_for(low, high)
    if spec.get("min") is None:
        low = min(low, ticks[0])
    if spec.get("max") is None:
        high = max(high, ticks[-1])
    return low, high, [t for t in ticks if low <= t <= high]


def draw_line(c, spec):
    key = written_key(spec, "x", "line")
    labels = [str(v) for v in rows_of(spec, key, "line")]
    if len(labels) < 2:
        raise ValueError(f"line needs at least two entries in {key!r}")
    series = read_series(spec, len(labels), "line")
    unit = spec.get("unit", "")
    low, high, ticks = line_scale(c, spec, [v for _, row, _ in series for v in row if v is not None])
    y, colors = c.header(), c.palette([row for _, _, row in series])
    if len(series) > 1 or (series[0][2]["label"] is not None and not said(spec, "subtitle")):
        y = c.legend(y, list(zip(colors, (name for name, _, _ in series))))
    else:
        c.about = said(series[0][2], "label")
    sign = str(unit) if str(unit) in ("%", "°") else ""
    whole_ticks = [number_text(int(t) if float(t).is_integer() else t) + sign for t in ticks]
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
        lost = ", ".join(repr(name) for name, _, _ in series[room:])
        c.warn(f"The right edge has no room for the last value of {lost}. "
               "Show fewer series, or add --table to give the values as text.")
    order = sorted(range(min(room, len(series))), key=lambda i: at(series[i][1][ends[i]]))
    spots = dict(zip(order, move_apart([at(series[i][1][ends[i]]) + 7 for i in order], 21, top + 11, top + height + 7)))
    for i, (color, (_, row, _)) in enumerate(zip(colors, series)):
        for part in parts[i]:  # A single point between two gaps has no line, only its dot.
            points = " ".join(f"{px(xs[k])},{px(at(row[k]))}" for k in part)
            if len(part) > 1 and len(series) == 1 and spec.get("area") is not False:
                base = px(at(max(low, min(high, 0.0))))
                area = f"{points} {px(xs[part[-1]])},{base} {px(xs[part[0]])},{base}"
                c.add(f'<polygon points="{area}" fill="{color}" fill-opacity="0.1"/>')
            if len(part) > 1:
                c.add(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.5" '
                      'stroke-linejoin="round" stroke-linecap="round"/>')
            for k in part:
                if len(row) <= 20 or k == ends[i] or len(part) == 1:
                    c.dot(xs[k], at(row[k]), color)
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
                   and all(text_width(w, SMALL) <= room for w in f"{it['label']} {note}".split())
                   for it, (delta, note) in zip(items, more))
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
            beside = (delta and len(value) == 1
                      and text_width(value[0], value_size, True) + text_width(delta[0], SMALL) + 28 <= room)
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
    count = len(spec["labels"]) if isinstance(spec.get("labels"), list) else 16
    steps = whole(spec.get("steps", count), "steps", 2, 60)
    names = [str(i + 1) for i in range(steps)]
    if spec.get("labels") is not None:
        names = [str(v) for v in rows_of(spec, "labels", "timeline")]
    if len(names) != steps:
        raise ValueError(f"labels needs {steps} names, one for each step")
    for i, track in enumerate(tracks):
        if not isinstance(track["active"], list) or any(
                type(s) is not int or not 0 <= s < steps for s in track["active"]):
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
    numbers = [[None if v is None else finite(v, f"matrix[{i}][{k}]") for k, v in enumerate(r)]
               for i, r in enumerate(matrix)]
    given = sorted((v for r in matrix for v in r if v is not None), key=float)
    if not given:
        raise ValueError("matrix needs at least one number")
    ends = [spec[key] if spec.get(key) is not None else value
            for key, value in (("vmin", given[0]), ("vmax", given[-1]))]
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


def sum_slack(numbers):
    """How far a sum may be from its parts, because the parts are rounded."""
    decimals = max(0, *(-n.normalize().as_tuple().exponent for n in numbers))
    slack = exact(0.5) * len(numbers) / 10 ** decimals if decimals else 0
    # Nobody writes so many digits: they were calculated.
    if any(len(n.as_tuple().digits) >= 15 and n.as_tuple().exponent for n in numbers):
        slack = max(slack, max(map(abs, numbers)) * exact(1e-9))
    return slack


def read_changes(c, items, unit):
    """(label, start, end, own color or None, text, "total" or "change") of each bar. A total has to be the sum."""
    numbers = [exact(it["value"]) for i, it in enumerate(items) if finite(it["value"], f"items[{i}].value") is not None]
    slack = sum_slack(numbers)
    running, true, bars = exact(0), exact(0), []  # true: the sum without the rounding of the totals in between.
    for i, (it, value) in enumerate(zip(items, numbers)):
        kind = it.get("type")
        # A total may be rounded to the digits that it shows, but not so much that its bar has a wrong length.
        decimals = max(0, -value.normalize().as_tuple().exponent)
        near = max(slack, min(exact(0.5) / 10 ** decimals, max(map(abs, numbers)) / 20))
        right = min(abs(value - running), abs(value - true)) <= near
        if kind not in (None, "total", "change"):
            raise ValueError(f"items[{i}].type is {kind!r}. "
                             "Use \"total\" for a sum and \"change\" (or nothing) for a step.")
        if kind is None and i == len(items) - 1:  # The last one may be a sum or one more step.
            if abs(value - running) > slack:
                last, total = number_text(it["value"]), number_text(running)
                before = f"changes add up to {total}" if i > 1 else f"item before it is {total}"
                correct = "" if right else "correct a number and "
                raise ValueError(f"The last item is {last}, but the {before}. "
                                 "Add \"type\": \"change\" if it is another step. "
                                 f"If it is the total, {correct}add \"type\": \"total\"."
                                 + ("" if i > 1 else " To compare two values, use the type bar."))
            kind = "total"
            c.warn(f"{it['label']!r} is drawn as the total, because it equals the sum. "
                   "Add \"type\": \"total\" to say so, or \"change\" for a step.")
        kind = kind or ("change" if i else "total")
        if kind == "total" and i and not right:
            raise ValueError(f"The total {it['label']!r} is {number_text(it['value'])}, "
                             f"but the items before it add up to {number_text(running)}")
        start = 0.0 if kind == "total" else float(running)
        true = true + value if kind == "change" or not i else true
        running = value if kind == "total" else running + value
        color = c.color(it.get("color")) or (c.t["rest"] if kind == "total" else None)
        shown = unit_text(it["value"], unit, kind == "change")
        bars.append((str(it["label"]), start, finite(running, "running total"), color, shown, kind))
    return bars


def draw_waterfall(c, spec):
    items = rows_of(spec, "items", "waterfall", "label", "value")
    if len(items) < 2:
        raise ValueError("waterfall needs at least two items")
    bars = read_changes(c, items, spec.get("unit", ""))
    # A loss may look like a bad item, but not like one that is orange by chance.
    roles = (None, "accent", "rest", "good", "warn", "bad")
    given = [(None, it["color"]) for it in items if it.get("color") not in roles]
    plain = {end >= start for _, start, end, color, *_ in bars if color is None}  # Only these need a color.
    gain, loss = c.palette([{} if True in plain else {"color": "accent"}, {}], given)
    bars = [(label, start, end, color or (gain if end >= start else loss), *more)
            for label, start, end, color, *more in bars]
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
    rooms = []
    for side in (sources, targets):
        words = [word for name, value in side.items() for word in (name, unit_text(value, unit))]
        rooms.append(min(c.inner * 0.34, 14 + max(text_width(word, LABEL) for word in words)))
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
        raise ValueError(f"sankey shows at most {len(COLOR_NAMES)} sources. "
                         "Combine the small ones in one 'Other' entry.")
    given = [(order.index(str(link["source"])), link.get("color")) for link in links]
    colors = dict(zip(order, c.palette([{} for _ in order], given)))
    for link, value in zip(links, values):
        a, b = columns[0][0][str(link["source"])], columns[1][0][str(link["target"])]
        tall = value * scale
        start, ya, yb = x0 + 14, a["next"], b["next"]
        middle = (start + x1) / 2
        a["next"] += tall
        b["next"] += tall
        color = c.color(link.get("color")) or colors[str(link["source"])]
        d = path_data("M", start, ya, "C", middle, ya, middle, yb, x1, yb,
                      "V", yb + tall, "C", middle, yb + tall, middle, ya + tall, start, ya + tall, "Z")
        c.add(f'<path data-value="{px(tall)}" d="{d}" fill="{color}" fill-opacity="0.35"/>')
    for (boxes, _), x, anchor in ((columns[0], x0, "end"), (columns[1], x1, "start")):
        for name, box in boxes.items():
            color = colors[name] if anchor == "end" else c.t["rest"]
            place = f'x="{px(x)}" y="{px(box["y"])}" width="14" height="{px(box["h"])}"'
            c.add(f'<rect data-value="{px(box["h"])}" {place} fill="{color}"/>')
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
        shown = unit_text(it["value"], unit)
        if not (unit == "%" and abs(total - 100) < 0.05):
            shown += f" · {value / total:.1%}"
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
            c.add(f'<circle cx="{px(cx)}" cy="{px(cy)}" r="{(outer + inner) / 2}" fill="none" '
                  f'stroke="{color}" stroke-width="{outer - inner}"/>')
        elif share > 0:
            end = angle + share * 2 * math.pi
            a, b = angle, end - min(0.02, (end - angle) * 0.2)
            corners = ((outer, a), (outer, b), (inner, b), (inner, a))
            points = [(cx + r * math.cos(t), cy + r * math.sin(t)) for r, t in corners]
            large = 1 if b - a > math.pi else 0
            d = path_data("M", *points[0], "A", outer, outer, 0, large, 1, *points[1],
                          "L", *points[2], "A", inner, inner, 0, large, 0, *points[3], "Z")
            c.add(f'<path data-share="{share:.6f}" d="{d}" fill="{color}"/>')
            angle = end
    number = sum(exact(it["value"]) for it in items)
    decimals = [max(0, -exact(it["value"]).normalize().as_tuple().exponent) for it in items]
    rounding = sum(exact(0.5) / 10 ** count for count in decimals)
    if unit == "%" and abs(number - 100) > rounding:  # 33, 33 and 33 are only rounded.
        c.warn(f"The values are percentages, but their sum is {number_text(number)}% and not 100%. "
               "Correct them, or show them with the type bar.")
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
    largest = max((v for _, _, row in series for v in row["values"]), key=float)
    top = spec["max"] if spec.get("max") is not None else largest
    limit = finite(top, "max")
    if limit <= 0 or min(values) < 0 or max(values) > limit:
        raise ValueError("radar values must lie between zero and a positive max")
    unit = spec.get("unit", "")
    y, colors = c.header(), c.palette([row for _, _, row in series])
    if len(series) > 1 or series[0][2]["label"] is not None:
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
        points = [(cx + radius * v / limit * cos, cy + radius * v / limit * sin)
                  for v, (cos, sin, *_) in zip(row, spots)]
        corners = " ".join(f"{px(a)},{px(b)}" for a, b in points)
        c.add(f'<polygon points="{corners}" fill="{color}" fill-opacity="0.14" stroke="{color}" stroke-width="2.5"/>')
        for a, b in points:
            c.dot(a, b, color)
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
        edge = c.color(spec.get(f"accent{i + 1}")) if i in (1, 2) else None
        c.rect(at, y, wide, 32, "panel", edge or "border", 16, line=1)
        c.text(at + wide / 2, y + 22, pill, SMALL, anchor="middle")
        at += wide + 10
    c.head, c.rows = ["", ""], [[line, ""] for line in lines + pills if line]
    return y + (40 if pills else 6)


DRAWERS = {
    "flow": draw_flow, "layers": draw_layers, "bar": draw_bar, "line": draw_line, "kpi": draw_kpi,
    "timeline": draw_timeline, "heatmap": draw_heatmap, "waterfall": draw_waterfall, "sankey": draw_sankey,
    "donut": draw_donut, "radar": draw_radar, "hero": draw_hero}


# --- Output ------------------------------------------------------------------------------------------------------
def render(kind, spec, theme="light"):
    """Returns (svg text, width, height, canvas)."""
    check_spec(kind, spec)
    canvas = Canvas(kind, spec, theme)
    svg, width, height = canvas.finish(DRAWERS[kind](canvas, spec))
    verify_github_safe_svg(svg)
    return svg, width, height, canvas


# --- Files and command line --------------------------------------------------------------------------------------
def full_path(path):
    return str(core.disk_path(path).resolve())


def dark_path(out):
    return out.with_name(f"{out.stem}-dark{out.suffix}")


def draw_files(kind, spec, out, theme="pair"):
    """Returns ({path: bytes}, canvas, height). A pair has the same shapes in two sets of colors."""
    first = "light" if theme == "pair" else theme
    if kind == "svg":
        canvas = Drawing(spec)
        svg, dark = canvas.render(first), canvas.render("dark") if theme == "pair" else ""
        height = canvas.height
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


def generate_chart(kind, spec, out_path, theme="pair"):
    out = Path(out_path)
    core.check_output(out, ".svg")
    files, canvas, height = draw_files(kind, spec, out, theme)
    core.publish(files)
    return {"type": kind, "out": full_path(out), "files": [full_path(p) for p in files], "width": canvas.width,
            "height": height, "bytes": sum(map(len, files.values())), "github_img_safe": True,
            "warnings": canvas.warnings}


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.partition("\n\n")[0])
    parser.add_argument("--type", required=True, choices=(*CHART_TYPES, "svg"),
                        help="svg: your own drawing in the light colors")
    parser.add_argument("--spec", type=Path, required=True,
                        help="JSON file with the content, or the .svg file for --type svg")
    parser.add_argument("--out", type=Path, required=True,
                        help="Output .svg. The dark picture gets the name <out>-dark.svg")
    parser.add_argument("--theme", choices=("pair", "light", "dark", "neon"), default="pair",
                        help="pair: a light and a dark picture (default). "
                             "neon: one picture in the dark colors of version 0.5")
    parser.add_argument("--readme", type=Path, help="README to put the picture into")
    parser.add_argument("--slot", help="Name of the place in the README: <!-- md-viz:start:NAME -->")
    parser.add_argument("--no-append", action="store_true",
                        help="Fail if the slot is missing instead of adding it at the end")
    parser.add_argument("--alt", default="",
                        help="Text for readers who cannot see the picture (default: title, subtitle and numbers)")
    parser.add_argument("--link", help="Address that opens when the picture is clicked")
    parser.add_argument("--table", nargs="?", const="Values", metavar="SUMMARY",
                        help="Add the numbers as a folded table")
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
    spec = core.read_input(args.spec, as_json=args.type != "svg")
    files, canvas, height = draw_files(args.type, spec, args.out, args.theme)
    write_readme = None
    if args.readme:
        write_readme = prepare_readme_slot(args.readme, args.slot, not args.no_append, tuple(files))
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
        report = {"type": args.type, "files": [full_path(p) for p in files], "width": canvas.width, "height": height,
                  "github_img_safe": True, "warnings": canvas.warnings, "markdown": snippet}
        if args.readme:
            report.update(readme=full_path(args.readme), readme_action=action)
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(snippet)
    for warning in canvas.warnings:
        print(f"Warning: {warning}", file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Error: {exc}")
