#!/usr/bin/env python3
# Adapted from Technoetic/webapp7 v0.5.0 (MIT, Copyright (c) 2026 Technoetic).
"""Check local plugin registration with trusted host CLIs in disposable profiles."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

if __package__:
    from .build_release_zip import read_payload
else:
    from build_release_zip import read_payload

ROOT = Path(__file__).resolve().parents[1]
NAME = "md-viz"
MARKET = "technoetic-md-viz"
IDENTITY = f"{NAME}@{MARKET}"
HOSTS = ("claude", "codex", "agy")


def environment(home: Path) -> dict[str, str]:
    keep = "SYSTEMROOT SYSTEMDRIVE WINDIR COMSPEC PROGRAMFILES PATHEXT PATH".split()
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    for key, directory in {
        "HOME": ".", "USERPROFILE": ".", "TEMP": "tmp", "TMP": "tmp", "TMPDIR": "tmp",
        "APPDATA": "roaming", "LOCALAPPDATA": "local", "CLAUDE_CONFIG_DIR": "claude",
        "CODEX_HOME": "codex", "XDG_CONFIG_HOME": "config", "XDG_CACHE_HOME": "cache",
        "XDG_DATA_HOME": "data", "XDG_STATE_HOME": "state", "XDG_RUNTIME_DIR": "runtime",
    }.items():
        path = home / directory
        path.mkdir(mode=0o700, exist_ok=True)
        env[key] = str(path)
    env.update(HOMEDRIVE=home.drive, HOMEPATH=str(home)[len(home.drive):], CI="1",
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
               DISABLE_AUTOUPDATER="1", CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
               DISABLE_TELEMETRY="1", PYTHONDONTWRITEBYTECODE="1")
    return env


def stage(repo: Path) -> tuple[str, dict[Path, bytes]]:
    """Copy only the two local catalogs and the plugin, keeping original bytes for comparison."""
    relative = Path("plugins") / NAME
    for catalog, source in (
        (".claude-plugin/marketplace.json", "./plugins/md-viz"),
        (".agents/plugins/marketplace.json", {"source": "local", "path": "./plugins/md-viz"}),
    ):
        path = ROOT / catalog
        if not path.resolve().is_relative_to(ROOT):
            raise ValueError("external catalog")
        data = path.read_bytes()
        market = json.loads(data)
        entry, = market["plugins"]
        if market["name"] != MARKET or entry["name"] != NAME or entry["source"] != source:
            raise ValueError("expected local catalog")
        (repo / catalog).parent.mkdir(parents=True)
        (repo / catalog).write_bytes(data)
    files = {Path(rel): data for rel, data in read_payload().items()}
    for rel, data in files.items():
        target = repo / relative / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    version = json.loads(files[Path("plugin.json")])["version"]
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("invalid plugin version")
    return version, files


def verify(host: str, command: str) -> dict:
    result = {"ok": False, "step": "find"}
    try:
        exe = shutil.which(command)
        if not exe:
            return {**result, "error": "missing_cli"}
        exe = os.path.abspath(exe)
        with tempfile.TemporaryDirectory(prefix="md-viz-") as tmp:
            root = Path(tmp).resolve()
            home, repo = root / "home", root / "repo"
            plugin = repo / "plugins" / NAME
            result["step"] = "stage"
            env = environment(home)
            expected, files = stage(repo)
            result.update(matched=0, total=len(files))
            # Windows npm launchers can be interpreted by cmd even with shell=False.
            if Path(exe).suffix.lower() in (".bat", ".cmd") and re.search(r'[&|<>^%!"]', exe + str(repo)):
                return {**result, "error": "unsafe_batch_path"}

            def run(step, *args, cwd=root):
                result["step"] = step
                proc = subprocess.run([exe, *args], cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                      capture_output=True, check=True, timeout=45)
                return proc.stdout.decode("utf-8-sig")

            # Never include raw CLI output, paths, or exception messages in the report.
            version = re.search(r"\b\d+\.\d+\.\d+\b", run("version", "--version"))
            if not version:
                return {**result, "error": "invalid_version"}
            result["version"] = version.group()
            if host == "claude":
                run("validate_plugin", "plugin", "validate", ".", cwd=plugin)
                run("validate_marketplace", "plugin", "validate", ".", cwd=repo)
                run("marketplace", "plugin", "marketplace", "add", str(repo), "--json")
                run("install", "plugin", "install", IDENTITY)
                entries = json.loads(run("list", "plugin", "list", "--json"))
                entry, = [e for e in entries if e["id"] == IDENTITY]
                installed = entry["installPath"]
            elif host == "codex":
                run("marketplace", "plugin", "marketplace", "add", str(repo))
                installed = json.loads(run("install", "plugin", "add", IDENTITY, "--json"))["installedPath"]
                entries = json.loads(run("list", "plugin", "list", "--marketplace", MARKET, "--json"))
                entry, = [e for e in entries["installed"] if e["pluginId"] == IDENTITY and e["installed"] is True]
            else:
                report = json.loads(run("validate_plugin", "plugin", "validate", "--strict", "--json", ".", cwd=plugin))
                if report["components"]["skills"] != 1:
                    return {**result, "error": "unexpected_skill_count"}
                run("install", "plugin", "install", ".", cwd=plugin)
                entries = json.loads(run("list", "plugin", "list", "--json"))
                entry, = [e for e in entries if e["name"] == NAME]
                installed = entry["path"]

            result.update(step="registration", enabled=entry["enabled"] is True)
            if entry["version"] != expected or not result["enabled"]:
                return {**result, "error": "registration_mismatch"}
            result.update(step="files", plugin=expected)
            path = Path(installed)
            if ".." in path.parts or home not in path.parents or home not in path.resolve().parents:
                return {**result, "error": "outside_profile"}
            for rel, content in files.items():
                target = path / rel
                if home not in target.resolve().parents:
                    return {**result, "error": "outside_profile"}
                if target.is_file() and target.read_bytes() == content:
                    result["matched"] += 1
            if result["matched"] != len(files):
                return {**result, "error": "file_mismatch"}
        result.pop("step")
        result["ok"] = True
    except subprocess.CalledProcessError as exc:
        result.update(error="cli_failed", exit_code=exc.returncode)
    except subprocess.TimeoutExpired:
        result["error"] = "timeout"
    except (OSError, ValueError, TypeError, KeyError, RuntimeError) as exc:
        result["error"] = type(exc).__name__
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, epilog="Without flags, check all three hosts on PATH.")
    for host in HOSTS:
        parser.add_argument("--" + host, nargs="?", const=host, metavar="EXE",
                            help=f"Check {host} using an executable path or {host} on PATH.")
    selected = {k: v for k, v in vars(parser.parse_args(argv)).items() if v is not None}
    results = {key: verify(key, cmd) for key, cmd in (selected or {h: h for h in HOSTS}).items()}
    print(json.dumps(results, indent=2))
    return 0 if all(r["ok"] for r in results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
