import json, os, tempfile, sys, subprocess, unittest
from pathlib import Path
from unittest.mock import patch
import studio_config as cfg
import library


class ConfigurationTests(unittest.TestCase):
    def test_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "studio.local.json"
            self.assertEqual(cfg.read_settings(path), {})
            for data in (
                {"autoPublishBooks": "false"},
                {"linkedVoices": {"actor": {"name": "A", "folder": "../outside"}}},
                {"legacyPrefix": "../bad"},
            ):
                path.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    cfg.read_settings(path)

    def test_page_exposes_only_ui_settings(self):
        with patch.object(
            cfg,
            "SETTINGS",
            dict(
                defaultSource='"><b>',
                extra="unpublished",
                linkedVoices={"actor": "hidden"},
            ),
        ):
            page = cfg.page().decode()
            self.assertNotIn("unpublished", page)
            self.assertNotIn("linkedVoices", page)
            self.assertIn("&lt;b&gt;", page)

    def test_private_data_root(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "studio.local.json").write_text(
                json.dumps(
                    dict(
                        port=8971,
                        defaultVoice="actor",
                        archiveVoices=True,
                        linkedVoices={"actor": dict(name="Demo", folder="recordings")},
                    )
                )
            )
            folder = root / "recordings"
            folder.mkdir()
            for f in ["ref.wav", "ref.txt"]:
                (folder / f).write_text("fixture")
            cmd = """import os,server,library,books,references,studio_config
from pathlib import Path
assert server.port==8971
assert Path.cwd()==studio_config.DATA
assert references.BANK.parent==studio_config.DATA
assert library.library()['actor']['name']=='Demo'
assert books.generation_settings({'row':{'voice':'actor','model':'qwen'}})['model']=='Qwen3-TTS Base'
library.manage(dict(action='rename',id='actor',name='New'))
assert library.library()['actor']['name']=='New'
library.manage(dict(action='delete',id='actor'))
assert 'actor' not in library.library()
"""
            env = dict(
                os.environ, VOICE_STUDIO_HOME=d, VOICE_MODELS=str(root / "weights")
            )
            env.pop("PORT", None)
            subprocess.run(
                [sys.executable, "-B", "-c", cmd], env=env, cwd=cfg.CODE, check=True
            )
            self.assertEqual((folder / "ref.wav").read_text(), "fixture")

    def test_archive_custom_voice(self):
        with (
            tempfile.TemporaryDirectory() as d,
            patch.object(library, "PROFILES", Path(d)),
            patch.dict(library.SETTINGS, archiveVoices=True),
        ):
            k = "v-" + "c" * 16
            path = Path(d) / k
            path.mkdir()
            for f in ["ref.wav", "ref.txt", "name.txt"]:
                (path / f).write_text("fixture")
            library.manage({"action": "delete", "id": k})
            self.assertNotIn(k, library.library())
            self.assertTrue((Path(d) / (".removed-" + k) / "ref.wav").is_file())
