"""Second-pass tests use synthetic answers only in a temporary checkout."""
from collections import Counter
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import jobs
import progress as ci
from round2 import review


class RoundTwo(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.work = self.root / 'round2'
        (self.work / 'results').mkdir(parents=True)
        for name in ('check.py', 'jobs.py', 'catalog.json', 'ruby.json', 'context/sha256.json',
                     'queue/K100.jsonl', 'context/K100.jsonl', 'round2/review.py'):
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            shutil.copy(jobs.ROOT / name, path)
        self.path = self.work / 'results/review-K100.jsonl'

    def cli(self, action, data='', ok=True, options=()):
        run = subprocess.run([sys.executable, '-B', '-X', 'utf8', 'review.py', action, 'K100', *options],
                             input=data, encoding='utf8', capture_output=True, cwd=self.work)
        self.assertEqual(run.returncode == 0, ok, run.stderr)
        return run.stdout if ok else run.stderr

    def test_text_and_answer_file(self):
        shutil.copytree(jobs.ROOT/'round1/archive', self.root/'round1/archive')
        text = self.cli('next', options=['--text'])
        page = [json.loads(line) for line in self.cli('next').splitlines()]
        for row in page:
            for value in [row['pos'], row['id'], row['context'], row['first']['reason']]:
                self.assertIn(value, text)
        file = self.work/'answers.txt'
        opts = ['--answers', file.name, '--text']
        original = self.path.read_bytes()
        file.write_text('K100-1 K 只有一条测试答案', encoding='utf8')
        self.cli('save', options=opts, ok=False)
        self.assertEqual(self.path.read_bytes(), original)
        file.write_text('\n'.join(x['pos']+' K 合成测试的语境依据' for x in page), encoding='utf-8-sig')
        self.assertIn('K100-21', self.cli('save', options=opts))
        updated = self.path.read_bytes()
        self.cli('save', options=opts, ok=False)
        self.assertEqual(self.path.read_bytes(), updated)
        self.assertIn('K100-21', self.cli('next', options=['--text']))

    def test_archive_resume_and_compare(self):
        shutil.copytree(jobs.ROOT/'round1/archive', self.root/'round1/archive')
        first = jobs.archive()
        for size in (20, 20, 5):
            raw = self.cli('next')
            self.assertEqual(raw, self.cli('next'))
            page = [json.loads(s) for s in raw.splitlines()]
            self.assertEqual(len(page), size)
            self.assertEqual(set(page[0]), {'pos','id','target','old','prev','context','next','count',
                                            'first','original_ruby'})
            for task in page:
                self.assertEqual(task['first'], first[task['id']])
            lines = [row['pos']+' K 合成的语境判断测试' for row in page]
            if page[0]['pos'] == 'K100-1':
                before = self.path.read_bytes()
                for bad in (lines[1:], lines[::-1], ['K100-1 K 正确']+lines[1:],
                            ['K100-1 '+page[0]['old']+' 重复原读音']+lines[1:]):
                    self.cli('save', '\n'.join(bad), ok=False)
                    self.assertEqual(before, self.path.read_bytes())
                self.cli('check', ok=False)
                lines[0] = 'K100-1 U 合成的存疑判断测试'
                lines[1] = 'K100-2 '+('あ' if page[1]['old'] != 'あ' else 'い')+' 合成的改音测试'
            self.cli('save', '\n'.join(lines))
        self.assertEqual(self.cli('next'), '')
        self.cli('check')
        self.cli('save', 'K100-1 K 不允许覆盖', ok=False)
        self.assertFalse((self.root / 'round1/results').exists())
        diff = list(map(json.loads, self.cli('compare').splitlines()))
        self.assertEqual([(x['pos'], x['state']) for x in diff], [('K100-1', '存疑'), ('K100-2', '分歧')])
        comparison = self.cli('compare', options=['--text'])
        for row in diff:
            self.assertIn(row['state'], comparison)
            self.assertIn(row['second']['reason'], comparison)

    def test_first_change_accept_or_revert(self):
        items = jobs.review_items('C207', jobs.context_hashes())
        first = review.first_pass('C207', items, {})
        inputs = review.candidates(items, first)
        uid = list(items)[99]
        row = review.question('C207', 100, inputs[uid][0], first[uid])
        self.assertEqual(row['first'], jobs.records(jobs.result('C207'))[99])
        self.assertEqual((row['first']['old'], row['old']), ('あり', 'ある'))
        self.assertIn('【歩】く', row['context'])
        with patch.object(review, 'RESULTS', self.path.parent):
            for token, state in [('K','一致'), ('あり','分歧')]:
                one = {uid: inputs[uid]}
                review.page('C207', one)
                review.save('C207', one, [f'C207-1 {token} 测试认可或退回机器原读音'])
                answer = review.read_batch('C207', one)[uid]
                self.assertEqual(review.category(first[uid], answer), state)
                self.assertEqual(answer['old'], 'ある')
                review.result('C207').unlink()

    def test_original_ruby_is_local(self):
        index = jobs.ruby_index()
        self.assertEqual(len(index['entries']), 220)
        self.assertEqual(sum(e['kind']=='数字' for e in index['entries'].values()), 6)
        task = dict(id='example', target='空港', context='【空港】に空港', prev='', next='')
        self.assertFalse(jobs.ruby_marks(task))
        ref = next(k for k,e in index['entries'].items() if e['text']=='空港' and e['ruby']=='ここ')
        with patch.dict(index['links'], example=[['context',5,ref,0,2]]):
            self.assertEqual(jobs.display_task(task)['context'], '【空港】に空港《原作·ここ》')
        with patch.dict(index['links'], example=[['context',1,ref,0,2]]):
            with self.assertRaises(ValueError):
                jobs.ruby_marks(task)

    def test_only_exact_move_allowed(self):
        record = 'R100\tproofreading/results/test.jsonl\tproofreading/round1/results/test.jsonl'
        self.assertFalse(ci.check_changes(ci.changed_paths(record)))
        for bad in [record.replace('100','099'), record.replace('round1','round2')]:
            with self.assertRaises(ValueError):
                ci.check_changes(ci.changed_paths(bad))

    def test_locked_index(self):
        path = self.root / 'ruby.json'
        original = jobs.read(path)
        ref = '1001/2/1'
        uid = 'C-78e76022b7ff9bc8'
        with patch.object(ci, 'ROOT', self.root), patch.object(ci, 'git', return_value=original):
            ci.guard_ruby()
            for edit in ('reading', 'remove', 'map', 'number'):
                data = json.loads(original)
                message = '空港.*ここ.*原作给定注音，不可修改.*1001/2/1'
                if edit == 'reading':
                    data['entries'][ref]['ruby'] = 'くうこう'
                elif edit == 'remove':
                    del data['entries'][ref]
                elif edit == 'map':
                    del data['links'][uid]
                    message += '.*' + uid
                else:
                    data['entries']['3011/230/1']['ruby'] = 'きゅう'
                    message = '苦.*９.*原作给定标记，不可修改'
                path.write_text(json.dumps(data), encoding='utf8')
                with self.assertRaisesRegex(jobs.OriginalRubyError, message):
                    ci.guard_ruby()
            path.unlink()
            with self.assertRaises(jobs.OriginalRubyError):
                ci.guard_ruby()

    def test_nearby_target_stays_editable(self):
        uid = 'C-78e76022b7ff9bc8'
        items = jobs.review_items('C140', jobs.context_hashes())
        self.assertEqual(items[uid][0]['target'], '着')
        self.assertEqual(jobs.ruby_marks(items[uid][0])[0]['text'], '空港')
        with patch.object(review, 'RESULTS', self.path.parent):
            row = dict(id=uid, old='つ', decision='change', new='き', reason='仅测试相邻目标可编辑')
            self.path.write_text(json.dumps(row), encoding='utf8')
            self.assertEqual(review.read_batch('K100', {uid:items[uid]})[uid]['new'], 'き')
            row['id'] = '1001/2/1'
            self.path.write_text(json.dumps(row), encoding='utf8')
            with self.assertRaisesRegex(jobs.OriginalRubyError, '空港.*ここ.*不可修改'):
                review.read_batch('K100', {uid:items[uid]})

    def test_file_rules(self):
        with patch.object(review, 'RESULTS', self.path.parent):
            self.assertFalse(ci.second_files())
            self.path.touch()
            self.assertEqual(ci.second_files(), {'K100'})
            self.path.with_name('review-X999.jsonl').touch()
            with self.assertRaises(ValueError):
                ci.second_files()
        ci.check_changes(['proofreading/round2/results/review-K100.jsonl'])
        for folder in ('deepseek', 'results', 'round1/archive', 'round1/results', 'context', 'queue'):
            with self.assertRaises(ValueError):
                ci.check_changes([f'proofreading/{folder}/test.jsonl'])

    def test_totals_and_owner(self):
        row = {'负责人': '校对者', '模型': '测试模型'}
        ci.update_second(row, None, None)
        self.assertEqual(row['状态'], '已分配')
        stats = Counter(keep=2, change=1, unsure=1, 一致=1, 分歧=1, 存疑=2)
        ci.update_second(row, stats, ('1234567', '2026-12-21'))
        self.assertEqual([row[k] for k in ci.SECOND_COLUMNS[2:]],
                         ['校对者','测试模型','已合入','2','1','1','1','1','2','1234567','2026-12-21'])
        body = ci.report({'K100': {'条数': 4}}, {}, {'K100': Counter(keep=4)}, {'K100': stats})
        self.assertEqual(body.count('100.00%'), 2)
        self.assertIn('任一轮存疑 2 条', body)
        self.assertIn('4 条 K 类任务取自', body)

    def test_comparison(self):
        known = dict(decision='keep', old='い', new='')
        other = dict(decision='change', old='い', new='ゆ')
        unsure = dict(decision='unsure', old='い', new='')
        for left, right, expected in [(known, known, '一致'), (other, other, '一致'),
                                      (known, other, '分歧'), (other, dict(other, new='え'), '分歧'),
                                      (unsure, unsure, '存疑'), (unsure, known, '存疑')]:
            self.assertEqual(review.category(left, right), expected)
            self.assertEqual(review.category(right, left), expected)
