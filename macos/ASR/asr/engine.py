from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import numpy as np

from .audio import read_audio, resample

TARGET_SAMPLE_RATE = 16_000
MODEL_DIRECTORY_NAME = "Qwen3-ASR-0.6B-hf"


def apply_corrections(text: str, corrections: dict[str, str] | None = None) -> str:
    for wrong, right in (corrections or {}).items():
        text = text.replace(wrong, right)
    return text


def _find_cached_model() -> Path | None:
    cache_root = Path(
        os.environ.get(
            "HF_HOME",
            Path.home() / ".cache" / "huggingface",
        )
    )
    if cache_root.name != "huggingface":
        cache_root = cache_root / "huggingface"
    snapshots = cache_root / "hub" / "models--Qwen--Qwen3-ASR-0.6B-hf" / "snapshots"
    candidates = sorted(
        (
            item
            for item in snapshots.iterdir()
            if item.is_dir()
            and (item / "config.json").is_file()
            and (item / "model.safetensors").is_file()
        ),
        key=lambda item: item.stat().st_mtime,
        reverse=True,
    ) if snapshots.is_dir() else []
    return candidates[0] if candidates else None


def resolve_model_path(model_path: str | Path | None = None) -> Path:
    explicit = model_path or os.environ.get("TY_ASR_MODEL")
    if explicit:
        candidate = Path(explicit).expanduser().resolve()
        if candidate.is_file():
            candidate = candidate.parent
        if (candidate / "config.json").is_file():
            return candidate
        raise FileNotFoundError(f"ASR 模型目录不完整: {candidate}")

    bundled = Path(__file__).resolve().parents[1] / "models" / MODEL_DIRECTORY_NAME
    if (bundled / "config.json").is_file():
        return bundled

    cached = _find_cached_model()
    if cached:
        return cached

    raise FileNotFoundError(
        "找不到 Qwen3-ASR-0.6B 模型。请解压 ASR 离线包，"
        "或设置 TY_ASR_MODEL 指向包含 config.json 的模型目录。"
    )


class ASREngine:
    """Offline Qwen3-ASR runner for audio and video files."""

    def __init__(
        self,
        model_path: str | Path | None = None,
        language: str | None = None,
        hotwords: str | list[str] = "",
        max_new_tokens: int = 256,
        corrections: dict[str, str] | None = None,
        device: str = "auto",
    ):
        self.model_path = resolve_model_path(model_path)
        self.language = language or None
        self.hotwords = (
            ", ".join(hotwords) if isinstance(hotwords, list) else hotwords.strip()
        )
        self.max_new_tokens = int(max_new_tokens)
        self.corrections = corrections or {}
        self.requested_device = device
        self.device = None
        self.processor = None
        self.model = None

    def _choose_device(self, torch: Any):
        if self.requested_device in {"mps", "cpu"}:
            return torch.device(self.requested_device)
        mps = getattr(torch.backends, "mps", None)
        if mps is not None and mps.is_available():
            return torch.device("mps")
        return torch.device("cpu")

    def _load(self) -> None:
        if self.model is not None:
            return
        import torch
        from transformers import AutoModelForMultimodalLM, AutoProcessor

        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
        self.device = self._choose_device(torch)
        self.processor = AutoProcessor.from_pretrained(
            str(self.model_path),
            local_files_only=True,
        )
        self.model = AutoModelForMultimodalLM.from_pretrained(
            str(self.model_path),
            dtype=torch.float32,
            local_files_only=True,
        )
        self.model.to(self.device)
        self.model.eval()

    def transcribe(self, audio: np.ndarray, sample_rate: int) -> dict[str, Any]:
        import torch

        self._load()
        audio = np.asarray(audio, dtype=np.float32)
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        audio = resample(audio, sample_rate, TARGET_SAMPLE_RATE)

        request: dict[str, Any] = {
            "audio": audio,
            "processor_kwargs": {"sampling_rate": TARGET_SAMPLE_RATE},
        }
        if self.language:
            request["language"] = self.language
        if self.hotwords:
            request["processor_kwargs"]["prompt"] = f"Vocabulary: {self.hotwords}"

        inputs = self.processor.apply_transcription_request(**request)
        inputs = inputs.to(self.device, self.model.dtype)
        with torch.inference_mode():
            output = self.model.generate(
                **inputs,
                max_new_tokens=self.max_new_tokens,
                do_sample=False,
            )
        generated = output[:, inputs["input_ids"].shape[1] :]
        parsed = self.processor.decode(generated, return_format="parsed")[0]
        if isinstance(parsed, dict):
            language = parsed.get("language")
            text = parsed.get("transcription", "")
        else:
            language = None
            text = self.processor.decode(
                generated,
                return_format="transcription_only",
            )[0]
        return {
            "language": language,
            "text": apply_corrections(str(text).strip(), self.corrections),
        }

    def transcribe_file(self, path: str | Path) -> dict[str, Any]:
        audio, rate = read_audio(path)
        result = self.transcribe(audio, rate)
        result["duration_seconds"] = round(len(audio) / rate, 3)
        return result
