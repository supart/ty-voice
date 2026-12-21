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
import time
from siang import ADAPTER_DIR, verify

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
BASE_ROOT = Path(os.getenv('TY_VOICE_BASE') or ROOT).resolve()
MODEL = BASE_ROOT / 'models' / 'VoxCPM2'
FFMPEG = BASE_ROOT / 'tools' / 'ffmpeg' / 'ffmpeg.exe'
BUILTIN = BASE_ROOT / 'voices'
ADAPTER_CONFIG = ADAPTER_DIR / 'lora_config.json'
ADAPTER_WEIGHTS = ADAPTER_DIR / 'lora_weights.safetensors'
USER = Path(os.getenv('TY_VOICE_HOME') or (Path(os.environ['LOCALAPPDATA']) / 'TY-Voice'))
RATE = 48000
DEFAULT = '自然女声'
SPEC = {'model': 'VoxCPM2', 'version': '2.0.3', 'cfg_value': 2.0, 'inference_timesteps': 10}
SAMPLE = '你好，我是你的配音搭档。今天，我们从一段特别的声音开始。'
THAI_VOICES = {
    '泰语自然女声', '泰语商业女声', '泰语活力女声',
    '泰语沉稳男声', '泰语工程机械解说男声',
}
TEXT_VERSION = 'thai-nfc-1'


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save(path, obj):
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode='w', encoding='utf-8', delete=False) as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)
    os.replace(f.name, path)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def adapter_status():
    try:
        info = verify()
        return dict(available=True, repo=info['repo'], revision=info['commit'],
                    bytes=ADAPTER_WEIGHTS.stat().st_size, sha256=info['lora_weights_sha256'], reason='')
    except (OSError, ValueError) as exc:
        return dict(available=False, reason=f'{exc}；请重新解压泰语扩展或运行 tools/install-siangtts.cmd')


def cache_fingerprint():
    if not MODEL.is_dir():
        raise FileNotFoundError(f'找不到 VoxCPM2 基础模型：{MODEL}')
    weight = MODEL / 'model.safetensors'
    config = MODEL / 'config.json'
    files = []
    for path in (weight, MODEL / 'audiovae.pth'):
        if not path.is_file():
            raise FileNotFoundError(f'缺少基础模型文件：{path.name}')
        st = path.stat()
        files.append((path.name, st.st_size, st.st_mtime_ns))
    return digest(json.dumps([
        SPEC['version'], files, digest(config.read_bytes()) if config.is_file() else '',
    ], ensure_ascii=False).encode())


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


def add_sample(name, label, audio, transcript='', description='', seed=42, builtin=False,
               replace=False, language='zh'):
    name, label = name.strip(), label.strip()
    if not name or not label:
        raise ValueError('音色名称和情绪标签不能为空')
    base = BUILTIN if builtin else USER/'voices'
    directory = base / digest(name.encode())[:16]
    if name in profiles():
        old,info = profile(name)
        if old != directory:
            raise ValueError('预置音色名称已占用，请换一个名称')
        if info.get('language', 'zh') != language:
            raise ValueError('同名音色的语言不同，请为新语言另取音色名称')
    else:
        info = dict(name=name, description=description, seed=seed, samples={}, language=language)
    if label in info['samples'] and not replace:
        raise ValueError('该标签已存在，请换一个标签或指定 --replace')
    filename = digest(label.encode()+audio.tobytes())[:20]+'.wav'
    wave(directory/filename,audio)
    info['samples'][label] = dict(file=filename, transcript=transcript.strip(), seconds=round(len(audio)/RATE,3))
    if description:
        info.update(description=description,seed=seed)
    info['language'] = language
    save(directory/'profile.json',info)
    return directory/filename


def resolve(name,label='',style='',language='zh'):
    folder, info = profile(name)
    profile_language = info.get('language', 'zh')
    if language == 'th' and profile_language != 'th':
        raise ValueError(f'「{name}」是 {profile_language} 音色，不能用作泰语参考音；请导入已获授权的泰语录音。')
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
        self.lora_configured = False
        self.lora_loaded = False
        self.loaded_lora_parameters = 0
        self.skipped_lora_parameters = 0
        self.model_load_seconds = 0.0
        self.last_model_load_seconds = 0.0
        self.last_model_load_peak_gib = 0.0
        self.last_inference_peak_gib = 0.0
        self.total_inference_seconds = 0.0

    def _release_model(self, torch):
        if self.model is not None:
            if self.lora_configured:
                self.model.set_lora_enabled(False)
            self.model = None
            self.lora_configured = False
            self.lora_loaded = False
            import gc
            gc.collect()
            torch.cuda.empty_cache()

    def _ensure_model(self, adapter, torch):
        self.last_model_load_seconds = 0.0
        want_lora = adapter == 'siang-th'
        if want_lora and not adapter_status()['available']:
            raise FileNotFoundError(
                '已明确选择 siang-th，但适配器不存在或校验失败。请运行 '
                'tools/install-siangtts.cmd；不会自动退回 VoxCPM2 原版。'
            )
        if self.model is not None and want_lora and not self.lora_configured:
            # Free the original instance before constructing LoRA modules.
            self._release_model(torch)
        if self.model is None:
            load_start = time.perf_counter()
            if not torch.cuda.is_available():
                raise RuntimeError('未检测到可用的 NVIDIA CUDA 显卡，请检查驱动')
            from voxcpm import VoxCPM
            torch.cuda.reset_peak_memory_stats()
            if want_lora:
                from voxcpm.model.voxcpm2 import LoRAConfig
                cfg = read(ADAPTER_CONFIG)['lora_config']
                self.model = VoxCPM.from_pretrained(
                    str(MODEL), load_denoiser=False, local_files_only=True,
                    optimize=False, device='cuda', lora_config=LoRAConfig(**cfg))
                loaded, skipped = self.model.load_lora(str(ADAPTER_WEIGHTS))
                if not loaded or skipped:
                    self._release_model(torch)
                    raise RuntimeError(
                        f'SiangTTS 权重与当前 VoxCPM2 API 不匹配：'
                        f'已加载 {len(loaded)} 项，跳过 {len(skipped)} 项。'
                    )
                self.lora_configured = True
                self.lora_loaded = True
                self.loaded_lora_parameters = len(loaded)
                self.skipped_lora_parameters = len(skipped)
            else:
                self.model = VoxCPM.from_pretrained(
                    str(MODEL), load_denoiser=False, local_files_only=True,
                    optimize=False, device='cuda')
            if self.model.tts_model.sample_rate != RATE:
                self._release_model(torch)
                raise RuntimeError('需要 48 kHz VoxCPM2 模型')
            self.model_load_seconds = time.perf_counter() - load_start
            self.last_model_load_seconds = self.model_load_seconds
            self.last_model_load_peak_gib = torch.cuda.max_memory_allocated() / 2**30
        if self.lora_configured:
            self.model.set_lora_enabled(want_lora)
        if want_lora and not self.lora_loaded:
            raise RuntimeError('siang-th 权重未成功加载；已中止本次合成。')

    def run(self, text, style='', seed=42, ref=None, transcript='', adapter='base'):
        import torch
        if adapter not in ('base', 'siang-th'):
            raise ValueError(f'不支持的适配器：{adapter}')
        self._ensure_model(adapter, torch)
        torch.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        style = re.sub(r'[()（）\r\n]', ' ', style).strip()
        opts = {'reference_wav_path':str(ref)} if ref else {}
        if ref and transcript:
            opts.update(prompt_wav_path=str(ref),prompt_text=transcript)
        # Do not feed a Chinese style description to the Thai model as spoken text.
        spoken_input = text if adapter == 'siang-th' or not style else f'({style}){text}'
        torch.cuda.reset_peak_memory_stats()
        infer_start = time.perf_counter()
        with torch.inference_mode():
            raw = self.model.generate(text=spoken_input,
                cfg_value=2.5 if adapter == 'siang-th' else SPEC['cfg_value'],
                inference_timesteps=SPEC['inference_timesteps'],
                normalize=False, denoise=False, **opts)
        self.total_inference_seconds += time.perf_counter() - infer_start
        self.last_inference_peak_gib = torch.cuda.max_memory_allocated() / 2**30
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
