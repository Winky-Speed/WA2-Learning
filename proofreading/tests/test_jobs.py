"""Smoke tests for the review CLI. All writes use a disposable copy."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class ReviewFlow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        source = Path(__file__).resolve().parents[1]
        for d in ('queue', 'context', 'round1/results'):
            (self.root/d).mkdir(parents=True)
        for name in ('check.py', 'jobs.py', 'catalog.json', 'ruby.json', 'context/sha256.json'):
            shutil.copy(source/name, self.root/name)
        for key in ('C930', 'C931'):
            for d in ('queue', 'context'):
                shutil.copy(source/d/(key+'.jsonl'), self.root/d)
        self.path = self.root/'round1/results/review-C930.jsonl'

    def cli(self, *args, ok=True):
        proc = subprocess.run([sys.executable, '-B', '-X', 'utf8', 'jobs.py', *args],
                              cwd=self.root, capture_output=True, encoding='utf8')
        self.assertEqual(proc.returncode == 0, ok, proc.stderr)
        return proc.stdout if ok else proc.stderr

    def page(self):
        return list(map(json.loads, self.cli('next','C930-C931').splitlines()))

    def save(self, rows):
        self.path.write_text(''.join(json.dumps(r)+'\n' for r in rows), encoding='utf8')

    def test_resume_and_check(self):
        first = self.page()
        self.assertEqual(len(first), 20)
        self.assertEqual(self.page(), first)
        inputs = self.root/'context/C930.jsonl'
        for entry, raw in zip(first, inputs.read_text('utf8').splitlines()):
            cue = json.loads(raw)
            self.assertEqual({k: entry[k] for k in cue}, cue)
        self.assertIn('未完成', self.cli('check', 'C930', ok=False))
        rows = list(map(json.loads, self.path.read_text('utf8').splitlines()))
        rows[0].update(decision='keep',reason='合成测试数据，仅用于验证断点续填。')
        self.save(rows)
        self.assertEqual(self.page()[0], first[1])
        for row in rows[1:]:
            row.update(decision='unsure',reason='合成测试数据，仅用于验证缺少语境时的回填。')
        self.save(rows)
        saved = self.path.read_bytes()
        self.assertEqual(self.page()[0]['id'],
                         json.loads((self.root/'queue/C931.jsonl').read_text('utf8').splitlines()[0])['id'])
        self.assertEqual(saved, self.path.read_bytes())
        self.assertEqual(len(self.cli('context', 'C930', '--unsure').splitlines()), len(rows)-1)
        self.assertIn('合计', self.cli('check', 'C930'))
        self.assertIn('未完成', self.cli('check', 'C930-C931', ok=False))

    def test_reason_and_integrity(self):
        self.page()
        rows = list(map(json.loads, self.path.read_text('utf8').splitlines()))
        for decision, reason in [('keep',''), ('unsure','不确定。'), ('change','读音错误')]:
            rows[0].update(decision=decision, reason=reason, new='あ' if decision=='change' else '')
            self.save(rows)
            self.assertIn(rows[0]['id'], self.cli('next','C930',ok=False))
        (self.root/'context/C931.jsonl').write_text('', encoding='utf8')
        self.assertIn('语境文件已改变', self.cli('next','C931',ok=False))
        self.assertFalse((self.root/'round1/results/review-C931.jsonl').exists())


if __name__ == '__main__':
    unittest.main()
