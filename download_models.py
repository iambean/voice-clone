"""Explicit downloads for pinned model revisions, independent of user data."""

import argparse
import fcntl
import os
import subprocess
import sys
from pathlib import Path
from models import MODELS, SOURCES, ready, ASSETS
from index_download import install_asset


def download(key):
    name, rev = SOURCES[key]
    folder = MODELS / name
    if ready(folder):
        print(f"复用已安装模型 {folder}", flush=True)
        return
    if folder.is_symlink():
        raise ValueError("共享模型链接不完整，请检查链接或使用其他模型目录")
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / ".install.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        items = ASSETS[key]
        total = sum(i["size"] for i in items)
        done = 0
        for item in sorted(items, key=lambda i: i["size"]):
            print(f"ASSET {done} {item['size']} {total} {item['file']}", flush=True)
            install_asset(
                dict(
                    item,
                    repo="mlx-community/" + name,
                    revision=rev,
                    target=item["file"],
                ),
                folder,
            )
            done += item["size"]
        if not ready(folder):
            raise RuntimeError("模型文件不完整，请重新安装")
    print(f"已安装 {name}", flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description="下载声线工作台使用的 MLX 权重")
    parser.add_argument(
        "model", choices=["base", "custom", "all", "index"], nargs="?", default="base"
    )
    which = parser.parse_args().model
    if which == "index":
        subprocess.run(
            [sys.executable, "-u", str(Path(__file__).with_name("install_index.py"))],
            check=True,
        )
    else:
        for key in SOURCES if which == "all" else [which]:
            download(key)
