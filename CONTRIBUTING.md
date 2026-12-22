# Contributing

You need Python 3.9 or later and git. There is nothing to install.

## Run the tests

```sh
python -m unittest discover -s tests          # all tests
python -m unittest tests.test_release_policy  # one file
python tools/planted_faults.py                # breaks the scripts on purpose and lists the faults that no test notices
```

CI runs them on Linux and Windows. A pull request can be merged when the two checks "Verify ..." pass, and they wait for the other jobs. The tests on macOS are a workflow of their own, because GitHub sometimes has no computer for them and cancels the job. Start it again with `gh run rerun RUN --failed`. Another workflow installs the plugin in Claude Code and Codex, in the versions that `tools/agents/package.json` names. One more job compares the Markdown rules of md-viz with the parser markdown-it-py. To run it yourself, install `tests/requirements-markdown.txt` into a virtual environment. CodeQL looks for security problems in the Python code and in the workflows. Once a month Dependabot proposes newer versions of the actions, the agents and the parser.

## How the parts fit together

Everything that users get is in `plugins/md-viz/`. Paths below start at `skills/md-viz/` in that folder.

| Part | Job |
|---|---|
| `SKILL.md` | Tells the agent how to work: read, decide, draw, rework the page, check, report |
| `references/pictures.md` | Every picture type with its keys and an example |
| `references/markdown-patterns.md` | What GitHub draws itself: diagrams, formulas, maps, folded sections |
| `scripts/svg_chart.py` | Draws the pictures as SVG |
| `scripts/svg_canvas.py` | Shared by the picture types and the animation: reading a description, colors, text and labels |
| `scripts/svg_drawing.py` | Reads your own drawing (`--type svg`) and the pictures of a README |
| `scripts/gif_anim.py`, `tree_gen.py`, `badge.py` | Animation, file tree, badge |
| `scripts/readme_check.py` | Checks a finished README |
| `scripts/mdviz_core.py` | Shared: colors, text width, numbers, markers in the README, safe writing, git |
| `scripts/check_env.py` | Tells whether the scripts are complete |

`action.yml` in the top folder runs `readme_check.py` as a GitHub Action, also in other repositories. `.github/readme-check-matcher.json` turns its lines into notes in the pull request, so a new form of these lines needs a change there.

Do not edit these by hand:

- `docs/gallery.md` and `docs/art/gallery/` are made by `python examples/gallery.py`,
- the charts about the comparison and the tables in `docs/evaluation.md` by `python examples/evaluation.py`.

The files `docs/art/readme/before-after*.png` are screenshots of two pages from the comparison. Take new ones when a README shows another page.

`python tools/compare_with_github.py` compares the rule for links to headings with the pages that GitHub makes from 70 README files. It needs the network and the command line tool `gh`, so CI does not run it. Run it after a change of `slug` or `anchors` in `readme_check.py`.

### Where to change something

The four large scripts, from top to bottom. The tests of the first two are in `tests/test_svg_chart.py`, those of the third there and in `tests/test_svg_drawing.py`, those of the last one in `tests/test_readme_check.py`.

| `svg_chart.py` | Go there to change |
|---|---|
| `KEYS`, `check_spec` | the keys of a type |
| `draw_flow` to `draw_hero`, `DRAWERS` | one picture type. Its helpers stand next to it |
| `draw_files`, `main` | names of the files, the options |

| `svg_canvas.py` | Go there to change |
|---|---|
| `check_keys`, `visible` | the messages about a wrong key, and which color stays readable on which background |
| `Canvas` | what every picture has: title, legend, wrapped text, arrows, warnings about text, alt text |
| `spread_labels`, `arrow_routes`, `markdown_table` | the names along an axis, the way of the arrows, the folded table |

| `svg_drawing.py` | Go there to change |
|---|---|
| `recolor` | how the colors of a drawing are found and replaced |
| `css_rules`, `read_drawing`, `Reader` | which text an SVG shows, how large, where and on which color |
| `hard_to_read` | which text can hardly be read |
| `mask_parts`, `Drawing` | `--type svg`: which colors stay, the warnings and the dark version |

| `readme_check.py` | Go there to change |
|---|---|
| `LONG_CODE`, `TALL`, `_INLINE`, `_TAG` | limits, and what counts as a link, a tag or a number |
| `visible_text`, `markdown_only`, `definitions`, `bracketed` | which part of a page is text, code or HTML, and which links it has |
| `slug`, `anchors` | the address of a heading |
| `svg_facts`, `Picture` | how large a picture and its text are on a screen |
| `Page` | the links and pictures of a page, and whether their targets exist on GitHub |
| `check` | the order of all checks |
| `check_unread_links` to `check_shape` | one rule each |
| `old_page`, `contents`, `inline_code`, `linked`, `compare` | `--since`: what the page lost |

## Add a picture type

First name the question of a reader that no present type answers. Then, in `scripts/svg_chart.py`:

1. Add the type with its keys to `KEYS`. Every other key is refused, so a spelling mistake cannot disappear.
2. Write `draw_NAME(c, spec)` and add it to `DRAWERS`. Draw with the methods of `Canvas`. They choose the color of the theme, wrap text and report text that is cut or collides.
3. Fill `c.head` and `c.rows` with the numbers. The alt text and `--table` come from them.
4. Add a section with the keys and one example to `references/pictures.md`, and a line to the table in `SKILL.md`.
5. Add tests: lengths and positions match the numbers, wrong input gives a message and writes no file, long labels stay inside the picture.
6. Run `python examples/gallery.py` and look at the picture in light, in dark and at the width of a phone.

## Rules

- Standard library only, and code that runs on Python 3.9.
- In the scripts, no line over 120 characters and no function over 80 lines. `tests/test_code_form.py` counts them.
- Every picture works on the light and on the dark theme. Text is 18 px or more at a width of 640.
- No silent wrong output. When something does not fit or does not add up, stop with a message or print a warning.
- Write only the files that the user named. Change only the text between the markers.
- No quotas in the skill text, such as "use five alerts". A picture has to answer a question.
- A test has to fail when its cause is missing. For a refusal, check the message and that no file was written.

## A change of the skill text needs a comparison

Whether a new `SKILL.md` leads to better pages cannot be seen in the text. So we compare README files that were made with the old and with the new text, and the judges do not know which is which. The method and the results are in [docs/evaluation.md](docs/evaluation.md). A pull request that changes what the skill tells the agent needs a new comparison there: its ratings in `docs/evaluation/ratings.json`, how each page was made in `docs/evaluation/reports.json`, its name in `ROUNDS` in `examples/evaluation.py`, and there `MAIN` when its numbers replace those of the last one. Push a plan with the bar before the first page is made, as [the last one](docs/evaluation/plan-keep-the-text.md), and keep to it when the result is not what you hoped for. Corrected spelling does not. It only needs the new checksum at the end of `docs/evaluation.md`.

## Release

Releases are made by hand. Published releases and `v*` tags cannot be changed, so check before you publish.

1. On a branch `release/vX.Y.Z`, set the version in the three `plugin.json` files and in `.claude-plugin/marketplace.json`. Then look at each line of `git grep -nF vOLD -- README.md README.ko.md plugins docs/*.md`, where OLD is the last version. Change every address and the name of its link, and the heading of `plugins/md-viz/README.md`. Sentences about the comparison keep the version that was compared.
2. Add the version and its date at the top of `CHANGELOG.md` and its link at the end. The files in the ZIP get this date. Copy `docs/releases/vOLD.md` to `docs/releases/vX.Y.Z.md` and write the new text, with the new version and date also in the parts about the installation and the download. The first line is the title of the release, the rest is the text. For a new minor version, change the table in `SECURITY.md`.
3. Run the tests and `python tools/verify_hosts.py`. It installs the plugin in temporary profiles of the agents on your computer. Write the versions that you have into `tools/agents/package.json` and run `npm install --package-lock-only` in that folder, so that CI uses them too.
4. Open a pull request, wait for all checks, also those on macOS, and merge it. Wait for CI on `main`. When macOS gets no computer again and again, the text of the release has to say that it was not tested there.
5. Tag the merge commit and push the tag: `git tag -a vX.Y.Z -m "md-viz vX.Y.Z"`, then `git push origin vX.Y.Z`. Wait for CI on the tag. Its last job signs the ZIP that it builds.
6. In a clean checkout of the tag, run `python tools/build_release_zip.py --version vX.Y.Z --out dist` and compare the checksum with the one that CI prints for the tag.
7. Publish: `tail -n +3 docs/releases/vX.Y.Z.md | gh release create vX.Y.Z --verify-tag --title "TITLE" --notes-file - dist/md-viz-plugin-X.Y.Z.zip dist/SHA256SUMS.txt`
8. Download both files again and run `sha256sum --check SHA256SUMS.txt`, `gh release verify vX.Y.Z` and the two commands under [Check a release](SECURITY.md#check-a-release).
