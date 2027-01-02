"""Offline second-pass pilot. Run without arguments to resume."""
from collections import Counter
from pathlib import Path
import json
import os
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
DEST = ROOT / 'results.jsonl'
SIZE = 10


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return [json.loads(line) for line in path.read_text('utf-8').splitlines()]


def convert(task, answer):
    k = task['group'] == 'K'
    parts = [s.strip() for s in answer.split('|')]
    require(len(parts) == (3 if k else 2), '检查列数，仅 K 类需附原词判断')
    choices, reason = parts[:2]
    require(5 <= len(reason) <= 180 and re.search('[一-龯]', reason), '需 5 至 180 字的具体中文理由')
    contexts = task['contexts']
    codes = [c.strip() for c in choices.split('/')]
    if len(codes) == 1:
        codes *= len(contexts)
    require(len(codes) == len(contexts), '请逐例填写或用单项表示全部相同')
    row = dict(id=task['id'], word=task['word'], group=task['group'],
               answer=answer, reason=reason, judgments=[])
    if k:
        origin = parts[2]
        require(origin in ('N', 'U') or re.fullmatch(r'Y:[一-龯]{1,12}:[^|:]{1,80}', origin),
                '原词判断应为 N、U 或 Y:语言:原词')
        if origin.startswith('Y:'):
            require(not any(c['original'] or c.get('masked') for c in contexts), '保护原作注音与伏字')
            require(origin.split(':')[2].strip() not in ('', '-', '?'), '缺少外语原词')
        row['origin_review'] = origin
    for c, code in zip(contexts, codes):
        item = dict(position=c['position'], decision=code)
        if c['original']:
            item['preserve_ruby'] = True
        if re.fullmatch('[1-9][0-9]?', code):
            require(int(code) <= len(task['options']), '候选编号越界')
            item['meaning'] = task['options'][int(code)-1]
        elif code.startswith('+'):
            require(1 <= len(code[1:]) <= 60 and re.search('[一-龯]', code[1:]), '请补简短中文义')
            item['meaning'] = code[1:].strip()
        elif code.startswith('P:'):
            require(1 <= len(code[2:]) <= 45 and re.search('[ぁ-ヿ一-龯]', code[2:]), '请填完整日语词')
            item['phrase'] = code[2:].strip()
        else:
            require(code in ('U', 'X'), '无效判断')
        row['judgments'].append(item)
    return row


def show(items, start):
    page = items[start:start+SIZE]
    print(f'第 {start//SIZE+1} 页，共 10 页。题号|判断|理由，K 追加 |原词判断')
    for n, item in enumerate(page, start+1):
        t = item['task']
        print(n, t['group'], t['word'], '、'.join(t['reading']),
              ' '.join(f'{i}.{g}' for i,g in enumerate(t['options'], 1)) or '无候选')
        for label,c in zip('ABC', t['contexts']):
            ruby = ' '.join(f'原作保留 {r[2]}→{r[3]}' for r in c['original'])
            print(label, c['pos'], ruby, '伏字' if c.get('masked') else '',
                  ' | '.join(c[a] or '∅' for a in ('prev','text','next')))
    print('第一轮判断及理由，须独立核对')
    for n, item in enumerate(page, start+1):
        print(n, item['round1']['answer'])


def save(items, rows, number):
    start = len(rows)
    require(start < len(items) and number == start//SIZE+1, '页号不符或已完成，请重新取题')
    pending = {}
    for line in sys.stdin:
        if not line.strip():
            continue
        left, _, answer = line.strip().partition('|')
        n = int(left)
        require(start < n <= start+SIZE and n not in pending, f'重复或越界题号 {n}')
        try:
            pending[n] = convert(items[n-1]['task'], answer)
        except ValueError as exc:
            raise ValueError(f'第 {n} 题，{exc}') from exc
    require(len(pending) == SIZE, '必须完成一整页')
    new = rows + [pending[n] for n in sorted(pending)]
    text = ''.join(json.dumps(r, ensure_ascii=False, separators=(',',':'))+'\n' for r in new)
    with tempfile.NamedTemporaryFile(dir=ROOT, delete=False) as f:
        tmp = Path(f.name)
    try:
        tmp.write_bytes(text.encode())
        require((read(DEST) if DEST.exists() else []) == rows, '进度已变动，请重新取题')
        os.replace(tmp, DEST)
    finally:
        tmp.unlink(missing_ok=True)
    return new


def main(args):
    items = read(ROOT/'tasks.jsonl')
    require(len(items) == len({i['task']['id'] for i in items}) == 100, '题库数量异常')
    rows = read(DEST) if DEST.exists() else []
    require(len(rows) <= len(items) and len(rows)%SIZE == 0, '结果页不完整')
    for item,row in zip(items,rows):
        require(convert(item['task'],row['answer']) == row, '结果与题目不符')
    if len(args) == 2 and args[0] == 'save':
        rows = save(items,rows,int(args[1]))
    elif args and args != ['check']:
        raise ValueError('用法：review.py [save 页码 | check]')
    print(f'已保存 {len(rows)}/100')
    if len(rows) < len(items):
        if args == ['check']:
            return 2
        show(items,len(rows))
        return 0
    stats = Counter()
    for item,row in zip(items,rows):
        old = item['round1']
        diff = old['judgments'] != row['judgments'] or old.get('origin_review') != row.get('origin_review')
        stats['改判' if diff else '一致'] += 1
        stats['语境'] += len(row['judgments'])
        stats['存疑题'] += row.get('origin_review') == 'U' or any(j['decision']=='U' for j in row['judgments'])
    print(dict(stats))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError, KeyError, TypeError) as e:
        print('停止，', e, file=sys.stderr)
        sys.exit(1)
