from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np
import soundfile as sf

from .audio import OUTPUT_RATE, digest, fit_speed, read_audio, write_wav
from .synth import SynthEngine
from . import VERSION
from .voices import default_voice, get_voice


def stamp(samples: int) -> str:
    milliseconds = round(samples * 1000 / OUTPUT_RATE)
    seconds, ms = divmod(milliseconds, 1000)
    minutes, second = divmod(seconds, 60)
    hour, minute = divmod(minutes, 60)
    return f"{hour:02}:{minute:02}:{second:02},{ms:03}"


def parse_time(raw: str | float | int) -> float:
    if isinstance(raw, (int, float)):
        return float(raw)
    value = raw.replace(",", ".")
    if ":" not in value:
        return float(value)
    pieces = value.split(":")
    if len(pieces) != 3:
        raise ValueError(f"时间格式无效: {raw}")
    hour, minute, second = pieces
    return int(hour) * 3600 + int(minute) * 60 + float(second)


def load_script(path: str | Path | None = None, text: str | None = None) -> dict:
    if path:
        source = Path(path)
        payload = source.read_text(encoding="utf-8-sig")
        if source.suffix.lower() == ".json":
            value = json.loads(payload)
            return {"lines": value} if isinstance(value, list) else value
        if source.suffix.lower() == ".srt":
            lines = []
            for block in re.split(r"\n\s*\n", payload.strip()):
                parts = block.strip().splitlines()
                if not parts:
                    continue
                if parts[0].isdigit():
                    parts.pop(0)
                start, end = parts[0].split("-->")
                lines.append({"start": parse_time(start.strip()), "end": parse_time(end.strip()), "text": " ".join(parts[1:])})
            return {"lines": lines}
        text = payload
    if text is None:
        raise ValueError("没有提供脚本")
    bits = re.split(r"(?<=[。！？!?；;])|(?<=\.)\s+|\n+", text)
    lines = []
    for bit in bits:
        bit = bit.strip()
        while bit:
            size = min(len(bit), 120)
            if len(bit) > 120:
                position = max(bit.rfind(mark, 0, 120) for mark in " ，,、：")
                size = position + 1 if position > 45 else 120
            lines.append({"text": bit[:size].strip()})
            bit = bit[size:].strip()
    return {"lines": lines}


def _samples(value: float) -> int:
    if not math.isfinite(value) or value < 0:
        raise ValueError("时间必须为非负秒数")
    return round(value * OUTPUT_RATE)


def prepare(spec: dict, voice: str | None, style: str) -> list[tuple[dict, int | None, int | None, dict, str]]:
    lines = spec.get("lines") or []
    if not lines:
        raise ValueError("没有可朗读的台词")
    selected_voice = voice or spec.get("voice") or default_voice()
    if not selected_voice:
        raise ValueError("没有音色，请先执行 import")
    previous_end = 0
    result = []
    for index, item in enumerate(lines, 1):
        shown = str(item.get("text", "")).strip()
        spoken = str(item.get("spoken", shown)).strip()
        if not shown or not spoken:
            raise ValueError(f"第 {index} 句缺少文本")
        start = end = None
        if "start" in item or "end" in item:
            if "start" not in item or "end" not in item:
                raise ValueError(f"第 {index} 句必须同时提供 start 和 end")
            start, end = _samples(parse_time(item["start"])), _samples(parse_time(item["end"]))
            if end <= start or start < previous_end:
                raise ValueError(f"第 {index} 句时间无效或镜头重叠")
            previous_end = end
        record = {
            "index": index,
            "text": shown,
            "spoken": spoken,
            "style": item.get("style", style or spec.get("style", "")),
            "voice": item.get("voice") or selected_voice,
            "seed": int(item.get("seed", 42)),
            "pause": float(item.get("pause", 0.28)),
        }
        if start is not None:
            record.update(start=start / OUTPUT_RATE, end=end / OUTPUT_RATE)
        line_profile = get_voice(record["voice"])
        profile_bytes = Path(line_profile["ref_audio"]).read_bytes()
        key = digest(json.dumps(
            ["ty-voice-mac", VERSION, record, line_profile["ref_text"], digest(profile_bytes)],
            ensure_ascii=False,
            sort_keys=True,
        ).encode())
        result.append((record, start, end, line_profile, key))
    if "duration" in spec and _samples(parse_time(spec["duration"])) < previous_end:
        raise ValueError("时间轴总长度短于指定镜头")
    return result


def render(
    spec: dict,
    output: str | Path,
    voice: str | None = None,
    style: str = "",
    fresh: bool = False,
    engine: SynthEngine | None = None,
) -> dict:
    destination = Path(output).expanduser().resolve()
    cache = destination / ".ty-cache"
    clips = destination / "分句音频"
    cache.mkdir(parents=True, exist_ok=True)
    clips.mkdir(parents=True, exist_ok=True)
    planned = prepare(spec, voice, style)
    engine = engine or SynthEngine()
    rows, takes, captions, conflicts = [], [], [], []
    cursor = 0
    cached = 0
    for plan_index, (record, start, end, profile, key) in enumerate(planned):
        raw_path = cache / f"{key}.wav"
        hit = False
        if not fresh and raw_path.is_file():
            try:
                audio, rate = read_audio(raw_path, target_rate=OUTPUT_RATE)
                hit = rate == OUTPUT_RATE and len(audio) > 0
            except Exception:
                hit = False
        if not hit:
            audio = engine.run(record["spoken"], record["voice"], record["style"], record["seed"])
            write_wav(raw_path, audio, OUTPUT_RATE)
        else:
            cached += 1
        available = None if end is None else end - start
        fitted, speed, too_long = fit_speed(audio, OUTPUT_RATE, available)
        actual_start = max(cursor, start or 0)
        actual_end = actual_start + len(fitted)
        if too_long or (start is not None and actual_start > start):
            conflicts.append({
                "line": record["index"],
                "reason": "超过可用时长" if too_long else "前句延后",
                "delay": round((actual_start - (start or actual_start)) / OUTPUT_RATE, 4),
                "overflow": round(max(0, actual_end - (end or actual_end)) / OUTPUT_RATE, 4),
            })
        clip = clips / f"{record['index']:03}.wav"
        write_wav(clip, fitted, OUTPUT_RATE)
        rows.append({
            **record,
            "cache": key,
            "hit": hit,
            "start": actual_start / OUTPUT_RATE,
            "end": actual_end / OUTPUT_RATE,
            "raw_seconds": len(audio) / OUTPUT_RATE,
            "speed": round(speed, 6),
            "file": str(clip.relative_to(destination)),
        })
        takes.append((actual_start, fitted))
        captions.append(f"{record['index']}\n{stamp(actual_start)} --> {stamp(actual_end)}\n{record['text']}\n")
        next_start = planned[plan_index + 1][1] if plan_index + 1 < len(planned) else None
        pause = _samples(record["pause"]) if start is None and next_start is None and plan_index + 1 < len(planned) else 0
        cursor = actual_end + pause
    requested = _samples(parse_time(spec["duration"])) if spec.get("duration") is not None else 0
    if requested and cursor > requested and not conflicts:
        conflicts.append({"line": len(rows), "reason": "超过总时长", "overflow": (cursor - requested) / OUTPUT_RATE})
    total = max(cursor, requested, max((end or 0 for _, _, end, _, _ in planned), default=0))
    track = np.zeros(total, dtype=np.float32)
    for position, audio in takes:
        track[position:position + len(audio)] = audio
    filename = "完整试听_待调整.wav" if conflicts else "完整人声.wav"
    write_wav(destination / filename, track, OUTPUT_RATE)
    (destination / "中文字幕.srt").write_text("\n".join(captions), encoding="utf-8-sig")
    (destination / "配音导演稿.json").write_text(
        json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    report = {
        "version": VERSION,
        "track": filename,
        "seconds": total / OUTPUT_RATE,
        "conflicts": conflicts,
        "cached": cached,
        "lines": rows,
    }
    (destination / "时间对齐报告.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"status": "needs_timing" if conflicts else "ready", "track": str(destination / filename), "seconds": total / OUTPUT_RATE, "lines": len(rows), "cached": cached, "conflicts": conflicts, "report": str(destination / "时间对齐报告.json")}
