"""Zero-install real-repository column-aligned annotated directory tree generator for GitHub README.md."""
import argparse
import json
from pathlib import Path
import re
import sys
import unicodedata

DEFAULT_EXCLUDES = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", ".pytest_cache", ".mypy_cache"}
SLOT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def display_width(text):
    return sum(2 if unicodedata.east_asian_width(c) in ("F", "W") else 1 for c in text)


def default_role(path, is_dir):
    name = path.name.lower()
    if is_dir:
        known_dirs = {
            ".github": "GitHub automation & workflows",
            "workflows": "GitHub Actions CI definitions",
            "docs": "Documentation & visual assets",
            "src": "Core application source",
            "tests": "Automated test suite",
            "scripts": "Utility & build scripts",
            "plugins": "Installable plugin packages",
            "skills": "Reusable agent skills",
            "examples": "Reproducible usage examples",
            "tools": "Release & maintenance tools",
            "assets": "Static images & visual assets",
        }
        return known_dirs.get(name, f"{path.name} directory")
    known_files = {
        "readme.md": "Primary repository guide",
        "readme.ko.md": "Korean documentation parity",
        "license": "Open-source license",
        "security.md": "Security policy & boundaries",
        "skill.md": "Agent skill instructions",
        "plugin.json": "Plugin manifest",
        "package.json": "Node package manifest",
        "pyproject.toml": "Python project configuration",
    }
    return known_files.get(name, f"{path.suffix.lstrip('.').upper() or 'Project'} file")


def build_tree_rows(root, max_depth=3, roles=None, excludes=None):
    root = Path(root).resolve()
    role_map = roles or {}
    skip = set(DEFAULT_EXCLUDES) | set(excludes or ())

    rows = [(f"{root.name}/", role_map.get(".", role_map.get(f"{root.name}/", "Repository root")))]

    def walk(directory, prefix, depth):
        if depth > max_depth:
            return
        entries = [
            p for p in directory.iterdir()
            if p.name not in skip and not p.name.endswith(".pyc") and not _linked(p)
        ]
        entries.sort(key=lambda p: (not p.is_dir(), p.name.lower()))
        for idx, entry in enumerate(entries):
            is_last = idx == len(entries) - 1
            branch = "└── " if is_last else "├── "
            is_dir = entry.is_dir()
            rel = entry.relative_to(root).as_posix() + ("/" if is_dir else "")
            label = f"{prefix}{branch}{entry.name}{'/' if is_dir else ''}"
            role = role_map.get(rel) or role_map.get(rel.rstrip("/")) or default_role(entry, is_dir)
            rows.append((label, role))
            if is_dir and depth < max_depth:
                walk(entry, prefix + ("    " if is_last else "│   "), depth + 1)

    walk(root, "", 1)
    return rows


def format_annotated_tree(rows):
    max_w = max(display_width(left) for left, _ in rows)
    col = max_w + 2
    lines = []
    for left, role in rows:
        pad = " " * (col - display_width(left))
        lines.append(f"{left}{pad}← {role}")
    return "\n".join(lines)


def render_tree_fence(root, max_depth=3, roles=None, excludes=None):
    rows = build_tree_rows(root, max_depth=max_depth, roles=roles, excludes=excludes)
    body = format_annotated_tree(rows)
    return f"```text\n{body}\n```", len(rows)


def _linked(path):
    """Skip symbolic links and Windows reparse points, including junctions."""
    import stat

    mode = path.lstat()
    return stat.S_ISLNK(mode.st_mode) or (
        hasattr(mode, "st_file_attributes") and bool(mode.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    )


def _slots(lines):
    """Collect standalone marker pairs outside CommonMark backtick/tilde fences."""
    pairs = {}
    active = fence = None
    for i, raw in enumerate(lines):
        line = raw.rstrip("\r\n")
        if fence:
            if fence.fullmatch(line):
                fence = None
            continue
        opener = re.match(r"^ {0,3}(~~~+|```+)(.*)$", line)
        if opener:
            run, info = opener.groups()
            if run[0] == "~" or "`" not in info:
                fence = re.compile(r" {0,3}" + run[0] + "{" + str(len(run)) + r",}[ \t]*")
            continue
        if not re.match(r"^ {0,3}<!--[ \t]*md-viz:", line):
            continue
        marker = re.fullmatch(r" {0,3}<!-- md-viz:(start|end):([^ ]+) -->[ \t]*", line)
        if not marker or not SLOT_RE.fullmatch(marker[2]):
            raise ValueError(f"Malformed md-viz marker on line {i + 1}")
        kind, key = marker.groups()
        if kind == "start":
            if active or key in pairs:
                raise ValueError(f"Nested or duplicate md-viz slot on line {i + 1}")
            active = key
            begin = i
        elif active != key:
            raise ValueError(f"Unmatched md-viz end on line {i + 1}")
        else:
            pairs[key] = (begin, i)
            active = None
    if active or fence:
        raise ValueError("Unclosed md-viz slot or Markdown code fence")
    return pairs


def prepare_readme_slot(readme_path, slot, append_if_missing=True, outputs=()):
    """Validate before generating assets. The returned writer checks for competing edits."""
    if not slot or not SLOT_RE.fullmatch(slot):
        raise ValueError(f"Invalid slot name {slot!r}")
    path = Path(readme_path)
    if not path.parent.is_dir():
        raise ValueError("README parent directory does not exist")
    if path.is_symlink() or (path.exists() and _linked(path)):
        raise ValueError("Refusing a linked README")
    for out in outputs:
        if path.resolve() == out.resolve() or (path.exists() and out.exists() and path.samefile(out)):
            raise ValueError("An asset cannot overwrite the README")
    original = path.read_bytes() if path.exists() else None
    text = (original or b"").decode("utf-8")
    bom = text[:1] if text.startswith("\ufeff") else ""
    text = text[len(bom):]
    lines = text.splitlines(keepends=True)
    match = _slots(lines).get(slot)
    if not match and not append_if_missing:
        raise ValueError(f"Slot {slot!r} not found in {path}")
    if match:
        begin, end = match
        prefix, suffix = "".join(lines[:begin + 1]), "".join(lines[end:])
        newline = "\r\n" if prefix.endswith("\r\n") else "\n"
    else:
        newline = "\r\n" if text.partition("\n")[0].endswith("\r") else "\n"
        sep = ""
        if text and not text.endswith(newline * 2):
            sep = newline if text.endswith("\n") else newline * 2
        prefix = f"{text}{sep}<!-- md-viz:start:{slot} -->{newline}"
        suffix = f"<!-- md-viz:end:{slot} -->{newline}"

    def write(snippet):
        import tempfile

        body = snippet.replace("\r\n", "\n").replace("\r", "\n").replace("\n", newline)
        updated = bom + prefix + body + newline + suffix
        _slots(updated[len(bom):].splitlines(keepends=True))
        data = updated.encode("utf-8")
        if data != original:
            tmp = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
            staged = Path(tmp.name)
            try:
                with tmp:
                    tmp.write(data)
                if path.is_symlink() or (path.read_bytes() if path.exists() else None) != original:
                    raise ValueError("README changed since validation")
                if original is not None:
                    staged.chmod(path.stat().st_mode)
                staged.replace(path)
            finally:
                staged.unlink(missing_ok=True)
        return "replaced" if match else "appended"

    return write


def update_readme_slot(readme_path, slot, snippet, append_if_missing=True):
    return prepare_readme_slot(readme_path, slot, append_if_missing)(snippet)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."), help="Target repository directory to inspect")
    parser.add_argument("--max-depth", type=int, default=3, help="Maximum directory depth (default: 3)")
    parser.add_argument("--roles", type=Path, default=None, help="Optional JSON file mapping relative paths to role descriptions")
    parser.add_argument("--exclude", action="append", default=[], help="Extra directory/file names to exclude")
    parser.add_argument("--readme", type=Path, default=None, help="Optional README.md to embed the tree into")
    parser.add_argument("--slot", default=None, help="Slot id for <!-- md-viz:start:<slot> -->")
    parser.add_argument("--no-append", action="store_true", help="Fail if slot is missing instead of appending")
    parser.add_argument("--json", action="store_true", help="Print JSON summary")
    args = parser.parse_args()
    if not args.readme and (args.slot is not None or args.no_append):
        parser.error("--slot and --no-append require --readme")

    roles = json.loads(args.roles.read_text(encoding="utf-8")) if args.roles else {}
    fence, count = render_tree_fence(args.root, max_depth=args.max_depth, roles=roles, excludes=args.exclude)
    meta = {"root": str(args.root.resolve()), "entries": count, "markdown": fence}
    if args.readme:
        if not args.slot:
            parser.error("--slot is required when --readme is set")
        meta["readme_action"] = update_readme_slot(args.readme, args.slot, fence, append_if_missing=not args.no_append)
        meta["readme"] = str(args.readme.resolve())

    if args.json:
        print(json.dumps(meta, ensure_ascii=False, indent=2))
    else:
        print(fence)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Error: {exc}")
