---
name: ty-tts
description: "TY Voice 本地人声合成。用户要求给视频做旁白、读稿、制作有情绪的配音、按分镜生成语音和字幕、克隆或设计音色、重配某句时使用。支持显式 $ty-tts。纯文字润色、只做字幕或只混音无需触发。"
---

# TY Voice · 你给声线，Codex 负责演绎

在当前项目工作。用本 Skill 同目录的 `scripts/ty-tts.cmd` 绝对路径，PowerShell 用 `& $ty voices` 查询真实音色、情绪样本和默认值。CLI 输出 UTF-8 JSON 到 stdout，模型日志走 stderr，长日志重定向到项目记录目录。不要激活 Conda 或启动 VoxEMW。找不到运行时则提示重新双击整合包的 `00_安装Codex技能.cmd`。

## 先选声线

- 用户指定的声线优先，未指定则用 `voices` 的 default。若用户提供自己的录音，选干净、单人、没有配乐的连续片段，优先约 5–12 秒。用 `import --name 方汤圆 --audio <文件> --start 1.2 --seconds 8 --sample 自然`。每条样本单独导入，同一人复用名称，分配不同标签。无需逐字稿。只有已知准确逐字稿时加 `--transcript`，不要编造。用户希望作为默认时用 `voices --default 方汤圆`。避免误覆盖已有样本。
- 文字设计用 `design --name 夜读 --description '温暖沉静的青年男声，语速舒缓' --seed 27`，自动保存试听作后续参考。列出同稿三声用 `preview --text '今天，我们试点新东西。' --out <独立试听目录>`。固定声线试听用 `speak --voice 夜读 --style 轻声讲述 --text '窗外下起了雨。' --out <目录>`。

## 把画面变成一份导演稿

先读分镜、画面、字幕、时长和声音提示。按内容自主决定语气、停顿和留白，延续上一句的情绪。开头可以轻问，讲步骤要清晰，揭晓前稍停，原声重点区间主动留空。用户给定原稿时保留文字。用简短自然语言写 `style`，不要把表演说明写进朗读词。品牌、缩写、数字的读法可单独填 `spoken`，字幕仍用 `text`。同一人优先保持固定样本，确有对应情绪录音再切换 `sample`。

为每项任务选择独立目录。写 UTF-8 JSON 后用 `& $ty render --input <导演稿.json> --out <项目内的TY配音目录>`，一次提交所有句子。示例时间单位为秒。

```json
{"duration":9,"voice":"自然女声","lines":[
  {"start":0,"end":3.5,"text":"只给 GPT 一份源码，能拍片吗？","spoken":"只给 G P T 一份源码，能拍片吗？","style":"带着好奇，像在问朋友"},
  {"start":4,"end":7.5,"text":"它先找到了这三秒。","style":"微笑，放轻声音"}
]}
```

无需卡点时省略每句的 start 和 end，使用 `pause` 指定句后停顿，默认 0.28 秒。可逐句设 voice、sample、seed。简单读稿也可 `render --input 稿件.txt` 或 `render --input 字幕.srt`。文件路径作为独立参数传入，带引号或特殊符号的文本优先保存为 JSON。

## 交付与返工

检查退出码、JSON 的 `status`、`conflicts`、音轨时长和静音区。`needs_timing` 是完整试听，指出具体超时句和秒数，保留原文，未经要求不要删改文案、强行加速或覆盖视频。交付整轨、SRT、分句目录和导演稿。用户要试听时直接嵌入本地 WAV。重配时基于 `配音导演稿.json` 只改目标句的 style、spoken 或 seed，沿用同一输出目录，检查 cached。保留无需重做的句子，避免全量 --fresh。合成器只出人声，混音和成片按用户另行要求处理。
