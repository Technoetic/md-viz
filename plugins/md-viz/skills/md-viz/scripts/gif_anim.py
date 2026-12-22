"""Animate a step sequence as a GIF, with a still picture for readers who turned animation off.

Python 3.9 or later, standard library only. Use it only when the order of the steps is the message.
"""
import argparse
import json
from pathlib import Path
import struct
import sys
import zlib

sys.dont_write_bytecode = True  # Leave no cache files in the installed plugin.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mdviz_core as core  # noqa: E402
from mdviz_core import prepare_readme_slot  # noqa: E402
from svg_canvas import PAD, Canvas, check_keys, rows_of, whole  # noqa: E402

KEYS = "title tracks steps labels duration_ms loops width height"
OLD_PNG = b"PLTE\x0b\x0f\x1a\x13\x16\x21\x1e\x29\x3b"  # Still pictures of version 0.5 had no name in the file.
# Pixel letters of 5 by 9 for U+0020 to U+007E and U+2026, 12 hex digits each, row by row from the top left.
FONT = (
    "0000000000000421084010000a52800000000a57d5f52800047d1c5f100018c888898c000c9511593400042000000000022210820800"
    "08208422200000255d52000000213e42000000000006308800003e0000000000000630000108888840000e8ceb98b800046108423800"
    "0e8844447c001f110418b8000232a5f108001f878218b80006443d18b8001f08888420000e8c5d18b8000e8c5e113000006300c60000"
    "006300c611000222208208000007c1f000000820822220000e88444010000e8deb7838000e8c7f18c4001e8c7d18f8000e8c2108b800"
    "1e8c6318f8001f843d087c001f843d0840000e8c2f18b800118c7f18c4000e2108423800071084293000119531494400108421087c00"
    "11dd6b18c40011ce6b39c4000e8c6318b8001e8c7d0840000e8c635934001e8c7d4944000f841c10f8001f2108421000118c6318b800"
    "118c63151000118c6b5dc400118a88a8c400118a884210001f0888887c000e42108438001082082084000e1084213800045440000000"
    "0000000003e0082000000000000382f8bc001085b318f8000003a108b800010b6718bc000003a3f83800064a388420000003e318bc2e"
    "1085b318c400040308423800020184210a4c1084a98a48000c21084238000006ab58c4000005b318c4000003a318b8000007a318fa10"
    "0003e318bc210005b30840000003e0e0f80008471084980000046319b4000004631510000004635aa80000045445440000046318bc2e"
    "0007c4447c0002211042080004210842100008210442200000022a200000000000005400"
)


def pixel_width(text, scale):
    return max(0, 6 * len(text) - 1) * scale


def glyph(char):
    code = 95 if char == "\u2026" else ord(char) - 32
    return int(FONT[code * 12:code * 12 + 12], 16) if 0 <= code <= 95 else None


class Frame:
    """An indexed picture. A pixel holds the number of its color in the palette."""

    def __init__(self, width, height):
        self.width, self.height, self.data = width, height, bytearray(width * height)

    def rect(self, x0, y0, x1, y1, color):
        x0, x1 = (max(0, min(self.width, round(v))) for v in (x0, x1))
        y0, y1 = (max(0, min(self.height, round(v))) for v in (y0, y1))
        for y in range(y0, y1):
            self.data[y * self.width + x0:y * self.width + x1] = bytes([color]) * max(0, x1 - x0)

    def text(self, x, y, value, scale, color):
        for i, char in enumerate(value):
            bits = glyph(char)
            for spot in range(45):
                if bits >> (44 - spot) & 1:
                    left, top = x + (i * 6 + spot % 5) * scale, y + spot // 5 * scale
                    self.rect(left, top, left + scale, top + scale, color)

    def copy(self):
        twin = Frame(self.width, self.height)
        twin.data[:] = self.data
        return twin


def lzw_encode_gif(pixels, min_code_size=4):
    """Variable-width LZW codes, least significant bit first, as GIF89a asks for."""
    clear_code = 1 << min_code_size
    eoi_code = clear_code + 1
    next_code = eoi_code + 1
    code_size = min_code_size + 1
    max_code_for_size = 1 << code_size
    out = bytearray()
    bit_buf = bit_cnt = 0

    def emit(code):
        nonlocal bit_buf, bit_cnt
        bit_buf |= code << bit_cnt
        bit_cnt += code_size
        while bit_cnt >= 8:
            out.append(bit_buf & 0xFF)
            bit_buf >>= 8
            bit_cnt -= 8

    emit(clear_code)
    table = {}
    prefix = pixels[0]
    for k in pixels[1:]:
        key = (prefix << 8) | k
        found = table.get(key)
        if found is not None:
            prefix = found
            continue
        emit(prefix)
        if next_code < 4096:
            table[key] = next_code
            next_code += 1
            if next_code > max_code_for_size and code_size < 12:
                code_size += 1
                max_code_for_size = 1 << code_size
        else:
            emit(clear_code)
            table.clear()
            next_code = eoi_code + 1
            code_size = min_code_size + 1
            max_code_for_size = 1 << code_size
        prefix = k
    emit(prefix)
    emit(eoi_code)
    if bit_cnt > 0:
        out.append(bit_buf & 0xFF)
    return bytes(out)


def encode_gif89a(frames, palette, delays_cs, loops):
    """loops: how often the animation plays, 0 for without end."""
    width, height = frames[0].width, frames[0].height
    out = bytearray(b"GIF89a" + struct.pack("<HHBBB", width, height, 0xF3, 0, 0))  # 0xF3: 16 colors for all frames.
    out += b"".join(bytes(rgb) for rgb in palette) + b"\x21\xFE\x06md-viz\x00"
    if loops != 1:  # The number in the file counts the repetitions after the first pass.
        out += b"\x21\xFF\x0BNETSCAPE2.0\x03\x01" + struct.pack("<H", max(0, loops - 1)) + b"\x00"
    for frame, delay in zip(frames, delays_cs):
        out += struct.pack("<BBBBHBB", 0x21, 0xF9, 4, 0x04, delay, 0, 0)
        out += struct.pack("<BHHHHBB", 0x2C, 0, 0, width, height, 0, 4)
        codes = lzw_encode_gif(frame.data)
        for i in range(0, len(codes), 255):
            out += bytes([len(codes[i:i + 255])]) + codes[i:i + 255]
        out.append(0)
    return bytes(out + b"\x3B")


def encode_png(frame, palette):
    def chunk(tag, payload):
        checksum = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", checksum)

    header = struct.pack(">IIBBBBB", frame.width, frame.height, 8, 3, 0, 0, 0)
    rows = b"".join(b"\0" + bytes(frame.data[y * frame.width:(y + 1) * frame.width]) for y in range(frame.height))
    return b"".join([b"\x89PNG\r\n\x1a\n", chunk(b"IHDR", header),
                     chunk(b"PLTE", b"".join(bytes(rgb) for rgb in palette)), chunk(b"tEXt", b"Software\0md-viz"),
                     chunk(b"IDAT", zlib.compress(rows, 9)), chunk(b"IEND", b"")])


def drawable(canvas, text, room, scale):
    """The text in pixel letters, shortened to the room.

    Nothing for a script that the pixel letters do not have."""
    text = " ".join(core.clean_text(text).split())
    if any(glyph(char) is None for char in text):
        canvas.warn(f"The GIF has only the characters of an English keyboard, so {text!r} is not in the picture. "
                    "Write it in English, or use svg_chart.py --type timeline, which shows every script.")
        return ""
    if pixel_width(text, scale) > room:
        cut = text
        while cut and pixel_width(cut + "\u2026", scale) > room:
            cut = cut[:-1]
        canvas.warn(f"{text!r} is cut to {cut + chr(0x2026)!r}. Use a shorter text.")
        return cut.rstrip() + "\u2026"
    return text


def checked(spec):
    """The spec when all its keys are known. null means that a key is missing."""
    check_keys(spec, KEYS, "the GIF")
    tracks = rows_of(spec, "tracks", "the GIF")
    for i, track in enumerate(tracks):
        check_keys(track, "label color active", f"tracks[{i}]")
    spec, *tracks = ({key: value for key, value in row.items() if value is not None} for row in (spec, *tracks))
    return {**spec, "tracks": tracks}


def draw_frames(spec, theme):
    """Returns (frames, palette, canvas). The last frame has no play head and is also the still picture."""
    spec = checked(spec)
    tracks, names = spec["tracks"], spec.get("labels")
    steps = whole(spec.get("steps", len(names) if isinstance(names, list) else 16), "steps", 2, 32)
    if names is not None and (not isinstance(names, list) or len(names) != steps):
        raise ValueError(f"labels needs {steps} names, one for each step")
    for i, track in enumerate(tracks):
        active = track.get("active", [])
        if not isinstance(active, list) or any(type(s) is not int or not 0 <= s < steps for s in active):
            raise ValueError(f"tracks[{i}].active must list step numbers from 0 to {steps - 1}")
    canvas = Canvas("gif", {"width": spec.get("width", 640)}, theme)
    width, inner = canvas.width, canvas.inner
    colors = [canvas.color(t.get("color")) or canvas.accent for t in tracks]
    palette = [canvas.t[name] for name in ("bg", "grid", "rest", "text", "muted")] + sorted(set(colors))
    if len(palette) > 16:
        raise ValueError("The GIF shows at most 11 different track colors")
    title = drawable(canvas, spec["title"], inner, 3) if spec.get("title") else ""
    labels = [drawable(canvas, t.get("label", ""), inner * 0.4, 2) for t in tracks]
    side = max(pixel_width(label, 2) for label in labels)
    left = PAD + (side + 14 if side else 0)
    gap = 4 if steps <= 20 else 2
    cell = (width - PAD - left - gap * (steps - 1)) // steps
    if cell < 5:
        raise ValueError(f"{steps} steps are too narrow. Use shorter labels or fewer steps.")
    fit = names and max(pixel_width(str(name), 2) for name in names) <= cell
    heads = [drawable(canvas, name, cell, 2) for name in names] if fit else []
    if names and not heads:
        canvas.warn("The step labels are wider than the steps and are left out. Use shorter labels.")
    top = PAD + (36 if title else 0)
    grid = top + (26 if heads else 0) + 12
    row = 28
    if "height" in spec:
        room = whole(spec["height"], "height", 60, 1200) - grid - PAD - 10 * (len(tracks) - 1)
        row = room // len(tracks)
    if row < 18:
        raise ValueError(f"{len(tracks)} tracks do not fit into this height. Leave out 'height'.")
    base = Frame(width, grid + len(tracks) * (row + 10) - 10 + PAD)
    base.text(PAD, PAD, title, 3, 3)
    xs = [left + s * (cell + gap) for s in range(steps)]
    for x, head in zip(xs, heads):
        base.text(x + (cell - pixel_width(head, 2)) // 2, top, head, 2, 4)
    for t, track in enumerate(tracks):
        y = grid + t * (row + 10)
        base.text(PAD, y + (row - 14) // 2, labels[t], 2, 3)
        for s, x in enumerate(xs):
            base.rect(x, y, x + cell, y + row, palette.index(colors[t]) if s in track.get("active", []) else 1)
    frames = []
    for s, x in enumerate(xs):
        frame = base.copy()
        frame.rect(x, grid - 9, x + cell, grid - 4, 3)
        for t, track in enumerate(tracks):
            y = grid + t * (row + 10)
            frame.rect(x, y, x + cell, y + row, 3 if s in track.get("active", []) else 2)
            if s in track.get("active", []):
                frame.rect(x + 3, y + 3, x + cell - 3, y + row - 3, palette.index(colors[t]))
        frames.append(frame)
    rgb = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in palette]
    return frames + [base], rgb + [(0, 0, 0)] * (16 - len(rgb)), canvas


def draw_files(spec, out, theme="pair"):
    """Returns ({role: path}, {path: bytes}, canvas, size). Files of others with the same names are not replaced."""
    spec = checked(spec)
    delay = round(whole(spec.get("duration_ms", 240), "duration_ms", 40, 5000) / 10)
    loops = whole(spec.get("loops", 3), "loops", 0, 1000)
    paths, files = {}, {}
    for name in ("light", "dark") if theme == "pair" else (theme,):
        gif = out.with_name(f"{out.stem}-dark{out.suffix}") if name == "dark" and theme == "pair" else out
        frames, palette, canvas = draw_frames(spec, name)
        files[gif] = encode_gif89a(frames, palette, [delay] * (len(frames) - 1) + [max(delay, 120)], loops)
        files[gif.with_suffix(".png")] = encode_png(frames[-1], palette)
        role = "dark" if gif != out else "gif"
        paths[role], paths["still" if role == "gif" else "still_dark"] = gif, gif.with_suffix(".png")
    for path in files:
        if path != out and path.exists() and not any(mark in path.read_bytes()[:900] for mark in (b"md-viz", OLD_PNG)):
            raise ValueError(f"{path} exists and was not made by md-viz. Choose another --out.")
    return paths, files, canvas, (frames[0].width, frames[0].height, len(frames))


def default_alt(spec):
    """The title, and for each track the steps in which it is active."""
    names = [str(n) for n in spec["labels"]] if spec.get("labels") else None
    parts = []
    for number, track in enumerate(spec["tracks"], 1):
        active = [names[s] if names else str(s + 1) for s in sorted(set(track.get("active", [])))]
        parts.append(f"{track.get('label') or f'Track {number}'}: {', '.join(active) or '–'}")
    return ". ".join(filter(None, [str(spec.get("title") or ""), "; ".join(parts)]))


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--spec", type=Path, required=True, help="JSON file with the tracks and steps")
    parser.add_argument("--out", type=Path, required=True,
                        help="Output .gif. The still picture gets the same name with .png")
    parser.add_argument("--theme", choices=("pair", "light", "dark", "neon"), default="pair",
                        help="pair: a light and a dark animation (default). "
                             "neon: one in the dark colors of version 0.5")
    parser.add_argument("--readme", type=Path, help="README to put the picture into")
    parser.add_argument("--slot", help="Name of the place in the README: <!-- md-viz:start:NAME -->")
    parser.add_argument("--no-append", action="store_true",
                        help="Fail if the slot is missing instead of adding it at the end")
    parser.add_argument("--alt", default="",
                        help="Text for readers who cannot see the picture (default: title and steps)")
    parser.add_argument("--link", help="Address that opens when the picture is clicked")
    parser.add_argument("--json", action="store_true", help="Print a JSON report instead of the Markdown")
    args = parser.parse_args()
    if not args.readme and (args.slot is not None or args.no_append):
        parser.error("--slot and --no-append require --readme")
    core.check_output(args.out, ".gif")
    spec = checked(core.read_input(args.spec))
    paths, files, canvas, (width, height, count) = draw_files(spec, args.out, args.theme)
    if any(core.same_file(path, args.spec) for path in files):
        parser.error("The output cannot replace the input")
    write_readme = None
    if args.readme:
        write_readme = prepare_readme_slot(args.readme, args.slot, not args.no_append, tuple(files))
    folder = args.readme.parent if args.readme else Path.cwd()
    urls = {role: core.relative_url(path, folder) for role, path in paths.items()}
    snippet = core.picture_html(urls["gif"], args.alt or default_alt(spec), width, urls.get("dark"), urls["still"],
                                args.link, urls.get("still_dark"))
    for path in core.ignored_by_git(*files):
        canvas.warn(f"{path} is ignored by git, so the picture will be missing on GitHub.")
    action = core.publish(files, write_readme, snippet)
    full = {path: str(core.disk_path(path).resolve()) for path in files}
    report = {"gif_path": full[paths["gif"]], "png_path": full[paths["still"]], "files": list(full.values()),
              "width": width, "height": height, "frames": count, "gif_bytes": len(files[paths["gif"]]),
              "png_bytes": len(files[paths["still"]]), "warnings": canvas.warnings, "markdown": snippet}
    if args.readme:
        report.update(readme=str(core.disk_path(args.readme).resolve()), readme_action=action)
    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else snippet)
    for warning in canvas.warnings:
        print(f"Warning: {warning}", file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Error: {exc}")
