"""Time-aware narration, with a local dry take cache."""
import json
import re
import math
from collections import Counter
from pathlib import Path
import numpy as np
import soundfile as sf
from synth import (RATE,SPEC,Engine,resolve,save,read,digest,wave,
                   default_voice,profiles,THAI_VOICES,cache_fingerprint,adapter_status,TEXT_VERSION)
from thai_text import (normalize_text,suggested_spoken,reject_oversized_unsegmented,
                       processing_fingerprint,contains_thai)

VOICE_CONTINUITY_VERSION = 'speaker-anchor-1'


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
            if n > 120 and not contains_thai(bit):
                pos = max(bit.rfind(c,0,120) for c in ' ，,、：')
                n = pos+1 if pos>45 else 120
            lines.append({'text':bit[:n].strip()})
            bit = bit[n:].strip()
    return {'lines':lines}


def frames(value):
    if not math.isfinite(value) or value < 0:
        raise ValueError('时间必须为非负秒数')
    return round(value*RATE)


def prepare(spec,voice,style,adapter_override=None):
    lines = spec['lines']
    if not lines:
        raise ValueError('没有可朗读的台词')
    last = 0
    prepared = []
    for i,line in enumerate(lines,1):
        text = normalize_text(line.get('text'))
        language_hint = line.get('language') or spec.get('language')
        thai_text = contains_thai(text) or contains_thai(line.get('spoken',''))
        if adapter_override is not None:
            adapter = adapter_override
        elif line.get('adapter') is not None:
            adapter = line['adapter']
        elif spec.get('adapter') is not None:
            adapter = spec['adapter']
        else:
            adapter = 'siang-th' if (
                language_hint == 'th' or
                (language_hint in (None, 'auto') and thai_text)
            ) else 'base'
        if adapter not in ('base','siang-th'):
            raise ValueError(f'第 {i} 句 adapter 无效：{adapter}')
        language = language_hint or ('th' if adapter == 'siang-th' or thai_text else 'auto')
        if language == 'auto' and thai_text:
            language = 'th'
        if adapter == 'siang-th' and language != 'th':
            raise ValueError(f'第 {i} 句使用 siang-th 时 language 必须是 th')
        adapter_info = adapter_status() if adapter == 'siang-th' else None
        if adapter_info and not adapter_info['available']:
            raise FileNotFoundError(
                '需要使用 siang-th，但适配器不存在或校验失败。请运行 '
                'tools/install-siangtts.cmd；不会自动退回 VoxCPM2 原版。'
            )
        spoken = (normalize_text(line['spoken']) if 'spoken' in line else
                  suggested_spoken(text) if adapter == 'siang-th' else text)
        if not text.strip() or not spoken.strip():
            raise ValueError(f'第 {i} 句缺少文本')
        if adapter == 'siang-th':
            reject_oversized_unsegmented(spoken,i)
        start = end = None
        if 'start' in line or 'end' in line:
            start,end = frames(line['start']),frames(line['end'])
            if end<=start or start<last:
                raise ValueError(f'第 {i} 句时间无效或镜头重叠')
            last=end
        name = line.get('voice') or voice or spec.get('voice')
        zero_shot = line.get('zero_shot', spec.get('zero_shot', False))
        if not isinstance(zero_shot, bool):
            raise ValueError(f'第 {i} 句 zero_shot 必须是 true 或 false')
        if zero_shot and not line.get('voice') and not voice:
            name = None
        feel = line.get('style',style or spec.get('style',''))
        voice_note = ''
        if language == 'th':
            placeholder = name in THAI_VOICES and name not in profiles()
            if adapter == 'base' and placeholder:
                raise ValueError('当前泰语角色音色仅记录为待授权录音的意图；请先导入泰语参考录音。')
            if name is None:
                label,ref,transcript,seed = '',None,'',42
            elif adapter == 'siang-th' and placeholder:
                label,ref,transcript,seed = '',None,'',42
                voice_note = '此名称仅为待录制的音色意图；未提供授权参考录音，模型不保证性别或音色。'
            else:
                label,ref,transcript,seed = resolve(name,line.get('sample',''),feel,language='th')
        else:
            if name is None and zero_shot:
                label,ref,transcript,seed = '',None,'',42
            else:
                name = name or default_voice()
                label,ref,transcript,seed = resolve(name,line.get('sample',''),feel)
        seed = int(line.get('seed',spec.get('seed',seed)))
        pause = frames(line.get('pause',.28))
        record = dict(text=text,spoken=spoken,style=feel,voice=name,sample=label,seed=seed,
                      pause=pause/RATE,adapter=adapter,language=language,zero_shot=ref is None)
        if voice_note:
            record['voice_note'] = voice_note
        if start is not None:
            record.update(start=start/RATE,end=end/RATE)
        adapter_sha = adapter_info.get('sha256','') if adapter_info else ''
        ref_sha = digest(ref.read_bytes()) if ref else ''
        key = digest(json.dumps([
            VOICE_CONTINUITY_VERSION,cache_fingerprint(),adapter,adapter_sha,language,TEXT_VERSION,
            processing_fingerprint() if adapter == 'siang-th' else '',spoken,
            name,label,feel if adapter == 'base' else '',seed,ref_sha,transcript,ref is None,
            SPEC['cfg_value'] if adapter == 'base' else 2.5,SPEC['inference_timesteps'],
        ],ensure_ascii=False).encode())
        prepared.append((record,start,end,ref,transcript,key))
    if 'duration' in spec and frames(spec['duration']) < last:
        raise ValueError('时间轴总长度短于指定镜头')
    return prepared


def fit(x, available):
    too_long = available is not None and len(x) > available
    return x,1.,too_long


def render(spec,out,voice=None,style='',fresh=False,engine=None,adapter_override=None):
    planned=prepare(spec,voice,style,adapter_override)
    cache=out/'.ty-cache'
    clips=out/'分句音频'
    cache.mkdir(parents=True,exist_ok=True)
    clips.mkdir(exist_ok=True)
    engine=engine or Engine()
    rows,issues,captions,takes,script=[],[],[],[],[]
    cursor = hits = 0
    no_reference_counts = Counter(
        line['voice'] or '__single_narrator__'
        for line,_,_,ref,_,_ in planned if ref is None
    )
    speaker_anchors = {}
    anchor_rows = []
    for i,(line,a,b,ref,transcript,key) in enumerate(planned,1):
        speaker = line['voice'] or '__single_narrator__'
        shared_anchor = ref is None and no_reference_counts[speaker] > 1
        anchor_line = None
        effective_ref, effective_transcript = ref, transcript
        if shared_anchor and speaker in speaker_anchors:
            anchor = speaker_anchors[speaker]
            effective_ref, effective_transcript = anchor['path'], anchor['transcript']
            anchor_line = anchor['line']
            key = digest(json.dumps([
                key,VOICE_CONTINUITY_VERSION,'shared-anchor',anchor['key'],
                anchor['sha256'],effective_transcript,
            ],ensure_ascii=False).encode())
        elif shared_anchor:
            key = digest(json.dumps([
                key,VOICE_CONTINUITY_VERSION,'anchor-source',speaker,
            ],ensure_ascii=False).encode())

        raw=cache/(key+'.wav')
        hit=False
        if not fresh and raw.exists():
            try:
                x,sr = sf.read(raw,dtype='float32')
                hit=sr==RATE and x.ndim==1 and len(x)>0 and bool(np.isfinite(x).all())
            except RuntimeError:
                pass
        if not hit:
            x=engine.run(line['spoken'],line['style'],line['seed'],
                         effective_ref,effective_transcript,line['adapter'])
            wave(raw,x)
            x,_=sf.read(raw,dtype='float32')
        else:
            hits+=1
        if shared_anchor and speaker not in speaker_anchors:
            anchor_sha=digest(raw.read_bytes())
            speaker_anchors[speaker]=dict(
                path=raw,transcript=line['spoken'],key=key,sha256=anchor_sha,line=i,
            )
            anchor_rows.append(dict(
                line=i,speaker=line['voice'] or '默认旁白',
                file=str(raw.relative_to(out)),sha256=anchor_sha,
                seed=line['seed'],
            ))
        start = max(cursor,a or 0)
        y,speed,too_long=fit(x,None if b is None else b-a)
        end=start+len(y)
        if too_long or (a is not None and start>a):
            issues.append(dict(line=i,reason='超过可用时长' if too_long else '前句延后',
                               delay=round((start-a)/RATE,4),overflow=round(max(0,end-b)/RATE,4)))
        path=clips/f'{i:03}.wav'
        row=dict(index=i,cache=key,hit=hit,adapter=line['adapter'],start=start/RATE,end=end/RATE,
                 raw_seconds=len(x)/RATE,speed=round(speed,6),file=str(path.relative_to(out)))
        if shared_anchor:
            row['reference_mode']='shared_anchor'
            row['anchor_line']=anchor_line or i
        elif ref:
            row['reference_mode']='provided'
        else:
            row['reference_mode']='none'
        old=cache/f'line-{i}.json'
        if not (hit and path.exists() and old.exists() and read(old)==[key,len(y),speed,digest(path.read_bytes())]):
            wave(path,y)
            save(old,[key,len(y),speed,digest(path.read_bytes())])
        rows.append(row)
        director_line = dict(line)
        source_line = spec['lines'][i-1]
        for inherited_field in ('seed', 'zero_shot'):
            if inherited_field not in source_line:
                director_line.pop(inherited_field, None)
        script.append(director_line)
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
    subtitle_name = '字幕.srt' if any(row[0]['language'] == 'th' for row in planned) else '中文字幕.srt'
    (out/subtitle_name).write_text('\n'.join(captions),encoding='utf-8-sig')
    save(out/'配音导演稿.json',dict(spec,engine=SPEC,lines=script))
    notes = [dict(line=i,voice=entry['voice_note']) for i,entry in enumerate(script,1)
             if entry.get('voice_note')]
    timing = dict(track=master,seconds=n/RATE,conflicts=issues,lines=rows,notes=notes,
                  voice_anchors=anchor_rows)
    save(report,timing)
    return dict(status='needs_timing' if issues else 'ready',track=str(out/master),
                seconds=n/RATE,lines=len(rows),cached=hits,conflicts=issues,report=str(report))
