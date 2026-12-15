from __future__ import annotations

import argparse
import contextlib
import json
import logging
import platform
import sys
from pathlib import Path

from . import ROOT, VERSION
from .audio import write_wav
from .models import TTS, ASR, problems, snapshot
from .paths import ensure_user_home, model_home, resolve_path
from .synth import SynthEngine
from .timeline import load_script, render
from .transcribe import ASREngine
from .voices import default_voice, import_voice, list_voices, set_default


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ty-tts", description="TY Voice Mac · 本地人声合成")
    p.add_argument("--version", action="version", version=f"ty-voice-mac {VERSION}")
    sub = p.add_subparsers(dest="mode", required=True)
    sub.add_parser("doctor").add_argument("--verify", action="store_true", help="检查模型 SHA-256")
    sub.add_parser("install")
    sub.add_parser("remove")
    voices = sub.add_parser("voices")
    voices.add_argument("--default")
    imp = sub.add_parser("import", help="导入参考录音")
    imp.add_argument("--name", required=True)
    imp.add_argument("--audio", type=Path, required=True)
    imp.add_argument("--label", "--sample", default="自然")
    imp.add_argument("--replace", action="store_true")
    imp.add_argument("--transcript", default="")
    imp.add_argument("--transcribe", action="store_true", help="没有逐字稿时调用本地 Qwen3-ASR")
    imp.add_argument("--start", type=float, default=0.0)
    imp.add_argument("--seconds", type=float, default=0.0)
    imp.add_argument("--default", action="store_true")
    speak = sub.add_parser("speak")
    speak.add_argument("--voice")
    speak.add_argument("--text", required=True)
    speak.add_argument("--style", default="")
    speak.add_argument("--out", type=Path, default=Path("试听.wav"))
    speak.add_argument("--fresh", action="store_true")
    speak.add_argument("--seed", type=int, default=42)
    preview = sub.add_parser("preview")
    preview.add_argument("--voice")
    preview.add_argument("--seed", type=int, default=42)
    preview.add_argument("--style", default="")
    preview.add_argument("--fresh", action="store_true")
    preview.add_argument("--text", default="今天，我们试着给视频配一段自然的旁白。")
    preview.add_argument("--out", type=Path, default=Path("TY试听"))
    render_cmd = sub.add_parser("render")
    render_cmd.add_argument("--input", type=Path, required=True)
    render_cmd.add_argument("--out", type=Path, default=Path("TY配音"))
    render_cmd.add_argument("--voice")
    render_cmd.add_argument("--style", default="")
    render_cmd.add_argument("--fresh", action="store_true")
    transcribe = sub.add_parser("transcribe")
    transcribe.add_argument("--audio", type=Path, required=True)
    transcribe.add_argument("--hotword", action="append", default=[])
    transcribe.add_argument("--correction", action="append", default=[], metavar="错词=正词")
    return p


def _corrections(values: list[str]) -> dict[str, str]:
    result = {}
    for value in values:
        if "=" not in value:
            raise ValueError(f"校正必须使用 错词=正词: {value}")
        wrong, right = value.split("=", 1)
        result[wrong] = right
    return result


def run(args: argparse.Namespace) -> dict:
    if args.mode in ("install", "remove"):
        from .install import register
        return register(remove=args.mode == "remove")
    if args.mode == "doctor":
        tts = problems(TTS, snapshot(TTS), verify=args.verify)
        asr = problems(ASR, snapshot(ASR), verify=args.verify)
        voices = list_voices()
        built = (ROOT / "runtime").exists()
        if built and (tts or asr):
            raise RuntimeError("模型检查失败，请重新解压。" + str((tts or asr)[0]))
        if built:
            import mlx.core as mx
            import torch
            from .voices import get_voice
            from .audio import read_audio
            if not mx.metal.is_available():
                raise RuntimeError("MLX 无法使用 Metal，请检查 Apple Silicon 运行环境。")
            read_audio(get_voice(default_voice())["ref_audio"])
        return {
            "version": VERSION, "python": sys.executable, "platform": sys.platform,
            "machine": platform.machine(), "model": TTS, "model_cache_root": str(model_home()),
            "model_cache_present": not tts, "asr_model_cache_present": not asr,
            "sha256_checked": args.verify, "library": str(ensure_user_home()),
            "default": default_voice(), "voices": [item["name"] for item in voices],
            "mps": torch.backends.mps.is_available() if built else None,
        }
    if args.mode == "voices":
        if args.default:
            set_default(args.default)
        return {"default": default_voice(), "library": str(ensure_user_home() / "voices"), "voices": list_voices()}
    if args.mode == "import":
        transcript = args.transcript.strip()
        return import_voice(
            args.name,
            args.audio,
            transcript=transcript,
            label=args.label,
            start=args.start,
            seconds=args.seconds,
            set_as_default=args.default,
            transcribe=args.transcribe,
            replace=args.replace,
        )
    if args.mode == "transcribe":
        return {"audio": str(resolve_path(args.audio)), "text": ASREngine(hotwords=args.hotword, corrections=_corrections(args.correction)).transcribe_file(str(resolve_path(args.audio)))}
    if args.mode in ("speak", "preview"):
        voice = args.voice or default_voice()
        if not voice:
            raise ValueError("没有音色，请先执行 import")
        if args.mode == "speak" and args.out.suffix.lower() == ".wav":
            audio = SynthEngine().run(args.text, voice, args.style, args.seed)
            write_wav(resolve_path(args.out), audio)
            return {"voice": voice, "audio": str(resolve_path(args.out)), "seconds": len(audio) / 48_000}
        spec = load_script(text=args.text)
        for line in spec["lines"]:
            line.update(voice=voice, style=args.style, seed=args.seed)
        return render(spec, args.out, fresh=args.fresh)
    return render(load_script(args.input), args.out, args.voice, args.style, args.fresh)


def main() -> int:
    args = parser().parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        with contextlib.redirect_stdout(sys.stderr):
            result = run(args)
        print(json.dumps({"ok": True, **result}, ensure_ascii=False))
        return 0
    except Exception as exc:
        logging.exception("ty-tts-mac failed")
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
