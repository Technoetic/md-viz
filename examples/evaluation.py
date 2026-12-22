"""Compute the charts and tables of the blind comparisons in the README files and in docs/evaluation.md from docs/evaluation/ratings.json."""
import json
from pathlib import Path
from statistics import mean
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "docs/art/readme"
sys.path.insert(0, str(ROOT / "plugins/md-viz/skills/md-viz/scripts"))
import mdviz_core as core  # noqa: E402
import svg_chart  # noqa: E402

QUESTIONS = {"at_a_glance": "Clear after 20 seconds", "pictures_help": "Pictures help", "readable": "Readable on every screen",
             "fit": "Fits a serious project", "facts": "Facts kept and correct", "overall": "**Overall**"}
REPOSITORIES = {  # name: (what it is, the commit of the README before the change)
    "BurntSushi/xsv": ("commands for CSV files", "f4304660231d7907798e831411871d2679d335c3"),
    "Technoetic/zbook-llm-plugin": ("a local AI server on a laptop, page in Korean", "010d5e8618e59341fc82c63f836504f152c53da8"),
    "peterbourgon/diskv": ("Go library, a store on disk", "2566386005f64f58f34e1ff32907800a64537e6a"),
    "simonw/files-to-prompt": ("many files into one prompt", "1b234ff6dccb2ca3e56b5c256696558fb85306dc"),
    "karpathy/minbpe": ("the tokens of language models, in Python", "1acefe89412b20245db5a22d2a02001e547dc602"),
    "adnanh/webhook": ("a server that runs commands", "2bbdeb9f90b5f98c7b7b8976881efd6da9f69571"),
}
ROUNDS = {"0.5.0": "Version 0.5.0", "first draft": "First draft of 0.6.0", "second draft": "Second draft of 0.6.0", "0.6.0": "**Version 0.6.0**",
          "0.6.0 again": "Version 0.6.0, repeat"}
MAIN = "0.6.0"  # The numbers of this round stand in the README files and at the top of docs/evaluation.md.
REPEAT = "0.6.0 again"  # A small round with the corrected scripts. It has its own section.
VIEWS = {"light and phone": "light, phone", "dark": "dark"}
CHARTS = {
    "trial": ("Version 0.5 fell behind pages made without it, version 0.6 is ahead", "Rating by blind AI judges, 1 to 5. Longer is better",
              ("with md-viz", "without it"), "Version {}"),
    "trial-ko": ("0.5 판은 md-viz 없이 만든 페이지에 뒤졌고, 0.6 판은 앞섭니다", "어느 쪽인지 모르고 매긴 AI 심사 점수(1~5). 길수록 좋습니다",
                 ("md-viz 사용", "사용 안 함"), "{} 판"),
}


def ratings():
    return json.loads((ROOT / "docs/evaluation/ratings.json").read_text(encoding="utf-8"))


def two_means(rows, question="overall"):
    """Mean rating of the pages (with md-viz, without it)."""
    return tuple(round(mean(r[question] for r in rows if r["md_viz"] is used) + 1e-9, 2) for used in (True, False))


def pairs(rows):
    """How often a page with md-viz stood above a page without it on the list of one judge, and out of how many."""
    ahead = [a["rank"] < b["rank"] for a in rows for b in rows if a["md_viz"] and not b["md_viz"]
             and all(a[k] == b[k] for k in ("trial", "view", "repository", "judge"))]
    return sum(ahead), len(ahead)


def row(*names, of):
    used, plain = of
    return "| " + " | ".join([*names, f"{used:.2f}", f"{plain:.2f}", f"{used - plain:+.2f}".replace("-", "\u2212")]) + " |"


def summary(rows):
    out = ["| Round | Screen | With md-viz | Without | Difference | md-viz page ahead |", "|:--|:--|--:|--:|--:|--:|"]
    for trial, name in ROUNDS.items():
        for view, short in VIEWS.items():
            chosen = [r for r in rows if r["trial"] == trial and r["view"] == view]
            ahead, compared = pairs(chosen)
            out.append(row(name, short, of=two_means(chosen)) + f" {ahead} of {compared} |")
    return "\n".join(out)


def questions(rows):
    out = ["| Question | With md-viz | Without | Difference |", "|:--|--:|--:|--:|"]
    return "\n".join(out + [row(label, of=two_means(rows, question)) for question, label in QUESTIONS.items()])


def by_repository(rows):
    """What the mean of all repositories hides: both ratings and the working time for each one, with md-viz / without it."""
    minutes = {report["page"]: report["minutes"] for report in json.loads((ROOT / "docs/evaluation/reports.json").read_text(encoding="utf-8"))}
    out = ["| Repository | Overall | Facts kept and correct | Minutes of work |", "|:--|:--|:--|:--|"]
    for name in REPOSITORIES:
        chosen = [r for r in rows if r["repository"] == name]
        worked = [mean(minutes[page] for page in {r["page"] for r in chosen if r["md_viz"] is used}) for used in (True, False)]
        ratings_ = (" / ".join(f"{value:.2f}" for value in two_means(chosen, question)) for question in ("overall", "facts"))
        out.append(" | ".join([f"| {name.split('/')[1]}", *ratings_, " / ".join(f"{value + 1e-9:.1f}" for value in worked) + " |"]))
    return "\n".join(out)


def page_means(rows):
    """{page: its mean overall rating}"""
    return {page: mean(r["overall"] for r in rows if r["page"] == page) + 1e-9 for page in sorted({r["page"] for r in rows})}


def cells(rows):
    """Links to the pages in these rows with their ratings: a cell with md-viz and one without it."""
    means = page_means(rows)
    return " | ".join("<br>".join(f"[{page}](evaluation/pages/{page}/README.md) {value:.2f}" for page, value in means.items()
                                  if any(r["page"] == page and r["md_viz"] is used for r in rows)) for used in (True, False))


def pages(rows):
    """One line for each repository, with a link to every page and its mean overall rating."""
    out = ["| Repository | Before | With md-viz | Without |", "|:--|:--|:--|:--|"]
    for name, (about, commit) in REPOSITORIES.items():
        before = f"[README](https://github.com/{name}/blob/{commit}/README.md)"
        out.append(f"| [{name.split('/')[1]}](https://github.com/{name}): {about} | {before} | {cells([r for r in rows if r['repository'] == name])} |")
    return "\n".join(out)


def repeat_pages(rows):
    """One line for each repository of the repeat."""
    out = ["| Repository | With md-viz | Without |", "|:--|:--|:--|"]
    return "\n".join(out + [f"| {name.split('/')[1]} | {cells([r for r in rows if r['repository'] == name])} |" for name in REPOSITORIES])


def earlier_pages(rows):
    """One line for each repository of every round before MAIN."""
    out = ["| Round | Repository | With md-viz | Without |", "|:--|:--|:--|:--|"]
    for trial, label in list(ROUNDS.items())[:list(ROUNDS).index(MAIN)]:
        for name in REPOSITORIES:
            chosen = [r for r in rows if r["trial"] == trial and r["repository"] == name]
            if chosen:
                out.append(f"| {label} | {name.split('/')[1]} | {cells(chosen)} |")
    return "\n".join(out)


def chart(rows, name):
    title, subtitle, series, label = CHARTS[name]
    return {"title": title, "subtitle": subtitle, "max": 5, "series": list(series),
            "items": [{"label": label.format(trial), "values": list(means), "text": [f"{mean:.2f}" for mean in means]}
                      for trial in ("0.5.0", MAIN) for means in [two_means([r for r in rows if r["trial"] == trial])]]}


def build():
    """(the files of the charts as {path: bytes}, the marked sections as {(page, name): text})"""
    rows, files, sections = ratings(), {}, {}
    last = [r for r in rows if r["trial"] == MAIN]
    for name, readers in (("trial", ("README.md", "docs/evaluation.md")), ("trial-ko", ("README.ko.md",))):
        spec = chart(rows, name)
        made, canvas, _ = svg_chart.draw_files("bar", spec, ART / f"{name}.svg")
        if canvas.warnings:
            raise SystemExit(str(canvas.warnings))
        files.update(made)
        files[ART / f"{name}.json"] = (json.dumps(spec, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        for page in readers:
            light, dark = (core.relative_url(path, (ROOT / page).parent) for path in made)
            sections[page, "trial"] = core.picture_html(light, canvas.describe(320), canvas.width, dark=dark)
    for name, text in (("summary", summary(rows)), ("questions", questions(last)), ("repositories", by_repository(last)), ("pages", pages(last)),
                       ("repeat", repeat_pages([r for r in rows if r["trial"] == REPEAT])), ("earlier", earlier_pages(rows))):
        sections["docs/evaluation.md", name] = text
    return files, sections


def main():
    files, sections = build()
    ART.mkdir(parents=True, exist_ok=True)
    core.publish(files)
    for (page, name), text in sections.items():
        core.update_readme_slot(ROOT / page, name, text, append_if_missing=False)
        print(f"{page}: {name}")


if __name__ == "__main__":
    main()
