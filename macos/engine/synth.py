from __future__ import annotations

import logging
import re

import numpy as np

from .audio import INPUT_RATE, OUTPUT_RATE, resample
from .models import TTS as DEFAULT_MODEL, local_path
from .voices import get_voice

logger = logging.getLogger(__name__)


class SynthEngine:
    def __init__(self, model_name: str = DEFAULT_MODEL, offline: bool = True):
        self.model_name = model_name
        self.offline = offline
        self.model = None

    def _load(self):
        if self.model is not None:
            return self.model
        import os

        if self.offline:
            os.environ.setdefault("HF_HUB_OFFLINE", "1")
            os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
        from mlx_audio.tts.utils import load_model

        logger.info("loading MLX model: %s", self.model_name)
        self.model = load_model(local_path(self.model_name))
        logger.info("MLX model loaded: sample_rate=%s", getattr(self.model, "sample_rate", INPUT_RATE))
        return self.model

    def run(
        self,
        text: str,
        voice: str,
        style: str = "",
        seed: int = 42,
        max_tokens: int = 4096,
    ) -> np.ndarray:
        text = re.sub(r"[\r\n]+", " ", text).strip()
        if not text:
            raise ValueError("朗读文本不能为空")
        profile = get_voice(voice)
        ref_text = profile.get("ref_text", "").strip()
        if not ref_text:
            raise ValueError(f"音色「{voice}」缺少参考逐字稿，请在 import 时提供 transcript")
        model = self._load()
        kwargs = {
            "text": text,
            "ref_audio": profile["ref_audio"],
            "ref_text": ref_text,
            "lang_code": "Chinese",
            "max_tokens": int(max_tokens),
            "verbose": False,
            "stream": False,
        }
        # Base voice cloning does not accept instruct. Keep the director's style
        # in the cache key and use punctuation/segmentation in the spoken text.
        if style:
            logger.debug("style guidance retained in director metadata: %s", style)
        chunks = []
        sample_rate = int(getattr(model, "sample_rate", INPUT_RATE))
        import mlx.core as mx

        mx.random.seed(int(seed))
        for result in model.generate(**kwargs):
            audio = np.asarray(result.audio, dtype=np.float32)
            if audio.ndim > 1:
                audio = audio.reshape(-1)
            chunks.append(audio)
        if not chunks:
            raise RuntimeError("TTS 没有返回音频")
        audio = np.concatenate(chunks).astype(np.float32)
        audio = resample(audio, sample_rate, OUTPUT_RATE)
        peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
        if peak < 1e-4 or not np.isfinite(peak):
            raise RuntimeError("TTS 返回了静音或异常音频")
        return np.clip(audio / max(1.0, peak), -1.0, 1.0)
