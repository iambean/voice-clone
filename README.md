# 声线工作台 · Voice Clone

在 Apple Silicon Mac 上运行的中文语音合成 Web UI。导入一段本人或获授权的录音和原文，就可以在本机生成新的语音。支持单句试听、TXT 有声书和多人播客。

仓库只提供源码，不含模型、个人录音、声线、转写或生成结果。安装依赖与下载模型需要联网，完成后可离线运行。

## 第一次使用，无需输入命令

1. 从 [GitHub Releases](https://github.com/iambean/voice-clone/releases/latest) 下载 **Source code (zip)**，解压到可写目录。
2. 在访达双击 **Start.command**。首次运行会准备 Python 3.12、uv、FFmpeg 和网页依赖，然后自动打开 [工作台](http://127.0.0.1:8766/)。终端窗口显示服务日志，使用期间请保持打开。此脚本没有 Apple 公证，macOS 可能提示确认。
3. 点顶部 **模型管理**，按用途选择一个模型并确认。无需全部安装。可关闭网页，保持本机服务运行。安装成功后可直接使用，无需重启。

| 你想做什么 | 安装哪个 | 模型下载量 |
| --- | --- | --- |
| 用授权录音克隆声音、朗读长文 | [Qwen3-TTS Base](https://huggingface.co/mlx-community/Qwen3-TTS-12Hz-1.7B-Base-8bit) | 3.10 GB |
| 没有参考录音，直接选内置人物 | [Qwen3-TTS CustomVoice](https://huggingface.co/mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-bf16) | 4.52 GB |
| 给克隆声线加入独立情绪录音 | [IndexTTS-2](https://huggingface.co/mlx-community/IndexTTS-2-fp16) | 4.69 GB，另需独立依赖 |
| 克隆声线，尝试语气标签 | [Fish Audio S2 Pro 8bit](https://huggingface.co/mlx-community/fish-audio-s2-pro-8bit) | 6.73 GB |

模型下拉框会列出四个模型。灰色选项会说明缺少安装还是人物类型不匹配。模型管理中可查看文件占用和路径，点路径可在访达打开。Fish 使用语气标签近似表达强度，效果随参考录音变化。请先阅读[模型许可](https://huggingface.co/fishaudio/s2-pro)。

适用于 Apple Silicon Mac，使用 MLX、Metal 和 macOS sandbox-exec。首次启动优先复用已有工具，缺少时在项目内安装 uv、FFmpeg 与运行环境。若从其他位置移动项目导致环境失效，请重新解压并备份迁移自己的数据。模型清单固定版本和校验值，下载中断可点重试。安装与语音生成共用一个任务位。已有同名文件与预期版本冲突时不会覆盖。

## IndexTTS-2

安装该模型建议预留至少 10 GB 空间。导入自己的录音后，在克隆人物的模型选择里切换。Qwen Base 和 IndexTTS-2 都安装时，优先 Qwen Base。仅安装 IndexTTS-2 时仍可独立克隆。情感参考库支持已授权录音。

- 引擎来自 [solar2ain/mlx-indextts](https://github.com/solar2ain/mlx-indextts/tree/c25a3dbb0e3a2cbb6ee0bcbccb768b59098ff29a)，安装时仅提取并校验 Python 源码和许可证，并为 2.0 的情感参考增加混合逻辑。权重来自 [MLX FP16 转换](https://huggingface.co/mlx-community/IndexTTS-2-fp16)、[IndexTeam](https://huggingface.co/IndexTeam/IndexTTS-2) 和 [W2V-BERT](https://huggingface.co/facebook/w2v-bert-2.0)。使用前请查看对应许可，IndexTTS-2 权重的商业用途需另获授权。
- `.index-runtime/` 保存独立的 Python 3.12 环境和推理代码，`.index-cache/` 保存本地特征。模型位于所选模型目录下的 `IndexTTS-2/`。这些内容都不应提交到 Git。

## 可选的终端入口与模型路径

一般使用只需要双击 Start.command。开发者仍可通过 `./install.sh` 和 `./start.sh` 安装并启动，或用 `PORT=8767 ./start.sh --no-open` 指定端口且不打开网页。原有 `.venv/bin/python download_models.py base`、`custom`、`all`（两套 Qwen）和 `index` 入口继续提供。

从旧版本升级时，如果模型保存在项目的 models/ 或 ~/Models/Voice 中，可以将已有模型目录移到 ~/Models/TTS，或用 VOICE_MODELS 指向旧目录，无需重新下载。

默认从共享目录 `~/Models/TTS` 加载和安装模型。也可以在下载和启动之前设置相同的 `export VOICE_MODELS="/你的模型根目录"`。手动下载时保持以下目录名和各仓库内部结构，包括 speech_tokenizer 子目录。

```text
~/Models/TTS/
├── Fish-S2-Pro-8bit/
├── IndexTTS-2/
├── Qwen3-TTS-12Hz-1.7B-Base-8bit/
└── Qwen3-TTS-12Hz-1.7B-CustomVoice-bf16/
```

## 使用

- **单句**：进入「人物管理」添加已获授权的单人录音，或选用已安装的内置角色。参考录音支持 WAV、MP3、M4A，3–30 秒，最多 25 MB，需要填写准确原文。输入台词后点击「生成试听」。
- **有声书**：拖入 TXT，最多 1 MiB、20 万字符。先检查预览，再选择旁白并生成。支持 UTF-8、GB18030、带 BOM 的 UTF-16。单本最多 2000 批，暂停在当前批结束后生效，重新启动后可手动继续。长篇建议用 MP3，保持 Mac 和服务运行。
- **播客**：列表和对白视图共用剧本，可逐段设置人物、插入情绪和停顿、重新生成某段、复用已完成的录音。多轨混音在「合成设置」中。一次最多 3000 字符、80 行、150 个语音片段。
- **情绪**：例如 `[温柔]欢迎回来。[停顿:0.5秒][兴奋:90]好久不见！`。自定义情感描述仅供 CustomVoice 角色使用。Base 默认保留参考录音的表达，行内风格以语速、音高和停顿近似。
- **人物**：默认只展开三个常用系统角色和自定义人物。可搜索、展开更多、改名或删除自己导入的人物。系统角色不可删除。安装 CustomVoice 后，在「模型管理」点击「生成试听」即可在本地生成 9 条试听。仓库不提供任何音频。

### 批量替换播客角色

在列表或对白视图点「替换角色」，选择原角色，再点新角色旁的「替换 N 句」。点台词头像时默认只换当前句，也能切换到该角色的全部台词。可一次撤销整批替换。台词、情绪标签与停顿保留，未改动的有效录音可继续复用。换成克隆声线前，请把仅内置角色支持的自定义情感描述换成预设标签。

### 单段超时与续做

单句、播客和有声书遇到超长片段时，优先按标点拆分，只重试失败片段，最多拆分三层。仍然失败时，按提示修改对应片段后再次生成。已校验的成功片段会暂存在本机 `outputs/.retry/`，24 小时内可按相同文本和声线等设置复用。成功导出后移除对应缓存，过期缓存会在下次合成时清理。

## 可选能力

- iCloud 云盘需启用系统同步，并使用 Swift 工具链编译状态检测工具。安装脚本会尝试编译，也可以执行 `swiftc CloudStatus.swift -o cloud-status`。公开版三个入口均默认关闭上传，只有本人明确选择时才将成品写入当前用户的 iCloud 云盘。请勿共享书架目录。

### macOS 后台应用（可选）

1. 先解压到长期保留的目录，按前文双击 `Start.command`，确认可用后在该终端按 Control+C 停止前台服务。
2. 双击 `Desktop/Install.command`。需要 Xcode 命令行工具。它会在当前用户的应用程序目录构建「声线工作台」，并登记一个登录后自动启动的后台项。安装时遇到端口占用或同名应用会停止，不会覆盖。
3. 在「系统设置 → 通用 → 登录项与扩展」中查看后台项。也可直接打开网页。默认只监听本机，不安装或开启公网隧道。
4. 卸载或移动源码目录之前，等待合成任务完成并双击 `Desktop/Uninstall.command`。该操作保留模型、书架和音频。安装后不要删除或移动 Python 环境和源码。

### VoiceShelf 私人书架（可选）

- Mac 上双击 `Reader/Build.command`，用 Swift 编译生成 `Reader/VoiceShelf.app`。已有同名应用时请先自行移走旧版。
- iPhone 或 iPad 上使用 Xcode 打开 `Reader/VoiceShelf.xcodeproj`，选择自己的签名团队和唯一的 Bundle Identifier，选择设备运行。支持 macOS 14、iOS 17、iPadOS 17 及更新版本。
- 在工作台发布有声书到 iCloud 后，在播放器中选择 iCloud 云盘的「声线工作台 · 私人书架」文件夹。支持倍速、前后跳转 15 秒和续播。进度写入所选文件夹的「收听进度」子目录，换设备前请先暂停、等待 iCloud 同步，再在另一台设备点刷新。网页播放不写入播放器进度。

## 本机个性化配置

无需改源码。默认数据目录是解压后的项目目录。也可以提前创建一个独立目录，在启动前设置环境变量 `VOICE_STUDIO_HOME` 指向它。默认模型路径由 `VOICE_MODELS` 单独控制。新建数据目录不会自动复制已有数据。

在数据目录内创建可选的 `studio.local.json`，以下为公开默认值的示例。无需个人设置时直接省略文件即可。

```json
{
  "port": 8766,
  "defaultVoice": "vivian",
  "defaultSource": "",
  "autoPublishBooks": false,
  "archiveVoices": false,
  "linkedVoices": {}
}
```

- `defaultVoice` 使用人物 ID。`defaultSource` 为已导入的情感来源名称。找不到配置的人物或来源时会回退到可用设置。
- `autoPublishBooks` 仅控制新书的默认勾选状态。单句和播客仍需逐次选择。开启前确认当前 Mac 使用的是你自己的 iCloud 账号。
- `archiveVoices` 为 true 时，删除自定义人物会把录音移入本机隐藏目录。默认删除自定义人物时会移除其参考录音和转写。
- 已有授权参考音频时可用 `"linkedVoices": {"narrator": {"name": "旁白", "folder": "narrator"}}`，对应数据目录下的 `narrator/ref.wav` 和 `narrator/ref.txt`。在网页移除挂载人物只隐藏记录，始终保留原文件。
- 如需沿用已有安装的旧文件及草稿，可指定 `legacyPrefix` 和 `storageNamespace`。浏览器仍按访问地址隔离存储。修改配置后重启服务，后台版修改端口后需重新构建。不要把令牌、密码或密钥写入此配置。

## 本地数据与隐私

- 自定义声线保存在 `profiles/`，情感素材保存在 `emotion-library/`，录音与任务在 `outputs/`，试听文件在 `voice-samples/`。请自行备份。单句与播客的草稿、版本记录保存在当前浏览器的站点存储中。不要让多人共用同一浏览器配置。
- 本地服务无登录认证，仅监听 127.0.0.1，不要对外暴露。音频导入和合成子进程使用 macOS sandbox-exec 禁止联网。使用已授权声音并标注合成语音。
- Git 采用根目录源码白名单。提交前运行 `python3 check_sources.py` 检查暂存区，检查发行版本用 `python3 check_sources.py HEAD`。不要强制添加本地音频、转写、模型、缓存、浏览器数据或测试产物。
- 安装后运行 `.venv/bin/python -m unittest -v` 执行测试。
