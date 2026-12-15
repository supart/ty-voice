"""Explicit online provisioning for source users. Never called by the offline CLI."""
import argparse
import sys
from pathlib import Path

from huggingface_hub import snapshot_download

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.models import ASR, MODELS, TTS, problems

parser = argparse.ArgumentParser()
parser.add_argument('--with-asr', action='store_true')
args = parser.parse_args()
for model in ([TTS, ASR] if args.with_asr else [TTS]):
    info = MODELS[model]
    folder = snapshot_download(model, revision=info['revision'], allow_patterns=list(info['files']))
    failed = problems(model, Path(folder), verify=True)
    if failed:
        raise SystemExit('模型校验失败：' + ', '.join(failed))
    print(model, folder)
