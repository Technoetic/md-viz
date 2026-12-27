"""Draw every example of references/pictures.md and write docs/gallery.md.

Run it after changing an example or a script.
"""
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "plugins/md-viz/skills/md-viz"
ART = ROOT / "docs/art/gallery"
sys.path.insert(0, str(SKILL / "scripts"))
import gif_anim  # noqa: E402
import mdviz_core as core  # noqa: E402
import svg_chart  # noqa: E402

INTRO = (
    "# Gallery\n\n"
    "The picture types of md-viz. "
    "Each picture is drawn from the example below it by [`examples/gallery.py`](../examples/gallery.py), "
    "and the tests draw them again. "
    "All keys: [pictures.md](../plugins/md-viz/skills/md-viz/references/pictures.md). "
    "[Back to the README](../README.md) ([English](../README.en.md))\n"
)
OUTRO = (
    "## From earlier versions\n\n"
    "25 drawings that external tools made for earlier versions of this page, in Korean: "
    "[structure](structure.md), [data](data.md), [code and formulas](notation.md).\n"
)


def examples():
    """(heading, first sentence, language, source) of every example in the reference."""
    text = (SKILL / "references/pictures.md").read_text(encoding="utf-8")
    for part in re.split(r"^## ", text, flags=re.M)[1:]:
        heading, _, body = part.partition("\n")
        first = next(p for p in body.strip().split("\n\n"))
        for language, source in re.findall(r"^```(json|svg)\n(.*?)^```", body, re.S | re.M):
            yield heading.strip(), " ".join(first.split()), language, source


def picture(paths, alt, width):
    urls = {role: core.relative_url(path, ROOT / "docs") for role, path in paths.items()}
    return core.picture_html(urls["light"], alt, width, urls["dark"], urls.get("still"), None, urls.get("still_dark"))


def build():
    """All files of the gallery as {path: bytes}."""
    files, page, seen = {}, [INTRO], set()
    for heading, first, language, source in examples():
        name = heading.lower().replace(" ", "-")
        if heading not in seen:
            page.append(f"## {heading}\n\n{first}\n")
        elif name == "bar":
            name = "bar-series"
        seen.add(heading)
        if heading == "Animation":
            out = ART / "steps.gif"
            paths, made, _, (width, _, _) = gif_anim.draw_files(json.loads(source), out)
            alt = json.loads(source)["title"]
            paths["light"] = paths["gif"]
        else:
            out = ART / f"{name}.svg"
            kind, spec = ("svg", source) if language == "svg" else (heading, json.loads(source))
            made, canvas, _ = svg_chart.draw_files(kind, spec, out)
            if canvas.warnings:
                raise SystemExit(f"{name}: {canvas.warnings}")
            alt, width, paths = canvas.describe(320), canvas.width, {"light": out, "dark": svg_chart.dark_path(out)}
        files.update(made)
        page.append(f"{picture(paths, alt, width)}\n\n"
                    f"<details><summary>{language.upper()} of this picture</summary>\n\n"
                    f"```{language}\n{source}```\n\n</details>\n")
    files[ROOT / "docs/gallery.md"] = "\n".join([*page, OUTRO]).encode("utf-8")
    return files


def main():
    files = build()
    core.publish(files)
    print(f"{len(files) - 1} pictures in {ART.relative_to(ROOT).as_posix()}, docs/gallery.md")


if __name__ == "__main__":
    main()
