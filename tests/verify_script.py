from prepare import base,old,struct,out
from pak import pak
import re
def indexed(lang):
 files=dict(pak('script_'+lang))
 records={}
 for name,raw in files.items():
  if not name.endswith('.bnr'):continue
  key=name[:-4]
  if key+'.txt' not in files:continue
  strings=files[key+'.txt'].split(b',')
  seq=struct.unpack('<%dI'%(len(raw)//4),raw)
  for pos in range(9,len(seq)-2):
   if seq[pos]!=4 or seq[pos+1] not in (130,131,133) or seq[pos+2]!=6:continue
   if seq[pos-8]!=3 or seq[pos-6:pos-4]!=(5,3) or seq[pos-3:pos-1]!=(5,3):continue
   i,mode=seq[pos-4],seq[pos-1]
   text=strings[seq[pos-7]]
   if not mode:text=records[key,i-1]+b'\\k'+text
   records[key,i]=text
 return records
cn=indexed('cn')
jp=indexed('jp')
blob=(out/'WA2Text.dat').read_bytes()
count,n=struct.unpack_from('<II',blob)
pos=8+24*count
assert len(blob)==n+pos
fail=[]
keys=set()
for name,i,start in struct.iter_unpack('<16sII',blob[8:pos]):
 key=name.rstrip(b'\0').decode(),i
 assert key not in keys
 keys.add(key)
 src,anno,script=blob[start+pos:start+pos+8192].split(b'\0',3)[:3]
 assert src==cn[key],key
 if script!=jp[key]:fail.append(key)
assert keys==cn.keys()&jp.keys()
print('C/J bytes verified',len(keys),'mismatches',len(fail),fail[:10])
assert not fail
