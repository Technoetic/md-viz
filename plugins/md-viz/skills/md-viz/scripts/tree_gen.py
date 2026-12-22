"""List the folders and files of a repository for a README, as an annotated tree or as a list of links.

Python 3.9 or later, standard library only. The files come from the git index, so new and ignored files stay out.
"""
import argparse
from fnmatch import fnmatchcase
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import quote

sys.dont_write_bytecode = True  # Leave no cache files in the installed plugin.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mdviz_core as core  # noqa: E402
from mdviz_core import display_width, prepare_readme_slot  # noqa: E402

CACHES = (".git", "__pycache__", ".pytest_cache", ".mypy_cache", "*.pyc")  # --all shows them only when git tracks them.
GENERATED = ("node_modules", ".venv", "venv", "dist")  # Also left out where git cannot tell what is ignored.
LONG_TREE = 30  # Lines of an open code block, as in readme_check.py.
LONG_LIST = 60


def printable(name):
    return "".join(c if c.isprintable() else "\ufffd" for c in name)


def git_files(root):
    """(paths below root in the git index, new paths that git does not ignore, whether the whole index is empty).

    None without git, without a repository of this folder or in an ignored folder."""
    top = core.repository(root)
    tracked = core.git(root, "ls-files", "-z", "--cached") if top else None
    if tracked is None:
        return None
    others = core.git(root, "ls-files", "-z", "--others", "--exclude-standard") or b""
    if not tracked and not others:
        return None
    deleted = core.git(root, "ls-files", "-z", "--deleted") or b""
    linked = {"": ""}

    def link_above(folder):
        """The first linked folder on the way to this one.

        git for Windows follows junctions to places outside the repository."""
        if folder not in linked:
            above = link_above(folder.rpartition("/")[0])
            is_link = os.path.isdir(root / folder) and core.is_linked(root / folder)
            linked[folder] = above or (folder if is_link else "")
        return linked[folder]

    def paths(names):
        found = map(os.fsdecode, set(names.split(b"\0")) - set(deleted.split(b"\0")) - {b""})
        return {link_above(path.rstrip("/").rpartition("/")[0]) or path for path in found}

    listed = paths(tracked)
    empty = not tracked and core.git(top, "ls-files", "-z", "--cached") == b""
    return sorted(listed), sorted(paths(others) - listed), empty


def walk_files(root, max_depth, left_out=CACHES, closed=None):
    """The files on the disk. Folders that are deeper than the tree are not opened. Links are not followed.

    closed: a list that gets the folders that cannot be opened."""
    found, waiting = [], [("", 1)]
    while waiting:
        folder, depth = waiting.pop()
        try:
            entries = list(os.scandir(root / folder))
        except OSError:
            if closed is None or not folder:
                raise
            closed.append(folder)
            continue
        for entry in entries:
            path = f"{folder}{entry.name}"
            if any(fnmatchcase(entry.name, pattern) for pattern in left_out):
                continue
            if entry.is_dir(follow_symlinks=False) and not core.is_linked(entry.path):
                found.append(path + "/")
                if depth < max_depth:
                    waiting.append((path + "/", depth + 1))
            else:
                found.append(path)
    return found


def nest(paths):
    """{name: {...} for a folder, None for a file}"""
    top = {}
    for path in paths:
        node = top
        *folders, name = path.rstrip("/").split("/")
        for folder in folders:
            node = node.setdefault(folder, {})
        node.setdefault(name, {} if path.endswith("/") else None)
    return top


def clean_path(path):
    path = str(path).replace("\\", "/").rstrip("/")
    while path.startswith("./"):
        path = path[2:]
    return path or "."


def matches(path, pattern):
    """Whether a name, a path or a pattern fits a path.

    ** stands for any folders, also for none, and a slash in front for the top folder, as in .gitignore."""
    if pattern.startswith("/"):
        pattern = pattern[1:]
        if "/" in path and "/" not in pattern:
            return False
    elif "/" not in pattern:
        path = path.rsplit("/", 1)[-1]
    short = pattern.replace("/**/", "/")
    shorter = short[3:] if short.startswith("**/") else short
    return path == pattern or any(fnmatchcase(path, p) for p in (pattern, short, shorter))


class Excludes:
    """The patterns of --exclude, and whether each of them has matched something."""

    def __init__(self, patterns):
        self.used = {clean_path(pattern): False for pattern in patterns or ()}

    def fit(self, *paths):
        """Whether a pattern fits one of the paths."""
        hits = [pattern for pattern in self.used for path in paths if matches(path, pattern)]
        self.used.update(dict.fromkeys(hits, True))
        return bool(hits)

    def leave_out(self, path):
        """Whether a pattern fits the path or a folder above it."""
        return self.fit(*[way.as_posix() for way in (Path(path), *Path(path).parents)[:-1]])


def counted(paths, what):
    """The number of paths and the first five names, as in: 7 new files (a, b, c, d, e and 2 more)."""
    more = f" and {len(paths) - 5} more" if len(paths) > 5 else ""
    return f"{len(paths)} {what}{'' if len(paths) == 1 else 's'} ({', '.join(map(printable, paths[:5]))}{more})"


def descriptions(roles, root, title):
    """({path: description}, the description of the top folder, warnings about paths that do not exist)."""
    if roles is not None and (not isinstance(roles, dict) or not all(isinstance(v, str) for v in roles.values())):
        raise ValueError('The roles must be a JSON object such as {"src/": "Application code"}')
    described = {}
    for key, value in (roles or {}).items():
        path = os.path.normpath(key.replace("\\", "/").lstrip("/"))
        described[Path(path).as_posix()] = " ".join(value.split())
    top = clean_path(title)
    about = described.pop(".", described.pop(top, "") if not (root / top).exists() else "")
    warnings = []
    for path in described:
        file, problem = core.find_file(root, root / path)
        if not file:
            warnings.append(f"The roles describe {path!r}, which {problem}.")
    return described, about, warnings


def find_files(root, max_depth, everything):
    """(the paths for the tree, new files that are not in it, folders that cannot be opened, warnings)."""
    paths, new, empty = git_files(root) or (None, [], False)
    closed = []
    if empty:
        paths, new = new, []
    if everything:  # Folders first: git lists a submodule like a file.
        return walk_files(root, max_depth, closed=closed) + (paths or []), [], closed, []
    if empty:
        return paths, new, closed, ["The git index is empty, so all new files are listed. Look through them. "
                                    "After \"git add\", only the added files are listed."]
    if paths is None:
        paths = walk_files(root, max_depth, CACHES + GENERATED, closed)
        other = core.git(root, "rev-parse", "--show-toplevel") and not core.repository(root)
        reason = "The settings in .git name another folder" if other else "git gave no file list"
        return paths, new, closed, [f"{reason}, so files that git ignores may be in the tree. Look through it. "
                                    f"{', '.join(GENERATED)} are shown only with --all."]
    return paths, new, closed, []


def collect(root, max_depth=3, roles=None, excludes=(), everything=False, limit=25, name=None):
    """Returns (rows, warnings). A row is (depth, branch, name, path or None, description)."""
    root = core.full_path(root)
    if not root.is_dir():
        raise ValueError(f"Not a folder: {root}")
    if max_depth < 0 or limit < 1:
        raise ValueError("--max-depth must be 0 or more and --limit 1 or more")
    title = f"{name or root.name}/"
    described, about, warnings = descriptions(roles, root, title)
    paths, new, closed, more = find_files(root, max_depth, everything)
    warnings += more
    patterns = Excludes(excludes)
    rows = [(0, "", title, ".", about)]

    def visit(node, folder, prefix, depth):
        for entry, inside in node.items():  # git lists a submodule like a file.
            path = root / folder / entry
            if inside is None and depth <= max_depth and os.path.isdir(path) and not core.is_linked(path):
                node[entry] = {}
        in_order = sorted(node, key=lambda n: (node[n] is None, n.lower(), n))
        entries = [entry for entry in in_order if not patterns.fit(folder + entry)]
        if depth > max_depth:
            return
        shown = entries if len(entries) <= limit else entries[:limit - 1]
        for entry in shown:
            path, last = folder + entry, entry == entries[-1]
            inside = node[entry]
            shown_name = printable(entry) + ("/" if inside is not None else "")
            rows.append((depth, f"{prefix}{'└── ' if last else '├── '}", shown_name, path, described.get(path, "")))
            if inside:
                visit(inside, path + "/", prefix + ("    " if last else "│   "), depth + 1)
        if len(shown) < len(entries):
            rows.append((depth, f"{prefix}└── ", f"… +{len(entries) - len(shown)} more", None, ""))

    visit(nest(paths), "", "", 1)
    new = [path for path in new if not patterns.leave_out(path)]
    closed = sorted(folder for folder in closed if not patterns.leave_out(folder))
    if new:
        them = "it" if len(new) == 1 else "them"
        warnings.append(f"Not listed, because git does not track {them}: {counted(new, 'new file')}. "
                        "Use \"git add\" first for what belongs to the repository, or --all.")
    if closed:
        warnings.append(f"{counted(closed, 'folder')} cannot be opened, so what is inside is not listed.")
    warnings += [f"--exclude {pattern!r} matches nothing in the tree."
                 for pattern, used in patterns.used.items() if not used]
    return rows, warnings


def build_tree_rows(root, max_depth=3, roles=None, excludes=None):
    return [(branch + name, role) for _, branch, name, _, role in collect(root, max_depth, roles, excludes)[0]]


def format_annotated_tree(rows):
    """Descriptions start in one column. A line without a description ends after the name."""
    column = max((display_width(left) for left, role in rows if role), default=0) + 2
    return "\n".join(f"{left}{' ' * (column - display_width(left))}← {role}" if role else left
                     for left, role in rows)


def fence(body):
    mark = "`" * max(3, 1 + max(map(len, re.findall("`+", body)), default=0))
    return f"{mark}text\n{body}\n{mark}"


def render_tree_fence(root, max_depth=3, roles=None, excludes=None):
    rows = build_tree_rows(root, max_depth, roles, excludes)
    return fence(format_annotated_tree(rows)), len(rows)


def places(root, base):
    """The ways to the root and to the folder of the page from the folder that holds both, or None.

    A link may not lead to another repository."""
    top = core.repository(base)
    if top and core.inner_repository(top, root):
        return None
    for folder in (top,) if top else (root, base):
        ways = [core.path_below(folder, place) for place in (root, base)]
        if None not in ways:
            return [way.as_posix() for way in ways]
    return None


def inner_folders(rows, root, base):
    """Listed folders that are repositories of their own and show their files.

    Only for a page that is in a repository."""
    if not core.repository(base):
        return []
    root, paths = core.full_path(root), [path for _, _, _, path, _ in rows[1:] if path]
    return [path for path, below in zip(paths, paths[1:])
            if below.startswith(path + "/") and os.path.lexists(root / path / ".git")]


def format_links(rows, ways, inner=()):
    """A nested list. It needs no equal character widths, so it also fits Korean, Chinese and Japanese names.

    inner: folders without links inside."""
    lines = []
    for depth, _, name, path, role in rows[1:]:
        if path is None:
            shown = name
        else:
            mark = "`" * (1 + max(map(len, re.findall("`+", name)), default=0))
            pad = " " if len(mark) > 1 else ""
            shown = f"{mark}{pad}{name}{pad}{mark}"
            if ways and not path.startswith(tuple(f"{folder}/" for folder in inner)):
                # The names as they are in the tree. A linked folder stays a name in this repository.
                way = Path(os.path.relpath(f"/{ways[0]}/{path}", f"/{ways[1]}")).as_posix()
                shown = f"[{shown}]({quote(way)})"
        text = role.replace("\\", "\\\\").replace("<", "&lt;").replace("[", "\\[")
        lines.append(f"{'  ' * (depth - 1)}- {shown}{': ' + text if text else ''}")
    return "\n".join(lines)


def arguments():
    """The arguments of the command line."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--root", type=Path, default=Path("."), help="Folder to list (default: this one)")
    parser.add_argument("--max-depth", type=int, default=3, help="How many levels to show (default: 3)")
    parser.add_argument("--roles", type=Path, help='JSON file with descriptions: {"src/": "Application code"}')
    parser.add_argument("--exclude", action="append", default=[],
                        help="Leave out a name, a path or a pattern such as '*.svg'. May be repeated")
    parser.add_argument("--all", action="store_true",
                        help="Also list new files and files that git ignores. Only "
                        + ", ".join(CACHES).replace("%", "%%") + " stay out, unless git tracks them")
    parser.add_argument("--limit", type=int, default=25,
                        help="Entries per folder. The rest is counted in one line (default: 25)")
    parser.add_argument("--name", help="Name in the first line (default: the folder name)")
    parser.add_argument("--format", choices=("tree", "list"), default="tree",
                        help="tree: a code block (default). list: links to the files")
    parser.add_argument("--fold", metavar="SUMMARY", help="Fold the result under this line")
    parser.add_argument("--readme", type=Path, help="README to put the result into")
    parser.add_argument("--slot", help="Name of the place in the README: <!-- md-viz:start:NAME -->")
    parser.add_argument("--no-append", action="store_true",
                        help="Fail if the slot is missing instead of adding it at the end")
    parser.add_argument("--json", action="store_true", help="Print a JSON report instead of the Markdown")
    args = parser.parse_args()
    if not args.readme and (args.slot is not None or args.no_append):
        parser.error("--slot and --no-append require --readme")
    if args.readme and not args.slot:
        parser.error("--slot is required when --readme is set")
    return args


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = arguments()
    write_readme = prepare_readme_slot(args.readme, args.slot, not args.no_append) if args.readme else None
    roles = core.read_input(args.roles) if args.roles else None
    rows, warnings = collect(args.root, args.max_depth, roles, args.exclude, args.all, args.limit, args.name)
    if len(rows) > (LONG_LIST if args.format == "list" else LONG_TREE) and not args.fold:
        warnings.append(f"The {args.format} has {len(rows)} lines. "
                        "Fold it with --fold SUMMARY, or use --max-depth, --exclude or --limit.")
    if args.format == "list":
        base = args.readme.parent if args.readme else Path.cwd()
        ways = places(args.root, base)
        # Without --all the files are in the index of the page.
        inner = inner_folders(rows, args.root, base) if ways and args.all else []
        markdown = format_links(rows, ways, inner)
        if inner:
            warnings.append(f"The files in {counted(inner, 'folder')} have no links, "
                            "because they are in another repository.")
        if not ways:
            page = "the README" if args.readme else "the current folder"
            warnings.append(f"The list has no links, because {page} is in another repository or folder than the files.")
    else:
        markdown = fence(format_annotated_tree([(branch + name, role) for _, branch, name, _, role in rows]))
    if args.fold:
        markdown = f"<details><summary>{core.esc(args.fold)}</summary>\n\n{markdown}\n\n</details>"
    report = {"root": str(core.full_path(args.root)), "entries": len(rows),
              "warnings": warnings, "markdown": markdown}
    if write_readme:
        report["readme_action"] = write_readme(markdown)
        report["readme"] = str(core.full_path(args.readme))
    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else markdown)
    for warning in warnings:
        print(f"Warning: {warning}", file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Error: {exc}")
