import unittest, tempfile, pathlib, json
from unittest.mock import patch
import shelf


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        self.key = "b" * 20
        self.cloud = root / "cloud"
        self.cloud.mkdir()
        self.name = "Voice-20000101-000000-abcdef.mp3"
        self.audio = root / self.name
        self.audio.write_bytes(b"local-only-test")
        patchers = [
            patch.object(shelf, "CLOUD", self.cloud),
            patch.object(shelf, "OUTPUT", root),
            patch.object(shelf.books, "ROOT", root / "jobs"),
            patch.object(shelf, "status", return_value="uploaded"),
        ]
        for p in patchers:
            p.start()
            self.addCleanup(p.stop)
        self.item = dict(id=self.key, file=self.name, complete=True, name="../测试")
        shelf.books.store(self.item)

    def test_roundtrip(self):
        self.assertEqual(shelf.describe(self.key)["state"], "absent")
        self.assertEqual(list(self.cloud.iterdir()), [])
        a = shelf.publish(self.key)
        self.assertTrue(a["managed"])
        self.assertEqual(a, shelf.publish(self.key))
        self.assertEqual(len(list((self.cloud / shelf.FOLDER).iterdir())), 1)
        self.assertEqual(shelf.withdraw(self.key)["state"], "absent")
        self.assertTrue(self.audio.exists())

    def test_modified(self):
        s = shelf.publish(self.key)
        f = self.cloud / shelf.FOLDER / s["name"]
        f.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            shelf.publish(self.key)
        with self.assertRaises(ValueError):
            shelf.withdraw(self.key)
        self.assertEqual(f.read_bytes(), b"changed")

    def test_private(self):
        with patch.object(shelf, "status", return_value="shared"):
            with self.assertRaises(ValueError):
                shelf.publish(self.key)
        (self.cloud / shelf.FOLDER).symlink_to(self.cloud)
        with self.assertRaises(ValueError):
            shelf.publish(self.key)

    def test_invalid(self):
        for f in ("../abc.wav", "ref.wav", "Voice-20000101-000000-abcdef.txt"):
            self.item["file"] = f
            shelf.books.store(self.item)
            with self.assertRaises(ValueError):
                shelf.publish(self.key)

    def test_delete_local_only(self):
        self.item["file"] = "Voice-20000101-000000-bbbbbb.mp3"
        self.audio = self.audio.rename(self.audio.with_name(self.item["file"]))
        shelf.books.store(self.item)
        a = shelf.publish(self.key)
        with patch.object(shelf, "locate", side_effect=AssertionError):
            shelf.delete_book(self.key)
        self.assertTrue((self.cloud / shelf.FOLDER / a["name"]).is_file())
        self.assertFalse(self.audio.exists())
        self.assertEqual(shelf.books.listing(), [])

    def test_delete_cloud(self):
        self.item["file"] = "Voice-20000101-000000-bbbbbb.mp3"
        self.audio = self.audio.rename(self.audio.with_name(self.item["file"]))
        shelf.books.store(self.item)
        a = shelf.publish(self.key)
        dest = self.cloud / shelf.FOLDER / a["name"]
        with self.assertRaises(ValueError):
            shelf.delete_book(self.key, "false")
        dest.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            shelf.delete_book(self.key, True)
        self.assertTrue(self.audio.exists())
        dest.write_bytes(self.audio.read_bytes())
        shelf.delete_book(self.key, True)
        self.assertFalse(dest.exists())
        self.assertFalse(self.audio.exists())
        self.assertEqual(shelf.books.listing(), [])

    def test_one_book_auto_publish(self):
        marker = shelf.books.ROOT / self.key / "publish-on-complete.json"
        self.assertIsNone(shelf.publish_completed(self.item))
        marker.write_text(
            json.dumps(dict(id=self.key, file=self.name, target="icloud"))
        )
        self.assertIsNone(shelf.publish_completed(dict(self.item, complete=False)))
        self.assertIsNone(shelf.publish_completed(dict(self.item, file="other.mp3")))
        self.assertTrue(marker.exists())
        self.assertIn("已确认上传", shelf.publish_completed(self.item))
        self.assertFalse(marker.exists())
        self.assertEqual(len(list((self.cloud / shelf.FOLDER).iterdir())), 1)
        self.assertIsNone(shelf.publish_completed(self.item))

    def test_new_book_publish_choice(self):
        with self.assertRaises(ValueError):
            shelf.books.create({"fmt": "mp3"}, auto="false")
        for enabled in (True, False):
            info = shelf.books.create({"fmt": "mp3", "name": "测试"}, auto=enabled)
            self.assertEqual(
                shelf.books.summary(shelf.books.read(info["id"]))["autoPublish"],
                enabled,
            )
            audio = shelf.OUTPUT / info["file"]
            audio.write_bytes(b"test")
            info["complete"] = True
            shelf.books.store(info)
            result = shelf.publish_completed(info)
            self.assertEqual(bool(result), enabled)
            if enabled:
                self.assertIn("已确认上传", result)
            self.assertFalse(shelf.books.auto_publish(info))
