"""Offline regression tests for reproducible preparation."""
import hashlib
import importlib.util
import io
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("prepare_assets", SCRIPTS / "prepare_assets.py")
assets = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assets)


def sha(value):
    return hashlib.sha256(value).hexdigest()


def package(path, members):
    with tarfile.open(path, "w:gz") as archive:
        for name, value in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(value)
            archive.addfile(info, io.BytesIO(value))
    return path


class AssetTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_corrupt_nonempty_file_is_replaced_and_good_cache_is_usable_offline(self):
        dest = self.root / "coco.names"
        dest.write_bytes(b"truncated")

        def download(_, scratch):
            self.assertEqual(dest.read_bytes(), b"truncated")
            result = scratch / "coco.names"
            result.write_bytes(b"verified")
            return result

        with patch.object(assets, "download", side_effect=download) as downloader:
            assets.prepare_file(dest, "source", sha(b"verified"))
            assets.prepare_file(dest, "source", sha(b"verified"))
            self.assertEqual(downloader.call_count, 1)

    def test_failed_and_interrupted_download_leave_original_and_remove_partial(self):
        dest = self.root / "model"
        dest.write_bytes(b"previous bytes")

        def download(_, scratch):
            partial = scratch / "partial"
            partial.write_bytes(b"partial")
            if interrupted:
                raise subprocess.CalledProcessError(1, "dfss")
            return partial

        for interrupted in (False, True):
            with self.subTest(interrupted=interrupted):
                with patch.object(assets, "download", side_effect=download):
                    with self.assertRaises((ValueError, subprocess.CalledProcessError)):
                        assets.prepare_file(dest, "source", sha(b"expected"))
                self.assertEqual(dest.read_bytes(), b"previous bytes")
                self.assertEqual(list(self.root.iterdir()), [dest])

    def test_archive_validated_before_publication_and_full_mode_can_extend_showcase(self):
        dest = self.root / "BM1684X"
        required = {"int8.bmodel": sha(b"m")}
        members = {"BM1684X/int8.bmodel": b"bad", "BM1684X/fp.bmodel": b"f",
                   "../unexpected": b"never write outside staging"}
        def download(_, scratch):
            return package(scratch / "models.tgz", members)

        with patch.object(assets, "download", side_effect=download):
            with self.assertRaises(ValueError):
                assets.prepare_bundle(dest, "url", required)
            self.assertEqual(list(dest.iterdir()), [])
            members["BM1684X/int8.bmodel"] = b"m"
            assets.prepare_bundle(dest, "url", required, selected_only=True)
            self.assertEqual([p.name for p in dest.iterdir()], ["int8.bmodel"])
            required["fp.bmodel"] = sha(b"f")
            assets.prepare_bundle(dest, "url", required, "*.bmodel", 2)
        self.assertTrue(assets.matches(dest / "fp.bmodel", sha(b"f")))
        self.assertFalse((self.root / "unexpected").exists())

    def test_short_archive_reports_failure_without_replacing_model(self):
        dest = self.root / "BM1684X"
        dest.mkdir()
        (dest / "int8.bmodel").write_bytes(b"previous")
        def download(_, scratch):
            archive = scratch / "model.tgz"
            archive.write_bytes(b"not a complete tar.gz")
            return archive
        with patch.object(assets, "download", side_effect=download), self.assertRaises(tarfile.TarError):
            assets.prepare_bundle(dest, "url", {"int8.bmodel": sha(b"good")})
        self.assertEqual((dest / "int8.bmodel").read_bytes(), b"previous")
        self.assertEqual(len(list(dest.iterdir())), 1)


class CheckoutTests(unittest.TestCase):
    def test_ref_pin_branch_override_and_existing_checkout(self):
        git = shutil.which("git")
        bash = shutil.which("bash")
        if git and not bash and os.name == "nt":
            candidate = Path(git).resolve().parents[1] / "bin/bash.exe"
            if candidate.is_file():
                bash = str(candidate)
        if not git or not bash:
            self.skipTest("git and bash required")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            scripts = root / "scripts"
            scripts.mkdir()
            shutil.copy2(SCRIPTS / "prepare.sh", scripts)
            sample = root / "upstream" / "sample/YOLOv8_plus_det/scripts"
            sample.mkdir(parents=True)
            up = root / "upstream"
            def run_git(*command):
                return subprocess.check_output([git, "-C", str(up), "-c", "user.name=Test",
                    "-c", "user.email=fixture@example.invalid", *command], text=True).strip()
            run_git("init", "-q")
            (sample / "download.sh").write_text("old")
            run_git("add", ".")
            run_git("commit", "-qm", "first")
            old = run_git("rev-parse", "HEAD")
            (sample / "download.sh").write_text("new")
            run_git("commit", "-qam", "second")
            branch = run_git("symbolic-ref", "--short", "HEAD")
            bindir = root / "stub"
            bindir.mkdir()
            for name in ["make", "cmake", "g++", "pkg-config", "python3"]:
                stub = bindir / name
                stub.write_bytes(b"#!/bin/sh\nexit 0\n")
                stub.chmod(0o755)
            # Use a relative PATH entry inside bash so Git for Windows and Linux
            # resolve the exact same fixture tools and local URL.
            env = dict(os.environ, SOPHON_DEMO_REPO=up.as_posix())
            def run_prepare(dest, **refs):
                config = {**env, "SOPHON_DEMO_REF": "", "SOPHON_DEMO_BRANCH": "", **refs}
                return subprocess.run([bash, "-c", 'export PATH="$PWD/stub:$PATH"; bash scripts/prepare.sh "$1"', "_", dest],
                                      cwd=root, env=config, check=True, capture_output=True)
            def script(dest):
                return (root / dest / "sample/YOLOv8_plus_det/scripts/download.sh").read_text()
            run_prepare("pinned", SOPHON_DEMO_REF=old)
            self.assertEqual(script("pinned"), "old")
            run_prepare("pinned", SOPHON_DEMO_BRANCH=branch)
            self.assertEqual(script("pinned"), "old")
            run_prepare("branch", SOPHON_DEMO_BRANCH=branch)
            self.assertEqual(script("branch"), "new")


if __name__ == "__main__":
    unittest.main()
