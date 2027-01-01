"""Build the offline katakana review index from three cached, reviewed subtitles.

Run .venv/Scripts/python -X utf8 tools/katakana.py in the repository root.
No game access. The generated context and position index stay in .local/.
"""
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / '.local/katakana'
EDITIONS = ('refined', 'ultimate', 'ckgal')
CONTROL = re.compile(r'<[Ww]\d+>|<[FS]\d+|\\k|>')
TAG = re.compile(r'<R([^|>]+)\|([^>]+)>')
LETTER = re.compile('[ァ-ヺヽヾヿㇰ-ㇿｦ-ﾝ]')
RUN = re.compile('[ァ-ヺヽヾヿㇰ-ㇿｦ-ﾟー]+(?:[・･][ァ-ヺヽヾヿㇰ-ㇿｦ-ﾟー]+)*')


def fmt(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'))


def read_dat(path, accepted):
    blob = path.read_bytes()
    digest = hashlib.sha256(blob).hexdigest()
    if digest not in accepted:
        raise ValueError(f'字幕库与本版校对结果不符 {path}')
    n, size = struct.unpack_from('<II', blob)
    start = 8 + n * 24
    if len(blob) != start + size:
        raise ValueError('字幕库大小异常')
    rows = {}
    for key, i, offset in struct.iter_unpack('<16sII', blob[8:start]):
        pos = start + offset
        for _ in range(2):
            pos = blob.index(b'\0', pos) + 1
        text = blob[pos:blob.index(b'\0', pos)].decode('cp932')
        rows[key.rstrip(b'\0').decode(), i] = text
    if len(rows) != n:
        raise ValueError('字幕库中有重复编号')
    return rows, digest


def clean(raw):
    """Return visible text, retaining hard line boundaries and original ruby intervals."""
    def plain(s):
        return CONTROL.sub('', s).replace(r'\n', '\n')
    s, tags, last = '', [], 0
    for m in TAG.finditer(raw):
        s += plain(raw[last:m.start()])
        word = plain(m[1])
        tags.append([len(s), len(s)+len(word), word, m[2]])
        s += word
        last = m.end()
    s += plain(raw[last:])
    if '<' in s or '\\' in s:
        raise ValueError('存在未处理的控制符')
    return s, tags


def groups(raw):
    """Use script display mode, not matching sentence prefixes, to identify continuations."""
    pages, prev = [], None
    for chapter, seq, mode, _, source in raw:
        key = chapter, seq
        if mode == 1:
            pages.append([])
        elif mode != 0 or prev != (chapter, seq-1):
            raise ValueError(f'续页顺序错误 {key}')
        pages[-1].append(key)
        prev = key
    return pages


def spans(s, boundaries=()):
    # A new continuation can start with kana of its own. Don't fuse it with the
    # preceding word or mark an adjacent unannotated token as protected.
    start = 0
    for stop in sorted({*boundaries, len(s)}):
        for m in RUN.finditer(s, start, stop):
            if LETTER.search(m[0]):
                yield m.start(), m.end()
        start = stop


def page_parts(keys, data):
    parts = []
    for key in keys:
        text, ruby = clean(data[key])
        if parts and not text.startswith(parts[-1][0]):
            raise ValueError(f'续页正文错位 {key}')
        parts.append((text,ruby))
    return parts


def corpus():
    sys.path.insert(0, str(ROOT))
    from src.editions.ckgal.adapter import DATA_SHA, REVISION_DATA_SHA
    from src.editions.refined.adapter import ROUND2_SHA
    from src.editions.ultimate.version import ROUND2_SHA as ULT_SHA
    hashes = ((ROUND2_SHA,), (ULT_SHA,), (DATA_SHA, REVISION_DATA_SHA))
    db, info = {}, {}
    for ed, expected in zip(EDITIONS, hashes, strict=True):
        path = ROOT/'.local'/ed/'work/build/WA2Text.dat'
        db[ed], digest = read_dat(path, expected)
        info[ed] = dict(sha256=digest, records=len(db[ed]))
    raw = json.loads((ROOT/'.local/refined/work/raw.json').read_text('utf8'))
    keys = groups(raw)
    if len(raw) != len(db['refined']) or db['refined'] != db['ultimate'] or not db['ckgal'].keys() <= db['refined'].keys():
        raise ValueError('版本映射变动，需要重新核对')
    for ch, i, mode, _, src in raw:
        if not mode:
            src = db['refined'][ch, i-1] + r'\k' + src
        if db['refined'][ch, i] != src:
            raise ValueError(f'原始分页与字幕库不符 {ch}/{i}')
    return db, keys, info


def extract(db, pages, info):
    # Each edition supplies its own neighboring pages. Only merge matching locations.
    locs, protected = {}, {}
    for ed, data in db.items():
        per_page = []
        for keys in pages:
            if keys[0] not in data:
                if any(k in data for k in keys):
                    raise ValueError('版本缺少续页起点')
                continue
            parts = page_parts(keys, data)
            per_page.append((keys, parts))
        if sum(len(keys) for keys,_ in per_page) != len(data):
            raise ValueError('未覆盖全部记录')
        count, locked, ruby_only, chars = 0, 0, 0, 0
        for j, (keys, parts) in enumerate(per_page):
            ch, first = keys[0]
            text, tags = parts[-1]
            def near(offset):
                n = j+offset
                if 0 <= n < len(per_page) and per_page[n][0][0][0] == ch:
                    return per_page[n][1][-1][0]
                return ''
            for start, end, base, reading in tags:
                if LETTER.search(reading) or LETTER.search(base):
                    pk = (ch,first,start,end,base,reading)
                    protected.setdefault(pk,[]).append(ed)
                    ruby_only += int(not LETTER.search(base))
            covered = 0
            boundaries = {len(t) for t,_ in parts}
            boundaries.update(p for a,b,_,_ in tags for p in (a,b))
            for start,end in spans(text,boundaries):
                surface = text[start:end]
                covered += len(LETTER.findall(surface))
                hit = [tag for tag in tags if tag[0]<end and tag[1]>start]
                seq = next(k[1] for k, (t,_) in zip(keys,parts) if len(t)>=end)
                key = (ch,first,start,end,surface,fmt(hit))
                if key not in locs:
                    locs[key] = dict(chapter=ch,page=first,start=start,end=end,
                                     surface=surface,original=hit,versions={})
                versions = locs[key]['versions']
                # The first appearance and the last cumulative record identify the scope.
                versions[ed] = dict(seq=seq,last=keys[-1][1],prev=near(-1),text=text,next=near(1))
                count += 1
                locked += bool(hit)
            if covered != len(LETTER.findall(text)):
                raise ValueError(f'片假名覆盖不完整 {ch}/{first}')
            chars += covered
        info[ed].update(pages=len(per_page),occurrences=count,locked=locked,
                        ruby_only=ruby_only,letters=chars)
        del per_page
    return list(locs.values()), protected


def inventory(rows):
    by_word = defaultdict(list)
    for row in rows:
        word = unicodedata.normalize('NFKC',row['surface'])
        row['id'] = 'KA-' + hashlib.sha256(word.encode()).hexdigest()[:12]
        by_word[word].append(row)
    if len({v[0]['id'] for v in by_word.values()}) != len(by_word):
        raise ValueError('重复 ID')
    return sorted(by_word.items(),key=lambda p:(-len(p[1]),p[0]))


# Routing hints only. They never approve an origin or write to the renderer.
NAMES = set("""
グッディーズ ウァトス ナイツレコード シャンディ トロイ ナイツ レムリア ヨウコ カズサ エマ ヘレンケラー
ウィーン ヨーロッパ フランス パリ ストラスブール アメリカ ニューヨーク グァム イタリア ドイツ
スペイン ウエストバージニア エレーヌ オーストリア デュプレ ケビン デトロイト ハワイ パトラッシュ
フランツ ロンドン アジア アフリカ アメノウズメ イカロス イギリス エベレスト カナダ キリスト クレタ
サイパン シューベルト シューマン ハリウッド フィレンツェ フェラーリ フランクフルト ブルゴーニュ
プラハ ベートーベン マンハッタン モーツァルト ルーベンス マーティン・フリューゲル フランツ・デュプレ
フランツ・デュプレ・オーケストラ エマ・ベルゲン ケビン・クラウニー オ・ギ・ソ・セ・ツ・ナ
ウィーン・シュヴェヒャート パリ・シェリパンホテル ジェバンニ ジェバンニコンクール インテグラルホテル
スタジオトロイ インペリアルホテル ダイマチビル ナガセショーコ ハーゲン ヨネダコーヒー ホワイトアルバム
サウンドオブディスティニー スモーク・オン・ザ・ウォーター ポールサイモン レインボーブリッジ
""".split())
SHORT = set("""
バイト ゼミ プロ マスコミ コンビニ テレビ エアコン ファミレス パソコン アニメ スマホ メアド
アコギ ギャラ チョコ シンセ リハ ボイトレ カラオケ サラリーマン ワンマン マイペース ライブハウス
ペーパードライバー ガッツポーズ ボールペン カメラマン リクルートスーツ ホワイトデー オケ スノボ
ドタキャン チューハイ コピペ カラオケボックス ワンルーム ヒトカラ ラブラブ キャラ コラボ
ハンカチ バスケ ノーミス セレブ デフォ リスケ レポ リハビリ フリマ プロモ メンテ
アナ ゲー デジカメ コスプレ セクハラ パワハラ コンクリ インフル インフレ ホテルマン
ロケ デパ レジ スト ブラ キャバ メロ サボ サボリ
""".split())
NATIVE = set("""
ウチ コイツ アレ コレ ホン コマ モノ タチ ハマ ノリ バラ アリ オチ キレ イタ ギレ トチ バカ バツ
ブチ ベタ ウケ ゴミ ロク イジ セコ フリ ブッチ ブレ マメ オタク ズル チャラ トンボ ハコ ホラ ボロ
モン イカ イマ カラス ガキ サバ ドブ ドス バッカ アク ウブ カラダ ガタ キッツ ケタ ゲス コイ コク ココ
ゴマ ザラ シロ ハズ ハッパ ヅラ マグレ モロ テンパ ヘコ イチャ マジスッゲー ソンナコトナイデスヨ
バンソウコウ ペーペー アイスルコト アナタハ エイエンニ エゼ オシマイ キズモノ キョド サバミソ
チカイマスカ ツッコ ニホンゴ パチモン マカズサヲ マッズ ウザ ヤバ ムカ キツ マシ ビビ マジ
バレ イチ ガチ コナ カン デカ アヤ ガン グル グー タマ ダダ トリ ドン ヒレ ブリ パク イラ
""".split())
SOUND = set('イライラ カチン ガツン ピッタリ ドキドキ ワクワク キンキラキン グースカ ピーピー ガッチガチ ギリッギリ ビシッ ヤキモキ ドーン'.split())
AMBIGUOUS = set("""
ロック ベース コート ライト クラブ コード ライブ バンド ホール キー ファン ミス コール ソース バス
グラス シート クリア ダイヤ マッチ リング ラップ パス ノート ピッチ ボール ライン レース キス バイト
サイン ホーム ケース パート モデル ストック タイプ タイ ロス ショック レコード メジャー マイナー
""".split())
FRAGMENTS = set('ッキー ックスコーヒー ノートアテ ッチ ファベッ ラゼ ネガレム レガゼ クール・デュ ョコ リーメ トツ ームカ ポン シャ ゼア チー ガー チョ グラスグラス'.split())
LOAN = set("""
アコースティックギター バスタオル ジントニック デジャヴ ギター ピアノ コンサート パーティ コーヒー
アンサンブル ステージ ジンジャエール ナンバーワン フェードアウト ブルーレイ ボイストレーニング
ポートワイン シートベルト ジェットエンジン イエスマン コレクトコール ダブルクリック ダブルスタンダード
パワーアップ ロングショット アルファ バイバイ
""".split())


def category(w, dic):
    if w in NAMES:
        return '专名候选', '核对人物、地名、团体或作品的正式写法'
    if w in FRAGMENTS or len(w)==1 or w.startswith(('ー','ッ','ァ','ィ','ゥ','ェ','ォ','ャ','ュ','ョ')):
        return '边界待查', '单字、断词、语气或多词连写，先看前后文字'
    if w in SHORT:
        return '缩略与和制候选', '区分日语缩略、组合词和实际外语表达'
    if w in NATIVE:
        return '日语表记候选', '可能是日语强调、词干或口语，检查后续假名'
    if w in LOAN or w in AMBIGUOUS:
        return '外来语候选', '核实来源语言及本句用义'
    if w in SOUND or (len(w)>=4 and w[:len(w)//2]*2==w):
        return '拟声拟态与叠词', '叠词或声音、状态描写，结合语境核对'
    entries = list(dic.lookup(w))
    if not entries:
        return '组合或未收录', '词典无整词条目，先核对组合方式与边界'
    if all(m.part_of_speech()[1]=='固有名詞' for m in entries):
        return '专名候选', '词典仅收为专名，需核对实际用法'
    if all(re.search('[ぁ-ゖ一-龯]',m.normalized_form()) for m in entries):
        return '日语表记候选', '词典规范形式含平假名或汉字，需排除借词'
    if any(m.part_of_speech()[0] in ('名詞','形状詞','接頭辞','接尾辞') and
           m.part_of_speech()[1]!='固有名詞' and RUN.fullmatch(m.normalized_form()) for m in entries):
        return '外来语候选', '词典有片假名词条，仍需核实来源与语境'
    return '其他待查', '词性或词形不足以确定类别'


def contexts(row):
    # Keep distinct context when a neighboring record differs across builds.
    groups = {}
    for ed, value in row['versions'].items():
        key = tuple(value[k] for k in ('seq','last','prev','text','next'))
        groups.setdefault(key,[]).append(ed)
    return [dict(versions=eds,seq=q,last=z,prev=p,text=t,next=n)
            for (q,z,p,t,n),eds in groups.items()]


def prepare(words, dic):
    for word, occ in words:
        category_name, hint = category(word,dic)
        versions = Counter(ed for row in occ for ed in row['versions'])
        locked = sum(bool(r['original']) for r in occ)
        meta = dict(id=occ[0]['id'],word=word,group=category_name,hint=hint,
                    count=len(occ),locked=locked,editions=dict(versions),
                    polysemy=word in AMBIGUOUS)
        for row in occ:
            row['contexts'] = contexts(row)
            del row['versions']
            a, b = row['start'], row['end']
            row['masked'] = any('○' in c['text'][max(0,a-1):b+1] for c in row['contexts'])
        meta['masked'] = sum(r['masked'] for r in occ)
        if meta['masked']==len(occ) and category_name!='边界待查':
            meta.update(group='边界待查', hint='所有位置都与伏字相邻，保留原写法，勿推测缺字')
        yield meta, occ


def export(data, info, protected, folder):
    counts = Counter()
    with (folder/'terms.jsonl').open('w',encoding='utf8',newline='\n') as terms, \
         (folder/'positions.jsonl').open('w',encoding='utf8',newline='\n') as positions, \
         (folder/'片假名词表.csv').open('w',encoding='utf-8-sig',newline='') as table:
        csvout = csv.writer(table)
        csvout.writerow(['编号','片假名写法','初筛类别','去重位置','原作保护','紧邻伏字','建议逐处辨义','精修版','终极版','CK 旧版','初筛提示'])
        for m,occ in data:
            counts[m['group']] += 1
            csvout.writerow([m['id'],m['word'],m['group'],m['count'],m['locked'],m['masked'],'是' if m['polysemy'] else '',
                             *(m['editions'].get(ed,0) for ed in EDITIONS),m['hint']])
            terms.write(fmt(m)+'\n')
            for row in occ:
                positions.write(fmt(row)+'\n')
    with (folder/'original.jsonl').open('w',encoding='utf8',newline='\n') as f:
        for (ch,first,a,b,word,reading),eds in protected.items():
            f.write(fmt(dict(chapter=ch,page=first,start=a,end=b,base=word,reading=reading,versions=eds))+'\n')
    stats = dict(editions=info,forms=len(data),groups=dict(counts),
                 positions=sum(m['count'] for m,_ in data),locked=sum(m['locked'] for m,_ in data),
                 masked=sum(m['masked'] for m,_ in data),
                 only_newer=sum('ckgal' not in m['editions'] for m,_ in data),
                 once=sum(m['count']==1 for m,_ in data))
    (folder/'summary.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2)+'\n','utf8')
    return stats


def main():
    from sudachipy import dictionary
    db, keys, info = corpus()
    rows, protected = extract(db,keys,info)
    words = inventory(rows)
    OUT.mkdir(exist_ok=True)
    data = list(prepare(words,dictionary.Dictionary()))
    stats = export(data,info,protected,OUT)
    template = Path(__file__).with_name('katakana.html').read_text('utf8')
    payload = fmt([stats,data]).replace('<', r'\u003c')
    (OUT/'index.html').write_text(template.replace('<!--DATA-->',payload),'utf8')
    print(stats)


if __name__ == '__main__':
    main()
