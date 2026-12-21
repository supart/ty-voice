"""Download and verify the pinned SiangTTS adapter without touching VoxCPM2."""
import sys
import json
import os
from pathlib import Path
import shutil
import tempfile
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
from siang import ADAPTER_DIR as DEST, REPO, REVISION, WEIGHTS_SHA256, FILES, FILE_SHA256, sha256


def fetch(name, target):
    url = f'https://huggingface.co/{REPO}/resolve/{REVISION}/{name}?download=true'
    request = Request(url, headers={'User-Agent': 'TY-Voice-Thai-Extension/1.1'})
    with urlopen(request, timeout=60) as response, target.open('wb') as output:
        shutil.copyfileobj(response, output, 1024 * 1024)


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    manifest_path = DEST / 'model-manifest.json'
    if manifest_path.is_file():
        old = json.loads(manifest_path.read_text(encoding='utf-8'))
        if old.get('repo') == REPO and old.get('commit') == REVISION:
            if all((DEST / name).is_file() and sha256(DEST / name) == FILE_SHA256[name]
                   for name in FILES):
                print('SiangTTS 已安装且 SHA-256 完整，跳过下载。')
                return

    with tempfile.TemporaryDirectory(prefix='.siangtts-stage-', dir=DEST) as temporary:
        stage = Path(temporary)
        entries = {}
        already_installed = set()
        for name in FILES:
            existing = DEST / name
            if existing.is_file() and sha256(existing) == FILE_SHA256[name]:
                staged = existing
                already_installed.add(name)
            elif existing.is_file() and name == 'lora_weights.safetensors':
                raise RuntimeError(
                    '本地适配器权重存在但 SHA-256 错误；请手动检查后再运行，'
                    '安装器没有覆盖该文件。'
                )
            else:
                staged = stage / name
                print(f'下载 {name} …', flush=True)
                fetch(name, staged)
            size = staged.stat().st_size
            if size == 0:
                raise RuntimeError(f'{name} 下载结果为空。')
            file_hash = sha256(staged)
            if file_hash != FILE_SHA256[name]:
                raise RuntimeError(f'{name} SHA-256 不匹配，拒绝安装。')
            entries[name] = {'bytes': size, 'sha256': file_hash,
                             'source': f'https://huggingface.co/{REPO}/resolve/{REVISION}/{name}'}
        config_path = stage/'lora_config.json' if (stage/'lora_config.json').is_file() else DEST/'lora_config.json'
        config = json.loads(config_path.read_text(encoding='utf-8'))
        if config.get('base_model') != 'openbmb/VoxCPM2':
            raise RuntimeError('官方 LoRA 配置指向非 VoxCPM2 基础模型。')
        for name in FILES:
            if name not in already_installed:
                os.replace(stage/name, DEST/name)
    manifest = {
        'repo': REPO, 'commit': REVISION,
        'model_license': 'CC-BY-SA-4.0', 'source_code_license': 'Apache-2.0',
        'base_model': 'openbmb/VoxCPM2', 'voxcpm_version': '2.0.3',
        'files': entries, 'lora_weights_sha256': WEIGHTS_SHA256,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(f'SiangTTS 安装完成：{DEST}')
    print(f'权重 SHA-256：{WEIGHTS_SHA256}')


if __name__ == '__main__':
    main()
