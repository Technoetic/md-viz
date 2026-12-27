"""Compute the charts and tables of the blind comparisons in the README files and in docs/evaluation.md.

docs/evaluation/ratings.json holds every rating. reports.json says for each page how it was made, how long that took
and what the agent wrote at the end. How much of the author's text is left is counted here, with readme_check.py.
"""
import json
from pathlib import Path
import random
from statistics import mean
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "docs/art/readme"
PAGES = ROOT / "docs/evaluation/pages"
sys.path.insert(0, str(ROOT / "plugins/md-viz/skills/md-viz/scripts"))
import mdviz_core as core  # noqa: E402
import readme_check  # noqa: E402
import svg_chart  # noqa: E402

QUESTIONS = {"at_a_glance": "Clear after 20 seconds", "pictures_help": "Pictures help",
             "readable": "Readable on every screen", "fit": "Fits a serious project",
             "facts": "Facts kept and correct", "overall": "**Overall**"}
REPOSITORIES = {  # name: (what it is, the commit of the README before the change)
    "BurntSushi/xsv": ("commands for CSV files", "f4304660231d7907798e831411871d2679d335c3"),
    "Technoetic/zbook-llm-plugin": ("a local AI server on a laptop, page in Korean",
                                    "010d5e8618e59341fc82c63f836504f152c53da8"),
    "peterbourgon/diskv": ("Go library, a store on disk", "2566386005f64f58f34e1ff32907800a64537e6a"),
    "simonw/files-to-prompt": ("many files into one prompt", "1b234ff6dccb2ca3e56b5c256696558fb85306dc"),
    "karpathy/minbpe": ("the tokens of language models, in Python", "1acefe89412b20245db5a22d2a02001e547dc602"),
    "adnanh/webhook": ("a server that runs commands", "2bbdeb9f90b5f98c7b7b8976881efd6da9f69571"),
    "cespare/reflex": ("runs a command when files change", "4ebe83d5908626f8da43b5f749ef5ec407aff02f"),
    "jakearchibald/idb-keyval": ("a small store in the browser, JavaScript",
                                 "17a69a1165bef486d88950cb47d3913744f038ac"),
}
# A way is how a page was made, see "way" in reports.json. It names the text of the skill. None: without md-viz.
DEFAULT, KEEP, PLAIN = "0.6.0", "keep the text", None  # Version 0.7.0 has the skill text of 0.6.0.
WAYS = {DEFAULT: "With md-viz", KEEP: "\u201cKeep the text\u201d", PLAIN: "Without"}
# The round of the plans for 0.7.0, with pages made by 0.6.0. The README files and docs/evaluation.md show it first.
MAIN = "0.7.0"
ROUNDS = {  # (round, way): the name of the line in the table of all rounds
    ("0.5.0", "0.5.0"): "Version 0.5.0",
    ("first draft", "first draft"): "First draft of 0.6.0",
    ("second draft", "second draft"): "Second draft of 0.6.0",
    ("0.6.0", DEFAULT): "Version 0.6.0",
    ("0.6.0 again", DEFAULT): "Version 0.6.0, repeat",
    ("0.7.0 draft", "0.7.0 draft"): "Draft of 0.7.0",
    ("0.7.0 draft", DEFAULT): "Version 0.6.0 on the same lists",
    (MAIN, DEFAULT): "**Version 0.6.0, last round**",
    (MAIN, KEEP): "**\u201cKeep the text\u201d, last round**",
}
VIEWS = {"light and phone": "light, phone", "dark": "dark"}
DRAWS = 10000  # Random draws of the repositories for an interval.


def load(name):
    return json.loads((ROOT / "docs/evaluation" / name).read_text(encoding="utf-8"))


def ratings():
    """Every rating, together with the way its page was made."""
    ways = {report["page"]: report["way"] for report in load("reports.json")}
    return [{**rating, "way": ways[rating["page"]]} for rating in load("ratings.json")]


def of_round(rows, trial):
    return [r for r in rows if r["trial"] == trial]


def average(rows, way, question="overall"):
    """Mean rating of the pages that were made in one way."""
    return round(mean(r[question] for r in rows if r["way"] == way) + 1e-9, 2)


def lists(rows):
    """The ratings of each judge: {(round, screen, repository, number of the judge): ratings}"""
    found = {}
    for r in rows:
        found.setdefault((r["trial"], r["view"], r["repository"], r["judge"]), []).append(r)
    return found


def pairs(rows, way, other=PLAIN):
    """How often a page made in one way stood above one made in the other on the list of a judge, and of how many."""
    ahead = [a["rank"] < b["rank"] for judged in lists(rows).values()
             for a in judged for b in judged if a["way"] == way and b["way"] == other]
    return sum(ahead), len(ahead)


def interval(rows, way, other=PLAIN, question="overall"):
    """The middle 95 % of the difference when the repositories are drawn again and again, the same one more than once.

    Both sides of a difference come from the same judge. The start of the random numbers is fixed.
    """
    each = {}
    for (_, _, repository, _), judged in lists(rows).items():
        sides = [mean(r[question] for r in judged if r["way"] == wanted) for wanted in (way, other)]
        each.setdefault(repository, []).append(sides[0] - sides[1])
    values, drawn = [mean(found) for found in each.values()], random.Random(20261223)
    means = sorted(mean(drawn.choices(values, k=len(values))) for _ in range(DRAWS))
    return means[DRAWS // 40], means[-DRAWS // 40 - 1]


def errors(rows, way):
    """How many wrong, missing or misleading facts a judge wrote down for one page, on average."""
    return mean(len(r["errors"]) for r in rows if r["way"] == way)


def minutes(rows, way):
    """Mean working time of the agents, by their own count."""
    worked = {report["page"]: report["minutes"] for report in load("reports.json")}
    return mean(worked[page] for page in {r["page"] for r in rows if r["way"] == way}) + 1e-9


def signed(value):
    return f"{value:+.2f}".replace("-", "\u2212")


def table(head, rows):
    """A Markdown table. A name in the head that ends with : stands above numbers."""
    marks = ["--:" if name.endswith(":") else ":--" for name in head]
    lines = [[name.rstrip(":") for name in head], *rows]
    out = ["| " + " | ".join(map(str, line)) + " |" for line in lines]
    return "\n".join([out[0], "|" + "|".join(marks) + "|", *out[1:]])


# --- How much of the author's text is left ----------------------------------------------------------------------
def before(repository):
    """The README of a repository before the change. Its links have full addresses here."""
    return ROOT / "docs/evaluation/before" / f"{repository.split('/')[1]}.md"


def changed(page, repository, seen={}):
    """(sentences of the old README that are reworded or gone, all its sentences)"""
    if page not in seen:
        old, folder = before(repository), PAGES / page
        report = readme_check.Report(folder / "README.md")
        report.drawings = {file.resolve() for file in folder.rglob("*.svg")}
        readme_check.compare(report, str(old))
        every = [entry for entry in readme_check.contents(readme_check.read_page(old)) if entry[0] == "sentence"]
        seen[page] = sum(entry["sentences"] for entry in report.reworded), len(every)
    return seen[page]


def kept(rows, way):
    """changed() for all pages that were made in one way."""
    pages_ = {(r["page"], r["repository"]) for r in rows if r["way"] == way}
    return tuple(map(sum, zip(*(changed(page, repository) for page, repository in sorted(pages_)))))


def percent(rows, way):
    gone, every = kept(rows, way)
    return 100 * gone / every


# --- Tables -----------------------------------------------------------------------------------------------------
def summary(rows):
    out = []
    for (trial, way), name in ROUNDS.items():
        for view, short in VIEWS.items():
            chosen = [r for r in of_round(rows, trial) if r["view"] == view]
            used, plain = average(chosen, way), average(chosen, PLAIN)
            out.append([name, short, f"{used:.2f}", f"{plain:.2f}", signed(used - plain),
                        "{} of {}".format(*pairs(chosen, way))])
    return table(["Pages with md-viz", "Screen", "With md-viz:", "Without:", "Difference:", "md-viz page ahead:"], out)


def questions(rows):
    out = [[label, *(f"{average(rows, way, question):.2f}" for way in WAYS)] for question, label in QUESTIONS.items()]
    out.append(["Errors that a judge wrote down for a page", *(f"{errors(rows, way):.1f}" for way in WAYS)])
    return table(["Question", *(f"{name}:" for name in WAYS.values())], out)


def by_repository(rows):
    """What the means of all repositories hide. Each cell has one number for every way."""
    out = []
    for name in REPOSITORIES:
        chosen = [r for r in rows if r["repository"] == name]
        cells = ([f"{average(chosen, way, question):.2f}" for way in WAYS] for question in ("overall", "facts"))
        cut = [f"{percent(chosen, way):.0f}" for way in WAYS]
        out.append([name.split("/")[1], *map(" / ".join, cells), " / ".join(cut) + "%",
                    " / ".join(f"{minutes(chosen, way):.0f}" for way in WAYS)])
    return table(["Repository", "Overall", "Facts kept and correct", "Sentences changed or cut", "Minutes"], out)


def page_links(rows, way):
    """Links to the pages that were made in one way, with their mean overall rating."""
    names = sorted({r["page"] for r in rows if r["way"] == way}, key=lambda name: (len(name), name))
    return "<br>".join(f"[{page}](evaluation/pages/{page}/README.md) "
                       f"{mean(r['overall'] for r in rows if r['page'] == page) + 1e-9:.2f}" for page in names)


def pages(rows):
    """One line for each repository, with a link to every page and its mean overall rating."""
    out = []
    for name, (about, commit) in REPOSITORIES.items():
        chosen = [r for r in rows if r["repository"] == name]
        out.append([f"[{name.split('/')[1]}](https://github.com/{name}): {about}",
                    f"[README](https://github.com/{name}/blob/{commit}/README.md)",
                    *(page_links(chosen, way) for way in WAYS)])
    return table(["Repository", "Before", *WAYS.values()], out)


def earlier_pages(rows):
    """One line for each repository of every round before MAIN."""
    out = []
    for (trial, way), label in ROUNDS.items():
        for name in REPOSITORIES:
            chosen = [r for r in of_round(rows, trial) if r["repository"] == name]
            if chosen and trial != MAIN:
                out.append([label, name.split("/")[1], page_links(chosen, way), page_links(chosen, PLAIN)])
    return table(["Pages with md-viz", "Repository", "With md-viz", "Without"], out)


# --- Charts -----------------------------------------------------------------------------------------------------
WORDS = {  # The chart of the README files: what the judges say and how much of the author's text is left.
    "trial": {"title": "Pages made with md-viz are rated higher, but most of their text changes",
              "rating": ("Overall rating by blind AI judges", "1 to 5, longer is better"),
              "changed": ("Sentences of the author that were changed or cut", "Shorter is better"),
              "rows": ("md-viz", "md-viz, \u201cKeep the text\u201d", "without md-viz")},
    "trial-ko": {"title": "md-viz를 쓰면 점수는 높아지지만 글도 많이 바뀝니다",
                 "rating": ("어느 쪽인지 모르고 매긴 AI 심사 점수", "1~5점, 길수록 좋습니다"),
                 "changed": ("바뀌거나 빠진 저자의 문장", "짧을수록 좋습니다"),
                 "rows": ("md-viz", "md-viz, \u201c본문은 그대로 둬\u201d", "md-viz 없이")},
}

ARCH_WORDS = {  # Callers, zero-install Python 3.9+ stdlib scripts and generated outputs.
    "architecture": {
        "title": "Agents & GitHub Actions run Python 3.9+ stdlib",
        "agents_note": "skill plugin \u00b7 local CLI",
        "middle": "md-viz \u00b7 Python 3.9+ stdlib only (no installs)",
        "scripts": (
            ("Draw SVG", ["svg_chart.py", "badge.py"]),
            ("Steps & tree", ["gif_anim.py", "tree_gen.py"]),
            ("README check", ["readme_check.py", "--since \u00b7 --strict"]),
        ),
        "outputs": (
            ("SVG & badges", "SVG pairs, 1 badge"),
            ("GIF+PNG & tree", "README slots"),
            ("Check report", "CLI diff \u00b7 PR notes"),
        ),
    },
    "architecture-ko": {
        "title": "에이전트\u00b7GitHub Actions가 쓰는 표준 스크립트",
        "agents_note": "스킬 플러그인 \u00b7 로컬 CLI",
        "middle": "md-viz \u00b7 Python 3.9+ 표준 라이브러리 (설치 없음)",
        "scripts": (
            ("그림\u00b7배지", ["svg_chart.py", "badge.py"]),
            ("애니\u00b7트리", ["gif_anim.py", "tree_gen.py"]),
            ("링크\u00b7대비 검사", ["readme_check.py", "--since \u00b7 --strict"]),
        ),
        "outputs": (
            ("SVG 쌍\u00b7배지", "쌍 SVG\u00b7단일 배지"),
            ("GIF+PNG\u00b7트리", "README 슬롯 반영"),
            ("오류\u00b7경고\u00b7누락", "CLI 보고 \u00b7 PR 주석"),
        ),
    },
}

WORKFLOW_WORDS = {  # Custom working-example SVG for the verified slowlog sample of readme_check.py --since HEAD.
    "workflow": {
        "title": "readme_check.py --since HEAD on the slowlog README catches 1 error, 2 warnings and 3 lost items",
        "desc": ("Line 5 speed.svg raises 2 warnings (5.6 px on a phone, no dark version), "
                 "line 9 docs/setup.md raises 1 error (file is Setup.md, exit 1), and --since HEAD lists "
                 "lost Speed heading, 1.5767, brew install slowlog and 1 of 2 sentences (50%)."),
        "left_head": "slowlog README.md",
        "right_head": "readme_check.py --since HEAD",
        "l5_note": "900 px wide, 14 px text",
        "l9_note": "file on disk: Setup.md",
        "head_note": "dropped since HEAD",
        "warn_head": "2 warnings",
        "warn_1": "5.6 px text on a phone",
        "warn_2": "no dark-theme picture",
        "err_head": "1 error (exit 1)",
        "err_1": "case mismatch on GitHub",
        "diff_head": "3 lost since HEAD",
        "diff_1": "Speed, 1.5767, command",
        "diff_2": "1 of 2 sentences (50%)",
    },
    "workflow-ko": {
        "title": "slowlog README에 readme_check.py --since HEAD를 실행하면 오류 1건, 경고 2건, 누락 3건을 잡습니다",
        "desc": ("5행 speed.svg는 경고 2건(휴대폰 5.6 px, 다크 버전 없음), "
                 "9행 docs/setup.md는 오류 1건(실제 파일 Setup.md, 종료 1)을 내고 --since HEAD는 "
                 "빠진 Speed 제목\u00b71.5767\u00b7brew install slowlog와 문장 2개 중 1개(50%)를 보고합니다."),
        "left_head": "slowlog README.md",
        "right_head": "readme_check.py --since HEAD",
        "l5_note": "폭 900 px, 글자 14 px",
        "l9_note": "실제 파일: Setup.md",
        "head_note": "HEAD에서 빠진 내용",
        "warn_head": "경고 2건",
        "warn_1": "휴대폰 글자 5.6 px",
        "warn_2": "어두운 화면용 없음",
        "err_head": "오류 1건 (종료 1)",
        "err_1": "GitHub 대소문자 불일치",
        "diff_head": "HEAD 대비 누락 3건",
        "diff_1": "Speed\u00b71.5767\u00b7설치 명령",
        "diff_2": "문장 2개 중 1개 (50%)",
    },
}


def main_chart(rows, words):
    last, labels = of_round(rows, MAIN), words["rows"]
    rating, cut = ([value(last, way) for way in WAYS] for value in (average, percent))
    panels = [{"title": words["rating"][0], "subtitle": words["rating"][1], "max": 5, "highlight": labels[0],
               "items": [{"label": label, "value": value, "text": f"{value:.2f}"}
                         for label, value in zip(labels, rating)]},
              {"title": words["changed"][0], "subtitle": words["changed"][1], "max": 100, "highlight": labels[0],
               "items": [{"label": label, "value": round(value, 1), "text": f"{value:.{int(value < 1)}f}%"}
                         for label, value in zip(labels, cut)]}]
    return {"title": words["title"], "panels": panels}


def architecture_chart(words):
    """Callers, zero-install Python 3.9+ stdlib scripts and generated outputs."""
    callers = [
        {"label": "Claude Code, Codex, Antigravity", "note": words["agents_note"], "span": 3, "outside": True},
        {"label": "GitHub Actions", "note": "action.yml \u00b7 files, strict", "span": 2, "outside": True},
    ]
    scripts = [{"label": label, "note": note} for label, note in words["scripts"]]
    outputs = [{"label": label, "note": note} for label, note in words["outputs"]]
    return {
        "title": words["title"],
        "layers": [
            {"boxes": callers},
            {"title": words["middle"], "highlight": True, "boxes": scripts},
            {"boxes": outputs},
        ],
    }


def workflow_svg(w):
    """Custom light-theme SVG showing readme_check.py --since HEAD on the verified slowlog sample."""
    esc = core.esc
    sans = "-apple-system, 'Segoe UI', 'Noto Sans', Helvetica, Arial, 'Malgun Gothic', sans-serif"
    mono = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="338" viewBox="0 0 640 338"'
        f' role="img" font-size="18" font-family="{sans}">',
        f'  <title>{esc(w["title"])}</title>',
        f'  <desc>{esc(w["desc"])}</desc>',
        '  <rect width="640" height="338" rx="12" fill="#ffffff"/>',
        f'  <g fill="#59636e"><text x="20" y="30">{esc(w["left_head"])}</text>'
        f'<text x="620" y="30" text-anchor="end">{esc(w["right_head"])}</text></g>',
        '  <rect x="20" y="42" width="294" height="276" rx="10" fill="#f6f8fa" stroke="#d1d9e0" stroke-width="1.5"/>',
        '  <rect x="30" y="54" width="274" height="68" rx="6" fill="#fff8c5" stroke="#9a6700" stroke-width="1.2"/>',
        '  <rect x="30" y="134" width="274" height="68" rx="6" fill="#ffebe9" stroke="#cf222e" stroke-width="1.2"/>',
        '  <rect x="30" y="214" width="274" height="92" rx="6" fill="#ddf4ff" stroke="#0969da" stroke-width="1.2"/>',
        f'  <g font-family="{mono}" fill="#1f2328">',
        '    <text x="38" y="81">L5: ![…](speed.svg)</text>',
        '    <text x="38" y="161">L9: (docs/setup.md)</text>',
        '    <text x="38" y="241">- ## Speed \u00b7 1.5767</text>',
        '    <text x="38" y="267">- brew install slowlog</text>',
        '  </g>',
        '  <g fill="#59636e">',
        f'    <text x="38" y="109">{esc(w["l5_note"])}</text>',
        f'    <text x="38" y="189">{esc(w["l9_note"])}</text>',
        f'    <text x="38" y="294">{esc(w["head_note"])}</text>',
        '  </g>',
        '  <g fill="none" stroke-width="2.5">',
        '    <path d="M304 88C330 88 326 86 348 86" stroke="#9a6700"/>',
        '    <path d="M304 168C330 168 326 173 348 173" stroke="#cf222e"/>',
        '    <path d="M304 260C330 260 326 267 348 267" stroke="#0969da"/>',
        '  </g>',
        '  <path d="M344 80L354 86L344 92Z" fill="#9a6700"/>',
        '  <path d="M344 167L354 173L344 179Z" fill="#cf222e"/>',
        '  <path d="M344 261L354 267L344 273Z" fill="#0969da"/>',
        '  <g fill="#f6f8fa" stroke="#d1d9e0" stroke-width="1.5">',
        '    <rect x="356" y="42" width="264" height="88" rx="8"/>',
        '    <rect x="356" y="140" width="264" height="66" rx="8"/>',
        '    <rect x="356" y="216" width="264" height="102" rx="8"/>',
        '  </g>',
        '  <rect x="356" y="48" width="5" height="76" rx="2.5" fill="#9a6700"/>',
        '  <rect x="356" y="146" width="5" height="54" rx="2.5" fill="#cf222e"/>',
        '  <rect x="356" y="222" width="5" height="90" rx="2.5" fill="#0969da"/>',
        f'  <text x="370" y="69" font-weight="600" fill="#9a6700">{esc(w["warn_head"])}</text>',
        f'  <text x="370" y="95" fill="#1f2328">{esc(w["warn_1"])}</text>',
        f'  <text x="370" y="120" fill="#1f2328">{esc(w["warn_2"])}</text>',
        f'  <text x="370" y="168" font-weight="600" fill="#cf222e">{esc(w["err_head"])}</text>',
        f'  <text x="370" y="194" fill="#1f2328">{esc(w["err_1"])}</text>',
        f'  <text x="370" y="244" font-weight="600" fill="#0969da">{esc(w["diff_head"])}</text>',
        f'  <text x="370" y="271" fill="#1f2328">{esc(w["diff_1"])}</text>',
        f'  <text x="370" y="298" fill="#1f2328">{esc(w["diff_2"])}</text>',
        '</svg>',
    ]
    return "\n".join(lines) + "\n"


def rounds_chart(rows):
    """The released skill texts, each round with its own judges."""
    items = []
    for trial, way, label in (("0.5.0", "0.5.0", "Version 0.5.0"), ("0.6.0", DEFAULT, "Version 0.6.0"),
                              (MAIN, DEFAULT, "0.6.0, last round")):
        means = [average(of_round(rows, trial), wanted) for wanted in (way, PLAIN)]
        items.append({"label": label, "values": means, "text": [f"{value:.2f}" for value in means]})
    return {"title": "Version 0.5 fell behind pages made without it, 0.6 is ahead",
            "subtitle": "Rating by blind AI judges, 1 to 5. Longer is better", "max": 5,
            "series": ["with md-viz", "without it"], "items": items}


def build():
    """(the files of the charts as {path: bytes}, the marked sections as {(page, name): text})"""
    rows, files, sections = ratings(), {}, {}
    charts = {
        "trial": ("bar", main_chart(rows, WORDS["trial"]), ("README.en.md", "docs/evaluation.md")),
        "trial-ko": ("bar", main_chart(rows, WORDS["trial-ko"]), ("README.md",)),
        "workflow": ("svg", workflow_svg(WORKFLOW_WORDS["workflow"]), ("README.en.md",)),
        "workflow-ko": ("svg", workflow_svg(WORKFLOW_WORDS["workflow-ko"]), ("README.md",)),
        "architecture": ("layers", architecture_chart(ARCH_WORDS["architecture"]), ("README.en.md",)),
        "architecture-ko": ("layers", architecture_chart(ARCH_WORDS["architecture-ko"]), ("README.md",)),
        "rounds": ("bar", rounds_chart(rows), ("docs/evaluation.md",)),
    }
    for name, (kind, spec, readers) in charts.items():
        made, canvas, _ = svg_chart.draw_files(kind, spec, ART / f"{name}.svg")
        alt = canvas.describe(320)
        if canvas.warnings:
            raise SystemExit(f"{name}: {canvas.warnings}")
        files.update(made)
        if kind != "svg":
            files[ART / f"{name}.json"] = (json.dumps(spec, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        slot = name[:-3] if name.endswith("-ko") else name
        for page in readers:
            light, dark = (core.relative_url(path, (ROOT / page).parent) for path in made)
            sections[page, slot] = core.picture_html(light, alt, canvas.width, dark=dark)
    last = of_round(rows, MAIN)
    for name, text in (("pages", pages(last)), ("questions", questions(last)), ("repositories", by_repository(last)),
                       ("summary", summary(rows)), ("earlier", earlier_pages(rows))):
        sections["docs/evaluation.md", name] = text
    return files, sections


def numbers(rows):
    """The numbers behind the sentences in the documents."""
    for trial in dict.fromkeys(trial for trial, _ in ROUNDS):
        chosen = of_round(rows, trial)
        for way in {r["way"]: None for r in chosen}:
            gone, every = kept(chosen, way)
            made = {r["page"] for r in chosen if r["way"] == way}
            print(f"{trial}: {way or 'without'}: {len(made)} pages, overall {average(chosen, way):.2f}, "
                  f"facts {average(chosen, way, 'facts'):.2f}, errors {errors(chosen, way):.2f}, "
                  f"changed {gone} of {every} ({100 * gone / every:.1f} %), {minutes(chosen, way):.1f} minutes")
            if way is not PLAIN:
                low, high = interval(chosen, way)
                print("    ahead of pages without md-viz {} of {},".format(*pairs(chosen, way)),
                      f"95 % interval {signed(low)} to {signed(high)}")


def main():
    if sys.argv[1:] == ["--numbers"]:
        numbers(ratings())
        return
    files, sections = build()
    ART.mkdir(parents=True, exist_ok=True)
    core.publish(files)
    for (page, name), text in sections.items():
        core.update_readme_slot(ROOT / page, name, text, append_if_missing=False)
        print(f"{page}: {name}")


if __name__ == "__main__":
    main()
