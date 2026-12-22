# md-viz 0.6.0

A skill for Claude Code, Codex and Antigravity that makes a GitHub README easier to understand: pictures drawn from the real facts of the repository, a clearer page around them, and a check of links, dark theme, phone size and lost content.

Ask your agent: "Make this README easier to take in at a glance on GitHub: visualize it." To name the skill, type `/md-viz:md-viz` in Claude Code, `$md-viz:md-viz` in Codex or `/md-viz` in Antigravity.

## Install

- **Claude Code:** `claude plugin marketplace add Technoetic/md-viz`, then `claude plugin install md-viz@technoetic-md-viz`
- **Codex:** `codex plugin marketplace add Technoetic/md-viz`, then `codex plugin add md-viz@technoetic-md-viz`
- **Antigravity:** `agy plugin install https://github.com/Technoetic/md-viz/tree/v0.6.0/plugins/md-viz`

To update, run `claude plugin marketplace update technoetic-md-viz` and `claude plugin update md-viz@technoetic-md-viz` and start Claude Code again, or `codex plugin marketplace upgrade technoetic-md-viz`. In Antigravity, run the install command with the new version in the address.

## The scripts without an agent

They need Python 3.9 or later and nothing else. On macOS and Linux the command may be `python3`. Run them from the repository of your README. `SCRIPTS` is the folder `skills/md-viz/scripts` of this plugin.

```sh
python SCRIPTS/svg_chart.py --type flow --spec docs/flow.json --out docs/flow.svg --readme README.md --slot flow
python SCRIPTS/tree_gen.py --root . --max-depth 2
python SCRIPTS/badge.py license MIT docs/license.svg
python SCRIPTS/gif_anim.py --spec docs/steps.json --out docs/steps.gif
python SCRIPTS/readme_check.py README.md --since HEAD
```

- [SKILL.md](skills/md-viz/SKILL.md): how the agent works
- [pictures.md](skills/md-viz/references/pictures.md): every picture type with its keys and an example
- [markdown-patterns.md](skills/md-viz/references/markdown-patterns.md): diagrams, formulas, maps and folded sections that GitHub draws itself

[Repository, gallery and test results](https://github.com/Technoetic/md-viz) · [MIT license](LICENSE)
