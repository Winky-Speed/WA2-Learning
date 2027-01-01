"""Generate the standalone review kit from tools/katakana.py output (local only)."""
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCE = ROOT / '.local/katakana'
DEST = ROOT / '.local/katakana-review'
NAME = 'WA2-Katakana-Review'
BATCHES = [f'{zone}{n:02}' for n in range(1,5) for zone in 'ABCD']


def encode(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode()


def read(name):
    return [json.loads(line) for line in (SOURCE/name).read_text('utf8').splitlines()]


def build():
    meta = read('terms.jsonl')
    terms = {r['id']:r for r in meta}
    stats = json.loads((SOURCE/'summary.json').read_text('utf8'))
    groups, seen, counts = defaultdict(list), set(), Counter()
    for r in read('positions.jsonl'):
        m = terms[r['id']]
        word = r['surface']
        if word != m['word']:
            raise ValueError('本版任务需核对字形归一化')
        position = f"{r['chapter']}/{r['page']}/{r['start']}-{r['end']}"
        for c in r['contexts']:
            if c['text'][r['start']:r['end']] != word:
                raise ValueError(position)
            for ed in c['versions']:
                if (position,ed) in seen:
                    raise ValueError('重复位置 '+position)
                seen.add((position,ed))
                counts[ed]+=1
            uid = hashlib.sha256(encode([position,r['id'],c,r['original']])).hexdigest()[:16]
            groups[m['id']].append(dict(uid='K-'+uid,term=m['id'],word=word,
                kana_len=len(word),hint=m['group'],poly=m['polysemy'],position=position,
                start=r['start'],end=r['end'],original=r['original'],masked=r['masked'],**c))
    if len(groups)!=len(terms) or counts!={ed:r['occurrences'] for ed,r in stats['editions'].items()}:
        raise ValueError('版本覆盖不完整')
    # Keep a spelling intact. Balance the three factors that drive reading and writing time.
    batches = {b:[] for b in BATCHES}
    size, chars, forms = Counter(),Counter(),Counter()
    for term, rows in sorted(groups.items(),key=lambda x:-len(x[1])):
        b = min(batches,key=lambda b:(size[b]+chars[b]/400+forms[b]*2,size[b]))
        batches[b].extend(rows)
        forms[b]+=1
        size[b]+=len(rows)
        chars[b]+=sum(len(r[k]) for r in rows for k in ('prev','text','next'))
    rows=[r for batch in batches.values() for r in batch]
    if len({r['uid'] for r in rows})!=len(rows):
        raise ValueError('任务编号重复')
    if len({r['position'] for r in rows})!=stats['positions']:
        raise ValueError('原始位置数有误')
    files={n:(ROOT/'proofreading/katakana'/n).read_bytes() for n in ['review.py','AGENTS.md']}
    manifest = dict(schema=1,forms=len(terms),positions=stats['positions'],
                    tasks=len(rows),protected=sum(bool(r['original']) for r in rows),
                    masked=sum(r['masked'] for r in rows),editions=dict(counts),batches={})
    for b, batch in sorted(batches.items()):
        data=b''.join(encode(r)+b'\n' for r in batch)
        files[f'tasks/{b}.jsonl']=data
        manifest['batches'][b]=dict(forms=forms[b],tasks=size[b],sha256=hashlib.sha256(data).hexdigest())
    manifest['snapshot']=hashlib.sha256(encode(manifest)).hexdigest()[:16]
    files['catalog.json']=json.dumps(manifest,ensure_ascii=False,indent=2).encode()+b'\n'
    DEST.mkdir(parents=True,exist_ok=True)
    folder=DEST/NAME
    if (folder/'results').exists():
        raise ValueError('已有校对进度，勿覆盖')
    with ZipFile(DEST/(NAME+'.zip'),'w',ZIP_DEFLATED) as z:
        for path,data in files.items():
            target=folder/path
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(data)
            z.writestr(NAME+'/'+path,data)
    for k in 'ABCD':
        names=sorted(b for b in batches if b.startswith(k))
        print(k,sum(forms[b] for b in names),'forms',sum(size[b]for b in names),'tasks', [size[b]for b in names])
    print(manifest['snapshot'],DEST)


if __name__=='__main__':
    build()
