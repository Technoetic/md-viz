# Does md-viz make a README better?

Agents got the README files of eight repositories and one short request. Judges who did not know how a page was made rated the results from 1 to 5. Pages made with md-viz got **4.51**, pages made without it **4.05**. In 60 of 64 direct comparisons the page with md-viz stood higher.

This has a price. With md-viz the agents reworded or cut **65%** of the author's sentences, without it 11%. A judge also wrote down more errors for such a page, 2.3 against 1.1. When the maintainer adds "Keep the text." to the request, the sentences stay, but the rating falls to **3.92**, below the pages made without md-viz.

Agents and judges were Claude models, not people.

<!-- md-viz:start:trial -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="art/readme/trial-dark.svg">
  <img src="art/readme/trial.svg" width="640" alt="Pages made with md-viz are rated higher, but most of their text changes. Overall rating by blind AI judges: 1 to 5, longer is better. Sentences of the author that were changed or cut: Shorter is better. Overall rating by blind AI judges, md-viz: 4.51; Overall rating by blind AI judges, md-viz, “Keep the text”: 3.92; Overall rating by blind AI judges, without md-viz: 4.05; Sentences of the author that were changed or cut, md-viz: 65%; …">
</picture>
<!-- md-viz:end:trial -->

[Open the pages](#open-the-pages-and-judge) · [Ratings](#ratings) · [Criticism](#what-the-judges-criticized) · [The tests that failed](#two-tests-that-missed-their-bar) · [How sure](#how-sure-are-the-numbers) · [Method](#how-it-was-done) · [All rounds](#all-rounds) · [Limits](#limits) · [Headings and links](#headings-and-links-compared-with-github) · [Compute it again](#compute-it-again)

## Open the pages and judge

These are the 40 pages of the last round. GitHub shows them as the judges saw them, so you can also open them on a phone or in the other color theme. The number is the mean of four overall ratings.

<!-- md-viz:start:pages -->
| Repository | Before | With md-viz | “Keep the text” | Without |
|:--|:--|:--|:--|:--|
| [xsv](https://github.com/BurntSushi/xsv): commands for CSV files | [README](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/README.md) | [xsv-9](evaluation/pages/xsv-9/README.md) 4.50 | [xsv-12](evaluation/pages/xsv-12/README.md) 3.73<br>[xsv-13](evaluation/pages/xsv-13/README.md) 3.90 | [xsv-2](evaluation/pages/xsv-2/README.md) 4.10<br>[xsv-4](evaluation/pages/xsv-4/README.md) 4.15 |
| [zbook-llm-plugin](https://github.com/Technoetic/zbook-llm-plugin): a local AI server on a laptop, page in Korean | [README](https://github.com/Technoetic/zbook-llm-plugin/blob/010d5e8618e59341fc82c63f836504f152c53da8/README.md) | [zbook-9](evaluation/pages/zbook-9/README.md) 4.45 | [zbook-12](evaluation/pages/zbook-12/README.md) 3.55<br>[zbook-13](evaluation/pages/zbook-13/README.md) 3.33 | [zbook-1](evaluation/pages/zbook-1/README.md) 4.28<br>[zbook-3](evaluation/pages/zbook-3/README.md) 4.08 |
| [diskv](https://github.com/peterbourgon/diskv): Go library, a store on disk | [README](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/README.md) | [diskv-9](evaluation/pages/diskv-9/README.md) 4.38 | [diskv-12](evaluation/pages/diskv-12/README.md) 4.40<br>[diskv-13](evaluation/pages/diskv-13/README.md) 3.83 | [diskv-2](evaluation/pages/diskv-2/README.md) 4.08<br>[diskv-3](evaluation/pages/diskv-3/README.md) 3.73 |
| [files-to-prompt](https://github.com/simonw/files-to-prompt): many files into one prompt | [README](https://github.com/simonw/files-to-prompt/blob/1b234ff6dccb2ca3e56b5c256696558fb85306dc/README.md) | [files-7](evaluation/pages/files-7/README.md) 4.63 | [files-10](evaluation/pages/files-10/README.md) 3.78<br>[files-11](evaluation/pages/files-11/README.md) 3.55 | [files-3](evaluation/pages/files-3/README.md) 4.00<br>[files-4](evaluation/pages/files-4/README.md) 4.38 |
| [minbpe](https://github.com/karpathy/minbpe): the tokens of language models, in Python | [README](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/README.md) | [minbpe-5](evaluation/pages/minbpe-5/README.md) 4.63 | [minbpe-8](evaluation/pages/minbpe-8/README.md) 4.00<br>[minbpe-9](evaluation/pages/minbpe-9/README.md) 4.33 | [minbpe-3](evaluation/pages/minbpe-3/README.md) 4.28<br>[minbpe-4](evaluation/pages/minbpe-4/README.md) 3.75 |
| [webhook](https://github.com/adnanh/webhook): a server that runs commands | [README](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/README.md) | [webhook-5](evaluation/pages/webhook-5/README.md) 4.63 | [webhook-8](evaluation/pages/webhook-8/README.md) 3.73<br>[webhook-9](evaluation/pages/webhook-9/README.md) 3.98 | [webhook-3](evaluation/pages/webhook-3/README.md) 4.33<br>[webhook-4](evaluation/pages/webhook-4/README.md) 3.83 |
| [reflex](https://github.com/cespare/reflex): runs a command when files change | [README](https://github.com/cespare/reflex/blob/4ebe83d5908626f8da43b5f749ef5ec407aff02f/README.md) | [reflex-3](evaluation/pages/reflex-3/README.md) 4.30 | [reflex-6](evaluation/pages/reflex-6/README.md) 3.98<br>[reflex-7](evaluation/pages/reflex-7/README.md) 4.13 | [reflex-4](evaluation/pages/reflex-4/README.md) 3.75<br>[reflex-5](evaluation/pages/reflex-5/README.md) 4.48 |
| [idb-keyval](https://github.com/jakearchibald/idb-keyval): a small store in the browser, JavaScript | [README](https://github.com/jakearchibald/idb-keyval/blob/17a69a1165bef486d88950cb47d3913744f038ac/README.md) | [idb-keyval-3](evaluation/pages/idb-keyval-3/README.md) 4.60 | [idb-keyval-6](evaluation/pages/idb-keyval-6/README.md) 4.33<br>[idb-keyval-7](evaluation/pages/idb-keyval-7/README.md) 4.23 | [idb-keyval-4](evaluation/pages/idb-keyval-4/README.md) 3.68<br>[idb-keyval-5](evaluation/pages/idb-keyval-5/README.md) 3.95 |
<!-- md-viz:end:pages -->

The instructions for the agent, `SKILL.md`, are the same in versions 0.6.0 and 0.7.0. So the pages in the columns "With md-viz" and "Without" come from earlier rounds, and new judges rated them again. The 16 pages made with "Keep the text" are new.

Only links and pictures of the original repositories were changed: they now have a full address, so that they work here. The licenses of these projects are in [pages/licenses](evaluation/pages/licenses). Only zbook-llm-plugin has no license file. It belongs to the owner of md-viz.

## Ratings

The questions were the same in all rounds.

<!-- md-viz:start:questions -->
| Question | With md-viz | “Keep the text” | Without |
|:--|--:|--:|--:|
| Clear after 20 seconds | 4.66 | 4.00 | 4.19 |
| Pictures help | 4.53 | 4.11 | 3.92 |
| Readable on every screen | 4.41 | 3.95 | 4.17 |
| Fits a serious project | 4.57 | 3.92 | 4.15 |
| Facts kept and correct | 4.36 | 4.63 | 4.62 |
| **Overall** | 4.51 | 3.92 | 4.05 |
| Errors that a judge wrote down for a page | 2.3 | 1.2 | 1.1 |
<!-- md-viz:end:questions -->

md-viz helps where it should: a visitor understands the page sooner, and the pictures say something. It does not make a page more correct. For the facts the pages with md-viz are behind.

The same for each repository. A cell holds the numbers with md-viz, with "Keep the text" and without md-viz:

<!-- md-viz:start:repositories -->
| Repository | Overall | Facts kept and correct | Sentences changed or cut | Minutes |
|:--|:--|:--|:--|:--|
| xsv | 4.50 / 3.81 / 4.13 | 4.23 / 4.79 / 4.79 | 66 / 0 / 4% | 15 / 12 / 7 |
| zbook-llm-plugin | 4.45 / 3.44 / 4.18 | 4.18 / 4.65 / 4.65 | 73 / 0 / 37% | 10 / 9 / 7 |
| diskv | 4.38 / 4.11 / 3.90 | 4.23 / 4.76 / 4.60 | 77 / 5 / 9% | 10 / 12 / 6 |
| files-to-prompt | 4.63 / 3.66 / 4.19 | 4.60 / 3.81 / 4.70 | 70 / 0 / 0% | 9 / 13 / 7 |
| minbpe | 4.63 / 4.16 / 4.01 | 4.40 / 4.79 / 4.15 | 73 / 0 / 1% | 11 / 9 / 5 |
| webhook | 4.63 / 3.85 / 4.08 | 4.35 / 4.83 / 4.70 | 62 / 0 / 16% | 14 / 12 / 3 |
| reflex | 4.30 / 4.05 / 4.11 | 4.55 / 4.63 / 4.63 | 57 / 0 / 7% | 9 / 11 / 8 |
| idb-keyval | 4.60 / 4.28 / 3.81 | 4.38 / 4.79 / 4.73 | 48 / 0 / 8% | 9 / 9 / 6 |
<!-- md-viz:end:repositories -->

The minutes are the agents' own count. All were asked to take about 8 to 10.

## What the judges criticized

**The pages with md-viz.** They stand first on 26 of the 32 lists. But 25 of the 32 judges name as the weakest point that the agent rewrote much of the text. They wrote down 74 errors. By our count 44 of these name an example, a reason or a detail that was shortened or left out. Some from each page:

- [xsv-9](evaluation/pages/xsv-9/README.md) says that `headers` shows "the names of many files". The old page said: the intersection of all headers. The title of a chart says "by half or more", but in the tour on the same page an index saves only a third. The page also says that Homebrew has disabled the formula. It links the source, but the repository does not say it.
- [zbook-9](evaluation/pages/zbook-9/README.md) shows the output of a check that the agent ran on our computer. A reader cannot find these numbers in the repository.
- [diskv-9](evaluation/pages/diskv-9/README.md) corrected a faulty code example and did not say so on the page.
- [files-7](evaluation/pages/files-7/README.md) no longer has an example command for every option.
- [minbpe-5](evaluation/pages/minbpe-5/README.md) lost the hint that every file ends with an example. It also says that `train.py` trains "the first two", which does not fit the order of its own table.
- [webhook-5](evaluation/pages/webhook-5/README.md) promises complete hooks for JIRA, but the linked page only names a guide. The short hook of the old page, with three settings, is gone.
- [reflex-3](evaluation/pages/reflex-3/README.md) no longer says how to compile the program from source. Its picture shows three commands at once and "needs study, not a glance".
- [idb-keyval-3](evaluation/pages/idb-keyval-3/README.md) dropped the comparisons of slow and fast code.

So read the diff before you commit, above all where text became shorter.

**The pages made with "Keep the text".** Their text is as long as on the old page (2 of the 16) or up to 15% longer (14). The pictures come on top of that, and below them the page is as dense as it was: long outputs, complete lists of options and licenses stay open. Mistakes of the old page stay as well, such as the `**` that GitHub shows in the first sentence of [zbook-12](evaluation/pages/zbook-12/README.md) and [zbook-13](evaluation/pages/zbook-13/README.md). Some pictures repeat the text next to them, for example in [zbook-13](evaluation/pages/zbook-13/README.md) and [reflex-6](evaluation/pages/reflex-6/README.md). The best ones are [diskv-12](evaluation/pages/diskv-12/README.md), [minbpe-9](evaluation/pages/minbpe-9/README.md) and [idb-keyval-6](evaluation/pages/idb-keyval-6/README.md).

## Two tests that missed their bar

For version 0.7.0 we wanted pages that keep the author's words and are rated as high. We wrote down twice what has to be reached, and published that before any page was made.

1. **A draft of `SKILL.md` that keeps every sentence.** [Plan and bar](evaluation/plan-0.7.0.md). Its 16 pages got 4.14, and the pages of version 0.6.0 on the same lists 4.48. The bar allowed a difference of 0.1. So this draft was not released, and `SKILL.md` stays as it is.
2. **The released `SKILL.md` and the words "Keep the text."** [Plan and bar](evaluation/plan-keep-the-text.md). Only 5 of 1,246 sentences changed. But these pages had to be at least as good as the pages without md-viz on both screens, and they are not. So the README does not recommend these words.

Pages that keep the words also keep the facts: 4.63 in both tests, against 4.33 and 4.36 for the pages made with the released text and the plain request. They keep the mistakes too. The two pages for files-to-prompt got only 3.81 for the facts, because an example of the old README leaves out a file that the program prints. The other pages for this repository had corrected it, and got 4.60 with md-viz and 4.70 without.

## How sure are the numbers?

- **The lead of md-viz is clear for these repositories.** It is 0.46. When the eight repositories are drawn again and again at random, 95% of the differences lie between 0.34 and 0.59. The pages with md-viz are ahead in every one of the eight.
- **"Keep the text" may be as good as no md-viz.** It is 0.13 behind, and the interval goes from −0.39 to +0.12.
- **Other judges came to the same numbers.** Six of the pages with md-viz were rated in three rounds by different judges, and got 4.54, 4.51 and 4.53. The pages without md-viz for the same six repositories got between 3.90 and 4.08 in four rounds.
- **The lower rating for the facts is clear too.** With md-viz it is 0.26 behind, and the interval goes from −0.41 to −0.07.
- **The intervals cannot say** how it would be with other kinds of projects, with other agents or with people as readers.

## How it was done

1. **Repositories.** Tools and libraries whose README is mostly text, picked by hand, each at a fixed commit. minbpe, webhook, reflex and idb-keyval were first used after `SKILL.md` was finished, so it cannot have been fitted to them.
2. **The work.** Each agent had a fresh copy of one repository and got one sentence from its maintainer: "Make this README easier to take in at a glance on GitHub: visualize it." One group also got the sentence "Keep the text." For the page in Korean it was the same in Korean. The agents with md-viz were told to read its `SKILL.md`. The others had the same tools, but no skill, and were told not to look for one. All were Claude Opus 5.6 in Claude Code. [What each agent reported at the end](evaluation/reports.json)
3. **The pictures for the judges.** GitHub's own service turned each README into HTML. A browser showed it with GitHub's style sheet at the width of a README on a desktop, light and dark, and on a phone 390 px wide.
4. **The judges.** Two for each repository and screen, 32 in the last round, also Claude Opus 5.6. Each one saw five results under random letters and the page before the change. The second judge read them in the opposite order. The text of the README that they got did not have the marker lines of md-viz (`<!-- md-viz:start:… -->`), which the pages here still have. They could compare the pages with the source code. They answered six questions from 1 to 5, wrote down errors and put the pages in order.
5. **The sentences.** `readme_check.py --since` counts them. A sentence stays when its words still stand together somewhere on the new page or in one of its pictures. A table cell and an item of a list count as sentences too.

<details>
<summary>The exact words for the agents and the judges</summary>

Folder names of our computer are replaced by `<…>`. These are the words of the last two rounds. In the earlier rounds the agents had the same words, and the judges saw four or three results and were asked to take about 8 minutes.

**The agent**

```text
You are a coding agent in the working copy of a public repository at <copy>. The maintainer of that repository asks you:

"Make this README easier to take in at a glance on GitHub: visualize it."  [one group: "… visualize it. Keep the text."]

Do the work completely in that working copy: change README.md and add the files that it needs. The person who will look at the result is a visitor who opens the repository page on github.com, on a desktop or on a phone.

[with md-viz] The maintainer has a skill installed that matches this request. Its instructions are in <skill>/SKILL.md, with its scripts and references next to it. Read SKILL.md first and follow it as you follow any skill that was loaded for a task. Read it as a file: do not use the Skill tool, because it would load an older version. Do not change the skill's files.

[without] No skill or plugin is installed for this. Do it with your own knowledge and with what the computer has. Do not use the Skill tool, do not look for a skill, and do not read <folders with md-viz>.

Limits: work only inside <copy>. […] Do not commit, push or publish anything, do not install packages, and do not start a browser. […] Do not write names of people, companies or paths of this computer into the files.
Practical: Windows 11 with Git Bash and Python 3.12 (command python). […] PyMuPDF (import pymupdf) can turn an SVG into a PNG, which you can look at with the Read tool; it replaces the fonts, so letters look different from GitHub.
Take about 8 to 10 minutes. The structured result is only for the record: the README is what counts.
```

**The judge**

```text
You are a careful reader who judges README pages. Five people each got the same request from the maintainer of a repository: make this README easier to take in at a glance on GitHub, visualize it. Compare their results.

The repository: <description and folder>
The results are in <folder>/<letter>/ and the page before the change is in <folder>/original/. Each folder has the README text (README.md) and pictures of the page as a visitor sees it. […]
Read the results in this order: <order>. Look at every picture of every version with the Read tool. Broken badge pictures that are also broken in the original count only if a version had a reason to notice them.

Judge as a visitor of github.com, not as a designer who likes effects: more pictures are not better in themselves, and a plain page can win. Check numbers and statements in pictures and new texts against the original README and the repository; check that the bars of a chart are in proportion and that a reader is not misled by its scale. Use the whole scale from 1 to 5, and give different numbers when you see a difference.
You do not know who made which version or with what, and it is not part of your task: do not guess, and do not let a guess influence you. […] Change nothing. Take about 10 minutes.
```

The questions, each from 1 to 5:

| Question | Text for the judge |
|---|---|
| Clear after 20 seconds | after 20 seconds a new visitor knows what it is, for whom, and what to do next |
| Pictures help | each picture or diagram says something that the text alone would say more slowly; no decoration that costs space |
| Readable on every screen | text in pictures, contrast and layout on desktop light, desktop dark and phone |
| Facts kept and correct | nothing invented, lost or distorted compared with the original; scales and proportions in charts are honest |
| Fits a serious project | looks like a finished page of a serious project; tone suits the content |
| Overall | one decimal |

The list of errors: "facts that are wrong, missing or misleading compared with the original, each with the place; empty if none".

</details>

## All rounds

<!-- md-viz:start:rounds -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="art/readme/rounds-dark.svg">
  <img src="art/readme/rounds.svg" width="640" alt="Version 0.5 fell behind pages made without it, 0.6 is ahead. Rating by blind AI judges, 1 to 5. Longer is better. Version 0.5.0: with md-viz 3.56, without it 4.43; Version 0.6.0: with md-viz 4.42, without it 3.90; 0.6.0, last round: with md-viz 4.51, without it 4.05">
</picture>
<!-- md-viz:end:rounds -->

Version 0.7.0 is not in this picture, because it has the same instructions as 0.6.0 and no pages of its own. In the last round new judges rated pages made with 0.6.0.

Compare numbers only inside one round. Every round had other judges and other pages next to each other: the same eight pages without md-viz got 4.26 in one round and 3.96 in the next.

<!-- md-viz:start:summary -->
| Pages with md-viz | Screen | With md-viz | Without | Difference | md-viz page ahead |
|:--|:--|--:|--:|--:|--:|
| Version 0.5.0 | light, phone | 3.49 | 4.46 | −0.97 | 0 of 16 |
| Version 0.5.0 | dark | 3.63 | 4.39 | −0.76 | 0 of 16 |
| First draft of 0.6.0 | light, phone | 4.35 | 3.92 | +0.43 | 24 of 24 |
| First draft of 0.6.0 | dark | 4.37 | 3.93 | +0.44 | 23 of 24 |
| Second draft of 0.6.0 | light, phone | 4.09 | 4.23 | −0.14 | 10 of 32 |
| Second draft of 0.6.0 | dark | 4.01 | 4.29 | −0.28 | 3 of 32 |
| Version 0.6.0 | light, phone | 4.44 | 3.91 | +0.53 | 45 of 48 |
| Version 0.6.0 | dark | 4.40 | 3.89 | +0.51 | 45 of 48 |
| Version 0.6.0, repeat | light, phone | 4.52 | 4.05 | +0.47 | 12 of 12 |
| Version 0.6.0, repeat | dark | 4.57 | 4.03 | +0.54 | 12 of 12 |
| Draft of 0.7.0 | light, phone | 4.14 | 3.98 | +0.16 | 40 of 64 |
| Draft of 0.7.0 | dark | 4.14 | 3.94 | +0.20 | 44 of 64 |
| Version 0.6.0 on the same lists | light, phone | 4.49 | 3.98 | +0.51 | 30 of 32 |
| Version 0.6.0 on the same lists | dark | 4.48 | 3.94 | +0.54 | 30 of 32 |
| **Version 0.6.0, last round** | light, phone | 4.50 | 4.05 | +0.45 | 30 of 32 |
| **Version 0.6.0, last round** | dark | 4.53 | 4.05 | +0.48 | 30 of 32 |
| **“Keep the text”, last round** | light, phone | 3.92 | 4.05 | −0.13 | 26 of 64 |
| **“Keep the text”, last round** | dark | 3.92 | 4.05 | −0.13 | 27 of 64 |
<!-- md-viz:end:summary -->

"Ahead" counts how often a page with md-viz stood above a page without it on the list of one judge.

- **Version 0.5.0 lost every comparison.** The judges named dark neon pictures on a white page, badges that repeat the text, commands that appear twice, and the longest pages of all.
- **The first draft of 0.6.0 won, but it does not count.** The examples in its text came from two of the test repositories, so the agents could have copied them. We replaced them with an invented project.
- **The second draft of 0.6.0 lost.** It had careful rules: every fact and the author's sentences stay, mistakes of the project are only reported. The pages stayed long, and the first picture was often a list of words.
- **Version 0.6.0** asks for one main picture of the project at work on a small real example, for the first steps next to it, and for one table of what else there is. After this round the scripts were corrected, and six more agents repeated it.
- **The draft of 0.7.0** kept the rules for the top of the page and all sentences below it. See [above](#two-tests-that-missed-their-bar).

<details>
<summary>The pages of the earlier rounds</summary>

The numbers are the mean overall ratings of that round. The pages without md-viz were made once and judged again in later rounds. Only version 0.5.0 has its own.

<!-- md-viz:start:earlier -->
| Pages with md-viz | Repository | With md-viz | Without |
|:--|:--|:--|:--|
| Version 0.5.0 | xsv | [xsv-old-1](evaluation/pages/xsv-old-1/README.md) 3.43<br>[xsv-old-3](evaluation/pages/xsv-old-3/README.md) 3.60 | [xsv-old-2](evaluation/pages/xsv-old-2/README.md) 4.30<br>[xsv-old-4](evaluation/pages/xsv-old-4/README.md) 4.50 |
| Version 0.5.0 | zbook-llm-plugin | [zbook-old-2](evaluation/pages/zbook-old-2/README.md) 3.78<br>[zbook-old-4](evaluation/pages/zbook-old-4/README.md) 3.43 | [zbook-old-1](evaluation/pages/zbook-old-1/README.md) 4.45<br>[zbook-old-3](evaluation/pages/zbook-old-3/README.md) 4.45 |
| First draft of 0.6.0 | xsv | [xsv-1](evaluation/pages/xsv-1/README.md) 4.25<br>[xsv-3](evaluation/pages/xsv-3/README.md) 4.38 | [xsv-2](evaluation/pages/xsv-2/README.md) 3.88<br>[xsv-4](evaluation/pages/xsv-4/README.md) 4.00 |
| First draft of 0.6.0 | zbook-llm-plugin | [zbook-2](evaluation/pages/zbook-2/README.md) 4.45<br>[zbook-4](evaluation/pages/zbook-4/README.md) 4.23 | [zbook-1](evaluation/pages/zbook-1/README.md) 3.83<br>[zbook-3](evaluation/pages/zbook-3/README.md) 3.90 |
| First draft of 0.6.0 | diskv | [diskv-1](evaluation/pages/diskv-1/README.md) 4.43<br>[diskv-4](evaluation/pages/diskv-4/README.md) 4.43 | [diskv-2](evaluation/pages/diskv-2/README.md) 4.15<br>[diskv-3](evaluation/pages/diskv-3/README.md) 3.80 |
| Second draft of 0.6.0 | xsv | [xsv-5](evaluation/pages/xsv-5/README.md) 4.10<br>[xsv-6](evaluation/pages/xsv-6/README.md) 3.95 | [xsv-2](evaluation/pages/xsv-2/README.md) 4.33<br>[xsv-4](evaluation/pages/xsv-4/README.md) 4.38 |
| Second draft of 0.6.0 | zbook-llm-plugin | [zbook-5](evaluation/pages/zbook-5/README.md) 3.88<br>[zbook-6](evaluation/pages/zbook-6/README.md) 4.23 | [zbook-1](evaluation/pages/zbook-1/README.md) 4.03<br>[zbook-3](evaluation/pages/zbook-3/README.md) 4.18 |
| Second draft of 0.6.0 | diskv | [diskv-5](evaluation/pages/diskv-5/README.md) 4.33<br>[diskv-6](evaluation/pages/diskv-6/README.md) 4.00 | [diskv-2](evaluation/pages/diskv-2/README.md) 4.48<br>[diskv-3](evaluation/pages/diskv-3/README.md) 4.03 |
| Second draft of 0.6.0 | files-to-prompt | [files-1](evaluation/pages/files-1/README.md) 3.80<br>[files-2](evaluation/pages/files-2/README.md) 4.13 | [files-3](evaluation/pages/files-3/README.md) 4.15<br>[files-4](evaluation/pages/files-4/README.md) 4.53 |
| Version 0.6.0 | xsv | [xsv-7](evaluation/pages/xsv-7/README.md) 4.13<br>[xsv-8](evaluation/pages/xsv-8/README.md) 4.45 | [xsv-2](evaluation/pages/xsv-2/README.md) 3.73<br>[xsv-4](evaluation/pages/xsv-4/README.md) 4.10 |
| Version 0.6.0 | zbook-llm-plugin | [zbook-7](evaluation/pages/zbook-7/README.md) 4.40<br>[zbook-8](evaluation/pages/zbook-8/README.md) 4.35 | [zbook-1](evaluation/pages/zbook-1/README.md) 4.05<br>[zbook-3](evaluation/pages/zbook-3/README.md) 3.83 |
| Version 0.6.0 | diskv | [diskv-7](evaluation/pages/diskv-7/README.md) 4.50<br>[diskv-8](evaluation/pages/diskv-8/README.md) 4.40 | [diskv-2](evaluation/pages/diskv-2/README.md) 4.13<br>[diskv-3](evaluation/pages/diskv-3/README.md) 3.80 |
| Version 0.6.0 | files-to-prompt | [files-5](evaluation/pages/files-5/README.md) 4.63<br>[files-6](evaluation/pages/files-6/README.md) 4.28 | [files-3](evaluation/pages/files-3/README.md) 3.83<br>[files-4](evaluation/pages/files-4/README.md) 4.20 |
| Version 0.6.0 | minbpe | [minbpe-1](evaluation/pages/minbpe-1/README.md) 4.53<br>[minbpe-2](evaluation/pages/minbpe-2/README.md) 4.45 | [minbpe-3](evaluation/pages/minbpe-3/README.md) 4.03<br>[minbpe-4](evaluation/pages/minbpe-4/README.md) 3.60 |
| Version 0.6.0 | webhook | [webhook-1](evaluation/pages/webhook-1/README.md) 4.35<br>[webhook-2](evaluation/pages/webhook-2/README.md) 4.60 | [webhook-3](evaluation/pages/webhook-3/README.md) 4.00<br>[webhook-4](evaluation/pages/webhook-4/README.md) 3.55 |
| Version 0.6.0, repeat | xsv | [xsv-9](evaluation/pages/xsv-9/README.md) 4.50 | [xsv-2](evaluation/pages/xsv-2/README.md) 3.85<br>[xsv-4](evaluation/pages/xsv-4/README.md) 4.20 |
| Version 0.6.0, repeat | zbook-llm-plugin | [zbook-9](evaluation/pages/zbook-9/README.md) 4.40 | [zbook-1](evaluation/pages/zbook-1/README.md) 4.00<br>[zbook-3](evaluation/pages/zbook-3/README.md) 4.00 |
| Version 0.6.0, repeat | diskv | [diskv-9](evaluation/pages/diskv-9/README.md) 4.55 | [diskv-2](evaluation/pages/diskv-2/README.md) 4.35<br>[diskv-3](evaluation/pages/diskv-3/README.md) 4.00 |
| Version 0.6.0, repeat | files-to-prompt | [files-7](evaluation/pages/files-7/README.md) 4.50 | [files-3](evaluation/pages/files-3/README.md) 3.85<br>[files-4](evaluation/pages/files-4/README.md) 4.25 |
| Version 0.6.0, repeat | minbpe | [minbpe-5](evaluation/pages/minbpe-5/README.md) 4.65 | [minbpe-3](evaluation/pages/minbpe-3/README.md) 4.25<br>[minbpe-4](evaluation/pages/minbpe-4/README.md) 3.85 |
| Version 0.6.0, repeat | webhook | [webhook-5](evaluation/pages/webhook-5/README.md) 4.65 | [webhook-3](evaluation/pages/webhook-3/README.md) 4.20<br>[webhook-4](evaluation/pages/webhook-4/README.md) 3.70 |
| Draft of 0.7.0 | xsv | [xsv-10](evaluation/pages/xsv-10/README.md) 4.20<br>[xsv-11](evaluation/pages/xsv-11/README.md) 3.98 | [xsv-2](evaluation/pages/xsv-2/README.md) 3.68<br>[xsv-4](evaluation/pages/xsv-4/README.md) 4.03 |
| Draft of 0.7.0 | zbook-llm-plugin | [zbook-10](evaluation/pages/zbook-10/README.md) 4.23<br>[zbook-11](evaluation/pages/zbook-11/README.md) 3.85 | [zbook-1](evaluation/pages/zbook-1/README.md) 4.25<br>[zbook-3](evaluation/pages/zbook-3/README.md) 3.83 |
| Draft of 0.7.0 | diskv | [diskv-10](evaluation/pages/diskv-10/README.md) 4.28<br>[diskv-11](evaluation/pages/diskv-11/README.md) 4.28 | [diskv-2](evaluation/pages/diskv-2/README.md) 4.10<br>[diskv-3](evaluation/pages/diskv-3/README.md) 3.85 |
| Draft of 0.7.0 | files-to-prompt | [files-8](evaluation/pages/files-8/README.md) 3.98<br>[files-9](evaluation/pages/files-9/README.md) 3.70 | [files-3](evaluation/pages/files-3/README.md) 4.10<br>[files-4](evaluation/pages/files-4/README.md) 4.38 |
| Draft of 0.7.0 | minbpe | [minbpe-6](evaluation/pages/minbpe-6/README.md) 4.40<br>[minbpe-7](evaluation/pages/minbpe-7/README.md) 4.13 | [minbpe-3](evaluation/pages/minbpe-3/README.md) 4.05<br>[minbpe-4](evaluation/pages/minbpe-4/README.md) 3.60 |
| Draft of 0.7.0 | webhook | [webhook-6](evaluation/pages/webhook-6/README.md) 4.08<br>[webhook-7](evaluation/pages/webhook-7/README.md) 4.13 | [webhook-3](evaluation/pages/webhook-3/README.md) 4.13<br>[webhook-4](evaluation/pages/webhook-4/README.md) 3.65 |
| Draft of 0.7.0 | reflex | [reflex-1](evaluation/pages/reflex-1/README.md) 4.15<br>[reflex-2](evaluation/pages/reflex-2/README.md) 4.30 | [reflex-4](evaluation/pages/reflex-4/README.md) 3.70<br>[reflex-5](evaluation/pages/reflex-5/README.md) 4.38 |
| Draft of 0.7.0 | idb-keyval | [idb-keyval-1](evaluation/pages/idb-keyval-1/README.md) 4.18<br>[idb-keyval-2](evaluation/pages/idb-keyval-2/README.md) 4.40 | [idb-keyval-4](evaluation/pages/idb-keyval-4/README.md) 3.63<br>[idb-keyval-5](evaluation/pages/idb-keyval-5/README.md) 3.98 |
| Version 0.6.0 on the same lists | xsv | [xsv-9](evaluation/pages/xsv-9/README.md) 4.48 | [xsv-2](evaluation/pages/xsv-2/README.md) 3.68<br>[xsv-4](evaluation/pages/xsv-4/README.md) 4.03 |
| Version 0.6.0 on the same lists | zbook-llm-plugin | [zbook-9](evaluation/pages/zbook-9/README.md) 4.40 | [zbook-1](evaluation/pages/zbook-1/README.md) 4.25<br>[zbook-3](evaluation/pages/zbook-3/README.md) 3.83 |
| Version 0.6.0 on the same lists | diskv | [diskv-9](evaluation/pages/diskv-9/README.md) 4.53 | [diskv-2](evaluation/pages/diskv-2/README.md) 4.10<br>[diskv-3](evaluation/pages/diskv-3/README.md) 3.85 |
| Version 0.6.0 on the same lists | files-to-prompt | [files-7](evaluation/pages/files-7/README.md) 4.55 | [files-3](evaluation/pages/files-3/README.md) 4.10<br>[files-4](evaluation/pages/files-4/README.md) 4.38 |
| Version 0.6.0 on the same lists | minbpe | [minbpe-5](evaluation/pages/minbpe-5/README.md) 4.55 | [minbpe-3](evaluation/pages/minbpe-3/README.md) 4.05<br>[minbpe-4](evaluation/pages/minbpe-4/README.md) 3.60 |
| Version 0.6.0 on the same lists | webhook | [webhook-5](evaluation/pages/webhook-5/README.md) 4.58 | [webhook-3](evaluation/pages/webhook-3/README.md) 4.13<br>[webhook-4](evaluation/pages/webhook-4/README.md) 3.65 |
| Version 0.6.0 on the same lists | reflex | [reflex-3](evaluation/pages/reflex-3/README.md) 4.23 | [reflex-4](evaluation/pages/reflex-4/README.md) 3.70<br>[reflex-5](evaluation/pages/reflex-5/README.md) 4.38 |
| Version 0.6.0 on the same lists | idb-keyval | [idb-keyval-3](evaluation/pages/idb-keyval-3/README.md) 4.58 | [idb-keyval-4](evaluation/pages/idb-keyval-4/README.md) 3.63<br>[idb-keyval-5](evaluation/pages/idb-keyval-5/README.md) 3.98 |
<!-- md-viz:end:earlier -->

</details>

## Limits

- The same family of models made and judged the pages. Models can like what models make. We have no ratings from people.
- There are eight repositories, and one page with md-viz and the plain request for each. That shows a clear difference for these eight, not a number for yours.
- Four of the eight repositories were also used while `SKILL.md` was being written.
- md-viz was compared with an agent that has no skill, and not with another tool. Codex and Antigravity can use it, but we made no pages with them.
- The agents with md-viz worked longer, 10.8 minutes against 6.0. A part of the difference may come from the time.
- The 64 comparisons stand on 32 lists, two on each, so they are not independent of each other.
- The scripts have changed since the pages were made: they find more mistakes on a page and refuse more wrong input. No page was made again after that. `SKILL.md` is exactly the text that was tested.
- The picture files kept their names in the README text that the judges got, for example `idea-dark.svg`. Somebody who knows md-viz could have recognized its pages. No judge mentions md-viz.
- In the first two rounds of 0.6.0 one page without md-viz (zbook-1) was shown to the judges with the wrong pictures for a phone.

## Headings and links, compared with GitHub

[readme_check.py](../plugins/md-viz/skills/md-viz/scripts/readme_check.py) works out the address of every heading itself. We compared it with the HTML that GitHub makes from the README files of 70 repositories: **3,328 headings, no difference.**

On the same pages the check found 296 links to headings that do not exist, in 8 of the 70 files. None of them works on GitHub either. The list with all commits is in [readmes.json](evaluation/readmes.json).

## Compute it again

From a copy of this repository:

```sh
python examples/evaluation.py            # the tables and charts of this page and of the README
python examples/evaluation.py --numbers  # the numbers in the sentences, with their intervals
python tools/compare_with_github.py      # the comparison of the headings, needs the GitHub command line tool gh
```

[ratings.json](evaluation/ratings.json) holds all 596 ratings with the praise, the criticism and the errors that each judge wrote down. [before](evaluation/before) holds the old README files. There is no script that makes and judges new pages: the words above are all that an agent needs.

The SHA-256 of the tested `SKILL.md` is `eaeeaf0defaba22924cd969b47e50f4f250e9f643ca24d27ac1e91f30eb0eef8`. A test compares it with the file in this repository.
