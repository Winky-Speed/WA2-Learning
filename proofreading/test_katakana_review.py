"""Check handoff constraints with synthetic inputs, no local game files."""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from proofreading.katakana import review as r


def case(n, **changes):
    row=dict(uid=str(n),term='term',word='ロック',position=str(n),versions=['ckgal'],
             kana_len=3,original=[],masked=False)
    return {**row, **changes}


class ReviewCases(unittest.TestCase):
    def test_repository_snapshot_and_submitted_batches(self):
        cat=r.catalog()
        self.assertEqual(cat.pop('snapshot'),'ae9d3c4352058c3a')
        self.assertEqual(hashlib.sha256(r.encode([cat]).rstrip()).hexdigest()[:16],'ae9d3c4352058c3a')
        self.assertEqual({p.stem for p in (r.ROOT/'tasks').glob('*.jsonl')},set(cat['batches']))
        with patch('sys.stdout',new=io.StringIO()):
            files=r.inspect('all',strict=True,partial=True)
            for batch in {p.parent.name for p in files}:
                r.inspect(batch,strict=True)

    def test_incomplete_and_unknown_pages(self):
        with tempfile.TemporaryDirectory() as tmp, patch('sys.stdout',new=io.StringIO()):
            folder=Path(tmp)
            page=[case(1)]
            q=[('A01-001',page,folder/'A01'/'page.jsonl')]
            with patch.object(r,'queue',return_value=q), patch.object(r,'RESULTS',folder):
                self.assertEqual(r.inspect('all',True,True),set())
                with self.assertRaisesRegex(ValueError,'尚有'):
                    r.inspect('all',True)
                (folder/'unexpected.jsonl').write_text('{}')
                with self.assertRaisesRegex(ValueError,'未知结果页'):
                    r.inspect('all',True,True)

    def test_split_senses_and_group(self):
        rows=r.parse([case(1),case(2),case(3)],[
            '1,3|Y|借词|英语|lock|锁|两处都是给门上锁',
            '2|Y|借词|英语|on the rocks|加冰|客人在点加冰的酒'])
        self.assertEqual([a['origin_len'] for a in rows],[4,12,4])
        self.assertEqual(rows[1]['ratio'],4)
        self.assertEqual(rows[0]['ratio'],1.3333)

    def test_lengths_and_uncertainty(self):
        row=r.parse([case(1)],['1|U|专名|-|-|-|前后未给正式名称'])[0]
        self.assertIsNone(row['ratio'])
        self.assertIsNone(row['origin_len'])
        self.assertEqual(row['confidence'],'unsure')
        word=r.parse([case(2)],['1|N|借词|葡萄牙语|pa\u0303o|面包|此处保留原作读音'])[0]
        self.assertEqual(word['origin_len'],3)

    def test_rejections(self):
        line='1|Y|借词|英语|rock|摇滚乐|前后是音乐风格'
        for page,lines in [
            ([case(1,original=[[0,3,'ロック','これ']])],[line]),
            ([case(1,masked=True)],[line]),
            ([case(1),case(2)],[line]),
            ([case(1)],[line,line]),
            ([case(1),case(2,term='other')],['1-2'+line[1:]]),
            ([case(1)],[line.replace('rock','-')]),
            ([case(1)],[line.replace('摇滚乐','-')]),
        ]:
            with self.assertRaises(ValueError):
                r.parse(page,lines)

    def test_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'a.jsonl'
            q=[('abc',[case(1)],f)]
            with patch.object(r,'queue',return_value=q), patch('sys.stdout',new=io.StringIO()):
                with patch('sys.stdin',new=io.StringIO('1|U|专名|-|-|-|无法确定正式名称')):
                    r.next_page('A','abc')
                with self.assertRaises(ValueError):
                    r.next_page('A','abc')
            self.assertEqual(r.checked(f,q[0][1])[0]['decision'],'unsure')
            data=json.loads(f.read_bytes())
            data['ratio']=1
            f.write_bytes(r.encode([data]))
            with self.assertRaises(ValueError):
                r.checked(f,q[0][1])
