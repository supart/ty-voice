# TY Voice Mac 0.1.0

[简体中文](README.md) · [Credits and licenses](第三方组件.md) · [MIT](LICENSE)

Create Mandarin narration on Apple Silicon with Qwen3-TTS and transcribe recordings with Qwen3-ASR. Windows and Mac share one Codex Skill named `$ty-tts`. Speech processing runs locally. The CLI also works without Codex.

## Offline bundle

Extract the entire `TY-Voice-0.1.0-macOS-AppleSilicon-Offline.zip` into a writable folder. Allow 12 GB for the archive and extracted files together. The native arm64 build targets macOS 14 or later. Testing was on macOS 27.2.1 only. This script bundle has not been notarized by Apple. To check the download, put the matching checksum next to the ZIP and run `shasum -a 256 -c TY-Voice-0.1.0-macOS-AppleSilicon-Offline.sha256`.

The Mac offline bundle is distributed only through [Quark Drive](https://pan.quark.cn/s/17c608a41a9e). Access code: `aDJm`. The file is `TY-Voice-0.1.0-macOS-AppleSilicon-Offline.zip`. The repository includes its [SHA-256 digest](TY-Voice-0.1.0-macOS-AppleSilicon-Offline.sha256); place that file beside the downloaded ZIP to verify it.

The separate ASR package is available from [GitHub Release v1.2](https://github.com/supart/ty-voice/releases/tag/v1.2), with a [Quark Drive mirror](https://pan.quark.cn/s/6194eb9a70ea?pwd=mYQH) using access code `mYQH`. The file is `ASR-0.1.0-macOS-AppleSilicon-Offline.zip`; use the [ASR SHA-256 digest](ASR/ASR-0.1.0-macOS-AppleSilicon-Offline.sha256). It supports Apple Silicon Mac only and contains its own runtime and model.

After extracting the ASR-only package, point the Skill wrapper at it:

```bash
export TY_ASR_ROOT="/path/to/ASR-0.1.0-macOS-AppleSilicon-Offline"
./skill/ty-tts/scripts/ty-asr doctor
./skill/ty-tts/scripts/ty-asr transcribe --input video.mp4 --format json --output transcript.json
```

1. Double-click `01_环境诊断.command` to check Metal, model hashes and the default voice.
2. Run `02_试听音色.command` for a WAV preview or `04_示例配音.command` for a timed example in `示例配音/`.
3. Optionally run `00_安装Codex技能.command`, open a new Codex conversation and ask `$ty-tts Narrate my storyboard in Mandarin with my default voice and deliver the WAV and subtitles.`

Keep the extracted folder. Install again if it moves. `03_卸载Codex技能.command` removes the registered launcher and instructions from `~/.agents/skills/ty-tts/` and keeps your voice library. The installer preserves unrelated skills with the same name. A new library defaults to `短视频男青年`. Existing preferences are kept in `~/Library/Application Support/TY-Voice-Mac/`. Set `TY_VOICE_MAC_HOME` for a separate library.

```bash
./ty-tts voices
./ty-tts speak --text '欢迎收听。' --out preview.wav
./ty-tts render --input examples/两句入门.json --out demo
./ty-tts transcribe --audio preview.wav
./ty-tts import --name Narrator --audio reference.wav --seconds 8 --transcribe --default
```

Use a clean, authorized solo recording, ideally 5–12 seconds and at most 30 seconds. Pass `--transcript` with the exact words or use local `--transcribe` and check `ref_text` with `voices`. Each name holds one sample. Replacing one requires `--replace`.

Render TXT, SRT or JSON. Use `text` for subtitles, `spoken` for pronunciation and punctuation, and optional `start` and `end` in seconds for timing. The Mac Base model records `style` as metadata. It does not offer text-based voice design. Use phrasing and pauses to guide delivery. Outputs include a 48 kHz 24-bit mono WAV, individual takes, SRT subtitles, a script and a timing report. If `status` is `needs_timing`, inspect `时间对齐报告.json` and adjust the shot. Reuse the output directory and `.ty-cache` for edits.

## Source build

The source archive excludes recordings, models and runtime. Install uv and run these commands from `macos/` with your own recording. The first two steps may download dependencies and pinned models.

```bash
./scripts/setup.sh --with-asr
.venv/bin/python scripts/fetch_models.py --with-asr
./ty-tts import --name Narrator --audio ~/Music/reference.wav --transcribe --default
./ty-tts render --input examples/两句入门.json --out demo
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/package.py --source-only --out source-dist
```

For TTS only, omit both `--with-asr` flags and supply the transcript yourself. For a full offline build use `.venv/bin/python scripts/package.py --voice-dir '/path/to/voices/短视频男青年' --out dist` with the authorized WAV and `ref.txt` from the offline bundle. The builder checks both hashes and uses the macOS 14 MLX wheels from `uv.lock`. Pass `--wheel-cache` to reuse downloaded wheels. See `engine/models.lock.json` for exact model revisions and hashes.
