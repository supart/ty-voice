---
name: ty-tts
description: "TY Voice 本地配音、视频旁白转写与内容分析。用户要求给视频做旁白、提取视频旁白、分析文案结构或爆款原因、按分镜生成语音和字幕、校正中英混读或英文发音、克隆或设计音色、重配某句时使用。支持显式 $ty-tts。纯文字润色、只做字幕或只混音无需触发。"
metadata:
  version: "0.4.0"
---

# TY Voice · 你给声线，Codex 负责演绎

本 Skill 的名称和配音流程在 Windows 与 macOS 通用，不限定设备。Skill 版本与 TY Voice 程序版本独立；TTS 调用入口和运行时支持的功能以当前安装版本为准。使用本 Skill 附带的启动脚本，不要假设另一平台的命令或功能可用。

在当前项目工作，输出放在项目内独立目录。先用本 Skill 目录下的平台启动脚本执行 `voices`，查询实际音色、可用样本和默认值。Windows PowerShell 使用 `scripts/ty-tts.cmd`，macOS 使用 `scripts/ty-tts`。将下方示例中的 `<Skill目录>` 替换为本 Skill 的实际安装目录。CLI 将 UTF-8 JSON 写入 stdout，日志写入 stderr。若找不到运行时，按当前平台重新运行随程序提供的安装器。

## 先选声线

用户指定的声线优先；普通中英文稿未指定时沿用 `voices` 返回的 default，不从示例推断。泰语按下方规则选择。Mac 0.1.0 离线版首次使用的默认音色是「短视频男青年」；已有默认设置优先。只有用户要求改变长期默认值时，才用 `voices --default 名称`。

用户提供录音时，选择干净、单人、无配乐的连续片段，优先 5–12 秒。先查询已有音色，避免意外覆盖。已知所选片段的准确逐字稿时可用 `--transcript`，不要编造。Mac 版需要准确逐字稿；若没有，可在安装版本支持本地 ASR 时用 `--transcribe`，再通过 `voices` 核对识别结果。Mac 版每个名称保留一个参考样本；Windows 版可按样本标签保存不同录音。未经用户要求，不使用 `--replace`。

文字设计音色、多情绪样本和 `style` 的实际效果随运行时而异。Windows 版支持 `design` 和文字情绪引导；Mac Base 版以参考录音克隆为主，不支持文字设计音色或完整情绪指令，`style` 只作为导演记录。Mac 上需要调整表达时，修改 `spoken` 的标点、分句和停顿，或使用获授权的参考样本。

## Windows 1.1 扩展：泰语与单人旁白

通过 `scripts/ty-tts.cmd` 调用当前注册的引擎。泰语任务先检查 `doctor` 的 `ok` 和 `adapter.available`，再运行 `voices --language th`。若入口仍是原版 1.0，提示用户从 TY Voice 的 GitHub Releases 下载 `TY-Voice-1.1-Thai-Extension.zip`，解压到原版目录并运行 `Thai-Extension\00_安装泰语扩展.cmd`。仅复制 Skill 不会增加引擎能力。不要在 macOS 调用这些 Windows 扩展命令。

`text` 或 `spoken` 中含泰文且未指定语言（或为 `auto`），或者 `language` 为 `th`，自动选择 SiangTTS。泰语不需要手填适配器；中英文仍用 `base`。优先级是 CLI `--adapter`、单句 `adapter`、全稿 `adapter`、自动检测。仅在明确要求对照时使用 `--adapter base`；LoRA 不可用时保留错误并提示修复，不能静默回退。

泰语字幕写在 `text`，读音写在 `spoken`。已有 `spoken` 只做 NFC 规范化；型号、价格、号码和品牌应逐句核读。`thai/pronunciation-dictionary.json` 仅应用经母语者确认的 `approved: true` 项。按自然停顿分句。泰语 `style` 是导演备注，不要把它拼进朗读词。

```json
{"language":"th","seed":42,"lines":[
  {"text":"ยินดีต้อนรับสู่ TY Voice","spoken":"ยินดีต้อนรับสู่ ที วาย วอยซ์"},
  {"text":"ลองฟังตัวอย่างเสียงภาษาไทยกันครับ"}
]}
```

没有泰语参考录音时省略 `voice`，不套用中文默认声线。`thai_voice_slots` 是待录制意图，不是可保证性别的预设。导入已获授权的泰语单人干声时用 `import --language th --name "泰语旁白A" --audio "参考.wav" --transcript "准确泰语逐字稿"`，从 `voices` 列出的真实样本中选用。

单人旁白在一次 `render` 中提交全部分句。泰语无参考时自动复用首句音频及准确文本作为声音锚点；中英文无参考可在顶层写 `"zero_shot": true`。显式 `--voice` 或逐句 `voice` 优先。不同说话人使用独立锚点。`seed` 负责复现，逐句值优先于整轨值，不能单靠固定种子维持音色。改动首句时要重新合成依赖该锚点的句子。

## 听懂视频：ASR 与旁白内容分析

当用户要求“提取旁白”“分析视频内容”“找出爆款原因”“总结文案结构”或类似任务时，先把视频中的语音变成可核对的文字，再进行内容分析。

- 如果当前聊天能读取视频附件，先读取附件；如果运行环境没有提供附件路径，要求用户给出视频的本地路径。
- macOS Apple Silicon 使用 `scripts/ty-asr`，Windows 使用 `scripts/ty-asr.cmd`。两个入口的 `doctor`、`transcribe` 子命令和转写参数保持一致；只切换平台启动器。先设置 `TY_ASR_ROOT` 指向 ASR 包目录，再调用：

Windows PowerShell：

```powershell
$env:TY_ASR_ROOT = "<Windows ASR补丁目录>"
& "<Skill目录>\scripts\ty-asr.cmd" doctor
& "<Skill目录>\scripts\ty-asr.cmd" transcribe --input 视频.mp4 --format json --output 旁白转写.json
```

macOS：

```bash
TY_ASR="${CODEX_HOME:-$HOME/.codex}/skills/ty-tts/scripts/ty-asr"
"$TY_ASR" doctor
"$TY_ASR" transcribe --input 视频.mp4 --format json --output 旁白转写.json
```

- Windows 补丁也可以直接从 TY Voice 根目录调用 `asr-win.cmd`；macOS 离线包直接调用 `asr-mac`。通用参数如下：

```text
doctor
transcribe --input <音频或视频> [--format json|text] [--output <文件>]
  [--language auto|English|Chinese] [--hotword <词>] [--correction 错词=正词]
```

- 转写结果保留识别语言、完整文字和视频时长；品牌名、数字、型号和听不清的片段标为“待核对”，不要默默补全。
- 当前 ASR 读取视频的第一条音轨，不提供可靠逐句时间码，也不代替人工听审。长视频或转写不完整时，分段处理并检查每段是否衔接。
- 分析输出至少包括：开场钩子、目标人群、痛点、悬念、信息推进、证据或反转、结尾引导，以及可以复用的文案骨架。
- 将“旁白中明确说出的内容”和“根据内容推测的传播原因”分开。没有播放量、完播率、互动率和发布时间等数据时，不能把“爆款原因”写成已证实事实。
- 每个主要判断引用具体旁白片段；如果还检查了画面、字幕、音乐或剪辑，单独说明它们对判断的影响。

可以直接把下面的指令发给 Codex：

```text
$ty-tts
用 TY Voice 提取这个视频的旁白，整理成文稿，标出识别不确定的地方。
分析它的开场钩子、目标人群、痛点、悬念、信息推进和结尾引导。
引用具体旁白支撑判断，最后整理出我可以借鉴的文案结构。
将观察和推测分开，没有播放数据时，把走红原因写成推测。
```

macOS 的 `asr-mac` 只支持 Apple Silicon；Windows 的 `asr-win.cmd` 需要 TY Voice Windows 包中的 `runtime\python.exe`，以及 Windows ASR 补丁中的 `asr_runtime` 和模型。不要跨平台调用另一侧入口。聊天附件的视频理解和本地 ASR 是两条入口，能用哪条取决于当前运行环境。

## 把画面变成一份导演稿

先读分镜、画面、字幕、时长和声音提示。按内容安排语气、停顿和留白，并延续上一句的情绪。用户给定原稿时保留文字。字幕放在 `text`，实际读法放在 `spoken`；品牌、缩写和数字需特殊读法时单独写入 `spoken`。用简短自然语言记录 `style`，不要把表演说明写进朗读词。该字段对声音的影响取决于当前运行时。

## 中文旁白里的英文

- 英文单词、品牌、产品名和模型名默认按英语读。`spoken` 保留英文原词；自然成词的名称连读，逐字母读的缩写用英语字母名，必要时用空格分开。版本号按本期语境处理。除非用户指定中文译名或音译，否则不要改写。`text` 和字幕保留原拼写、大小写和型号符号。
- 沿用用户选定的读法。比如 `text` 为「看看 GPT-6.3 Astra 写的代码」，`spoken` 可写「看看 G P T 六点三 Astra 写的代码。」。`Astra` 整词读并保留英文拼写。批量配音前检查旧稿和复用模板，统一同一术语的读法。
- 遇到新专名或读音存疑，先用本期声线试合成包含该词的短句，结合前后中文核听。读偏时调整该句的英文上下文、分词、停顿或种子，必要时单独合成英文短语再接回原句。不要为纠音把整段中文切换成英文或擅自改成中文谐音；`style` 中写“英文发音”不能代替 `spoken`。ASR 只能辅助排查漏读，未实际试听时如实说明。

未指定音色时省略 `voice`，让运行时使用当前默认音色。示例时间单位为秒：

```json
{"duration":9,"lines":[
  {"start":0,"end":3.5,"text":"只给 GPT 一份源码，能拍片吗？","spoken":"只给 G P T 一份源码，能拍片吗？","style":"带着好奇，像在问朋友"},
  {"start":4,"end":7.5,"text":"它先找到了这三秒。","style":"微笑，放轻声音"}
]}
```

Windows PowerShell：

```powershell
$ty = "<Skill目录>\scripts\ty-tts.cmd"
& $ty render --input 稿件.json --out TY配音
```

macOS：

```bash
ty="<Skill目录>/scripts/ty-tts"
"$ty" render --input 稿件.json --out TY配音
```

无需卡点时可省略 `start` 和 `end`，用 `pause` 指定句后停顿，默认 0.28 秒。可逐句设置 `voice`、`sample` 和 `seed`。简单读稿也可直接输入 TXT 或 SRT。文件路径作为独立参数传入；带引号或特殊符号的文本优先保存为 JSON。

## 交付与返工

检查退出码、JSON 的 `ok`、`status`、`conflicts`、音轨时长和静音区。正常交付整轨 WAV、UTF-8 SRT、分句音频、导演稿和时间对齐报告。人声保留合成原速，时间轴和混音不加速、不减速、不伸缩、不截断。`needs_timing` 时保留完整试听，指出超时句和秒数。可改稿时先精简 `text` 和 `spoken` 后重新合成，保留事实及必要读音；必须忠于原文时调整镜头或留白。字幕按实际音频对齐。未解决的冲突不得报为 `ready`。

返工时基于 `配音导演稿.json` 修改目标句，在同一输出目录重新合成；检查 `cached` 和逐句缓存命中情况，保留未改动的句子，避免无故使用 `--fresh`。合成器只生成干声；混音和成片按用户另行要求处理。
