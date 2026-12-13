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
from synth import (MODEL, ROOT, FFMPEG, USER, RATE, SAMPLE, Engine, profiles, profile, resolve,
                   add_sample, default_voice, ff, trim, save, read, wave, presets)
from timeline import load_script,render


def parser():
    p=argparse.ArgumentParser(prog='ty-tts',description='TY Voice · Windows 离线配音')
    sub=p.add_subparsers(dest='mode',required=True)
    sub.add_parser('doctor')
    sub.add_parser('voices').add_argument('--default')
    for mode in ('import','design'):
        s=sub.add_parser(mode)
        s.add_argument('--name',required=True)
        s.add_argument('--sample',default='自然')
        s.add_argument('--replace',action='store_true')
        s.add_argument('--default',action='store_true')
        s.add_argument('--seed',type=int,default=42)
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
        if mode=='render':
            s.add_argument('--input',type=Path,required=True)
        else:
            s.add_argument('--text',required=mode=='speak',default=SAMPLE)
            s.add_argument('--sample',default='')
            s.add_argument('--seed',type=int)
    return p


def run(args):
    if args.mode=='doctor':
        import torch,torchaudio,voxcpm,subprocess
        from importlib.metadata import version
        import soundfile
        from synth import BUILTIN
        for name in ['model.safetensors','audiovae.pth','tokenizer.json','config.json']:
            if not (MODEL/name).is_file():
                raise RuntimeError(f'缺少模型文件 {name}')
        subprocess.run([FFMPEG,'-version'],check=True,capture_output=True)
        if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
            raise RuntimeError('需要支持 BF16 的 NVIDIA GPU 和兼容驱动')
        for v in profiles():
            soundfile.info(resolve(v)[1])
        return dict(python=sys.executable,gpu=torch.cuda.get_device_name(),torch=torch.__version__,
                    cuda=torch.version.cuda,voxcpm=version('voxcpm'),voices=list(profiles()),
                    free_gpu_gib=round(torch.cuda.mem_get_info()[0]/2**30,2),model=str(MODEL))
    if args.mode=='voices':
        if args.default:
            profile(args.default)
            save(USER/'settings.json',{'default':args.default})
        return dict(default=default_voice(),library=str(USER/'voices'),
                    voices=[dict(name=n,description=v['description'],samples=list(v['samples']),
                        audio=str(resolve(n)[1])) for n,(_,v) in profiles().items()])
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
            x=Engine().run(transcript,description,args.seed)
        path=add_sample(name,args.sample,x,transcript,description,args.seed,replace=args.replace)
        if args.default:
            save(USER/'settings.json',{'default':name})
        return dict(voice=name,sample=args.sample,audio=str(path),seconds=len(x)/RATE,default=default_voice())
    out=args.out.resolve()
    if args.mode=='render':
        return render(load_script(path=args.input),out,args.voice,args.style,args.fresh)
    spec=load_script(text=args.text)
    for line in spec['lines']:
        if args.seed is not None:
            line['seed']=args.seed
        line['sample']=args.sample
    if args.mode=='speak' or args.voice:
        return render(spec,out,args.voice,args.style,args.fresh)
    engine=Engine()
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
