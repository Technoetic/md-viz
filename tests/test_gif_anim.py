"""gif_anim.py: the files are decoded here, so the tests look at the same pixels as a reader."""
import contextlib
from html.parser import HTMLParser
import io
import json
import os
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zlib


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugins/md-viz/skills/md-viz/scripts"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPTS))
import gif_anim  # noqa: E402

# Small pictures, because the pixels are packed and unpacked in Python.
SPEC = {
    "title": "Cache miss", "width": 320, "duration_ms": 500, "labels": ["1", "2", "3", "4"],
    "tracks": [{"label": "Web", "active": [0, 3]}, {"label": "Cache", "active": [1], "color": "orange"}],
}
# The first bytes of a still picture of version 0.5.0: signature, IHDR of 640 by 200 and the start of its palette.
PNG_050 = bytes.fromhex("89504e470d0a1a0a0000000d49484452" "00000280000000c80403000000") + b"\0\0\0\0" + \
    bytes.fromhex("00000030") + b"PLTE" + bytes.fromhex("0b0f1a1316211e293b27304a475569f8fafc")
PNG_OTHER = bytes.fromhex("89504e470d0a1a0a0000000d49484452" "00000280000000c80403000000") + b"\0\0\0\0" + \
    bytes.fromhex("00000030") + b"PLTE" + bytes.fromhex("ffffff0000001e293b27304a475569f8fafc")


# --- Decoders ----------------------------------------------------------------------------------------------------
def unpack_lzw(data, size, count):
    clear, end = 1 << size, (1 << size) + 1
    table, width, last = [bytes([i]) for i in range(clear)] + [b"", b""], size + 1, None
    out, bits, held = bytearray(), 0, 0
    for byte in data:
        bits |= byte << held
        held += 8
        while held >= width:
            code = bits & (1 << width) - 1
            bits >>= width
            held -= width
            if code == clear:
                del table[end + 1:]
                width, last = size + 1, None
                continue
            if code == end:
                assert len(out) == count, f"{len(out)} pixels instead of {count}"
                return bytes(out)
            entry = table[code] if code < len(table) else last + last[:1]
            out += entry
            if last is not None and len(table) < 4096:
                table.append(last + entry[:1])
            if len(table) == 1 << width and width < 12:
                width += 1
            last = entry
    raise AssertionError("The picture data has no end code")


class Gif:
    def __init__(self, data):
        assert data[:6] == b"GIF89a"
        self.width, self.height, flags = struct.unpack("<HHB", data[6:11])
        assert flags & 0x80, "no palette for all frames"
        entries = 2 << (flags & 7)
        self.palette = [tuple(data[13 + 3 * i:16 + 3 * i]) for i in range(entries)]
        self.loops, self.delays, self.frames = None, [], []
        at = 13 + 3 * entries

        def blocks(at):
            parts = []
            while data[at]:
                parts.append(data[at + 1:at + 1 + data[at]])
                at += 1 + data[at]
            return b"".join(parts), at + 1

        while data[at] != 0x3B:
            if data[at] == 0x21:
                kind = data[at + 1]
                body, at = blocks(at + 2)
                if kind == 0xF9:
                    self.delays.append(struct.unpack("<H", body[1:3])[0])
                elif kind == 0xFF and body.startswith(b"NETSCAPE2.0\x01"):
                    self.loops = struct.unpack("<H", body[12:14])[0]
            else:
                assert data[at] == 0x2C
                x, y, width, height, flags = struct.unpack("<HHHHB", data[at + 1:at + 10])
                assert (x, y, width, height, flags) == (0, 0, self.width, self.height, 0)
                size = data[at + 10]
                body, at = blocks(at + 11)
                self.frames.append(unpack_lzw(body, size, width * height))
        assert at == len(data) - 1, "bytes after the end"

    def colors(self, frame):
        return [self.palette[p] for p in self.frames[frame]]


class Png:
    def __init__(self, data):
        assert data[:8] == b"\x89PNG\r\n\x1a\n"
        chunks, at = {}, 8
        while at < len(data):
            length, tag = struct.unpack(">I4s", data[at:at + 8])
            body = data[at + 8:at + 8 + length]
            assert struct.unpack(">I", data[at + 8 + length:at + 12 + length])[0] == zlib.crc32(tag + body), tag
            chunks[tag] = body
            at += 12 + length
        self.width, self.height, *kind = struct.unpack(">IIBBBBB", chunks[b"IHDR"])
        assert kind == [8, 3, 0, 0, 0]
        self.palette = [tuple(chunks[b"PLTE"][i:i + 3]) for i in range(0, len(chunks[b"PLTE"]), 3)]
        rows = zlib.decompress(chunks[b"IDAT"])
        assert len(rows) == (self.width + 1) * self.height
        self.pixels = b""
        for y in range(self.height):
            row = rows[y * (self.width + 1):(y + 1) * (self.width + 1)]
            assert row[0] == 0
            self.pixels += row[1:]

    def colors(self):
        return [self.palette[p] for p in self.pixels]


def rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def tags(markdown):
    """[(name, attributes)] of the start tags."""
    found = []
    parser = HTMLParser()
    parser.handle_starttag = lambda tag, attributes: found.append((tag, dict(attributes)))
    parser.feed(markdown)
    return found


def alt_text(markdown):
    return next(attributes["alt"] for tag, attributes in tags(markdown) if tag == "img")


def find_text(picture, frame, text, scale, color):
    """All places (x, y) where the text stands in this color, with nothing else in its letters."""
    width = (6 * len(text) - 1) * scale
    rows = []
    for line in range(9):
        row = b""
        for char in text:
            bits = gif_anim.glyph(char) >> 5 * (8 - line) & 31
            row += b"".join((b"\1" if bits >> 4 - i & 1 else b"\0") * scale for i in range(5)) + b"\0" * scale
        rows += [row[:width]] * scale
    ink = bytes(1 if p == picture.palette.index(color) else 0 for p in picture.frames[frame])
    lines = [ink[y * picture.width:(y + 1) * picture.width] for y in range(picture.height)]
    found, first = [], next(i for i, row in enumerate(rows) if any(row))
    for y in range(picture.height - len(rows) + 1):
        x = lines[y + first].find(rows[first])
        while x >= 0:
            if all(lines[y + i][x:x + width] == row for i, row in enumerate(rows)):
                found.append((x, y))
            x = lines[y + first].find(rows[first], x + 1)
    return found


class GifCase(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.tmp = Path(self.temporary.name).resolve()

    def run_main(self, spec, *args, out="steps.gif"):
        """(exit code, standard output, standard error). Runs in the temporary folder."""
        path = self.tmp / "spec.json"
        path.write_text(spec if isinstance(spec, str) else json.dumps(spec), encoding="utf-8")
        stdout, stderr, code, before = io.StringIO(), io.StringIO(), 0, os.getcwd()
        with mock.patch.object(sys, "argv", ["gif_anim.py", "--spec", str(path), "--out", str(out), *map(str, args)]), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                os.chdir(str(self.tmp))
                gif_anim.main()
            except SystemExit as exc:
                code = exc.code
            except (OSError, ValueError) as exc:  # As the last lines of the script do.
                code = 1
                stderr.write(f"Error: {exc}")
            except Exception as exc:  # The user would see a traceback.
                code = f"traceback: {exc!r}"
            finally:
                os.chdir(before)
        return code, stdout.getvalue(), stderr.getvalue()

    def draw(self, spec, theme="light", warning=""):
        """The decoded animation of a spec."""
        code, out, err = self.run_main(spec, "--theme", theme)
        self.assertEqual(code, 0, err)
        if warning:
            self.assertIn(warning, err)
        else:
            self.assertEqual(err, "")
        return Gif((self.tmp / "steps.gif").read_bytes())

    def files(self):
        return sorted(p.name for p in self.tmp.iterdir() if p.name != "spec.json")

    def refused(self, spec, message, *args, code=1, **options):
        before = {name: (self.tmp / name).read_bytes() for name in self.files()}
        result, out, err = self.run_main(spec, *args, **options)
        self.assertEqual((result, out), (code, ""), err)
        self.assertIn(message, err)
        self.assertEqual(self.files(), sorted(before))
        self.assertTrue({name: (self.tmp / name).read_bytes() for name in self.files()} == before, "A file was changed")


class Pixels(GifCase):
    def test_pair_shows_title_labels_and_steps_in_every_frame(self):
        code, out, err = self.run_main(SPEC)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(self.files(), ["steps-dark.gif", "steps-dark.png", "steps.gif", "steps.png"])
        pictures = {}
        for theme, name in (("light", "steps"), ("dark", "steps-dark")):
            colors = gif_anim.Canvas("gif", {"width": 320}, theme).t
            text, accent, orange = rgb(colors["text"]), rgb(colors["accent"]), rgb(colors["series"][1])
            gif = pictures[theme] = Gif((self.tmp / f"{name}.gif").read_bytes())
            png = Png((self.tmp / f"{name}.png").read_bytes())
            self.assertEqual(gif.width, 320)
            self.assertEqual(len(gif.frames), 5)
            self.assertEqual((png.width, png.height), (gif.width, gif.height))
            self.assertTrue(png.colors() == gif.colors(4), "The still picture is not the last frame")  # No diff of 60,000 pixels.
            self.assertEqual(gif.palette[gif.frames[0][0]], rgb(colors["bg"]))
            for frame in range(5):
                with self.subTest(theme=theme, frame=frame):
                    title, web, cache = (find_text(gif, frame, t, s, text) for t, s in (("Cache miss", 3), ("Web", 2), ("Cache", 2)))
                    self.assertEqual([len(title), len(web), len(cache)], [1, 1, 1])
                    self.assertLess(title[0][1] + 27, web[0][1])
                    self.assertLess(web[0][1] + 18, cache[0][1])
                    heads = [find_text(gif, frame, str(n), 2, rgb(colors["muted"])) for n in range(1, 5)]
                    self.assertEqual([len(h) for h in heads], [1] * 4)
                    self.assertEqual(heads, sorted(heads))
            # The play head is the part that differs from the still picture. It moves one step to the right each time.
            columns = []
            for frame in range(4):
                changed = [i for i, (a, b) in enumerate(zip(gif.frames[frame], gif.frames[4])) if a != b]
                xs = [i % gif.width for i in changed]
                columns.append((min(xs), max(xs)))
                head_row = min(changed) // gif.width
                self.assertEqual({gif.colors(frame)[head_row * gif.width + x] for x in range(min(xs), max(xs) + 1)}, {text})
                self.assertLess(find_text(gif, frame, str(frame + 1), 2, rgb(colors["muted"]))[0][1], head_row)
            for (_, right), (left, _) in zip(columns, columns[1:]):
                self.assertLess(right, left)
            still = gif.colors(4)
            for label, active, color in (("Web", {0, 3}, accent), ("Cache", {1}, orange)):
                x, y = find_text(gif, 4, label, 2, text)[0]
                self.assertLess(x + 12 * len(label) - 2, columns[0][0])
                shown = [still[(y + 7) * gif.width + (left + right) // 2] for left, right in columns]
                self.assertEqual(shown, [color if s in active else rgb(colors["grid"]) for s in range(4)], label)
                for frame, (left, right) in enumerate(columns):  # Under the play head an active cell keeps its color.
                    center = gif.colors(frame)[(y + 7) * gif.width + (left + right) // 2]
                    self.assertEqual(center, color if frame in active else rgb(colors["rest"]))
                    edge = gif.colors(frame)[(y + 7) * gif.width + left + 1]  # And it gets a frame, so that a hit stands out.
                    self.assertEqual(edge, text if frame in active else rgb(colors["rest"]))
        light, dark = pictures["light"], pictures["dark"]
        self.assertNotEqual(light.palette, dark.palette)
        for a, b in zip(light.frames, dark.frames):  # The same shapes: each light color stands for one dark color.
            pairs = set(zip(a, b))
            self.assertEqual(len(pairs), len(set(a)))
            self.assertEqual(len(pairs), len(set(b)))

    def test_null_means_that_the_key_is_missing(self):
        bare = {"width": 320, "tracks": [{"label": "A", "active": [0]}, {}]}
        empty = {key: None for key in ("title", "steps", "labels", "duration_ms", "loops", "height")}
        for spec, same in (({**bare, **empty, "tracks": [{**bare["tracks"][0], "color": None}, {"label": None, "color": None, "active": None}]}, bare),
                           ({"width": None, "tracks": [{}]}, {"tracks": [{}]})):
            code, expected, err = self.run_main(same)
            self.assertEqual((code, err), (0, ""))
            files = {name: (self.tmp / name).read_bytes() for name in self.files()}
            self.assertEqual(self.run_main(spec), (0, expected, ""))
            self.assertTrue({name: (self.tmp / name).read_bytes() for name in self.files()} == files)
        self.assertEqual(alt_text(expected), "Track 1: –")

    def test_title_and_labels_change_the_picture(self):
        bare = {"width": 320, "steps": 2, "tracks": [{"active": [0]}]}
        nothing = self.draw(bare)
        titled = self.draw({**bare, "title": "abc"})
        self.assertGreater(titled.height, nothing.height)
        self.assertTrue(titled.frames[-1] != self.draw({**bare, "title": "abd"}).frames[-1])
        first, second = (self.draw({**bare, "tracks": [{"label": name, "active": [0]}]}) for name in ("abc", "abd"))
        self.assertEqual((first.width, first.height), (second.width, second.height))
        self.assertTrue(first.frames[-1] != second.frames[-1])
        self.assertTrue(first.frames[-1] != nothing.frames[-1])

    def test_every_keyboard_character_has_its_own_letter(self):
        letters = {chr(code): gif_anim.glyph(chr(code)) for code in range(32, 127)}
        letters["\u2026"] = gif_anim.glyph("\u2026")
        self.assertEqual(letters.pop(" "), 0)
        self.assertTrue(all(letters.values()))
        self.assertEqual(len(set(letters.values())), 95)
        self.assertIsNone(gif_anim.glyph("\u00e9"))
        # Somebody looked at all letters. When you change one on purpose, look at them again and change this number.
        self.assertEqual(zlib.crc32(gif_anim.FONT.encode("ascii")), 3260790664)
        # Three letters as pictures, so that a shifted table is noticed.
        for char, rows in {"L": "10000 10000 10000 10000 10000 10000 11111", "T": "11111 00100 00100 00100 00100 00100 00100",
                           "E": "11111 10000 10000 11110 10000 10000 11111"}.items():
            self.assertEqual(f"{letters[char]:045b}", rows.replace(" ", "") + "0" * 10, char)

    def test_large_picture_with_a_full_code_table_is_decoded_again(self):
        # More than 4,096 codes: the packer has to start a new table.
        spec = {"title": "The quick brown fox jumps over", "width": 640, "steps": 2,
                "tracks": [{"label": f"lazy dog {i} ~!@#$%", "active": [i % 2]} for i in range(6)]}
        gif = self.draw(spec)
        self.assertTrue(gif.colors(2) == Png((self.tmp / "steps.png").read_bytes()).colors())
        ink = rgb("#1f2328")
        self.assertEqual([len(find_text(gif, 2, f"lazy dog {i} ~!@#$%", 2, ink)) for i in range(6)], [1] * 6)
        noise = bytes((i * i // 7 + i // 3) % 16 for i in range(30000))
        self.assertTrue(unpack_lzw(gif_anim.lzw_encode_gif(noise), 4, len(noise)) == noise)

    def test_first_code_after_a_full_table(self):
        # The table is full at 4,096 codes. The next text that the packer meets is the one that would get number 4,096,
        # which does not fit into 12 bits. Ordinary pictures hit this case only by chance.
        source, table, following, prefix = random.Random(1), set(), 18, (0,)
        pixels = [0]
        while following < 4096:
            pixels.append(source.randrange(16))
            longer = prefix + (pixels[-1],)
            if longer in table:
                prefix = longer
            else:
                table.add(longer)
                following, prefix = following + 1, longer[-1:]
        while prefix + prefix[:1] in table:
            prefix += prefix[:1]
            pixels.append(prefix[0])
        pixels += [prefix[0], *prefix[1:], prefix[0], *(source.randrange(16) for _ in range(500))]
        self.assertTrue(unpack_lzw(gif_anim.lzw_encode_gif(bytes(pixels)), 4, len(pixels)) == bytes(pixels))

    def test_hex_color_that_stands_out_is_used_as_it_is(self):
        gif = self.draw({"width": 320, "steps": 2, "tracks": [{"active": [0], "color": "#B00020"}]})
        self.assertIn(rgb("#b00020"), gif.colors(2))


class Timing(GifCase):
    def test_loops_and_delays(self):
        small = {"width": 320, "steps": 2, "tracks": [{"active": [0]}]}
        # The number in the file counts the repetitions after the first pass, and 0 means without end.
        for loops, stored in ((0, 0), (1, None), (3, 2), (None, 2)):
            with self.subTest(loops=loops):
                gif = self.draw(small if loops is None else {**small, "loops": loops})
                self.assertEqual(gif.loops, stored)
        self.assertEqual(self.draw({**small, "duration_ms": 49}).delays, [5, 5, 120])
        for duration, delays in ((None, [24, 24, 120]), (500, [50, 50, 120]), (2000, [200, 200, 200]), (40, [4, 4, 120])):
            with self.subTest(duration=duration):
                self.assertEqual(self.draw(small if duration is None else {**small, "duration_ms": duration}).delays, delays)


class Refusals(GifCase):
    def test_wrong_specs_are_refused_without_a_file(self):
        track = {"label": "A", "active": [0]}
        base = {"steps": 3, "tracks": [track]}
        for name, spec, message in (
            ("step too high", {**base, "tracks": [{"active": [0, 3]}]}, "tracks[0].active must list step numbers from 0 to 2"),
            ("negative step", {**base, "tracks": [track, {"active": [-1]}]}, "tracks[1].active must list step numbers"),
            ("text as step", {**base, "tracks": [{"active": ["0"]}]}, "tracks[0].active must list"),
            ("true as step", {**base, "tracks": [{"active": [True]}]}, "tracks[0].active must list"),
            ("no list", {**base, "tracks": [{"active": 1}]}, "tracks[0].active must list"),
            ("unknown key", {**base, "duration": 100}, "Unknown key 'duration' in the GIF. Did you mean 'duration_ms'?"),
            ("unknown track key", {**base, "tracks": [{"label": "A", "actve": [0]}]}, "Unknown key 'actve' in tracks[0]. Did you mean 'active'?"),
            ("unknown key with null", {**base, "duration": None}, "Unknown key 'duration' in the GIF"),
            ("null tracks", {"tracks": None}, "needs a non-empty list 'tracks'"),
            ("null as a name", {**base, "labels": ["a", None, "c"]}, "labels[1]"),
            ("no tracks", {"steps": 3}, "needs a non-empty list 'tracks'"),
            ("empty tracks", {"steps": 3, "tracks": []}, "needs a non-empty list 'tracks'"),
            ("one step", {**base, "steps": 1}, "steps must be a whole number from 2 to 32"),
            ("many steps", {**base, "steps": 33}, "steps must be a whole number from 2 to 32"),
            ("half a step", {**base, "steps": 2.5}, "steps must be a whole number"),
            ("label count", {**base, "labels": ["a", "b"]}, "labels needs 3 names"),
            ("too many labels", {**base, "labels": ["a", "b", "c", "d"]}, "labels needs 3 names"),
            ("negative loops", {**base, "loops": -1}, "loops must be a whole number from 0"),
            ("short duration", {**base, "duration_ms": 10}, "duration_ms must be a whole number from 40"),
            ("duration below the shortest", {**base, "duration_ms": 39}, "duration_ms must be a whole number from 40 to 5000"),
            ("color", {**base, "tracks": [{"active": [0], "color": "blau"}]}, "Unknown color 'blau'"),
            ("narrow", {"width": 320, "steps": 32, "tracks": [{"label": "abcdefghij", "active": [0]}]}, "32 steps are too narrow"),
            ("low", {**base, "height": 60, "tracks": [track] * 4}, "4 tracks do not fit into this height"),
            ("list", [1], "must be a JSON object"),
            ("no JSON", "{", "spec.json is not valid JSON. Expecting property name enclosed in double quotes: line 1, column 2"),
        ):
            with self.subTest(name):
                self.refused(spec, message)
        self.assertEqual(self.files(), [])

    def test_a_palette_has_room_for_sixteen_colors(self):
        colors = [f"#{r:02x}{g:02x}{b:02x}" for r, g, b in ((200, 0, 0), (0, 110, 0), (0, 0, 220), (150, 0, 150), (0, 100, 120), (130, 80, 0), (90, 90, 90),
                                                            (200, 0, 100), (60, 60, 160), (0, 80, 40), (110, 20, 20), (20, 20, 90))]
        spec = {"width": 640, "steps": 2, "tracks": [{"active": [0], "color": color} for color in colors[:11]]}
        gif = self.draw(spec)
        self.assertEqual(len(gif.palette), 16)
        shown = [color for color in gif.colors(1) if color in set(map(rgb, colors))]
        self.assertEqual(list(dict.fromkeys(shown)), list(map(rgb, colors[:11])))
        for name in self.files():
            (self.tmp / name).unlink()
        self.refused({**spec, "tracks": [{"active": [0], "color": color} for color in colors]}, "Error: The GIF shows at most 11 different track colors")
        self.assertEqual(self.files(), [])

    def test_a_spec_that_is_not_utf8(self):
        for encoding in ("cp949", "utf-16", "utf-16-le"):
            path = self.tmp / "other.json"
            path.write_bytes(json.dumps({**SPEC, "title": "한글"}, ensure_ascii=False).encode(encoding))
            self.refused(SPEC, f"Error: {path} is not UTF-8. Save it as UTF-8.", "--spec", path)

    def test_output_must_be_a_gif(self):
        (self.tmp / "README.md").write_text("# T\n", encoding="utf-8")
        self.refused(SPEC, "The output must end with .gif, not 'README.md'", out="README.md")

    def test_output_may_not_replace_the_spec(self):
        source = self.tmp / "steps.gif"
        source.write_text(json.dumps(SPEC), encoding="utf-8")
        self.refused(SPEC, "The output cannot replace the input", "--spec", source, code=2)

    def test_picture_of_somebody_else_is_not_overwritten(self):
        for name in ("steps.png", "steps-dark.png", "steps-dark.gif"):
            with self.subTest(name):
                (self.tmp / name).write_bytes(PNG_OTHER)
                self.refused(SPEC, f"{name} exists and was not made by md-viz. Choose another --out.")
                (self.tmp / name).unlink()
        self.assertEqual(self.files(), [])

    def test_own_pictures_are_replaced(self):
        self.assertEqual(self.run_main(SPEC)[0], 0)
        old = {name: (self.tmp / name).read_bytes() for name in self.files()}
        self.assertEqual(self.run_main({**SPEC, "title": "New"})[0], 0)
        for name, data in old.items():
            self.assertTrue((self.tmp / name).read_bytes() != data, name)
        (self.tmp / "steps.png").write_bytes(PNG_050)
        self.assertEqual(self.run_main(SPEC)[0], 0)
        self.assertTrue({name: (self.tmp / name).read_bytes() for name in self.files()} == old)

    def test_failed_readme_update_leaves_no_pictures(self):
        readme = self.tmp / "README.md"
        readme.write_text("<!-- md-viz:start:a -->\nnever closed\n", encoding="utf-8")
        self.refused(SPEC, "'a' on line 1 is never closed", "--readme", "README.md", "--slot", "steps")
        readme.write_text("# T\n", encoding="utf-8")
        self.refused(SPEC, "Slot 'steps' not found", "--readme", "README.md", "--slot", "steps", "--no-append")


    def test_read_only_picture_is_named_before_anything_is_written(self):
        self.assertEqual(self.run_main(SPEC)[0], 0)
        dark = self.tmp / "steps-dark.gif"
        dark.chmod(0o444)
        self.addCleanup(dark.chmod, 0o644)
        if os.access(dark, os.W_OK):
            self.skipTest("this user may write to every file")
        self.refused({**SPEC, "title": "New"}, "Error: steps-dark.gif is read-only. Allow writing or choose another file.")


class Texts(GifCase):
    def test_other_scripts_give_a_warning_and_stay_in_the_alt_text(self):
        spec = {"title": "캐시", "width": 320, "steps": 2, "tracks": [{"label": "요청", "active": [1]}, {"label": "Web", "active": []}]}
        code, out, err = self.run_main(spec, "--theme", "light")
        self.assertEqual(code, 0)
        for text in ("캐시", "요청"):
            self.assertIn(f"'{text}' is not in the picture", err)
        self.assertEqual(alt_text(out), "캐시. 요청: 2; Web: –")

    def test_long_text_is_cut_with_a_warning(self):
        gif = self.draw({"title": "x" * 60, "width": 320, "steps": 2, "tracks": [{"active": [0]}]}, warning="is cut to 'xxxx")
        self.assertEqual(len(find_text(gif, 0, "x\u2026", 3, rgb("#1f2328"))), 1)

    def test_step_names_that_do_not_fit_give_a_warning(self):
        self.draw({"width": 320, "labels": ["Monday morning", "Tuesday morning"], "tracks": [{"active": [0]}]},
                  warning="The step labels are wider than the steps and are left out")

    def test_alt_text_names_the_steps(self):
        out = self.run_main(SPEC, "--theme", "light")[1]
        self.assertEqual(alt_text(out), "Cache miss. Web: 1, 4; Cache: 2")
        out = self.run_main(SPEC, "--theme", "light", "--alt", 'My "own" <text>')[1]
        self.assertEqual(alt_text(out), 'My "own" <text>')


class Readme(GifCase):
    def test_picture_element_has_its_sources_in_the_right_order(self):
        readme = self.tmp / "docs/README.md"
        readme.parent.mkdir()
        code, out, err = self.run_main(SPEC, "--readme", readme, "--slot", "steps", "--link", "https://example.com/?a=1&b=2", out="art/my steps.gif")
        self.assertEqual((code, err), (0, f"Warning: {readme} did not exist, so a new file was made.\n"))
        self.assertEqual(readme.read_text(encoding="utf-8"), f"<!-- md-viz:start:steps -->\n{out}<!-- md-viz:end:steps -->\n")
        link, picture, *rest = tags(out)
        self.assertEqual(link, ("a", {"href": "https://example.com/?a=1&b=2"}))
        self.assertEqual(picture, ("picture", {}))
        # A browser takes the first source that fits, so the narrower condition has to come first.
        self.assertEqual([(tag, a.get("media"), a.get("srcset") or a.get("src")) for tag, a in rest], [
            ("source", "(prefers-reduced-motion: reduce) and (prefers-color-scheme: dark)", "../art/my%20steps-dark.png"),
            ("source", "(prefers-reduced-motion: reduce)", "../art/my%20steps.png"),
            ("source", "(prefers-color-scheme: dark)", "../art/my%20steps-dark.gif"),
            ("img", None, "../art/my%20steps.gif")])
        self.assertEqual(rest[-1][1]["width"], "320")
        # The dark files are the dark ones.
        background = rgb("#0d1117")
        self.assertEqual(Png((self.tmp / "art/my steps-dark.png").read_bytes()).colors()[0], background)
        self.assertEqual(Gif((self.tmp / "art/my steps-dark.gif").read_bytes()).colors(0)[0], background)

    def test_a_second_run_in_another_case_uses_the_files_that_exist(self):
        fill = ("--readme", "README.md", "--slot", "g")
        (self.tmp / "README.md").write_bytes(b"# T\n")
        self.assertEqual(self.run_main(SPEC, *fill, out="docs/Flow.gif")[0], 0)
        (self.tmp / "docs/Flow-dark.png").rename(self.tmp / "docs/FLOW-dark.png")
        same = (self.tmp / "docs/flow.gif").exists()  # Linux tells upper and lower case apart.
        old = {p.name: p.read_bytes() for p in (self.tmp / "docs").iterdir()}
        code, out, err = self.run_main({**SPEC, "title": "New"}, "--json", *fill[:1], "readme.md", *fill[2:], out="DOCS/flow.gif")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(sorted(p.name for p in self.tmp.iterdir()), sorted(["README.md", "docs", "spec.json", *([] if same else ["DOCS", "readme.md"])]))
        folder, page = (self.tmp / "docs", self.tmp / "README.md") if same else (self.tmp / "DOCS", self.tmp / "readme.md")
        files = {p.name: p.read_bytes() for p in folder.iterdir()}
        self.assertEqual(sorted(files), ["FLOW-dark.png", "Flow-dark.gif", "Flow.gif", "Flow.png"] if same
                         else ["flow-dark.gif", "flow-dark.png", "flow.gif", "flow.png"])
        for name, data in old.items():
            self.assertEqual((folder / name).read_bytes() != data if same else (self.tmp / "docs" / name).read_bytes() == data, True, name)
        text, report = page.read_text(encoding="utf-8"), json.loads(out)
        self.assertEqual({a.get("srcset") or a.get("src") for _, a in tags(text)[1:]}, {f"{folder.name}/{name}" for name in files})
        self.assertEqual({Path(p).name for p in report["files"]}, set(files))
        self.assertEqual(Path(report["readme"]).name, page.name)

    def test_a_failed_run_leaves_no_folder(self):
        readme = self.tmp / "README.md"
        readme.write_bytes(b"# T\n")
        real = gif_anim.core.replace_bytes

        def replace(path, data):
            if path.name == "README.md":
                raise PermissionError(f"{path} cannot be written: Access is denied")
            real(path, data)
        with mock.patch.object(gif_anim.core, "replace_bytes", replace):
            self.refused(SPEC, "README.md cannot be written: Access is denied", "--readme", readme, "--slot", "g", out="n/m/a.gif")
        self.assertEqual(self.files(), ["README.md"])

    def test_one_theme_has_one_animation_and_one_still_picture(self):
        code, out, err = self.run_main(SPEC, "--theme", "neon")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual([(a.get("media"), a.get("srcset") or a.get("src")) for _, a in tags(out)[1:]],
                         [("(prefers-reduced-motion: reduce)", "steps.png"), (None, "steps.gif")])
        self.assertEqual(self.files(), ["steps.gif", "steps.png"])
        self.assertEqual(Gif((self.tmp / "steps.gif").read_bytes()).colors(0)[0], rgb("#0b0f1a"))

    def test_every_ignored_file_gives_a_warning(self):
        settings = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull, "GIT_CEILING_DIRECTORIES": str(self.tmp.parent)}
        with mock.patch.dict(os.environ, settings):
            subprocess.run(["git", "init", "-q", str(self.tmp)], check=True, capture_output=True, timeout=60)
            for ignored, names in (("*.png", ["steps.png", "steps-dark.png"]), ("*-dark.gif", ["steps-dark.gif"]), ("steps.gif", ["steps.gif"]), ("x", [])):
                (self.tmp / ".gitignore").write_text(ignored + "\n", encoding="utf-8")
                with self.subTest(ignored):
                    code, _, err = self.run_main(SPEC)
                    self.assertEqual((code, err.splitlines()),
                                     (0, [f"Warning: {name} is ignored by git, so the picture will be missing on GitHub." for name in names]))

    def test_relative_names_with_python_39_on_windows(self):
        real = Path.resolve

        def resolve(path, strict=False):
            """There a relative path stays relative when no part of it exists."""
            return real(path, strict) if path.is_absolute() or any(p.exists() for p in (path, *path.parents) if p != Path(".")) else path
        with mock.patch.object(Path, "resolve", resolve):
            for out in ("a.gif", "new/a.gif"):
                with self.subTest(out):
                    said = "" if (self.tmp / "README.md").exists() else "Warning: README.md did not exist, so a new file was made.\n"
                    code, text, err = self.run_main(SPEC, "--theme", "light", "--readme", "README.md", "--slot", Path(out).parent.name or "top", out=out)
                    self.assertEqual((code, err), (0, said))
                    self.assertIn(f'src="{out}"', text)
                    self.assertIn(text, (self.tmp / "README.md").read_text(encoding="utf-8"))

    def test_unsafe_link_is_refused(self):
        self.refused(SPEC, "Unsafe link: 'javascript:alert(1)'", "--link", "javascript:alert(1)")

    def test_spec_and_report_of_version_050_still_work(self):
        spec = {"title": "PIPELINE", "steps": 4, "duration_ms": 160, "width": 640, "height": 200, "tracks": [
            {"label": "BUILD", "color": "#00F5D4", "active": [0, 1]}, {"label": "TEST", "color": "#FF2E93", "active": [2]}]}
        code, out, err = self.run_main(spec, "--json")
        self.assertEqual((code, err), (0, ""))
        report = json.loads(out)
        self.assertLessEqual({"gif_path", "png_path", "width", "height", "frames", "gif_bytes", "png_bytes", "markdown"}, set(report))
        data = Path(report["gif_path"]).read_bytes()
        gif = Gif(data)
        self.assertEqual((report["width"], report["frames"], report["gif_bytes"]), (640, len(gif.frames), len(data)))
        self.assertEqual((gif.width, gif.height), (640, report["height"]))
        self.assertLessEqual(gif.height, 200)
        self.assertEqual(gif.delays, [16] * 4 + [120])
        self.assertEqual(report["png_bytes"], Path(report["png_path"]).stat().st_size)
        self.assertEqual(sorted(Path(p).name for p in report["files"]), self.files())

    def test_real_command_line(self):
        spec = self.tmp / "spec.json"
        spec.write_bytes(b"\xef\xbb\xbf" + json.dumps({**SPEC, "title": "캐시"}).encode("utf-8"))
        command = [sys.executable, str(SCRIPTS / "gif_anim.py"), "--spec", "spec.json", "--out"]
        done = subprocess.run([*command, "a.gif", "--theme", "light"], cwd=str(self.tmp), capture_output=True, timeout=60,
                              env=dict(os.environ, PYTHONIOENCODING="cp1252"))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("캐시", done.stdout.decode("utf-8"))
        self.assertIn("Warning: ", done.stderr.decode("utf-8"))
        done = subprocess.run([*command, "a.txt"], cwd=str(self.tmp), capture_output=True, timeout=60)
        self.assertEqual((done.returncode, done.stdout), (1, b""))
        self.assertTrue(done.stderr.startswith(b"Error: The output must end with .gif"), done.stderr)
        self.assertEqual(self.files(), ["a.gif", "a.png"])


if __name__ == "__main__":
    unittest.main()
