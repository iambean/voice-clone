import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
import soundfile as sf
import synth
from emotion import Chunk
from segment_retry import LIMITS, checkpoints, generate_segment, split_text


class RetryTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.tmp = Path(d.name)
        self.sample = np.sin(np.arange(2400) * 0.01) * 0.2
        self.row = dict(voice="test", model="qwen", pitch=0, speed=1)
        self.book = {"test": {"path": self.tmp}}

    def test_split_keeps_text(self):
        self.assertEqual(
            split_text("第一小句，第二小句。"), ("第一小句，", "第二小句。")
        )
        self.assertEqual(split_text("你好"), ("你", "好"))
        self.assertIsNone(split_text("你！"))
        for s in [
            "你好，世界！",
            "大家 早上好",
            "a long word here",
            "好久不见……快来！",
        ]:
            a, b = split_text(s)
            self.assertEqual(a + b, s)
            self.assertTrue(a.strip() and b.strip())

    def test_rate_limit_all_engines(self):
        for key, (sr, limit) in LIMITS.items():
            with self.subTest(key=key):
                calls = []

                def gen(text, path, n):
                    calls.append(text)
                    if len(calls) == 1:
                        sf.write(path, np.ones(int(limit * sr) + 1) * 0.9, sr)
                    else:
                        sf.write(
                            path, np.ones(int(limit * sr * 0.55)) * len(calls) / 10, sr
                        )

                out = self.tmp / "0-0.wav"
                generate_segment(out, "甲乙，丙丁。", key, gen, "正在合成")
                self.assertEqual(calls, ["甲乙，丙丁。", "甲乙，", "丙丁。"])
                x, rate = sf.read(out)
                self.assertEqual(rate, sr)
                self.assertGreater(len(x), limit * sr)
                self.assertAlmostEqual(x[0], 0.2, 4)
                self.assertAlmostEqual(x[-1], 0.3, 4)
                if key == "base":
                    plan = ([Chunk("甲乙，丙丁。", "自然", 100, 500)], 250)
                    self.assertEqual(
                        len(synth.process(self.row, 0, self.tmp, plan)), len(x) + 18000
                    )

    def test_warnings_and_single_character(self):
        for error in [
            RuntimeWarning("Segment 1 reached max_mel_tokens"),
            TimeoutError(),
        ]:

            def gen(text, path, n):
                if n == 0:
                    raise error
                sf.write(path, self.sample, 22050)

            generate_segment(self.tmp / "0-0.wav", "甲", "index", gen, "正在合成")
            self.assertEqual(sf.info(self.tmp / "0-0.wav").frames, len(self.sample))

        def unrelated(*args):
            raise RuntimeWarning("other")

        with self.assertRaises(RuntimeWarning):
            generate_segment(
                self.tmp / "0-1.wav", "甲乙", "index", unrelated, "正在合成"
            )

    def test_62_segments_resume_even_after_edit(self):
        # The failed segment and two valid siblings share the last batch.
        chunks = [Chunk(f"台词{i}", "自然", 100, 0) for i in range(62)]
        plans = [(chunks, 0)]
        calls = []
        bad = chunks[60].text

        def gen(model, items, **kw):
            for file, text in items:
                calls.append(text)
                if text == bad or len(items) == 1 and text != "改好了":
                    sf.write(file, np.ones(245000) * 0.5, 24000)
                else:
                    sf.write(file, self.sample, 24000)

        def run(directory, temp=0.72):
            folder = self.tmp / directory
            folder.mkdir()
            with checkpoints(
                [self.row],
                plans,
                folder,
                temp,
                self.book,
                self.tmp,
                root=self.tmp / "cache",
            ):
                synth.render([self.row], folder, temp, plans)
                return synth.process(self.row, 0, folder, plans[0])

        with (
            patch("synth.library", return_value=self.book),
            patch("synth.load", return_value=None),
            patch("synth.gen", gen),
            patch("builtins.print"),
        ):
            with self.assertRaisesRegex(ValueError, "第 61 段.*已保留 61"):
                run("first")
            self.assertLess(len(calls), 75)
            self.assertEqual(len(list((self.tmp / "cache").glob("*.wav"))), 61)
            calls.clear()
            chunks[60] = Chunk("改好了", "自然", 100, 0)
            x = run("second")
            self.assertEqual(calls, ["改好了"])
            self.assertEqual(len(x), 62 * len(self.sample))
            self.assertEqual(list((self.tmp / "cache").glob("*.wav")), [])

    def test_cache_isolation(self):
        plans = [([Chunk("相同文本", "自然", 100, 0)], 0)]

        def cache(t):
            return checkpoints(
                [self.row],
                plans,
                self.tmp,
                t,
                self.book,
                self.tmp,
                root=self.tmp / "cache",
            )

        with self.assertRaises(ValueError), cache(0.72):
            sf.write(self.tmp / "0-0.wav", self.sample, 24000)
            raise ValueError("模拟导出错误")
        with cache(0.81):
            self.assertFalse((self.tmp / "0-0.wav").exists())
        (self.tmp / "ref.wav").write_bytes(b"new")
        with cache(0.72):
            self.assertFalse((self.tmp / "0-0.wav").exists())

    def test_62_segments_repair_and_export(self):
        chunks = [Chunk(f"第{i}句，继续。", "自然", 80, 10) for i in range(62)]
        plans = [(chunks, 130)]
        calls = []

        def gen(model, items, **kw):
            for file, text in items:
                calls.append(text)
                if text == chunks[59].text:
                    sf.write(file, np.ones(245000) * 0.4, 24000)
                else:
                    sf.write(file, self.sample, 24000)

        self.row.update(start=0, pan=0, gain=0)
        dest = self.tmp / "test.wav"
        config = dict(mode="solo", fmt="wav", norm=True, file=str(dest))
        with (
            patch("synth.library", return_value=self.book),
            patch("synth.load", return_value=None),
            patch("synth.gen", gen),
            patch("builtins.print"),
        ):
            synth.render([self.row], self.tmp, 0.72, plans)
            synth.export(config, [self.row], self.tmp, plans)
        self.assertEqual(len(calls), 64)
        self.assertEqual("".join(calls[60:62]), chunks[59].text)
        self.assertEqual(calls[62:], [c.text for c in chunks[60:]])
        self.assertEqual(sf.info(dest).frames, 63 * len(self.sample) + (620 + 130) * 24)
