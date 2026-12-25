"""Reproduce the position-specific original ruby index from local Japanese assets."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re

from context import ROOT, PF, MARK, pages, jobs

RUBY = re.compile(r'<R([^|>]+)\|([^>]+)>')
CTRL = re.compile(r'<[Ww]\d+>|<[FS]\d+')
OUTPUT = PF / 'ruby.json'


def strip_breaks(s):
    return s.replace(r'\n', '').replace(r'\k', '')


def originals(raw, records, texts):
    """Location keys identify source occurrences, even when a continuation repeats one."""
    entries, spans, active = {}, defaultdict(list), {}
    for ch, n, mode, _, source in raw:
        page, _ = records[ch, str(n)]
        if mode:
            active = {}
            parts = ''
        source = CTRL.sub('', source)
        if source.count('<R') != len(RUBY.findall(source)):
            raise ValueError(f'无法解析原作注音 {ch}/{n}')
        end = 0
        for i, m in enumerate(RUBY.finditer(source), 1):
            parts += strip_breaks(source[end:m.start()].replace('>', ''))
            uid = f'{ch}/{n}/{i}'
            word, reading = m.groups()
            entries[uid] = dict(text=word, ruby=reading, kind='数字' if reading.isnumeric() else '原作读音')
            active[uid] = (len(parts), len(parts)+len(word))
            parts += word
            end = m.end()
        parts += strip_breaks(source[end:].replace('>', ''))
        if active:
            page_text = strip_breaks(texts[page][2])
            offset = len(parts)-len(parts.lstrip()) - (len(page_text)-len(page_text.lstrip()))
            if not page_text.strip().startswith(parts.strip()):
                raise ValueError(f'原文与显示页错位 {ch}/{n}')
            spans[page] = [(start-offset, stop-offset, uid) for uid, (start, stop) in active.items()]
    for page, locations in spans.items():
        text = strip_breaks(texts[page][2])
        for start, stop, uid in locations:
            entry = entries[uid]
            if text[start:stop] != entry['text']:
                raise ValueError('原作标注定位异常 ' + uid)
            entry['excerpt'] = text[max(0,start-6):start] + '【'+entry['text']+'】' + text[stop:stop+6]
            entry['protected'] = 0
    return entries, spans


def link(window, spans, field, text, left, right, tail, shift=0):
    """Map visible excerpt characters to the complete original tag, including clipped edges."""
    section = text[left:right]
    start = left + len(section)-len(section.lstrip())
    length = len(section.strip())
    if tail and length > 18:
        start += length-18
        shift += 1  # leading ellipsis
    end = start + min(18, length)
    for a, b, uid in spans:
        lo, hi = max(a,start), min(b,end)
        if lo < hi:
            window.append([field, shift + lo-start, uid, lo-a, hi-lo])


def build(raw, records, texts, coverage):
    entries, spans = originals(raw, records, texts)
    seen, links, counts = set(), {}, Counter()
    protected = set()
    with coverage.open(encoding='utf8', newline='') as f:
        rows = csv.reader(f, delimiter='\t', quoting=csv.QUOTE_NONE)
        next(rows)
        for uid, ch, seq, index, annotation in rows:
            page, value = records[ch, seq]
            first = uid not in seen
            seen.add(uid)
            if not any(i in spans for i in (page-1,page,page+1)):
                if uid == 'protected':
                    raise ValueError(f'保护记录缺少原作位置 {ch}/{seq}')
                continue
            m = list(MARK.finditer(value))[int(index)]
            if m[0] != annotation:
                raise ValueError(f'基线标注不匹配 {ch}/{seq}/{index}')
            start = len(strip_breaks(MARK.sub(r'\1', value[:m.start()])))
            end = start + len(m[1])
            text = strip_breaks(texts[page][2])
            if text[start:end] != m[1]:
                raise ValueError('目标位置不匹配 ' + uid)
            overlap = [ref for a,b,ref in spans.get(page, ()) if a < end and start < b]
            if bool(overlap) != (uid == 'protected'):
                raise ValueError(f'原作保护与任务重叠检查失败 {ch}/{seq}/{index} {uid} {overlap}')
            if overlap:
                protected.add((ch, seq, index))
                for ref in overlap:
                    entries[ref]['protected'] += 1
                continue
            if not first or uid.startswith(('A-', 'B-')):
                continue
            window = []
            if page-1 in spans and texts[page-1][0] == ch:
                prev = strip_breaks(texts[page-1][2])
                link(window, spans[page-1], 'prev', prev, 0, len(prev), True)
            link(window, spans.get(page, ()), 'context', text, 0, start, True)
            shift = min(19, len(text[:start].strip())) + len(m[1]) + 2
            link(window, spans.get(page, ()), 'context', text, end, len(text), False, shift)
            if page+1 in spans and texts[page+1][0] == ch:
                following = strip_breaks(texts[page+1][2])
                link(window, spans[page+1], 'next', following, 0, len(following), False)
            if window:
                links[uid] = window
                counts.update(w[2] for w in window)
    if len(protected) != jobs.catalog['counts']['protected']:
        raise ValueError('与第一阶段保护数量不符')
    print('原作', len(entries), '保护标注', len(protected), '涉及任务', len(links),
          '可见原作位置', len(counts), '片段引用', sum(counts.values()))
    return dict(baseline=jobs.catalog['baseline'], entries=entries, links=links)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, default=ROOT/'.local/refined/work')
    parser.add_argument('--raw', type=Path)
    parser.add_argument('--write', action='store_true')
    options = parser.parse_args()
    raw = json.loads((options.raw or options.work/'raw.json').read_text('utf8'))
    records, texts = pages(options.work, raw=raw)
    data = build(raw, records, texts, ROOT/'.local/coverage.tsv')
    if options.write:
        OUTPUT.write_bytes((json.dumps(data, ensure_ascii=False, indent=2)+'\n').encode('utf8'))
    elif data != json.loads(jobs.read(OUTPUT)):
        raise ValueError('原作注音索引与本地来源不符')
