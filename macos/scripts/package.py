"""Build the Mac source archive and a relocatable offline distribution from locked inputs."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata as metadata
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import tomllib
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine.models import MODELS, problems, snapshot
from engine import VERSION

LOCK = tomllib.loads((ROOT / 'uv.lock').read_text())['package']
TITLE = f'TY-Voice-{VERSION}-macOS-AppleSilicon'
VOICE = {'短视频up主男青年.wav': '44c58f2003db86481f7021262a86b822b0faa209c875d98f3724f6c74244caa2',
         'ref.txt': '10f911fe4a07a548b39c426188bf9bf7dc9fdcd4e5e923e97d382f3b8ddbc58e'}
COMMON = '''licenses/lgpl-2.1.txt licenses/lgpl-3.0.txt licenses/gpl-3.0.txt LICENSE VERSION README.md README.en.md 第三方组件.md ty-tts ty-tts-mac
00_安装Codex技能.command 01_环境诊断.command 02_试听音色.command 03_卸载Codex技能.command 04_示例配音.command
engine/__init__.py engine/audio.py engine/main.py engine/models.py engine/models.lock.json engine/paths.py
engine/synth.py engine/timeline.py engine/transcribe.py engine/voices.py engine/install.py
examples/两句入门.json examples/试听台词.txt scripts/command.sh'''.split()
SOURCE = '''pyproject.toml uv.lock tests/test_logic.py scripts/setup.sh scripts/fetch_models.py scripts/package.py'''.split()
SKILL = ['SKILL.md', 'agents/openai.yaml', 'scripts/ty-tts', 'scripts/ty-asr']


def digest(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def copy(src: Path, dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(src, dest)  # follow cache links, without copying Finder metadata


def stage_code(dest: Path, source: bool):
    package = dest / 'macos' if source else dest
    for name in COMMON + (SOURCE if source else []):
        copy(ROOT / name, package / name)
    for name in SKILL:
        if source or not name.endswith('.cmd'):
            copy(ROOT / 'skill/ty-tts' / name, dest / 'skill/ty-tts' / name)
    if source:
        (dest / 'README.md').write_text(f'# TY Voice Mac {VERSION}\n\n[中文安装说明](macos/README.md) · [English](macos/README.en.md)\n\n源码版请进入 `macos` 目录。`skill/ty-tts` 与 Windows 版共用。此包不含运行时、模型及录音。\n', encoding='utf-8')


def install_mlx(site: Path, wheels: Path):
    # uv picks a newer OS target on a newer build host. Use the 14.0 wheels on purpose.
    wheels.mkdir(parents=True, exist_ok=True)
    for pkg in LOCK:
        if pkg['name'] not in {'mlx', 'mlx-metal'}:
            continue
        wheel, = [w for w in pkg['wheels'] if 'macosx_14_0_arm64' in w['url'] and
                  ('cp312-cp312' in w['url'] or 'py3-none' in w['url'])]
        path = wheels / wheel['url'].split('/')[-1]
        if not path.exists():
            subprocess.run(['curl', '-fLsS', '--retry', '2', '-o', str(path), wheel['url']], check=True)
        if 'sha256:' + digest(path) != wheel['hash']:
            raise ValueError(f'Invalid wheel checksum: {path}')
        with ZipFile(path) as z:
            z.extractall(site)


def runtime(dest: Path, wheels: Path):
    if platform.python_version() != '3.12.13' or sys.platform != 'darwin' or platform.machine() != 'arm64':
        raise RuntimeError('Use uv CPython 3.12.13 on Apple Silicon')
    base = Path(sys.base_prefix).resolve()
    installed = Path(sysconfig.get_path('purelib'))
    expected = {p['name']: p['version'] for p in LOCK if 'registry' in p['source']}
    actual = {re.sub('[-_.]+', '-', d.name.lower()): d.version for d in metadata.distributions(path=[str(installed)])}
    if actual != expected or sys.base_prefix == sys.prefix:
        raise RuntimeError('Build in a clean venv with uv sync --locked --no-dev --extra asr')
    target = dest / 'runtime'
    for name in ('bin/python3.12', 'lib/libpython3.12.dylib', 'lib/libtcl9.0.dylib', 'lib/libtcl9tk9.0.dylib'):
        copy(base / name, target / name)
    std = target / 'lib/python3.12'
    ignore = shutil.ignore_patterns('__pycache__', '*.pyc', '.DS_Store', '*.wav', '*.mp3', '*.m4a', '_virtualenv.*',
                                    'site-packages', 'mlx', 'mlx-*.dist-info', 'mlx_metal-*.dist-info')
    shutil.copytree(base / 'lib/python3.12', std, ignore=ignore, copy_function=shutil.copy)
    for config in std.glob('_sysconfigdata*.py'):
        text = config.read_text().replace(str(base), '{TY_PREFIX}')
        text += '''\n# TY Voice: resolve the installation prefix after moving the runtime.\nimport sys\nbuild_time_vars = {k: v.replace("{TY_PREFIX}", sys.base_prefix) if isinstance(v, str) else v for k, v in build_time_vars.items()}\n'''
        config.write_text(text)
    site = std / 'site-packages'
    shutil.copytree(installed, site, ignore=ignore, copy_function=shutil.copy)
    install_mlx(site, wheels)
    apache = next(site.glob('transformers-*.dist-info/licenses/LICENSE')).read_text()
    (dest / 'Apache-2.0.txt').write_text(apache[apache.index('Apache License'):], encoding='utf-8')
    versions = [f'TY Voice Mac {VERSION}', f'CPython {platform.python_version()} arm64', 'MLX wheel target macosx_14_0_arm64']
    versions.extend(f'{name}=={v}' for name, v in sorted(actual.items()))
    versions.extend(f"{name}@{data['revision']}" for name, data in MODELS.items())
    (dest / 'versions.txt').write_text('\n'.join(versions) + '\n', encoding='utf-8')


def stage_assets(dest: Path, voice: Path, cache: Path | None):
    for name, sha in VOICE.items():
        if digest(voice / name) != sha:
            raise ValueError(f'Unexpected reference asset: {name}')
        copy(voice / name, dest / 'voices/短视频男青年' / name)
    for model, info in MODELS.items():
        src = snapshot(model, cache)
        target = dest / 'models' / model.split('/')[-1]
        for name in info['files']:
            copy(src / name, target / name)
        failed = problems(model, target, verify=True)
        if failed:
            raise RuntimeError('Model integrity failure: ' + ', '.join(failed))


def archive(root: Path, folder: Path):
    path = folder / (root.name + '.zip')
    checksum = path.with_suffix('.sha256')
    if path.exists() or checksum.exists():
        raise FileExistsError(f'Use an empty output folder: {path}')
    with ZipFile(path, 'x', compression=ZIP_DEFLATED, compresslevel=4, allowZip64=True) as z:
        for f in sorted(root.rglob('*')):
            if f.is_symlink():
                raise ValueError(f'Unexpected link: {f}')
            if not f.is_file():
                continue
            if f.name in {'.DS_Store', 'location.txt', 'settings.json', '.env'} or '__pycache__' in f.parts:
                raise ValueError(f'Unexpected file: {f}')
            method = ZIP_STORED if f.suffix == '.safetensors' else ZIP_DEFLATED
            z.write(f, f.relative_to(root.parent), compress_type=method)
    checksum.write_text(f'{digest(path)}  {path.name}\n', encoding='utf-8')
    print(path, path.stat().st_size, flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--out', type=Path, default=ROOT / 'dist')
    cli.add_argument('--voice-dir', type=Path)
    cli.add_argument('--model-cache', type=Path)
    cli.add_argument('--wheel-cache', type=Path)
    cli.add_argument('--source-only', action='store_true')
    args = cli.parse_args()
    if not args.source_only and not args.voice_dir:
        cli.error('--voice-dir is required for the offline package')
    args.out.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=args.out) as tmp:
        work = Path(tmp)
        source = work / (TITLE + '-Source')
        stage_code(source, source=True)
        archive(source, args.out)
        if args.source_only:
            return
        offline = work / (TITLE + '-Offline')
        stage_code(offline, source=False)
        print('Preparing isolated Python runtime…', flush=True)
        runtime(offline, args.wheel_cache or work / 'wheels')
        print('Copying and verifying model snapshots and reference…', flush=True)
        stage_assets(offline, args.voice_dir, args.model_cache)
        print('Writing ZIP64…', flush=True)
        archive(offline, args.out)


if __name__ == '__main__':
    main()
