"""Explicit model installation only. No access to profiles or output files."""

import argparse
from pathlib import Path

from huggingface_hub import snapshot_download

from models import MODELS, SOURCES, ready


def download(key):
    name, rev = SOURCES[key]
    folder = MODELS / name
    if ready(folder):
        print(f"复用已安装模型 {folder}")
        return
    if folder.is_symlink():
        raise SystemExit(f"共享模型链接不完整，请先检查 {folder}")
    print(f"下载 {name} 到 {folder}", flush=True)
    snapshot_download(
        repo_id=f"mlx-community/{name}",
        revision=rev,
        local_dir=folder,
        allow_patterns=["*.json", "*.txt", "*.safetensors"],
        max_workers=4,
    )
    if not ready(folder):
        raise SystemExit(f"文件不完整，请重新运行下载命令：{name}")
    print(f"已安装 {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="下载声线工作台使用的 MLX 权重")
    parser.add_argument(
        "model", choices=["base", "custom", "all", "index"], nargs="?", default="base"
    )
    which = parser.parse_args().model
    if which == "index":
        import subprocess, sys

        subprocess.run(
            [sys.executable, "-u", str(Path(__file__).with_name("install_index.py"))],
            check=True,
        )
    else:
        for key in SOURCES if which == "all" else [which]:
            download(key)
