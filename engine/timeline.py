"""Time-aware narration, with a local dry take cache."""
import json
import re
import math
from pathlib import Path
import numpy as np
import soundfile as sf
from synth import RATE,SPEC,Engine,resolve,save,read,digest,ff,wave,default_voice


def stamp(frames):
    seconds,ms = divmod(round(frames*1000/RATE),1000)
    minutes,s = divmod(seconds,60)
    h,m = divmod(minutes,60)
    return f'{h:02}:{m:02}:{s:02},{ms:03}'


def parse_time(raw):
    h,m,s = raw.replace(',','.').split(':')
    return int(h)*3600+int(m)*60+float(s)


def load_script(path=None,text=None):
    if path:
        text = path.read_text(encoding='utf-8-sig')
        if path.suffix.lower() == '.json':
            obj = json.loads(text)
            return {'lines':obj} if isinstance(obj,list) else obj
        if path.suffix.lower() == '.srt':
            lines = []
            for block in re.split(r'\n\s*\n',text.strip()):
                parts = block.strip().splitlines()
                if parts[0].isdigit():
                    parts.pop(0)
                a,b = parts[0].split('-->')
                lines.append(dict(start=parse_time(a),end=parse_time(b),text=' '.join(parts[1:])))
            return {'lines':lines}
    bits = re.split(r'(?<=[。！？!?；;])|(?<=\.)\s+|\n+',text)
    lines = []
    for bit in bits:
        bit = bit.strip()
        while bit:
            n = len(bit)
            if n > 120:
                pos = max(bit.rfind(c,0,120) for c in ' ，,、：')
                n = pos+1 if pos>45 else 120
            lines.append({'text':bit[:n].strip()})
            bit = bit[n:].strip()
    return {'lines':lines}


def frames(value):
    if not math.isfinite(value) or value < 0:
        raise ValueError('时间必须为非负秒数')
    return round(value*RATE)


def prepare(spec,voice,style):
    lines = spec['lines']
    if not lines:
        raise ValueError('没有可朗读的台词')
    last = 0
    prepared = []
    for i,line in enumerate(lines,1):
        text = line['text'].strip()
        spoken = line.get('spoken',text).strip()
        if not text or not spoken:
            raise ValueError(f'第 {i} 句缺少文本')
        start = end = None
        if 'start' in line or 'end' in line:
            start,end = frames(line['start']),frames(line['end'])
            if end<=start or start<last:
                raise ValueError(f'第 {i} 句时间无效或镜头重叠')
            last=end
        name = line.get('voice') or voice or spec.get('voice') or default_voice()
        feel = line.get('style',style or spec.get('style',''))
        label,ref,transcript,seed = resolve(name,line.get('sample',''),feel)
        seed = int(line.get('seed',seed))
        pause = frames(line.get('pause',.28))
        record = dict(text=text,spoken=spoken,style=feel,voice=name,sample=label,seed=seed,pause=pause/RATE)
        if start is not None:
            record.update(start=start/RATE,end=end/RATE)
        key = digest(json.dumps([SPEC,spoken,feel,seed,digest(ref.read_bytes()),transcript,2],ensure_ascii=False).encode())
        prepared.append((record,start,end,ref,transcript,key))
    if 'duration' in spec and frames(spec['duration']) < last:
        raise ValueError('时间轴总长度短于指定镜头')
    return prepared


def fit(x, available):
    if not available or len(x)<=available:
        return x,1.,False
    ratio = len(x)/available
    speed = min(1.1,ratio*1.004)
    y = ff('-f','f32le','-ar',str(RATE),'-ac','1','-i','pipe:0','-af',f'atempo={speed:.7f}',data=x.astype('<f4').tobytes())
    if len(y)>available and speed<1.1:
        speed = min(1.1,speed*len(y)/available*1.005)
        y = ff('-f','f32le','-ar',str(RATE),'-ac','1','-i','pipe:0','-af',f'atempo={speed:.7f}',data=x.astype('<f4').tobytes())
    if ratio>1.1 or len(y)>available:
        return x,1.,True
    return np.clip(y,-.99,.99),speed,False


def render(spec,out,voice=None,style='',fresh=False,engine=None):
    planned=prepare(spec,voice,style)
    cache=out/'.ty-cache'
    clips=out/'分句音频'
    cache.mkdir(parents=True,exist_ok=True)
    clips.mkdir(exist_ok=True)
    engine=engine or Engine()
    rows,issues,captions,takes,script=[],[],[],[],[]
    cursor = hits = 0
    for i,(line,a,b,ref,transcript,key) in enumerate(planned,1):
        raw=cache/(key+'.wav')
        hit=False
        if not fresh and raw.exists():
            try:
                x,sr = sf.read(raw,dtype='float32')
                hit=sr==RATE and x.ndim==1 and len(x)>0 and bool(np.isfinite(x).all())
            except RuntimeError:
                pass
        if not hit:
            x=engine.run(line['spoken'],line['style'],line['seed'],ref,transcript)
            wave(raw,x)
            x,_=sf.read(raw,dtype='float32')
        else:
            hits+=1
        start = max(cursor,a or 0)
        y,speed,too_long=fit(x,None if b is None else b-a)
        end=start+len(y)
        if too_long or (a is not None and start>a):
            issues.append(dict(line=i,reason='超过可用时长' if too_long else '前句延后',
                               delay=round((start-a)/RATE,4),overflow=round(max(0,end-b)/RATE,4)))
        path=clips/f'{i:03}.wav'
        row=dict(index=i,cache=key,hit=hit,start=start/RATE,end=end/RATE,
                 raw_seconds=len(x)/RATE,speed=round(speed,6),file=str(path.relative_to(out)))
        old=cache/f'line-{i}.json'
        if not (hit and path.exists() and old.exists() and read(old)==[key,len(y),speed,digest(path.read_bytes())]):
            wave(path,y)
            save(old,[key,len(y),speed,digest(path.read_bytes())])
        rows.append(row)
        script.append(line)
        takes.append((start,y))
        captions.append(f"{i}\n{stamp(start)} --> {stamp(end)}\n{line['text']}\n")
        cursor=end+(frames(line['pause']) if a is None and i<len(planned) else 0)
    length=frames(spec.get('duration',0))
    if length and cursor>length and not issues:
        issues.append(dict(line=len(rows),reason='超过总时长',overflow=(cursor-length)/RATE))
    n=max(cursor,length,max((i[2] or 0 for i in planned)))
    master='完整试听_待调整.wav' if issues else '完整人声.wav'
    track=np.zeros(n,dtype=np.float32)
    for pos,y in takes:
        track[pos:pos+len(y)] = y
    wave(out/master,track)
    report=out/'时间对齐报告.json'
    if report.exists():
        previous=read(report)
        prev=previous.get('track')
        if prev in ('完整人声.wav','完整试听_待调整.wav') and prev!=master:
            (out/prev).unlink(missing_ok=True)
        for k in range(len(rows)+1,len(previous.get('lines',[]))+1):
            (clips/f'{k:03}.wav').unlink(missing_ok=True)
    (out/'中文字幕.srt').write_text('\n'.join(captions),encoding='utf-8-sig')
    save(out/'配音导演稿.json',dict(spec,engine=SPEC,lines=script))
    save(report,dict(track=master,seconds=n/RATE,conflicts=issues,lines=rows))
    return dict(status='needs_timing' if issues else 'ready',track=str(out/master),
                seconds=n/RATE,lines=len(rows),cached=hits,conflicts=issues,report=str(report))

