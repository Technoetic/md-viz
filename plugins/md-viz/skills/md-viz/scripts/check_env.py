"""Check that the md-viz scripts are complete, and list optional external renderers. Reads only, installs nothing."""
import argparse
import ast
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys

SCRIPT_DIR = Path(__file__).resolve().parent

GITHUB_NATIVE_CAPABILITIES = (
    ("Mermaid", "native-fence",
     "Flowcharts, sequence, state, class, entity, Gantt, timeline, pie, XY and Sankey diagrams from text"),
    ("MathJax", "native-math", "Formulas: inline $...$, display $$...$$ and ```math blocks"),
    ("GeoJSON / TopoJSON", "native-map", "Maps that readers can move and zoom (```geojson and ```topojson)"),
    ("Alerts", "native-callout", "NOTE, TIP, IMPORTANT, WARNING and CAUTION boxes"),
    ("Syntax highlighting", "native-code", "Colored code blocks with a language name"),
    ("HTML elements", "native-layout", "<picture> for dark theme and reduced motion, <details>, <kbd> and tables"),
)

ZERO_INSTALL_GENERATORS = (
    ("svg_chart.py", "svg-picture",
     "12 picture types from JSON, or your own drawing, each for the light and the dark theme"),
    ("tree_gen.py", "file-tree", "Folders and files from git, as a tree with descriptions or as links"),
    ("gif_anim.py", "gif-png-pair", "Animated step sequence with a still picture for readers who turned motion off"),
    ("badge.py", "svg-badge", "Badge with a label and a value"),
    ("readme_check.py", "check", "Links, headings, alt text, dark versions and text size on a phone"),
    ("svg_canvas.py", "shared", "Shared by the pictures and the animation: descriptions, colors, text and labels"),
    ("svg_drawing.py", "shared", "Reads SVG drawings: text size, places and colors"),
    ("mdviz_core.py", "shared", "Shared parts of the scripts above"),
)

ENGINES = [
    # Structure, Signals & Music (9)
    ("Mermaid", "structure", "cli_or_native", ("mmdc",), (), ("mermaid",), True,
     "GitHub native mermaid fence or mmdc CLI"),
    ("PlantUML", "structure", "cli", ("plantuml", "java"), (), (), False,
     "Optional external pre-render: plantuml CLI"),
    ("Graphviz", "structure", "cli", ("dot",), (), (), False,
     "Optional external pre-render: Graphviz dot"),
    ("D2", "structure", "cli", ("d2",), (), (), False,
     "Optional external pre-render: Terrastruct d2"),
    ("Structurizr", "structure", "cli", ("structurizr-cli", "structurizr"), (), (), False,
     "Optional external pre-render: Structurizr CLI"),
    ("markmap", "structure", "node", ("markmap", "node"), (), ("markmap-lib", "markmap-cli"), False,
     "Optional external pre-render (or native Mermaid mindmap)"),
    ("Excalidraw", "structure", "node", ("node",), (), ("@excalidraw/excalidraw",), False,
     "Optional external pre-render: Excalidraw"),
    ("WaveDrom", "structure", "node", ("wavedrom-cli", "node"), (), ("wavedrom",), False,
     "Optional external pre-render (or svg_chart.py timeline)"),
    ("abcjs", "structure", "node", ("node",), (), ("abcjs",), False,
     "Optional external pre-render: abcjs sheet music"),
    # Data, Charts, Networks & Maps (12)
    ("Vega-Lite", "data", "py_or_node", ("vl2svg", "vl2png", "node"), ("vl_convert", "altair"), ("vega-lite",), False,
     "Optional external pre-render (or svg_chart.py line/bar)"),
    ("Matplotlib", "data", "python", (), ("matplotlib",), (), False,
     "Optional external pre-render (or svg_chart.py radar/bar)"),
    ("seaborn", "data", "python", (), ("seaborn", "matplotlib"), (), False,
     "Optional external pre-render (or svg_chart.py heatmap)"),
    ("Altair", "data", "python", (), ("altair", "vl_convert"), (), False,
     "Optional external pre-render (or svg_chart.py bar/line)"),
    ("ggplot2", "data", "r", ("Rscript",), (), (), False,
     "Optional external pre-render: Rscript ggplot2"),
    ("Chart.js", "data", "node", ("node",), (), ("chart.js",), False,
     "Optional external pre-render (or svg_chart.py donut/bar)"),
    ("Observable Plot", "data", "node", ("node",), (), ("@observablehq/plot",), False,
     "Optional external pre-render (or svg_chart.py bar)"),
    ("Plotly", "data", "py_or_node", ("node",), ("plotly",), ("plotly.js-dist-min", "plotly.js"), False,
     "Optional external pre-render (or svg_chart.py waterfall)"),
    ("Apache ECharts", "data", "node", ("node",), (), ("echarts",), False,
     "Optional external pre-render (or svg_chart.py sankey)"),
    ("D3", "data", "node", ("node",), (), ("d3",), False,
     "Optional external pre-render (or svg_chart.py donut/timeline)"),
    ("Cytoscape.js", "data", "node", ("node",), (), ("cytoscape",), False,
     "Optional external pre-render (or native Mermaid flowchart)"),
    ("Leaflet", "data", "node", ("node",), (), ("leaflet",), False,
     "Optional external pre-render (or GitHub native GeoJSON map)"),
    # Code Highlighting & Math (4)
    ("Shiki", "notation", "node", ("node",), (), ("shiki",), False,
     "Optional external pre-render (or GitHub native syntax highlighting)"),
    ("highlight.js", "notation", "node", ("node",), (), ("highlight.js",), False,
     "Optional external pre-render (or GitHub native syntax highlighting)"),
    ("MathJax", "notation", "cli_or_native", ("node",), (), ("@mathjax/src", "mathjax"), True,
     "GitHub native $$...$$ / ```math``` renderer"),
    ("KaTeX", "notation", "node", ("katex", "node"), (), ("katex",), False,
     "Optional external pre-render (GitHub README uses native MathJax)"),
]

RUNTIMES = ("python", "python3", "node", "npm", "npx", "Rscript", "dot", "d2", "plantuml", "mmdc", "aside", "chrome",
            "chromium", "msedge")


def has_python_module(name):
    return importlib.util.find_spec(name) is not None


def has_node_pkg(pkg, search_roots):
    parts = pkg.split("/")
    for root in search_roots:
        if (root / "node_modules").joinpath(*parts).exists():
            return True
    return False


def discover_node_roots(cwd):
    roots = [cwd]
    for sub in ("examples/data", "examples/notation", "examples/structure"):
        candidate = cwd / sub
        if candidate.is_dir():
            roots.append(candidate)
    return roots


def generator_status(path):
    """Check local source without importing it or writing bytecode."""
    if not path.is_file() or path.is_symlink():
        return "missing"
    try:
        tree = ast.parse(path.read_bytes(), path.name)
        compile(tree, path.name, "exec")
    except (SyntaxError, ValueError, OSError):
        return "invalid"
    return "ready" if any(isinstance(node, ast.FunctionDef) for node in tree.body) else "invalid"  # Not an empty file.


def engine_status(mode, py_mods, found_clis, found_py, found_npm):
    """ready, partial (only its runtime or some of its modules) or missing."""
    own_tool = found_npm or any(c != "node" for c in found_clis)
    if mode == "cli_or_native":
        return "ready"
    if mode == "cli":
        return "ready" if found_clis else "missing"
    if mode == "python":
        if py_mods and len(found_py) == len(py_mods):
            return "ready"
        return "partial" if found_py else "missing"
    if mode == "r":
        return "partial" if found_clis else "missing"
    if own_tool or (mode == "py_or_node" and found_py):
        return "ready"
    return "partial" if "node" in found_clis else "missing"


def inspect_engines(node_roots):
    """What is there of each optional external renderer."""
    results = []
    for name, category, mode, clis, py_mods, npm_pkgs, gh_native, note in ENGINES:
        found_clis = [c for c in clis if shutil.which(c) is not None]
        found_py = [m for m in py_mods if has_python_module(m)]
        found_npm = [p for p in npm_pkgs if has_node_pkg(p, node_roots)]
        results.append({
            "name": name,
            "category": category,
            "status": engine_status(mode, py_mods, found_clis, found_py, found_npm),
            "github_native": gh_native,
            "found_clis": found_clis,
            "found_python": found_py,
            "found_npm": found_npm,
            "note": note,
        })
    return results


def inspect_environment(cwd=None):
    base = Path(os.path.abspath(cwd or "."))
    node_roots = discover_node_roots(base)
    runtimes = {cmd: shutil.which(cmd) is not None for cmd in RUNTIMES}
    runtimes["python_active"] = True
    python_version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"

    bundled_scripts = [
        {
            "script": name,
            "kind": kind,
            "status": generator_status(SCRIPT_DIR / name),
            "dependencies": "Python standard library",
            "description": desc,
        }
        for name, kind, desc in ZERO_INSTALL_GENERATORS
    ]
    github_native = [
        {"name": name, "kind": kind, "status": "documented", "description": desc}
        for name, kind, desc in GITHUB_NATIVE_CAPABILITIES
    ]

    engines = inspect_engines(node_roots)
    ready_count = sum(engine["status"] == "ready" for engine in engines)
    partial_count = sum(engine["status"] == "partial" for engine in engines)
    github_native_libs = sum(engine["github_native"] for engine in engines)

    zero_install_ready = all(s["status"] == "ready" for s in bundled_scripts)
    return {
        "cwd": str(base),
        "python_version": python_version,
        "zero_install_ready": zero_install_ready,
        "check_scope": "Local generator files and Python syntax only. GitHub rendering is untested.",
        "github_native_capabilities": github_native,
        "bundled_generators": bundled_scripts,
        "runtimes": runtimes,
        "summary": {
            "zero_install_generators_ready": sum(1 for s in bundled_scripts if s["status"] == "ready"),
            "zero_install_generators_total": len(bundled_scripts),
            "github_native_capabilities": len(github_native),
            "github_native_libraries": github_native_libs,
            "github_prerender_libraries": len(ENGINES) - github_native_libs,
            "total": len(ENGINES),
            "ready": ready_count,
            "partial": partial_count,
            "missing": len(ENGINES) - ready_count - partial_count,
        },
        "engines": engines,
    }


def render_markdown(report, engines=False):
    s = report["summary"]
    scripts = f"{s['zero_install_generators_ready']} of {s['zero_install_generators_total']} scripts ready"
    lines = [
        f"## md-viz: {scripts}, Python {report['python_version']}",
        "",
        report["check_scope"],
        "",
        "| Status | Script | What it does |",
        "|---|---|---|",
    ]
    for gen in report["bundled_generators"]:
        st = "ready" if gen["status"] == "ready" else f"**{gen['status']}**"
        lines.append(f"| {st} | `{gen['script']}` | {gen['description']} |")
    if not engines:
        return "\n".join(lines) + "\n"

    lines.extend([
        "",
        f"### Optional external renderers: {s['ready']} ready, {s['partial']} with a runtime only, "
        f"{s['missing']} missing",
        "",
        "md-viz does not need them.",
        "",
        "| Status | Engine | Category | Detected | Notes |",
        "|---|---|---|---|---|",
    ])
    badge = {"ready": "ready", "partial": "runtime only", "missing": "missing"}
    for eng in report["engines"]:
        items = list(eng["found_clis"]) + list(eng["found_python"]) + list(eng["found_npm"])
        if eng["github_native"] and not any(x != "node" for x in items):
            items = ["GitHub native"]
        detected = ", ".join(items) or "—"
        lines.append(f"| {badge[eng['status']]} | **{eng['name']}** | `{eng['category']}` | `{detected}` "
                     f"| {eng['note']} |")
    return "\n".join(lines) + "\n"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cwd", type=Path, default=None, help="Directory to inspect for optional local node_modules")
    parser.add_argument("--engines", action="store_true", help="Also list the optional external renderers")
    parser.add_argument("--json", action="store_true", help="Print everything as JSON")
    args = parser.parse_args()
    report = inspect_environment(args.cwd)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render_markdown(report, args.engines), end="")
    return 0 if report["zero_install_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
