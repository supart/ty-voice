"""Switch the registered Windows Skill, leaving the 1.0 installation intact."""
import argparse
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT.parent
sys.path.insert(0, str(ROOT / 'engine'))
from siang import verify

SKILL = Path.home() / '.agents' / 'skills' / 'ty-tts'
BACKUP = Path(os.environ['LOCALAPPDATA']) / 'TY-Voice' / 'thai-skill-backup'
MANAGED = ('SKILL.md', 'agents/openai.yaml', 'scripts/ty-tts.cmd', 'location.txt')


def snapshot(folder):
    return {name: (folder / name).read_bytes() if (folder / name).is_file() else None
            for name in MANAGED}


def write_files(folder, files):
    for name, content in files.items():
        path = folder / name
        if content is None:
            path.unlink(missing_ok=True)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
            f.write(content)
        Path(f.name).replace(path)


def switch(action):
    previous = snapshot(SKILL)
    marker = previous['location.txt']
    if SKILL.exists() and not marker:
        raise RuntimeError(f'同名 Skill 未关联 TY Voice，未覆盖：{SKILL}')
    owner = Path(marker.decode('utf-8-sig').strip()).resolve() if marker else None
    if owner not in (None, BASE, ROOT):
        raise RuntimeError(f'当前 Skill 关联其他安装，请先从原目录卸载：{owner}')

    if action == 'install':
        if owner == BASE and None in previous.values():
            raise RuntimeError('原版 Skill 注册不完整，请先运行原版 00_安装Codex技能.cmd。')
        for name in ('runtime/python.exe', 'models/VoxCPM2/model.safetensors',
                     'models/VoxCPM2/audiovae.pth', 'tools/ffmpeg/ffmpeg.exe',
                     'ty-tts.cmd', 'skill/ty-tts/SKILL.md'):
            if not (BASE / name).is_file():
                raise RuntimeError(f'请把 Thai-Extension 放入完整的 TY-Voice 文件夹，缺少：{name}')
        verify()
        target = snapshot(ROOT / 'skill' / 'ty-tts')
        target['location.txt'] = f'{ROOT}\n'.encode()
        if None in target.values():
            raise RuntimeError('扩展 Skill 文件不完整，请重新解压扩展包。')
        if owner != ROOT:
            write_files(BACKUP, previous)
            write_files(BACKUP, {'state': b'base' if owner else b'absent'})
    else:
        if owner != ROOT:
            raise RuntimeError('当前 Skill 未指向本扩展，无需卸载。')
        state = (BACKUP / 'state').read_bytes()
        target = snapshot(BACKUP)
        if state == b'base':
            if None in target.values() or Path(target['location.txt'].decode('utf-8-sig').strip()).resolve() != BASE:
                raise RuntimeError('原注册备份不完整，请重新运行原版安装器恢复。')
        elif state != b'absent' or any(target.values()):
            raise RuntimeError('无法确认安装前的状态，请重新运行原版安装器恢复。')

    try:
        write_files(SKILL, target)
    except OSError:
        write_files(SKILL, previous)
        raise
    if action == 'remove':
        for folder in (SKILL / 'agents', SKILL / 'scripts', SKILL):
            if folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()
        print('已恢复安装前的 Skill 状态。模型和个人音色保留。')
    else:
        print('泰语扩展已启用。打开新的 Codex 会话，输入：$ty-tts 用泰语读：สวัสดีครับ')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('install', 'remove'), nargs='?', default='install')
    try:
        switch(parser.parse_args().action)
    except (OSError, ValueError, RuntimeError) as error:
        print(f'操作失败：{error}', file=sys.stderr)
        sys.exit(1)
