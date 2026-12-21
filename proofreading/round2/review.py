"""Second pass over first-pass readings, using the original text and its authored ruby."""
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
    text = jobs.read(path)
    try:
        if len(text.splitlines()) != len(items):
            raise ValueError('每个目标须占一行，不得留空行')
        return jobs.validate(items, text, pilot=False, allow_pending=pending)
    except ValueError as exc:
        # Protected source locations have no editable task ID.
        entries = jobs.ruby_index()['entries']
        for line in text.splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            ref = row.get('id') if isinstance(row, dict) else None
            if isinstance(ref, str) and ref in entries:
                raise jobs.locked_ruby(ref, entries[ref]) from exc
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


def first_pass(key, items, archive):
    if jobs.result(key).is_file():
        return jobs.validate(items, jobs.read(jobs.result(key)), pilot=False)
    if key.startswith('K'):
        return jobs.validate(items, '\n'.join(json.dumps(archive[uid]) for uid in items), pilot=False)
    raise ValueError('缺少第一轮结果 ' + key)


def candidates(items, first):
    # Round two compares against the proposed reading. A previous unsure has
    # no approved reading, so show the original candidate explicitly as unconfirmed.
    return {uid: (dict(task, old=first[uid]['new'] or first[uid]['old']), loc)
            for uid, (task, loc) in items.items()}


def question(key, i, task, prior):
    first = {k: prior[k] for k in ('id','old','decision','new','reason')}
    return dict(pos=f'{key}-{i}', **jobs.display_task(task), first=first)


def compare(key, items, checked, first):
    for i, (uid, second) in enumerate(checked.items(), 1):
        state = category(first[uid], second)
        if state != '一致':
            fields = ('old', 'decision', 'new', 'reason')
            print(json.dumps(dict(**question(key, i, items[uid][0], first[uid]), state=state,
                                  second={k: second[k] for k in fields}), ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description='按原文和第一轮完整判断进行第二轮复核')
    parser.add_argument('action', choices=['next', 'save', 'check', 'compare', 'ruby'])
    parser.add_argument('batch', nargs='*')
    args = parser.parse_args()
    if args.action == 'ruby':
        if args.batch:
            parser.error('ruby 显示全部原作标注，不需批号')
        for ref, entry in jobs.ruby_index()['entries'].items():
            print(json.dumps(dict(ref=ref, **entry), ensure_ascii=False))
        return
    if not args.batch:
        parser.error('请指定批次')
    keys = jobs.select_batches(args.batch)
    hashes = jobs.context_hashes()
    if args.action == 'save':
        if len(keys) != 1:
            parser.error('save 只接受一个批号')
    total = Counter()
    archive = jobs.archive() if any(k.startswith('K') for k in keys) else {}
    for key in keys:
        original = jobs.review_items(key, hashes)
        first = first_pass(key, original, archive)
        items = candidates(original, first)
        if args.action == 'save':
            save(key, items, sys.stdin.read().splitlines())
        if args.action in ('next', 'save'):
            todo = page(key, items)
            if not todo:
                continue
            print(f'{key} 本页 {len(todo)} 条，写入 round2/results/{result(key).name}', file=sys.stderr)
            for i, uid in todo:
                task = items[uid][0]
                print(json.dumps(question(key, i, task, first[uid]), ensure_ascii=False, separators=(',', ':')))
            return
        checked = read_batch(key, items)
        total.update(row['decision'] for row in checked.values())
        if args.action == 'compare':
            compare(key, items, checked, first)
    if args.action in ('next', 'save'):
        print('指定批次均已完成，请运行 review.py check。', file=sys.stderr)
    else:
        print('第二轮合计', sum(total.values()), '条', dict(total), file=sys.stderr)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(str(exc))
