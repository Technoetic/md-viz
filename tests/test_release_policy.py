"""Exercise the release policy in temporary copies of the plugin and builder."""
from contextlib import contextmanager
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile


ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def linked_directory(path, target):
    if os.name == "nt":
        # Unlike Windows symlinks, local junctions do not require developer mode.
        subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(path), str(target)],
                       check=True, capture_output=True, timeout=10)
    else:
        path.symlink_to(target, target_is_directory=True)
    try:
        yield
    finally:
        if os.name == "nt":
            path.rmdir()
        else:
            path.unlink()


class ReleasePolicyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / "fixture repo"
        self.plugin = self.root / "plugins/md-viz"
        self.script = self.root / "tools/build_release_zip.py"
        self.script.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "tools/build_release_zip.py", self.script)
        shutil.copytree(ROOT / "plugins/md-viz", self.plugin, symlinks=True,
                        ignore=shutil.ignore_patterns("__pycache__"))
        spec = importlib.util.spec_from_file_location("release_fixture", self.script)
        self.builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.builder)
        self.version = json.loads((self.plugin / "plugin.json").read_bytes())["version"]
        self.out = self.base / "release"
        self.out.mkdir()
        self.archive = self.out / f"md-viz-plugin-{self.version}.zip"
        self.sums = self.out / "SHA256SUMS.txt"
        self.archive.write_bytes(b"prior archive")
        self.sums.write_bytes(b"prior checksum")

    def assert_preserved(self):
        self.assertEqual(self.archive.read_bytes(), b"prior archive")
        self.assertEqual(self.sums.read_bytes(), b"prior checksum")
        self.assertEqual(set(self.out.iterdir()), {self.archive, self.sums})

    def assert_rejected(self, reason):
        with self.assertRaisesRegex(ValueError, reason):
            self.builder.build_zip("auto", self.out)
        self.assert_preserved()

    def test_cli_exact_payload_canonical_order_default_epoch_and_checksum(self):
        env = os.environ.copy()
        env.pop("SOURCE_DATE_EPOCH", None)
        args = [sys.executable, "-B", str(self.script), "--version", "auto", "--out", str(self.out)]
        result = subprocess.run(args, cwd=self.base, env=env, check=True,
                                capture_output=True, timeout=20)
        meta = json.loads(result.stdout)
        data = self.archive.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        payload = self.builder.read_payload()
        self.assertEqual(len(payload), 14)
        self.assertEqual(set(payload), self.builder.PLUGIN_FILES)
        names = ["md-viz/" + key for key in sorted(payload)]
        self.assertEqual(meta, {
            "zip_name": self.archive.name, "zip_path": str(self.archive),
            "bytes": len(data), "sha256": digest, "entries": names, "sums_path": str(self.sums),
        })
        self.assertEqual(self.sums.read_bytes(), f"{digest}  {self.archive.name}\n".encode())
        with zipfile.ZipFile(self.archive) as zip_file:
            self.assertEqual(zip_file.namelist(), names)
            for key, contents in payload.items():
                info = zip_file.getinfo("md-viz/" + key)
                self.assertEqual(info.date_time, (2026, 11, 22, 0, 0, 0))
                self.assertEqual(info.compress_type, zipfile.ZIP_STORED)
                self.assertEqual(zip_file.read(info), contents)
                self.assertEqual(contents, (self.plugin / key).read_bytes())
        # A CRLF checkout and a tagged release must produce the default ZIP bytes.
        (self.plugin / "README.md").write_bytes(payload["README.md"].replace(b"\n", b"\r\n"))
        self.builder.build_zip("v" + self.version, self.out, epoch=1795305600)
        self.assertEqual(data, self.archive.read_bytes())
        with mock.patch.dict(os.environ, {"SOURCE_DATE_EPOCH": "1795392000"}):
            self.builder.build_zip(self.version, self.out)
            with zipfile.ZipFile(self.archive) as zip_file:
                self.assertEqual(zip_file.infolist()[0].date_time, (2026, 11, 23, 0, 0, 0))
            self.builder.build_zip(self.version, self.out, epoch=1795305600)
            self.assertEqual(data, self.archive.read_bytes())

    def test_extra_missing_and_unexpected_directories_are_rejected(self):
        extra = self.plugin / ".local-note"
        extra.write_bytes(b"unlisted")
        self.assert_rejected("unexpected plugin entry")
        extra.unlink()
        extra.mkdir()
        self.assert_rejected("unexpected plugin entry")
        extra.rmdir()
        (self.plugin / "skills/md-viz/SKILL.md").unlink()
        self.assert_rejected("missing plugin files")

    def test_ordinary_cache_files_only_and_no_loose_bytecode(self):
        normal = self.builder.read_payload()
        cache = self.plugin / "skills/md-viz/scripts/__pycache__"
        cache.mkdir()
        pyc = cache / "badge.cpython-312.pyc"
        pyc.write_bytes(b"generated")
        self.assertEqual(normal, self.builder.read_payload())
        pyc.rename(cache.parent / pyc.name)
        self.assert_rejected("unexpected plugin entry")
        (cache.parent / pyc.name).unlink()
        (cache / "unlisted.txt").touch()
        self.assert_rejected("unexpected plugin entry")
        (cache / "unlisted.txt").unlink()
        pyc.mkdir()
        self.assert_rejected("unlinked regular file")
        pyc.rmdir()
        os.link(self.sums, pyc)
        self.assert_rejected("unlinked regular file")

    def test_linked_manifest_rejected_before_read(self):
        manifest = self.plugin / "plugin.json"
        manifest.unlink()
        outside = self.base / "outside"
        outside.write_bytes(b"invalid JSON")
        os.link(outside, manifest)
        self.assert_rejected("unlinked regular file")
        if os.name != "nt":
            manifest.unlink()
            manifest.symlink_to(outside)
            self.assert_rejected("linked path")

    def test_directory_links_rejected_at_every_boundary(self):
        cache = self.plugin / "skills/md-viz/scripts/__pycache__"
        cache.mkdir()
        for path in (cache, self.plugin / "skills", self.plugin, self.plugin.parent, self.root):
            with self.subTest(path=path.name):
                moved = self.base / "linked directory"
                path.rename(moved)
                with linked_directory(path, moved):
                    self.assert_rejected("linked path")
                moved.rename(path)

    def test_manifest_and_cli_versions_must_be_safe_and_agree(self):
        with self.assertRaisesRegex(ValueError, "Version mismatch"):
            self.builder.build_zip("0.0.0-mismatch", self.out)
        manifest = self.plugin / "plugin.json"
        obj = json.loads(manifest.read_bytes())
        for version, error in (("1/../../other", "invalid plugin version"),
                               ("1:alt", "invalid plugin version"),
                               ("0.0.0-mismatch", "Manifest version mismatch")):
            with self.subTest(version=version):
                obj["version"] = version
                manifest.write_text(json.dumps(obj), encoding="utf-8")
                self.assert_rejected(error)

    def test_output_may_not_overlap_payload_or_follow_links(self):
        with self.assertRaisesRegex(ValueError, "filesystem root"):
            self.builder._check_output(Path(self.base.anchor), ())
        for target in (self.plugin, self.plugin / "dist"):
            with self.assertRaisesRegex(ValueError, "inside the plugin"):
                self.builder.build_zip("auto", target)
        self.assertFalse((self.plugin / "dist").exists())
        alias = self.base / "alias"
        with linked_directory(alias, self.out):
            with self.assertRaisesRegex(ValueError, "linked path"):
                self.builder.build_zip("auto", alias / "child")
            self.assertFalse((self.out / "child").exists())
        for target in (self.archive, self.sums):
            external = self.base / "other file"
            os.link(target, external)
            self.assert_rejected("unlinked regular file")
            external.unlink()

    def test_failed_staging_keeps_both_outputs(self):
        with mock.patch.object(zipfile.ZipFile, "writestr", side_effect=OSError("simulated write")):
            with self.assertRaisesRegex(OSError, "simulated write"):
                self.builder.build_zip("auto", self.out)
        self.assert_preserved()

    def test_failed_final_rename_restores_checksum(self):
        replace = os.replace

        def fail_archive(src, dst):
            if Path(dst) == self.archive:
                raise PermissionError("archive locked")
            return replace(src, dst)

        with mock.patch.object(os, "replace", side_effect=fail_archive):
            with self.assertRaisesRegex(PermissionError, "archive locked"):
                self.builder.build_zip("auto", self.out)
        self.assert_preserved()
