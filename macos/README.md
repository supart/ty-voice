# TY Voice Mac 0.1.0

[English](README.en.md) · [第三方组件与音色](第三方组件.md) · [MIT](LICENSE)

用 Apple Silicon Mac 为视频合成中文旁白。可以直接双击试听，也可以让 Codex 用 `$ty-tts` 读分镜、安排停顿并交付整轨、分句和字幕。Windows 和 Mac 共用这个 Skill 名称。

## 离线包第一次使用

下载 `TY-Voice-0.1.0-macOS-AppleSilicon-Offline.zip`，用访达完整解压到可写目录。下载和解压在同一块盘时建议留出 12 GB。包内自带 Python、MLX、PyTorch、Qwen3-TTS、Qwen3-ASR 和一套参考男声。合成与转写都在本机完成。单独使用命令行无需登录 Codex。

适用于 Apple Silicon 原生 arm64。二进制构建目标为 macOS 14.0 或更高，开发机使用 macOS 27.2.1，其他系统版本尚未实机验证。此压缩包以脚本方式分发，未做 Apple 公证。如果系统阻止打开，请先核对文件来源和 SHA-256，确认可信后按 macOS 的提示处理。

Mac 离线包只通过夸克网盘提供：[打开下载页](https://pan.quark.cn/s/17c608a41a9e)，提取码 `aDJm`。文件名为 `TY-Voice-0.1.0-macOS-AppleSilicon-Offline.zip`。仓库提供对应的 [SHA-256 摘要](TY-Voice-0.1.0-macOS-AppleSilicon-Offline.sha256)，ZIP 下载后把摘要文件放到同一目录即可核对。

1. 双击 `01_环境诊断.command`，它会核对两个模型的 SHA-256 并检查 Metal 和默认声音。成功会显示 `"ok": true`。
2. 双击 `02_试听音色.command`，首次加载可能需要等待。结果在 `试听/默认音色.wav`。双击 `04_示例配音.command` 可生成带留白的两句旁白，文件在 `示例配音/`。
3. 需要 Codex 时双击 `00_安装Codex技能.command`，打开新对话，输入「$ty-tts 用默认声音给这份分镜配音，交付人声和字幕」。

安装器只将 Skill 和解压路径写到 `~/.agents/skills/ty-tts/`。请保留解压目录，移动后重新安装。遇到旧的同名个人 Skill 时安装器会提示所在位置，原件保留。双击 `03_卸载Codex技能.command` 可移除本目录注册的 Skill，保留个人音色库。无需安装 Skill 也可以运行其余脚本。

新音色库默认使用「短视频男青年」，参考文件为 `voices/短视频男青年/短视频up主男青年.wav`。已有默认设置会保留。音色库在 `~/Library/Application Support/TY-Voice-Mac/`，可用 `TY_VOICE_MAC_HOME` 指定独立目录。要核对下载，在 ZIP 和同名 `.sha256` 所在目录运行 `shasum -a 256 -c TY-Voice-0.1.0-macOS-AppleSilicon-Offline.sha256`。


## 本地 ASR：把视频变成可分析的旁白文稿

Mac 版的 ASR 是独立能力，支持音频以及 MP4、MOV 等视频的第一条音轨。源码目录中可以这样运行：

```bash
./ASR/asr-mac doctor
./ASR/asr-mac transcribe --input 视频.mp4 --format json --output 旁白转写.json
```

ASR 离线包单独下载：[GitHub Release v1.2](https://github.com/supart/ty-voice/releases/tag/v1.2)，也可以使用[夸克网盘镜像](https://pan.quark.cn/s/6194eb9a70ea?pwd=mYQH)，提取码 `mYQH`。文件名为 `ASR-0.1.0-macOS-AppleSilicon-Offline.zip`，对应 [SHA-256](ASR/ASR-0.1.0-macOS-AppleSilicon-Offline.sha256)。完整解压后，设置 `TY_ASR_ROOT` 指向解压目录即可运行。离线包只支持 macOS Apple Silicon，模型和运行时不放进 GitHub 源码仓库，Windows 版本单独发布。

在 Codex 中可以直接说：

```text
$ty-tts
用 TY Voice 提取这个视频的旁白，整理成文稿，标出识别不确定的地方。
分析它的开场钩子、目标人群、痛点、悬念、信息推进和结尾引导。
引用具体旁白支撑判断，最后整理出我可以借鉴的文案结构。
将观察和推测分开，没有播放数据时，把走红原因写成推测。
```

## 终端用法

在解压目录执行。`ty-tts-mac` 兼容原有调用。返回值是 UTF-8 JSON，运行日志写到标准错误。

```bash
./ty-tts doctor --verify
./ty-tts voices
./ty-tts voices --default 短视频男青年
./ty-tts speak --text '你好，今天来做一段旁白。' --out 试听.wav
./ty-tts render --input examples/两句入门.json --out 我的旁白
./ty-tts transcribe --audio 试听.wav
./ty-tts import --name 我的声音 --audio 录音.m4a --start 0 --seconds 8 --transcribe --default
```

导入自己的录音或获授权的单人干声，建议 5–12 秒，最长 30 秒。每个名称保留一个参考样本。可用 `--transcript '准确逐字稿'` 替换 `--transcribe`。自动转写只处理选中的片段。用 `voices` 检查 `ref_text`，明确要替换已有音色时加 `--replace`。

`render` 接受 UTF-8 的 TXT、SRT 或 JSON。`text` 是字幕，`spoken` 控制实际读法。逐句可写 `voice`、`seed`、`start` 和 `end`，时间以秒为单位。省略起止时间后用 `pause` 设置句后停顿。Mac 的 Base 模型使用参考录音克隆，`style` 仅记录导演意图。需要改变语气可调整标点、断句和参考声音。文字设计音色及多情绪样本切换仅在 Windows 版提供。

成功后将 `完整人声.wav` 和 `中文字幕.srt` 放在相同的时间轴起点。WAV 为 48 kHz、24 位单声道。另有 `分句音频/`、`配音导演稿.json` 和 `时间对齐报告.json`。若结果为 `needs_timing`，查看报告和 `完整试听_待调整.wav`，给超时句留出更多时间。修改导演稿后在同一输出目录重跑，保留 `.ty-cache` 即可复用未改动的句子。

## 从源码运行

源码 ZIP 和仓库中的 `macos/` 不带运行时、模型或参考录音。准备 uv 后进入 `macos/`，首次安装和下载模型需要网络。有本地快照时可跳过下载。把示例录音路径换成自己的文件。

```bash
./scripts/setup.sh --with-asr
.venv/bin/python scripts/fetch_models.py --with-asr
./ty-tts import --name 我的声音 --audio ~/Music/录音.wav --transcribe --default
./ty-tts render --input examples/两句入门.json --out 我的旁白
.venv/bin/python -m unittest discover -s tests -v
```

仅需 TTS 时，两条准备命令都可省略 `--with-asr`，导入时提供 `--transcript`。也可以把离线包中的 `runtime/`、`models/`、`voices/` 三个目录一起复制到空白源码目录 `macos/`。离线包只使用包内模型。源码环境可通过 `TY_VOICE_MAC_MODEL_HOME` 指向含两个模型目录的父目录或 Hugging Face Hub 缓存。版本和文件散列在 `engine/models.lock.json`。

## 本地打包

在干净的源码环境中执行 `./scripts/setup.sh --with-asr`，再执行以下命令。离线构建使用 uv 独立版 CPython 3.12.13、锁定依赖、指定模型快照以及原始音色目录。该目录需含匹配的 `短视频up主男青年.wav` 和 `ref.txt`。可以从已授权的离线版取得。首次构建会按锁文件下载 macOS 14 版 MLX wheel，可用 `--wheel-cache` 指向已备好的目录。

```bash
.venv/bin/python scripts/package.py --voice-dir '/路径/voices/短视频男青年' --out dist
```

只构建源码可运行 `.venv/bin/python scripts/package.py --source-only --out source-dist`。打包器按清单选取文件，拒绝覆盖已有同名 ZIP。
