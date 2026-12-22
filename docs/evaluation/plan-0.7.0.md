# Plan of the test for version 0.7.0

Written on 23 December 2026, before any page was made with the new text. The commit that added this file shows it. The results are in [evaluation.md](../evaluation.md).

## The question

Version 0.6.0 made better rated pages, but it rewrote the author's text. `readme_check.py --since` counts the sentences of the old README that are reworded or gone:

| Pages | Sentences reworded or gone | Overall rating, with md-viz / without |
|:--|:--|:--|
| 12 pages with 0.6.0, main round | 614 of 924 (66 %) | 4.42 / 3.90 |
| 6 pages with 0.6.0, repeat | 318 of 462 (69 %) | 4.54 / 4.04 |
| 12 pages without md-viz | 119 of 924 (13 %) | |
| 8 pages with the second draft of 0.6.0 | 44 of 554 (8 %) | 4.05 / 4.26 |

The second draft had the rule that every sentence stays. It kept them, and its pages lost: they were long, and the first picture was often a list of words. The text of 0.7.0 keeps the rules of 0.6.0 for the first two screens and replaces "shorten the rest of the page" by "put the rest in order and keep its words". Can a page keep the author's words and still be rated as high?

## What will be done

1. **Repositories:** the six of the earlier rounds, and two that were not used before: [reflex](https://github.com/cespare/reflex/tree/4ebe83d5908626f8da43b5f749ef5ec407aff02f), a command line program in Go, and [idb-keyval](https://github.com/jakearchibald/idb-keyval/tree/17a69a1165bef486d88950cb47d3913744f038ac), a library for web pages.
2. **Pages:** two new pages for each of the eight repositories. For reflex and idb-keyval also one page with the released version 0.6.0 and two without md-viz. For the other six the pages of the repeat and the pages without md-viz are used again. Request, limits and model (Claude Opus 5.6) are the same as before.
3. **Judges:** two for each repository and screen, 32 in all, with the same questions as before. Each one sees five pages under random letters: two new ones, one of 0.6.0, two without md-viz. The second judge reads them in the opposite order.
4. **Counting:** `readme_check.py` of the released version 0.6.0 counts the sentences.

## The bar

The new `SKILL.md` is published only when all four hold:

1. On each of the two screens the mean overall rating of the new pages is at most 0.2 below that of the pages without md-viz.
2. Their mean overall rating is at most 0.1 below that of the pages of 0.6.0.
3. For "Facts kept and correct" their mean is above that of the pages of 0.6.0.
4. Over all 16 new pages, at most 15 % of the author's sentences are reworded or gone.

When one of them fails, `SKILL.md` stays as it is in 0.6.0. The results are published in both cases.

The SHA-256 of the `SKILL.md` in this test is `f135391d83173ce1d6a35dc157dd25fc00f257d709b08a6fc26f920e476cf6b5`. Nobody changes it between the test and the release.
