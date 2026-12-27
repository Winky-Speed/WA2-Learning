#include "text.c"
static int testHistoryRecovery(void){
    // The last two rows before the OP are still visible in the next chapter.
    int age=-1;
    for(int row=0;row<2;row++){
        const Index *e=byId("1002",500+row);
        if(!e)return 0;
        const B *cn=data+e->offset;
        const B *jp=historyLine(row,4,0,0,cn,"1003",1,&age);
        if(!jp || age!=3-row || recent[age]!=e || jp!=verified(e,cn))return 0;
    }
    // History can collapse the wait markers between 1003:15 and its continuation.
    const Index *e=byId("1003",16);
    if(!e)return 0;
    const B *cn=data+e->offset;
    B joined[1024],display[2048];
    for(int keepBreak=0;keepBreak<=1;keepBreak++){
        B *out=joined;
        for(const B *p=cn;*p;){
            if(*p=='\\' && (p[1]=='k'||(!keepBreak&&p[1]=='n'))){p+=2;continue;}
            if(dbl(*p))*out++=*p++;
            *out++=*p++;
        }
        *out=0;
        if(verified(e,joined))return 0;
        const B *jp=historyLine(2,4,0,0,joined,"1003",17,&age);
        if(!jp || age!=1 || recent[age]!=e || jp!=verified(e,cn) ||
           !sentence(display,jp,1,1024) || strstr((const char*)display,"\\k"))return 0;
        joined[0]='?';
        if(historyLine(2,4,0,0,joined,"1003",17,&age) || recent[age])return 0;
    }
    U key;
    const Index *source=NULL,*repeat=byId("1002",139);
    if(!repeat || !findHistory("1002",data+repeat->offset,&source) || source)return 0;
    if(historyBody((const B*)"\x94\x5c" "k\\n",joined,&key)!=3 ||
       memcmp(joined,"\x94\x5c" "k",4) ||
       findHistory("absent",(const B*)"\x81\x63\x81\x63",&source) || source)return 0;
    memset(recent,0,sizeof(recent));
    return 1;
}
static int testNovelRows(void){
    char page[512]="";
    for(int i=0;i<15;i++)strcat(page,"[\x93\xfa|hi/\x82\xd0]\n");
    novel=1;
    for(reading=KANA;reading<=ROMAJI;reading++){
        if(!layout((const B*)page)||bodyCount!=15)return 0;
        int seen=0;
        for(int j=0;j<total;j++){
            Char q=items[j];
            if(!q.small)continue;
            int i=q.group-1;
            if(i<0||i>=15||q.y!=42*i)return 0;
            seen|=1<<i;
            anchors[i].width=32;
            anchors[i].top=18+42*i;
            if(readingTop(q,LABEL_HEIGHT)!=42*i+4)return 0;
            // A native offset must carry through even if the nominal row differs.
            anchors[i].top+=3;
            if(readingTop(q,LABEL_HEIGHT)!=42*i+7)return 0;
            anchors[i].width=40;
            anchors[i].top=14+42*i;
            if(readingTop(q,LABEL_HEIGHT)!=42*i+4)return 0;
            anchors[i].top+=3;
            if(readingTop(q,LABEL_HEIGHT)!=42*i+7)return 0;
        }
        if(seen!=0x7fff)return 0;
        // The 40th and 41st characters straddle the edge, as in 5101:3.
        char split[128]={0};
        for(int i=0;i<39;i++)strcat(split,"\x81\x40");
        strcat(split,"[\x94\xde\x8f\x97|kanojo/\x82\xa9\x82\xcc\x82\xb6\x82\xe5][\x93\xfa|hi/\x82\xd0]");
        if(!layout((const B*)split)||bodyCount!=42)return 0;
        if(anchors[39].nominalX!=1112||anchors[40].nominalX!=20||anchors[41].nominalX!=48)return 0;
        int left=-1,right=1120;
        for(int j=0;j<total;j++){
            Char q=items[j];
            if(!q.small)continue;
            if(q.y!=42)return 0;
            if(q.group==41)left=max(left,q.x);
            else if(q.group==42)right=min(right,q.x);
            else return 0;
        }
        if(left<0||right>=1120||left>=right)return 0;
    }
    novel=0;
    for(int i=0;i<3;i++){
        Char q={.group=1,.y=i*42};
        for(int layer=0;layer<2;layer++){
            anchors[0].width=layer?40:32;
            anchors[0].top=q.y+(layer?14:18);
            int y=readingTop(q,LABEL_HEIGHT);
            if(y<q.y+4||y+LABEL_HEIGHT>q.y+18)return 0;
        }
    }
    return 1;
}
// Exercise real HWND relationships without Magpie, the game or a visible UI.
static int testScaling(){
    HWND owner=CreateWindowExW(WS_EX_TOOLWINDOW,L"STATIC",L"",WS_POPUP,
        30,220,860,500,NULL,NULL,NULL,NULL);
    HWND scale=CreateWindowExW(WS_EX_TOOLWINDOW|WS_EX_LAYERED|WS_EX_NOACTIVATE|
        WS_EX_TRANSPARENT|WS_EX_TOPMOST,L"STATIC",L"",WS_POPUP,
        0,0,1280,720,NULL,NULL,NULL,NULL);
    if(!owner || !scale || !SetLayeredWindowAttributes(scale,0,0,LWA_ALPHA))return 40;
    ShowWindow(scale,SW_SHOWNOACTIVATE);
    if(!openLookup(owner))return 41;
    watchScaler(lookup);
    if(!GetPropW(lookup,L"Magpie.ToolWindow") || !magpieChanged)return 42;
    RECT before,active,after;
    GetWindowRect(lookup,&before);
    SetPropW(scale,L"Magpie.SrcHWND",scale);
    syncScaler(lookup,scale,owner);
    if(overlay.scaler || isTopmost(lookup))return 43;
    SetPropW(scale,L"Magpie.SrcHWND",owner);
    SetPropW(scale,L"Magpie.Windowed",(HANDLE)1);
    syncScaler(lookup,scale,owner);
    if(overlay.scaler || isTopmost(lookup))return 44;
    RemovePropW(scale,L"Magpie.Windowed");
    syncScaler(lookup,scale,owner);
    GetWindowRect(lookup,&active);
    if(overlay.scaler!=scale || !isTopmost(lookup) || isTopmost(owner) ||
       scalerAbove(lookup,scale) || active.top>=120)return 45;
    // Magpie can reclaim the top of the band when the game regains focus.
    SetWindowPos(scale,HWND_TOP,0,0,0,0,SWP_NOMOVE|SWP_NOSIZE|SWP_NOACTIVATE);
    syncScaler(lookup,scale,owner);
    if(scalerAbove(lookup,scale))return 51;
    HWND report=CreateWindowExW(WS_EX_TOOLWINDOW,L"STATIC",L"",WS_POPUP,
        0,0,50,50,lookup,NULL,NULL,NULL);
    if(!report)return 52;
    syncScaler(lookup,scale,report);
    if(!isTopmost(lookup))return 53;
    DestroyWindow(report);
    OffsetRect(&active,5,10);
    SetWindowPos(lookup,NULL,active.left,active.top,0,0,SWP_NOSIZE|SWP_NOZORDER|SWP_NOACTIVATE);
    SetWindowTextW(panes[0].box,L"WA2");
    SendMessageW(panes[0].box,EM_SETSEL,1,3);
    syncScaler(lookup,scale,lookup);
    GetWindowRect(lookup,&after);
    if(!EqualRect(&active,&after) || !isTopmost(lookup))return 46;
    syncScaler(lookup,scale,NULL);
    if(isTopmost(lookup))return 47;
    syncScaler(lookup,scale,owner);
    if(!isTopmost(lookup) || SendMessageW(panes[0].box,EM_GETSEL,0,0)!=MAKELONG(1,3))return 48;
    RemovePropW(scale,L"Magpie.SrcHWND");
    syncScaler(lookup,scale,owner);
    GetWindowRect(lookup,&after);
    if(!EqualRect(&before,&after) || isTopmost(lookup))return 49;
    SetWindowPos(lookup,HWND_TOPMOST,0,0,0,0,SWP_NOMOVE|SWP_NOSIZE|SWP_NOACTIVATE);
    SetPropW(scale,L"Magpie.SrcHWND",owner);
    syncScaler(lookup,scale,owner);
    syncScaler(lookup,NULL,owner);
    if(!isTopmost(lookup))return 54;
    syncScaler(lookup,scale,owner);
    closeLookup();
    if(overlay.scaler || overlay.raised || isTopmost(owner))return 50;
    DestroyWindow(scale);
    DestroyWindow(owner);
    return 0;
}
static int checkPane(int lang,const WCHAR *expected){
    WCHAR buf[LINE_CHARS];
    GetWindowTextW(panes[lang].box,buf,LINE_CHARS);
    return !wcscmp(buf,expected);
}
static int firstRow(HWND box){
    return (int)SendMessageW(box,EM_GETFIRSTVISIBLELINE,0,0);
}
static int testNovelScroll(void){
    HWND owner=CreateWindowExW(WS_EX_TOOLWINDOW,L"STATIC",L"",WS_POPUP,
                               30,220,860,500,NULL,NULL,NULL,NULL);
    if(!owner || !openLookup(owner))return 80;
    // Exercise the visible EDIT paint path without placing a window on the desktop.
    SetWindowPos(lookup,NULL,-20000,-20000,0,0,SWP_NOSIZE|SWP_NOZORDER|SWP_NOACTIVATE);
    ShowWindow(lookup,SW_SHOWNOACTIVATE);
    wantLookup=1;
    settings.bilingual=0;
    static const B cn[]="a\\kb\\kc\\kd\\ke\\kf\\kg\\kh\\ki\\kj\\kk\\kl\\km";
    static const B jp[]="tag\0A\\kB\\kC\\kD\\kE\\kF\\kG\\kH\\kI\\kJ\\kK\\kL\\kM";
    Index row={.id=13},other={.id=14};
    for(int lang=0;lang<2;lang++){
        HWND box=panes[lang].box;
        updateLookup(cn,jp,0,&row,1,lang,0);
        if(firstRow(box)!=0)return 81;
        HBITMAP background=backdrop;
        HBRUSH brush=paper;
        updateLookup(cn,jp,8,&row,1,lang,0);
        int tail=firstRow(box);
        if(tail<=2 || SendMessageW(box,EM_GETLINECOUNT,0,0)!=9)return 82;
        updateLookup(cn,jp,9,&row,1,lang,0);
        if(firstRow(box)!=tail+1)return 83;
        // Recorded at sentence completion: N, N-1, N. The intermediate
        // state must not reach the control, even for a single paint.
        updateLookup(cn,jp,8,&row,1,lang,0);
        if(visibleSegment!=9 || firstRow(box)!=tail+1 || SendMessageW(box,EM_GETLINECOUNT,0,0)!=10)return 94;
        updateLookup(cn,jp,9,&row,1,lang,0);
        scrollPane(lang,WHEEL_DELTA);
        int back=firstRow(box);
        if(back!=tail-1)return 84;
        int pos=(int)SendMessageW(box,EM_LINEINDEX,back,0);
        SendMessageW(box,EM_SETSEL,pos,pos+1);
        updateLookup(cn,jp,10,&row,1,lang,0);
        updateLookup(cn,jp,9,&row,1,lang,0);
        updateLookup(cn,jp,10,&row,1,lang,0);
        if(firstRow(box)!=back || SendMessageW(box,EM_GETSEL,0,0)!=MAKELONG(pos,pos+1))return 85;
        SendMessageW(box,EM_SETSEL,0,0);
        scrollPane(lang,-8*WHEEL_DELTA);
        if(firstRow(box)!=tail+2)return 86;
        updateLookup(cn,jp,11,&row,1,lang,0);
        if(firstRow(box)!=tail+3)return 87;
        scrollPane(lang,8*WHEEL_DELTA);
        updateLookup(cn,jp,12,&row,1,lang,0);
        if(firstRow(box)!=0)return 88;
        if(!background || !brush || backdrop!=background || paper!=brush || novelRefresh)return 93;
        updateLookup(cn,jp,8,&other,1,lang,0);
        if(firstRow(box)!=tail)return 89;
        updateLookup(cn,jp,7,&other,1,lang,1);
        if(visibleSegment!=7)return 95;
        updateLookup(cn,jp,6,&other,1,lang,0);
        if(visibleSegment!=6)return 96;
        updateLookup(cn,jp,5,&row,1,lang,0);
        if(visibleSegment!=5)return 97;
        updateLookup(cn,jp,8,&other,0,lang,0);
        if(firstRow(box)!=0)return 90;
        // Let the EDIT wrap the text, with no script line breaks. The last
        // character must actually be inside the viewport after layout.
        B wrapped[640]="tag";
        memset(wrapped+4,'W',600);
        memcpy(wrapped+604,"\\kEND",6);
        updateLookup(wrapped+4,wrapped,1,&row,1,lang,0);
        int length=GetWindowTextLengthW(box);
        LRESULT xy=SendMessageW(box,EM_POSFROMCHAR,length-1,0);
        RECT client;
        GetClientRect(box,&client);
        if(length!=605 || firstRow(box)<=0 || xy==-1 ||
           GET_Y_LPARAM(xy)<0 || GET_Y_LPARAM(xy)>=client.bottom)return 91;
        scrollPane(lang,WHEEL_DELTA);
        updateLookup(wrapped+4,wrapped,0,&row,1,lang,0);
        Sleep(85);
        updateLookup(wrapped+4,wrapped,0,&row,1,lang,0);
        if(GetWindowTextLengthW(box)!=600 || firstRow(box)<=0)return 92;
    }
    closeLookup();DestroyWindow(owner);
    return 0;
}
static int testBilingual(void){
    HWND owner=CreateWindowExW(WS_EX_TOOLWINDOW,L"STATIC",L"",WS_POPUP,
                               30,220,860,500,NULL,NULL,NULL,NULL);
    if(!owner || !openLookup(owner))return 60;
    wantLookup=1;
    settings.bilingual=1;
    static const B cn[]="CN1\\k\\n\\kCN2\\kCN3";
    static const B jp[]="JP1\1\1[J|ka/\x82\xa9]P2\1JP3\0JP1\\k\\n\\k<RJ|xx>P2\\kJP3";
    Index row={.id=12};
    updateLookup(cn,jp,2,&row,1,0,0);
    if(!paired||partCount!=2||lineSegment!=2||!checkPane(0,L"CN2")||!checkPane(1,L"JP2"))return 61;
    RECT a,b;
    GetWindowRect(panes[0].box,&a);GetWindowRect(panes[1].box,&b);
    if(IsRectEmpty(&a)||IsRectEmpty(&b)||a.bottom>b.top)return 62;
    activatePane(1);
    SendMessageW(panes[1].box,EM_SETSEL,0,1);
    Selection sel=currentSelection();
    if(sel.start!=5 || sel.segment!=2 || !sel.locked || wcscmp(sel.kana,L"か") ||
       canReport(&sel,CORRECTION)||canReport(&sel,TRANSLATION)||!canReport(&sel,UNSURE))return 63;
    scrollPane(1,120);
    if(lineSegment!=0||!checkPane(0,L"CN1")||!checkPane(1,L"JP1")||canReport(&sel,UNSURE))return 64;
    updateLookup(cn,jp,1,&row,1,0,0);
    updateLookup(cn,jp,2,&row,1,0,0);
    if(visibleSegment!=2 || lineSegment!=0 || !checkPane(1,L"JP1"))return 98;
    updateLookup(cn,jp,2,&row,1,1,0);
    GetWindowRect(panes[0].box,&a);GetWindowRect(panes[1].box,&b);
    if(a.top<b.bottom||lineSegment!=0||lookupLanguage!=1)return 65;
    scrollPane(0,-120);scrollPane(0,-120);
    if(lineSegment!=2 || !checkPane(0,L"CN2")||!checkPane(1,L"JP2"))return 66;
    activatePane(0);
    SendMessageW(panes[0].box,EM_SETSEL,0,2);
    sel=currentSelection();
    if(sel.start!=5||!canReport(&sel,TRANSLATION)||canReport(&sel,UNSURE))return 67;
    updateLookup(cn,jp,3,&row,1,1,0);
    if(!checkPane(0,L"CN3")||!checkPane(1,L"JP3"))return 68;
    updateLookup(cn,jp,2,&row,0,0,0);
    if(partCount||!checkPane(0,L"CN1\r\nCN2")||!checkPane(1,L"JP1\r\nJP2"))return 69;
    updateLookup(cn,NULL,0,NULL,0,0,0);
    if(paired||!checkPane(0,L"CN1")||(GetWindowLongW(panes[1].box,GWL_STYLE)&WS_VISIBLE))return 70;
    settings.bilingual=0;
    updateLookup(cn,jp,3,&row,1,1,0);
    if(paired||!checkPane(1,L"JP1\r\nJP2\r\nJP3"))return 71;
    closeLookup();DestroyWindow(owner);
    return 0;
}
int main(){
    int scroll=testNovelScroll();
    if(scroll){printf("Novel scroll failure %d\n",scroll);return scroll;}
    puts("Single-language novel follow, selection, rewind, resume and page reset passed");
    int comparison=testBilingual();
    if(comparison){printf("Bilingual failure %d\n",comparison);return comparison;}
    puts("F8 order, novel navigation, wait boundaries, locked ruby, feedback offsets and single fallback passed");
    int scaling=testScaling();
    if(scaling)return scaling;
    puts("F8 Magpie simulation: source, fullscreen, focus, selection, drag and restore passed");
    if(!testNovelRows())return 26;
    puts("15 novel rows, outline/fill alignment and split words verified for kana and romaji");
    WCHAR text[LINE_CHARS];
#ifdef WA2_ULTIMATE
    if(!copyText(text,(const B*)"\x9b\xd7\x9b\xd8\x9b\xd9\x9b\xea\x9b\xeb\x9c\x4b\x9c\x5c\x9c\x60\x9c\x67",19,0,0)
       ||wcscmp(text,L"濒畿龛鸬鹚勿馁埼誉"))return 40;
#else
    if(chineseGlyph(0x9c67) || chineseGlyph(0x9bd7))return 41;
#endif
    if(!copyText(text,(const B*)"\x95\xba\x88\xdf\x81\x43\x99\x95\x90\xcf\x88\xa6\x98\xe8\x91\x60\x88\xda\x81\x42",21,0,0)
       ||wcscmp(text,L"终于，还是下起来了。"))return 20;
    if(!copyText(text,(const B*)"<F14<Rabc|xyz>\\n<W10>de>\\kfg",32,1,0)
       ||wcscmp(text,L"abcde"))return 21;
    if(!copyText(text,(const B*)"\x94\x5c\\k\x90\xcf",7,0,1)||wcscmp(text,L"的\r\n是"))return 22;
    if(!decodeLine(text,(const B*)"X<Rab|c>Y\\k<RZ|x>",20,1,0,lineLocked) ||
       wcscmp(text,L"XabY") || memcmp(lineLocked,"\0\1\1\0\0",5))return 27;
    if(!decodeLine(text,(const B*)"X<Rab|c>Y\\k<RZ|x>",20,1,1,lineLocked) ||
       wcscmp(text,L"XabY\r\nZ") || memcmp(lineLocked,"\0\1\1\0\0\0\1",7))return 28;
    Selection continuation={.start=6,.end=7};
    selectionReading(&continuation,(const B*)"X[ab|ka/\x82\xa9]Y\1[Z|ki/\x82\xab]",text);
    if(wcscmp(continuation.kana,L"き"))return 29;
    RECT area={0,0,1920,1080};
    RECT pos=lookupPosition((RECT){200,240,1720,1050},area,96);
    if(pos.bottom>240 || pos.right-pos.left!=600 || pos.bottom-pos.top!=126)return 23;
    pos=lookupPosition(area,area,144);
    if(pos.bottom>540 || pos.left<0 || pos.right>1920 ||
       pos.right-pos.left!=900 || pos.bottom-pos.top!=189)return 24;
    // A narrow side gap must not squeeze a four-row line into a scrolling strip.
    pos=lookupPosition((RECT){0,0,1480,1080},area,120);
    if(pos.right-pos.left!=750 || pos.bottom-pos.top!=158 || pos.bottom>540)return 34;
    for(int language=0;language<2;language++)for(int mode=0;mode<=2;mode++){
        japanese=language;reading=mode;
        switchMode(VK_F5);
        if(japanese==language||reading!=mode)return 5;
        switchMode(VK_F5);
        if(japanese!=language||reading!=mode)return 6;
        for(int m=1;m<=2;m++){
            japanese=language;reading=mode;
            switchMode(m==KANA?VK_F6:VK_F7);
            if(!japanese||reading!=((language&&m==mode)?ORIGINAL:m))return 7;
        }
    }
    FILE *f=fopen("WA2Text.dat","rb");
    if(!f)return 2;
    fread(&count,4,1,f);fread(&bytes,4,1,f);
    entries=malloc(count*sizeof(Index));data=malloc(bytes);
    fread(entries,sizeof(Index),count,f);fread(data,1,bytes,f);
    fclose(f);
    if(!testHistoryRecovery())return 33;
    puts("Cross-chapter and joined history, ambiguous and unmatched lines verified");
    int n=0,fail=0,clipped=0;int low=100;
    int checks=0,standard=0,timed=0,withTags=0,withFixed=0;
    for(U i=0;i<count;i++){
        const Index *current=entries+i;
        int size=min(255,(int)i+1);
        if(byId(current->name,current->id)!=current)return 3;
        remember(current,size);
        int page=current->name[0]=='5'||current->name[0]=='7';
        int rows=page?1:min(4,size);
        int offsets[3]={0,(size-rows)/2,size-rows};
        for(int j=0;j<3;j++)for(int r=0;r<rows;r++){
            int expected=offsets[j]+rows-1-r;
            const B *cn=data+entries[i-expected].offset;
            int age=-1;
            const B *jp=historyLine(r,size,offsets[j],page,cn,current->name,current->id,&age);
            if(age!=expected||jp!=cn+strlen((const char*)cn)+1){
                printf("history mismatch %s %u row %d offset %d\n",current->name,current->id,r,offsets[j]);
                return 4;
            }
            checks++;
        }
    }
    printf("%d history rows matched\n",checks);
    settings.bilingual=1;
    int pageParts=0;
    for(U i=0;i<count;i++){
        B *cn=data+entries[i].offset;
        B *jp=cn+strlen((const char*)cn)+1;
        novel=entries[i].name[0]=='5'||entries[i].name[0]=='7';
        B line[2048], expected[2048];
        B *raw=jp+strlen((char*)jp)+1;
        for(int lang=0;lang<=1;lang++){
            if(!copyText(text,lang?raw:cn,lang?2048:1024,lang,1024) ||
               wcspbrk(text,L"<>\xfffd")){
                printf("copy text failed %s %u language %d\n",entries[i].name,entries[i].id,lang);
                return 25;
            }
        }
        preparePanes(cn,jp,1024,novel,i%2);
        if(!paired || (novel && !partCount)){
            printf("Unpaired row %s:%u\n",entries[i].name,entries[i].id);
            return 72;
        }
        if(novel){
            for(int j=0;j<partCount;j++){
                int last=parts[j];
                for(int lang=0;lang<2;lang++){
                    int len=copyText(text,lang?raw:cn,lang?2048:1024,lang,last);
                    if(len!=panes[lang].segments.ends[last] || wcsncmp(text,panes[lang].text,len))return 73;
                }
                pageParts++;
            }
        }
        if(!decodeLine(text,raw,2048,1,1024,lineLocked))return 30;
        if(memchr(lineLocked,1,wcslen(text)))withFixed++;
        if(!strcmp(entries[i].name,"1001")&&entries[i].id==2){
            Selection airport={.end=2};
            selectionReading(&airport,jp,text);
            if(!lineLocked[0] || !lineLocked[1] || lineLocked[2] || wcscmp(airport.kana,L"ここ"))return 31;
        }
        // Exercise through the final annotated word, including embedded waits and page breaks.
        int pos=0;
        Selection lastWord={0};
        for(const B *p=jp;*p;){
            if(*p=='\n'||*p==1){p++;continue;}
            int marked=(*p=='[');
            if(marked)p++;
            while(text[pos]=='\r'||text[pos]=='\n')pos++;
            int start=pos;
            do{p+=dbl(*p)?2:1;pos++;}while(marked&&*p!='|');
            if(marked){
                lastWord.start=start;lastWord.end=pos;
                while(*p!=']')p+=dbl(*p)?2:1;
                p++;
            }
        }
        if(lastWord.end){
            selectionReading(&lastWord,jp,text);
            if(!lastWord.kana[0]){
                printf("F8 reading mismatch %s:%u\n",entries[i].name,entries[i].id);return 32;
            }
            withTags++;
        }
        if(!sentence(line,jp,0,0)||strcmp((char*)line,(char*)raw))return 11;
        int k=0,w=0;
        for(B *p=raw;*p;){
            if(*p=='\\'&&p[1]=='k'){
                expected[w]=0;
                if(!sentence(line,jp,1,k)||strcmp((char*)line,(char*)expected))return 12;
                k++;p+=2;
            }else{
                if(dbl(*p))expected[w++]=*p++;
                expected[w++]=*p++;
            }
        }
        expected[w]=0;
        if(!sentence(line,jp,1,k)||strcmp((char*)line,(char*)expected))return 13;
        if(k||strstr((char*)raw,"<W")||strstr((char*)raw,"<w")||strstr((char*)raw,"<S"))timed++;else standard++;
        for(reading=ORIGINAL;reading<=ROMAJI;reading++){
            n++;
            if(!layout(jp)){fail++;if(fail<=12)printf("layout %s:%u\n",entries[i].name,entries[i].id);continue;}
            for(int j=0;j<total;j++){
                Char q=items[j];
                if(q.small && (reading==ORIGINAL || q.advance<=0 || q.advance>LABEL_WIDTH))return 14;
                if(q.small && q.advance<low)low=q.advance;
                if(q.small && reading==KANA){
                    if(!((q.code&255)==0x82 && q.code>>8>=159 && q.code>>8<=241)
                       && q.code!=0x5b81 && q.code!=0x4081)return 8;
                }
                if(q.small && reading==ROMAJI && (q.code>=128||!latin_index[q.code]))return 9;
                if(q.x>=(novel?1120:784)||q.y>(novel?616:99))clipped++;
            }
        }
    }
    printf("%u messages %d layouts %d skipped %d overflows minimum glyph width %d\n",count,n,fail,clipped,low);
    printf("%d regular entries, %d entries with timing controls\n",standard,timed);
    printf("%u Chinese/Japanese lines decoded for F8\n",count*2);
    printf("F8: %d lines with readings, %d lines with protected ruby\n",withTags,withFixed);
    printf("%d bilingual novel segments verified against visible prefixes\n",pageParts);
    return fail||clipped;
}
