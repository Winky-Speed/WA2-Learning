from pathlib import Path
import struct,sys,re
import os
g=Path(os.environ["WA2_GAME"])
def unpack(d):
 size,n=struct.unpack_from('<II',d)
 assert size in (len(d),len(d)-8)
 data=bytearray(4096);out=bytearray();i=8;p=0xfee
 while i<len(d):
  flags=d[i];i+=1
  for j in range(8):
   if i>=len(d):break
   if flags>>j&1:
    v=d[i];i+=1;data[p]=v;p=(p+1)&4095;out.append(v)
   else:
    s=d[i]+((d[i+1]&240)<<4);l=3+(d[i+1]&15);i+=2
    for k in range(l):
     v=data[(s+k)&4095];data[p]=v;p=(p+1)&4095;out.append(v)
 assert len(out)==n,(len(out),n)
 return bytes(out)
def pak(name):
 b=(g/(name+'.pak')).read_bytes()
 for i in range(struct.unpack_from('<I',b,12)[0]):
  flag,key,pos,size=struct.unpack_from('<I24s8xII',b,16+i*44)
  d=b[pos:pos+size]
  yield key.split(b'\0')[0].decode('cp932'),unpack(d) if flag else d
def scripts(lang):
 return {k[:-4]:v.split(b',') for k,v in pak('script_'+lang) if k.endswith('.txt')}
