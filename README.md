# md-viz

**English** · [한국어](README.ko.md)

md-viz is a skill for Claude Code, Codex and Antigravity that makes a GitHub README easier to understand. Your agent reads the repository, draws one to three pictures from its real facts, reworks the page around them and checks the result.

<!-- md-viz:start:idea -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/art/readme/before-after-dark.svg">
  <img src="docs/art/readme/before-after.svg" width="640" alt="One request turns a page of text into a page that shows the idea first. Before: the README of files-to-prompt holds only text and commands. After one request it starts with a command and a picture: main.py, todo.md and util.py become one prompt. A table of the options follows">
</picture>
<!-- md-viz:end:idea -->

This is a real result, the best rated of 12 pages. Open the page of [files-to-prompt](https://github.com/simonw/files-to-prompt) [before](https://github.com/simonw/files-to-prompt/blob/1b234ff6dccb2ca3e56b5c256696558fb85306dc/README.md) and [after](docs/evaluation/pages/files-5/README.md) and compare. The [page with the lowest rating](docs/evaluation/pages/xsv-7/README.md) is there too. [All pages of our test](docs/evaluation.md#open-the-pages-and-judge) · [All types of pictures](docs/gallery.md)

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
agy plugin install https://github.com/Technoetic/md-viz/tree/v0.6.0/plugins/md-viz
```

Then start a new session in your repository and ask:

```text
Make this README easier to take in at a glance on GitHub: visualize it.
```

To name the skill yourself, type <kbd>/md-viz:md-viz</kbd> in Claude Code, <kbd>$md-viz:md-viz</kbd> in Codex or <kbd>/md-viz</kbd> in Antigravity. The agent changes files in your working copy and does not commit. Look at the diff before you do. If the words of the page should stay as they are, add "Keep the text" to the request.

<details>
<summary>See the version, update, stay on one version or remove md-viz</summary>

See whether it is installed, and which version: `claude plugin list`, `codex plugin list` or `agy plugin list`.

Update in **Claude Code**, then start it again:

```sh
claude plugin marketplace update technoetic-md-viz
claude plugin update md-viz@technoetic-md-viz
```

Update in **Codex**:

```sh
codex plugin marketplace upgrade technoetic-md-viz
```

Update in **Antigravity**: run the install command again with the new version in the address.

**Stay on one version:** Claude Code and Codex install what is on the branch `main`. With `Technoetic/md-viz@v0.6.0` in the first command they take this release and keep it. To change the version later, run `claude plugin marketplace remove technoetic-md-viz` or `codex plugin marketplace remove technoetic-md-viz` and install again.

Remove: `claude plugin uninstall md-viz@technoetic-md-viz`, `codex plugin remove md-viz@technoetic-md-viz` or `agy plugin uninstall md-viz`.

</details>

## What you get

- **One main picture.** It shows the project at work on one small real example. The agent draws it for your project, like the one below.
- **Charts and diagrams where they help.** There are [12 types](docs/gallery.md) for comparisons, trends, steps and parts. For sequences, states and maps the agent uses the diagrams that GitHub already has.
- **Light, dark and phone.** Every picture is a pair of SVG files in GitHub's own colors. The text of the charts is still 10 px high on a phone. For a drawing, a warning names every text that gets smaller than 9 px.
- **A page in the right order.** What the project is, its main idea, the first command, then the details. Long output is folded.
- **A list of what is gone.** A script compares the new page with the last commit and names the headings, links, numbers, commands and options that are no longer there. It also counts the sentences that changed. The agent puts back what a reader needs.
- **Pictures that you can change.** A chart comes from a small JSON file in your repository, a drawing is a plain SVG. Change a number and run one command: the light and the dark picture and the text for screen readers are up to date again.

An agent drew this one for [webhook](https://github.com/adnanh/webhook), a server that runs commands ([the whole page](docs/evaluation/pages/webhook-2/README.md)):

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/evaluation/pages/webhook-2/docs/images/idea-dark.svg">
  <img src="docs/evaluation/pages/webhook-2/docs/images/idea.svg" width="640" alt="A push to master runs redeploy.sh with the commit id, a push to dev runs nothing. Two pushes are sent to http://yourserver:9000/hooks/redeploy-webhook. The hook has the rule &quot;only master&quot;. Commit a1b2c3d on master passes and webhook runs redeploy.sh a1b2c3d. Commit e4f5a6b on dev is stopped and no command runs">
</picture>

<details>
<summary>What the agent tells you at the end: its report about files-to-prompt</summary>

> The README now opens with one command and a picture of what it does to a small folder. A second picture shows which files four of the options let in. Both come from real runs. A table lists all options, and the page is 168 lines instead of 271.
>
> Corrected after running the tool:
> - The old example left `temp.log` out of the plain output, but the tool prints it. A new example replaces it.
> - `.md` files get no `markdown` tag with `--markdown`.
> - `find . -mtime -1` also lists folders, so files were added repeatedly. It now has `-type f`.
>
> The "Example" heading is gone, so links to `#example` no longer jump there.
>
> **Before a release:** PyPI uses this README too, and the relative picture paths will probably not load there. Absolute URLs would fix that.
>
> Not checked: the page on GitHub or in a browser, the web links, and the test suite (pytest is not installed here). Nothing is committed. The pictures are in `docs/`: `idea.svg`, `choose.svg` and a dark version of each.

By its own count it had worked for 10 minutes. [The reports about all pages](docs/evaluation/reports.json)

</details>

## Does it help?

Agents reworked the README files of six repositories after the same request: 12 pages with md-viz and 12 without. 24 judges, who did not know which was which, rated the pages as GitHub shows them: on a desktop, on a phone and in the dark theme.

<!-- md-viz:start:trial -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/art/readme/trial-dark.svg">
  <img src="docs/art/readme/trial.svg" width="640" alt="Version 0.5 fell behind pages made without it, version 0.6 is ahead. Rating by blind AI judges, 1 to 5. Longer is better. Version 0.5.0: with md-viz 3.56, without it 4.43; Version 0.6.0: with md-viz 4.42, without it 3.90">
</picture>
<!-- md-viz:end:trial -->

In 90 of 96 direct comparisons the page made with version 0.6.0 stood above the one made without it, and in all 24 of a small repeat with the corrected scripts. The judges' main criticism there: it rewrites and shortens more of the author's text than it was asked to. For "facts kept and correct" its pages were behind, with 4.35 against 4.58. Version 0.5.0 had lost its own test on two of these repositories, and a draft of 0.6.0 had lost too. The agents and the judges were Claude models, not people, so read this as a hint and not as proof. [All 52 pages, all ratings and what the judges criticized](docs/evaluation.md)

## Check any README

The check works without an agent, also on pages that md-viz never touched. In the folder of your project (on macOS and Linux the command may be `python3`):

```sh
git clone --depth 1 --branch v0.6.0 https://github.com/Technoetic/md-viz ../md-viz
python ../md-viz/plugins/md-viz/skills/md-viz/scripts/readme_check.py README.md --since HEAD
```

This is what it says about a page that was rewritten too quickly:

```text
README.md:9: error: The link 'docs/setup.md' does not exist. There is 'Setup.md', and GitHub treats these as different names
README.md:5: warning: On a phone the smallest text of speed.svg is 5.6 px high. Use larger text
README.md:5: warning: speed.svg has no version for the dark theme. Use <picture> with a (prefers-color-scheme: dark) source
README.md: in the version HEAD, but not in this one (line numbers of the old page, --json also names the sentences):
  line 5: heading: Speed
  line 7: number: 1.5767
  line 12: code: brew install slowlog
  reworded or gone: 1 of 1 sentences in 'Speed'
README.md: 1 errors, 2 warnings; checked 1 links, 1 pictures, 0 web addresses (not opened)
```

It ends with 1 when it finds an error. In GitHub Actions these lines run it, and the findings appear at the lines of the pull request:

```yaml
- uses: actions/checkout@v7
- uses: Technoetic/md-viz@v0.6.0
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
python plugins/md-viz/skills/md-viz/scripts/svg_chart.py --type bar --spec docs/art/readme/trial.json --out preview/trial.svg
```

[All types with their keys and an example](plugins/md-viz/skills/md-viz/references/pictures.md) · [Mermaid, formulas, maps and folded sections on GitHub](plugins/md-viz/skills/md-viz/references/markdown-patterns.md)

</details>

## When something else fits better

| You need | Use |
|---|---|
| A sequence, states, arrows that cross | [Mermaid](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams) in the README. md-viz uses it for these too |
| The current state of a build or a version | [shields.io](https://shields.io) or the badge of your CI. A badge of md-viz is a fixed file |
| Statistics with thousands of points | Matplotlib, ggplot2 or Vega-Lite |
| How a program looks while it runs | A screenshot or a terminal recording |
| A first README for a project that has none | A generator such as [readme-ai](https://github.com/eli64s/readme-ai) or an editor such as [readme.so](https://readme.so). md-viz improves a page that is there |
| A hero image and section headers in a style of your own | [beautify-github-readme](https://github.com/oil-oil/beautify-github-readme), another skill for agents. md-viz draws facts and keeps to the colors of GitHub |

## Limits

- The pictures are fixed files: no zoom, no tooltips, no live data.
- Text widths are calculated for the usual system fonts. The page itself appears only on GitHub, so look at it after the push.
- The pages are made for GitHub. PyPI [does not load pictures with a relative address](https://packaging.python.org/en/latest/guides/making-a-pypi-friendly-readme/).
- An agent can still misread a repository. Its report names the source of the numbers. Check them.
- The tests run on Ubuntu with Python 3.9 to 3.14, on Windows and macOS with the oldest and the newest of them.

## Versions, safety and help

- [Version 0.6.0](https://github.com/Technoetic/md-viz/releases/tag/v0.6.0) and [what changed](CHANGELOG.md). You can [check where the file comes from](SECURITY.md#check-a-release) or [build the same one yourself](CONTRIBUTING.md#release).
- The scripts write only the files you name, open no network connection and start no program except `git`. [Report a security problem](SECURITY.md)
- [Ask a question or report a mistake](https://github.com/Technoetic/md-viz/issues/new/choose). A picture that came out wrong is the most useful report. [Help with the code](CONTRIBUTING.md)

[MIT license](LICENSE)
