from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import soundfile as sf


def read_audio(path: str | Path) -> tuple[np.ndarray, int]:
    """Read common audio files, or the first audio stream from a video."""

    source = Path(path).expanduser()
    if not source.is_file():
        raise FileNotFoundError(f"找不到输入文件: {source}")
    try:
        audio, rate = sf.read(source, dtype="float32", always_2d=False)
    except sf.LibsndfileError:
        # PyAV is bundled for formats such as MP4, MOV, M4A and some compressed
        # audio files that libsndfile does not decode on every macOS install.
        import av

        with av.open(str(source)) as container:
            if not container.streams.audio:
                raise ValueError(f"文件中没有音轨: {source}")
            stream = container.streams.audio[0]
            rate = int(stream.rate or 24_000)
            mixer = av.AudioResampler(format="flt", layout="mono", rate=rate)
            chunks = []
            for packet in container.decode(stream):
                for frame in mixer.resample(packet):
                    chunks.append(frame.to_ndarray().reshape(-1))
            for frame in mixer.resample(None):
                chunks.append(frame.to_ndarray().reshape(-1))
        audio = (
            np.concatenate(chunks).astype(np.float32)
            if chunks
            else np.zeros(0, dtype=np.float32)
        )

    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    if not len(audio) or not np.isfinite(audio).all():
        raise ValueError(f"音频为空或包含异常采样值: {source}")
    return audio, int(rate)


def resample(audio: np.ndarray, source_rate: int, target_rate: int) -> np.ndarray:
    if int(source_rate) == int(target_rate):
        return np.asarray(audio, dtype=np.float32)
    from scipy.signal import resample_poly

    divisor = math.gcd(int(source_rate), int(target_rate))
    return np.asarray(
        resample_poly(
            audio,
            int(target_rate) // divisor,
            int(source_rate) // divisor,
        ),
        dtype=np.float32,
    )
