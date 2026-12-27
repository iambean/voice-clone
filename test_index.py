import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
import numpy as np
import references
from library import validate
from emotion import compile_line, compile_script
import synth


class IndexTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        bank = patch.object(references, "BANK", Path(tmp.name))
        bank.start()
        self.addCleanup(bank.stop)
        voices = {
            "v-aaaaaaaaaaaaaaaa": {"name": "测试", "path": Path(tmp.name)},
            "vivian": {"name": "Vivian", "path": None},
        }
        for module in ("library", "synth"):
            fixture = patch(module + ".library", return_value=voices)
            fixture.start()
            self.addCleanup(fixture.stop)
        self.row = dict(
            voice="v-aaaaaaaaaaaaaaaa",
            model="index",
            source="示例",
            style="自然",
            strength=80,
            text="[愤怒:100]甲。\n[冷漠]乙。[停顿:0.3秒][愤怒:0]丙。",
        )
        self.data = dict(
            lines=[self.row], mode="solo", pause=400, fmt="wav", temp=0.72, norm=True
        )
        self.audio = dict(source="示例", style="愤怒", data="test")
        self.decode = lambda path, data: (path / "ref.wav").write_bytes(data.encode())
        self.key = references.add_reference(self.audio, self.decode)

    def test_reference_persistence_and_removal(self):
        with self.assertRaises(ValueError):
            references.add_reference(self.audio, self.decode)
        with self.assertRaises(ValueError):
            references.remove_reference("../")
        self.assertEqual(references.catalog()[self.key]["style"], "愤怒")
        references.remove_reference(self.key)
        self.assertFalse(references.catalog())
        with (
            patch("references.available", return_value=True),
            self.assertRaisesRegex(ValueError, "来源"),
        ):
            validate(self.data)

    def test_routes_and_pauses(self):
        with patch("references.available", return_value=True):
            validate(self.data)
        plan = list(compile_script(self.data, {}))
        self.assertEqual([c.before for c in plan[0][0]], [0, 400, 300])
        with patch("synth.render_index") as send:
            synth.render([self.row], references.BANK, 0.72, plan)
            jobs, temp = send.call_args.args
            self.assertEqual([j["ref"] for j in jobs], [self.key, None, None])
            self.assertEqual([j["strength"] for j in jobs], [100, 80, 0])
            self.assertEqual([j["text"] for j in jobs], ["甲。", "乙。", "丙。"])
        x = np.sin(np.arange(22050) * 0.05).astype("f")
        y = synth.adjust(x, self.row, plan[0][0][0])
        self.assertEqual(len(y), 24000)

    def test_legacy_and_incompatible(self):
        del self.row["model"]
        with patch("library.ready", return_value=True):
            validate(self.data)
        self.assertEqual(self.row["model"], "qwen")
        self.row["model"] = "index"
        with (
            patch("references.available", return_value=False),
            self.assertRaisesRegex(ValueError, "未就绪"),
        ):
            validate(self.data)
        self.row["model"] = "bad"
        with self.assertRaises(ValueError):
            validate(self.data)
        self.row.update(model="index", voice="vivian")
        with (
            patch("library.BUILTINS", {"vivian": "Vivian"}),
            self.assertRaisesRegex(ValueError, "内置角色"),
        ):
            validate(self.data)

    def test_vivian_protected(self):
        p = references.BANK / "vivian-1"
        p.mkdir()
        (p / "ref.wav").touch()
        (p / "meta.json").write_text('{"source":"Vivian","style":"自然"}')
        with self.assertRaises(ValueError):
            references.remove_reference(p.name)
        self.row.update(text="[自然]一[默认]二", source="Vivian")
        chunks, _ = compile_line(self.row, False, 300)
        self.assertEqual(
            [references.resolve(self.row, c, references.catalog()) for c in chunks],
            [p.name, p.name],
        )
