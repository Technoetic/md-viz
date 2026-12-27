# md-viz

[한국어](README.md) · **English**

md-viz is a skill for Claude Code, Codex and Antigravity that makes a GitHub README easier to understand. Your agent reads the repository, draws one to three pictures from its real facts, reworks the page around them and checks the result.

<picture>
  <source media="(prefers-color-scheme: dark) and (max-width: 600px)" srcset="docs/art/readme/before-after-phone-dark.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/art/readme/before-after-dark.png">
  <source media="(max-width: 600px)" srcset="docs/art/readme/before-after-phone.png">
  <img src="docs/art/readme/before-after.png" width="890" alt="The top of the README of files-to-prompt before and after one request. Before, it is text and commands. After, a picture shows which files of a folder go into one text for a language model and which are left out. Links and numbered steps follow">
</picture>

This is the README of [files-to-prompt](https://github.com/simonw/files-to-prompt) as GitHub shows it, [before](https://github.com/simonw/files-to-prompt/blob/1b234ff6dccb2ca3e56b5c256696558fb85306dc/README.md) and [after](docs/evaluation/pages/files-7/README.md) one request. [All pages of our tests, the good and the bad ones](docs/evaluation.md#open-the-pages-and-judge) · [All types of pictures](docs/gallery.md)

[Start](#start) · [What you get](#what-you-get) · [Does it help?](#does-it-help) · [Check any README](#check-any-readme) · [Other tools](#when-something-else-fits-better) · [Limits](#limits)

## Start

You need one of the three agents and Python 3.9 or later. Nothing else gets installed.

**Claude Code**

```sh
claude plugin marketplace add Technoetic/md-viz
claude plugin install md-viz@technoetic-md-viz
```

**Codex**

```sh
codex plugin marketplace add Technoetic/md-viz
codex plugin add md-viz@technoetic-md-viz
```

**Antigravity**

```sh
agy plugin install https://github.com/Technoetic/md-viz/tree/v0.7.0/plugins/md-viz
```

`claude plugin list`, `codex plugin list` or `agy plugin list` shows whether it is there. Then start a new session in your repository and ask:

```text
Make this README easier to take in at a glance on GitHub: visualize it.
```

**The agent also rewrites your text.** In our test it reworded or cut 65% of the old sentences. It changes files in your working copy and does not commit. Look at the diff before you do, and let it put back what you miss.

You can add "Keep the text." to the request. Then almost every sentence stays. But judges rated these pages no higher than pages made without md-viz (3.92 against 4.05), so we do not recommend it.

Claude Code and Codex install what is on the branch `main`. To stay on this release, write `Technoetic/md-viz@v0.7.0` in the first command.

<details>
<summary>Call md-viz by name, update it or remove it</summary>

To name the skill yourself, type <kbd>/md-viz:md-viz</kbd> in Claude Code, <kbd>$md-viz:md-viz</kbd> in Codex or <kbd>/md-viz</kbd> in Antigravity.

Update in **Claude Code**, then start it again:

```sh
claude plugin marketplace update technoetic-md-viz
claude plugin update md-viz@technoetic-md-viz
```

Update in **Codex**:

```sh
codex plugin marketplace upgrade technoetic-md-viz
```

Update in **Antigravity**: run the install command again with the new version in the address. To leave a release that you stay on, run `claude plugin marketplace remove technoetic-md-viz` or `codex plugin marketplace remove technoetic-md-viz` and install again.

Remove: `claude plugin uninstall md-viz@technoetic-md-viz`, `codex plugin remove md-viz@technoetic-md-viz` or `agy plugin uninstall md-viz`.

</details>

## What you get

<!-- md-viz:start:architecture -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/art/readme/architecture-dark.svg">
  <img src="docs/art/readme/architecture.svg" width="640" alt="Agents &amp; GitHub Actions run Python 3.9+ stdlib. Claude Code, Codex, Antigravity, GitHub Actions → md-viz · Python 3.9+ stdlib only (no installs): Draw SVG, Steps &amp; tree, README check → SVG &amp; badges, GIF+PNG &amp; tree, Check report">
</picture>
<!-- md-viz:end:architecture -->

- **One main picture.** It shows the project at work on one small real example. The agent draws it for your project.
- **Charts and diagrams where they help.** There are [12 types](docs/gallery.md) for comparisons, trends, steps and parts. For sequences, states and maps the agent uses the diagrams that GitHub already has.
- **Light, dark and phone.** Every picture is a pair of SVG files in GitHub's own colors. Warnings name text that gets too small on a phone or is hard to read on its background.
- **A page in the right order.** What the project is, its main idea, the first steps, then the details.
- **A list of what is gone.** A script compares the new page with the last commit. It names the headings, links, numbers, commands and sentences that changed or are no longer there.
- **Pictures that you can change.** A chart comes from a small JSON file in your repository, a drawing is a plain SVG. Change a number and run one command: the light and the dark picture and the text for screen readers are up to date again.

## Does it help?

We gave agents the README files of eight repositories and the request above, with and without md-viz. 32 judges who did not know how a page was made rated the 40 results from 1 to 5. Agents and judges were Claude models. The pages with md-viz come from version 0.6.0, which has the same instructions as 0.7.0.

<!-- md-viz:start:trial -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/art/readme/trial-dark.svg">
  <img src="docs/art/readme/trial.svg" width="640" alt="Pages made with md-viz are rated higher, but most of their text changes. Overall rating by blind AI judges: 1 to 5, longer is better. Sentences of the author that were changed or cut: Shorter is better. Overall rating by blind AI judges, md-viz: 4.51; Overall rating by blind AI judges, md-viz, “Keep the text”: 3.92; Overall rating by blind AI judges, without md-viz: 4.05; Sentences of the author that were changed or cut, md-viz: 65%; …">
</picture>
<!-- md-viz:end:trial -->

In 60 of 64 direct comparisons the page with md-viz stood higher than the page without it. The lead is 0.46, with a 95% interval from 0.34 to 0.59.

Other results speak against md-viz. When asked whether the facts are kept and correct, the judges gave 4.36 to pages made with it and 4.62 to pages made without it. A judge wrote down 2.3 errors for a page made with it and 1.1 for a page made without it. More than half of these errors are examples and details that the agent shortened or left out. The agents worked longer, 10.8 minutes against 6.0. No people rated the pages, and version 0.5.0 lost this comparison. [All pages, all ratings and what the judges criticized](docs/evaluation.md)

## Check any README

The check works without an agent, also on pages that md-viz never touched. In the folder of your project (on Windows the command is `python`):

```sh
git clone --depth 1 --branch v0.7.0 https://github.com/Technoetic/md-viz ../md-viz
python3 ../md-viz/plugins/md-viz/skills/md-viz/scripts/readme_check.py README.md --since HEAD
```

This is what it says about a page that was rewritten too quickly:

<!-- md-viz:start:workflow -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/art/readme/workflow-dark.svg">
  <img src="docs/art/readme/workflow.svg" width="640" alt="readme_check.py --since HEAD on the slowlog README catches 1 error, 2 warnings and 3 lost items. Line 5 speed.svg raises 2 warnings (5.6 px on a phone, no dark version), line 9 docs/setup.md raises 1 error (file is Setup.md, exit 1), and --since HEAD lists lost Speed heading, 1.5767, brew install slowlog and 1 of 2 sentences (50%)">
</picture>
<!-- md-viz:end:workflow -->

```text
README.md:9: error: The link 'docs/setup.md' does not exist. There is 'Setup.md', and GitHub treats these as different names
README.md:5: warning: On a phone the smallest text of speed.svg is 5.6 px high. Use larger text
README.md:5: warning: speed.svg has no version for the dark theme. Use <picture> with a (prefers-color-scheme: dark) source
README.md: in the version HEAD, but not in this one (line numbers of the old page, --json also names the sentences):
  line 5: heading: Speed
  line 7: number: 1.5767
  line 12: code: brew install slowlog
  reworded or gone: 1 of 1 sentences in 'Speed'
  reworded or gone in all: 1 of 2 sentences (50 %)
README.md: 1 errors, 2 warnings; checked 1 links, 1 pictures, 0 web addresses (not opened)
```

It ends with 1 when it finds an error. In GitHub Actions these lines run it, and the findings appear at the lines of the pull request:

```yaml
- uses: actions/checkout@v7
- uses: Technoetic/md-viz@v0.7.0
  with:
    files: |
      README.md
      docs/*.md
```

`strict: true` also fails on warnings. The check does not open web addresses, [lychee](https://github.com/lycheeverse/lychee) does. We compared its rule for links to headings with GitHub's own pages: [3,328 headings in 70 README files, no difference](docs/evaluation.md#headings-and-links-compared-with-github).

<details>
<summary>Draw without an agent</summary>

In the folder `../md-viz`, this draws the chart above again, as `preview/trial.svg` and `preview/trial-dark.svg`, and prints the Markdown for the page:

```sh
python3 plugins/md-viz/skills/md-viz/scripts/svg_chart.py --type bar --spec docs/art/readme/trial.json --out preview/trial.svg
```

[All types with their keys and an example](plugins/md-viz/skills/md-viz/references/pictures.md) · [Mermaid, formulas, maps and folded sections on GitHub](plugins/md-viz/skills/md-viz/references/markdown-patterns.md)

</details>

## When something else fits better

| You need | Use |
|---|---|
| A sequence, states, arrows that cross | [Mermaid](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams) in the README. md-viz uses it for these too |
| The current state of a build or a version | [shields.io](https://shields.io) or the badge of your CI |
| How a program looks while it runs | A screenshot or a terminal recording |
| A first README for a project that has none | A generator such as [readme-ai](https://github.com/eli64s/readme-ai) or an editor such as [readme.so](https://readme.so) |
| A hero image and section headers in a style of your own | [beautify-github-readme](https://github.com/oil-oil/beautify-github-readme), another skill for agents |

## Limits

- An agent can misread a repository. Its report names the source of the numbers. Check them.
- The pictures are fixed files: no zoom, no tooltips, no live data.
- Text widths are calculated for the usual system fonts. The page itself appears only on GitHub, so look at it after the push.
- The pages are made for GitHub. PyPI [does not load pictures with a relative address](https://packaging.python.org/en/latest/guides/making-a-pypi-friendly-readme/).

## Versions, safety and help

- [Version 0.7.0](https://github.com/Technoetic/md-viz/releases/tag/v0.7.0) and [what changed](CHANGELOG.md). You can [check where the file comes from](SECURITY.md#check-a-release) or [build the same one yourself](CONTRIBUTING.md#release).
- The scripts write only the files you name, open no network connection and start no program except `git`. The tests run on Ubuntu with Python 3.9 to 3.14, on Windows and macOS with the oldest and the newest of them. [Report a security problem](SECURITY.md)
- [Ask a question or report a mistake](https://github.com/Technoetic/md-viz/issues/new/choose). A picture that came out wrong is the most useful report. [Help with the code](CONTRIBUTING.md)

[MIT license](LICENSE)
