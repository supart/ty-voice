"""Build one offline Windows add-on from an explicit list, never from a user installation."""
import argparse
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
from siang import ADAPTER_DIR, FILES, sha256, verify

NAME = 'TY-Voice-1.1-Thai-Extension.zip'
SHARED = (
    'LICENSE', 'ty-tts.cmd', 'engine/main.py', 'engine/siang.py', 'engine/synth.py',
    'engine/thai_text.py', 'engine/timeline.py', 'examples/thai.json',
    'thai/pronunciation-dictionary.json', 'skill/ty-tts/SKILL.md',
    'skill/ty-tts/agents/openai.yaml', 'skill/ty-tts/scripts/ty-tts.cmd',
    'tools/install-thai.py', 'tools/install-siangtts.py', 'tools/install-siangtts.cmd',
)
EXTENSION = (
    '00_安装泰语扩展.cmd', '01_环境诊断.cmd', '02_泰语试听.cmd',
    '03_卸载泰语扩展.cmd', 'tools/install-skill.cmd', '使用说明.md',
)


def build(output):
    verify()
    sources = {name: ROOT / name for name in SHARED}
    sources.update({name: ROOT / 'extensions' / 'thai' / name for name in EXTENSION})
    for name in (*FILES, 'model-manifest.json'):
        source = ADAPTER_DIR / name
        sources[source.relative_to(ROOT).as_posix()] = source
    output.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=output) as staging:
        path = Path(staging) / NAME
        with ZipFile(path, 'w') as archive:
            for name, source in sorted(sources.items()):
                entry = ZipInfo('Thai-Extension/' + name)
                entry.compress_type = ZIP_DEFLATED
                with archive.open(entry, 'w') as dest:
                    if name.startswith('models/'):
                        with source.open('rb') as stream:
                            shutil.copyfileobj(stream, dest)
                    else:
                        text = source.read_text(encoding='utf-8')
                        if name.endswith('.cmd'):
                            text = text.replace('\n', '\r\n')
                        dest.write(text.encode('utf-8'))
        with ZipFile(path) as archive:
            bad = archive.testzip()
            if bad:
                raise ValueError(f'CRC failure: {bad}')
        checksum = f'{sha256(path)}  {NAME}\n'
        path.replace(output / NAME)
        (output / 'SHA256.txt').write_text(checksum, encoding='ascii', newline='\n')
    print(f'{len(sources)} files, {(output / NAME).stat().st_size} bytes\n{checksum}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, default=ROOT / 'dist' / 'v1.1')
    build(parser.parse_args().out.resolve())
