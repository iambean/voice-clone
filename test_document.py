import base64, json, unittest, tempfile, threading
from unittest.mock import patch
from pathlib import Path
import numpy as np
import soundfile as sf
import books, clips


def txt(s):
    return base64.b64encode(s if isinstance(s, bytes) else s.encode()).decode()


def payload(text):
    return dict(
        name="故事.TXT",
        data=txt(text),
        row=dict(voice="v-aaaaaaaaaaaaaaaa", model="qwen"),
        fmt="mp3",
    )


class BookTests(unittest.TestCase):
    def setUp(self):
        fixture = patch(
            "library.library",
            return_value={"v-aaaaaaaaaaaaaaaa": {"name": "测试", "path": None}},
        )
        fixture.start()
        self.addCleanup(fixture.stop)
        fixture2 = patch(
            "books.library",
            return_value={"v-aaaaaaaaaaaaaaaa": {"name": "测试", "path": None}},
        )
        fixture2.start()
        self.addCleanup(fixture2.stop)
        Path("outputs").mkdir(exist_ok=True)

    def test_saved_book_settings(self):
        info = books.prepare(payload("测试文字"))
        info.update(id="a" * 20, complete=True, parts=[])
        summary = books.summary(info)
        self.assertNotIn("row", summary)
        self.assertEqual(summary["settings"]["model"], "Qwen3-TTS Base")
        self.assertEqual(summary["settings"]["source"], "声线自带")
        info["row"].update(model="index", style="冷漠", strength=0, source="Vivian")
        self.assertEqual(
            books.summary(info)["settings"],
            dict(model="IndexTTS-2", style="冷漠", strength=0, source="Vivian"),
        )
        info["row"].update(source="")
        self.assertEqual(books.summary(info)["settings"]["source"], "仅模型预设")
        info["row"].update(model="qwen", voice="vivian")
        self.assertEqual(
            books.summary(info)["settings"]["model"], "Qwen3-TTS CustomVoice"
        )
        self.assertIsNone(books.generation_settings({})["strength"])

    def test_formats(self):
        for s in [
            b"%PDF-1.7",
            b"PK\x03\x04a",
            b"\xd0\xcf\x11\xe0",
            b"\x00ABC",
            b"{\\rtf1",
            "   ",
            "a" * (books.MAX_CHARS + 1),
            b"x" * (books.MAX_BYTES + 1),
        ]:
            with self.subTest(s=str(s)[:10]), self.assertRaises(ValueError):
                books.prepare(payload(s))
        for ext in [".doc", ".docx", ".pdf", ".zip", ".txt.exe"]:
            with self.assertRaises(ValueError):
                books.decode("test" + ext, txt("正文"))
        for enc in ("utf-8-sig", "utf-16", "gb18030"):
            self.assertEqual(
                books.decode("书.txt", txt("第一章".encode(enc)))[0], "第一章"
            )

    def test_limit_and_literal(self):
        info = books.prepare(payload("春天到了。" * 4000))
        self.assertEqual(info["count"], 20000)
        self.assertGreater(info["total"], 1)
        self.assertEqual("".join(info["parts"]).replace("\n", ""), "春天到了。" * 4000)
        self.assertEqual(
            books.batches("【前言】\n[停顿:5秒]风声。"),
            ["（前言）\n（停顿:5秒）风声。"],
        )

    def test_long_book(self):
        for enc in ("utf-8", "utf-16", "gb18030"):
            s = "春风拂面。" * 40000
            data = payload(s.encode(enc))
            self.assertLess(len(json.dumps(data)), books.MAX_REQUEST)
            info = books.prepare(data)
            self.assertEqual(info["count"], 200000)
            self.assertEqual(books.summary(info)["saved"], 0)
            self.assertGreater(info["total"], 80)
            self.assertEqual("".join(info["parts"]).replace("\n", ""), s)
        with self.assertRaisesRegex(ValueError, "2,000 批"):
            books.batches("第一章 内容\n" * 2001)

    def test_pause_and_resume(self):
        stop = threading.Event()
        with (
            tempfile.TemporaryDirectory(dir="outputs") as d,
            patch("books.ROOT", Path(d)),
        ):
            info = books.create(books.prepare(payload("春风又绿江南岸。" * 80)))
            info["file"] = Path(d).name + "/end.mp3"
            calls = []

            def render(cfg, report):
                calls.append(cfg["lines"][0]["text"])
                sf.write(Path("outputs") / cfg["file"], np.zeros(24000), 24000)
                if len(calls) == 1:
                    stop.set()

            self.assertFalse(books.generate(info, render, stop, print))
            stop.clear()
            task = books.read(info["id"])
            self.assertEqual(task["done"], 1)
            self.assertTrue(books.generate(task, render, stop, print))
            self.assertEqual(calls, info["parts"])
            self.assertTrue((Path(d) / "end.mp3").is_file())
            self.assertEqual(books.read(task["id"])["parts"], [])

    def test_cache(self):
        with tempfile.TemporaryDirectory() as d, patch("clips.ROOT", Path(d)):
            row = dict(text="你好。", voice="v-aaaaaaaaaaaaaaaa")
            cfg = dict(lines=[row], pause=300, temp=0.72, norm=True)
            clips.assign(cfg)
            token = row["_take"]
            for suffix in (".wav", ".caf"):
                (Path(d) / (token + suffix)).touch()
            row.update(take=token, start=5, gap=0.8)
            clips.assign(cfg)
            self.assertTrue(row["_reuse"])
            row.update(text="再见。", take=token)
            clips.assign(cfg)
            self.assertFalse(row["_reuse"])
            row.update(take="../../secret")
            clips.assign(cfg)
            self.assertFalse(row["_reuse"])

    def test_take_range_and_privacy(self):
        from http.server import ThreadingHTTPServer
        from urllib.request import Request, urlopen
        from urllib.error import HTTPError
        import server

        with tempfile.TemporaryDirectory() as d, ThreadingHTTPServer(
            ("127.0.0.1", 0), server.Handler
        ) as http:
            host = f"127.0.0.1:{http.server_port}"
            token = "a" * 32 + "-" + "b" * 16
            body = b"RIFF" + bytes(range(128))
            (Path(d) / (token + ".wav")).write_bytes(body)
            (Path(d) / (token + ".caf")).touch()
            url = f"http://{host}/takes/{token}"
            threading.Thread(target=http.serve_forever, daemon=True).start()
            try:
                with patch.object(server, "host", host), patch.object(clips, "ROOT", Path(d)):
                    with urlopen(Request(url, headers={"Range": "bytes=0-1"}), timeout=3) as r:
                        self.assertEqual(r.status, 206)
                        self.assertEqual(r.headers["Content-Range"], f"bytes 0-1/{len(body)}")
                        self.assertEqual(r.headers["Cache-Control"], "no-store")
                        self.assertEqual(r.read(), body[:2])
                    with urlopen(url, timeout=3) as r:
                        self.assertEqual(r.read(), body)
                    for path, status in [(url, 416), (url + ".wav", 404)]:
                        with self.assertRaises(HTTPError) as error:
                            urlopen(Request(path, headers={"Range": "bytes=500-"}), timeout=3)
                        self.assertEqual(error.exception.code, status)
            finally:
                http.shutdown()
