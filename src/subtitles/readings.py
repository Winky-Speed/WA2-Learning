"""Apply reviewed positions to the frozen stage 1 tokenization before packaging."""
import csv
import gzip
import hashlib
import re

from phase1 import mark, plain, roma, tag

BASELINE = '26f34aed4a4d3a01aa58e915cf0fcd6453d07176c1d5eadbcf8c638310c39bde'
RUBY = re.compile(r'<R([^|>]+)\|([^>]+)>')


def reading(word, kana, tail):
    if not kana.endswith('っ'):
        return tag(word, kana)
    # Romanize across a token boundary, e.g. ip + paku for 一 + 拍.
    next_tag = mark.match(tail)
    nxt = next_tag[3] if next_tag else tail[0]
    if len(nxt) == 1 and 'ァ' <= nxt <= 'ヶ':
        nxt = chr(ord(nxt) - 96)
    suffix = roma(nxt)
    combined = roma(kana + nxt)
    assert suffix and combined.endswith(suffix) and suffix[0] in 'kstp'
    prefix = combined[:-len(suffix)]
    assert prefix == roma(kana[:-1]) + suffix[0]
    return f'[{word}|{prefix}/{kana}]'


def authored(source, text):
    """Return exact visible spans, including repeated text on continuation pages."""
    if '<R' not in source:
        return []
    cleaned = re.sub(r'<[Ww]\d+>|<[FS]\d+', '', source)
    cleaned = cleaned.replace(r'\n', '\n').replace(r'\k', '')
    display = ''
    spans = []
    cursor = 0
    for m in RUBY.finditer(cleaned):
        display += cleaned[cursor:m.start()].replace('>', '')
        word, ruby = m.groups()
        spans.append((len(display), len(display)+len(word), word, ruby))
        display += word
        cursor = m.end()
    display += cleaned[cursor:].replace('>', '')
    assert len(spans) == source.count('<R')
    assert display.rstrip('\n') == plain(text).replace('\x01', '').rstrip('\n')
    return spans


def protect(text, spans, changes, key):
    # The original span is authoritative even for words without kanji.
    # Match by visible offset, never by looking up all occurrences of a word.
    offsets = []
    tags = {}
    cursor = 0
    for i, m in enumerate(mark.finditer(text)):
        offsets.extend(j for j in range(cursor, m.start()) if text[j] != '\x01')
        a = len(offsets)
        offsets.extend([None] * len(m[1]))
        tags[i] = (a, len(offsets), m)
        cursor = m.end()
    offsets.extend(j for j in range(cursor, len(text)) if text[j] != '\x01')
    inserts = []
    for start, end, word, ruby in spans:
        overlaps = [i for i, (a, b, _) in tags.items() if a < end and start < b]
        if any(i in changes for i in overlaps):
            raise ValueError(f'{key} {word} 的「{ruby}」是原作给定注音，不可修改')
        if ruby.isnumeric():
            continue
        kana = ''.join(chr(ord(c)-96) if 'ァ' <= c <= 'ヶ' else c for c in ruby)
        if overlaps:
            assert len(overlaps) == 1
            a, b, m = tags[overlaps[0]]
            assert (a, b, m[1], m[3]) == (start, end, word, kana), key
        else:
            x = offsets[start]
            assert text[x:x+len(word)] == word, key
            inserts.append((x, x+len(word), tag(word, kana)))
    return inserts


class ReviewedReadings:
    def __init__(self, folder, baseline=BASELINE):
        with gzip.open(folder/'stage1.gz', 'rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != baseline:
                raise ValueError('第一轮 AI 精校所需的分词基线不匹配')
        self.rows = {}
        self.applied = self.restored = 0
        self.load(folder/'round1.csv', 3510)
        self.load(folder/'round2.csv', 1122)

    def load(self, path, count):
        seen = set()
        with path.open(encoding='utf8', newline='') as f:
            for row in csv.DictReader(f):
                key = row['chapter'], int(row['seq'])
                page = self.rows.setdefault(key, {})
                index = int(row['index'])
                if index < 0 or (key, index) in seen or not re.fullmatch('[ぁ-んー]+', row['new']):
                    raise ValueError(f'无效的精校位置或读音 {key} {index}')
                seen.add((key, index))
                if index in page:
                    previous = page[index]
                    if (previous['id'], previous['new']) != (row['id'], row['old']):
                        raise ValueError(f'两轮读音衔接失败 {key} {index}')
                    row['old'] = previous['old']
                page[index] = row
        assert len(seen) == count, path

    def apply(self, key, text, source):
        changes = self.rows.pop(key, {})
        spans = authored(source, text)
        if not changes and not spans:
            return text
        inserts = protect(text, spans, changes, key) if spans else []
        matches = list(mark.finditer(text))
        edits = [(matches[i].start(), matches[i].end(), row) for i, row in changes.items()]
        result = text
        # Apply right-to-left so later readings are available for gemination.
        for start, end, item in sorted(edits + inserts, reverse=True):
            if isinstance(item, str):
                replacement = item
                self.restored += 1
            else:
                m = mark.fullmatch(text[start:end])
                assert m[3] == item['old'] != item['new'], (key, item['id'])
                word, kana = m[1], item['new']
                prefix = item.get('prefix')
                if prefix:
                    # Group the number with its counter without reindexing later tags.
                    assert not spans and item['prefix_kana'], key
                    if prefix in ('一○', '三○'):
                        i = int(item['index']) - 1
                        assert i >= 0 and i not in changes and matches[i][1] == prefix[0]
                        assert text[matches[i].end():start] == '○'
                        start = matches[i].start()
                    else:
                        assert prefix.isdecimal() and text[:start].endswith(prefix)
                        start -= len(prefix)
                    word = prefix + word
                    kana = item['prefix_kana'] + kana
                replacement = reading(word, kana, result[end:])
                self.applied += 1
            result = result[:start] + replacement + result[end:]
        assert plain(result) == plain(text), key
        return result

    def verify(self):
        assert not self.rows and self.applied == 4629 and self.restored == 19
        print('两轮 AI 精校', self.applied, '处修正，补回原作注音 18 处（含续页共 19 次）')
