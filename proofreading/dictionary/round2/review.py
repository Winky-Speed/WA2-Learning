"""WA2 second pass. Python 3.9+, standard library only."""
from collections import Counter
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
MANIFEST = json.loads((ROOT / 'manifest.json').read_text('utf8'))
ZONES = MANIFEST['zones']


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


RESULTS = ROOT / 'results'


def pages(items):
    start = size = 0
    for i, item in enumerate(items):
        n = len(item['task']['contexts'])
        if i - start >= 20 or size + n > 24:
            yield start, i
            start, size = i, 0
        size += n
    yield start, len(items)


def load(z, b):
    meta = ZONES[z][b-1]
    name = f'{b:02}.jsonl'
    raw = (ROOT/'tasks'/z/name).read_bytes().replace(b'\r\n', b'\n')
    require(hashlib.sha256(raw).hexdigest() == meta['sha256'], f'{z}/{name} 题库变动')
    items = [json.loads(s) for s in raw.splitlines()]
    path = RESULTS/z/name
    rows = read(path) if path.exists() else []
    require(len(items) == meta['count'] and
            sum(len(o['task']['contexts']) for o in items) == meta['contexts'], '任务数量异常')
    require(not rows or len(rows) in {end for _, end in pages(items)}, f'{z}/{name} 页不完整')
    for n, (item, row) in enumerate(zip(items, rows), 1):
        require(convert(item['task'], row['answer']) == row, f'{z}/{name} 第 {n} 项与题目不符')
    return path, items, rows


def current(z):
    files = sorted(p.name for p in (RESULTS/z).glob('*.jsonl'))
    require(files == [f'{i:02}.jsonl' for i in range(1, len(files)+1)]
            and len(files) <= len(ZONES[z]), f'{z} 区文件不连续')
    b = max(1, len(files))
    path, items, rows = load(z, b)
    if len(rows) == len(items):
        b += 1
        if b > len(ZONES[z]):
            return None
        path, items, rows = load(z, b)
    start = len(rows)
    end = dict(pages(items))[start]
    return f'{z}-{b:02}-{start+1:03}', path, items[start:end], rows, end == len(items)


def show(z):
    cur = current(z)
    if not cur:
        print(f'{z} 区已完成，请运行 review.py check {z}')
        return
    token, _, page, _, _ = cur
    print(f'{z} 区 --save {token} 本页 1 至 {len(page)}，仅 K 追加原词判断')
    for n, item in enumerate(page, 1):
        t = item['task']
        print(n, t['group'], t['word'], '、'.join(t['reading']),
              ' '.join(f'{i}.{g}' for i,g in enumerate(t['options'], 1)) or '无候选')
        for i, c in enumerate(t['contexts']):
            ruby = ' '.join(f'原作保留 {r[2]}→{r[3]}' for r in c['original'])
            print(chr(65+i), c['pos'], ruby, '伏字' if c.get('masked') else '',
                  ' | '.join(c[a] or '∅' for a in ('prev','text','next')))
    print('第一轮判断及理由，须独立核对')
    for n, item in enumerate(page, 1):
        print(n, item['round1']['answer'])


def save(z, token):
    cur = current(z)
    require(cur and cur[0] == token, '已交或页号不符，请重新取题')
    _, path, page, rows, last = cur
    pending = {}
    for line in sys.stdin:
        if not line.strip():
            continue
        left, _, answer = line.strip().partition('|')
        n = int(left)
        require(1 <= n <= len(page) and n not in pending, f'重复或越界题号 {n}')
        try:
            pending[n] = convert(page[n-1]['task'], answer)
        except ValueError as exc:
            raise ValueError(f'第 {n} 题，{exc}') from exc
    require(len(pending) == len(page), '必须完成一整页')
    new = rows + [pending[n] for n in sorted(pending)]
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, suffix='.tmp') as f:
        tmp = Path(f.name)
    try:
        tmp.write_bytes(b''.join((json.dumps(row, ensure_ascii=False, separators=(',',':'))+'\n').encode()
                                 for row in new))
        require((read(path) if path.exists() else []) == rows, '进度已变动，请重新取题')
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    print(f'{z}/{path.name} 已写入 {len(new)} 项', '本批完成' if last else '')


def report(zones, batch=None, status=False):
    total = Counter()
    seen = set(MANIFEST['excluded'])
    for z in zones:
        stats = Counter()
        current(z)
        for b in range(1, len(ZONES[z])+1):
            if batch and b != batch:
                continue
            path, items, rows = load(z, b)
            for item in items:
                key = item['task']['id']
                require(key not in seen, f'重复任务 {key}')
                seen.add(key)
            stats['任务'] += len(items)
            if len(rows) == len(items):
                stats['整批'] += 1
            else:
                require(not (path.parent/f'{b+1:02}.jsonl').exists(), f'{z}/{b:02} 未完成却有下一批')
            for item, row in zip(items, rows):
                old = item['round1']
                diff = (old['judgments'] != row['judgments'] or
                        old.get('origin_review') != row.get('origin_review'))
                stats['已完成'] += 1
                stats['改判' if diff else '一致'] += 1
                stats['语境'] += len(row['judgments'])
                meaning = any(j['decision'] == 'U' for j in row['judgments'])
                origin = row.get('origin_review') == 'U'
                stats['词义存疑项'] += meaning
                stats['原词存疑项'] += origin
                stats['存疑项'] += meaning or origin
        print(z, dict(stats))
        total.update(stats)
    if len(zones) > 1:
        print('合计', dict(total))
    if total['已完成'] != total['任务'] and not status:
        print('未完成')
        return 2
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['status', 'check', *ZONES])
    parser.add_argument('zone', nargs='?', choices=list(ZONES))
    parser.add_argument('--save')
    parser.add_argument('--batch', type=int, choices=range(1, 22))
    a = parser.parse_args()
    if a.action in ZONES:
        require(not a.zone and not a.batch, '取题时仅指定一个分区')
        if a.save is not None:
            save(a.action, a.save)
        show(a.action)
    else:
        require(a.save is None, '保存时请指定区号及 --save 页号')
        return report([a.zone] if a.zone else list(ZONES), a.batch, a.action == 'status')


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError) as e:
        print('停止，', e, file=sys.stderr)
        sys.exit(1)
