# TY Voice · Let GPT speak and listen

[简体中文](README.md) · **English** · [Listen to the presets](https://supart.github.io/ty-voice/#listen) · [Cover source](docs/assets/ty-voice-cover-source.md) · [MIT](LICENSE)

TY Voice gives Codex two local abilities: it can direct and synthesize narration, and it can turn a video soundtrack into a transcript that is ready for analysis. You can direct each line, reserve time for the original sound, redo a take, or ask why a piece of narration works.

![TY Voice concept illustration showing separate takes and a shared timeline](docs/assets/studio.webp)

Codex can turn your storyboard into a narration script. The Windows command line tool uses VoxCPM2 locally to generate a 48 kHz, 24-bit mono WAV, individual takes, SRT subtitles and a timing report. Speech synthesis works offline. Directing a script in Codex requires an active Codex session.


## Give GPT an ear: transcribe and analyze a video

Attach a video in a chat that can read video files, or provide a local path on a Mac with the separate ASR package. Try:

```text
$ty-tts
Extract the narration from this video with TY Voice and format it as a transcript.
Mark uncertain words, analyze the hook, audience, pain point, tension, information flow and closing CTA.
Quote the narration as evidence, separate observations from hypotheses, and give me a reusable copy structure.
If there are no performance metrics, label reasons for virality as hypotheses.
```

The macOS and Windows offline ASR packages are released separately from the GitHub source. Models, runtimes and other large files stay out of the source tree.

### Download the separate Mac ASR package

The ASR model and runtime are distributed separately from the TTS bundle. This package supports Apple Silicon Mac only. Extract it, set `TY_ASR_ROOT`, and run the wrapper:

| macOS Apple Silicon | Download | File |
| --- | --- | --- |
| [GitHub Release v1.2](https://github.com/supart/ty-voice/releases/tag/v1.2) | ZIP + SHA-256 | `ASR-0.1.0-macOS-AppleSilicon-Offline.zip` |
| [Quark Drive mirror](https://pan.quark.cn/s/6194eb9a70ea?pwd=mYQH) | Access code `mYQH` | Same ZIP · [SHA-256](macos/ASR/ASR-0.1.0-macOS-AppleSilicon-Offline.sha256) |

```bash
export TY_ASR_ROOT="/path/to/ASR-0.1.0-macOS-AppleSilicon-Offline"
./macos/skill/ty-tts/scripts/ty-asr doctor
./macos/skill/ty-tts/scripts/ty-asr transcribe --input video.mp4 --format json --output transcript.json
```

### Download the Windows ASR patch

The Windows ASR patch reuses the Windows TTS bundle's Python, PyTorch, CUDA, FFmpeg and core scientific packages. It adds only the ASR packages and the Qwen3-ASR model. Extract the Windows TTS bundle first, then extract this patch into the `TY-Voice` root. If you keep the patch beside the TTS folder, run `安装ASR补丁.cmd` inside the patch once.

| Windows x64 | Download | File |
| --- | --- | --- |
| [GitHub Release v1.3](https://github.com/supart/ty-voice/releases/tag/v1.3) | ZIP + SHA-256 | `TY-Voice-ASR-Windows-Patch-0.1.0.zip` |
| [Quark Drive mirror](https://pan.quark.cn/s/467056a30186?pwd=8zCd) | Access code `8zCd` | Same ZIP |

After extraction:

```powershell
.\asr-win.cmd doctor
.\asr-win.cmd transcribe --input video.mp4 --format text
```

For the Skill wrapper, set the patch location in PowerShell:

```powershell
$env:TY_ASR_ROOT = "<Windows ASR patch directory>"
& "<Skill directory>\scripts\ty-asr.cmd" doctor
& "<Skill directory>\scripts\ty-asr.cmd" transcribe --input video.mp4 --format json --output transcript.json
```

Release v1.3 also includes the shared Windows/macOS `ty-tts` Skill package. The Skill package contains instructions and launchers only; it does not contain models or runtimes.

## Optional Windows 1.1 Thai extension

Already using Windows 1.0? Download only **`TY-Voice-1.1-Thai-Extension.zip`** from [Releases](https://github.com/supart/ty-voice/releases) and check the [SHA-256](docs/SHA256.txt). New users need the [Windows 1.0 bundle](#get-the-windows-bundle) first. The add-on uses the existing runtime, voices and VoxCPM2 model.

1. Extract `Thai-Extension` inside `TY-Voice`, alongside `runtime`.
2. In `Thai-Extension`, run `00_安装泰语扩展.cmd` to register the Skill, `01_环境诊断.cmd` to check it, and `02_泰语试听.cmd` to hear the sample.
3. Start a new Codex session and try `$ty-tts Read this in Thai: สวัสดีครับ`. For offline CLI use, run `.\Thai-Extension\ty-tts.cmd render --input .\Thai-Extension\examples\thai.json --out .\demo-th`. The original launcher still runs 1.0.

Thai script or `language: "th"` selects [SiangTTS by dubbing-ai](https://huggingface.co/dubbing-ai/SiangTTS-VoxCPM2-Thai-LoRA) automatically. Its unmodified LoRA weights are licensed separately under CC BY-SA 4.0. Chinese and English use the base model by default. For multi-line narration without a reference, the first take anchors the speaker; `seed` controls reproducibility. No Thai speaker recordings are bundled. Run `03_卸载泰语扩展.cmd` before removing the add-on to restore the previous Skill registration.

## macOS Apple Silicon · TY Voice Mac 0.1.0

The Mac edition is added under [`macos/`](macos/README.en.md) and leaves the Windows layout, commands and download instructions above unchanged. It uses local MLX Qwen3-TTS with local Qwen3-ASR. The default voice is `短视频男青年`, and both platforms use the `$ty-tts` Skill.

The Mac offline bundle is available only from Quark Drive:

| Apple Silicon Mac · v0.1.0 | Access code | File |
| --- | --- | --- |
| [Quark Drive](https://pan.quark.cn/s/17c608a41a9e) | `aDJm` | `TY-Voice-0.1.0-macOS-AppleSilicon-Offline.zip` · [SHA-256](macos/TY-Voice-0.1.0-macOS-AppleSilicon-Offline.sha256) |

Extract the bundle, run `01_环境诊断.command`, and use `02_试听音色.command` for the default voice. Run `00_安装Codex技能.command` before using `$ty-tts` in a new Codex conversation. See the [Mac guide](macos/README.en.md) for commands, checksums and third-party notices.


## Get the Windows bundle

Choose either mirror for `TY-Voice-1.0-Windows-NVIDIA-Offline.zip` (7.46 GB). The GitHub source archive omits model weights, the runtime, FFmpeg and voice profiles.

| Mirror | Access code |
| --- | --- |
| [Baidu Netdisk](https://pan.baidu.com/s/19VqHliDUVFnhq31qvzXfWg?pwd=k65t) | `k65t` |
| [Quark Drive](https://pan.quark.cn/s/8abc42efffc7?pwd=kWv1) | `kWv1` |

Check the [SHA-256 checksum](docs/SHA256.txt) with `Get-FileHash` in PowerShell. You need Windows x64, a BF16-capable NVIDIA GPU and a driver compatible with CUDA 12.8. Tested on an RTX 4090. Allow 15 GB to extract the bundle, or 25 GB for both the ZIP and extracted files on the same drive.

## Make a first recording

1. Extract the entire folder to a short writable path such as `D:\TY-Voice`. Run `01_环境诊断.cmd` to check your system.
2. Run `02_试听音色.cmd` to compare three synthetic Mandarin voices. The default is `自然女声`.
3. For the optional Codex integration, run `00_安装Codex技能.cmd` and open a new session. Try `$ty-tts Narrate my storyboard in Mandarin. Leave seconds 7 through 12 silent for the game audio.`

You can also use PowerShell from the extracted directory.

```powershell
.\ty-tts.cmd render --input ".\examples\两句入门.json" --out ".\demo"
```

Open `demo\完整人声.wav` and `demo\中文字幕.srt` together in your editor. The [timed example](examples/留白.json) shows how to separate on-screen `text` from `spoken` pronunciation and set `style` for each line. You can use TXT or SRT directly, too.

To redo a take, edit the line in `配音导演稿.json` and render that file into the same output directory. Keep `.ty-cache` for unchanged takes. The 1.1 extension preserves full takes at their original speed. If it returns `needs_timing`, check `时间对齐报告.json`, shorten the script and render again, or extend the shot. The 1.0 launcher retains its original timing behavior.

You can design a new voice or import a clean 5–12 second recording of yourself or someone who gave permission. Personal profiles live in `%LOCALAPPDATA%\TY-Voice` by default.

## Source and credits

See the [developer guide](DEVELOPMENT.md), [CLI guide in Chinese](使用说明.md), [Skill](skill/ty-tts/SKILL.md) and [issues](https://github.com/supart/ty-voice/issues). The original TY Voice code and Skill are [MIT licensed](LICENSE) by 方汤圆 ([@supart](https://github.com/supart)). [VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) and other dependencies retain their [own terms](第三方组件.txt). Voice design was inspired by emwstudio/VoxEMW. Illustrations made with FHL Image Gen. This independent project is unaffiliated with OpenAI.
