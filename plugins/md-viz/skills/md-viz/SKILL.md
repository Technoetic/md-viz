---
name: md-viz
description: "Make a GitHub README easier to understand: pictures drawn from the repository's real facts and numbers (process, structure, comparison, trend), a clearer page around them, and a check of links, dark theme and phone size. Use it to visualize, illustrate or improve a README or another Markdown page on GitHub, or to update its charts, badges and file tree. README를 그림으로 이해하기 쉽게 만들거나, README의 차트·구조도·배지·파일 목록을 새로 만들고 갱신할 때 사용한다. Python 표준 라이브러리만 쓴다."
---

# md-viz

**Goal: a person who opens the page for the first time understands within 20 seconds what the project does, whether it is for them and how to start.** A page gets there by showing the right thing early. More pictures do not help by themselves. **The words of the page belong to its author:** you add pictures and put things in order, you do not write the page again.

Work on the file the user names. Without a name, use the `README.md` of the repository. Write in the language of that page. What the user asks for ("only Mermaid", "no badges", "write it shorter") comes before everything below.

`SCRIPTS` below is the folder `scripts/` next to this file. The scripts need Python 3.9 or later and nothing else. Run them from the repository of the README. Where there is no `python`, the command is `python3`.

## 1. Read before you draw

- Read the README, the code behind its main claims, the examples, the tests and the measured results. When it is safe and quick, run the tool on a small example and keep the real output. Times, sizes and paths of your own computer do not go onto the page.
- Note the facts you will show and where each one comes from (file and line, or the command). Do not invent numbers, features, users or states. When two sources disagree, show neither as certain and tell the user. What you learned somewhere else goes into your report, not onto the page.
- Compare the examples on the page with the code. What you can prove wrong, such as an output that the tool does not print, you correct on the page and name in your report. What you cannot check from here, such as whether a package source still works, stays as it is and goes into the report.

## 2. Build the first two screens

A visitor decides here. Put in this order:

1. **The name and one or two plain sentences**: what it does and for whom, in the author's words when the page has such sentences. The rest of the old opening moves below the first steps. A fact that decides at once ("no longer maintained", "needs a running server") follows as an alert.
2. **The main picture.** It answers "what does it do?".
3. **The first steps**: at most four numbered steps from nothing to the result in the picture. The command or the lines of code behind the picture are one of them, or stand directly below the picture, ready to copy. A link to them is not enough. Be as careful as the author: no password in an address, no first half of two commands that belong together.
4. **What else there is.** With more than about four commands, options or features: one table "You want | You use", every row with a link to its section. It stands before long code, not after it.

On a page longer than three screens, one line with links to the main sections follows the picture.

## 3. Choose the pictures

One to three for a whole README, each for a question that text answers worse. When nothing needs a picture, make none and say so.

**The main picture shows the project at work on one small real example.** Take the example from the page or from the tests before you make one up. Sentences in boxes are not a picture. Draw it yourself as an SVG and start from the example in [references/pictures.md](references/pictures.md#your-own-drawing).

| The project | The picture |
|---|---|
| converts or changes something | the same three to six items before and after |
| selects, filters or groups | all items; those left out are gray, with the reason |
| has commands or options that do different things | one small sketch for each of the two to four that people need most, always on the same example |
| connects programs | who calls, this project, what it reaches, in the order of one request |
| stores or arranges something | the folders, rows or records that come out |

- An item has the same color everywhere in the picture. Color means nothing else there.
- Shapes instead of words: a table as a grid, folders as a tree, a duration as a length, a text as the text itself.
- Commands, options and file names look the way the reader must type them.

For numbers and plain structure the script has ready types:

| Question of the reader | What answers it |
|---|---|
| Which one is faster, smaller, better? | `bar`. Highlight the one to notice and say "shorter is better" |
| How much is left after each step? | `flow`, with real amounts and a few real output lines |
| How did it develop? | `line` |
| Which parts are there and which one uses which? | `layers`; Mermaid `flowchart` when lines cross |
| Who talks to whom, in which order? Which states? | Mermaid `sequenceDiagram`, `stateDiagram-v2` |
| Where is it? | A `geojson` map |
| Where do I find the code? | `tree_gen.py`, two levels, with descriptions of the folders that matter |
| Which value, option, exit code or version exactly? | A table. For errors and exit codes with a column "What to do" |

Other types: `kpi`, `timeline`, `heatmap`, `waterfall`, `sankey`, `donut`, `radar`, `hero`. A banner that only repeats the project name helps nobody.

- One idea, at most about seven elements, at most 450 high. Text of 20 px for what carries the idea, 18 px for the rest: on a phone all of it is about half as large. A tall diagram for one yes-or-no question is worse than a sentence.
- **The title of a chart is its message**: "The new parser needs a quarter of the time", not "Benchmark". It must hold for everything in the picture. When the sentence above it already says so, leave the title out (`"show_title": false`).
- Do not change names, scale or order to make a picture nicer. Mark an example that is not measured as an example.

## 4. Make the files

Every type with its keys and an example: [references/pictures.md](references/pictures.md). GitHub's own diagrams, formulas, maps and folded sections: [references/markdown-patterns.md](references/markdown-patterns.md).

```sh
python SCRIPTS/svg_chart.py --type svg --spec docs/idea.svg --out docs/idea.svg --readme README.md --slot idea
python SCRIPTS/svg_chart.py --type bar --spec docs/time.json --out docs/time.svg --readme README.md --slot time
```

Each command writes a light and a dark file and puts a `<picture>` with alt text between `<!-- md-viz:start:idea -->` and `<!-- md-viz:end:idea -->`. Put the two marker lines where the picture belongs; without them it is added at the end. A second run changes only the text between the markers. `--alt` replaces the alt text, `--link` makes the picture clickable, `--table "All values"` adds the numbers as a folded table.

- **Read the warnings and look at both files** before you go on. Text that is too small for a phone, leaves its box or lies on other text needs fewer words, not a smaller font.
- `tree_gen.py --root . --max-depth 2 --roles roles.json --readme README.md --slot files` lists what git tracks. Read the list before it is published: names can give away more than you want.
- `badge.py license MIT docs/license.svg` draws a badge. Use badges for facts that people look for (version, license, supported versions), at most one row. Remove badges whose picture does not load.
- `gif_anim.py` animates steps. Use it only when the order is the message.
- The default colors are GitHub's own. Use `--theme neon` only when the user asks for a loud look.

## 5. Put the rest in order and keep its words

New on the page are the pictures, the first steps and the table. Everything else is the author's: it gets a better place, not other words.

- **Every sentence stays as it is**: what the author claims, explains, warns, jokes and thanks, also when you would say it shorter or better. Move it below the heading where a reader looks for it.
- **Every example stays as it is**: commands, code and output. The author's first and smallest example stays the first one. An example of yours comes next to it, not in its place.
- **The page gets shorter by folding.** Long output, long lists of options, background and rare cases go into `<details>` without a change. The summary line tells the result ("All 23 commands", "Raw times of the 9 runs"). What is not folded is in the end not longer than the old page. Never fold the first example, what everybody needs for the start, or what prevents damage.
- **Say it once.** Build your tables from the author's sentences. A list, or a paragraph with three or more conditions, becomes a table with the same words in its cells; then the list can go and nothing is lost.
- **Change or take out a sentence only when** you can prove it wrong, when it has a typing mistake, or when the picture or table right next to it says all of it. Each one goes into your report with the reason.
- Headings that other pages may link to, badges that load, and the license note stay.
- For what you add: tables have two or three columns with short code in the first one. Nothing stands side by side, because a phone shows it too small. A command and its output share one code block. At most two alerts on a page. No emoji in headings, no rows of slogans, no centered text, no adjectives instead of facts.

When the user asks for a shorter or a new text, write it: shorten words, not facts. Commands, links, exact numbers, warnings and license notes stay, if need be in a folded section.

## 6. Check

```sh
python SCRIPTS/readme_check.py README.md --since HEAD
```

- Correct all errors. Read each warning and correct it, or know why it does not matter here.
- `--since HEAD` compares the page with the last commit. It lists the headings, links, numbers, options and lines of code that are gone, and it counts the sentences that are reworded or gone. `--json` names each of these sentences. Put it back, unless section 5 gives you a reason. More than one sentence in ten is too much when nobody asked for a new text.
- Read the page from top to bottom as a visitor: what do I know after 20 seconds, is anything said twice, what could be folded? If a browser is at hand, look at the page in light, in dark and 390 px wide.

## 7. Report

Tell the user in a few lines: what a visitor now sees first, which pictures were made and where their numbers come from, each sentence, example or badge that you changed or took out and why, what you could not check, and the paths of the new files. Do not claim that the page was seen on GitHub unless it was.

## Limits

The scripts write only the files you name, load nothing from the network and install nothing. Commit, push or publish only when the user asks. Use an external renderer (PlantUML, D2, Graphviz, Matplotlib and others) only when the user names it; `check_env.py --engines` shows which ones exist on this computer.
