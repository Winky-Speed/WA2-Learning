"""Standalone checks for the assignment folder. Python standard library only."""
import argparse
from collections import Counter
import hashlib
import json
import re
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent

def unique(pairs):
    if len(dict(pairs))!=len(pairs): raise ValueError('重复字段')
    return dict(pairs)
stems = {'風':{'かぜ','かざ','ふう','ぷう','ぶう','ふり','ぶり'},
         '辛':{'から','つら','づら','しん','がら'},
         '空':{'そら','ぞら','から','あ','す','くう','むな'}}

def check_reason(uid, reason):
    """Reject empty explanations and bare verdicts. Language quality needs review."""
    text = re.sub(r'[\W_]+', '', reason).lower()
    if not text or text in {
        'keep','change','unsure','pending','ok','正确','错误','保留','修改','存疑',
        '读音正确','读音错误','原读音正确','原读音错误','符合语境','符合上下文',
        '不符合语境','不符合上下文','没问题','无问题','不确定','无法判断','待复核',
        '语境不足','上下文不足','证据不足','理由','略','同上',
    }:
        raise ValueError(f'{uid} 请说明本条的具体词义、搭配、读音边界或未解决的疑点')

def validate(items,source,*,allow_pending=False,formatter=None,pilot=True):
    checked = {}
    for num,record in enumerate(source.splitlines(),1):
        if not record.strip(): continue
        res = json.loads(record,object_pairs_hook=unique)
        if not isinstance(res,dict) or set(res)!={'id','old','decision','new','reason'} or any(type(v)!=str for v in res.values()):
            raise ValueError(f'第 {num} 行字段有误')
        uid = res['id']
        if uid not in items or uid in checked: raise ValueError(f'第 {num} 行编号未知或重复')
        t,loc = items[uid]
        old,d,y = res['old'],res['decision'],res['new']
        if allow_pending and d=='pending' and old==t['old'] and not y and not res['reason']:
            checked[uid]=res
            continue
        if old!=t['old'] or d not in ('keep','change','unsure'):
            raise ValueError(f'{uid} 原读音不符或判断未完成')
        if not 1<=len(res['reason'].strip())<=100 or any(ord(c)<32 for c in res['reason']):
            raise ValueError(f'{uid} 理由为空、含控制符或过长')
        if 'prev' in t and 'next' in t:
            check_reason(uid, res['reason'])
        if d=='change':
            if y==old or not re.fullmatch('[ぁ-んー]{1,32}',y) or (pilot and y not in stems[t['target']]):
                raise ValueError(f'{uid} 请复核新读音，检查送假名或罕见读法')
            proposed = ''
            if formatter is not None:
                proposed = formatter(t['target'],y)
        elif y: raise ValueError(f'{uid} 非改动项必须留空 new')
        else: proposed = ''
        checked[uid] = dict(**res,context=t['context'],location=loc,proposal=proposed)
    if items.keys()!=checked.keys(): raise ValueError('缺少编号 '+','.join(items.keys()-checked.keys()))
    if list(items)!=list(checked): raise ValueError('请恢复原行序')
    return checked

def check_batch(key, digest, status):
    task = (ROOT/'tasks'/f'{key}.jsonl').read_text(encoding='utf-8-sig')
    if hashlib.sha256(task.encode('utf8')).hexdigest() != digest:
        raise ValueError(f'{key} 批任务文件有改动，请恢复原文件')
    records = [json.loads(row) for row in task.splitlines()]
    items = {t['id']:(t,None) for t in records}
    if not items or len(items)!=len(records):
        raise ValueError('任务为空或有重复编号')
    source = (ROOT/'round1/results'/f'review-{key}.jsonl').read_text(encoding='utf-8-sig')
    checked = validate(items, source, allow_pending=status)
    count = Counter(row['decision'] for row in checked.values())
    print(f"{key} 已填 {len(items)-count['pending']}/{len(items)}  "
          f"保留 {count['keep']}  建议改 {count['change']}  待复核 {count['unsure']}")

def main():
    batches = json.loads((ROOT/'batches.json').read_text('utf8'))
    parser = argparse.ArgumentParser(description='检查校对结果或统计进度')
    parser.add_argument('key', nargs='?', choices=sorted(batches), help='批号')
    parser.add_argument('--status', action='store_true', help='查看进度，允许未填写的模板行')
    args = parser.parse_args()
    for key in ([args.key] if args.key else batches):
        check_batch(key, batches[key], args.status)

if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as error:
        sys.exit(str(error))
