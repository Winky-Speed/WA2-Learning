"""Build two alphabet masks for the existing glyph renderer, at 2x nominal size."""
from pathlib import Path
from PIL import ImageFont
import struct, os
fonts=Path(os.environ["SystemRoot"])/"Fonts"
out=Path(__file__).with_name('latin.h')
face=ImageFont.truetype(str(fonts/'segoeuib.ttf'),31)
abc=" abcdefghijklmnopqrstuvwxyz'-"
pitch=40
# WA2's full-width Japanese glyphs share a grid of 80 columns with ASCII.
columns=80
width=pitch*columns
ranges=[(0x20,0x7d),(0xffb1,0xffdd),(0x8140,0x81ac),(0x81b8,0x81bf),
        (0x81c8,0x81ce),(0x81da,0x81fc),(0x824f,0x8258),(0x8260,0x8279),
        (0x8281,0x829a),(0x829f,0x82f1)]
indices={code:i for i,code in enumerate(code for a,b in ranges for code in range(a,b+1))}
height=pitch*((len(indices)+columns-1)//columns)
jp=ImageFont.truetype(str(fonts/'YuGothB.ttc'),31)
glyphs=[(i,ch,face,29) for i,ch in enumerate(abc)]
for ch in ''.join(map(chr,range(0x3041,0x3094)))+'ー':
 glyphs.append((indices[int.from_bytes(ch.encode('cp932'),'big')],ch,jp,31))
adv=[0]*128
with out.open('w',encoding='ascii') as f:
 for key,stroke in [('fill',0),('edge',3)]:
  pixels=bytearray(width*height)
  for i,ch,font,baseline in glyphs:
   size=font.getlength(ch)
   if font is face:adv[ord(ch)]=round(size+1)
   mask,(left,top)=font.getmask2(ch,mode='L',stroke_width=stroke,anchor='ls')
   x=round(20-size/2)+left
   y=baseline+top
   w,h=mask.size
   if not w or not h:continue
   buf=bytes(mask)
   if font is jp and not stroke:buf=bytes(min(255,(v*5)//4) for v in buf)
   for row in range(h):
    if not 0<=y+row<pitch:continue
    begin=max(0,-x);end=min(pitch-x,w)
    p=(height-1-(i//columns)*pitch-y-row)*width+pitch*(i%columns)+x
    pixels[p+begin:p+end]=buf[w*row+begin:w*row+end]
  header=struct.pack('<BBBHHBHHHHBB',0,1,1,0,256,32,0,0,width,height,8,0)
  table=b''.join(bytes([255,255,255,j]) for j in range(256))
  file=header+table+pixels
  f.write('static const unsigned char latin_'+key+'[] = {\n')
  for j in range(0,len(file),64):f.write(','.join(map(str,file[j:j+64]))+',\n')
  f.write('};\n')
 f.write('static const unsigned char advance[128] = {'+','.join(map(str,adv))+'};\n')
 ids=[abc.find(chr(i)) if chr(i) in abc else 0 for i in range(128)]
 f.write('static const unsigned char latin_index[128] = {'+','.join(map(str,ids))+'};\n')
print('font metrics',dict(zip(abc,[adv[ord(ch)] for ch in abc])))
