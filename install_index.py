"""Explicit installer for Apple Silicon. No profiles or user audio are read."""

import fcntl
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

from studio_config import CODE
from index_download import download
from references import ROOT, RUNTIME, PYTHON, INDEX_MODEL

REVISION = "c25a3dbb0e3a2cbb6ee0bcbccb768b59098ff29a"
SOURCE_HASH = "c3e49a4c9f2641b4a5f9c322acbcc303972c15b94a3dca5080de43c67a669a7e"
UPSTREAM = "https://codeload.github.com/solar2ain/mlx-indextts/tar.gz/" + REVISION
ENGINE = RUNTIME / "engine"
READY = RUNTIME / "installed-v1"


def unpack(archive):
    # Pin source contents, independent of GitHub's archive compression.
    files = {}
    with tarfile.open(archive) as package:
        for member in package:
            path = Path(member.name)
            if not member.isfile() or path.is_absolute() or ".." in path.parts:
                continue
            name = Path(*path.parts[1:]).as_posix()
            if name == "LICENSE" or (
                name.startswith("mlx_indextts/") and name.endswith(".py")
            ):
                files[name] = package.extractfile(member).read()
    checksum = hashlib.sha256(
        b"".join(
            n.encode() + b"\0" + hashlib.sha256(files[n]).digest()
            for n in sorted(files)
        )
    ).hexdigest()
    if checksum != SOURCE_HASH:
        raise ValueError("引擎源码校验失败")
    return files


def install_engine():
    with tempfile.TemporaryDirectory(dir=RUNTIME) as tmp:
        archive = Path(tmp) / "engine.tar.gz"
        subprocess.run(
            [
                "curl",
                "-q",
                "-fLsS",
                "--proto",
                "=https",
                "--retry",
                "4",
                "--connect-timeout",
                "15",
                "--max-time",
                "300",
                "--max-filesize",
                "80000000",
                UPSTREAM,
                "-o",
                archive,
            ],
            check=True,
        )
        files = unpack(archive)
        for name, data in files.items():
            dest = ENGINE / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        # The pinned MLX v2 port exposes the speaker's base emotion, but
        # needs an explicit interpolation branch for an independent reference.
        text = files["mlx_indextts/generate_v2.py"].decode()
        marker = (
            "        if emotion is not None:\n            # Parse emotion specification"
        )
        if text.count(marker) != 1:
            raise ValueError("引擎版本不匹配")
        text = text.replace(
            marker,
            """        if getattr(self, "reference_emotion", None) is not None:
            emo_vec = base_emo_vec + emo_alpha * (self.reference_emotion - base_emo_vec)
        elif emotion is not None:
            # Parse emotion specification""",
        )
        (RUNTIME / "ref_v2.py").write_text(text)


def prepare_weights():
    from safetensors.torch import load_file
    import torch

    m = INDEX_MODEL
    hf = m / "hf_cache"
    for src, dest in [
        (m / "model.safetensors", hf / "facebook/w2v-bert-2.0/model.safetensors"),
        (
            m / "semantic_codec/model.safetensors",
            hf / "amphion/MaskGCT/semantic_codec/model.safetensors",
        ),
    ]:
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            if not src.samefile(dest):
                from index_download import digest

                if digest(src) != digest(dest):
                    raise ValueError(f"已有不同的辅助权重，未覆盖：{dest}")
            continue
        try:
            os.link(src, dest)
        except FileExistsError:
            raise
        except OSError:
            shutil.copyfile(src, dest)
    mat = load_file(m / "emotion_matrices.safetensors")
    for obj, dest in [
        (mat["spk_matrix"], m / "feat1.pt"),
        (mat["emo_matrix"], m / "feat2.pt"),
        (
            load_file(m / "campplus.safetensors"),
            hf / "funasr/campplus/campplus_cn_common.bin",
        ),
    ]:
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
                path = Path(temp) / dest.name
                torch.save(obj, path)
                path.replace(dest)
    # Verify loading without network access or a speaker recording.
    from index_worker import IndexTTSv2

    torch.set_num_threads(4)
    tts = IndexTTSv2(str(m), device="cpu", cache_limit_gb=0.25, memory_limit_gb=8)
    tts._ensure_pytorch_modules()
    if tts.emo_matrix is None:
        raise ValueError("情绪矩阵加载失败")


def install():
    if sys.platform != "darwin" or os.uname().machine != "arm64":
        raise SystemExit("需要 Apple Silicon Mac")
    for tool in ("curl", "uv", "ffmpeg", "sandbox-exec"):
        if not shutil.which(tool):
            raise SystemExit(f"缺少 {tool}，请运行 Install-IndexTTS-2.command")
    RUNTIME.mkdir(mode=0o700, exist_ok=True)
    with (RUNTIME / "install.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("已有安装任务运行中")
        READY.unlink(missing_ok=True)
        print("[1/4] 安装独立的 Python 依赖", flush=True)
        if not PYTHON.exists():
            subprocess.run(
                ["uv", "venv", "--python", "3.12", PYTHON.parents[1]], check=True
            )
        subprocess.run(
            [
                "uv",
                "pip",
                "install",
                "--python",
                PYTHON,
                "-r",
                CODE / "requirements-index.txt",
            ],
            check=True,
        )
        print("[2/4] 安装固定版本的 MLX 引擎", flush=True)
        install_engine()
        print("[3/4] 下载并校验约 4.69 GB 的公开模型文件，断线后可重跑", flush=True)
        download(INDEX_MODEL)
        print("[4/4] 准备权重并离线验证全部模块", flush=True)
        subprocess.run(
            [
                "/usr/bin/sandbox-exec",
                "-p",
                "(version 1)(allow default)(deny network*)",
                PYTHON,
                "-u",
                __file__,
                "--verify",
            ],
            check=True,
        )
        READY.write_text(REVISION)
        print("IndexTTS-2 已就绪。导入自己的声线，再选择 IndexTTS-2。")


if __name__ == "__main__":
    os.umask(0o077)
    os.chdir(ROOT)
    if sys.argv[1:] == ["--verify"]:
        prepare_weights()
    else:
        install()
