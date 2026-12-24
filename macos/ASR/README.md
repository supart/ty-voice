# TY Voice ASR 离线包

本目录是 GitHub 源码中的 Mac ASR 实现；模型、嵌入式运行时和 ZIP 离线包单独发布。

> **当前发布物：macOS Apple Silicon 专属。**
>
> 文件名：`ASR-0.1.0-macOS-AppleSilicon-Offline.zip`
> 支持：搭载 Apple Silicon（arm64）的 macOS
> 不支持：Windows、Intel Mac、Linux
>
> Windows 版本会作为另一个独立发布包制作，使用独立的 Windows Python
> 运行时、依赖、启动器和校验值。不要把本包复制到 Windows 上尝试运行，也不要
> 把 Windows 运行时混入这个 macOS 包。

这是 TY Voice 的独立 ASR（Automatic Speech Recognition，自动语音识别）目录。它和 TTS 共用项目根目录，但可以单独下载、单独运行，不需要联网，也不会修改 TTS 的音色库或模型。

下载地址：[夸克网盘](https://pan.quark.cn/s/6194eb9a70ea?pwd=mYQH)，提取码 `mYQH`。下载后使用本目录的 [`ASR-0.1.0-macOS-AppleSilicon-Offline.sha256`](ASR-0.1.0-macOS-AppleSilicon-Offline.sha256) 校验 ZIP。

当前离线包面向 **macOS Apple Silicon**，内含：

- Qwen3-ASR-0.6B 模型；
- CPython 3.12 运行时；
- PyTorch、Transformers、NumPy、SciPy、PyAV、SoundFile 等运行依赖；
- `asr-mac` 离线命令；
- 音频和视频第一条音轨的转写能力。

## 使用

完整解压后直接运行：

```bash
./asr-mac doctor
./asr-mac transcribe --input 录音.wav
./asr-mac transcribe --input 视频.mp4 --format text
./asr-mac transcribe --input 录音.wav --language English --hotword "Qwen3"
./asr-mac transcribe --input 录音.wav --output 转写.json
```

`--input` 可以是 WAV、M4A、MP3、MOV、MP4 等能被当前 PyAV 或 SoundFile 解码的文件。视频会读取第一条音轨。

默认语言为 `auto`，也可以使用 `--language English`、`--language Chinese` 等强制语言。`--hotword` 用于提示品牌名、模型名和专业词；`--correction 错词=正词` 用于输出后的固定替换。

默认输出是 JSON，包含 `language`、`text`、`duration_seconds`、`input` 和 `model`。`--format text` 只输出文字。当前 ASR 包不生成可靠的字幕时间码；需要逐句时间轴时，应在外层增加分段或强制对齐步骤。

## 与 Codex Skill 配合

先安装 `ty-tts` Skill，再把本目录或离线包解压到任意位置，并设置：

```bash
export TY_ASR_ROOT="/你的路径/ASR"
```

Skill 中的 ASR 辅助命令会调用 `$TY_ASR_ROOT/asr-mac`。源码目录也可以直接使用 `./ASR/asr-mac`。TTS 项目和 ASR 包可以放在不同目录。

## 离线和系统要求

- 解压后不需要下载模型或依赖；
- 运行时会强制 `HF_HUB_OFFLINE=1` 和 `TRANSFORMERS_OFFLINE=1`；
- 构建包使用 Apple Silicon 版 Python，只发布给 macOS arm64；
- Windows 需要等待单独的 `ASR-<版本>-Windows-x64-Offline.zip`，不会复用本包；
- 第一次加载模型需要较多内存，转写速度取决于音频长度和 Mac 的 MPS 性能。

## 许可

本目录代码沿用项目的 MIT License。Qwen3-ASR-0.6B 模型及其配置文件遵循模型随附的 Apache-2.0 许可；使用离线包时请同时保留模型 README 和项目 LICENSE。
