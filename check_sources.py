"""Fail closed on any non-source path or binary in Git's index or a release tree."""

import re
import subprocess
import sys

ALLOWED = set(
    """
.gitignore README.md install.sh start.sh requirements.txt download_models.py models.py
server.py library.py synth.py voice.py ui.html test_studio.py studio.js studio.css
books.py clips.py emotion.py references.py index_worker.py CloudStatus.swift shelf.py
Install-IndexTTS-2.command install_index.py index_download.py index-assets.json requirements-index.txt test_install_index.py
studio_config.py test_config.py
Desktop/Install.command Desktop/Uninstall.command Desktop/manage.py
Desktop/main.c Desktop/interpreter.c Desktop/health.h Desktop/icon.swift Desktop/label.swift
Reader/Build.command Reader/Mac-Info.plist Reader/Reader-iOS.plist
Reader/VoiceShelf.swift Reader/VoiceShelf.xcodeproj/project.pbxproj
segment_retry.py test_segment_retry.py
fish-assets.json fish_voice.py install_fish.py test_fish.py
Start.command qwen-assets.json test_models.py generate_samples.py test_document.py test_index.py test_emotion.py test_shelf.py check_sources.py
""".split()
)


def git(*args):
    return subprocess.check_output(["git", *args])


def check(ref=None):
    items = git("ls-tree", "-rz", ref) if ref else git("ls-files", "-sz")
    count = 0
    for line in items.split(b"\0"):
        if not line:
            continue
        meta, name = line.split(b"\t", 1)
        name = name.decode()
        mode, second, last = meta.decode().split()
        oid = last if ref else second
        if mode not in ("100644", "100755") or name not in ALLOWED:
            raise SystemExit(f"Unexpected Git entry: {name}")
        data = git("cat-file", "blob", oid)
        text = data.decode("utf-8")
        if len(data) > 200000 or re.search(
            r"[\x00-\x08]|data:audio/[a-z]+;base64,|[A-Za-z0-9+/]{400,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|version https://git-lfs\.github\.com/spec/v1",
            text,
        ):
            raise SystemExit(f"Unexpected content in {name}")
        if re.search(
            r"(?i)(?:/Users[/][^/\s]+/|[a-z0-9._+-]+@[a-z0-9.-]+\.[a-z]{2,}|(?:eyJ[a-z0-9_+/-]{60,})|cloudflared\s+tunnel\s+run\s+--token\s+\S+|gh[pousr]_[a-z0-9]{25,})",
            text,
        ):
            raise SystemExit(f"Review possible local identity or credential in {name}")
        count += 1
    print(f"{ref or 'index'}: {count} source files")


if __name__ == "__main__":
    check(sys.argv[1] if len(sys.argv) > 1 else None)
