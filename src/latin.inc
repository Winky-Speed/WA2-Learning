#include "latin.h"
#define LATIN (FONT+4)
typedef int (__cdecl *Asset)(const char*,const char*,B**);
#define ORIGINAL_ASSET ((Asset)0x438b00)
static const char *latinFiles[2]={"RomanFill.tga","RomanEdge.tga"};
// Supply only our two in-memory type masks. The game owns the returned heap buffers.
EXPORT WaLatin(const char *pack,const char *name,B **buffer){
    if(pack&&name&&buffer&&!strcmp(pack,"wa2latin")){
        for(int i=0;i<2;i++)if(!strcmp(name,latinFiles[i])){
            U n=sizeof(latin_fill);
            B *dest=HeapAlloc(GetProcessHeap(),0,n);
            if(!dest)return 0;
            memcpy(dest,i?latin_edge:latin_fill,n);
            *buffer=dest;
            return n;
        }
    }
    return ORIGINAL_ASSET(pack,name,buffer);
}
static int isLatin(int i){
    B *s=SLOT(LATIN+i);
    return s[0] && !strncmp((char*)s+5,latinFiles[i],32) && !strncmp((char*)s+0x45,"wa2latin",16);
}
static void loadLatin(FontArgs a){
    for(int i=0;i<2;i++){
        if(SLOT(LATIN+i)[0])continue;
        FontArgs p=a;
        p.v[0]=LATIN+i;p.v[1]=(U)latinFiles[i];p.v[8]=(U)"wa2latin";
        ENGINE_LOAD(p);
    }
}
