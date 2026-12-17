"""Local-only export and return checks for the first two review assignments."""
import gzip, hashlib, json, re, sys, zipfile
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parent / 'WA2-Review'
def line(x):
    return json.dumps(x, ensure_ascii=False, separators=(',',':'))
def lines(items):
    return ''.join(line(x)+'\n' for x in items)

def batches():
    from phase1 import mark, plain, protected_ranges
    data = gzip.decompress((here/'stage1.gz').read_bytes())
    version = hashlib.sha256(data).hexdigest()[:12]
    raw = json.loads((here/'raw.json').read_text('utf8'))
    groups = {w:[] for w in '風辛空'}
    prev = ''
    for row,(ch,seq,mode,_,src) in zip(data.decode('utf8').split('\n')[:-1],raw,strict=True):
        s,i,_,annotated = row.split('\t')
        assert (s,int(i)) == (ch,seq)
        if not mode:
            src = prev + src
        prev = src
        if not mode or not any('['+w+'|' in annotated for w in groups):
            continue
        text = plain(annotated)
        locked = protected_ranges(src,text)
        for index,m in enumerate(mark.finditer(annotated)):
            w = m[1]
            if w not in groups: continue
            at = len(plain(annotated[:m.start()]))
            if any(a<=at<b for a,b in locked): continue
            assert text[at]==w
            before,after = (t.replace(r'\k','').replace(r'\n','').strip() for t in (text[:at],text[at+1:]))
            if w=='風':
                score = 3 if (m[3]=='かぜ' and before.endswith(('んな','みたいな','変な')) or
                              m[3]=='ふう' and re.search('吹|当た|いたずら|気持ちいい|嫌な',before[-6:]+after[:6])) else 1
            elif w=='辛':
                score = 3 if re.search('カレー|甘|香|塩|わさび|唐|辛いもの|コク|辛っ|舌',before[-20:]+w+after[:20]) else 1
            else:
                score = 3 if re.search('腹[がもはを、…]*$',before) else 1
            context = ('…' if len(before)>16 else '')+before[-16:]+'【'+w+'】'+after[:16]+('…' if len(after)>16 else '')
            key = f'{version}-{s}-{i}-{index}'
            groups[w].append((score,key,context,m[3],(s,int(i),index,m[0])))
    def pick(w,n,cap):
        pool = sorted(groups[w],key=lambda x: (-x[0],hashlib.sha256(x[1].encode()).digest()))
        picked = {}
        for score,key,ctx,old,loc in pool:
            if score>1 and len(picked)>=cap: continue
            picked.setdefault(ctx,(key,w,old,ctx,loc))
            if len(picked)==n: break
        assert len(picked)==n
        return list(picked.values())
    for name,items in [('A',pick('風',24,18)),('B',pick('辛',12,8)+pick('空',12,8))]:
        result = {}
        for key,w,old,ctx,loc in sorted(items):
            uid = name+'-'+hashlib.sha256(key.encode()).hexdigest()[:12]
            result[uid] = ({'id':uid,'target':w,'old':old,'context':ctx},loc)
        assert len(result)==24
        yield name,result

def export():
    for name,items in batches():
        with zipfile.ZipFile(root/f'WA2-review-{name}.zip','w',zipfile.ZIP_DEFLATED) as z:
            z.write(root/'PROMPT.md','PROMPT.md')
            z.writestr('tasks.jsonl',lines(t for t,_ in items.values()))
            z.writestr(f'review-{name}.jsonl',lines(dict(id=uid,old=t['old'],decision='pending',new='',reason='') for uid,(t,_) in items.items()))
        print(name,len(items))

if __name__=='__main__':
    if sys.argv[1:]==['export']: export()
    elif len(sys.argv)==3 and sys.argv[1] in ('A','B'):
        name=sys.argv[1]
        items=dict(batches())[name]
        from proof_check import validate
        from phase1 import tag
        checked=validate(items,Path(sys.argv[2]).read_text('utf-8-sig'),formatter=tag)
        output=root/f'local-{name}-checked.jsonl'
        with output.open('x',encoding='utf8') as f: f.write(lines(checked.values()))
        print({d:sum(t['decision']==d for t in checked.values()) for d in ('keep','change','unsure')})
        print('仅生成本地待复核清单，未改动游戏',output)
    else: sys.exit('review_pilot.py export | review_pilot.py A|B path-to-review.jsonl')
