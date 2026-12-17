from pak import *
from collections import Counter
import json
db=[]
for lang in ['cn','jp']:
 files=dict(pak('script_'+lang))
 rows={};txt={};bad=[];fmt=Counter()
 for k,v in files.items():
  if not k.endswith('.txt'):continue
  s=k[:-4];w=files[s+'.bnr'];a=struct.unpack('<%dI'%(len(w)//4),w)
  txt[s]=v.split(b',')
  for i in range(9,len(a)-2):
   if a[i]!=4 or a[i+1] not in (130,131,133) or a[i+2]!=6:continue
   fmt[a[i-8],a[i-6],a[i-5],a[i-3],a[i-2],a[i-1]]+=1
   if a[i-8]==3 and a[i-6:i-4]==(5,3) and a[i-3:i-1]==(5,3):
    key=(s,a[i-4])
    if key in rows:bad.append(key)
    rows[key]=(a[i-7],a[i-1])
 print(lang,len(txt),len(rows),sum(map(len,txt.values())),len(bad),bad[:4],fmt.most_common(10))
 db.append((rows,txt))
(a,cn),(b,jp)=db
data=[]
for (s,i),(j,mode) in b.items():
 if (s,i) not in a:continue
 c=cn[s][a[s,i][0]];t=jp[s][j].decode('cp932','replace')
 data.append([s,i,mode,c.hex(),t])
Path(__file__).with_name('raw.json').write_text(json.dumps(data,ensure_ascii=False),'utf8')
assert len(data)==76534
print("Matched",len(data),"game records")
