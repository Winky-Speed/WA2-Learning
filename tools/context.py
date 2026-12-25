"""在仓库根目录运行 python -X utf8 tools/context.py C201 或 C201-C210。

需要第一阶段的 stage1.gz、raw.json 和 tools/catalog.py 生成的 .local/coverage.tsv。
结果写入 Git 忽略的 .local/context/批号.jsonl。只按 id 查询有歧义的任务即可。
prev 和 next 是同章脚本相邻页的片段，分支处可能不连续。空值表示没有同章邻页。
context 中的【】标出原任务的代表例，无法代表整个分组。仍有歧义时保留 unsure。
使用 all --export-review 生成全套协作文件和校验清单，不执行 Git 操作。
"""
import argparse
import csv
import gzip
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

from catalog import ROOT, PF, clean, fmt

sys.path.insert(0, str(PF))
import jobs

# Same annotation format as phase1.py, without importing its build dependencies.
MARK = re.compile(r'\[([^|]+)\|([^/]+)/([^\]]+)\]')


def pages(work, *, raw=None):
    data = gzip.decompress((work / 'stage1.gz').read_bytes())
    if hashlib.sha256(data).hexdigest() != jobs.catalog['baseline']:
        raise ValueError('stage1.gz 与任务基线不符')
    if raw is None:
        raw = json.loads((work / 'raw.json').read_text('utf8'))
    records, texts = {}, []
    for line, (chapter, seq, mode, _, _) in zip(data.decode().splitlines(), raw, strict=True):
        ch, n, _, value = line.split('\t')
        if (ch, int(n)) != (chapter, seq) or mode not in (0, 1):
            raise ValueError(f'记录不匹配 {ch}/{n}')
        plain = MARK.sub(r'\1', value)
        if mode:
            texts.append((ch, seq, plain))
        else:
            # A continuation includes the previous text. Keep the final page once.
            if not texts or texts[-1][:2] != (ch, seq - 1) or not plain.startswith(texts[-1][2]):
                raise ValueError(f'续页不匹配 {ch}/{n}')
            texts[-1] = (ch, seq, plain)
        records[ch, n] = (len(texts) - 1, value)
    return records, texts


def excerpt(text, tail=False):
    text = clean(text)
    if len(text) <= 18:
        return text
    return '…' + text[-18:] if tail else text[:18] + '…'


def cue(task, row, records, texts):
    uid, ch, n, index, annotation = row
    i, value = records[ch, n]
    match = list(MARK.finditer(value))[int(index)]
    if (match[0], match[1], match[3]) != (annotation, task['target'], task['old']):
        raise ValueError('原注音不匹配 ' + uid)
    start = len(MARK.sub(r'\1', value[:match.start()]))
    page = texts[i][2]
    end = start + len(match[1])
    current = excerpt(page[:start], True) + '【' + match[1] + '】' + excerpt(page[end:])
    if page[start:end] != match[1] or task['context'] not in current:
        raise ValueError('定位不匹配 ' + uid)
    prev = excerpt(texts[i-1][2], True) if i and texts[i-1][0] == ch else ''
    following = excerpt(texts[i+1][2]) if i+1 < len(texts) and texts[i+1][0] == ch else ''
    return dict(id=uid, prev=prev, context=current, next=following)


def export(keys, work, check_only, export_review):
    batches = {key: jobs.tasks(key) for key in keys}
    tasks = {uid: t for batch in batches.values() for uid, (t, _) in batch.items()}
    records, texts = pages(work)
    counts, rows = Counter(), {}
    with (ROOT / '.local/coverage.tsv').open(encoding='utf8', newline='') as f:
        reader = csv.reader(f, delimiter='\t', quoting=csv.QUOTE_NONE)
        next(reader)
        for row in reader:
            uid = row[0]
            if uid not in tasks:
                continue
            counts[uid] += 1
            # catalog.py uses the first occurrence as the representative.
            if uid not in rows:
                rows[uid] = cue(tasks[uid], row, records, texts)
    for uid, t in tasks.items():
        if counts[uid] != t['count']:
            raise ValueError('覆盖数量不匹配 ' + uid)
    out = PF / 'context' if export_review else ROOT / '.local/context'
    if not check_only:
        out.mkdir(parents=True, exist_ok=True)
        hashes = {}
        for key, batch in batches.items():
            content = ''.join(fmt(rows[uid]) + '\n' for uid in batch)
            (out / (key + '.jsonl')).write_text(content, encoding='utf8', newline='\n')
            hashes[key] = hashlib.sha256(content.encode()).hexdigest()
        if export_review:
            (out / 'sha256.json').write_text(json.dumps(hashes, indent=2) + '\n',
                                             encoding='utf8', newline='\n')
    print('OK', len(batches), 'batches,', len(rows), 'ids,',
          sum(bool(r['prev'] and r['next']) for r in rows.values()), 'with both neighbors')
    if not check_only:
        print(out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('batch', nargs='+', help='C201 或 C201-C210')
    p.add_argument('--work', type=Path, default=ROOT / '.local/refined/work')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--check-only', action='store_true', help='仅验证，不写入文件')
    mode.add_argument('--export-review', action='store_true', help='写入 proofreading/context，仅支持 all')
    args = p.parse_args()
    if args.export_review and args.batch != ['all']:
        p.error('--export-review 需要指定 all')
    keys = jobs.batches if args.batch == ['all'] else jobs.select_batches(args.batch)
    export(keys, args.work, args.check_only, args.export_review)


if __name__ == '__main__':
    main()
