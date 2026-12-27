// Convert visible script characters, not the learning annotations, to Unicode.
// Parse controls at character boundaries: 0x5c can be the second byte of a glyph.
#include "chinese.inc"
enum { LINE_CHARS=2049 };

// Offset of the last visible character plus one, including blank waits.
enum { MAX_PARTS=64 };
typedef struct { int count,ends[MAX_PARTS]; } SegmentMap;
static void endSegment(SegmentMap *map,const WCHAR *out,int n){
    if(!map)return;
    while(n && (out[n-1]=='\n'||out[n-1]=='\r'))n--;
    if(map->count<MAX_PARTS)map->ends[map->count]=n;
    map->count++;
}
static int decodeSegments(WCHAR *out,const B *p,int cap,int jp,int lastSegment,B *fixed,SegmentMap *map){
    if(map)map->count=0;
    int n=0,ruby=0,annotation=0;
    if(fixed)memset(fixed,0,LINE_CHARS);
    const B *end=memchr(p,0,cap);
    if(!end)return 0;
    while(p<end){
        if(dbl(*p)){
            if(p+1==end)return 0;
            if(!annotation){
                WCHAR wc=jp ? 0 : chineseGlyph(((unsigned)p[0]<<8)|p[1]);
                if(!wc && MultiByteToWideChar(932,MB_ERR_INVALID_CHARS,(LPCSTR)p,2,&wc,1)!=1)
                    return 0;
                if(fixed)fixed[n]=(B)ruby;
                out[n++]=wc;
            }
            p+=2;
        }else if(*p=='\\' && p+1<end && (p[1]=='n'||p[1]=='k')){
            if(p[1]=='k'){
                if(lastSegment--<=0)break;
                endSegment(map,out,n);
                if(n && out[n-1]!='\n'){out[n++]='\r';out[n++]='\n';}
            }
            // Suppress manual line wraps so words copy as continuous text.
            p+=2;
        }else if(*p=='<' && p+1<end && p[1]=='R'){
            ruby=1;p+=2;
        }else if(*p=='|' && ruby){
            annotation=1;p++;
#ifdef WA2_CKGAL
        }else if(!jp && *p=='<' && p+1<end && dbl(p[1])){
            // Legacy 2002:234 has an empty font command before the second line.
            p++;
#endif
        }else if(*p=='>'){
            annotation=ruby=0;p++;
        }else if(*p=='<' && p+2<end && strchr("WwFS",p[1]) && p[2]>='0' && p[2]<='9'){
            p+=2;
            while(p<end && *p>='0' && *p<='9')p++;
        }else{
            if(!annotation && *p>=32 && *p!=127){
                if(fixed)fixed[n]=(B)ruby;
                out[n++]=*p;
            }
            p++;
        }
    }
    while(n && (out[n-1]=='\n'||out[n-1]=='\r'))n--;
    endSegment(map,out,n);
    out[n]=0;
    return n;
}
static int decodeLine(WCHAR *out,const B *p,int cap,int jp,int lastSegment,B *fixed){
    return decodeSegments(out,p,cap,jp,lastSegment,fixed,NULL);
}
static int copyText(WCHAR *out,const B *p,int cap,int jp,int lastSegment){
    return decodeLine(out,p,cap,jp,lastSegment,NULL);
}
