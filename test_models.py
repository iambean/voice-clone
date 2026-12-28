"""Offline tests: never install or upload real models."""

import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer
import models
import server
import download_models


class ModelTests(unittest.TestCase):
    def test_manifest(self):
        self.assertEqual(set(models.ASSETS), set(models.SOURCES))
        for items in models.ASSETS.values():
            names = {i["file"] for i in items}
            self.assertIn("model.safetensors", names)
            self.assertIn("speech_tokenizer/model.safetensors", names)
            self.assertEqual(len(names), len(items))
            for i in items:
                self.assertRegex(i["sha256"], "^[0-9a-f]{64}$")
                self.assertTrue(i["file"].endswith((".json", ".txt", ".safetensors")))
                self.assertNotIn("..", Path(i["file"]).parts)
                self.assertFalse(Path(i["file"]).is_absolute())

    def test_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = [dict(file="config.json", size=2, sha256="mock")]
            with (
                patch.object(download_models, "MODELS", root),
                patch.dict(models.ASSETS, base=files),
                patch.object(download_models, "install_asset") as send,
            ):
                target = root / models.SOURCES["base"][0]

                def install(item, folder):
                    self.assertEqual(item["revision"], models.SOURCES["base"][1])
                    (folder / item["file"]).write_text("{}")

                send.side_effect = install
                download_models.download("base")
                self.assertTrue(models.ready(target))
                download_models.download("base")
                self.assertEqual(send.call_count, 1)
                (target / "config.json").write_text("{")
                self.assertFalse(models.ready(target))

    def test_api(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as http:
            host = "127.0.0.1:" + str(http.server_port)
            origin = "http://" + host

            def post(payload, site=origin):
                req = Request(
                    origin + "/models/install",
                    data=json.dumps(payload).encode(),
                    headers={"Content-Type": "application/json", "Origin": site},
                )
                with urlopen(req, timeout=4) as resp:
                    return json.load(resp)

            threading.Thread(target=http.serve_forever, daemon=True).start()
            try:
                with (
                    patch.object(server, "host", host),
                    patch.object(server, "url", origin),
                    patch.object(server, "state", dict(phase="ready")),
                    patch.object(server, "installed", return_value=False),
                    patch.object(server, "install_model") as run,
                ):
                    for bad in [
                        dict(model="../path", confirm=True),
                        dict(model="base", confirm=False),
                        dict(model="custom", confirm=True, args=["anything"]),
                    ]:
                        with self.assertRaises(HTTPError) as ctx:
                            post(bad)
                        self.assertEqual(ctx.exception.code, 400)
                    with self.assertRaises(HTTPError) as ctx:
                        post(dict(model="base", confirm=True), "https://example.org")
                    self.assertEqual(ctx.exception.code, 403)
                    run.assert_not_called()
                    self.assertTrue(post(dict(model="base", confirm=True))["ok"])
                    with self.assertRaises(HTTPError) as ctx:
                        post(dict(model="custom", confirm=True))
                    self.assertEqual(ctx.exception.code, 409)
                    run.assert_called_once_with("base")
            finally:
                http.shutdown()
