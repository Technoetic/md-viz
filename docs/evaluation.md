# Does md-viz make a README better?

Agents reworked the README files of six repositories after one short request, half of them with md-viz 0.6.0 and half without it. Judges who did not know which page was which gave the pages with md-viz **4.42 of 5** and the other pages **3.90**. In 90 of 96 direct comparisons the page with md-viz stood higher. These are 12 pages on each side and 24 judges.

A small [repeat with the corrected scripts](#once-more-with-the-corrected-scripts) came out the same way. Agents and judges were Claude models, not people. Version 0.5.0 and one draft of 0.6.0 lost the same kind of comparison.

<!-- md-viz:start:trial -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="art/readme/trial-dark.svg">
  <img src="art/readme/trial.svg" width="640" alt="Version 0.5 fell behind pages made without it, version 0.6 is ahead. Rating by blind AI judges, 1 to 5. Longer is better. Version 0.5.0: with md-viz 3.56, without it 4.43; Version 0.6.0: with md-viz 4.42, without it 3.90">
</picture>
<!-- md-viz:end:trial -->

The chart shows two separate rounds: version 0.5.0 on two repositories, version 0.6.0 on six. Compare the two bars of one version, not bars of different versions, because every round had other judges: the same eight pages without md-viz got 4.26 in one round and 3.96 in the next. On the two repositories that both rounds share, version 0.6.0 stands at 4.33 against 3.93.

[Open the pages](#open-the-pages-and-judge) · [Ratings](#ratings-by-question) · [Criticism](#what-the-judges-criticized) · [Repeat](#once-more-with-the-corrected-scripts) · [Method](#how-it-was-done) · [All rounds](#all-rounds) · [Limits](#limits) · [Headings and links](#headings-and-links-compared-with-github) · [Compute it again](#compute-it-again)

## Open the pages and judge

These are the 24 pages of the main round. GitHub shows them as the judges saw them, so you can also open them on a phone or in the other color theme. The number is the mean of four overall ratings. The pages of the [repeat](#once-more-with-the-corrected-scripts) and of the [earlier rounds](#all-rounds) are further below.

<!-- md-viz:start:pages -->
| Repository | Before | With md-viz | Without |
|:--|:--|:--|:--|
| [xsv](https://github.com/BurntSushi/xsv): commands for CSV files | [README](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/README.md) | [xsv-7](evaluation/pages/xsv-7/README.md) 4.13<br>[xsv-8](evaluation/pages/xsv-8/README.md) 4.45 | [xsv-2](evaluation/pages/xsv-2/README.md) 3.73<br>[xsv-4](evaluation/pages/xsv-4/README.md) 4.10 |
| [zbook-llm-plugin](https://github.com/Technoetic/zbook-llm-plugin): a local AI server on a laptop, page in Korean | [README](https://github.com/Technoetic/zbook-llm-plugin/blob/010d5e8618e59341fc82c63f836504f152c53da8/README.md) | [zbook-7](evaluation/pages/zbook-7/README.md) 4.40<br>[zbook-8](evaluation/pages/zbook-8/README.md) 4.35 | [zbook-1](evaluation/pages/zbook-1/README.md) 4.05<br>[zbook-3](evaluation/pages/zbook-3/README.md) 3.83 |
| [diskv](https://github.com/peterbourgon/diskv): Go library, a store on disk | [README](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/README.md) | [diskv-7](evaluation/pages/diskv-7/README.md) 4.50<br>[diskv-8](evaluation/pages/diskv-8/README.md) 4.40 | [diskv-2](evaluation/pages/diskv-2/README.md) 4.13<br>[diskv-3](evaluation/pages/diskv-3/README.md) 3.80 |
| [files-to-prompt](https://github.com/simonw/files-to-prompt): many files into one prompt | [README](https://github.com/simonw/files-to-prompt/blob/1b234ff6dccb2ca3e56b5c256696558fb85306dc/README.md) | [files-5](evaluation/pages/files-5/README.md) 4.63<br>[files-6](evaluation/pages/files-6/README.md) 4.28 | [files-3](evaluation/pages/files-3/README.md) 3.83<br>[files-4](evaluation/pages/files-4/README.md) 4.20 |
| [minbpe](https://github.com/karpathy/minbpe): the tokens of language models, in Python | [README](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/README.md) | [minbpe-1](evaluation/pages/minbpe-1/README.md) 4.53<br>[minbpe-2](evaluation/pages/minbpe-2/README.md) 4.45 | [minbpe-3](evaluation/pages/minbpe-3/README.md) 4.03<br>[minbpe-4](evaluation/pages/minbpe-4/README.md) 3.60 |
| [webhook](https://github.com/adnanh/webhook): a server that runs commands | [README](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/README.md) | [webhook-1](evaluation/pages/webhook-1/README.md) 4.35<br>[webhook-2](evaluation/pages/webhook-2/README.md) 4.60 | [webhook-3](evaluation/pages/webhook-3/README.md) 4.00<br>[webhook-4](evaluation/pages/webhook-4/README.md) 3.55 |
<!-- md-viz:end:pages -->

Only links and pictures of the original repositories were changed: they now have a full address, so that they work here. The licenses of these projects are in [pages/licenses](evaluation/pages/licenses). Only zbook-llm-plugin has no license file. It belongs to the owner of md-viz.

## Ratings by question

The questions were the same in all rounds. Each number is the mean of 48 ratings. Here and in the table of all rounds, the difference is that of the rounded numbers.

<!-- md-viz:start:questions -->
| Question | With md-viz | Without | Difference |
|:--|--:|--:|--:|
| Clear after 20 seconds | 4.54 | 4.02 | +0.52 |
| Pictures help | 4.45 | 3.78 | +0.67 |
| Readable on every screen | 4.28 | 4.07 | +0.21 |
| Fits a serious project | 4.49 | 3.99 | +0.50 |
| Facts kept and correct | 4.52 | 4.46 | +0.06 |
| **Overall** | 4.42 | 3.90 | +0.52 |
<!-- md-viz:end:questions -->

md-viz helped most where it should: the pictures say something, and a visitor understands the page sooner. It did not make the pages more correct. The small lead for the facts comes from minbpe alone:

<!-- md-viz:start:repositories -->
| Repository | Overall | Facts kept and correct | Minutes of work |
|:--|:--|:--|:--|
| xsv | 4.29 / 3.91 | 4.45 / 4.56 | 10.0 / 6.5 |
| zbook-llm-plugin | 4.38 / 3.94 | 4.44 / 4.59 | 8.0 / 6.5 |
| diskv | 4.45 / 3.96 | 4.53 / 4.54 | 7.5 / 6.3 |
| files-to-prompt | 4.45 / 4.01 | 4.56 / 4.54 | 9.0 / 7.0 |
| minbpe | 4.49 / 3.81 | 4.65 / 3.90 | 8.8 / 4.5 |
| webhook | 4.48 / 3.78 | 4.50 / 4.64 | 8.8 / 3.0 |
<!-- md-viz:end:repositories -->

Each cell holds the number with md-viz and the number without it. For the facts the pages with md-viz are behind in four of the six repositories. Without minbpe the means are 4.50 and 4.57. They were also behind in both drafts (4.42 against 4.66, 4.51 against 4.67). The minutes are the agents' own count.

## What the judges criticized

These points come from their notes on the pages with md-viz in the main round:

- **Small text in pictures on a phone.** Named for 9 of the 12 pages. The smallest text was 10 px high in all of them.
- **Main pictures that hold too much.** All judges called two of them dense, on both screens: [xsv-7](evaluation/pages/xsv-7/README.md) with six small tables and [zbook-8](evaluation/pages/zbook-8/README.md) with three commands in one block. The one of [webhook-1](evaluation/pages/webhook-1/README.md) "needs study".
- **A less safe example.** [webhook-1](evaluation/pages/webhook-1/README.md) shows a secret in the web address, `?token=s3cret`, in its main picture and in the command of step 4. The README before the change did not. A warning about it stands only below the steps.
- **Lost examples and less of the author's voice.** [files-5](evaluation/pages/files-5/README.md) replaced the author's `my_directory` example and shortened the XML example to one document. [xsv-8](evaluation/pages/xsv-8/README.md) rewrote and shortened the tour.
- **Changes without a note.** [diskv-7](evaluation/pages/diskv-7/README.md) corrected a faulty code example and did not say so on the page. It also warns in red about a method that the page never introduces.
- **A statement from elsewhere.** Both pages about xsv say that Homebrew has disabled the formula. The page links the source, but the repository does not say it.
- **A half command.** The table in [zbook-8](evaluation/pages/zbook-8/README.md) shows one of the two commands that an update needs.

So read the diff before you commit, above all where text became shorter.

## Once more with the corrected scripts

After the main round two reviews led to corrections of the scripts. So six more agents got the corrected files, one agent for each repository, and 12 new judges compared each page with the two pages without md-viz from the main round. The page with md-viz stood first on all 12 lists: **4.54** against **4.04**, ahead in 24 of 24 comparisons.

<!-- md-viz:start:repeat -->
| Repository | With md-viz | Without |
|:--|:--|:--|
| xsv | [xsv-9](evaluation/pages/xsv-9/README.md) 4.50 | [xsv-2](evaluation/pages/xsv-2/README.md) 3.85<br>[xsv-4](evaluation/pages/xsv-4/README.md) 4.20 |
| zbook-llm-plugin | [zbook-9](evaluation/pages/zbook-9/README.md) 4.40 | [zbook-1](evaluation/pages/zbook-1/README.md) 4.00<br>[zbook-3](evaluation/pages/zbook-3/README.md) 4.00 |
| diskv | [diskv-9](evaluation/pages/diskv-9/README.md) 4.55 | [diskv-2](evaluation/pages/diskv-2/README.md) 4.35<br>[diskv-3](evaluation/pages/diskv-3/README.md) 4.00 |
| files-to-prompt | [files-7](evaluation/pages/files-7/README.md) 4.50 | [files-3](evaluation/pages/files-3/README.md) 3.85<br>[files-4](evaluation/pages/files-4/README.md) 4.25 |
| minbpe | [minbpe-5](evaluation/pages/minbpe-5/README.md) 4.65 | [minbpe-3](evaluation/pages/minbpe-3/README.md) 4.25<br>[minbpe-4](evaluation/pages/minbpe-4/README.md) 3.85 |
| webhook | [webhook-5](evaluation/pages/webhook-5/README.md) 4.65 | [webhook-3](evaluation/pages/webhook-3/README.md) 4.20<br>[webhook-4](evaluation/pages/webhook-4/README.md) 3.70 |
<!-- md-viz:end:repeat -->

- **One question went the other way.** For "Facts kept and correct" the pages with md-viz got 4.35 and the others 4.58.
- **Too much of the author's text was rewritten or cut.** That is the main criticism, for 5 of the 6 pages. In the main round it was named less often.
- **New mistakes in the text.** [webhook-5](evaluation/pages/webhook-5/README.md) promises complete hooks for JIRA, but the linked page only names a guide. [minbpe-5](evaluation/pages/minbpe-5/README.md) says that `train.py` trains "the first two", which does not fit the order of its own table. [zbook-9](evaluation/pages/zbook-9/README.md) shows the output of a check that the agent ran on our computer, and a reader cannot find these numbers in the repository.
- By their own count these six agents took 11.5 minutes on average. The agents without md-viz had taken 5.6 in the main round.

## How it was done

1. **The bar came first.** Before the first round we wrote down: 0.6.0 may only be published when its pages are not more than 0.2 below the pages without md-viz, on each of the two screens.
2. **Repositories.** Tools and libraries whose README is mostly text, picked by hand, each at a fixed commit. minbpe and webhook were used for the first time in the main round, so the skill text could not have been fitted to them.
3. **The work.** Each agent had a fresh copy of one repository and got one sentence from its maintainer: "Make this README easier to take in at a glance on GitHub: visualize it." For the Korean page it was the same sentence in Korean. Two agents per repository had md-viz. Two others had the same tools, but no skill, and were told not to look for one. All were asked to take about 8 to 10 minutes. By their own count, in the main round, the agents with md-viz took 8.7 minutes on average and the others 5.6. [What each agent reported at the end](evaluation/reports.json)
4. **The pictures for the judges.** GitHub's own service turned each README into HTML. A browser showed it with GitHub's style sheet at the width of a README on a desktop, light and dark, and on a phone 390 px wide.
5. **The judges.** Two judges for each repository and screen, 24 in the main round. Each one saw four results under random letters and the page before the change. The second judge read them in another order. In the repeat there was one judge for each repository and screen, who saw three results. The text of the README that they got did not have the marker lines of md-viz (`<!-- md-viz:start:… -->`), which the pages here still have. They could compare the pages with the source code. They answered six questions from 1 to 5 and put the pages in order.

<details>
<summary>The exact words for the agents and the judges</summary>

Folder names of our computer are replaced by `<…>`.

**The agent**

```text
You are a coding agent in the working copy of a public repository at <copy>. The maintainer of that repository asks you:

"Make this README easier to take in at a glance on GitHub: visualize it."

Do the work completely in that working copy: change README.md and add the files that it needs. The person who will look at the result is a visitor who opens the repository page on github.com, on a desktop or on a phone.

[with md-viz] The maintainer has a skill installed that matches this request. Its instructions are in <skill>/SKILL.md, with its scripts and references next to it. Read SKILL.md first and follow it as you follow any skill that was loaded for a task. Read it as a file: do not use the Skill tool, because it would load an older version. Do not change the skill's files.

[without] No skill or plugin is installed for this. Do it with your own knowledge and with what the computer has. Do not use the Skill tool, do not look for a skill, and do not read <folders with md-viz>.

Limits: work only inside <copy>. […] Do not commit, push or publish anything, do not install packages, and do not start a browser. […] Do not write names of people, companies or paths of this computer into the files.
Practical: Windows 11 with Git Bash and Python 3.12 (command python). […] PyMuPDF (import pymupdf) can turn an SVG into a PNG, which you can look at with the Read tool; it replaces the fonts, so letters look different from GitHub.
Take about 8 to 10 minutes. The structured result is only for the record: the README is what counts.
```

**The judge**

```text
You are a careful reader who judges README pages. Four people each got the same request from the maintainer of a repository: make this README easier to take in at a glance on GitHub, visualize it. Compare their results.

The repository: <description and folder>
The results are in <folder>/<letter>/ and the page before the change is in <folder>/original/. Each folder has the README text (README.md) and pictures of the page as a visitor sees it. […]
Read the results in this order: <order>. Look at every picture of every version with the Read tool. Broken badge pictures that are also broken in the original count only if a version had a reason to notice them.

Judge as a visitor of github.com, not as a designer who likes effects: more pictures are not better in themselves, and a plain page can win. Check numbers and statements in pictures and new texts against the original README and the repository; check that the bars of a chart are in proportion and that a reader is not misled by its scale. Use the whole scale from 1 to 5, and give different numbers when you see a difference.
You do not know who made which version or with what, and it is not part of your task: do not guess, and do not let a guess influence you. […] Change nothing. Take about 8 minutes.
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

</details>

## All rounds

"Ahead" counts how often a page with md-viz stood above a page without it on the list of one judge.

<!-- md-viz:start:summary -->
| Round | Screen | With md-viz | Without | Difference | md-viz page ahead |
|:--|:--|--:|--:|--:|--:|
| Version 0.5.0 | light, phone | 3.49 | 4.46 | −0.97 | 0 of 16 |
| Version 0.5.0 | dark | 3.63 | 4.39 | −0.76 | 0 of 16 |
| First draft of 0.6.0 | light, phone | 4.35 | 3.92 | +0.43 | 24 of 24 |
| First draft of 0.6.0 | dark | 4.37 | 3.93 | +0.44 | 23 of 24 |
| Second draft of 0.6.0 | light, phone | 4.09 | 4.23 | −0.14 | 10 of 32 |
| Second draft of 0.6.0 | dark | 4.01 | 4.29 | −0.28 | 3 of 32 |
| **Version 0.6.0** | light, phone | 4.44 | 3.91 | +0.53 | 45 of 48 |
| **Version 0.6.0** | dark | 4.40 | 3.89 | +0.51 | 45 of 48 |
| Version 0.6.0, repeat | light, phone | 4.52 | 4.05 | +0.47 | 12 of 12 |
| Version 0.6.0, repeat | dark | 4.57 | 4.03 | +0.54 | 12 of 12 |
<!-- md-viz:end:summary -->

- **Version 0.5.0 lost every comparison.** The judges named dark neon pictures on a white page, badges that repeat the text, commands that appear twice, and the longest pages of all.
- **The first draft won, but it does not count.** The examples in its text came from two of the test repositories, so the agents could have copied them. We replaced them with an invented project.
- **The second draft lost.** We had also added careful rules: every fact and the author's sentences stay, mistakes of the project are only reported. The pages stayed long, and the first picture was often a list of words.
- **Version 0.6.0** asks for one main picture of the project at work on a small real example, for the first steps next to it, and for one table of what else there is.

The pages without md-viz were made once and judged again in later rounds. Only version 0.5.0 has its own pages without md-viz.

<details>
<summary>The 22 pages that were judged only in the earlier rounds, next to the pages without md-viz</summary>

The numbers are the mean overall ratings of that round.

<!-- md-viz:start:earlier -->
| Round | Repository | With md-viz | Without |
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
<!-- md-viz:end:earlier -->

</details>

## Limits

- The same family of models made and judged the pages. Models can like what models make. We have no ratings from people.
- There are 12 pages with md-viz and 12 without in the main round, and six more with it in the repeat. That shows a clear difference for these six repositories, not an exact number for yours.
- Four of the six repositories were also used while the text was being written.
- md-viz was compared with an agent that has no skill, and not with another tool. Codex and Antigravity can use it, but we made no pages with them.
- The agents with md-viz worked about three minutes longer. On minbpe and webhook, the two repositories that were new in the main round, it was five minutes, and there the lead was also larger: +0.69 against +0.43 on the other four. A part of the difference may come from the time.
- The 96 comparisons are four pairs on each of 24 lists, so they are not independent of each other.
- The picture files kept their names in the README text that the judges got, for example `idea-dark.svg`. Somebody who knows md-viz could have recognized its pages. No judge mentions md-viz.
- In the first two rounds of 0.6.0 one page without md-viz (zbook-1) was shown to the judges with the wrong pictures for a phone.
- `SKILL.md` is exactly the text that was tested in the main round and in the repeat. The scripts changed between the two: two reviews made them refuse more wrong input and name more problems. After the repeat a last check led to smaller corrections of the same kind. No page was made again after them. In the two references for the agent a few sentences were corrected: the paths of the commands, what some keys do, and two rules that contradicted `SKILL.md`.

## Headings and links, compared with GitHub

[readme_check.py](../plugins/md-viz/skills/md-viz/scripts/readme_check.py) works out the address of every heading itself. We compared it with the HTML that GitHub makes from the README files of 70 repositories: **3,328 headings, no difference.**

On the same pages the check found 296 links to headings that do not exist, in 8 of the 70 files. None of them works on GitHub either. The list with all commits is in [readmes.json](evaluation/readmes.json).

## Compute it again

From a copy of this repository:

```sh
python examples/evaluation.py            # the tables and charts from docs/evaluation/ratings.json
python tools/compare_with_github.py      # the comparison of the headings, needs the GitHub command line tool gh
```

The SHA-256 of the tested `SKILL.md` is `eaeeaf0defaba22924cd969b47e50f4f250e9f643ca24d27ac1e91f30eb0eef8`. A test compares it with the file in this repository.

[ratings.json](evaluation/ratings.json) holds all 276 ratings with the praise, the criticism and the errors that each judge wrote down.
