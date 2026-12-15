from __future__ import annotations

import logging

import numpy as np

from .audio import read_audio, resample
from .models import ASR as DEFAULT_MODEL, local_path

logger = logging.getLogger(__name__)
TARGET_SAMPLE_RATE = 16_000


def apply_corrections(text: str, corrections: dict[str, str] | None = None) -> str:
    for wrong, right in (corrections or {}).items():
        text = text.replace(wrong, right)
    return text


class ASREngine:
    def __init__(
        self,
        model_name: str = DEFAULT_MODEL,
        language: str = "Chinese",
        hotwords: str | list[str] = "",
        max_new_tokens: int = 256,
        corrections: dict[str, str] | None = None,
        offline: bool = True,
    ):
        self.model_name = model_name
        self.language = language
        self.hotwords = ", ".join(hotwords) if isinstance(hotwords, list) else hotwords.strip()
        self.max_new_tokens = int(max_new_tokens)
        self.corrections = corrections or {}
        self.offline = offline
        self.processor = None
        self.model = None

    def _load(self):
        if self.model is not None:
            return
        import os
        import torch
        from transformers import AutoModelForMultimodalLM, AutoProcessor

        if self.offline:
            os.environ.setdefault("HF_HUB_OFFLINE", "1")
            os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
        load_options = {"local_files_only": self.offline}
        directory = local_path(self.model_name)
        self.processor = AutoProcessor.from_pretrained(directory, **load_options)
        self.model = AutoModelForMultimodalLM.from_pretrained(
            directory,
            dtype=torch.float32,
            device_map="auto",
            **load_options,
        )
        logger.info("Qwen3-ASR loaded: %s device=%s", self.model_name, self.model.device)

    def transcribe(self, audio: np.ndarray, sample_rate: int) -> str:
        import torch

        self._load()
        audio = np.asarray(audio, dtype=np.float32)
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        audio = resample(audio, sample_rate, TARGET_SAMPLE_RATE)
        if self.hotwords:
            conversation = [[
                {"role": "system", "content": [{"type": "text", "text": f"Vocabulary: {self.hotwords}"}]},
                {"role": "user", "content": [{"type": "audio", "audio": audio, "sampling_rate": TARGET_SAMPLE_RATE}]},
                {"role": "assistant", "content": [{"type": "text", "text": f"language {self.language}<asr_text>"}]},
            ]]
            inputs = self.processor.apply_chat_template(
                conversation, tokenize=True, return_dict=True, continue_final_message=True,
            )
        else:
            inputs = self.processor.apply_transcription_request(audio=audio, language=self.language)
        inputs = inputs.to(self.model.device, self.model.dtype)
        with torch.inference_mode():
            output = self.model.generate(
                **inputs,
                max_new_tokens=self.max_new_tokens,
                do_sample=False,
            )
        generated = output[:, inputs["input_ids"].shape[1]:]
        text = self.processor.decode(generated, return_format="transcription_only")[0].strip()
        return apply_corrections(text, self.corrections)

    def transcribe_file(self, path: str) -> str:
        audio, rate = read_audio(path, target_rate=None)
        return self.transcribe(audio, rate)
