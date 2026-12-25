// The engine keeps 255 entries, newest first. Store only local index references.
// Every match is verified against the text belonging to the actual visible row.
static const Index *recent[256];
static int lastCount;
static const Index *byId(const char *chapter,U id){
    if(!entries||!*chapter||!memchr(chapter,0,16))return NULL;
    U lo=0,hi=count;
    while(lo<hi){
        U mid=(lo+hi)/2;
        const Index *e=entries+mid;
        int order=strncmp(e->name,chapter,16);
        if(!order && e->id==id)return e;
        if(order<0||(!order&&e->id<id))lo=mid+1;else hi=mid;
    }
    return NULL;
}
static const B *verified(const Index *e,const B *line){
    if(!e||!line||!*line||e->offset>=bytes)return NULL;
    const B *cn=data+e->offset;
    const B *end=memchr(cn,0,min(bytes-e->offset,1024));
    if(!end || strncmp((const char*)cn,(const char*)line,end-cn+1))return NULL;
    return memchr(end+1,0,min((size_t)(data+bytes-end-1),4096)) ? end+1 : NULL;
}
static void remember(const Index *entry,int size){
    if(size<1||size>255)return;
    if(size<lastCount || (size==1&&entry!=recent[0]))memset(recent,0,sizeof(recent));
    if(size!=lastCount || (size==255&&entry!=recent[0])){
        unsigned delta=size>lastCount?(unsigned)(size-lastCount):1;
        memmove(recent+delta,recent,(256-delta)*sizeof(recent[0]));
        memset(recent,0,delta*sizeof(recent[0]));
    }
    recent[0]=entry;
    lastCount=size;
}
// History survives movies, chapter switches and cache resets. A joined message
// may lose its wait delimiters or be rewrapped. Never strip a literal CP932
// trail byte, match a substring, or apply this relaxation to live playback.
static int historyBody(const B *src,B *dst,U *key){
    U h=2166136261u;
    int n=0;
    for(int i=0;i<1024;){
        B c=src[i++];
        if(!c){dst[n]=0;*key=h;return n;}
        if(c=='\\' && i<1024 && (src[i]=='k'||src[i]=='n')){i++;continue;}
        dst[n++]=c;h=(h^c)*16777619u;
        if(dbl(c)){
            if(i>=1024||!src[i])return 0;
            dst[n++]=src[i];h=(h^src[i++])*16777619u;
        }
    }
    return 0;
}
static int sameHistoryText(const B *a,const B *b){
    if(!a || !b || strcmp((const char*)a,(const char*)b))return 0;
    size_t n=strlen((const char*)a)+1;
    a+=n;b+=n;
    const B *end=memchr(a,0,min((size_t)(data+bytes-a),2048));
    return end && data+bytes-b>end-a && !memcmp(a,b,end-a+1);
}
static const B *findHistory(const char *chapter,const B *line,const Index **source){
    // One-based chains over immutable database rows. The key only narrows
    // the search; compare the complete normalized bytes before accepting.
    enum { BUCKETS=65536 };
    static U *table;
    *source=NULL;
    B body[1024],other[1024];
    U h,k;
    int len=historyBody(line,body,&h);
    if(!len)return NULL;
    if(!table){
        table=HeapAlloc(GetProcessHeap(),HEAP_ZERO_MEMORY,(BUCKETS+count)*sizeof(U));
        if(!table)return NULL;
        for(U i=0;i<count;i++){
            U off=entries[i].offset;
            if(off>=bytes || !memchr(data+off,0,min(bytes-off,1024)) ||
               !historyBody(data+off,other,&k))continue;
            U bucket=k%BUCKETS;
            table[BUCKETS+i]=table[bucket];
            table[bucket]=i+1;
        }
    }
    int best=0,conflict=0;
    const B *match=NULL;
    for(U id=table[h%BUCKETS];id;id=table[BUCKETS+id-1]){
        const Index *p=entries+id-1;
        const B *stored=data+p->offset;
        if(historyBody(stored,other,&k)!=len || memcmp(body,other,len))continue;
        int same=!strncmp(p->name,chapter,16);
        int exact=!strcmp((const char*)line,(const char*)stored);
        int score=1+2*exact+same;
        if(score>best){
            best=score;match=verified(p,stored);*source=p;conflict=0;
        }else if(score==best){
            // Identical repeats may be displayed, but don't assign a report
            // to an arbitrary occurrence. Different readings stay in Chinese.
            *source=NULL;
            if(!conflict && !sameHistoryText(match,verified(p,stored)))conflict=1;
        }
    }
    return conflict?NULL:match;
}
static const B *historyLine(int row,int size,int scroll,int page,const B *line,
                            const char *chapter,U id,int *ageOut){
    int rows=page?1:min(4,size);
    if(size<1||size>255||row<0||row>=rows||scroll<0||scroll>=size)return NULL;
    int age=scroll+rows-1-row;
    if(age<0||age>=size)return NULL;
    *ageOut=age;
    const B *jp=verified(recent[age],line);
    if(jp)return jp;
    const Index *p=NULL;
    if(id>=(U)age)p=byId(chapter,id-age);
    jp=verified(p,line);
    if(!jp)jp=findHistory(chapter,line,&p);
    recent[age]=p;
    return jp;
}
