import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from emotion import Chunk, STYLES
from fish_voice import prompt_text, TAGS
import books, library, models, server


class FishTest(unittest.TestCase):
    def test_prompts(self):
        self.assertEqual(set(STYLES) - {"自然"}, set(TAGS))
        self.assertEqual(prompt_text(Chunk("你好", "愤怒", 0, 0)), "<|speaker:0|>你好")
        self.assertIn("[angry]", prompt_text(Chunk("你好", "愤怒", 50, 0)))
        self.assertIn("[very angry]", prompt_text(Chunk("你好", "愤怒", 100, 0)))

    def test_voice(self):
        key = "v-" + "a" * 16
        row = dict(voice=key, text="[兴奋:70]你好。", model="fish")
        config = dict(
            mode="solo", fmt="mp3", pause=300, temp=0.72, norm=True, lines=[row]
        )
        book = {key: dict(path=Path("mock")), "vivian": dict(path=None)}
        with (
            patch("library.library", return_value=book),
            patch("library.fish_ready", return_value=True) as ready,
        ):
            library.validate(config)
            self.assertEqual(
                books.generation_settings({"row": row})["model"], "Fish Audio S2 Pro"
            )
            ready.return_value = False
            with self.assertRaisesRegex(ValueError, "安装 Fish"):
                library.validate(config)
            ready.return_value = True
            row["voice"] = "vivian"
            with self.assertRaisesRegex(ValueError, "克隆声线"):
                library.validate(config)

    def test_files(self):
        for asset in models.FISH_ASSETS:
            self.assertRegex(asset["sha256"], r"^[0-9a-f]{64}$")
            self.assertEqual(asset["file"], asset["target"])
        with (
            tempfile.TemporaryDirectory() as d,
            patch.object(models, "FISH", Path(d)),
            patch.object(models, "FISH_ASSETS", [dict(target="mock", size=2)]),
        ):
            self.assertFalse(server.installed("fish"))
            (Path(d) / "mock").write_bytes(b"OK")
            self.assertTrue(server.installed("fish"))
