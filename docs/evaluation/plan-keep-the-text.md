# Plan of the second test for version 0.7.0: "Keep the text"

Written on 23 December 2026, after the [first test](plan-0.7.0.md) and before any page of this one was made. The commit that added this file shows it. The results are in [evaluation.md](../evaluation.md).

## What the first test showed

The draft of `SKILL.md` that keeps every sentence of the author missed its bar, so `SKILL.md` stays as it is in 0.6.0.

| Pages of the first test | Overall rating | Facts kept and correct | Sentences reworded or gone |
|:--|--:|--:|--:|
| 16 with the draft of 0.7.0 | 4.14 | 4.63 | 1.8 % |
| 8 with 0.6.0 | 4.48 | 4.33 | 65 % |
| 16 without md-viz | 3.96 | 4.50 | 11.5 % |

Point 2 of the bar allowed a difference of 0.1 between the first two lines. It was 0.35. The other three points held.

## The question

`SKILL.md` puts the words of the user above its own rules, and the README of 0.6.0 says: if the words of the page should stay, add "Keep the text" to the request. Nobody measured whether that works and what it costs. This test does.

## What will be done

1. **Skill:** the `SKILL.md` of 0.6.0 without a change (SHA-256 `eaeeaf0defaba22924cd969b47e50f4f250e9f643ca24d27ac1e91f30eb0eef8`) and the other files of that release.
2. **Request:** the same as in all earlier rounds and one more sentence: "Keep the text." For the page in Korean it is "본문은 그대로 둬."
3. **Pages:** two new ones for each of the eight repositories of the first test. Limits and model (Claude Opus 5.6) are the same.
4. **Judges:** 32 new ones, two for each repository and screen, with the same questions. Each one sees five pages under random letters: the two new ones, and from the first test the page of 0.6.0 and the two without md-viz. Nobody tells the judges about the additional sentence.
5. **Counting:** `readme_check.py` of version 0.6.0 counts the sentences.

## The bar

The README of 0.7.0 recommends "Keep the text" only when all three hold:

1. Over all 16 new pages, at most 5 % of the author's sentences are reworded or gone.
2. On each of the two screens, the mean overall rating of the new pages is not below that of the pages without md-viz.
3. For "Facts kept and correct" their mean is not below that of the pages without md-viz.

When one of them fails, the README names the result and does not recommend the sentence. The results are published in both cases.
