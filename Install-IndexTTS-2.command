#!/bin/zsh
set -eu
cd "${0:A:h}"
umask 077
export PATH="$PWD/.tools:/opt/homebrew/bin:/usr/local/bin:$PATH"
[[ "$(uname -s)-$(uname -m)" == Darwin-arm64 ]] || { echo "需要 Apple Silicon Mac"; exit 1; }
echo '将安装 IndexTTS-2、MLX 引擎及独立依赖。首次下载模型约 4.69 GB，建议至少保留 10 GB 空间。'
echo '请遵守模型许可：https://huggingface.co/mlx-community/IndexTTS-2-fp16'
for tool in uv ffmpeg; do
  if ! command -v "$tool" >/dev/null; then
    command -v brew >/dev/null || { echo '请先安装 Homebrew 或自行安装 uv 与 ffmpeg。'; exit 1; }
    brew install "$tool"
  fi
done
export UV_HTTP_TIMEOUT=180
./install.sh index
./.venv/bin/python -u install_index.py
echo '安装成功。运行 ./start.sh 即可使用，已打开的工作台请刷新。'
