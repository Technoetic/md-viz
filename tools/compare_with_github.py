"""Compare readme_check.py with the pages that GitHub shows, for the README files in docs/evaluation/readmes.json.

For every README it asks two questions. Does each heading get the anchor that GitHub gives it? Does GitHub's page
confirm each link to a heading that readme_check.py calls dead? It needs the program gh with a login, and it only reads.
Without options it repeats the comparison for the commits in the file. --update takes the newest commits and writes
the file.
"""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import html
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import unquote

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs/evaluation/readmes.json"
sys.path.insert(0, str(ROOT / "plugins/md-viz/skills/md-viz/scripts"))
import readme_check  # noqa: E402


def ask(path, *options):
    done = subprocess.run(["gh", "api", path, *options], capture_output=True)
    if done.returncode:
        raise SystemExit(f"Error: gh api {path}: {done.stderr.decode('utf-8', 'replace').strip()}")
    return done.stdout


def compare(repository, commit=None):
    """One row of the file: the README of this commit, counted by readme_check.py and by GitHub's own page."""
    commit = commit or json.loads(ask(f"repos/{repository}/commits/HEAD"))["sha"]
    source = f"repos/{repository}/readme?ref={commit}"
    page = base64.b64decode(json.loads(ask(source))["content"])
    shown = ask(source, "-H", "Accept: application/vnd.github.html").decode("utf-8")
    real = [html.unescape(name) for name in re.findall(r'<a id="user-content-([^"]*)" class="anchor"', shown)]
    targets = {html.unescape(name).lower() for name in re.findall(r'(?:id|name)="(?:user-content-)?([^"]*)"', shown)}
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "README.md"
        file.write_bytes(page)
        names = readme_check.anchors(readme_check.read(file))
        errors = readme_check.check(file).errors
    dead = [re.search(r"No heading for (['\"])#(.*?)\1", error["message"]) for error in errors]
    dead = [unquote(found[2]).lower() for found in dead if found]
    return {"repository": repository, "commit": commit, "headings": len(real),
            "other_anchor": sum(name not in names for name in real),
            "dead_links": len(dead), "not_dead_on_github": sum(name in targets for name in dead)}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--update", action="store_true",
                        help="Use the newest commit of every repository and write the file")
    args = parser.parse_args()
    rows = json.loads(DATA.read_text(encoding="utf-8"))
    with ThreadPoolExecutor(8) as pool:
        found = list(pool.map(lambda row: compare(row["repository"], None if args.update else row["commit"]), rows))
    counts = ("headings", "other_anchor", "dead_links", "not_dead_on_github")
    total = {key: sum(row[key] for row in found) for key in counts}
    if args.update:
        DATA.write_bytes(("[\n" + ",\n".join("  " + json.dumps(row) for row in found) + "\n]\n").encode("utf-8"))
    print(f"{len(found)} README files, {total['headings']} headings, "
          f"{total['other_anchor']} with another anchor on GitHub")
    print(f"{total['dead_links']} links to missing headings in {sum(r['dead_links'] > 0 for r in found)} files, "
          f"{total['not_dead_on_github']} of them work on GitHub")
    changed = [row["repository"] for row, now in zip(rows, found) if row != now] if not args.update else []
    if changed:
        raise SystemExit("Other numbers than in the file: " + ", ".join(changed))


if __name__ == "__main__":
    main()
