"""First pass on top of dual.gz. No retokenization and no edits to authored ruby."""
import re, gzip, json, functools, collections, sys
from pathlib import Path
base=Path(__file__).resolve().parent
from pykakasi import kakasi
kka=kakasi()
@functools.lru_cache(None)
def roma(h):
    return ''.join(x['hepburn'] for x in kka.convert(h)).lower()
mark=re.compile(r'\[([^|]+)\|([^/]+)/([^\]]+)\]')
def plain(t):return mark.sub(r'\1',t)
def tag(w,y):
    a=roma(y)
    assert re.fullmatch("[a-z'-]+",a),(w,y,a)
    return '['+w+'|'+a+'/'+y+']'
rules={}
def add(kind,words):
    for item in words.split():
        w,y=item.split('=')
        assert w not in rules
        rules[w]=(kind,y)
add('names', '''開桜=かいおう 末次=すえつぐ 峰城祭=ほうじょうさい 峰城大付=ほうじょうだいふ
小木曽家=おぎそけ 冬馬家=とうまけ 北原家=きたはらけ 友近家=ともちかけ''')
add('compounds','''不時着=ふじちゃく 電話口=でんわぐち 通用口=つうようぐち 昇降口=しょうこうぐち
学園祭=がくえんさい 宇宙人=うちゅうじん 一宿一飯=いっしゅくいっぱん
一昨日=おととい 一挙手=いっきょしゅ 一投足=いっとうそく 一生懸命=いっしょうけんめい
上目遣=うわめづか 部屋中=へやじゅう 体中=からだじゅう 身体中=からだじゅう
日本中=にほんじゅう 世界中=せかいじゅう 一晩中=ひとばんじゅう 一日中=いちにちじゅう
一年中=いちねんじゅう 家中=いえじゅう 学校中=がっこうじゅう 町中=まちじゅう
一週間=いっしゅうかん 一泊=いっぱく 一発=いっぱつ 一歩=いっぽ 一杯=いっぱい
一個=いっこ 一本=いっぽん 一冊=いっさつ 一曲=いっきょく 一軒=いっけん
一匹=いっぴき 一件=いっけん 一点=いってん 一組=ひとくみ 一通=いっつう
一階=いっかい 三階=さんがい 三杯=さんばい 三本=さんぼん 六本=ろっぽん
六個=ろっこ 六回=ろっかい 六階=ろっかい 八回=はっかい 一箇所=いっかしょ
四人=よにん 四日=よっか 四日間=よっかかん 五日=いつか 六日=むいか
七日=なのか 八日=ようか 九日=ここのか 十日=とおか 十四日=じゅうよっか
二十日=はつか 二十歳=はたち 三百=さんびゃく 六百=ろっぴゃく 八百=はっぴゃく
三千=さんぜん 八千=はっせん 一時半=いちじはん 四時=よじ 四時間=よじかん
九時=くじ 九時間=くじかん 七時=しちじ 四月=しがつ 七月=しちがつ 九月=くがつ
１０万=じゅうまん ２０万=にじゅうまん ３５０万=さんびゃくごじゅうまん
１０分=じゅっぷん ２０分=にじゅっぷん ３０分=さんじゅっぷん ４０分=よんじゅっぷん
５０分=ごじゅっぷん ６０分=ろくじゅっぷん ９０分=きゅうじゅっぷん
１分=いっぷん ３分=さんぷん ４分=よんぷん ６分=ろっぷん ８分=はっぷん
１回=いっかい １本=いっぽん ３本=さんぼん １週間=いっしゅうかん
２日=ふつか ３日=みっか ４日=よっか ５日=いつか ６日=むいか ７日=なのか ８日=ようか ９日=ここのか
１０日=とおか １４日=じゅうよっか ２０日=はつか ２４日=にじゅうよっか
２５日=にじゅうごにち ２６日=にじゅうろくにち ２８日=にじゅうはちにち
４月=しがつ ７月=しちがつ ９月=くがつ ４人=よにん ４時=よじ ７時=しちじ ９時=くじ
１４時=じゅうよじ １９時=じゅうくじ ２４時=にじゅうよじ''')
# Match only complete annotation spans. Fixed expressions are not allowed to
# split longer words or overwrite explicit story readings.
numbers='０１２３４５６７８９〇一二三四五六七八九十百千万'
prefixes=tuple('北原 孝宏 春希 小木曽 武也 飯塚 友近 松川 本田 早坂 下田 親志'.split())
dori=tuple('予想 元 予定 言葉 約束 普段 額面 想像 公約 指摘 計画 昔 宣言 定刻 期待 教科書 指示 譜面 文字 予告 期限 思惑 計算 名前 予測 中身 地図 字面 命令 台本 幻想 解釈 納期 順序 希望 規則 期日 注文 要求 望み 時間'.split())
formal=re.compile(r'ござい|申し上げ|申します|伺い|伺わ|担当|失礼いた|おります|いただきます|参りま|承っ|存じ|弊社|当社|頂きます|いただく|同窓会|お客様|私、北原|私、開桜|私ども|恐れ入り|ご来賓|ご紹介|私共|私め|私、峰城|よろしくお願い')
add('standard','''明後日=あさって 一昨年=おととし 数百=すうひゃく''')
special=('十分間','一回','一月','二月','三月','三十分','二十分','十分','一分','三分','六分','八分','数分','十回','君','方','私','何','通','他','中')
pat=re.compile('|'.join(map(re.escape,sorted(list(rules)+list(special),key=len,reverse=True))))
def rule(word,before,after,prior,full):
    if word[0] in numbers and before and before[-1] in numbers:return
    if word!='十分' and word.endswith('分') and (after.startswith('の') and re.match('[０-９一二三四五六七八九十半]',after[1:]) or prior.endswith('ぶん')):return
    if word in ('一通','一回') and after.startswith(('り','す','し','っ','る','ら','れ','まわ')):return
    if word=='一組' and before.endswith(('年','第')):return
    if word=='一発' and after.startswith('目') and before.endswith('第'):return
    if word in ('町中','家中','体中') and before.endswith(('演','立','団','作','集','劇','整','身')):return
    if word=='峰城大付' and after.startswith('属'):return
    if word=='一歩' and before.endswith('第'):return
    if word=='十分間':
        if after.startswith(('に合','にあ')):return 'split', 'じゅうぶん+ま'
        return 'duration','じゅっぷんかん'
    if word=='十分':
        if after.startswith(('映画','信じ','役に','に高','にわか')) or before.endswith('ＯＫ、'):return 'common','じゅうぶん'
        if before.endswith(('数','駅まで','残り','徒歩','歩いて')) or after.startswith(('ぶり','ほど','も早く','もしないうち')):return 'duration','じゅっぷん'
        if prior!='じゅうふん':return
    if word in rules:return rules[word]
    if word=='一回':return 'compounds','いっかい'
    if word=='一月' and not after.startswith(('に、なった','の中旬','の下旬','の上旬')):
        return 'duration','ひとつき'
    if word=='二月' and (before.endswith(('ここ','たったの','入学して')) or after.startswith('後、')):return 'duration','ふたつき'
    if word=='三月' and before.endswith('脚本'):return 'duration','みつき'
    if word in ('二月','三月') and after.startswith(('前','ほど','足らず','切っ','もない','って長','ぶり')):
        return 'duration',('ふたつき' if word=='二月' else 'みつき')
    if word=='君' and before.endswith(prefixes):return 'names','くん'
    if word=='方':
        if before.endswith(('お迎えの','この','あの','その')) and after.startswith(('見えられ','はどなた','のお名前','をご紹介','でいらっしゃ')):return 'common','かた'
        if before.endswith(('先生','先輩','皆様','ご来賓の','お客様')):return 'common','がた'
    if word=='通' and after.startswith('り') and before.endswith(dori) and prior=='とお':return 'compounds','どお'
    if word=='私' and prior=='わたくし' and not formal.search(full) and not after.startswith(('ども','共','め','儀','事','的','用','服','立','学','生活','有','設')):
        return 'standard','わたし'
    if word=='何' and prior=='なん':
        if after.startswith(('を','が','より','一つ','一人','ひとつ','に','から','かを','かが','かの','かしら','かあ','かに','かと','かしな','かある','かや','しに','して','やって','する','言っ','言う','言い','言わ','考え','思っ','食べ','飲ん','聞い','探し','書い','買っ','見て','着て','笑っ','怒っ','歌っ','読ん','気な')):
            if not after.startswith(('にち','にん','にょ','にも','かとい','かと言','かしら？')):return 'common','なに'
        if after.startswith('も') and not after.startswith(('も…','も、','も？','も」','もっ','もぉ','も！')):return 'standard','なに'
    if word=='他' and prior=='た' and after.startswith(('に','の','は','と','を','が')) and not before.endswith(('その','自','排','名','利')):return 'standard','ほか'
    if word=='中' and prior=='ちゅう' and before.endswith(('一日','一晩','今週','今年','今月','一夜','部屋','身体','世界','日本','学校')):return 'compounds','じゅう'
    if word in ('三十分','二十分','一分','三分','六分','八分','数分','十分','十回'):
        if word=='十分' and prior!='じゅうふん':return
        if word=='十回' and after.startswith('り'):return
        if after.startswith(('の一','の二','の三')):return
        return 'duration',dict(三十分='さんじゅっぷん',二十分='にじゅっぷん',一分='いっぷん',三分='さんぷん',六分='ろっぷん',八分='はっぷん',数分='すうふん',十分='じゅっぷん',十回='じゅっかい')[word]
edits=[]
def protected_ranges(source,text):
    if '<R' not in source:return []
    content=re.sub(r'<[Ww]\d+>|<[FS]\d+','',source)
    if r'\k' not in text:content=content.replace(r'\k','')
    tokens=re.split(r'(<R[^>]*>)',content)
    display='';ranges=[]
    for tok in tokens:
        if tok.startswith('<R'):
            w=tok[2:-1].split('|')[0]
            ranges.append((len(display),len(display)+len(w)))
            display+=w
        else:display+=tok.replace('>','')
    off=len(display)-len(display.lstrip())
    if display.strip()!=text:return [(0,len(text))]
    return [(a-off,b-off) for a,b in ranges]
def refine(value,s,i,source):
    if '[' not in value:return value
    text=plain(value)
    if not pat.search(text):return value
    protected=protected_ranges(source,text)
    positions={}
    pos=0;last=0
    for m in mark.finditer(value):
        pos+=m.start()-last
        positions[pos]=(m,pos+len(m[1]))
        last=m.end();pos+=len(m[1])
    replaced=[];end=0
    for m in pat.finditer(text):
        a,b=m.span()
        if any(a<end0 and b>start0 for start0,end0 in protected):continue
        w=m[0]
        start=a
        while start<b and text[start] in '０１２３４５６７８９' and start not in positions:start+=1
        if start not in positions:continue
        x=positions[start][0].start()-(start-a)
        if x<end:continue
        buf='';j=start
        while j<b and j in positions:
            tag0,j=positions[j];buf+=tag0[3]
        if j!=b:continue
        y=tag0.end()
        choice=rule(w,text[:a],text[b:],buf,text)
        if not choice or choice[1]==buf:continue
        kind,kana=choice
        if kind=='split':new=tag('十分','じゅうぶん')+tag('間','ま')
        else:new=tag(w,kana)
        replaced.extend([value[end:x],new]);end=y
        edits.append((s,i,kind,w,buf,kana,text[max(0,a-6):b+6]))
    replaced.append(value[end:])
    result=''.join(replaced)
    assert plain(result)==text,(s,i,value,result)
    return result
def main():
    raw=json.loads((base/'raw.json').read_text('utf8'))
    prev=''
    changes=0
    with gzip.open(base/'dual.gz','rt',encoding='utf8') as rows,gzip.open(base/'stage1.gz','wt',encoding='utf8',compresslevel=5) as out:
        for line,(ch,seq,mode,cn0,source) in zip(rows,raw,strict=True):
            s,i,cn,value=line.rstrip('\n').split('\t')
            assert (s,int(i))==(ch,seq)
            if not mode:source=prev+source
            prev=source
            corrected=refine(value,s,i,source)
            changes+=value!=corrected
            out.write('\t'.join((s,i,cn,corrected))+'\n')
    print('rows',changes,'adjustments',len(edits),collections.Counter(row[2] for row in edits))
    stats=collections.Counter((w,a,b) for _,_,_,w,a,b,_ in edits)
    print('changes',len(stats),stats.most_common(10))
    (base/'stage1-review.json').write_text(json.dumps(edits,ensure_ascii=False),'utf8')
if __name__=='__main__':main()
