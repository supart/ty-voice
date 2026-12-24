"""Install a tiny launcher and shared instructions, leaving models in place."""
from pathlib import Path
import os
import shutil

from . import ROOT
from .models import ASR, TTS, local_path
from .voices import default_voice

MANAGED = ('SKILL.md', 'agents/openai.yaml', 'scripts/ty-tts', 'scripts/ty-asr')


def register(remove: bool = False) -> dict:
    source = (ROOT / 'skill/ty-tts') if (ROOT / 'skill').is_dir() else (ROOT.parent / 'skill/ty-tts')
    dest = Path.home() / '.agents/skills/ty-tts'
    marker = dest / 'location.txt'
    if dest.is_symlink() or (dest.exists() and not marker.is_file()):
        raise RuntimeError(f'已有同名 Skill，已保留原目录。请先检查 {dest}')
    if any((dest / name).is_symlink() for name in (*MANAGED, 'location.txt', 'agents', 'scripts')):
        raise RuntimeError(f'安装目录存在符号链接，请先检查 {dest}')
    if remove:
        if marker.exists():
            if Path(marker.read_text(encoding='utf-8').rstrip('\n')) != ROOT:
                raise RuntimeError('该技能已关联另一个目录，请从对应版本卸载。')
            for name in MANAGED:
                (dest / name).unlink(missing_ok=True)
            marker.unlink()
            for directory in (dest / 'agents', dest / 'scripts', dest):
                if directory.is_dir() and not any(directory.iterdir()):
                    directory.rmdir()
        return {'message': '已卸载 TY Voice 技能，保留模型和个人音色。'}
    old = Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex') / 'skills/ty-tts'
    if old.exists() and old.resolve() != dest.resolve():
        raise RuntimeError(f'已保留另一份同名技能 {old}，请先将它移出技能目录，或直接使用 ./ty-tts。')
    local_path(TTS)
    if (ROOT / 'runtime').is_dir():
        local_path(ASR)
    if not all((source / name).is_file() for name in MANAGED):
        raise FileNotFoundError('共享 Skill 文件不完整，请完整解压。')
    voice = default_voice()
    for name in MANAGED:
        (dest / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(source / name, dest / name)
    marker.write_text(str(ROOT) + '\n', encoding='utf-8')
    return {'message': '已安装。打开新对话，用 $ty-tts 给视频配音。', 'skill': str(dest), 'default': voice}
