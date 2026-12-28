# 声线工作台 · Voice Clone

在 Apple Silicon Mac 上运行的中文语音合成 Web UI。导入一段本人或获授权的录音和原文，就可以在本机生成新的语音。支持单句试听、TXT 有声书和多人播客。

仓库只提供源码，不含模型、个人录音、声线、转写或生成结果。安装依赖与下载模型需要联网，完成后可离线运行。

## 一键安装 IndexTTS-2

适用于 Apple Silicon Mac。下载并解压本项目，在访达双击 **Install-IndexTTS-2.command**，等待终端显示「IndexTTS-2 已就绪」，然后运行 `./start.sh`。如果已启动工作台，也可点击页面上的「安装 IndexTTS-2」并确认。安装期间不要关闭服务，点击安装前不会下载模型。

- 首次安装建议预留至少 10 GB 可用空间。模型和配置下载量约 4.69 GB，另外需要引擎、Python 依赖与临时空间。脚本会通过已有的 [Homebrew](https://brew.sh/zh-cn/) 补装缺少的 uv 和 FFmpeg。已装好两者时无需 Homebrew。
- 从终端安装可在项目目录执行 `zsh Install-IndexTTS-2.command`。已装工作台也可以运行 `.venv/bin/python download_models.py index`。依赖、引擎和模型均自动准备，无需手动转换权重。安装中断请重跑，已校验的文件和完整分片会复用。遇到已有文件冲突，安装器会停止，建议指定新的 `VOICE_MODELS` 目录，不要覆盖已有权重。
- 安装后点「人物管理」导入本人或已授权的录音和原文，选中该克隆人物即可使用 IndexTTS-2。未安装 Qwen Base 时，克隆人物自动选择 IndexTTS-2。只安装 IndexTTS-2 不会附带内置人物。可另行下载 CustomVoice。
- 在「情感参考库」自行导入已授权的情感录音，或者选择「仅模型预设」。支持单句、播客和有声书。推理在禁止联网的子进程中运行。
- 引擎来自 [solar2ain/mlx-indextts](https://github.com/solar2ain/mlx-indextts/tree/c25a3dbb0e3a2cbb6ee0bcbccb768b59098ff29a)，安装时仅提取并校验 Python 源码和许可证，并为 2.0 的情感参考增加混合逻辑。权重来自 [MLX FP16 转换](https://huggingface.co/mlx-community/IndexTTS-2-fp16)、[IndexTeam](https://huggingface.co/IndexTeam/IndexTTS-2) 和 [W2V-BERT](https://huggingface.co/facebook/w2v-bert-2.0)。使用前请查看对应许可，IndexTTS-2 权重的商业用途需另获授权。
- `.index-runtime/` 保存独立的 Python 3.12 环境和推理代码，`.index-cache/` 保存本地特征。模型位于所选模型目录下的 `IndexTTS-2/`。这些内容都不应提交到 Git。

## 安装 Qwen

适用于原生 arm64 macOS，使用 MLX、Metal 和系统提供的 sandbox-exec。当前未适配 Intel Mac、Linux 或 Windows。先安装 Git 和 [Homebrew](https://brew.sh/zh-cn/)，再在终端运行以下命令。

```sh
brew install uv ffmpeg
git clone https://github.com/iambean/voice-clone.git
cd voice-clone
./install.sh
.venv/bin/python download_models.py base
./start.sh
```

安装脚本会用 uv 创建独立的 Python 3.12 环境。运行 ./start.sh 后自动打开 [本机工作台](http://127.0.0.1:8766)，终端按 Ctrl+C 停止。下次使用只需运行 `./start.sh`。

如果端口已占用，运行 `PORT=8767 ./start.sh`。只启动服务可加 `--no-open`。未下载模型也能先启动页面、导入和管理声线。

## 模型

| 选择 | 用途 | 下载量 |
| --- | --- | --- |
| [Base 8-bit](https://huggingface.co/mlx-community/Qwen3-TTS-12Hz-1.7B-Base-8bit) | 用自己的参考录音克隆声音 | 约 3.1 GB |
| [CustomVoice bf16](https://huggingface.co/mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-bf16) | 可选，提供 9 个内置角色和情感指令 | 约 4.5 GB |

需要内置角色时运行 `.venv/bin/python download_models.py custom` 后重启服务。一次安装两套可使用 `.venv/bin/python download_models.py all`。下载未完成时可重跑。模型从 Hugging Face 的固定版本下载，遵循各模型页面所列许可。

如果已有 `~/Models/Voice`，默认加载和安装到该共享目录，否则使用项目的 `models/`。也可以在下载和启动之前设置相同的 `export VOICE_MODELS="/你的模型根目录"`。手动下载时保持以下目录名和各仓库内部结构，包括 speech_tokenizer 子目录。

```text
models/
├── Qwen3-TTS-12Hz-1.7B-Base-8bit/
└── Qwen3-TTS-12Hz-1.7B-CustomVoice-bf16/
```

## 使用

- **单句**：进入「人物管理」添加已获授权的单人录音，或选用已安装的内置角色。参考录音支持 WAV、MP3、M4A，3–30 秒，最多 25 MB，需要填写准确原文。输入台词后点击「生成试听」。
- **有声书**：拖入 TXT，最多 1 MiB、20 万字符。先检查预览，再选择旁白并生成。支持 UTF-8、GB18030、带 BOM 的 UTF-16。单本最多 2000 批，暂停在当前批结束后生效，重新启动后可手动继续。长篇建议用 MP3，保持 Mac 和服务运行。
- **播客**：列表和对白视图共用剧本，可逐段设置人物、插入情绪和停顿、重新生成某段、复用已完成的录音。多轨混音在「合成设置」中。一次最多 3000 字符、80 行、150 个语音片段。
- **情绪**：例如 `[温柔]欢迎回来。[停顿:0.5秒][兴奋:90]好久不见！`。自定义情感描述仅供 CustomVoice 角色使用。Base 默认保留参考录音的表达，行内风格以语速、音高和停顿近似。
- **人物**：默认只展开三个常用系统角色和自定义人物。可搜索、展开更多、改名或删除自己导入的人物。系统角色不可删除。安装 CustomVoice 后，运行 `.venv/bin/python generate_samples.py` 在本地生成试听，再刷新页面。仓库不提供任何音频。

## 可选能力

- iCloud 云盘需启用系统同步，并使用 Swift 工具链编译状态检测工具。安装脚本会尝试编译，也可以执行 `swiftc CloudStatus.swift -o cloud-status`。公开版三个入口均默认关闭上传，只有本人明确选择时才将成品写入当前用户的 iCloud 云盘。请勿共享书架目录。

## 本地数据与隐私

- 自定义声线保存在 `profiles/`，情感素材保存在 `emotion-library/`，录音与任务在 `outputs/`，试听文件在 `voice-samples/`。请自行备份。单句与播客的草稿、版本记录保存在当前浏览器的站点存储中。不要让多人共用同一浏览器配置。
- 本地服务无登录认证，仅监听 127.0.0.1，不要对外暴露。音频导入和合成子进程使用 macOS sandbox-exec 禁止联网。使用已授权声音并标注合成语音。
- Git 采用根目录源码白名单。提交前运行 `python3 check_sources.py` 检查暂存区，检查发行版本用 `python3 check_sources.py HEAD`。不要强制添加本地音频、转写、模型、缓存、浏览器数据或测试产物。
- 安装后运行 `.venv/bin/python -m unittest -v` 执行测试。
