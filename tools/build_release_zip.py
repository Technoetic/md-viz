"""Build the slim md-viz ZIP and SHA256SUMS.txt using only the Python stdlib."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import sys
import tempfile
import zipfile

ROOT = Path(__file__).absolute().parents[1]
PLUGIN_DIR = ROOT / "plugins" / "md-viz"

PLUGIN_FILES = frozenset({
    ".claude-plugin/icon.png",
    ".claude-plugin/plugin.json",
    ".codex-plugin/plugin.json",
    "LICENSE",
    "README.md",
    "plugin.json",
    "skills/md-viz/SKILL.md",
    "skills/md-viz/agents/openai.yaml",
    "skills/md-viz/references/markdown-patterns.md",
    "skills/md-viz/references/pictures.md",
    "skills/md-viz/scripts/badge.py",
    "skills/md-viz/scripts/check_env.py",
    "skills/md-viz/scripts/gif_anim.py",
    "skills/md-viz/scripts/mdviz_core.py",
    "skills/md-viz/scripts/readme_check.py",
    "skills/md-viz/scripts/svg_canvas.py",
    "skills/md-viz/scripts/svg_chart.py",
    "skills/md-viz/scripts/svg_drawing.py",
    "skills/md-viz/scripts/tree_gen.py",
})
PLUGIN_DIRS = {
    parent.as_posix()
    for name in PLUGIN_FILES
    for parent in PurePosixPath(name).parents
    if parent.parts
}


def fixed_zip_time(epoch):
    dt = datetime.fromtimestamp(epoch, tz=timezone.utc)
    if not 1980 <= dt.year <= 2107:
        raise ValueError("ZIP timestamps must be in 1980-2107")
    return (dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second)


def release_epoch(version):
    """The start of the day (UTC) that CHANGELOG.md gives for this version, in seconds since 1970."""
    log = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    found = re.search(rf"^## \[{re.escape(version)}\] - ([0-9-]+)$", log, re.M)
    if not found:
        raise ValueError(f"CHANGELOG.md has no heading '## [{version}] - YEAR-MONTH-DAY'")
    return int(datetime.strptime(found[1], "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())


def _check_path(path: Path, *, directory: bool) -> os.stat_result:
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"linked path is not allowed: {path}")
    if directory:
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError(f"expected directory: {path}")
    elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError(f"expected unlinked regular file: {path}")
    return info


def read_payload() -> dict[str, bytes]:
    """Validate all entries before reading even the manifests. Keys are plugin-relative."""
    _check_path(ROOT, directory=True)
    _check_path(PLUGIN_DIR.parent, directory=True)
    pending = [PLUGIN_DIR]
    entries = {}
    while pending:
        directory = pending.pop()
        _check_path(directory, directory=True)
        for path in directory.iterdir():
            name = path.relative_to(PLUGIN_DIR).as_posix()
            if name in PLUGIN_DIRS:
                pending.append(path)
            elif name in PLUGIN_FILES:
                entries[name] = _check_path(path, directory=False)
            elif path.name == "__pycache__":
                # Running local tests creates bytecode. Validate even ignored files.
                _check_path(path, directory=True)
                for cache in path.iterdir():
                    if cache.suffix != ".pyc":
                        raise ValueError(f"unexpected plugin entry: {cache}")
                    _check_path(cache, directory=False)
            else:
                raise ValueError(f"unexpected plugin entry: {name}")
    missing = PLUGIN_FILES.difference(entries)
    if missing:
        raise ValueError(f"missing plugin files: {', '.join(sorted(missing))}")

    payload = {}
    for name in sorted(entries):  # Portable string order, independent of Path case folding.
        with (PLUGIN_DIR / name).open("rb") as stream:
            current = os.fstat(stream.fileno())
            if not os.path.samestat(entries[name], current) or current.st_nlink != 1:
                raise ValueError(f"plugin file changed during validation: {name}")
            raw = stream.read()
        payload[name] = raw if name.endswith(".png") else raw.replace(b"\r\n", b"\n")
    return payload


def _release_version(files, requested):
    versions = {}
    for name in ("plugin.json", ".claude-plugin/plugin.json", ".codex-plugin/plugin.json"):
        manifest = json.loads(files[name].decode("utf-8"))
        if not isinstance(manifest, dict) or manifest.get("name") != "md-viz":
            raise ValueError(f"invalid plugin identity: {name}")
        version = manifest.get("version")
        if not isinstance(version, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.+_-]*", version):
            raise ValueError(f"invalid plugin version: {name}")
        versions[name] = version
    if len(set(versions.values())) != 1:
        raise ValueError(f"Manifest version mismatch across hosts: {versions}")
    version = versions["plugin.json"]
    if requested not in ("auto", version, "v" + version):
        raise ValueError(f"Version mismatch: requested {requested}, plugin manifests have {version}")
    return version


def _check_output(out_dir, targets):
    # Inspect ancestors before creating any directories, including Windows junctions.
    absolute = out_dir.absolute()
    for directory in (*reversed(absolute.parents), absolute):
        try:
            _check_path(directory, directory=True)
        except FileNotFoundError:
            continue
    resolved = out_dir.resolve()
    if resolved.parent == resolved or PLUGIN_DIR.resolve() in (resolved, *resolved.parents):
        raise ValueError("release output cannot be a filesystem root or inside the plugin")
    for target in targets:
        try:
            _check_path(target, directory=False)
        except FileNotFoundError:
            pass


def _publish(archive, checksum, zip_path, sums_path):
    # Commit the ZIP last. Restore the previous digest if that final rename fails.
    backup = checksum.with_name("previous-sums")
    if sums_path.exists():
        shutil.copy2(sums_path, backup)
    checksum.replace(sums_path)
    try:
        archive.replace(zip_path)
    except BaseException:
        if backup.exists():
            backup.replace(sums_path)
        else:
            sums_path.unlink()
        raise


def build_zip(version, out_dir, epoch=None):
    files = read_payload()
    clean_ver = _release_version(files, version)
    if epoch is None:
        epoch = int(os.environ["SOURCE_DATE_EPOCH"]) if "SOURCE_DATE_EPOCH" in os.environ else release_epoch(clean_ver)
    ts = fixed_zip_time(epoch)
    out_dir = Path(out_dir)
    zip_name = f"md-viz-plugin-{clean_ver}.zip"
    zip_path = out_dir / zip_name
    sums_path = out_dir / "SHA256SUMS.txt"
    _check_output(out_dir, (zip_path, sums_path))
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out_dir) as staging:
        archive = Path(staging) / zip_name
        checksum = Path(staging) / sums_path.name
        # Avoid differences between zlib versions on build hosts.
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_STORED) as zf:
            for name, data in files.items():
                info = zipfile.ZipInfo(filename="md-viz/" + name, date_time=ts)
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                zf.writestr(info, data)
            entries = zf.namelist()
        content = archive.read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        checksum.write_bytes(f"{digest}  {zip_name}\n".encode("utf-8"))
        _publish(archive, checksum, zip_path, sums_path)
    return {
        "zip_path": str(zip_path),
        "zip_name": zip_name,
        "bytes": len(content),
        "sha256": digest,
        "entries": entries,
        "sums_path": str(sums_path),
    }


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True, help="auto, a release version, or a v-prefixed tag")
    parser.add_argument("--out", type=Path, default=ROOT / "dist", help="Output directory")
    parser.add_argument("--epoch", type=int, default=None, help="UTC Unix timestamp for the files "
                        "(default: SOURCE_DATE_EPOCH, or the date in CHANGELOG.md)")
    args = parser.parse_args()
    result = build_zip(args.version, args.out, epoch=args.epoch)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, OverflowError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
