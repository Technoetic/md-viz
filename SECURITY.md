# Security Policy

## Scope

`md-viz` distributes zero-install GitHub `README.md` visualization instructions and five Python 3 standard-library scripts under `plugins/md-viz/skills/md-viz/scripts/`:

- `badge.py` — 28 px two-tone neon SVG badge generator
- `svg_chart.py` — 10 GitHub `<img>`-safe pure-SVG chart and banner generators (`hero`, `kpi`, `bar`, `line`, `donut`, `heatmap`, `waterfall`, `radar`, `sankey`, `timeline`)
- `gif_anim.py` — Pure-stdlib animated GIF89a + identical-dimension reduced-motion PNG generator
- `tree_gen.py` — Real-repository column-aligned annotated directory tree formatter
- `check_env.py` — Read-only preflight inspection script

### Security Boundaries

- **SVG output.** Use trusted local paths and review the generated diff. The badge and chart tools escape labels. The chart generator checks SVG structure before writing. Its `github_img_safe` flag describes that structural check only.
- **Document updates.** Use a distinct slot per asset and keep the source under version control. Inspect the diff, especially when replacing an existing section.
- **Release files.** The builder packages the 14 listed files and refuses unexpected files and linked paths. Keep generated output outside the plugin folder. The optional CLI verification tool is a maintainer utility and is excluded from the plugin.
- **Pure-stdlib binary encoding (`gif_anim.py`):** Encodes indexed GIF89a and PNG files strictly with Python stdlib `struct` and `zlib` (no third-party image decoders or shell commands), validates hex colors and slot names, and HTML-escapes `<picture>` attributes.
- **Filesystem tree & preflight (`tree_gen.py`, `check_env.py`):** Read-only inspection (except optional explicit `--readme --slot` replacement in `tree_gen.py`), excluding `.git`, `node_modules`, `__pycache__`, `.venv`, `venv`, and `dist`. Never installs packages and never makes network requests.
- **Optional external renderers:** Third-party tools listed in the optional 25-engine reference archive run only if installed and explicitly invoked by the user in their own environment.

## Supported Versions

Only the latest published minor/patch release (currently `0.5.x`) receives security fixes.

## Reporting a Vulnerability

Please report security issues privately via GitHub Security Advisories on [`Technoetic/md-viz`](https://github.com/Technoetic/md-viz/security/advisories/new) instead of opening a public issue. Include:

1. Affected version or commit SHA
2. Minimal reproduction steps or input
3. Expected vs. actual behavior and impact

Reports are acknowledged as quickly as possible and fixed via pull request with regression tests.
