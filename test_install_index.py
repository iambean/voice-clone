import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
from unittest import TestCase
from unittest.mock import patch

import index_download as dl
import install_index as installer
import references


class DownloadTests(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.item = dict(
            size=6,
            sha256=hashlib.sha256(b"abcdef").hexdigest(),
            file="model",
            target="model",
            repo="test",
            revision="fixed",
        )

    def test_manifest(self):
        items = json.loads(dl.MANIFEST.read_text())
        self.assertEqual(len(items), 14)
        for x in items:
            self.assertRegex(x["revision"], r"^[a-f0-9]{40}$")
            self.assertRegex(x["sha256"], r"^[a-f0-9]{64}$")
            self.assertFalse(Path(x["target"]).is_absolute())
            self.assertNotIn("..", Path(x["target"]).parts)
            self.assertTrue(
                x["file"].endswith((".json", ".yaml", ".model", ".pt", ".safetensors"))
            )

    def test_reuse_and_resume(self):
        path = self.root / ".index-parts" / self.item["sha256"]
        path.mkdir(parents=True)
        (path / "0").write_bytes(b"abc")

        def fetch(url, dest, a, b):
            if a == 0:
                self.assertEqual(dest.read_bytes(), b"abc")
                return
            self.assertTrue(url.endswith("/resolve/fixed/model"))
            dest.write_bytes(b"def")

        with patch.object(dl, "CHUNK", 3), patch.object(dl, "fetch", fetch):
            dl.install_asset(self.item, self.root)
        with patch.object(dl, "fetch", side_effect=AssertionError):
            dl.install_asset(self.item, self.root)
        self.assertEqual((self.root / "model").read_bytes(), b"abcdef")

    def test_no_overwrite(self):
        path = self.root / "model"
        path.write_bytes(b"damaged")
        with self.assertRaises(ValueError):
            dl.install_asset(self.item, self.root)
        self.assertEqual(path.read_bytes(), b"damaged")

    def test_mismatch(self):
        with patch.object(
            dl, "fetch", side_effect=lambda url, p, a, b: p.write_bytes(b"broken")
        ):
            with self.assertRaises(ValueError):
                dl.install_asset(self.item, self.root)
        self.assertFalse((self.root / "model").exists())

    def test_reject_unverified_engine(self):
        archive = self.root / "test.tar.gz"
        with tarfile.open(archive, "w:gz") as out:
            entry = tarfile.TarInfo("src/mlx_indextts/untrusted.py")
            entry.size = 4
            out.addfile(entry, io.BytesIO(b"pass"))
        with self.assertRaises(ValueError):
            installer.unpack(archive)

    def test_no_incomplete_install(self):
        with patch.object(references, "RUNTIME", self.root):
            self.assertFalse(references.available())
