"""WA2 dictionary adjudication. Python 3.9+, standard library only."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
SIZES = dict(zip(('01','02','03','04','05','06','07','08'),(369,1000,1000,1000,654,928,1000,547)))
ZONES = list('1234')

def require(ok,msg):
    if not ok:
        raise ValueError(msg)

def dump(row):
    return (json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n').encode()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def atomic(p,body):
    p.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
        tmp=Path(f.name)
    try:
        tmp.write_bytes(body)
        os.replace(tmp,p)
    finally:
        tmp.unlink(missing_ok=True)

def clip(s,n,tail=False):
    if len(s)<=n:
        return s
    return '…'+s[-n:] if tail else s[:n]+'…'

def describe(t,i,full=False):
    def neighbors(k):
        return ' / '.join(v if full else clip(v,65,k=='prev') for v in t[k]) or '∅'
    def old(j):
        if 'phrase' in j:
            return '归并 '+j['phrase']
        if 'meaning' in j:
            return ('自拟 ' if j['decision'].startswith('+') else '选义 ')+j['meaning']
        return j['decision']
    marks=['原注保留 '+r[2]+'→'+r[3] for r in t['original']]
    if t['masked']:
        marks.append('伏字勿补')
    rows=[f"{i} {t['position']} "+' '.join(marks),'前 '+neighbors('prev'),'日 '+t['text'],'后 '+neighbors('after'),'中 '+t['cn']]
    for v in t['sources']:
        options=' / '.join(v['options'])
        rows.append(v['word']+' '+','.join(v['reading'])+'　候选 '+((options if full else clip(options,110)) or '无'))
        for d in v.get('dictionary',[]):
            vals=' / '.join(d['zh'])
            rows.append('词典 '+d['label']+' '+(vals if full else clip(vals,100)))
        for k in ('1','2'):
            reason=v['reason'+k]
            rows.append(k+' '+old(v['judgment'+k])+' · '+(reason if full else clip(reason,90)))
    if t.get('third'):
        r=t['third']
        rows.append('3 '+((r['entry']+' · '+r['meaning']) if r['entry'] else r['decision'])+' · '+r['reason'])
    if t.get('gloss'):
        gloss=' / '.join(t['gloss'])
        rows.append('归并词候选 '+(gloss if full else clip(gloss,110)))
    return '\n'.join(rows+['核对 '+'、'.join(t['tags'])])

def parse(t,s):
    fields=[v.strip() for v in s.split('|')]
    require(all(v and v.isprintable() for v in fields),'空列或控制字符')
    code=fields[0]
    pairs=[]
    if code in ('U','X'):
        require(len(fields)==2,'U 或 X 后只写理由')
    else:
        require(code in ('W','S') and len(fields)==(4 if code=='W' else 6),'用 W|词|义|理由 或 S|词1|义1|词2|义2|理由')
        for word,meaning in zip(fields[1:-1:2],fields[2:-1:2]):
            require(len(word)<=60 and re.search('[ぁ-ヿ一-龯々Ａ-Ｚａ-ｚa-zA-Z]',word) and not re.search('[【】↵]',word),'词条错误')
            require(len(meaning)<=60 and re.search('[一-龯]',meaning),'中文义不合格')
            pairs.append(dict(entry=word,meaning=meaning))
        require(len(set(p['entry'] for p in pairs))==len(pairs),'拆分词条重复')
    why=fields[-1]
    require(5<=len(why)<=150 and re.search('[一-龯]',why),'请给出 5 至 150 字中文理由')
    return dict(id=t['id'],position=t['position'],sources=[v['id'] for v in t['sources']],
                decision=code,entries=pairs,reason=why,original=t['original'],masked=t['masked'],answer=s)

def pages(b,z):
    path=ROOT/'tasks'/b/(z+'.jsonl')
    raw=path.read_bytes().replace(b'\r\n',b'\n')
    cat=json.loads((ROOT/'catalog.json').read_bytes())[b][z]
    require(sha(raw)==cat['sha256'],'题库校验失败 '+str(path))
    tasks=[json.loads(l) for l in raw.splitlines()]
    start=0
    out=[]
    for n,end in enumerate(cat['ends'],1):
        require(start<end<=len(tasks),'分页异常')
        group=tasks[start:end]
        out.append((f'{b}-{z}-{n:03}-'+sha(b''.join(map(dump,group)))[:9],group))
        start=end
    require(start==len(tasks),'分页缺失')
    return out

def saved(folder,groups):
    found={p.stem for p in folder.glob('*.jsonl')}
    require(found=={k for k,g in groups[:len(found)]},'有缺页或陌生结果 '+str(folder))
    return len(found)

def draft(folder,key,group):
    p=folder/'pending.json'
    if not p.exists():
        return {}
    data=json.loads(p.read_bytes())
    if (folder/(data['key']+'.jsonl')).exists():
        return {}
    require(data['key']==key,'草稿与当前页不一致')
    pending={int(i):a for i,a in data['answers'].items()}
    for i,a in pending.items():
        require(1<=i<=len(group),'草稿越界')
        parse(group[i-1],a)
    return pending

def submit(folder,key,group,lines):
    folder.mkdir(parents=True,exist_ok=True)
    lock=folder/'writing.lock'
    with lock.open('x') as f:
        f.write(key)
    try:
        target=folder/(key+'.jsonl')
        require(not target.exists(),'该页已保存')
        answers=draft(folder,key,group)
        seen=set()
        errors=[]
        for line in lines:
            if not line.strip():
                continue
            n,_,a=line.strip().partition('|')
            try:
                i=int(n)
                require(1<=i<=len(group),'行号越界')
                answers.pop(i,None)
                require(i not in seen,'行号重复，请重填该行')
                seen.add(i)
                parse(group[i-1],a)
                answers[i]=a
            except ValueError as exc:
                errors.append(n[:8]+' '+str(exc))
        missing=sorted(set(range(1,len(group)+1))-answers.keys())
        if errors:
            print('格式提示','；'.join(errors))
        p=folder/'pending.json'
        if missing:
            atomic(p,dump(dict(key=key,answers=answers)))
            print('合格行已暂存。只补',missing)
            return False
        require(not errors,'存在多余行，未保存整页，核对后重交')
        atomic(target,b''.join(dump(parse(t,answers[i])) for i,t in enumerate(group,1)))
        p.unlink(missing_ok=True)
        print('已交',key,len(group),'处')
        return True
    finally:
        lock.unlink(missing_ok=True)

def work(b,z,save,more):
    groups=pages(b,z)
    folder=ROOT/'results'/b/z
    i=saved(folder,groups)
    if save:
        require(i<len(groups) and groups[i][0]==save,'已交或页号错误，重新取题')
        if submit(folder,*groups[i],sys.stdin.read().splitlines()):
            i+=1
    if i==len(groups):
        print(f'{b} 批 {z} 区已交齐，运行 review.py check {z} --batch {b}')
        return
    key,group=groups[i]
    pending=draft(folder,key,group)
    print(f'{b} 批 {z} 区 第 {i+1}/{len(groups)} 页  --save {key}  行号|W|词|中文义|理由 或 行号|X或U|理由 或 行号|S|词1|义1|词2|义2|理由')
    if more:
        require(all(1<=i<=len(group) for i in more),'行号越界')
    for i,t in enumerate(group,1):
        if (i in more if more else i not in pending):
            print(describe(t,i,bool(more)))

def check(batches,zones,status):
    ids=set()
    locs=set()
    stats=Counter()
    done=0
    for b in batches:
        counts=[]
        for z in zones:
            groups=pages(b,z)
            folder=ROOT/'results'/b/z
            n=saved(folder,groups)
            size=sum(len(g) for k,g in groups)
            completed=sum(len(g) for k,g in groups[:n])
            counts.append((completed,size))
            done+=completed
            for i,(key,group) in enumerate(groups):
                for t in group:
                    require(t['id'] not in ids and t['position'] not in locs,'重复任务或位置')
                    ids.add(t['id'])
                    locs.add(t['position'])
                if i<n and not status:
                    rows=[json.loads(line) for line in (folder/(key+'.jsonl')).read_bytes().splitlines()]
                    require(len(rows)==len(group),'缺行 '+key)
                    for r,t in zip(rows,group):
                        require(parse(t,r['answer'])==r,'结果与题目不符 '+t['id'])
                        stats[r['decision']]+=1
        require(len(zones)!=4 or sum(s for c,s in counts)==SIZES[b],'任务数异常')
        print('批次',b,' '.join(f'{z}区 {c}/{s}' for z,(c,s) in zip(zones,counts)))
    print('整页已交',done,'待做',len(ids)-done,dict(stats) if not status else '')
    return 0 if status or done==len(ids) else 2

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('action',choices=ZONES+['status','check'])
    ap.add_argument('zone',nargs='?',choices=ZONES)
    ap.add_argument('--batch',choices=list(SIZES))
    group=ap.add_mutually_exclusive_group()
    group.add_argument('--save')
    group.add_argument('--more',nargs='+',type=int)
    a=ap.parse_args()
    if a.action in ZONES:
        require(not a.zone and a.batch,'取题需要指定 --batch 两位批号')
        work(a.batch,a.action,a.save,a.more)
    else:
        require(not a.save and not a.more,'检查时不能交题或取题')
        return check([a.batch] if a.batch else list(SIZES),[a.zone] if a.zone else ZONES,a.action=='status')

if __name__=='__main__':
    try:
        sys.exit(main())
    except (ValueError,TypeError,IndexError,KeyError,OSError) as e:
        print('停止',e,file=sys.stderr)
        sys.exit(1)
