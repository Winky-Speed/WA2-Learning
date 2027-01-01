"""Synthetic fixtures only. No game data or tokenizer needed."""
import unittest

from tools import katakana as k


class KatakanaTests(unittest.TestCase):
    def test_tags_and_line_breaks(self):
        text, tags = k.clean(r'<F14ピ<W10>アノ>\n<R音|ノート>\k<Rバンド|それ>')
        self.assertEqual(text, 'ピアノ\n音バンド')
        self.assertEqual(tags, [[4,5,'音','ノート'],[5,8,'バンド','それ']])
        self.assertEqual([text[a:b] for a,b in k.spans(text)], ['ピアノ','バンド'])

    def test_spelling(self):
        s = 'なー ﾋﾟｱﾉ オープン・カフェ。'
        tokens = [s[a:b] for a,b in k.spans(s)]
        self.assertEqual(tokens,['ﾋﾟｱﾉ','オープン・カフェ'])
        grouped = k.inventory([dict(surface=w) for w in tokens+['ピアノ']])
        self.assertEqual((grouped[0][0],len(grouped[0][1])),('ピアノ',2))

    def test_pages_and_variants(self):
        a = {('X',0):'あ',('X',1):'ギター',('X',2):r'ギター\k<Rギター|これ>',('Y',0):'い'}
        b = {**a, ('X',0):'う'}
        pages = k.groups([(ch,n,int(n!=2),'',t) for (ch,n),t in a.items()])
        info = {'a':{},'b':{}}
        rows, tags = k.extract({'a':a,'b':b},pages,info)
        self.assertEqual(len(rows),2)
        self.assertEqual(len(tags),1)
        self.assertEqual([r['versions']['a']['seq'] for r in rows],[1,2])
        self.assertEqual([bool(r['original']) for r in rows],[False,True])
        self.assertEqual([c['prev'] for c in k.contexts(rows[0])],['あ','う'])
        self.assertFalse(rows[0]['versions']['a']['next'])
        self.assertEqual(info['a']['locked'],1)

    def test_conflicts(self):
        with self.assertRaises(ValueError):
            k.groups([('X',1,0,'','')])
        with self.assertRaises(ValueError):
            k.page_parts([1,2],{1:'ピアノ',2:'ギター'})
        with self.assertRaises(ValueError):
            k.clean('<M9>ギター')
