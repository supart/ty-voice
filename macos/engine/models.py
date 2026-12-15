"""One manifest for downloading, packaging, diagnosing and loading local snapshots."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .paths import model_home

TTS = 'mlx-community/Qwen3-TTS-12Hz-1.7B-Base-6bit'
ASR = 'Qwen/Qwen3-ASR-0.6B-hf'
MODELS = json.loads(Path(__file__).with_name('models.lock.json').read_text(encoding='utf-8'))


def snapshot(model: str, root: Path | None = None) -> Path:
    root = root or model_home()
    directory = root / model.split('/')[-1]
    cache = root / ('models--' + model.replace('/', '--')) / 'snapshots' / MODELS[model]['revision']
    if not directory.exists() and cache.is_dir():
        return cache
    return directory


def problems(model: str, directory: Path, *, verify: bool = False) -> list[str]:
    errors = []
    for name, meta in MODELS[model]['files'].items():
        path = directory / name
        if not path.is_file() or path.stat().st_size != meta['bytes']:
            errors.append(str(path))
        elif verify:
            with path.open('rb') as stream:
                if hashlib.file_digest(stream, 'sha256').hexdigest() != meta['sha256']:
                    errors.append(str(path))
    return errors


def local_path(model: str) -> str:
    if model not in MODELS:
        return str(Path(model).expanduser().resolve(strict=True))
    directory = snapshot(model)
    errors = problems(model, directory)
    if errors:
        raise FileNotFoundError(f'模型缺失或不完整，请检查解压目录或按源码说明下载模型：{errors[0]}')
    return str(directory)
