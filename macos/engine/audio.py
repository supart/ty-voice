from __future__ import annotations

import hashlib
import math
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

INPUT_RATE = 24_000
OUTPUT_RATE = 48_000


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_audio(path: str | Path, target_rate: int | None = None) -> tuple[np.ndarray, int]:
    source = Path(path).expanduser()
    try:
        audio, rate = sf.read(source, dtype="float32", always_2d=False)
    except sf.LibsndfileError:
        # SoundFile does not decode every compressed format on macOS. PyAV is
        # already present in the runtime and gives us a small fallback.
        import av

        with av.open(str(source)) as container:
            if not container.streams.audio:
                raise ValueError("文件中没有音轨")
            stream = container.streams.audio[0]
            rate = int(stream.rate or 24_000)
            mixer = av.AudioResampler(format="flt", layout="mono", rate=rate)
            chunks = [
                frame.to_ndarray().reshape(-1)
                for packet in container.decode(stream)
                for frame in mixer.resample(packet)
            ]
            chunks.extend(frame.to_ndarray().reshape(-1) for frame in mixer.resample(None))
        audio = np.concatenate(chunks).astype(np.float32) if chunks else np.zeros(0, dtype=np.float32)
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    if target_rate and int(rate) != target_rate:
        audio = resample(audio, int(rate), target_rate)
        rate = target_rate
    if not len(audio) or not np.isfinite(audio).all():
        raise ValueError(f"音频为空或包含异常采样值: {source}")
    return audio, int(rate)


def resample(audio: np.ndarray, source_rate: int, target_rate: int) -> np.ndarray:
    if source_rate == target_rate:
        return np.asarray(audio, dtype=np.float32)
    from scipy.signal import resample_poly

    divisor = math.gcd(int(source_rate), int(target_rate))
    return np.asarray(
        resample_poly(audio, target_rate // divisor, source_rate // divisor),
        dtype=np.float32,
    )


def normalize_reference(audio: np.ndarray, rate: int, max_seconds: float = 30.0) -> np.ndarray:
    if len(audio) == 0:
        raise ValueError("参考音频为空")
    if len(audio) > int(max_seconds * rate):
        raise ValueError(f"参考音频不能超过 {max_seconds:g} 秒")
    audio = resample(audio, rate, INPUT_RATE)
    peak = float(np.max(np.abs(audio)))
    if not np.isfinite(peak) or peak < 0.001:
        raise ValueError("参考音频静音或采样异常")
    return np.clip(audio, -1.0, 1.0)


def write_wav(path: str | Path, audio: np.ndarray, rate: int = OUTPUT_RATE) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, suffix=".wav", delete=False) as f:
        temporary = Path(f.name)
    try:
        sf.write(temporary, audio, rate, format="WAV", subtype="PCM_24")
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)


def fit_speed(audio: np.ndarray, rate: int, available_samples: int | None) -> tuple[np.ndarray, float, bool]:
    if not available_samples or len(audio) <= available_samples:
        return audio, 1.0, False
    ratio = len(audio) / available_samples
    if ratio > 1.1:
        return audio, 1.0, True
    import av

    # atempo emits whole windows, so allow a second pass from the original
    # waveform when the first pass misses the deadline by a few milliseconds.
    for speed in dict.fromkeys((min(1.1, ratio * 1.004), 1.1)):
        graph = av.filter.Graph()
        source = graph.add("abuffer", sample_rate=str(rate), sample_fmt="flt", channel_layout="mono")
        tempo = graph.add("atempo", tempo=str(speed))
        sink = graph.add("abuffersink")
        source.link_to(tempo)
        tempo.link_to(sink)
        graph.configure()
        frame = av.AudioFrame.from_ndarray(np.asarray(audio, dtype=np.float32)[None, :], format="flt", layout="mono")
        frame.sample_rate = rate
        source.push(frame)
        source.push(None)
        chunks = []
        while True:
            try:
                chunks.append(sink.pull().to_ndarray().reshape(-1))
            except (av.error.BlockingIOError, av.error.EOFError):
                break
        if chunks:
            adjusted = np.concatenate(chunks)
            if 0 < len(adjusted) <= available_samples:
                return np.clip(adjusted, -1.0, 1.0), speed, False
    return audio, 1.0, True
