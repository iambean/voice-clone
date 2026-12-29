"""Shared code, optional local settings, separate runtime data."""

import html
import json
import os
import re
from pathlib import Path

CODE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("VOICE_STUDIO_HOME", CODE)).expanduser().resolve()
if not DATA.is_dir():
    raise ValueError("工作台数据目录不存在")
FILE = DATA / "studio.local.json"


def read_settings(file):
    settings = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}
    if not isinstance(settings, dict):
        raise ValueError("工作台配置必须为 JSON 对象")
    for key in ("autoPublishBooks", "archiveVoices"):
        if type(settings.get(key, False)) is not bool:
            raise ValueError(f"{key} 只能是 true 或 false")
    for key in ("defaultVoice", "defaultSource", "storageNamespace", "legacyPrefix"):
        if not isinstance(settings.get(key, ""), str):
            raise ValueError(f"{key} 必须为字符串")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{0,40}", settings.get("legacyPrefix", "")):
        raise ValueError("旧文件名前缀不合法")
    if not isinstance(settings.get("linkedVoices", {}), dict):
        raise ValueError("linkedVoices 必须为对象")
    for key, item in settings.get("linkedVoices", {}).items():
        if not isinstance(item, dict) or not isinstance(item.get("folder"), str):
            raise ValueError("挂载声线缺少目录")
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", key) or not re.fullmatch(
            r"[\w-]+", item["folder"]
        ):
            raise ValueError("挂载声线须使用独立 ID 和数据目录下的单级目录名")
        if not isinstance(item.get("name"), str) or not item["name"].strip():
            raise ValueError("请填写声线名称")
    return settings


SETTINGS = read_settings(FILE)
LINKED = SETTINGS.get("linkedVoices", {})
PORT = int(os.getenv("PORT", str(SETTINGS.get("port", 8766))))
if not 1 <= PORT <= 65535:
    raise ValueError("端口号超出范围")


def page():
    # Only these display preferences may reach the web client.
    prefs = {
        k: SETTINGS[k]
        for k in (
            "defaultVoice",
            "defaultSource",
            "storageNamespace",
            "autoPublishBooks",
            "archiveVoices",
        )
        if k in SETTINGS
    }
    encoded = html.escape(json.dumps(prefs, ensure_ascii=False), quote=True)
    return (
        (CODE / "ui.html")
        .read_text(encoding="utf-8")
        .replace('data-studio="{}"', f'data-studio="{encoded}"')
        .encode()
    )
