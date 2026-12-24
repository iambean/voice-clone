# 声线工作台 · Voice Clone

在 Apple Silicon Mac 上运行的中文语音合成 Web UI。导入一段本人或获授权的录音和原文，就可以在本机生成新的语音。支持单人朗读、多人轮流对白和多轨重叠混音。

仓库只提供源码，不含模型、个人录音、声线、转写或生成结果。安装依赖与下载模型需要联网，完成后可离线运行。

## 快速开始

适用于原生 arm64 macOS，使用 MLX、Metal 和系统提供的 sandbox-exec。当前未适配 Intel Mac、Linux 或 Windows。先安装 Git 和 [Homebrew](https://brew.sh/zh-cn/)，再在终端运行以下命令。

```sh
brew install uv ffmpeg
git clone https://github.com/iambean/voice-clone.git
cd voice-clone
./install.sh
.venv/bin/python download_models.py base
./start.sh
```

安装脚本会用 uv 创建独立的 Python 3.12 环境。启动后自动打开 [本机工作台](http://127.0.0.1:8765)，终端按 Ctrl+C 停止。下次使用只需运行 `./start.sh`。

如果端口已占用，运行 `PORT=8766 ./start.sh`。只启动服务可加 `--no-open`。未下载模型也能先启动页面、导入和管理声线。

## 模型

| 选择 | 用途 | 下载量 |
| --- | --- | --- |
| [Base 8-bit](https://huggingface.co/mlx-community/Qwen3-TTS-12Hz-1.7B-Base-8bit) | 用自己的参考录音克隆声音 | 约 3.1 GB |
| [CustomVoice bf16](https://huggingface.co/mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-bf16) | 可选，提供 9 个内置角色和情感指令 | 约 4.5 GB |

需要内置角色时运行 `.venv/bin/python download_models.py custom` 后重启服务。一次安装两套可使用 `.venv/bin/python download_models.py all`。下载未完成时可重跑。模型从 Hugging Face 的固定版本下载，遵循各模型页面所列许可。

默认安装在项目的 `models/` 下。也可以在下载和启动之前设置相同的 `export VOICE_MODELS="/你的模型根目录"`。手动下载时保持以下目录名和各仓库内部结构，包括 speech_tokenizer 子目录。

```text
models/
├── Qwen3-TTS-12Hz-1.7B-Base-8bit/
└── Qwen3-TTS-12Hz-1.7B-CustomVoice-bf16/
```

## 创建第一条声线

1. 点「添加声线」，填写名称，选择 3–30 秒、25 MB 以内的 WAV、MP3 或 M4A。建议 8–15 秒清晰的单人录音，避开音乐、回声和他人说话。
2. 试听并逐字填写录音原文，保存。原文用于参考音频对齐，合成时另填希望朗读的文字。
3. 选择「单人朗读」，输入短句，点「生成语音」。第一次加载模型可能需要一些时间。网页可试听、下载最近 20 条，全部文件保存在 `outputs/`。
4. 在「管理声线」中改名或删除自定义声线。删除会移除本地参考副本与转写，原始录音和已生成的音频仍保留。

## 编排与调节

- **多人对白**按行依次朗读，句后停顿从每行结束时算起。可逐行切换角色、复制和调整顺序。
- **多轨混音**按每行的起始秒数叠加播放。时间相同可齐读，声像 −100 为全左、100 为全右。
- **情感风格**在内置角色上使用模型指令。克隆声线使用录音中的语气，另用音高、语速和停顿模拟风格。可为同一说话人的不同情绪分别导入录音。
- 每次最多 3000 字符、80 行角色、150 个自动小段。换行可手动断句。遇到超时、漏字或重复，可缩短长句再试。刷新会丢弃未提交的草稿。

## 本地数据

- 声线为 `profiles/` 下的本地参考录音与原文，不需要微调模型。模型、声线和生成结果默认不纳入 Git。更新或删除项目目录前，请单独备份自己的 profiles 和 outputs。
- 服务只监听 127.0.0.1，网页不加载外部资源，音频导入和模型推理子进程通过 macOS sandbox-exec 禁止联网。服务没有账户认证，请勿映射到公网或不受信任的网络。
- 只使用本人或已获明确授权的声音。发布时请清楚标注合成语音，避免让听众误以为是真人录音。

安装后运行 `.venv/bin/python -m unittest -v` 可执行不依赖模型的基本测试。
