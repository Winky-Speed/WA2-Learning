"""Work through an assigned batch without any game files or third-party packages."""
from collections import Counter
from pathlib import Path
import argparse, hashlib, json, sys
from check import ROOT, unique, validate, check_batch

def read(p):
    return p.read_text('utf-8-sig')

def records(path):
    return [json.loads(line,object_pairs_hook=unique) for line in read(path).splitlines()]

catalog=json.loads(read(ROOT/'catalog.json'))
batches=catalog['batches']

def result(key):
    return ROOT/'results'/f'review-{key}.jsonl'

def tasks(key):
    if key not in batches:
        raise ValueError('未知批号 '+key)
    n,digest=batches[key]
    text=read(ROOT/'queue'/(key+'.jsonl'))
    if hashlib.sha256(text.encode()).hexdigest()!=digest:
        raise ValueError('任务文件已改变 '+key)
    items={}
    for line in text.splitlines():
        t=json.loads(line,object_pairs_hook=unique)
        if t['count']<1 or '【'+t['target']+'】' not in t['context']:
            raise ValueError('定位或数量异常 '+key)
        items[t['id']]=(t,None)
    if len(items)!=n or n!=len(text.splitlines()):
        raise ValueError('任务丢失或编号重复 '+key)
    return items

def archive():
    ds={}
    for name,expected in [('DS500',500),('DS10000',10000)]:
        rows=records(ROOT/'deepseek'/(name+'.jsonl'))
        if len(rows)!=expected: raise ValueError(name+' 数量有误')
        for r in rows:
            if r['id'] in ds: raise ValueError('重复编号 '+r['id'])
            ds[r['id']]=r
    return ds

def summary(data):
    return dict(Counter(r['decision'] for r in data.values()))

def validate_result(key,items):
    checked=validate(items,read(result(key)),pilot=False)
    print(key,len(checked),summary(checked))
    return checked

def verify():
    prior=archive()
    flags=records(ROOT/'deepseek/flags.jsonl')
    highest={r['id'] for r in flags}
    if len(flags)!=len(highest) or not highest<=prior.keys():
        raise ValueError('优先复核表异常')
    seen=set()
    counts=Counter()
    for key,digest in json.loads(read(ROOT/'batches.json')).items():
        check_batch(key,digest,False)
        ts=records(ROOT/'tasks'/(key+'.jsonl'))
        items={t['id']:(t,None) for t in ts}
        validate(items,read(ROOT/'deepseek'/f'pilot-{key}.jsonl'))
        seen.update(items)
        counts['pilot']+=len(items)
    if {x.stem for x in (ROOT/'queue').glob('*.jsonl')}!=set(batches):
        raise ValueError('目录与清单不一致')
    for key in batches:
        items=tasks(key)
        if seen.intersection(items): raise ValueError('重复派发 '+key)
        seen.update(items)
        counts[key[0]]+=sum(t['count'] for t,_ in items.values())
        if key[0] in 'RVK':
            rows=[prior.pop(uid) for uid in items]
            validate(items,'\n'.join(json.dumps(r) for r in rows),pilot=False)
            for r in rows:
                lane='R' if r['id'] in highest else {'change':'V','keep':'K'}[r['decision']]
                if lane!=key[0]: raise ValueError('任务分组错误 '+key)
        if result(key).exists(): validate_result(key,items)
    counts['protected']=catalog['counts']['protected']
    counts['all']=sum(counts.values())
    if prior or dict(counts)!=catalog['counts']:
        raise ValueError('覆盖范围有差异')
    for path in (ROOT/'results').glob('review-*.jsonl'):
        if path.stem[7:] not in {*batches,'A','B'}:raise ValueError('未知结果文件 '+path.name)
    print('OK',len(batches),'batches',len(seen)-counts['pilot'],'tasks',counts)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['status','init','check','compare','verify'])
    p.add_argument('batch',nargs='?')
    a=p.parse_args()
    key=a.batch
    if a.action=='verify': return verify()
    if a.action=='status':
        for lane in 'RVCLK':
            keys=[k for k in batches if k.startswith(lane)]
            done=[k for k in keys if result(k).exists()]
            for k in done:validate(tasks(k),read(result(k)),pilot=False,allow_pending=True)
            print(lane,'已创建结果文件',len(done),'/',len(keys),'下一份未创建',next((k for k in keys if k not in done),'无'))
        return
    if not key:p.error('需要提供批次编号，如 R001')
    items=tasks(key)
    if a.action=='init':
        with result(key).open('x',encoding='utf8',newline='\n') as f:
            for uid,(t,_) in items.items():
                row=dict(id=uid,old=t['old'],decision='pending',new='',reason='')
                f.write(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n')
        print(key,len(items),result(key))
        return
    current=validate_result(key,items)
    if a.action=='compare':
        if key[0] not in 'RVK':raise ValueError('该批没有 DeepSeek 对照结果')
        ds=archive()
        for uid,r in current.items():
            old=ds[uid]
            if (r['decision'],r['new'])!=(old['decision'],old['new']) or r['decision']=='unsure':
                print(uid,r['context'],old['decision'],old['new'],'->',r['decision'],r['new'])

if __name__=='__main__':
    try: main()
    except (OSError,ValueError,KeyError,TypeError) as e:sys.exit(str(e))
