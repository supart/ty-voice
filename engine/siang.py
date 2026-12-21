"""Pinned SiangTTS adapter shared by the runtime and offline packager."""
import hashlib
import json
from functools import lru_cache
from pathlib import Path

ADAPTER_DIR = Path(__file__).resolve().parents[1] / 'models' / 'adapters' / 'SiangTTS-Thai'
REPO = 'dubbing-ai/SiangTTS-VoxCPM2-Thai-LoRA'
REVISION = '7629a2421954ade454b9b46853aeddadbabec711'
WEIGHTS_SHA256 = '216cb2b4d211048f1d124543346721a5cdf7ebf15265ee109fb3ddf9374773fe'
FILES = ('lora_config.json', 'lora_weights.safetensors', 'README.md', 'LICENSE')
FILE_SHA256 = {
    'lora_config.json': '85c0f9bda3d02417f27d15ba53a4cd4a95184a30691bdd60423cc36783c8a07a',
    'lora_weights.safetensors': WEIGHTS_SHA256,
    'README.md': 'd85b93bf1cacc00b4bf908ec42cd9554ac4ddc6be47390835aeeeb9e66a4da9b',
    'LICENSE': '6cad92bd857a7f2df2cd615ee4b0ca54d31d6221e07e423c13b1515333b2756e',
}


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


@lru_cache(maxsize=8)
def cached_hash(path, size, mtime_ns):
    return sha256(path)


def verify(directory=ADAPTER_DIR):
    manifest = json.loads((directory / 'model-manifest.json').read_text(encoding='utf-8'))
    if not isinstance(manifest, dict) or (manifest.get('repo'), manifest.get('commit'), manifest.get('lora_weights_sha256')) != (REPO, REVISION, WEIGHTS_SHA256):
        raise ValueError('SiangTTS 安装清单与发行版本不匹配')
    for name, expected in FILE_SHA256.items():
        path = directory / name
        stat = path.stat()
        if cached_hash(path, stat.st_size, stat.st_mtime_ns) != expected:
            raise ValueError(f'SiangTTS {name} SHA-256 校验失败')
    return manifest
