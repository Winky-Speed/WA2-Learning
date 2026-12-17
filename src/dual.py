import sys
from pathlib import Path
root=Path(__file__).resolve().parent
from pak import *
from sudachipy import dictionary
from pykakasi import kakasi
import gzip, json, functools, collections

data=json.loads((root/'raw.json').read_text('utf8'))
lex=dictionary.Dictionary().tokenizer()
kka=kakasi()
names={'春希':'ハルキ','雪菜':'セツナ','冬馬':'トウマ','小木曽':'オギソ','北原':'キタハラ','武也':'タケヤ','依緒':'イオ','麻理':'マリ','千晶':'チアキ','小春':'コハル','孝宏':'タカヒロ','曜子':'ヨウコ','峰城':'ホウジョウ','風岡':'カザオカ','飯塚':'イイヅカ','水沢':'ミズサワ','杉浦':'スギウラ','矢田':'ヤダ','朋':'トモ','美代':'ミヨ','伊緒':'イオ','行っ':'イッ','行く':'イク','行け':'イケ','行き':'イキ','行か':'イカ','行こ':'イコ'}
special=re.compile(r'(<R[^>]+>|春希|雪菜|小木曽|冬馬|峰城|武也|依緒|風岡|麻理|千晶|北原|小春|曜子|孝宏|\\k|\\n)')
han=re.compile('[一-龯々ヶ]')
@functools.lru_cache(None)
def rom(kana):
 return ''.join(i['hepburn'] for i in kka.convert(kana)).lower().strip()
def ruby(word,r):
 if not r or not han.search(word):return word
 hira=''.join(chr(ord(ch)-96) if 'ァ'<=ch<='ヶ' else ch for ch in r)
 hira=hira.replace('ゔ','う゛').replace('ゕ','か').replace('ゖ','け')
 r=rom(r)
 return '['+word+'|'+r+'/'+hira+']' if re.fullmatch("[a-z' -]+",r) else word
def kata(c):return chr(ord(c)+96) if 'ぁ'<=c<='ゖ' else c
def reading(text):
 out=''
 parts=list(lex.tokenize(text))
 i=0
 while i<len(parts):
  m=parts[i];i+=1
  word=m.surface()
  if not han.search(word):out+=word;continue
  kana=names.get(word,m.reading_form())
  if word=='今日':kana='キョウ'
  if word=='中' and i>1 and parts[i-2].surface()=='今日':kana='ジュウ'
  if han.search(kana):kana=''.join(p['kana'] for p in kka.convert(word))
  if kana.endswith('ッ') and i<len(parts) and parts[i].surface() in ('た','て','と','たり','たら','ちゃう','ちゃっ','ても','ちゃ','ちゃい','って'):
   word+=parts[i].surface();kana+=parts[i].reading_form();i+=1
   out+=ruby(word,kana);continue
  pre=suf=''
  while word and kana and not han.match(word[0]) and kata(word[0])==kana[0]:
   pre+=word[0];word=word[1:];kana=kana[1:]
  while word and kana and not han.match(word[-1]) and kata(word[-1])==kana[-1]:
   suf=word[-1]+suf;word=word[:-1];kana=kana[:-1]
  out+=pre+ruby(word,kana)+suf
 return out
@functools.lru_cache(90000)
def annotate(text):
 text=re.sub(r'<[Ww]\d+>|<[FS]\d+','',text)
 out=''
 for part in special.split(text):
  if part.startswith('<R') and '|' in part:
   w,r=part[2:-1].split('|',1)
   out+=reading(w) if r.isnumeric() else ruby(w,r)
  elif part in names:out+=ruby(part,names[part])
  elif part in (r'\k',r'\n'):out+=part
  elif part:out+=reading(part.replace('>',''))
 return out
rows=[];prev=None
for s,i,mode,c,t in data:
 # Keep wait boundaries for digital novels.
 raw=bytes.fromhex(c)
 if not mode:
  assert prev[0]==s and prev[1]==i-1
  raw=prev[2]+b'\\k'+raw
  t=prev[3]+t
 prev=(s,i,raw,t)
 value=annotate(t).strip()
 if not s[0] in '57':value=value.replace(r'\k','')
 assert not any(z in value for z in '\n\t\r<>'),(s,i,value)
 assert re.sub(r'\[([^|]+)\|[^]]+\]',r'\1',value.replace(r'\k','').strip())==re.sub(r'<[Ww]\d+>|<[FS]\d+|>|\\k','',re.sub(r'<R([^|>]+)\|[^>]*>',r'\1',t)).strip(),(s,i,t,value)
 rows.append((s,i,raw,value))
print(collections.Counter(ch for *_,v in rows for a in re.findall(r'\|[^/]+/([^\]]+)\]',v) for ch in a if not 'ぁ'<=ch<='ん'))
print(len(rows))
print('without reading',collections.Counter(m for *_,v in rows for m in han.findall(re.sub(r'\[[^]]+\]','',v))).most_common(20))
with gzip.open(root/'dual.gz','wb',compresslevel=5) as f:
 for s,i,raw,t in rows:
  f.write((s+'\t'+str(i)+'\t'+raw.hex()+'\t'+t+'\n').encode('utf8'))
