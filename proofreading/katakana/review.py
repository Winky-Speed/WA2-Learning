"""Portable review CLI. Python 3.9+, no project imports or network."""
import argparse
import hashlib
import json
import os
from collections import Counter, defaultdict
from pathlib import Path
import re
import sys
import tempfile
import unicodedata

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT/'results'
KINDS = set('借词 缩略 和制 专名 日语 拟声 片段 混合 其他'.split())
CODES = {'refined':'精','ultimate':'终','ckgal':'旧'}
DECISIONS = {'Y':'yes','N':'no','U':'unsure'}


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def catalog():
    data=json.loads((ROOT/'catalog.json').read_text('utf8'))
    require(data['schema']==1,'任务包版本错误')
    return data


def load_batch(name,meta):
    raw=(ROOT/'tasks'/(name+'.jsonl')).read_bytes()
    require(hashlib.sha256(raw).hexdigest()==meta['sha256'],name+' 任务已改动，请核对仓库版本与换行符')
    batch=[json.loads(s) for s in raw.splitlines()]
    require(len(batch)==meta['tasks'],name+' 条数不符')
    return batch


def pages(batch):
    page, cost=[],0
    for r in batch:
        n=sum(len(r[k]) for k in ('prev','text','next'))+40
        if page and (len(page)>=25 or cost+n>4700):
            yield page
            page,cost=[],0
        page.append(r)
        cost+=n
    if page:
        yield page


def queue(scope):
    cat=catalog()
    selected=[b for b in cat['batches'] if scope=='all' or b.startswith(scope)]
    require(scope in {*'ABCD','all',*cat['batches']} and selected,'分区用 A 至 D，批号如 A01')
    for b in selected:
        batch=load_batch(b,cat['batches'][b])
        for i,page in enumerate(pages(batch),1):
            fingerprint=hashlib.sha256(' '.join(r['uid'] for r in page).encode()).hexdigest()[:10]
            token=f'{b}-{i:03}-{fingerprint}'
            yield token,page,RESULTS/b/(token+'.jsonl')


def display(token,page):
    print(token,'共',len(page),'条。编号 版本 剧本/记录｜前文｜本句｜后文。精=精修，终=终极，旧=CK。')
    last=None
    for i,r in enumerate(page,1):
        if last!=r['term']:
            last=r['term']
            print('◆',r['word'],r['kana_len'],'字',r['hint'],'建议逐处辨义' if r['poly'] else '')
        flag=''.join(' 原作保护「'+t[2]+'」读「'+t[3]+'」' for t in r['original'])
        if r['masked']:
            flag+=' 伏字'
        v=''.join(CODES[ed] for ed in r['versions'])
        t=r['text']
        cur=t[:r['start']]+'【'+r['word']+'】'+t[r['end']:]
        loc=r['position'].split('/')[0]+'/'+str(r['seq'])
        print(f'{i} {v} {loc}{flag}', '｜'.join(s.replace('\n','↵') or '∅' for s in (r['prev'],cur,r['next'])))
    print(f'保存用 save {token}，每行 行号|Y/N/U|类别|来源语言|原词|中文义|理由。空项填 -')


def answer(r,fields):
    choice,kind,lang,origin,meaning,reason=fields
    require(choice in DECISIONS and kind in KINDS,'决定或类别不合规')
    for value in fields:
        require(value.strip()==value and all(c.isprintable() for c in value) and '|' not in value,'不接受控制字符、首尾空格或分隔符')
    require((lang=='')==(origin==''),'来源语言和原词应成对填写')
    require(not origin or (origin not in ('-','?','？','未知','不详') and origin!=r['word'] and any(c.isalpha() for c in origin)), '原词应可核实，未知填 -')
    require(not origin or lang not in ('-','?','？','未知','不详'),'来源不明请用 U 并清空原词和语言')
    require(len(reason)>=4 and re.search('[一-龯]',reason),'请用中文写明判断依据')
    require((meaning and re.search('[一-龯]',meaning)) or (not meaning and (choice=='U' or kind=='片段')),'请给出当前语境下的中文义')
    if choice=='Y':
        require(origin and kind not in ('日语','拟声','片段'),'Y 需有可核实的外语原词，日语、拟声、片段不直接标注')
        require(not r['original'],'原作给定注音不可覆盖，这一处用 N，仍可填写词源')
        require(not r['masked'],'紧邻伏字不建议直接显示，选 N 或 U 并说明边界')
    n=len(origin) if origin else None
    return dict(uid=r['uid'],term=r['term'],word=r['word'],position=r['position'],versions=r['versions'],
                protected=bool(r['original']),masked=r['masked'],decision=DECISIONS[choice],
                confidence='unsure' if choice=='U' else 'certain',kind=kind,language=lang,
                origin=origin,meaning=meaning,reason=reason,kana_len=r['kana_len'],
                origin_len=n,ratio=round(n/r['kana_len'],4) if n else None)


def expand(spec,n):
    for part in spec.split(','):
        require(re.fullmatch(r'[1-9][0-9]*(?:-[1-9][0-9]*)?',part),'行号写成 1 或 1,3-4')
        nums=list(map(int,part.split('-')))
        require(1<=nums[0]<=nums[-1]<=n,'行号越界或倒序')
        yield from range(nums[0],nums[-1]+1)


def parse(page,lines):
    table={}
    for line in lines:
        if not line.strip():
            continue
        values=[unicodedata.normalize('NFC',s.strip()) for s in line.strip().split('|')]
        require(len(values)==7,'每行必须有七列，使用半角 |')
        ids=list(expand(values[0],len(page)))
        require(len({page[i-1]['term'] for i in ids})==1,'不同写法不能合答')
        require(len(ids)==1 or not any(page[i-1]['original'] or page[i-1]['masked'] for i in ids),'原作与伏字必须单答')
        parts=['' if s=='-' else s for s in values[1:]]
        for i in ids:
            require(i not in table,f'第 {i} 行重复')
            try:
                table[i]=answer(page[i-1],parts)
            except ValueError as e:
                raise ValueError(f'第 {i} 行 {e}') from e
    missing=sorted(set(range(1,len(page)+1))-table.keys())
    require(not missing,'缺行 '+str(missing))
    return [table[i] for i in sorted(table)]


def encode(rows):
    return ''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in rows).encode()


def checked(path,page):
    require(not path.is_symlink(), '结果页不能是符号链接')
    rows=[json.loads(s) for s in path.read_bytes().splitlines()]
    require(len(rows)==len(page),f'{path.name} 条数不符')
    codes={v:k for k,v in DECISIONS.items()}
    for item,r in zip(rows,page):
        fields=[codes[item['decision']]]+[item[k] for k in ('kind','language','origin','meaning','reason')]
        require(all(unicodedata.normalize('NFC',v)==v for v in fields),path.name+' 请使用 NFC 字符')
        expected=answer(r,fields)
        require(encode([expected])==encode([item]),f'{path.name} 位置、长度或字段被修改')
    return rows


def next_page(zone,token=None):
    saved=None
    for key,page,path in queue(zone):
        if path.exists():
            continue
        if token:
            require(key==token,'页面已变更，请重新执行 next '+zone)
            rows=parse(page,sys.stdin)
            path.parent.mkdir(exist_ok=True,parents=True)
            with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
                tmp=Path(f.name)
                f.write(encode(rows))
            try:
                os.link(tmp,path)
            finally:
                tmp.unlink(missing_ok=True)
            print('已保存',key,len(rows),'条')
            saved=key[:3]
            token=None
            continue
        if saved and saved!=key[:3]:
            print(saved,'已完成，请通知主会话校验并推送该批。')
        display(key,page)
        return
    require(not token,'已完成，未重复保存')
    print(zone,'已完成，请执行 check',zone)


def inspect(scope,strict=False,partial=False):
    counts=defaultdict(Counter)
    files=set()
    missing=[]
    ids=set()
    for key,page,path in queue(scope):
        count=counts[key[0]]
        count['total']+=len(page)
        if not path.exists():
            missing.append(key)
            continue
        count['done']+=len(page)
        if strict:
            rows=checked(path,page)
            for r in rows:
                require(r['uid'] not in ids,'重复任务')
                ids.add(r['uid'])
                count[r['decision']]+=1
            files.add(path)
    for zone,v in counts.items():
        print(f"{zone}  {v['done']}/{v['total']}", '  '.join(f"{k}={v[k]}" for k in DECISIONS.values()) if strict else '')
    if strict:
        extras=[p.name for p in RESULTS.rglob('*') if (p.is_file() or p.is_symlink())
                and (scope=='all' or p.relative_to(RESULTS).parts[0].startswith(scope)) and p not in files]
        require(not extras,'出现未知结果页 '+str(extras[:3]))
        if missing and not partial:
            raise ValueError(f'尚有 {len(missing)} 页，下一页 {missing[0]}')
        if scope=='all' and not missing:
            require(len(ids)==catalog()['tasks'],'总数有误')
        print(f'已校验 {len(files)} 页，待完成 {len(missing)} 页。语义需另行复核。')
    return files


def main():
    parser=argparse.ArgumentParser(description='WA2 片假名语境校对')
    parser.add_argument('action',choices=['status','next','save','check','validate'])
    parser.add_argument('target',nargs='?')
    args=parser.parse_args()
    val=args.target
    if args.action=='save':
        require(re.fullmatch(r'[A-D]\d\d-\d{3}-[0-9a-f]{10}',val or ''),'请传入完整页号')
        next_page(val[0],val)
    elif args.action=='next':
        require(val,'请指定分区或批次')
        next_page(val)
    else:
        inspect(val or 'all',args.action!='status',args.action=='validate')


if __name__=='__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as err:
        sys.exit('检查失败  '+str(err))
