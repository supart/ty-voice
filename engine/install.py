"""Register a small Codex skill for this Windows user, keeping the model in place."""
import sys
import json
import os
import shutil
import subprocess
from pathlib import Path

root=Path(__file__).resolve().parents[1]
source=root/'skill'/'ty-tts'
dest=Path.home()/'.agents'/'skills'/'ty-tts'
marker=dest/'location.txt'
managed=['SKILL.md','agents/openai.yaml','scripts/ty-tts.cmd','scripts/ty-asr.cmd']


def install_personal_voice():
    bundle = root / '个人音色'
    if not bundle.is_dir():
        return
    library = Path(os.getenv('TY_VOICE_HOME') or (Path(os.environ['LOCALAPPDATA']) / 'TY-Voice'))
    setting = bundle / 'settings.json'
    name = json.loads(setting.read_text(encoding='utf-8'))['default']
    source_voice, = (bundle / 'voices').iterdir()
    target = library / 'voices' / source_voice.name
    if not target.exists():
        shutil.copytree(source_voice, target)
    if not (target / 'profile.json').is_file():
        raise RuntimeError('个人音色目录不完整，请检查 ' + str(target))
    if not (library / 'settings.json').exists():
        shutil.copyfile(setting, library / 'settings.json')
        print('已设置默认音色 ' + name)
    else:
        print('个人音色可用，保留已有默认选择。')


def main():
    if dest.exists() and not marker.is_file():
        raise RuntimeError('同名技能已存在且不属于 TY Voice，请先检查 '+str(dest))
    if sys.argv[1]=='remove':
        if marker.exists():
            if Path(marker.read_text(encoding='utf-8').strip()) != root:
                raise RuntimeError('技能已关联其他版本，请从那个目录卸载。')
            for name in managed:
                (dest/name).unlink(missing_ok=True)
            marker.unlink()
            for folder in [dest/'scripts',dest/'agents',dest]:
                if folder.is_dir() and not any(folder.iterdir()):
                    folder.rmdir()
        print('已卸载 TY Voice 技能，音色库与模型保留。')
        return
    if not (root/'models'/'VoxCPM2'/'model.safetensors').is_file():
        raise RuntimeError('未找到完整的离线模型，请将整合包完整解压。')
    unpack=root/'runtime'/'Scripts'/'conda-unpack-script.py'
    if unpack.exists() and not (root/'.ty-unpacked').exists():
        subprocess.run([sys.executable,'-E','-s','-B','-X','utf8',str(unpack)],check=True)
        (root/'.ty-unpacked').write_text('ok',encoding='ascii')
    install_personal_voice()
    for name in managed:
        (dest/name).parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(source/name,dest/name)
    marker.write_text(str(root)+'\n',encoding='utf-8')
    print('已安装 TY Voice  '+str(dest)+'\n打开新的 Codex 对话，输入 $ty-tts 给这段视频配音。')


if __name__=='__main__':
    try:
        main()
    except Exception as e:
        print('TY Voice 操作失败  '+str(e),file=sys.stderr)
        sys.exit(1)
