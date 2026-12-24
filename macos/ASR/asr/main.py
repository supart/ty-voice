from __future__ import annotations

import argparse
import contextlib
import json
import platform
import sys
from pathlib import Path

from . import __version__
from .engine import ASREngine, MODEL_DIRECTORY_NAME, resolve_model_path


def _corrections(values: list[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for value in values:
        if "=" not in value:
            raise ValueError(f"校正必须使用 错词=正词: {value}")
        wrong, right = value.split("=", 1)
        if not wrong:
            raise ValueError(f"错词不能为空: {value}")
        result[wrong] = right
    return result


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(
        prog="asr-mac",
        description="TY Voice ASR · 本地离线语音转文字",
    )
    root.add_argument("--version", action="version", version=f"ty-voice-asr {__version__}")
    sub = root.add_subparsers(dest="mode", required=True)
    sub.add_parser("doctor", help="检查模型、运行时和设备")
    transcribe = sub.add_parser("transcribe", help="转写音频或视频中的第一条音轨")
    transcribe.add_argument("--input", "--audio", dest="input", type=Path, required=True)
    transcribe.add_argument("--output", type=Path)
    transcribe.add_argument("--format", choices=("json", "text"), default="json")
    transcribe.add_argument("--language", default="auto", help="auto 或 English/Chinese 等")
    transcribe.add_argument("--hotword", action="append", default=[])
    transcribe.add_argument("--correction", action="append", default=[], metavar="错词=正词")
    transcribe.add_argument("--model", type=Path)
    transcribe.add_argument("--device", choices=("auto", "mps", "cpu"), default="auto")
    transcribe.add_argument("--max-new-tokens", type=int, default=256)
    return root


def _write_output(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(path)


def run(args: argparse.Namespace) -> dict:
    if args.mode == "doctor":
        model = None
        model_error = None
        try:
            model = resolve_model_path()
        except Exception as exc:  # noqa: BLE001 - doctor must report the problem
            model_error = f"{type(exc).__name__}: {exc}"
        return {
            "version": __version__,
            "python": sys.executable,
            "platform": platform.system(),
            "machine": platform.machine(),
            "model": MODEL_DIRECTORY_NAME,
            "model_path": str(model) if model else None,
            "model_present": model is not None,
            "model_error": model_error,
            "offline": True,
        }

    language = None if args.language.lower() == "auto" else args.language
    engine = ASREngine(
        model_path=args.model,
        language=language,
        hotwords=args.hotword,
        max_new_tokens=args.max_new_tokens,
        corrections=_corrections(args.correction),
        device=args.device,
    )
    result = engine.transcribe_file(args.input)
    result["input"] = str(args.input.expanduser().resolve())
    result["model"] = str(engine.model_path)
    if args.output:
        if args.format == "text":
            _write_output(args.output, result["text"] + "\n")
        else:
            _write_output(args.output, json.dumps({"ok": True, **result}, ensure_ascii=False, indent=2) + "\n")
    return result


def main() -> int:
    args = parser().parse_args()
    try:
        with contextlib.redirect_stdout(sys.stderr):
            result = run(args)
        if args.mode == "transcribe" and args.format == "text":
            print(result["text"])
        else:
            print(json.dumps({"ok": True, **result}, ensure_ascii=False))
        return 0
    except Exception as exc:  # noqa: BLE001 - CLI must return a readable JSON error
        print(
            json.dumps(
                {"ok": False, "error": f"{type(exc).__name__}: {exc}"},
                ensure_ascii=False,
            )
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
