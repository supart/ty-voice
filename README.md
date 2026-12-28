![TY Voice · 让 GPT 开口，也让它听懂](docs/assets/ty-voice-cover.png)

# TY Voice · 让 GPT 开口，也让它听懂

**简体中文** · [English](README.en.md) · [在线试听](https://supart.github.io/ty-voice/#listen) · [下载整合包](#下载整合包) · [从源码运行](DEVELOPMENT.md) · [封面源记录](docs/assets/ty-voice-cover-source.md) · [MIT](LICENSE)

**让 GPT 开口，也让它听懂。** 把分镜交给 Codex，它会安排每句的读法、语气和停顿；把视频交给 Codex，它会提取旁白、整理文稿并拆解内容结构。TY Voice 在本地生成旁白、分句音频和字幕，也能把视频声音变成可核对、可分析的文字。

## Windows 1.1 · 可选泰语离线扩展

已经有 Windows 1.0 的用户，只需在 [GitHub Releases](https://github.com/supart/ty-voice/releases) 下载 **`TY-Voice-1.1-Thai-Extension.zip`**（[SHA-256](docs/SHA256.txt)）。新用户先[下载 1.0 整合包](#下载整合包)。两个包共用同一份 VoxCPM2 和运行时。

1. 将 ZIP 内的 `Thai-Extension` 文件夹放到 `TY-Voice` 内，与 `runtime` 并列。
2. 双击 `Thai-Extension\00_安装泰语扩展.cmd`，再运行扩展内的 `01_环境诊断.cmd` 和 `02_泰语试听.cmd`。
3. 在新的 Codex 会话输入 `$ty-tts 用泰语读：สวัสดีครับ ยินดีต้อนรับครับ`。命令行使用 `.\Thai-Extension\ty-tts.cmd`；原目录下的入口仍为 1.0。

扩展自动识别泰文或 `language: "th"`，启用 [SiangTTS](https://huggingface.co/dubbing-ai/SiangTTS-VoxCPM2-Thai-LoRA)；中英文默认使用原底模。多句无参考旁白复用首句声音，`seed` 用于复现。没有附赠真人泰语声线。权重由 dubbing-ai 提供，单独遵循 CC BY-SA 4.0。查看[安装、使用与卸载](extensions/thai/使用说明.md)及[泰语示例](examples/thai.json)。

## macOS Apple Silicon · TY Voice Mac 0.1.0

Mac 版作为新增平台保留在 [`macos/`](macos/README.md)，不改变上面的 Windows 版目录、命令和下载方式。它使用 Apple Silicon 本地 MLX Qwen3-TTS，带本地 Qwen3-ASR，默认声音是「短视频男青年」，Windows 和 Mac 都通过 `$ty-tts` Skill 调用。

Mac 离线包只提供夸克网盘下载：

| Apple Silicon Mac · v0.1.0 | 提取码 | 文件 |
| --- | --- | --- |
| [夸克网盘下载](https://pan.quark.cn/s/17c608a41a9e) | `aDJm` | `TY-Voice-0.1.0-macOS-AppleSilicon-Offline.zip` · [SHA-256](macos/TY-Voice-0.1.0-macOS-AppleSilicon-Offline.sha256) |

解压后双击 `01_环境诊断.command` 检查环境，双击 `02_试听音色.command` 试听默认声音。需要 Codex 时双击 `00_安装Codex技能.command`，然后在新对话中使用 `$ty-tts`。Mac 版支持 Apple Silicon，构建目标为 macOS 14.0 及以上；详细命令、SHA-256 和第三方许可见 [Mac 版说明](macos/README.md)。


## 给 GPT 一双耳朵：视频旁白转写与内容分析

上传视频后，可以直接对 Codex 说：

```text
$ty-tts
用 TY Voice 提取这个视频的旁白，整理成文稿，标出识别不确定的地方。
分析它的开场钩子、目标人群、痛点、悬念、信息推进和结尾引导。
引用具体旁白支撑判断，最后整理出我可以借鉴的文案结构。
将观察和推测分开，没有播放数据时，把走红原因写成推测。
```

Codex 会先取得视频旁白，再输出转写稿、待核对片段、证据引用、内容结构和可复用的改写方向。播放量、完播率和互动数据没有提供时，传播原因只作为推测。macOS 和 Windows 的本地 ASR 都以独立包发布，不把模型、运行时或大文件放进 GitHub 源码仓库。

### 单独下载 Mac ASR 离线包

ASR 不混入 TTS 包，模型和运行时单独发布。仅支持 Apple Silicon Mac。下载后完整解压，再把 `TY_ASR_ROOT` 指向解压目录。

| macOS Apple Silicon | 下载 | 文件 |
| --- | --- | --- |
| [GitHub Release v1.2](https://github.com/supart/ty-voice/releases/tag/v1.2) | ZIP + SHA-256 | `ASR-0.1.0-macOS-AppleSilicon-Offline.zip` |
| [夸克网盘镜像](https://pan.quark.cn/s/6194eb9a70ea?pwd=mYQH) | 提取码 `mYQH` | 同一 ZIP · [SHA-256](macos/ASR/ASR-0.1.0-macOS-AppleSilicon-Offline.sha256) |

```bash
export TY_ASR_ROOT="/解压后的/ASR-0.1.0-macOS-AppleSilicon-Offline"
./macos/skill/ty-tts/scripts/ty-asr doctor
./macos/skill/ty-tts/scripts/ty-asr transcribe --input 视频.mp4 --format json --output 旁白转写.json
```

### 单独下载 Windows ASR 补充包

Windows ASR 以补充包形式提供，复用 TY Voice Windows TTS 的 Python、PyTorch、CUDA、FFmpeg 和基础科学计算依赖，只增加 ASR 专用依赖与 Qwen3-ASR 模型。请先下载并完整解压 Windows TTS 整合包，再把补充包解压到 `TY-Voice` 根目录；如果补丁单独放在旁边，运行其中的 `安装ASR补丁.cmd` 完成注册。

| Windows x64 | 下载 | 文件 |
| --- | --- | --- |
| [GitHub Release v1.3](https://github.com/supart/ty-voice/releases/tag/v1.3) | ZIP + SHA-256 | `TY-Voice-ASR-Windows-Patch-0.1.0.zip` |
| [夸克网盘镜像](https://pan.quark.cn/s/467056a30186?pwd=8zCd) | 提取码 `8zCd` | 同一 ZIP |

解压后可以直接运行：

```powershell
.\asr-win.cmd doctor
.\asr-win.cmd transcribe --input 视频.mp4 --format text
```

需要通过 Skill 调用时，在 PowerShell 中设置补丁目录：

```powershell
$env:TY_ASR_ROOT = "<Windows ASR补丁目录>"
& "<Skill目录>\scripts\ty-asr.cmd" doctor
& "<Skill目录>\scripts\ty-asr.cmd" transcribe --input 视频.mp4 --format json --output 旁白转写.json
```

v1.3 同时提供 Windows/macOS 通用 `ty-tts` Skill 包，Skill 只包含说明和启动脚本，不包含模型与运行时。

我是方汤圆。做《掌心》的宣传片时，我想让观众听清游戏里逐渐加快的心跳。旁白说完「仔细听」，就该安静五秒。于是我给配音工具加了一条时间轴，让它既知道什么时候开口，也知道什么时候停。

> **听听同一段话的三种读法**　「给视频配音，最难的是什么？是知道哪一秒，该留给画面。」
>
> [自然女声](https://supart.github.io/ty-voice/assets/natural.mp3)　·　[沉稳男声](https://supart.github.io/ty-voice/assets/calm.mp3)　·　[活力解说](https://supart.github.io/ty-voice/assets/bright.mp3)　·　[切换试听](https://supart.github.io/ty-voice/#listen)

## 下载整合包

两个网盘任选一个。**GitHub 的 Download ZIP 只含源码和文档资源。** 使用离线版请下载 `TY-Voice-1.0-Windows-NVIDIA-Offline.zip`。

| Windows x64 · v1.0 | 提取码 | 文件大小 |
| --- | --- | --- |
| [百度网盘下载](https://pan.baidu.com/s/19VqHliDUVFnhq31qvzXfWg?pwd=k65t) | `k65t` | 7.46 GB |
| [夸克网盘下载](https://pan.quark.cn/s/8abc42efffc7?pwd=kWv1) | `kWv1` | 7.46 GB |

需要支持 **BF16 的 NVIDIA 显卡**和兼容 **CUDA 12.8** 的驱动。已在 RTX 4090 上验证。解压约 10.55 GB，建议目标盘留 15 GB，下载与解压在同一盘时留 25 GB。整合包自带 Python、模型、推理运行库和 FFmpeg。

<details>
<summary>核对文件完整性 · SHA-256</summary>

在下载目录打开 PowerShell，运行以下命令，比较输出和[原包摘要](docs/SHA256.txt)。

```powershell
(Get-FileHash '.\TY-Voice-1.0-Windows-NVIDIA-Offline.zip' -Algorithm SHA256).Hash
```

```text
f813cf3d55cdcc3dbb0a74670ca83b3af387c45a02b58095ad04f33b388104b7
```

</details>

## 录出第一句

1. 完整解压到可写的短路径，例如 `D:\TY-Voice`。双击 `01_环境诊断.cmd`，确认显示 `"ok": true`。
2. 双击 `02_试听音色.cmd`，第一次加载模型需要一点时间。通用版默认用自然女声。
3. 要让 Codex 导演旁白，双击 `00_安装Codex技能.cmd`，打开新会话，粘贴下面这段话。

```text
$ty-tts 用活力解说给我的游戏视频配音
开头轻快一点  第四秒轻声说「仔细听」  第七到第十二秒留给游戏心跳
字幕用空格表示停顿  给我整轨人声 分句音频 字幕和导演稿
```

也可以直接用 PowerShell。在解压后的 `TY-Voice` 目录执行下面的命令，全程可以离线合成。

```powershell
.\ty-tts.cmd render --input ".\examples\两句入门.json" --out ".\我的第一条旁白"
```

打开 `我的第一条旁白\完整人声.wav`。将它和 `中文字幕.srt` 拖进剪辑软件，放在时间轴同一起点。TY Voice 负责生成干声，背景音乐、游戏原声和画面可以自由混剪。

## 一句台词，两种写法

![配音流程概念图 · 从导演稿到分句音频、字幕和整轨](docs/assets/studio.webp)

字幕想写「GPT」，读起来却希望每个字母都清楚。把观众看的字放进 `text`，把配音读的词放进 `spoken`。下面的[示例导演稿](examples/留白.json)给游戏原声留了整整五秒。

```json
{
  "voice": "自然女声",
  "duration": 16,
  "lines": [
    {"start": 0, "end": 4, "text": "GPT 能听到心跳吗", "spoken": "G P T，能听到心跳吗？", "style": "像在问朋友"},
    {"start": 4, "end": 7, "text": "仔细听", "style": "压低声音，轻声提醒"},
    {"start": 12, "end": 16, "text": "听到了吗  它变快了", "spoken": "听到了吗？它变快了！", "style": "带一点惊喜"}
  ]
}
```

| 制作中遇到的事 | 可以怎么做 |
| --- | --- |
| 只有一篇稿子 | 直接读 UTF-8 TXT。已有时间轴就用 SRT，逐句控制表演用 JSON。 |
| 第三句太平了 | 改 `配音导演稿.json` 中第三句的 `style` 或 `seed`，用原输出目录重新 `render`。保留 `.ty-cache`，其他句子可复用。 |
| 台词塞不进镜头 | 1.1 扩展保持原速，超时输出 `完整试听_待调整.wav`，并在 `时间对齐报告.json` 中标出冲突。先精简文案再重新合成，必要时延长镜头。原 1.0 入口仍沿用旧对齐策略。 |
| 想用自己的声音 | 导入本人或已获授权的单人干声，推荐 5–12 秒。也可用文字设计音色。个人音色默认保存在 `%LOCALAPPDATA%\TY-Voice`。 |

## 继续探索

- [命令与音色管理](使用说明.md) · [《掌心》45 秒示例](examples/掌心45秒.json) · [Codex Skill](skill/ty-tts/SKILL.md) · [合成和对齐源码](engine)
- [TY Bilibili Studio](https://github.com/supart/ty-bilibili-studio) 可接着做剪辑和投稿准备。只要旁白时，可以单独使用 TY Voice。
- 遇到问题请在 [Issues](https://github.com/supart/ty-voice/issues) 附上显卡型号、报错和复现步骤。请先去掉个人路径与未公开录音。

方汤圆 · [@supart](https://github.com/supart) · 自有源码与 Skill 采用 [MIT](LICENSE)。语音由 [OpenBMB VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) 在本地合成，Codex 负责可选的文案与导演工作。音色设计参考 emwstudio/VoxEMW。模型和运行库各自保留[第三方许可](第三方组件.txt)。插图使用 FHL Image Gen 制作。独立项目，与 OpenAI 无隶属关系。
