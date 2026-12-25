"""Build a compact, private review queue from local stage 1 files. Never export scripts."""
from pathlib import Path
import collections, gzip, hashlib, json, re, sys
ROOT=Path(__file__).resolve().parents[1]
PF=ROOT/'proofreading'
def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()
def lines(f):
    return [json.loads(s) for s in f.read_text('utf-8-sig').splitlines()]
def fmt(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':'))
def clean(v):
    return v.replace(r'\n','').replace(r'\k','').strip()
def main(work):
    sys.path.insert(0,str(ROOT/'src/subtitles'))
    from phase1 import mark,plain,protected_ranges
    raw=json.loads((work/'raw.json').read_text('utf8'))
    data=gzip.decompress((work/'stage1.gz').read_bytes())
    sig=hashlib.sha256(data).hexdigest()
    source=data.decode().splitlines()
    variants=collections.defaultdict(set)
    for row in source:
        for m in mark.finditer(row.split('\t')[-1]):
            variants[m[1]].add(m[3])
    prior={}
    flags={r['id'] for r in lines(PF/'round1/archive/flags.jsonl')}
    for k in ['A','B','DS500','DS10000']:
        path=PF/(f'round1/results/review-{k}.jsonl' if len(k)==1 else f'round1/archive/{k}.jsonl')
        for r in lines(path):
            key=r['id'].split('-')[-1]
            assert key not in prior
            prior[key]=r
    assert len(prior)==10548 and flags<={r['id'] for r in prior.values()}
    risk=set('風 空 辛 方 中 間 前 後 上 下 明日 今日 何時 人気 一言 十分 行 言 開 家 生 私 君 他 何 物 通 様 身体 手 音 事 金 目 気 止 入 降 弾 温 表 大 口 分 時 年 日 月 本 杯 人'.split())
    number=re.compile('[０-９一二三四五六七八九十百千万]')
    groups={}
    tasks=collections.defaultdict(list)
    known=set()
    counts=collections.Counter()
    (ROOT/'.local').mkdir(exist_ok=True)
    indexfile=ROOT/'.local/coverage.tsv'
    prev=''
    with indexfile.open('w',encoding='utf8',newline='\n') as index:
        index.write('task\tchapter\tseq\ttag_index\tannotation\n')
        for line,(ch,seq,mode,_,src) in zip(source,raw,strict=True):
            s,i,_,v=line.split('\t')
            assert (s,int(i))==(ch,seq)
            if not mode:src=prev+src
            prev=src
            text=plain(v)
            protected=protected_ranges(src,text)
            off=0
            for j,m in enumerate(mark.finditer(v)):
                w,y=m[1],m[3]
                start=m.start()-off
                off+=len(m[0])-len(w)
                end=start+len(w)
                assert text[start:end]==w
                counts['all']+=1
                key=digest(f'{sig[:12]}-{s}-{i}-{j}')[:12]
                if any(start<b and end>a for a,b in protected):
                    assert key not in prior
                    counts['protected']+=1
                    uid='protected'
                else:
                    left,right=clean(text[:start]),clean(text[end:])
                    if key in prior:
                        r=prior.pop(key)
                        assert r['old']==y
                        uid=r['id']
                        if uid.startswith(('A-','B-')):lane='pilot'
                        elif uid in flags:lane='R'
                        elif r['decision']=='change':lane='V'
                        else:
                            assert r['decision']=='keep'
                            lane='K'
                        counts[lane]+=1
                        if lane!='pilot':
                            n=13 if lane=='R' else 9
                            tasks[lane].append(dict(id=uid,target=w,old=y,context=left[-n:]+'【'+w+'】'+right[:n],count=1))
                    else:
                        # Group by a short collocation for ambiguous words and by reading for the lexicon.
                        if len(variants[w])>1 or w in risk or number.search(w) or (w in '週回冊本分人日月階通度歳杯匹泊曲' and number.search(left[-2:])):
                            lane='C'
                            group=(lane,w,y,left[-2:],right[:2])
                            n=5
                        else:
                            lane='L'
                            group=(lane,w,y)
                            n=4
                        counts[lane]+=1
                        if group not in groups:
                            uid=lane+'-'+digest(fmt(group))[:16]
                            assert uid not in known
                            known.add(uid)
                            entry=dict(id=uid,target=w,old=y,context=left[-n:]+'【'+w+'】'+right[:n],count=0)
                            groups[group]=entry
                            tasks[lane].append(entry)
                        entry=groups[group]
                        uid=entry['id']
                        entry['count']+=1
                index.write(f'{uid}\t{s}\t{i}\t{j}\t{m[0]}\n')
    assert not prior and counts['all']==sum(counts.values())-counts['all']
    dest=PF/'queue'
    dest.mkdir(exist_ok=True)
    meta={'baseline':sig,'counts':counts,'batches':{}}
    for lane in 'RVCLK':
        rows=tasks[lane]
        assert counts[lane]==sum(r['count'] for r in rows)
        print(lane,len(rows),counts[lane])
        rows.sort(key=lambda r:(-r['count'],digest(r['id'])))
        for start in range(0,len(rows),100):
            chunk=rows[start:start+100]
            batch=f'{lane}{start//100+1:03d}'
            content=''.join(fmt(t)+'\n' for t in chunk)
            meta['batches'][batch]=[len(chunk),digest(content)]
            file=dest/(batch+'.jsonl')
            if file.exists():
                if file.read_text('utf8')!=content:raise ValueError('Batch differs from baseline: '+batch)
            else:file.write_text(content,encoding='utf8',newline='\n')
    f=PF/'catalog.json'
    txt=json.dumps(meta,indent=2,ensure_ascii=False)+'\n'
    if f.exists():
        if json.loads(f.read_text('utf8'))!=meta:raise ValueError('Catalog differs from baseline')
    else:f.write_text(txt,encoding='utf8',newline='\n')
    print(counts,len(meta['batches']))
if __name__=='__main__':
    if not __debug__:sys.exit('Do not use -O')
    main(ROOT/'.local/refined/work')
