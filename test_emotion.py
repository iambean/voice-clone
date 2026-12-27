import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from emotion import compile_line, compile_script
from synth import process


def plan(text, builtin=True, strength=60):
    return compile_line(dict(text=text, style="严肃", strength=strength), builtin, 300)


class EmotionTests(unittest.TestCase):
    def test_inline(self):
        chunks, tail = plan(
            "甲【激昂：95】乙\n丙[停顿:0.54秒]\n[冷漠]丁[默认]戊[停顿:1]", strength=35
        )
        self.assertEqual([c.text for c in chunks], list("甲乙丙丁戊"))
        self.assertEqual([c.before for c in chunks], [0, 0, 300, 540, 0])
        self.assertEqual([c.strength for c in chunks], [35, 95, 95, 35, 35])
        self.assertEqual(
            [c.style for c in chunks], ["严肃", "激昂", "激昂", "冷漠", "严肃"]
        )
        self.assertEqual(tail, 1000)

    def test_long(self):
        chunks, _ = plan("[兴奋:88]" + "哈" * 75)
        self.assertEqual([len(c.text) for c in chunks], [29, 29, 17])
        self.assertTrue(
            all(c.strength == 88 and "兴奋" in c.direction() for c in chunks)
        )

    def test_direction(self):
        chunks, _ = plan("[情感:逐渐加重语气]甲[愤怒:0]乙[自然]丙")
        self.assertIn("逐渐加重语气", chunks[0].direction())
        self.assertIsNone(chunks[1].direction())
        self.assertIsNone(chunks[2].direction())
        self.assertEqual(chunks[1].effects(), (1, 0, 1))

    def test_clone(self):
        chunks, _ = plan("[兴奋:60]甲\n乙[兴奋:100]丙", False)
        self.assertEqual(chunks[1].before, 210)
        self.assertGreater(chunks[2].effects()[0], chunks[0].effects()[0])
        with self.assertRaises(ValueError):
            plan("[情感:压低声音]甲", False)

    def test_errors(self):
        for text in [
            "[冷漠]",
            "[愤怒:101]甲",
            "[情感:]乙",
            "[笑]甲",
            "[停顿:16]甲",
            "[激昂甲",
            "[激[冷漠]]甲",
        ]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                plan(text)
        with self.assertRaises(ValueError):
            plan("你好", strength=True)
        with self.assertRaises(ValueError):
            list(
                compile_script(
                    dict(
                        lines=[
                            dict(
                                voice="v-aaaaaaaaaaaaaaaa",
                                style="自然",
                                text="甲[冷漠]" * 151,
                            )
                        ],
                        pause=300,
                    ),
                    {},
                )
            )

    def test_silence_after_processing(self):
        row = dict(voice="v-aaaaaaaaaaaaaaaa", pitch=0, speed=1.3)
        timeline = plan("[停顿:0.1]甲[停顿:0.625][愤怒:90]乙[停顿:0.25]", False)
        with (
            patch("synth.sf.read", return_value=(np.ones(500), 24000)),
            patch("synth.adjust", return_value=np.ones(400)),
        ):
            samples = process(row, 0, Path("."), timeline)
        self.assertEqual(len(samples), 2400 + 400 + 15000 + 400 + 6000)
        self.assertEqual(
            np.flatnonzero(samples).tolist(),
            list(range(2400, 2800)) + list(range(17800, 18200)),
        )


if __name__ == "__main__":
    unittest.main()
