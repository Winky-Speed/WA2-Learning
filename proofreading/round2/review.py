"""Independent second pass. Only the explicit compare command opens first-pass answers."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
if __name__ == '__main__':
    sys.path.insert(0, str(ROOT.parent))
import jobs

RESULTS = ROOT / 'results'
PAGE = 20


def result(key):
    if key not in jobs.batches:
        raise ValueError('未知批号 ' + key)
    return RESULTS / f'review-{key}.jsonl'


def read_batch(key, items, *, pending=False):
    path = result(key)
    if path.is_symlink():
        raise ValueError('结果不能是符号链接 ' + key)
    try:
        text = jobs.read(path)
        if len(text.splitlines()) != len(items):
            raise ValueError('每个目标须占一行，不得留空行')
        return jobs.validate(items, text, pilot=False, allow_pending=pending)
    except ValueError as exc:
        raise ValueError(f'{key} {exc}') from exc


def pending_page(rows):
    return [(i, uid) for i, (uid, row) in enumerate(rows.items(), 1)
            if row['decision'] == 'pending'][:PAGE]


def page(key, items):
    path = result(key)
    if not path.exists():
        jobs.init_result(key, items, destination=path)
    return pending_page(read_batch(key, items, pending=True))


def save(key, items, lines):
    path = result(key)
    original = path.read_bytes()
    checked = read_batch(key, items, pending=True)
    todo = pending_page(checked)
    if not todo or len(lines) != len(todo):
        raise ValueError(f'{key} 本页需整页提交 {len(todo)} 条，已完成的批次不能重写')
    rows = jobs.records(path)
    for (i, uid), line in zip(todo, lines):
        fields = line.split(maxsplit=2)
        pos = f'{key}-{i}'
        if len(fields) != 3 or fields[0] != pos or rows[i-1]['id'] != uid:
            raise ValueError('应按本页顺序提交，当前需要 ' + pos)
        _, token, reason = fields
        decision = {'K': 'keep', 'U': 'unsure'}.get(token, 'change')
        rows[i-1].update(decision=decision, new=token if decision == 'change' else '', reason=reason)
    text = ''.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) + '\n' for r in rows)
    jobs.validate(items, text, pilot=False, allow_pending=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp_path = Path(tmp.name)
        tmp.write(text.encode('utf8'))
    try:
        if original != path.read_bytes():
            raise ValueError('保存期间结果已变化，请重新取页')
        tmp_path.replace(path)
    finally:
        tmp_path.unlink(missing_ok=True)


def category(first, second):
    if 'unsure' in (first['decision'], second['decision']):
        return '存疑'
    return '一致' if (first['new'] or first['old']) == (second['new'] or second['old']) else '分歧'


def compare(key, items, checked, archive):
    if jobs.result(key).is_file():
        first = jobs.validate(items, jobs.read(jobs.result(key)), pilot=False)
    elif key.startswith('K'):
        first = jobs.validate(items, '\n'.join(json.dumps(archive[uid]) for uid in items), pilot=False)
    else:
        raise ValueError('缺少第一轮结果 ' + key)
    for i, (uid, second) in enumerate(checked.items(), 1):
        state = category(first[uid], second)
        if state != '一致':
            fields = ('decision', 'new', 'reason')
            print(json.dumps(dict(pos=f'{key}-{i}', state=state, **items[uid][0],
                                  first={k: first[uid][k] for k in fields},
                                  second={k: second[k] for k in fields}), ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description='第二轮独立校对')
    parser.add_argument('action', choices=['next', 'save', 'check', 'compare'])
    parser.add_argument('batch', nargs='+')
    args = parser.parse_args()
    keys = jobs.select_batches(args.batch)
    hashes = jobs.context_hashes()
    if args.action == 'save':
        if len(keys) != 1:
            parser.error('save 只接受一个批号')
        key = next(iter(keys))
        save(key, jobs.review_items(key, hashes), sys.stdin.read().splitlines())
    total = Counter()
    archive = jobs.archive() if args.action == 'compare' and any(k.startswith('K') for k in keys) else {}
    for key in keys:
        items = jobs.review_items(key, hashes)
        if args.action in ('next', 'save'):
            todo = page(key, items)
            if not todo:
                continue
            print(f'{key} 本页 {len(todo)} 条，写入 round2/results/{result(key).name}', file=sys.stderr)
            for i, uid in todo:
                task = items[uid][0]
                print(json.dumps(dict(pos=f'{key}-{i}', **task), ensure_ascii=False, separators=(',', ':')))
            return
        checked = read_batch(key, items)
        total.update(row['decision'] for row in checked.values())
        if args.action == 'compare':
            compare(key, items, checked, archive)
    if args.action in ('next', 'save'):
        print('指定批次均已完成，请运行 review.py check。', file=sys.stderr)
    else:
        print('第二轮合计', sum(total.values()), '条', dict(total), file=sys.stderr)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(str(exc))
