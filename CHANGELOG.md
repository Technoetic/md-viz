# Changelog

What users of md-viz notice. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), the version numbers follow [Semantic Versioning](https://semver.org/). Before 1.0.0 a new minor version may change the look and the options.

## [0.7.0] - 2026-12-23

`SKILL.md`, the instructions for the agent, is the same as in 0.6.0. Two tests of a way to keep more of the author's words [missed the bar](docs/evaluation.md#two-tests-that-missed-their-bar) that we had published before.

### Added

- `readme_check.py` reports links that lead above the folder of the repository. An error when GitHub has no page there, as for `../../docs/setup.md`, a warning when md-viz does not know the page. Links such as `../../issues` and `../../releases` are fine.
- `readme_check.py` warns about pictures with a relative address when `pyproject.toml`, `setup.cfg` or `setup.py` next to the README makes it the description of a package. PyPI does not show such pictures. There is no warning for a program that is no package, for a project that says it is not published, and when `setup.py` writes full addresses into the page.
- `readme_check.py` looks at the first word of a Mermaid diagram and warns when it is no type that it knows, with the closest type. An empty diagram or a type with a wrong capital letter does not work on GitHub, and the message says so.
- `readme_check.py --since` ends with the number and the share of all sentences that are reworded or gone. `--json` has them under `sentences`.
- `readme_check.py` and `svg_chart.py --type svg` warn about text that can hardly be read on what lies behind it (a contrast below 3:1), in the light and in the dark version. They say nothing when they do not know both colors for sure. For your own drawing the warning names the colors in your file, and the one that stays the same in the dark version.
- `svg_chart.py`: `row_name` gives the first column of the table from `--table` a heading.
- [docs/evaluation.md](docs/evaluation.md): two more rounds with two new repositories, how many of the author's sentences each page changed, the errors that the judges counted, 95% intervals, the [plans](docs/evaluation/plan-0.7.0.md) that were published before the tests, and the README files before the change.
- CodeQL looks for security problems in every pull request. Dependabot also proposes new versions of the agents and of the Markdown parser that CI uses.

### Changed

- In `line` and `radar` a series has its name in `label`, and the names along a `line` are `labels`, as in the other types. `name` and `x` still work.
- `--readme` with a name that does not exist stops when it looks like a typing mistake for the `README.md` in the same folder, or when the same name is there in other capital letters. Every other new name makes a new file, as before, and says so.
- The README files are shorter. They show how much text md-viz changes, and two pages as GitHub shows them.
- `svg_chart.py` is now two files. The new `svg_canvas.py` holds what all pictures share.

### Fixed

- `readme_check.py --since` said that the code `./` was gone when it was still on the page.
- `readme_check.py --since` took a whole paragraph in Chinese or Japanese for one sentence.
- An SVG with a thousand groups inside each other stopped `readme_check.py` with an error of Python. Now it names the file and goes on.
- A page with many thousands of `<!--` or `*` without a partner no longer holds up `readme_check.py` for half a minute.

## [0.6.0] - 2026-12-22

### Added

- Picture types `flow` (what goes in, what happens, what comes out) and `layers` (which parts there are and what they use).
- A light and a dark version of every picture. GitHub shows the one that fits the theme of the reader.
- `--type svg` for your own drawing: it makes the dark version and names every text that is too small for a phone, leaves its box or the picture, or lies on other text. Text that is turned, skewed, stretched, on a path or moved by CSS is named too, because its place cannot be checked. The drawing needs a `<title>` or `--alt`.
- `readme_check.py` finds broken links and headings, files that git ignores, pictures without alt text or dark version, text that is too small on a phone, very tall pictures, long open code blocks, tables that repeat a picture and `**` that GitHub shows as stars, as in `**free (0 $)**ware`. It also finds links and Markdown that GitHub shows as plain text (inside HTML, with a space in the address, with a wrong title, or with a name that has no address), links into another repository such as a submodule, and maps that are not valid JSON. The last line says how many Mermaid diagrams, STL models and math blocks it did not check.
- `readme_check.py README.md --since HEAD` lists the headings, links, numbers and code (commands, options, file names) that the last commit had and the page now lacks. It also counts the sentences, table cells and list items that are reworded or gone, and `--json` names them.
- The same check as a GitHub Action, also for people who do not use an agent: `uses: Technoetic/md-viz@v0.6.0` with the inputs `files` and `strict`. It marks the lines in the pull request.
- `svg_chart.py`: several values for each label and several panels in `bar`, `subtitle` and `note` in every type, `"show_title": false`, color names that fit both themes, `--table` for the numbers as a folded table. Without `--alt` the alt text holds the title, the subtitle and the numbers. In `line`, `heatmap` and `bar` with `series`, `null` is a value that was not measured.
- `tree_gen.py`: `--format list` writes links to the files, `--exclude` takes paths and patterns such as `'*.svg'`, `--limit` counts the rest of a long folder in one line, `--fold` folds the result, and `--name` and `--all` are new.
- `gif_anim.py`: title, track names and step names inside the animation, `loops`, `--link` and `--theme`.
- `references/pictures.md` with the keys and an example of every type.
- [docs/evaluation.md](docs/evaluation.md): a blind comparison of README pages made with and without md-viz, with all pages, all ratings and the rounds that were lost.
- Tests on Python 3.9 to 3.14 (Ubuntu) and on the oldest and the newest of them on Windows and macOS. Python 3.9 is the oldest supported version.

### Changed

- **New default look.** Pictures use GitHub's own colors, are 640 wide and have text of 18 px or more, so that they stay readable on a phone. To keep dark pictures, add `--theme neon` to `svg_chart.py` and `gif_anim.py`. It keeps the colors of 0.5.0. The layout is new.
- **One command writes more files.** `svg_chart.py` writes `NAME.svg` and `NAME-dark.svg` and prints a `<picture>` element. `gif_anim.py` writes four files: a GIF and a still PNG for each theme. Commit all of them. With `--theme light`, `dark` or `neon` there is one version.
- **The skill text is new.** The agent first reads the repository, then chooses one to three pictures that answer a question of the reader. It no longer has a quota of emoji, alerts and badges, and it reworks the text around the pictures.
- Unknown keys in the JSON stop the command and the message names the closest key. An old file with a key that never had an effect needs a correction.
- Animations play three times and stop. `"loops": 0` lets them play without end, as before. `tracks` is required.
- Badges are blue and gray by default. The old colors: `--color "#32c7a2" --label-bg "#23273a"`.
- The tree lists the files that git tracks, instead of everything on the disk. A warning names new files that are not added yet. In a new repository without any added file it lists all new files and says so. `--all` also lists new and ignored files. Folders and files without an entry in `--roles` no longer get a guessed description.
- A picture shows at most 8 colors. More series, sources or donut parts stop the command.
- More input stops with a message instead of a misleading picture:
  - `waterfall`: a last item without a `type` that is not the sum of the items before it (0.5.0 drew it as a total; for two values use `bar`), and a `type` other than `total` or `change`,
  - `bar`: a value above `max`, and `line`: values outside `min` and `max`. These keys had no effect in 0.5.0, now they set the scale,
  - `radar`: more than 12 axes, and only zeros without `max`,
  - `sankey`: a name that is a source and a target,
  - `hero` without a `title`, and a `timeline` track without `active`, which may be an empty list,
  - `true`, `false`, a list or an object at the place of a text, and anything but `true` and `false` for keys such as `show_title` and `arrows`,
  - a spec, a README or a file with roles that is not UTF-8,
  - sizes: `width` must be from 320 to 2000, `height` of a `line` and of vertical bars from 200 to 1200, `columns` of `kpi` from 1 to 12, and the columns of a `heatmap` and long numbers must fit the width,
  - a name after `--out` that does not end with `.svg`, and with `--readme` a picture outside the repository of the README.
- `accent` colors the main part of a picture. When a picture has no such part, a warning says so. The cards of `kpi` take a `color` each.
- `check_env.py` lists the optional external renderers only with `--engines`.

### Fixed

- Labels that were cut off at the edge or drawn over each other. Long text now wraps. When it still does not fit, the command says which text it cut.
- A `sankey` with many targets drew boxes outside the picture.
- The last change of a `waterfall` was drawn as a total. Write `"type": "total"` for a total. A last item without a `type` counts as one only when it equals the sum, and a warning says so. In every other case the command stops and asks for the type. A wrong sum stops it too. A total that was rounded for the picture and a rounding error of calculated numbers do not.
- Large numbers appeared as `1.23457e+06`. They now appear as 1,234,567.
- Misspelled JSON keys were ignored in silence.
- The tree showed files that git ignores or does not track yet.
- `gif_anim.py` replaced a PNG of yours that had the same name as the GIF. It now stops. The same holds for a file at the place of a dark picture.
- When one file cannot be written, the earlier files and the README are put back. A README or a picture that is read-only stops the command before anything is written.
- A path typed in another letter case renamed the file on Windows and macOS. A file now keeps its name, and the links use it.
- A picture directly above a heading, a list or a code block made GitHub show them as plain text.

## [0.5.0] - 2026-12-12

### Added

- `--no-append` updates an existing section only.
- `tools/verify_hosts.py` checks the installation in temporary profiles of Claude Code, Codex and Antigravity.

### Changed

- The release ZIP can be built again byte for byte from the tag.

### Fixed

- Bars with negative values share a zero axis. A donut refuses negative values. Rows of different length and values that are not finite stop the command.
- Text outside the marked sections stays as it is, including line endings and examples in code blocks. Unclear markers stop the update before a file is written.
- The tree does not follow links to other folders.

## [0.4.0] - 2026-11-23

### Added

- `svg_chart.py` with 10 picture types, `gif_anim.py` and `tree_gen.py`, all with the Python standard library only.
- Marked sections in the README that a second run replaces.

### Changed

- md-viz concentrates on GitHub README files and needs no installed packages. External renderers became optional.

## [0.3.0] - 2026-11-21

### Added

- MIT license, plugin icon, `check_env.py`, CI on Ubuntu and Windows, and a release ZIP with a checksum.

## [0.2.2] - 2026-11-21

### Added

- `badge.py` for two-color badges in rows, and file trees with descriptions.

## [0.2.1] - 2026-11-21

### Changed

- The skill uses emoji, badges with a source and all five GitHub alerts by default. (Version 0.6.0 ended this.)

## [0.2.0] - 2026-11-21

### Added

- Maps, badges, emoji, GIF files, folder trees and GitHub alerts, with examples to copy.

## [0.1.0] - 2026-11-21

### Added

- First public version for Antigravity, Claude Code and Codex, with examples of 25 visualization tools.

[0.7.0]: https://github.com/Technoetic/md-viz/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/Technoetic/md-viz/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/Technoetic/md-viz/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/Technoetic/md-viz/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/Technoetic/md-viz/compare/v0.2.2...v0.3.0
[0.2.2]: https://github.com/Technoetic/md-viz/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/Technoetic/md-viz/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/Technoetic/md-viz/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/Technoetic/md-viz/releases/tag/v0.1.0
