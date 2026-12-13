"""TY Voice • native Windows, offline synthesis and local voice profiles."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / 'models' / 'VoxCPM2'
FFMPEG = ROOT / 'tools' / 'ffmpeg' / 'ffmpeg.exe'
BUILTIN = ROOT / 'voices'
USER = Path(os.getenv('TY_VOICE_HOME') or (Path(os.environ['LOCALAPPDATA']) / 'TY-Voice'))
RATE = 48000
DEFAULT = '自然女声'
SPEC = {'model': 'VoxCPM2', 'version': '2.0.3', 'cfg_value': 2.0, 'inference_timesteps': 10}
SAMPLE = '你好，我是你的配音搭档。今天，我们从一段特别的声音开始。'


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save(path, obj):
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode='w', encoding='utf-8', delete=False) as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)
    os.replace(f.name, path)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def audio_ok(x):
    if len(x) < RATE // 20 or not np.isfinite(x).all() or np.max(np.abs(x)) < 0.001:
        raise ValueError('音频太短、静音或采样异常，请换一个样本或 seed')
    return x


def wave(path, x):
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix='.wav', delete=False) as f:
        tmp = Path(f.name)
    try:
        sf.write(tmp, x, RATE, subtype='PCM_24')
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def ff(*args, data=None):
    proc = subprocess.run([FFMPEG, '-v','error','-nostdin',*args,'-ac','1','-ar',str(RATE),
                           '-f','f32le','pipe:1'],input=data,capture_output=True)
    if proc.returncode:
        raise ValueError(proc.stderr.decode('utf-8','replace')[-400:])
    return audio_ok(np.frombuffer(proc.stdout, dtype='<f4').copy())


def trim(x):
    audio_ok(x)
    idx = np.flatnonzero(np.abs(x) > np.max(np.abs(x)) * .008)
    x = x[max(0,idx[0]-1920):idx[-1]+3841].copy()
    audio_ok(x)
    fade = np.linspace(0,1,240)
    x[:240] *= fade
    x[-240:] *= fade[::-1]
    return x * min(0.90 / np.max(np.abs(x)), .12 / max(1e-6, np.sqrt(np.mean(x**2))))


def default_voice():
    prefs = USER / 'settings.json'
    return read(prefs)['default'] if prefs.exists() else DEFAULT


def profiles():
    result = {}
    for base in (BUILTIN, USER/'voices'):
        for path in sorted(base.glob('*/profile.json')):
            item = read(path)
            result[item['name']] = (path.parent,item)
    return result


def profile(name):
    voices = profiles()
    if name not in voices:
        raise ValueError(f'音色「{name}」不存在，可用音色：{list(voices)}')
    return voices[name]


def add_sample(name, label, audio, transcript='', description='', seed=42, builtin=False, replace=False):
    name, label = name.strip(), label.strip()
    if not name or not label:
        raise ValueError('音色名称和情绪标签不能为空')
    base = BUILTIN if builtin else USER/'voices'
    directory = base / digest(name.encode())[:16]
    if name in profiles():
        old,info = profile(name)
        if old != directory:
            raise ValueError('预置音色名称已占用，请换一个名称')
    else:
        info = dict(name=name, description=description, seed=seed, samples={})
    if label in info['samples'] and not replace:
        raise ValueError('该标签已存在，请换一个标签或指定 --replace')
    filename = digest(label.encode()+audio.tobytes())[:20]+'.wav'
    wave(directory/filename,audio)
    info['samples'][label] = dict(file=filename, transcript=transcript.strip(), seconds=round(len(audio)/RATE,3))
    if description:
        info.update(description=description,seed=seed)
    save(directory/'profile.json',info)
    return directory/filename


def resolve(name,label='',style=''):
    folder, info = profile(name)
    samples = info['samples']
    key = label or next((k for k in samples if k in style), '自然' if '自然' in samples else next(iter(samples)))
    if key not in samples:
        raise ValueError(f'{name} 的样本中没有 {key}，可选 {list(samples)}')
    sample = samples[key]
    wav = folder/sample['file']
    return key,wav,sample['transcript'],info['seed']

class Engine:
    def __init__(self):
        self.model = None

    def run(self, text, style='', seed=42, ref=None, transcript=''):
        import torch
        if self.model is None:
            if not torch.cuda.is_available():
                raise RuntimeError('未检测到可用的 NVIDIA CUDA 显卡，请检查驱动')
            from voxcpm import VoxCPM
            self.model = VoxCPM.from_pretrained(str(MODEL), load_denoiser=False,
                local_files_only=True, optimize=False, device='cuda')
            if self.model.tts_model.sample_rate != RATE:
                raise RuntimeError('需要 48 kHz VoxCPM2 模型')
        torch.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        style = re.sub(r'[()（）\r\n]', ' ', style).strip()
        opts = {'reference_wav_path':str(ref)} if ref else {}
        if ref and transcript:
            opts.update(prompt_wav_path=str(ref),prompt_text=transcript)
        with torch.inference_mode():
            raw = self.model.generate(text=(f'({style})' if style else '')+text,
                cfg_value=SPEC['cfg_value'], inference_timesteps=SPEC['inference_timesteps'],
                normalize=False, denoise=False, **opts)
        return trim(np.asarray(raw, dtype='float32').reshape(-1))


def presets():
    engine = Engine()
    for name,style,seed in [
        ('自然女声','年轻女性，标准普通话，声音清澈柔和，像朋友一样自然聊天，语速适中',42),
        ('沉稳男声','成熟男性，标准普通话，低沉浑厚的男中音，沉稳从容，吐字清楚',17),
        ('活力解说','年轻女性，明亮有活力，带着笑意，富有感染力的游戏解说，节奏轻快',73)]:
        if name in profiles():
            continue
        x = engine.run(SAMPLE, style, seed)
        print(name, len(x)/RATE, flush=True)
        add_sample(name,'自然',x,SAMPLE,style,seed,builtin=True)
