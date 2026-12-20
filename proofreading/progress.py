"""Validate the checkout and preview progress. Only --write updates tracked files."""
import argparse
from collections import Counter, defaultdict
import csv
import io
import os
from pathlib import Path
import re
import subprocess
import sys

import jobs

ROOT = jobs.ROOT
LEDGER = ROOT / 'assignments.csv'
README = ROOT.parent / 'README.md'
START = '<!-- wa2-progress:start -->'
END = '<!-- wa2-progress:end -->'
DECISIONS = ('keep', 'change', 'unsure')
COLUMNS = ('最新保留', '最新改音', '最新存疑')


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT.parent, encoding='utf-8')


def history():
    """Latest first-parent change to each file, including PR merges."""
    if git('rev-parse', '--is-shallow-repository').strip() == 'true':
        raise ValueError('更新批次表需要完整 Git 历史')
    log = git('log', '--first-parent', '--diff-merges=first-parent', '--no-renames',
              '--format=@%H %cs', '--name-only', '--', 'proofreading/results')
    commits = {}
    for line in log.splitlines():
        if line.startswith('@'):
            sha, date = line[1:].split()
        elif line.startswith('proofreading/results/review-'):
            commits.setdefault(Path(line).stem[7:], (sha[:7], date))
    return commits


def read_ledger():
    with LEDGER.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    required = {'批次', '条数', '状态', '初审方或拟初审方', '多位置改音组', '待核位置',
                '位置核验', '结果或归档提交', '记录日期', *COLUMNS}
    if not required <= set(reader.fieldnames) or len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise ValueError('批次表缺列或列名重复')
    by_key = {}
    for row in rows:
        key = row['批次']
        if None in row or None in row.values() or key in by_key or key not in jobs.batches:
            raise ValueError('批次表行异常或批号重复、未知 ' + str(key))
        if int(row['条数']) != jobs.batches[key][0]:
            raise ValueError(key + ' 批次表条数与任务清单不符')
        by_key[key] = row
    if by_key.keys() != jobs.batches.keys():
        raise ValueError('批次表缺少 ' + ', '.join(sorted(jobs.batches.keys() - by_key.keys())))
    return by_key


def glossary(text):
    """Read exact spellings from the name and term tables, without matching substrings."""
    readings = {}
    for line in text.splitlines():
        if not line.startswith('|'):
            continue
        columns = [v.strip() for v in line.strip('|').split('|')]
        for index in ([0, 2] if len(columns) >= 4 else [0]):
            if len(columns) <= index + 1:
                continue
            name, kana = columns[index:index+2]
            if re.fullmatch('[ぁ-んー]+', kana):
                if readings.setdefault(name, kana) != kana:
                    raise ValueError('专名表同一词形有不同读音 ' + name)
    if not readings:
        raise ValueError('专名表没有可用的读音列')
    return readings


def measure(items, checked, names):
    stats = Counter()
    warnings = []
    for line, (uid, result) in enumerate(checked.items(), 1):
        task = items[uid][0]
        decision = result['decision']
        stats[decision] += 1
        if decision == 'change' and task['count'] > 1:
            stats['groups'] += 1
            stats['positions'] += task['count']
        expected = names.get(task['target'])
        if expected and decision != 'unsure' and (result['new'] or result['old']) != expected:
            warnings.append(line)
    return stats, warnings


def apply_counts(row, stats, revision):
    row['状态'] = '已合入'
    for field, decision in zip(COLUMNS, DECISIONS):
        row[field] = str(stats[decision])
    row['多位置改音组'] = str(stats['groups'])
    sha, date = revision
    if row['结果或归档提交'] != sha:
        row['结果或归档提交'] = sha
        row['记录日期'] = date
    if not row['位置核验'] or row['位置核验'] == '未核验':
        row['位置核验'] = '未核验'
        row['待核位置'] = str(stats['positions'])


def report(rows, batches):
    totals = Counter()
    owners = defaultdict(Counter)
    for key, stats in batches.items():
        totals.update(stats)
        owner = rows[key]['初审方或拟初审方'] or '未登记'
        owners[owner].update(stats)
    count = sum(totals[d] for d in DECISIONS)
    total = sum(int(row['条数']) for row in rows.values())
    filled = min(19, round(20 * count / total)) if count < total else 20
    bar = '█' * filled + '░' * (20 - filled)
    lines = [
        '## 注音校对进度',
        '',
        f'`{bar}` **{count / total:.2%}** · {count:,} / {total:,} 条 · {len(batches):,} / {len(rows):,} 批',
        '',
        '| 初审归属 | 已收录 | 保留 | 建议改音 | 存疑 |',
        '|---|---:|---:|---:|---:|',
    ]
    for owner, values in sorted(owners.items()):
        label = owner.replace('|', '／').replace('<', '＜').replace('>', '＞')
        if not re.fullmatch(r'[\w .（）()·-]+', label):
            raise ValueError('初审方名称请使用普通文本')
        n = sum(values[d] for d in DECISIONS)
        lines.append(f"| {label} | {n:,} | {values['keep']:,} | {values['change']:,} | {values['unsure']:,} |")
    lines.extend([
        f"| **合计** | **{count:,}** | **{totals['keep']:,}** | **{totals['change']:,}** | **{totals['unsure']:,}** |",
        '',
        '按已收录的正式校对结果统计，初审归属来自批次表。试校和仅归档的记录不计入。'
        '收录后仍需按语境复核，改音建议不会自动写入游戏。',
    ])
    return '\n'.join(lines)


def replace_section(text, body):
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) >= text.index(END):
        raise ValueError('README 的进度区标记缺失、重复或顺序错误')
    return text.split(START)[0] + START + '\n' + body + '\n' + END + text.split(END)[1]


def run(write, base):
    rows = read_ledger()
    names = glossary(jobs.read(ROOT/'GLOSSARY.md'))
    batches = {}
    conflicts = []

    def collect(key, items, checked):
        stats, warnings = measure(items, checked, names)
        batches[key] = stats
        conflicts.extend((key, line) for line in warnings)

    jobs.verify(on_result=collect)
    missing = {k for k, row in rows.items() if row['状态'] == '已合入'} - batches.keys()
    if base:
        if not re.fullmatch('[0-9a-f]{40}', base):
            raise ValueError('基准提交格式错误')
        before = git('ls-tree', '-r', '--name-only', base, '--', 'proofreading/results')
        previous = {Path(f).stem[7:] for f in before.splitlines() if f.endswith('.jsonl')}
        missing.update(previous - batches.keys() - {'A', 'B'})
    if missing:
        raise ValueError('已收录结果缺失 ' + ', '.join(sorted(missing)))
    for key, line in conflicts[:25]:
        print(f'::warning file=proofreading/results/review-{key}.jsonl,line={line}::专名表读音不同，请核实指代和语境')
    body = report(rows, batches)
    new_readme = replace_section(README.read_text(encoding='utf-8'), body)
    print(body)
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as f:
            title = '合并预览' if os.getenv('GITHUB_EVENT_NAME') == 'pull_request' else '当前版本'
            f.write(f'{title} · 专名读音待核对 {len(conflicts)} 处\n\n{body}\n')
    if not write:
        return
    if git('status','--porcelain','--','proofreading/results'):
        raise ValueError('请先提交校对结果，再生成进度')
    revisions = history()
    for key, stats in batches.items():
        apply_counts(rows[key], stats, revisions[key])
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(next(iter(rows.values()))), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows.values())
    for path, data in [(README, new_readme.encode()), (LEDGER, buf.getvalue().encode('utf-8-sig'))]:
        if data != path.read_bytes():
            path.write_bytes(data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true', help='更新 README 进度区及批次表')
    mode.add_argument('--base', help='检查 PR 是否删除已有结果，指定基准提交')
    args = parser.parse_args()
    try:
        run(args.write, args.base)
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(str(error))
