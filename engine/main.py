import sys
import os
from pathlib import Path
import argparse
import json
import traceback
import contextlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
for stream in (sys.stdout,sys.stderr):
    stream.reconfigure(encoding='utf-8',errors='replace')
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',
                  HF_HOME=str(Path(os.getenv('LOCALAPPDATA'))/'TY-Voice'/'hf'))
from synth import (MODEL, FFMPEG,
                   USER, RATE, SAMPLE, Engine, profiles, profile, resolve,
                   add_sample, default_voice, ff, trim, save,
                   adapter_status, THAI_VOICES)
from timeline import load_script,render
from thai_text import contains_thai


def parser():
    p=argparse.ArgumentParser(prog='ty-tts',description='TY Voice · Windows 离线配音')
    sub=p.add_subparsers(dest='mode',required=True)
    sub.add_parser('doctor').add_argument('--require-thai', action='store_true')
    voices=sub.add_parser('voices')
    voices.add_argument('--default')
    voices.add_argument('--language',choices=('zh','th','all'),default='all')
    for mode in ('import','design'):
        s=sub.add_parser(mode)
        s.add_argument('--name',required=True)
        s.add_argument('--sample',default='自然')
        s.add_argument('--replace',action='store_true')
        s.add_argument('--default',action='store_true')
        s.add_argument('--seed',type=int,default=42)
        s.add_argument('--language',choices=('zh','th'),default='zh')
        if mode=='import':
            s.add_argument('--audio',type=Path,required=True)
            s.add_argument('--transcript',default='')
            s.add_argument('--start',type=float,default=0.)
            s.add_argument('--seconds',type=float,default=0.)
        else:
            s.add_argument('--description',required=True)
            s.add_argument('--text',default=SAMPLE)
    for mode in ('preview','speak','render'):
        s=sub.add_parser(mode)
        s.add_argument('--voice')
        s.add_argument('--style',default='')
        s.add_argument('--out',type=Path,default=Path('TY配音'))
        s.add_argument('--fresh',action='store_true')
        s.add_argument('--adapter',choices=('base','siang-th'))
        if mode=='render':
            s.add_argument('--input',type=Path,required=True)
        else:
            s.add_argument('--text',required=mode=='speak',default=SAMPLE)
            s.add_argument('--language',choices=('zh','en','th','auto'))
            s.add_argument('--sample',default='')
            s.add_argument('--seed',type=int)
    return p


def run(args):
    if args.mode=='doctor':
        import torch,torchaudio,voxcpm,subprocess
        from importlib.metadata import version
        import soundfile
        for name in ['model.safetensors','audiovae.pth','tokenizer.json','config.json']:
            if not (MODEL/name).is_file():
                raise RuntimeError(f'缺少模型文件 {name}')
        subprocess.run([FFMPEG,'-version'],check=True,capture_output=True)
        if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
            raise RuntimeError('需要支持 BF16 的 NVIDIA GPU 和兼容驱动')
        for v in profiles():
            soundfile.info(resolve(v)[1])
        adapter=adapter_status()
        if args.require_thai and not adapter['available']:
            raise RuntimeError(adapter['reason'])
        return dict(python=sys.executable,gpu=torch.cuda.get_device_name(),torch=torch.__version__,
                    cuda=torch.version.cuda,voxcpm=version('voxcpm'),voices=list(profiles()),
                    free_gpu_gib=round(torch.cuda.mem_get_info()[0]/2**30,2),
                    total_gpu_gib=round(torch.cuda.get_device_properties(0).total_memory/2**30,2),
                    base_model=str(MODEL),adapter=adapter)
    if args.mode=='voices':
        if args.default:
            profile(args.default)
            save(USER/'settings.json',{'default':args.default})
        available_profiles = profiles()
        visible = {n:v for n,v in available_profiles.items()
                   if args.language == 'all' or v[1].get('language','zh') == args.language}
        return dict(default=default_voice(),library=str(USER/'voices'),
                    voices=[dict(name=n,description=v['description'],samples=list(v['samples']),
                        language=v.get('language','zh'),audio=str(resolve(n)[1]))
                        for n,(_,v) in visible.items()],
                    thai_voice_slots=[dict(name=n,status='待授权泰语参考录音')
                                      for n in sorted(THAI_VOICES - available_profiles.keys())]
                    if args.language in ('th','all') else [])
    if args.mode in ('import','design'):
        name=args.name.strip()
        if args.mode=='import':
            if args.start<0 or args.seconds<0 or args.seconds>30:
                raise ValueError('起点不能为负，参考片段最多 30 秒')
            x=trim(ff('-ss',str(args.start),'-i',str(args.audio.resolve()),'-t',str(args.seconds or 31),'-vn'))
            if not RATE<=len(x)<=30*RATE:
                raise ValueError('请选择 1–30 秒的单人干声，可用 --start 和 --seconds 指定片段')
            transcript,description=args.transcript,''
        else:
            transcript,description=args.text,args.description
            if args.language == 'th' and not contains_thai(transcript):
                raise ValueError('泰语音色需要用 --text 指定泰语样句')
            if contains_thai(transcript):
                args.language='th'
            x=Engine().run(transcript,description,args.seed,
                           adapter='siang-th' if args.language == 'th' else 'base')
        path=add_sample(name,args.sample,x,transcript,description,args.seed,
                        replace=args.replace,language=args.language)
        if args.default:
            save(USER/'settings.json',{'default':name})
        return dict(voice=name,sample=args.sample,audio=str(path),seconds=len(x)/RATE,default=default_voice())
    out=args.out.resolve()
    if args.mode=='render':
        return render(load_script(path=args.input),out,args.voice,args.style,args.fresh,
                      adapter_override=args.adapter)
    spec=load_script(text=args.text)
    if args.language:
        spec['language']=args.language
    if args.adapter:
        spec['adapter']=args.adapter
        if args.adapter=='siang-th':
            spec['language']='th'
    for line in spec['lines']:
        if args.seed is not None:
            line['seed']=args.seed
        line['sample']=args.sample
    if args.mode=='speak' or args.voice:
        return render(spec,out,args.voice,args.style,args.fresh)
    if spec.get('language')=='th' or any(
        contains_thai(line.get('text')) or contains_thai(line.get('spoken',''))
        for line in spec['lines']
    ):
        return render(spec,out/'SiangTTS-泰语',None,args.style,args.fresh)
    engine=Engine()
    if spec.get('adapter')=='siang-th':
        raise ValueError('siang-th 单条试听请指定 --voice 或使用 speak。')
    return dict(previews=[render(spec,out/n,n,args.style,args.fresh,engine) for n in ('自然女声','沉稳男声','活力解说')])


if __name__=='__main__':
    args=parser().parse_args()
    try:
        with contextlib.redirect_stdout(sys.stderr):
            result=run(args)
        print(json.dumps(dict(ok=True,**result),ensure_ascii=False))
    except Exception as e:
        traceback.print_exc(file=sys.stderr)
        print(json.dumps(dict(ok=False,error=f'{type(e).__name__}: {e}'),ensure_ascii=False))
        sys.exit(1)
