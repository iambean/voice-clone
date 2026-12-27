import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import library
from models import ready
from emotion import split as split_parts


def split(text):
    return list(split_parts(text))


class TestStudio(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        context = patch.multiple(
            library, PROFILES=self.root, BUILTINS={}, BASE=self.root / "missing"
        )
        context.start()
        self.addCleanup(context.stop)

    def test_empty_and_missing_models(self):
        self.assertFalse(ready(self.root))
        self.assertEqual(library.library(), {})
        with self.assertRaises(ValueError):
            library.validate(
                {
                    "mode": "solo",
                    "fmt": "wav",
                    "pause": 300,
                    "temp": 0.7,
                    "norm": True,
                    "lines": [{"voice": "unknown", "text": "你好"}],
                }
            )

    def test_manage(self):
        key = "v-" + "a" * 16
        p = self.root / key
        p.mkdir()
        for name in ["name.txt", "ref.wav", "ref.txt"]:
            (p / name).write_text("test")
        library.manage({"id": key, "action": "rename", "name": "示例"})
        self.assertEqual(library.library()[key]["name"], "示例")
        library.manage({"id": key, "action": "delete"})
        self.assertEqual(library.library(), {})
        self.assertFalse(p.exists())

    def test_segments(self):
        text = "你好，今天开始录音。" * 20
        parts = split(text)
        self.assertTrue(all(len(s) <= 29 for s in parts))
        self.assertEqual("".join(parts), text)
        self.assertEqual(split("早上好。\n晚上好。"), ["早上好。", "晚上好。"])


if __name__ == "__main__":
    unittest.main()
