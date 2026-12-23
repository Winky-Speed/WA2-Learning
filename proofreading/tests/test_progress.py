"""Progress generation must not overwrite editorial decisions."""
from collections import Counter
import hashlib
import unittest

import progress as ci


class ProgressTests(unittest.TestCase):
    def test_small_remainders_are_not_complete(self):
        self.assertNotIn('100.00%', ci.progress_bar(115750, 115751))

    def test_published_round1_positions(self):
        # CI has no game files. Pin the exact table that passed the local build.
        table = ci.APPLIED
        digest = hashlib.sha256(table.read_bytes()).hexdigest()
        self.assertEqual(digest, 'c4fbb5bf6396f50e404264f0832138c6cbb457f7e789db68c0f628e56016d7db',
                         '第一轮 AI 精校位置表已变更，请核实原作注音并重新验证本地构建')

    def test_published_round2_positions(self):
        digest = hashlib.sha256(ci.SECOND_APPLIED.read_bytes()).hexdigest()
        self.assertEqual(digest, '6dd338cc104333e480f74a1c3d64b896ad81487abc8acb496a2b816974400d28',
                         '第二轮 AI 精校位置表已变更，请核实原作注音并重新验证本地构建')
        self.assertEqual(ci.applied_positions(), (3510, 1122, 3))

    def test_section_idempotent(self):
        template = f'before\n{ci.START}\nold\n{ci.END}\nafter'
        result = ci.replace_section(template, 'new')
        self.assertEqual(result, template.replace('old', 'new'))
        self.assertEqual(ci.replace_section(result, 'new'), result)
        for bad in ('', template * 2, ci.END + ci.START):
            with self.assertRaises(ValueError):
                ci.replace_section(bad, 'test')

    def test_ledger_and_names(self):
        names, confirmed = ci.glossary('| 小木曽 | おぎそ | 雪菜 | せつな | link |\n| 峰城 | ほうじょう | 校名 |')
        self.assertEqual(names['雪菜'], 'せつな')
        self.assertEqual(names['峰城'], 'ほうじょう')
        items = {'1': ({'target': '小木曽', 'count': 2}, None),
                 '2': ({'target': '雪菜', 'count': 3}, None)}
        results = {'1': dict(old='おぎそ', new='こぎそ', decision='change'),
                   '2': dict(old='ゆきな', new='', decision='unsure')}
        stats, warnings = ci.measure(items, results, names, confirmed)
        self.assertEqual(warnings, [1])
        self.assertEqual(stats, Counter(change=1, unsure=1, groups=1, positions=2))
        row = {'状态': '已预留', '备注': '手工核对', '复核方': '甲', '结果或归档提交': ''}
        stats['applied'] = 1
        ci.apply_counts(row, stats, ('abcdef0', '2026-12-20'))
        self.assertEqual([row[c] for c in ci.COLUMNS], ['0', '1', '1'])
        self.assertEqual(row['状态'], '已合入')
        self.assertEqual(row['多位置组涉及位置'], '2')
        self.assertEqual(row['本版修正位置'], '1')
        row.update(记录日期='2026-12-21')
        original = row.copy()
        ci.apply_counts(row, stats, ('abcdef0', '2026-12-20'))
        self.assertEqual(row, original)
        self.assertEqual((row['备注'], row['复核方']), ('手工核对', '甲'))

    def test_kiyomizu_in_both_rounds_and_shimizu_elsewhere(self):
        names, confirmed = ci.glossary(ci.jobs.read(ci.ROOT / 'GLOSSARY.md'))
        uid = 'C-a7d30666ff88060b'
        items = ci.jobs.review_items('C232', ci.jobs.context_hashes())
        first = dict(old='しみず', new='きよみず', decision='change')
        second = dict(old='きよみず', new='', decision='keep')
        for result in (first, second):
            self.assertEqual(ci.measure(items, {uid: result}, names, confirmed)[1], [])
        items['person'] = (dict(target='清水', context='【清水】早百合', count=1), None)
        items['other'] = items[uid]
        surname = dict(old='しみず', new='', decision='keep')
        checks = {uid: surname, 'person': first, 'other': first}
        self.assertEqual(ci.measure(items, checks, names, confirmed)[1], [1, 2, 3])
        self.assertEqual(ci.measure(items, {'person': surname}, names, confirmed)[1], [])
        with self.assertRaisesRegex(ValueError, uid):
            ci.measure({uid: items['person']}, {uid: first}, names, confirmed)

    def test_invalid_confirmed_readings(self):
        table = ('| 清水 | しみず | 早百合 | さゆり |\n'
                 '| 任务 ID | 语境片段 | 核定读音 | 依据 |\n'
                 '| --- | --- | --- | --- |\n')
        row = '| test | 【清水】の舞台 | きよみず | 寺名 |\n'
        for bad in (row * 2, row.replace('きよみず', '清水'), row.replace('寺名', '')):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                ci.glossary(table + bad)

    def test_only_present_results_count(self):
        rows = {'C001': {'条数': '2', '初审方或拟初审方': '甲'},
                'K001': {'条数': '2', '初审方或拟初审方': '乙', '状态': '归档'}}
        body = ci.report(rows, {'C001': Counter(keep=1, change=1)})
        self.assertIn('50.00%', body)
        self.assertIn('第一轮 AI 精校', body)
        self.assertIn('| 甲 | 2 | 1 | 1 | 0 |', body)
        self.assertNotIn('乙', body)

    def test_archive_included_once_in_progress_and_owner_totals(self):
        rows = {'C001': {'条数': '2', '初审方或拟初审方': '甲'},
                'K001': {'条数': '1', '初审方或拟初审方': '甲', '备注': '已抽查'}}
        official = {'C001': Counter(change=1, unsure=1)}
        archive = {'K001': Counter(keep=1)}
        ci.apply_counts(rows['K001'], archive['K001'], archive=True)
        self.assertEqual(rows['K001']['备注'], '已抽查')
        self.assertEqual([rows['K001'][k] for k in ci.COLUMNS], ['1', '0', '0'])
        body = ci.report(rows, official, archive)
        self.assertIn('3 / 3 | 2 / 2 | `' + '█'*20 + '` **100.00%**', body)
        self.assertIn('| 甲 | 3 | 1 | 1 | 1 |', body)
        self.assertNotIn('66.67%', body)
        with self.assertRaises(ValueError):
            ci.report(rows, official, official)
