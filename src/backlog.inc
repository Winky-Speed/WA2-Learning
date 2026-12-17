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
static const Index *sameChapter(const char *chapter,const B *line){
    // Exact fallback for skipped lines, only if the text has an unambiguous reading.
    const Index *first=byId(chapter,0),*match=NULL;
    if(!first)return NULL;
    for(const Index *p=first;p<entries+count&&!strncmp(p->name,chapter,16);p++){
        const B *jp=verified(p,line);
        if(jp){
            if(match&&strcmp((const char*)verified(match,line),(const char*)jp))return NULL;
            match=p;
        }
    }
    return match;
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
    if(!verified(p,line))p=sameChapter(chapter,line);
    if(p)recent[age]=p;
    return verified(p,line);
}
