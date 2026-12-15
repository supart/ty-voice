from __future__ import annotations

import json
import shutil
import unicodedata
from pathlib import Path

from . import ROOT
from .audio import INPUT_RATE, normalize_reference, read_audio, write_wav
from .paths import ensure_user_home, resolve_path, user_home

BUILTIN_VOICE_NAME = "短视频男青年"
BUILTIN_ASSET_DIR = ROOT / "voices" / BUILTIN_VOICE_NAME
BUILTIN_AUDIO_NAME = "短视频up主男青年.wav"
BUILTIN_TRANSCRIPT_NAME = "ref.txt"


def _voice_dir(name: str) -> Path:
    normalized = unicodedata.normalize("NFC", name.strip())
    if not normalized or normalized in {".", ".."} or "/" in normalized or "\\" in normalized:
        raise ValueError("音色名称不能为空或包含路径分隔符")
    return ensure_user_home() / "voices" / normalized


def _ensure_builtin_voice() -> None:
    source_audio = BUILTIN_ASSET_DIR / BUILTIN_AUDIO_NAME
    source_transcript = BUILTIN_ASSET_DIR / BUILTIN_TRANSCRIPT_NAME
    if not source_audio.is_file() or not source_transcript.is_file():
        return

    directory = user_home() / "voices" / BUILTIN_VOICE_NAME
    profile_path = directory / "profile.json"
    sample_path = directory / "自然.wav"
    if not directory.exists():
        audio, rate = read_audio(source_audio, target_rate=None)
        sample = normalize_reference(audio, rate)
        directory.mkdir(parents=True, exist_ok=True)
        write_wav(sample_path, sample, INPUT_RATE)
        profile = {
            "name": BUILTIN_VOICE_NAME,
            "description": "项目内置默认克隆音色",
            "samples": [{"label": "自然", "seconds": round(len(sample) / INPUT_RATE, 3)}],
            "ref_audio": sample_path.name,
            "ref_text": source_transcript.read_text(encoding="utf-8").strip(),
            "source": "bundled://ty-voice-mac/voices/短视频男青年",
        }
        profile_path.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    settings = user_home() / "settings.json"
    if profile_path.is_file() and not settings.is_file():
        settings.write_text(
            json.dumps({"default": BUILTIN_VOICE_NAME}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )


def list_voices() -> list[dict]:
    _ensure_builtin_voice()
    root = ensure_user_home() / "voices"
    result = []
    for directory in sorted(root.iterdir() if root.exists() else []):
        profile = directory / "profile.json"
        if directory.is_dir() and profile.is_file():
            result.append(json.loads(profile.read_text(encoding="utf-8")))
    return result


def get_voice(name: str) -> dict:
    if name == BUILTIN_VOICE_NAME:
        _ensure_builtin_voice()
    profile = _voice_dir(name) / "profile.json"
    if not profile.is_file():
        available = ", ".join(item["name"] for item in list_voices()) or "(无)"
        raise ValueError(f"音色「{name}」不存在，可用音色：{available}")
    item = json.loads(profile.read_text(encoding="utf-8"))
    item["directory"] = str(profile.parent)
    item["ref_audio"] = str(profile.parent / item["ref_audio"])
    return item


def default_voice() -> str | None:
    _ensure_builtin_voice()
    settings = ensure_user_home() / "settings.json"
    if settings.is_file():
        return json.loads(settings.read_text(encoding="utf-8")).get("default")
    voices = list_voices()
    return voices[0]["name"] if voices else None


def set_default(name: str) -> dict:
    voice = get_voice(name)["name"]
    settings = ensure_user_home() / "settings.json"
    settings.write_text(json.dumps({"default": voice}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"default": voice}


def import_voice(
    name: str,
    audio_path: str | Path,
    transcript: str = "",
    label: str = "自然",
    start: float = 0.0,
    seconds: float = 0.0,
    set_as_default: bool = False,
    transcribe: bool = False,
    replace: bool = False,
) -> dict:
    source = resolve_path(audio_path)
    if not source.is_file():
        raise FileNotFoundError(f"参考音频不存在: {source}")
    if start < 0 or seconds < 0:
        raise ValueError("裁切起点和时长必须为非负数")
    audio, rate = read_audio(source, target_rate=None)
    begin = max(0, int(start * rate))
    end = len(audio) if seconds <= 0 else min(len(audio), begin + int(seconds * rate))
    sample = normalize_reference(audio[begin:end], rate)
    directory = _voice_dir(name)
    if (directory / "profile.json").exists() and not replace:
        raise ValueError(f"音色「{name}」已存在，请换名或用 --replace 明确替换")
    if not transcript.strip() and transcribe:
        from .transcribe import ASREngine
        transcript = ASREngine().transcribe(sample, INPUT_RATE)
    if not transcript.strip():
        raise ValueError("请用 --transcript 提供逐字稿，或用 --transcribe 自动转写")
    directory.mkdir(parents=True, exist_ok=True)
    sample_label = label.strip() or "自然"
    if "/" in sample_label or "\\" in sample_label or sample_label in {".", ".."}:
        raise ValueError("音色样本名称不能包含路径分隔符")
    output = directory / f"{sample_label}.wav"
    write_wav(output, sample, INPUT_RATE)
    profile = {
        "name": unicodedata.normalize("NFC", name.strip()),
        "description": "",
        "samples": [{"label": sample_label, "seconds": round(len(sample) / INPUT_RATE, 3)}],
        "ref_audio": output.name,
        "ref_text": transcript.strip(),
        "source": str(source),
    }
    (directory / "profile.json").write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if set_as_default:
        set_default(name)
    return {"voice": unicodedata.normalize("NFC", name.strip()), "sample": sample_label, "audio": str(output), "seconds": len(sample) / INPUT_RATE, "default": default_voice()}


def remove_voice(name: str) -> None:
    directory = _voice_dir(name)
    if directory.is_dir():
        shutil.rmtree(directory)
