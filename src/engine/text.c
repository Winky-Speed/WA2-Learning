// WA2 v1.3. The study build uses the original engine's sprite and glyph renderer.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <commctrl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint32_t U;
typedef unsigned char B;
typedef struct { U v[64]; } Sprite;
typedef struct { U v[26]; } Args;
typedef struct { U v[11]; } FontArgs;
typedef struct { char name[16]; U id,offset; } Index;
typedef int (__cdecl *Text)(Args);
typedef int (__cdecl *Loader)(FontArgs);
typedef int (__cdecl *Quad)(B *,int);
typedef void (__cdecl *Glyph)(Sprite,U,int,int,int,int,int,int,U,int);
#ifdef WA2_CKGAL
#include "ckgal.inc"
#else
#define ENGINE_TEXT ((Text)0x447f60)
#define ENGINE_LOAD ((Loader)0x44b1d0)
#define ENGINE_QUAD ((Quad)0xc50a00)
#define ENGINE_GLYPH ((Glyph)0x447d70)
#define ORIGINAL_ASSET ((Asset)0x438b00)
#define FONT_NAMES {0x49fe84,0x49fe78,0x49fe68,0x49fe5c}
#define LINE_COUNT 76534
#define TEXTURE_BASE 0xa90ef8u
#define STATE_BASE 0x4cfc60
#define HISTORY_SCROLL 0x51e5f4
#define CHAPTER_NAME 0xa370a0
#define LINE_ID 0xa36148
#define DIALOG_SLOT 0xa7f308
#define DIALOG_VISIBLE 0xaf51f9
#endif
#define FONT 980
#define SLOT(n) ((B*)(TEXTURE_BASE + ((n)*128u)))
#define EXPORT __declspec(dllexport) int __cdecl
static WCHAR path[MAX_PATH];
static void beside(const WCHAR *name) {
    DWORD n=GetModuleFileNameW(NULL,path,MAX_PATH);
    if(!n || n>=MAX_PATH-24){*path=0;return;}
    while(n && path[n-1]!='\\')n--;
    lstrcpyW(path+n,name);
}
static Index *entries;
static B *data;
static U count,bytes;
static void initData(void){
    if(entries)return;
    beside(L"WA2Text.dat");
    FILE *f=_wfopen(path,L"rb");
    if(!f)return;
    U header[2];
    if(fread(header,4,2,f)!=2||header[0]!=LINE_COUNT||header[1]>24000000){fclose(f);return;}
    count=header[0];bytes=header[1];
    U size=count*sizeof(Index)+bytes;
    Index *p=HeapAlloc(GetProcessHeap(),0,size);
    if(p && fread(p,1,size,f)==size){
        entries=p;data=(B*)(p+count);
    }else if(p)HeapFree(GetProcessHeap(),0,p);
    fclose(f);
}
static int dbl(B c){return c>=0x81 && (c<=0x9f||c>=0xe0);}
#include "backlog.inc"
#include "latin.inc"
static int loaded=0;
static const U names[4]=FONT_NAMES;
static int ours(int i){
    B *s=SLOT(FONT+i);
    return s[0] && !strncmp((char*)s+5,(char*)names[i],32) && !strncmp((char*)s+0x45,"fnt",16);
}
// The original four texture IDs 452..455 stay in use by Chinese dialogue and menus.
EXPORT WaFont(FontArgs a){
    int r=ENGINE_LOAD(a);
    initData();
    if(entries)loadLatin(a);
    if(!entries || (loaded && ours(0) && ours(1) && ours(2) && ours(3)))return r;
    for(int i=0;i<4;i++){
        if(SLOT(FONT+i)[0] && !ours(i))return r;
    }
    for(int i=0;i<4;i++){
        FontArgs p=a;p.v[0]=FONT+i;p.v[1]=names[i];p.v[8]=(U)"fnt";
        if(!ENGINE_LOAD(p))return r;
    }
    loaded=1;
    return r;
}

static int japanese;
enum { ORIGINAL, KANA, ROMAJI };
// Most outlined body glyphs leave y=4..18 free between 42-unit rows.
// Keep a little extra width for small kana and the dots on voiced sounds.
enum { LABEL_WIDTH=16, LABEL_HEIGHT=14, LABEL_CENTER=11, LINE_PITCH=42, BODY_TOP=18 };
static int reading;
static void toggleLookup(void);
static void closeLookup(void);
static void switchMode(int key){
    if(key==VK_F8){toggleLookup();return;}
    if(key==VK_F5){japanese=!japanese;return;}
    int target=key==VK_F6?KANA:ROMAJI;
    reading=(japanese && reading==target)?ORIGINAL:target;
    japanese=1;
}
// Each pass has its own coverage, including the native soft leading edge.
static int rendering,shown;
static B letterFade[1024];
// The renderer scales individual glyphs for the author's <F...> passages.
static struct { int nominalX,center,top,width; } anchors[1024];
static float originX,originY;
static int total,bodyCount,novel;
static int dialogueActive(void){
    return *(U*)STATE_BASE &&
           (*(U*)(STATE_BASE+4)==5 || *(B*)DIALOG_VISIBLE);
}
#include "hotkeys.inc"
// Observe Japanese glyphs only. The native renderer controls timing in both
// languages, and ruby never contributes to the number of visible body glyphs.
EXPORT WaQuad(B *sprite,int tex){
    if(rendering&&shown<1024){
        int id=*(short*)(sprite+0x4a);
        if(id==FONT||id==FONT+1){
            const float *pos=(const float*)(sprite+0x88);
            anchors[shown].center=(int)((pos[0]+pos[1])*0.5f-originX+0.5f);
            anchors[shown].top=(int)(pos[4]-originY+0.5f);
            anchors[shown].width=(int)(pos[1]-pos[0]+0.5f);
            letterFade[shown++]=sprite[0x66];
        }
    }
    return ENGINE_QUAD(sprite,tex);
}
typedef struct {U code; int x,y;int small;int advance;int group;} Char;
static Char items[2400];
static void add(U code,int x,int y,int small,int adv,int group){
    if(total<2400)items[total++]=(Char){code,x,y,small,adv,group};
}
#include "copytext.inc"
#include "lookup.inc"
static U sj(const B **s){
    U code=*(*s)++;
    if(dbl(code)&&**s)code|=(*(*s)++)<<8;
    return code;
}
static int layout(const B *p){
    int limit=novel?40:28,rows=novel?15:3,x=0,y=0;
    int rubyEnd=-8;
    total=bodyCount=0;
    while(*p){
        if(*p==1){p++;continue;}
        if(*p=='\n'){p++;x=0;y++;rubyEnd=-8;continue;}
        int annotated=(*p=='[');
        if(annotated)p++;
        U word[64];int n=0;
        do{if(!*p||n==64)return 0;word[n++]=sj(&p);}while(annotated&&*p!='|');
        if(x==limit || (!novel && x+n>limit && x)){x=0;y++;rubyEnd=-8;}
        if(y>=rows||n>limit)return 0;
        // Novel pages wrap the body a character at a time. Keep the reading
        // intact over the longer fragment (the continuation in a tie).
        int tail=max(0,x+n-limit);
        if(tail && y+1>=rows)return 0;
        int group=bodyCount+1;
        for(int i=0;i<n;i++){
            if(bodyCount>=1024)return 0;
            int dx=((x+i)%limit)*28,dy=(y+(x+i>=limit))*LINE_PITCH;
            anchors[bodyCount].nominalX=dx+20;
            bodyCount++;
            add(word[i],dx,dy+14,0,0,bodyCount);
        }
        if(tail && tail>=n-tail){
            group+=n-tail;
            x=0;y++;rubyEnd=-8;n=tail;tail=0;
        }else{
            n-=tail;
        }
        if(annotated){
            const B *r=++p;
            while(*p&&*p!=']')p++;
            if(!*p)return 0;
            const B *slash=memchr(r,'/',p-r);
            if(!slash || slash==r || slash+1==p || (p-slash-1)%2)return 0;
            int len=slash-r, kanaCount=(p-slash-1)/2;
            p++;
            if(reading==KANA){
                const B *kana=slash+1;
                int right=min(limit*28,(x+n)*28+(*p=='['?4:24));
                int left=max(0,max(rubyEnd+3,x*28-14));
                int natural=(3*LABEL_WIDTH*kanaCount+2)/4;
                int span=min(natural,right-left);
                if(span<=0)return 0;
                int start=max(left,min(right-span,x*28+(n*28-span)/2+6));
                int width=min(LABEL_WIDTH,(span*4+kanaCount)/(3*kanaCount));
                for(int j=0;j<kanaCount;j++){
                    int center=start+((2*j+1)*span)/(2*kanaCount);
                    add(sj(&kana),center,y*LINE_PITCH,1,width,group);
                }
                rubyEnd=start+span;
            }else if(reading==ROMAJI){
                // Centre proportional type on the word. Reserve a gap between readings.
                int right=min(limit*28,(x+n)*28+(*p=='['?4:24));
                int left=max(0,max(rubyEnd+4,x*28-14));
                int sum=0;
                for(int j=0;j<len;j++)if(r[j]<128)sum+=advance[r[j]];
                int natural=(sum*LABEL_WIDTH+20)/40; // advances are in 40-unit atlas cells
                int span=min(natural,right-left);
                if(span>0){
                    int start=max(left,min(right-span,x*28+(n*28-span)/2+6));
                    int width=max(6,(LABEL_WIDTH*span+natural/2)/natural);
                    int offset=0;
                    for(int j=0;j<len;j++)if(r[j]<128){
                        int d=advance[r[j]];
                        int center=start+((offset*2+d)*span+sum)/(sum*2);
                        if(latin_index[r[j]])add(r[j],center,y*LINE_PITCH,1,width,group);
                        offset+=d;
                    }
                    rubyEnd=start+span;
                }
            }
        }
        if(tail){x=tail;y++;rubyEnd=-8;}
        else x+=n;
    }
    return bodyCount>0&&total<2400;
}

static int readingTop(Char q,int height){
    int index=q.group-1,size=anchors[index].width;
    if(size>0 && size<32)return max(0,anchors[index].top-height+1);
    // The native outline is 40 units wide and starts 4 units higher than
    // the 32-unit fill. Both label masks need the same body centre.
    int row=novel && size>0 ? anchors[index].top+(size-32)/2-BODY_TOP : q.y;
    return max(0,row+LABEL_CENTER-height/2);
}
static void paintReadings(Args a,int amount){
    Sprite drawing=*(Sprite*)a.v[0];
    *(short*)((B*)&drawing+0x4a)=LATIN;
    int shadow=a.v[18]!=0;
    U tint=shadow?0x071729:0xffed9f;
    for(int i=0;i<total;i++){
        Char q=items[i];
        if(!q.small||q.group>amount)continue;
        U ink=((U)letterFade[q.group-1]<<24)|tint;
        int index=q.group-1;
        int w=q.advance,h=LABEL_HEIGHT,x=q.x-w/2;
        int size=anchors[index].width;
        if(size>0&&size<32){
            int dx=q.x-anchors[index].nominalX;
            w=max(4,(w*size+16)/32);
            x=anchors[index].center+dx*size/32-w/2;
        }
        int y=readingTop(q,h);
        U glyph=reading==KANA?q.code:32+latin_index[q.code];
        ENGINE_GLYPH(drawing,glyph,x,y,x+w,y+h,0,40,ink,shadow);
    }
}
// The original buffer is immutable. Copy it in full for the native renderer.
// For the log remove only the segment boundaries, respecting the newest page.
static int sentence(B *display,const B *jp,int history,int segment){
    const B *last=data+bytes;
    if(jp<data||jp>=last)return 0;
    const B *p=memchr(jp,0,min((size_t)(last-jp),4096));
    if(!p||++p>=last)return 0;
    const B *end=memchr(p,0,min((size_t)(last-p),2048));
    if(!end)return 0;
    if(!history){
        memcpy(display,p,end-p+1);
        return end>p;
    }
    B *out=display;
    while(p<end){
        if(end-p>=2&&*p=='\\'&&p[1]=='k'){
            if(segment--<=0)break;
            p+=2;
        }else{
            if(dbl(*p)&&p+1<end)*out++=*p++;
            *out++=*p++;
        }
    }
    *out=0;
    return out!=display;
}
static int paint(Args a,B *display,int history){
    Sprite drawing=*(Sprite*)a.v[0];
    *(short*)((B*)&drawing+0x4a)=FONT;
    a.v[0]=(U)&drawing;
    a.v[11]=(U)display;
    // Keep the live reveal counter and segment number across F5/F6/F7.
    // History always uses the engine's immediate display path.
    if(history){a.v[12]=(U)-1;a.v[13]=(U)-1;}
    int labels=reading!=ORIGINAL && isLatin(0)&&isLatin(1);
    if(labels){
        a.v[25]=0;
        originX=*(float*)((B*)&drawing+0x88);
        originY=*(float*)((B*)&drawing+0x98);
    }
    shown=0;rendering=labels;
    int complete=ENGINE_TEXT(a);
    rendering=0;
    if(labels)paintReadings(a,shown);
    return complete;
}
EXPORT WaBody(Args a){
    int phase=*(int*)(STATE_BASE+4);
    U slot=a.v[24]-DIALOG_SLOT;
    int hist=phase==5 && slot>=3*52 && slot<=6*52 && slot%52==0;
    if(!hist&&(slot||phase==5||phase==6))return ENGINE_TEXT(a);
    if(a.v[18] || !*((B*)(a.v[24]-16)))keys();
    if(!loaded||!*(U*)STATE_BASE||(!hist&& !*(B*)DIALOG_VISIBLE))return ENGINE_TEXT(a);
    const char *chapter=(const char*)CHAPTER_NAME;
    U id=*(U*)LINE_ID;
    int size=*(int*)(HISTORY_SCROLL+4);
    const B *cn=hist?(const B*)a.v[11]:(const B*)(STATE_BASE+0x3c);
    const B *jp;
    int age=0;
    novel=hist?(a.v[3]==40||a.v[4]==15):*(U*)(STATE_BASE+0x24)!=0;
    if(hist){
        if(!cn)return ENGINE_TEXT(a);
        jp=historyLine(slot/52-3,size,*(int*)HISTORY_SCROLL,novel,cn,chapter,id,&age);
    }else{
        const Index *entry=byId(chapter,id);
        jp=verified(entry,cn);
        remember(jp?entry:NULL,size);
    }
    int translated=japanese && jp && ours(0)&&ours(1)&&ours(2)&&ours(3);
    // In the backlog use the newest visible row. Never reveal a later novel segment.
    if(wantLookup && (!hist || (int)(slot/52-3)==(novel?0:min(4,size)-1))){
        int last=hist && (!novel||age) ? 1024 : max(0,*(int*)(STATE_BASE+0x14)-(phase==3||hist));
        const Index *source=jp?(hist?recent[age]:byId(chapter,id)):NULL;
        // The backlog can omit wait delimiters. Use the matched original
        // row for aligned bilingual paragraph boundaries, never a guessed ID.
        const B *lookupCN=settings.bilingual && hist && source && jp?data+source->offset:cn;
        updateLookup(lookupCN,jp,last,source,novel,translated,hist);
    }
    if(!translated)return ENGINE_TEXT(a);
    int segment=hist&&novel&&!age ? max(0,*(int*)(STATE_BASE+0x14)-1):1024;
    B display[2048];
    if(!sentence(display,jp,hist,segment))return ENGINE_TEXT(a);
    if(reading!=ORIGINAL&&!layout(jp))return ENGINE_TEXT(a);
    return paint(a,display,hist);
}
