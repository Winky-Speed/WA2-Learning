"""Work through an assigned batch without any game files or third-party packages."""
from collections import Counter
from pathlib import Path
import argparse, hashlib, json, sys
from functools import lru_cache
from check import ROOT, unique, validate, check_batch

def read(p):
    return p.read_text('utf-8-sig')

def records(path):
    return [json.loads(line,object_pairs_hook=unique) for line in read(path).splitlines()]

catalog=json.loads(read(ROOT/'catalog.json'))
batches=catalog['batches']

@lru_cache(maxsize=1)
def ruby_index():
    data=json.loads(read(ROOT/'ruby.json'),object_pairs_hook=unique)
    entries=data['entries']
    if (data['baseline']!=catalog['baseline'] or len(entries)!=220
            or sum(e['protected'] for e in entries.values())!=catalog['counts']['protected']
            or len(data['links'])!=623):
        raise ValueError('原作标注索引与校对基线不一致')
    for uid,e in entries.items():
        if (not e['text'] or not e['ruby'] or '【'+e['text']+'】' not in e['excerpt']
                or e['kind']!=('数字' if e['ruby'].isnumeric() else '原作读音')):
            raise ValueError('原作标注记录异常 '+uid)
    return data


class OriginalRubyError(ValueError):
    """A protected annotation was changed or submitted as a review target."""


def locked_ruby(ref, entry, uid=None):
    kind = '标记' if entry['kind'] == '数字' else '注音'
    location = f'原作位置 {ref}' + (f'，关联任务 {uid}' if uid else '')
    return OriginalRubyError(
        f"「{entry['text']}」的「{entry['ruby']}」是原作给定{kind}，不可修改（{location}）。"
        "请保留该处原文和标注，只校对【】内未受保护的目标。")


def ruby_marks(task):
    """Position-specific only. Never infer a reading by searching for the same word."""
    index=ruby_index()
    marks=[]
    for field, start, ref, offset, size in index['links'].get(task['id'], ()):
        entry=index['entries'][ref]
        fragment=entry['text'][offset:offset+size]
        if (field not in ('prev','context','next') or min(start,offset)<0 or size<1
                or len(fragment)!=size or task[field][start:start+size]!=fragment):
            raise locked_ruby(ref,entry,task['id'])
        if field=='context':
            left=task[field].index('【'+task['target']+'】')
            if start < left+len(task['target'])+2 and start+size > left:
                raise locked_ruby(ref,entry,task['id'])
        marks.append(dict(ref=ref,field=field,start=start,visible=fragment,
                          text=entry['text'],ruby=entry['ruby'],kind=entry['kind']))
    return marks


def display_task(task):
    row=dict(task)
    row['original_ruby']=ruby_marks(task)
    for mark in reversed(row['original_ruby']):
        field=mark['field']
        end=mark['start']+len(mark['visible'])
        label='原作数字' if mark['kind']=='数字' else '原作'
        prefix=mark['text']+'＝' if mark['visible']!=mark['text'] else ''
        row[field]=row[field][:end]+'《'+label+'·'+prefix+mark['ruby']+'》'+row[field][end:]
    return row


def result(key):
    return ROOT/'round1/results'/f'review-{key}.jsonl'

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

def select_batches(specs):
    selected = {}
    for spec in specs:
        first, sep, last = spec.partition('-')
        if not sep:
            last = first
        if (first not in batches or last not in batches
                or first[0] != last[0] or first > last):
            raise ValueError('无效批号 ' + spec)
        selected.update(dict.fromkeys(k for k in batches if first <= k <= last))
    return selected

def context_hashes():
    hashes = json.loads(read(ROOT/'context/sha256.json'), object_pairs_hook=unique)
    if set(hashes) != set(batches):
        raise ValueError('语境清单与任务批次不一致')
    return hashes

def contexts(key, items, hashes):
    text = read(ROOT/'context'/(key+'.jsonl'))
    rows = [json.loads(line, object_pairs_hook=unique) for line in text.splitlines()]
    if hashlib.sha256(text.encode()).hexdigest() != hashes[key]:
        # Diagnose affected original spans before the generic checksum error.
        for row in rows:
            uid = row['id']
            if uid in items and uid in ruby_index()['links']:
                ruby_marks({**items[uid][0], **row})
        raise ValueError('语境文件已改变 ' + key)
    if [r['id'] for r in rows] != list(items):
        raise ValueError('语境编号或行序不匹配 ' + key)
    for row in rows:
        t = items[row['id']][0]
        if (set(row) != {'id','prev','context','next'}
                or not all(isinstance(x, str) for x in row.values())
                or t['context'] not in row['context']
                or max(len(row['prev']), len(row['next'])) > 19
                or len(row['context']) > 40 + len(t['target'])):
            raise ValueError('语境内容不匹配 ' + row['id'])
    return rows

def review_items(key, hashes):
    """One input for local and collaborative review, including every available cue."""
    items = tasks(key)
    for row in contexts(key, items, hashes):
        task = items[row['id']][0]
        task.update(row)
    return items

def init_result(key, items, *, destination=None):
    path = result(key) if destination is None else destination
    with path.open('x', encoding='utf8', newline='\n') as f:
        for uid, (t, _) in items.items():
            row = dict(id=uid, old=t['old'], decision='pending', new='', reason='')
            f.write(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n')

def review_page(key, items):
    if not result(key).exists():
        init_result(key, items)
    checked = validate(items, read(result(key)), pilot=False, allow_pending=True)
    pending = [uid for uid, r in checked.items() if r['decision'] == 'pending']
    if not pending:
        return False
    print(key, '待校对', len(pending), '条，本次', min(20, len(pending)), '条，写入',
          result(key).relative_to(ROOT), file=sys.stderr)
    for uid in pending[:20]:
        t = items[uid][0]
        row = {k: t[k] for k in ('id','target','old','prev','context','next','count')}
        print(json.dumps(display_task(row), ensure_ascii=False, separators=(',', ':')))
    return True

def run_assignment(action, specs):
    hashes = context_hashes()
    total = Counter()
    for key in select_batches(specs):
        items = review_items(key, hashes)
        if action == 'next':
            if review_page(key, items):
                return
        else:
            checked = validate_result(key, items)
            total.update(r['decision'] for r in checked.values())
    if action == 'next':
        print('指定批次均已完成，请运行 jobs.py check 核对并汇总。', file=sys.stderr)
    else:
        print('合计', sum(total.values()), '条', dict(total))

def show_context(specs, unsure, uid):
    hashes = context_hashes()
    found = 0
    for key in select_batches(specs):
        items = review_items(key, hashes)
        if unsure:
            checked = validate(items, read(result(key)), pilot=False)
        for rid, (t, _) in items.items():
            if uid and uid != rid:
                continue
            if unsure and checked[rid]['decision'] != 'unsure':
                continue
            print(json.dumps(dict(batch=key, **display_task(t)), ensure_ascii=False))
            found += 1
    if uid and not found:
        raise ValueError('指定批次中没有编号 ' + uid)
    print('匹配', found, '条', file=sys.stderr)

def archive():
    ds={}
    for name,expected in [('DS500',500),('DS10000',10000)]:
        rows=records(ROOT/'round1/archive'/(name+'.jsonl'))
        if len(rows)!=expected: raise ValueError(name+' 数量有误')
        for r in rows:
            if r['id'] in ds: raise ValueError('重复编号 '+r['id'])
            ds[r['id']]=r
    return ds

def summary(data):
    return dict(Counter(r['decision'] for r in data.values()))

def validate_result(key,items,*,verbose=True):
    try:
        checked=validate(items,read(result(key)),pilot=False)
    except ValueError as exc:
        raise ValueError(f'{key} {exc}') from exc
    if verbose:
        print(key,len(checked),summary(checked))
    return checked

def verify(on_result=None, on_archive=None):
    hashes = context_hashes()
    if {x.stem for x in (ROOT/'context').glob('*.jsonl')} != set(batches):
        raise ValueError('语境目录与清单不一致')
    neighbors = 0
    prior=archive()
    flags=records(ROOT/'round1/archive/flags.jsonl')
    highest={r['id'] for r in flags}
    if len(flags)!=len(highest) or not highest<=prior.keys():
        raise ValueError('优先复核表异常')
    seen=set()
    counts=Counter()
    for key,digest in json.loads(read(ROOT/'batches.json')).items():
        check_batch(key,digest,False)
        ts=records(ROOT/'tasks'/(key+'.jsonl'))
        items={t['id']:(t,None) for t in ts}
        validate(items,read(ROOT/'round1/archive'/f'pilot-{key}.jsonl'))
        seen.update(items)
        counts['pilot']+=len(items)
    if {x.stem for x in (ROOT/'queue').glob('*.jsonl')}!=set(batches):
        raise ValueError('目录与清单不一致')
    for key in batches:
        items=review_items(key, hashes)
        for uid in ruby_index()['links'].keys() & items.keys():
            ruby_marks(items[uid][0])
        neighbors += sum(bool(t['prev'] and t['next']) for t,_ in items.values())
        if seen.intersection(items): raise ValueError('重复派发 '+key)
        seen.update(items)
        counts[key[0]]+=sum(t['count'] for t,_ in items.values())
        if key[0] in 'RVK':
            rows=[prior.pop(uid) for uid in items]
            archived=validate(items,'\n'.join(json.dumps(r) for r in rows),pilot=False)
            for r in rows:
                lane='R' if r['id'] in highest else {'change':'V','keep':'K'}[r['decision']]
                if lane!=key[0]: raise ValueError('任务分组错误 '+key)
        if result(key).exists():
            checked=validate_result(key,items,verbose=on_result is None)
            if on_result is not None:
                on_result(key,items,checked)
        elif key.startswith('K') and on_archive is not None:
            on_archive(key,items,archived)
    counts['protected']=catalog['counts']['protected']
    counts['all']=sum(counts.values())
    if not ruby_index()['links'].keys() <= seen:
        raise ValueError('原作标注索引中存在未知任务')
    if prior or dict(counts)!=catalog['counts']:
        raise ValueError('覆盖范围有差异')
    for path in (ROOT/'round1/results').glob('review-*.jsonl'):
        if path.stem[7:] not in {*batches,'A','B'}:raise ValueError('未知结果文件 '+path.name)
    print('OK',len(batches),'batches',len(seen)-counts['pilot'],'tasks with context,',
          neighbors,'with both neighbors',counts)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['next','status','init','check','compare','verify','context'])
    p.add_argument('batch',nargs='*')
    filters = p.add_mutually_exclusive_group()
    filters.add_argument('--unsure', action='store_true', help='仅列出已完成批次的存疑项')
    filters.add_argument('--id', help='仅列出指定编号')
    a=p.parse_args()
    if a.action=='context':
        if not a.batch: p.error('需要指定批号或范围，如 C201 或 C201-C210')
        return show_context(a.batch, a.unsure, a.id)
    if a.unsure or a.id is not None:
        p.error('仅 context 支持筛选参数')
    if a.action in ('next','check'):
        if not a.batch: p.error('需要指定分配的批号或范围，例如 C201-C210')
        return run_assignment(a.action, a.batch)
    if len(a.batch)>1:
        p.error('仅 next、check、context 支持多个批次')
    key=a.batch[0] if a.batch else None
    if a.action=='verify': return verify()
    if a.action=='status':
        hashes = context_hashes()
        prior = archive()
        for lane in 'RVCLK':
            keys=[k for k in batches if k.startswith(lane)]
            done = archived = 0
            for k in keys:
                if result(k).exists():
                    rows = validate(review_items(k,hashes),read(result(k)),pilot=False,allow_pending=True)
                elif lane == 'K':
                    items = review_items(k, hashes)
                    rows = validate(items, '\n'.join(json.dumps(prior[uid]) for uid in items), pilot=False)
                    archived += 1
                else:
                    continue
                done += all(r['decision'] != 'pending' for r in rows.values())
            print(lane, '第一轮已完成批次', done, '/', len(keys), '其中取自归档', archived)
        return
    if not key:p.error('需要提供批次编号，如 R001')
    items=review_items(key, context_hashes())
    if a.action=='init':
        init_result(key, items)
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
