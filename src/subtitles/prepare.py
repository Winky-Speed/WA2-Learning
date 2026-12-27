from pathlib import Path
import struct,gzip,re,sys,shutil,hashlib,json
base=Path(__file__).resolve().parent
old=base
from pak import g
import pefile
out=base/'build'
def link_renderer(original,expected,calls):
 b=bytearray(original)
 assert hashlib.sha256(b).hexdigest()==expected
 pe=pefile.PE(data=bytes(b))
 # Link the extra rendering library only into this private study edition.
 sec=pe.sections[-1]; off=sec.get_file_offset()+40
 start=pe.OPTIONAL_HEADER.SizeOfImage
 assert off+80<=pe.OPTIONAL_HEADER.SizeOfHeaders and len(b)%512==0
 buf=bytearray(1024)
 imp=pe.OPTIONAL_HEADER.DATA_DIRECTORY[1]
 raw=pe.get_offset_from_rva(imp.VirtualAddress)
 count=len(pe.DIRECTORY_ENTRY_IMPORT)*20
 assert count+40<=320
 buf[:count]=b[raw:raw+count]
 struct.pack_into('<5I',buf,count,start+304,0,0,start+352,start+328)
 buf[352:364]=b'WA2Text.dll\0'
 names=[b'WaBody',b'WaQuad',b'WaFont',b'WaLatin']
 for i,name in enumerate(names):
  item=368+i*16
  struct.pack_into('<H',buf,item,0)
  buf[item+2:item+2+len(name)]=name
  for t in (304,328):struct.pack_into('<I',buf,t+4*i,start+item)
  struct.pack_into('<2sI',buf,512+i*8,b'\xff\x25',0x400000+start+328+i*4)
 def use(site,target,which):
  p=pe.get_offset_from_rva(site-0x400000)
  assert b[p]==232 and struct.unpack_from('<i',b,p+1)[0]==target-site-5
  struct.pack_into('<i',b,p+1,0x400000+start+4096+which*8-site-5)
 for which,(target,sites) in enumerate(calls):
  for site in sites:use(site,target,which)
 struct.pack_into('<8sIIIIIIHHI',b,off,b'.jpdata',512,start,512,len(b),0,0,0,0,0xc0000040)
 struct.pack_into('<8sIIIIIIHHI',b,off+40,b'.jptext',512,start+4096,512,len(b)+512,0,0,0,0,0x60000020)
 struct.pack_into('<H',b,pe.FILE_HEADER.get_field_absolute_offset('NumberOfSections'),len(pe.sections)+2)
 struct.pack_into('<I',b,pe.OPTIONAL_HEADER.get_field_absolute_offset('SizeOfImage'),start+8192)
 struct.pack_into('<II',b,imp.get_file_offset(),start,count+40)
 b.extend(buf)
 mod=pefile.PE(data=bytes(b))
 assert [i.name for i in mod.DIRECTORY_ENTRY_IMPORT[-1].imports]==names
 return bytes(b)
def exe():
 from version import original_exe,HASHES,MOD_SHA
 b=link_renderer(original_exe(g).read_bytes(),HASHES['WA2.exe'],[
  (0x447f60,(0x444954,0x4449cd)),(0xc50a00,(0x447f46,)),
  (0x44b1d0,(0x417df0,0x424fb4,0x4257d5)),(0x438b00,(0x441cbe,0x442724))])
 assert hashlib.sha256(b).hexdigest()==MOD_SHA
 (out/'WA2-Learn.exe').write_bytes(b)
 if 'd3d9.dll' in HASHES:
  for f in ('d3d9.dll','d3dx9_43.dll'):shutil.copyfile(g/f,out/f)
def lines(baseline=False):
 blob=bytearray()
 idx=[]
 rawiter=iter(json.loads((old/'raw.json').read_text('utf8')))
 previous=''
 totals=dict(W=0,w=0,S=0,k=0,appended=0)
 ruby=0
 if not (base/'dual.gz').exists():
  import subprocess
  subprocess.run([sys.executable,'-X','utf8',str(base/'dual.py')],check=True)
 from phase1 import main as calibrate
 calibrate()
 review=None
 if not baseline:
  from readings import ReviewedReadings
  from version import STAGE1_SHA
  review=ReviewedReadings(base,STAGE1_SHA)
 for line in gzip.open(base/'stage1.gz','rt',encoding='utf8'):
  s,i,c,t=line.rstrip('\n').split('\t')
  cn=bytes.fromhex(c)
  t=t.replace(r'\n','\n').replace(r'\k','\x01').rstrip()
  chapter,seq,mode,cnraw,source=next(rawiter)
  assert chapter==s and seq==int(i)
  assert source.count(r'\k')==bytes.fromhex(cnraw).count(b'\\k')
  for tag in ('W','w','S'):totals[tag]+=source.count('<'+tag)
  totals['k']+=source.count(r'\k')
  if not mode:
   # The engine appends a break between successive calls sharing one page.
   assert last_key==(s,seq-1)
   source=previous+r'\k'+source
   totals['appended']+=1
  previous=source
  last_key=(s,seq)
  assert source.count(r'\k')==cn.count(b'\\k'),last_key
  # Keep all in-band controls byte-for-byte in the Japanese renderer input.
  # Only the companion annotation string contains bare printable text.
  visible=re.sub(r'<R([^|]+)\|[^>]+>',r'\1',source)
  visible=re.sub(r'<[Ww]\d+>|<[FS]\d+|>','',visible)
  visible=visible.replace(r'\n','\n').replace(r'\k','')

  # dual.gz trims outer spaces. Restore indentation before indexing glyphs.
  left=len(visible)-len(visible.lstrip('\u3000'))
  right=len(visible)-len(visible.rstrip('\u3000'))
  t='\u3000'*left+t+'\u3000'*right
  assert re.sub(r'\[([^|]+)\|[^]]+\]',r'\1',t).replace('\x01','').rstrip('\n')==visible.rstrip('\n'),(last_key,repr(t[:30]),repr(visible[:30]))
  if review: t=review.apply(last_key,t,source)
  if review and not mode:
   assert t.startswith(previous_text.rstrip()), ('续页标注不一致', last_key)
  previous_text=t
  jp=t.encode('cp932')
  ruby+=source.count('<R')
  body=source.encode('cp932')
  assert len(body)<2048
  assert len(s)<16 and len(jp)<4096 and len(cn)<1024
  idx.append((s.encode(),int(i),len(blob)))
  blob+=cn+b'\0'+jp+b'\0'+body+b'\0'
 if review: review.verify()
 print('native readings',ruby,'Japanese controls',totals)
 data=struct.pack('<II',len(idx),len(blob))+b''.join(struct.pack('<16sII',*row) for row in sorted(idx))+blob
 (out/'WA2Text.dat').write_bytes(data)
 print('messages',len(idx),'size',len(data))
if __name__=='__main__':
 out.mkdir(exist_ok=True)
 exe()
 lines('--baseline' in sys.argv)
 print(out)
