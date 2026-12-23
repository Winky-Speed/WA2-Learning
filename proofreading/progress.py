"""Validate the checkout and preview progress. Only --write updates tracked files."""
import argparse
from collections import Counter, defaultdict
import csv
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import jobs
from round2 import review

ROOT = jobs.ROOT
LEDGER = ROOT / 'round1/assignments.csv'
SECOND_LEDGER = review.ROOT / 'assignments.csv'
SECOND_COLUMNS = ('批次', '条数', '负责人', '模型', '状态', '保留', '改音', '本轮存疑',
                  '一致', '分歧', '任一轮存疑', '结果提交', '日期')
README = ROOT.parent / 'README.md'
APPLIED = ROOT.parent / 'readings/round1.csv'
SECOND_APPLIED = ROOT.parent / 'readings/round2.csv'
START = '<!-- wa2-progress:start -->'
END = '<!-- wa2-progress:end -->'
DECISIONS = ('keep', 'change', 'unsure')
COLUMNS = ('最新保留', '最新改音', '最新存疑')
# Original index imported from the local game scripts in cf8ac72. Read this
# Git object even on manual runs, rather than trusting the file under review.
RUBY_BLOB = 'b43ca16ad3861563f23592505f563718a203e63c'


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT.parent, encoding='utf-8')


def guard_ruby():
    original = git('cat-file', 'blob', RUBY_BLOB)
    path = ROOT / 'ruby.json'
    if path.is_symlink() or not path.is_file():
        raise jobs.OriginalRubyError('原作标注索引 ruby.json 不可删除或替换，请恢复原文件。')
    current = path.read_text(encoding='utf8')
    if original == current:
        return
    trusted = json.loads(original)
    try:
        data = json.loads(current, object_pairs_hook=jobs.unique)
    except ValueError as exc:
        raise jobs.OriginalRubyError('原作标注索引不可修改，请恢复 ruby.json。') from exc
    if isinstance(data, dict):
        entries = data.get('entries')
        links = data.get('links')
        if isinstance(entries, dict):
            for ref, entry in trusted['entries'].items():
                if entries.get(ref) != entry:
                    raise jobs.locked_ruby(ref, entry)
        if isinstance(links, dict):
            for uid, spans in trusted['links'].items():
                if links.get(uid) != spans:
                    for span in spans:
                        if not isinstance(links.get(uid), list) or span not in links[uid]:
                            ref = span[2]
                            raise jobs.locked_ruby(ref, trusted['entries'][ref], uid)
    raise jobs.OriginalRubyError('原作标注索引及位置映射不可修改，请恢复 ruby.json。')


def history(directory):
    """Latest first-parent change to each file, including PR merges."""
    if git('rev-parse', '--is-shallow-repository').strip() == 'true':
        raise ValueError('更新批次表需要完整 Git 历史')
    log = git('log', '--first-parent', '--diff-merges=first-parent', '--no-renames',
              '--format=@%H %cs', '--name-only', '--', directory)
    commits = {}
    for line in log.splitlines():
        if line.startswith('@'):
            sha, date = line[1:].split()
        elif line.startswith(directory + '/review-'):
            commits.setdefault(Path(line).stem[7:], (sha[:7], date))
    return commits


def read_ledger():
    with LEDGER.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    required = {'批次', '条数', '状态', '初审方或拟初审方', '多位置改音组', '多位置组涉及位置',
                '本版修正位置', '结果或归档提交', '记录日期', *COLUMNS}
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


def second_ledger():
    with SECOND_LEDGER.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != list(SECOND_COLUMNS):
            raise ValueError('第二轮批次表列名异常')
        rows = {}
        for row in reader:
            key = row['批次']
            if (key not in jobs.batches or key in rows or None in row or None in row.values()
                    or row['条数'] != str(jobs.batches[key][0])):
                raise ValueError('第二轮批次或条数异常 ' + str(key))
            rows[key] = row
    if rows.keys() != jobs.batches.keys():
        raise ValueError('第二轮批次表缺少批号')
    return rows


def update_second(row, stats, revision):
    if stats is None:
        row['状态'] = '已分配' if row['负责人'].strip() else '待分配'
        for col in SECOND_COLUMNS[5:]:
            row[col] = ''
        return
    row['状态'] = '已合入'
    for col, metric in zip(SECOND_COLUMNS[5:11], (*DECISIONS, '一致', '分歧', '存疑')):
        row[col] = str(stats[metric])
    row['结果提交'], row['日期'] = revision


def changed_paths(changes):
    # Git's R100 status proves byte-for-byte identity. Only the two known
    # one-way directory moves may cross the first-pass protection boundary.
    moves = {'proofreading/results/': 'proofreading/round1/results/',
             'proofreading/deepseek/': 'proofreading/round1/archive/'}
    for line in changes.splitlines():
        status, *paths = line.split('\t')
        if status == 'R100' and any(paths[0].startswith(src) and paths[1] == dst + paths[0][len(src):]
                                    for src, dst in moves.items()):
            continue
        yield from paths


def check_changes(paths):
    changed = set()
    for path in paths:
        if path.startswith(('proofreading/round1/results/', 'proofreading/round1/archive/',
                            'proofreading/results/', 'proofreading/deepseek/',
                            'proofreading/queue/', 'proofreading/context/')) or path in {
                                'proofreading/catalog.json', 'proofreading/batches.json'}:
            raise ValueError('第一轮基线已锁定，请将第二轮结果写入 proofreading/round2/results/。误改文件 ' + path)
        if path.startswith('proofreading/round2/results/review-') and path.endswith('.jsonl'):
            changed.add(Path(path).stem[7:])
    return changed


def second_files():
    keys = set()
    if review.RESULTS.is_symlink():
        raise ValueError('第二轮结果目录不能是符号链接')
    for path in review.RESULTS.iterdir():
        if path.name == '.gitkeep':
            continue
        key = path.stem[7:]
        if (key not in jobs.batches or path != review.result(key)
                or path.is_symlink() or not path.is_file()):
            raise ValueError('第二轮结果文件名或类型无效 ' + path.name)
        keys.add(key)
    return keys


def glossary(text):
    """Read default names and the separate task-specific readings table."""
    readings = {}
    confirmed = {}
    in_confirmed = False
    for line in text.splitlines():
        if not line.startswith('|'):
            in_confirmed = False
            continue
        columns = [v.strip() for v in line.strip('|').split('|')]
        if columns[:2] == ['任务 ID', '语境片段']:
            in_confirmed = True
            continue
        if in_confirmed:
            if all(re.fullmatch(':?-{3,}:?', c) for c in columns):
                continue
            if len(columns) != 4 or not all(columns):
                raise ValueError('同形异读表须填写任务 ID、语境片段、核定读音和依据')
            uid, fragment, kana, _ = columns
            if uid in confirmed or not re.fullmatch('[ぁ-んー]+', kana):
                raise ValueError('同形异读表任务重复或读音无效 ' + uid)
            confirmed[uid] = fragment, kana
            continue
        for index in ([0, 2] if len(columns) >= 4 else [0]):
            if len(columns) <= index + 1:
                continue
            name, kana = columns[index:index+2]
            if re.fullmatch('[ぁ-んー]+', kana):
                if readings.setdefault(name, kana) != kana:
                    raise ValueError('专名表同一词形有不同读音 ' + name)
    if not readings:
        raise ValueError('专名表没有可用的读音列')
    return readings, confirmed


def measure(items, checked, names, confirmed):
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
        if uid in confirmed:
            fragment, kana = confirmed[uid]
            if not expected or '【' + task['target'] + '】' not in fragment or fragment not in task['context']:
                raise ValueError('同形异读表与专名或任务语境不符 ' + uid)
            expected = kana
        if expected and decision != 'unsure' and (result['new'] or result['old']) != expected:
            warnings.append(line)
    return stats, warnings


def apply_counts(row, stats, revision=None, *, archive=False):
    row['状态'] = '已完成（归档）' if archive else '已合入'
    for field, decision in zip(COLUMNS, DECISIONS):
        row[field] = str(stats[decision])
    row['多位置改音组'] = str(stats['groups'])
    # The frozen first pass retains its original attribution across directory moves.
    if revision and row['结果或归档提交'] != revision[0]:
        row['结果或归档提交'], row['记录日期'] = revision
    row['多位置组涉及位置'] = str(stats['positions'])
    row['本版修正位置'] = str(stats['applied'])


def progress_bar(done, total):
    filled = min(19, round(20 * done / total)) if done < total else 20
    percent = min(99.99, 100 * done / total) if done < total else 100
    return '`' + '█' * filled + '░' * (20 - filled) + f'` **{percent:.2f}%**'


def applied_positions():
    """Count game positions separately from review tasks and repeated decisions."""
    def load(path):
        positions = {}
        with path.open(encoding='utf8', newline='') as f:
            for row in csv.DictReader(f):
                key = row['chapter'], int(row['seq']), int(row['index'])
                if key in positions or row['old'] == row['new']:
                    raise ValueError(f'{path.name} 重复位置或无效改音 {key}')
                positions[key] = row
        return positions

    first, second = load(APPLIED), load(SECOND_APPLIED)
    shared = first.keys() & second.keys()
    for key in shared:
        a, b = first[key], second[key]
        if (a['id'], a['new']) != (b['id'], b['old']):
            raise ValueError(f'两轮位置表无法衔接 {key}')
    return len(first), len(second), len(shared)


def report(rows, batches, archived=None, second=None):
    archived = archived or {}
    second = second or {}
    totals = Counter()
    owners = defaultdict(Counter)
    if batches.keys() & archived.keys():
        raise ValueError('同一批次不能同时按正式结果和归档计数')
    first = batches | archived
    for key, stats in first.items():
        totals.update(stats)
        owner = rows[key].get('初审方或拟初审方') or '未登记'
        owners[owner].update(stats)
    count = sum(totals[d] for d in DECISIONS)
    total = sum(int(row['条数']) for row in rows.values())
    extra = sum(stats[d] for stats in archived.values() for d in DECISIONS)
    compared = sum(second.values(), Counter())
    done = sum(compared[d] for d in DECISIONS)
    source = jobs.ruby_index()['entries'].values()
    readings = [entry for entry in source if entry['kind'] == '原作读音']
    restored = sum(entry['protected'] == 0 for entry in readings)
    n1, n2, overlap = applied_positions()
    lines = [
        '## 注音校对进度',
        '',
        '| 轮次 | 已完成任务 | 已完成批次 | 任务完成率 |',
        '|---|---:|---:|---:|',
        f'| [第一轮 AI 精校](proofreading/round1/assignments.csv) | {count:,} / {total:,} | {len(first):,} / {len(rows):,} | {progress_bar(count, total)} |',
        f'| [第二轮 AI 精校](proofreading/round2/assignments.csv) | {done:,} / {total:,} | {len(second):,} / {len(rows):,} | {progress_bar(done, total)} |',
        '',
        (f"已对照 {done:,} 条，两轮读音一致 {compared['一致']:,} 条，分歧 {compared['分歧']:,} 条，任一轮存疑 {compared['存疑']:,} 条。"
         if done else '第二轮暂未收录完整批次。进度按通过校验的整批结果统计。'),
        '',
        '### 游戏字幕实际采用的修正',
        '',
        f'两轮共修正 **{n1+n2-overlap:,} 个不同位置**。[第一轮](readings/round1.csv)修正 {n1:,} 处，'
        f'[第二轮](readings/round2.csv)修正 {n2:,} 处，其中 {overlap:,} 处是对第一轮的再次调整。',
        '',
        f'保留原作指定的 {len(readings)} 处读音（含补回的 {restored} 处）和 {len(source)-len(readings)} 处数字标记。',
        '',
        '<details>',
        '<summary>查看第一轮 AI 精校的分工和判断统计</summary>',
        '',
        f'已完成的 {count:,} 条任务中，{count-extra:,} 条取自[正式结果](proofreading/round1/results/)，'
        f'{extra:,} 条 K 类任务取自[初审归档](proofreading/round1/archive/)。两部分均计入下表，也都参加第二轮复核。',
        '',
        '| 初审归属 | 已完成任务 | 保留 | 建议改音 | 存疑 |',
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
        '按任务 ID 计数，存疑表示已完成判断、读音仍待确认。',
        '',
        '</details>',
    ])
    return '\n'.join(lines)


def replace_section(text, body):
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) >= text.index(END):
        raise ValueError('README 的进度区标记缺失、重复或顺序错误')
    return text.split(START)[0] + START + '\n' + body + '\n' + END + text.split(END)[1]


def run(write, base):
    guard_ruby()
    rows = read_ledger()
    names, confirmed = glossary(jobs.read(ROOT/'GLOSSARY.md'))
    unmatched = set(confirmed)
    round_rows = second_ledger()
    submitted = second_files()
    archived = {}
    second = {}
    batches = {}
    conflicts = []
    with APPLIED.open(encoding='utf8', newline='') as f:
        applied = Counter(r['id'] for r in csv.DictReader(f))

    def collect(key, items, checked, *, archive=False):
        stats, warnings = measure(items, checked, names, confirmed)
        unmatched.difference_update(checked)
        stats['applied'] = sum(applied.pop(uid, 0) for uid in checked)
        if archive:
            archived[key] = stats
        else:
            batches[key] = stats
            conflicts.extend(('round1/results', key, line) for line in warnings)
        if key in submitted:
            answers = review.read_batch(key, review.candidates(items, checked))
            stats, warnings = measure(items, answers, names, confirmed)
            stats.update(review.category(checked[uid], answer) for uid, answer in answers.items())
            second[key] = stats
            conflicts.extend(('round2/results', key, line) for line in warnings)

    jobs.verify(on_result=collect, on_archive=lambda *args: collect(*args, archive=True))
    if unmatched:
        raise ValueError('同形异读表含未知任务 ID ' + ', '.join(sorted(unmatched)))
    if applied:
        raise ValueError('位置修正表含未知任务 ID ' + next(iter(applied)))
    if batches.keys() | archived.keys() != jobs.batches.keys():
        raise ValueError('第一轮基线不完整')
    lost = {k for k, row in round_rows.items() if row['状态'] == '已合入'} - submitted
    missing = {k for k, row in rows.items() if row['状态'] == '已合入'} - batches.keys()
    changed = set()
    if base:
        if not re.fullmatch('[0-9a-f]{40}', base):
            raise ValueError('基准提交格式错误')
        changes = git('diff', '--name-status', '-M100%', base, '--', 'proofreading')
        changed = check_changes(changed_paths(changes))
        before = git('ls-tree', '-r', '--name-only', base, '--', 'proofreading/round2/results')
        lost.update({Path(f).stem[7:] for f in before.splitlines() if f.endswith('.jsonl')} - submitted)
    if lost:
        raise ValueError('第二轮已收录结果缺失 ' + ', '.join(sorted(lost)))
    if missing:
        raise ValueError('已收录结果缺失 ' + ', '.join(sorted(missing)))
    for folder, key, line in conflicts[:25]:
        print(f'::warning file=proofreading/{folder}/review-{key}.jsonl,line={line}::专名表读音不同，请核实指代和语境')
    body = report(rows, batches, archived, second)
    new_readme = replace_section(README.read_text(encoding='utf-8'), body)
    print(body)
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as f:
            title = '合并预览' if os.getenv('GITHUB_EVENT_NAME') == 'pull_request' else '当前版本'
            f.write(f'{title} · 专名读音待核对 {len(conflicts)} 处\n\n{body}\n')
            if changed:
                f.write('\n### 本次提交的第二轮结果\n\n| 批次 | 一致 | 分歧 | 任一轮存疑 |\n|---|---:|---:|---:|\n')
                for key in sorted(changed & second.keys()):
                    stats = second[key]
                    f.write(f"| {key} | {stats['一致']} | {stats['分歧']} | {stats['存疑']} |\n")
    if not write:
        return
    if git('status','--porcelain','--','proofreading/round1/results','proofreading/round2/results'):
        raise ValueError('请先提交校对结果，再生成进度')
    for key, stats in batches.items():
        apply_counts(rows[key], stats)
    for key, stats in archived.items():
        apply_counts(rows[key], stats, archive=True)
    revisions = history('proofreading/round2/results')
    for key, row in round_rows.items():
        update_second(row, second.get(key), revisions.get(key))
    for path, data in [(README, new_readme.encode()), (LEDGER, csv_bytes(rows)),
                       (SECOND_LEDGER, csv_bytes(round_rows))]:
        if data != path.read_bytes():
            path.write_bytes(data)


def csv_bytes(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(next(iter(rows.values()))), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows.values())
    return buf.getvalue().encode('utf-8-sig')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true', help='更新 README 进度区及批次表')
    mode.add_argument('--base', help='检查 PR 是否删除已有结果，指定基准提交')
    args = parser.parse_args()
    try:
        run(args.write, args.base)
    except jobs.OriginalRubyError as error:
        print('::error title=原作注音保护::' + str(error).replace('%','%25').replace('\r','%0D').replace('\n','%0A'))
        sys.exit(1)
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(str(error))
