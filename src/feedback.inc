// A report always describes a selection in the visible, decoded Japanese text.
// Source ruby flags come from the original <R...> controls, not a word list.
typedef struct {
    const Index *source;
    int start,end,wordStart,wordEnd,locked,segment;
    WCHAR kana[128];
} Selection;

static const Index *lineSource;
static const B *lineTags;
static int lineSegment;
static B lineLocked[LINE_CHARS];

static void selectionReading(Selection *s,const B *p,const WCHAR *line){
    int pos=0;
    while(p && *p && pos<s->end){
        if(*p==1 || *p=='\n'){p++;continue;}
        int tag=*p=='[';
        if(tag)p++;
        int begin=pos;
        do{
            while(line[pos]=='\r'||line[pos]=='\n')pos++;
            int len=dbl(*p)?2:1;
            WCHAR c;
            if(!line[pos] || !*p || (len==2 && !p[1]) ||
               MultiByteToWideChar(932,0,(LPCSTR)p,len,&c,1)!=1 || c!=line[pos])return;
            pos++;p+=len;
        }while(tag && *p!='|');
        if(tag){
            const B *slash=(const B*)strchr((const char*)p,'/');
            if(!slash)return;
            const B *kana=slash+1;
            p=kana;
            while(*p && *p!=']')p+=dbl(*p)&&p[1]?2:1;
            if(!*p)return;
            if(begin<=s->start && pos>=s->end){
                int n=MultiByteToWideChar(932,MB_ERR_INVALID_CHARS,(LPCSTR)kana,p-kana,s->kana,127);
                if(n>0){s->kana[n]=0;s->wordStart=begin;s->wordEnd=pos;}
                return;
            }
            p++;
        }
    }
}

static Selection currentSelection(void){
    DWORD a,b;
    SendMessageW(editBox,EM_GETSEL,(WPARAM)&a,(LPARAM)&b);
    Selection s={.source=lineSource,.start=(int)a,.end=(int)b,.segment=lineSegment};
    if(b>wcslen(currentLine)||a>=b){s.start=s.end=0;return s;}
    if(lookupLanguage==1){
        s.locked=memchr(lineLocked+a,1,b-a)!=NULL;
        selectionReading(&s,lineTags,currentLine);
    }
    return s;
}

// One UTF-8 JSON object per confirmed report. Nothing is written when opening
// the window or the menu. Never touch the game directory or the reading tables.
static WCHAR *quoteText(WCHAR *out,const WCHAR *src,int length){
    *out++='"';
    for(int i=0;i<length;i++){
        WCHAR c=src[i];
        if(c=='"'||c=='\\'){*out++='\\';*out++=c;}
        else if(c<32){swprintf(out,7,L"\\u%04x",(unsigned)c);out+=6;}
        else *out++=c;
    }
    *out++='"';*out=0;
    return out;
}

static int writeFeedback(const Selection *s,int edit,const WCHAR *suggestion){
    if(!s->source || s->start<0 || s->end<=s->start || s->end>(int)wcslen(currentLine)
        || lookupLanguage!=1 || (edit && s->locked) || wcslen(suggestion)>100)return 0;
    WCHAR dest[MAX_PATH];
    DWORD len=GetEnvironmentVariableW(L"LOCALAPPDATA",dest,MAX_PATH);
    if(!len || len>MAX_PATH-40)return 0;
    lstrcatW(dest,L"\\WA2-Learning");
    if(!CreateDirectoryW(dest,NULL) && GetLastError()!=ERROR_ALREADY_EXISTS)return 0;
    lstrcatW(dest,L"\\feedback.jsonl");
    SYSTEMTIME now;
    GetSystemTime(&now);
    WCHAR chapter[17]={0};
    MultiByteToWideChar(932,0,s->source->name,16,chapter,16);
    static WCHAR json[30000];
    int n=swprintf(json,512,L"{\"utc\":\"%04u-%02u-%02uT%02u:%02u:%02uZ\","
        L"\"chapter\":\"%ls\",\"id\":%u,\"segment\":%d,\"action\":\"%ls\","
        L"\"start\":%d,\"end\":%d,\"originalRuby\":%ls,\"selection\":",
        now.wYear,now.wMonth,now.wDay,now.wHour,now.wMinute,now.wSecond,
        chapter,s->source->id,s->segment,edit?L"correction":L"unsure",
        s->start,s->end,s->locked?L"true":L"false");
    if(n<=0)return 0;
    WCHAR *q=quoteText(json+n,currentLine+s->start,s->end-s->start);
    #define FIELD(key,str,sz) do{const WCHAR name[]=L",\"" key L"\":"; \
        lstrcpyW(q,name);q=quoteText(q+ARRAYSIZE(name)-1,str,sz);}while(0)
    FIELD(L"word",currentLine+s->wordStart,s->wordEnd-s->wordStart);
    FIELD(L"kana",s->kana,lstrlenW(s->kana));
    FIELD(L"suggestion",suggestion,lstrlenW(suggestion));
    FIELD(L"line",currentLine,lstrlenW(currentLine));
    #undef FIELD
    lstrcpyW(q,L"}\r\n");
    static char buf[90000];
    int bytesOut=WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,json,lstrlenW(json),
                                      buf,sizeof(buf),NULL,NULL);
    if(!bytesOut)return 0;
    HANDLE f=CreateFileW(dest,FILE_APPEND_DATA,FILE_SHARE_READ,NULL,OPEN_ALWAYS,FILE_ATTRIBUTE_NORMAL,NULL);
    if(f==INVALID_HANDLE_VALUE)return 0;
    DWORD written=0;
    int ok=WriteFile(f,buf,bytesOut,&written,NULL)&&written==(DWORD)bytesOut;
    CloseHandle(f);
    return ok;
}

typedef struct { Selection sel; int edit; HFONT font; } Report;
static HWND reportField(HWND parent,int id,const WCHAR *type,const WCHAR *label,
                        DWORD style,int y,int w,int h,int x,HFONT font){
    HWND child=CreateWindowExW(id==100?WS_EX_CLIENTEDGE:0,type,label,WS_CHILD|WS_VISIBLE|style,
        px(x),px(y),px(w),px(h),parent,(HMENU)(INT_PTR)id,GetModuleHandleW(NULL),NULL);
    SendMessageW(child,WM_SETFONT,(WPARAM)font,TRUE);
    return child;
}

static INT_PTR CALLBACK reportProc(HWND hwnd,UINT msg,WPARAM w,LPARAM l){
    Report *r=(Report*)GetWindowLongPtrW(hwnd,DWLP_USER);
    if(msg==WM_INITDIALOG){
        r=(Report*)l;SetWindowLongPtrW(hwnd,DWLP_USER,l);
        const Selection *s=&r->sel;
        SetWindowTextW(hwnd,r->edit?L"WA2 · 注音纠错":L"WA2 · 标记存疑");
        WCHAR excerpt[200];
        swprintf(excerpt,ARRAYSIZE(excerpt),L"「%.*ls」%ls%ls",min(40,s->end-s->start),
                 currentLine+s->start,s->end-s->start>40?L"…":L"",s->kana);
        reportField(hwnd,-1,L"STATIC",excerpt,SS_NOPREFIX|SS_ENDELLIPSIS,16,364,24,18,r->font);
        if(r->edit){
            reportField(hwnd,-1,L"STATIC",L"建议假名",0,59,78,24,18,r->font);
            HWND input=reportField(hwnd,100,L"EDIT",L"",ES_AUTOHSCROLL|WS_TABSTOP,54,286,30,96,r->font);
            SendMessageW(input,EM_SETLIMITTEXT,100,0);
            SendMessageW(input,EM_SETCUEBANNER,TRUE,(LPARAM)L"填写建议的假名");
        }else{
            reportField(hwnd,-1,L"STATIC",s->locked?L"包含原作指定注音，仅记录疑问。":L"将选中的文字标记为读音存疑。",0,54,364,24,18,r->font);
        }
        reportField(hwnd,-1,L"STATIC",L"仅保存到本机，不会修改游戏注音。",0,98,364,24,18,r->font);
        reportField(hwnd,IDCANCEL,L"BUTTON",L"取消",WS_TABSTOP,136,76,30,208,r->font);
        reportField(hwnd,IDOK,L"BUTTON",L"保存",WS_TABSTOP|BS_DEFPUSHBUTTON,136,88,30,294,r->font);
        RECT area={0,0,px(400),px(184)},owner;
        AdjustWindowRectEx(&area,GetWindowLongW(hwnd,GWL_STYLE),FALSE,GetWindowLongW(hwnd,GWL_EXSTYLE));
        GetWindowRect(lookup,&owner);
        MONITORINFO mi={.cbSize=sizeof(mi)};
        GetMonitorInfoW(MonitorFromWindow(lookup,MONITOR_DEFAULTTONEAREST),&mi);
        int width=area.right-area.left,height=area.bottom-area.top;
        int x=(owner.left+owner.right-width)/2,y=owner.top;
        SetWindowPos(hwnd,NULL,max(mi.rcWork.left,min(x,mi.rcWork.right-width)),
                     max(mi.rcWork.top,min(y,mi.rcWork.bottom-height)),width,height,SWP_NOZORDER);
        SetFocus(GetDlgItem(hwnd,r->edit?100:IDOK));
        return FALSE;
    }
    if(msg==WM_CLOSE || (msg==WM_COMMAND && LOWORD(w)==IDCANCEL)){
        EndDialog(hwnd,0);return TRUE;
    }
    if(msg==WM_COMMAND && LOWORD(w)==IDOK && r){
        WCHAR suggestion[101]={0};
        if(r->edit){
            GetDlgItemTextW(hwnd,100,suggestion,101);
            if(!suggestion[wcsspn(suggestion,L" \t　")]){
                SetFocus(GetDlgItem(hwnd,100));MessageBeep(MB_ICONWARNING);return TRUE;
            }
        }
        if(writeFeedback(&r->sel,r->edit,suggestion))EndDialog(hwnd,1);
        else MessageBoxW(hwnd,L"未能写入本机反馈文件，请检查文件夹权限或磁盘空间。",L"WA2",MB_ICONWARNING);
        return TRUE;
    }
    return FALSE;
}

static void reportSelection(Selection s,int edit){
    if(!s.source || lookupLanguage!=1 || s.start>=s.end || (edit && s.locked))return;
    struct {DLGTEMPLATE t;WORD menu,cls,title;} d={0};
    d.t.style=WS_POPUP|WS_CAPTION|WS_SYSMENU|DS_MODALFRAME;
    Report r={s,edit,smallFont};
    INT_PTR v=DialogBoxIndirectParamW(GetModuleHandleW(NULL),&d.t,lookup,reportProc,(LPARAM)&r);
    if(v==1)notice(L"已保存到本机");
    if(v<0)MessageBoxW(lookup,L"无法打开反馈窗口。",L"WA2",MB_ICONWARNING);
}
