// Modeless, game-owned text viewer. No clipboard access until the user copies.
static HWND lookup,editBox;
static HFONT lookupFont;
static int wantLookup,lookupLanguage=-1;
static int margin;
static WCHAR currentLine[LINE_CHARS];
static const WCHAR lookupClass[]=L"WA2Learning.CopyLine";

static void closeLookup(void){
    wantLookup=0;
    if(lookup)DestroyWindow(lookup);
}

static void toggleLookup(void){
    if(wantLookup)closeLookup();
    else wantLookup=1;
}

static RECT lookupPosition(RECT game,RECT area,int scale){
    int gap=MulDiv(12,scale,96);
    int w=min(MulDiv(580,scale,96),area.right-area.left-2*gap);
    int h=min(MulDiv(158,scale,96),area.bottom-area.top-2*gap);
    int x=(game.left+game.right-w)/2,y=game.top-h-gap;
    if(y<area.top){
        if(game.bottom+h+gap<=area.bottom)y=game.bottom+gap;
        else if(max(game.left-area.left,area.right-game.right)>=MulDiv(330,scale,96)+2*gap){
            int left=(game.left-area.left>area.right-game.right);
            w=min(w,(left?game.left-area.left:area.right-game.right)-2*gap);
            x=left?game.left-gap-w:game.right+gap;
            y=game.top+gap;
        }else{
            // Borderless or maximized: keep well above the regular dialogue box.
            y=game.top+gap;
            h=min(h,max(86,(game.bottom-game.top)/3));
        }
    }
    x=max(area.left,min(x,area.right-w));
    y=max(area.top,min(y,area.bottom-h));
    return (RECT){x,y,x+w,y+h};
}

static LRESULT CALLBACK editKeys(HWND hwnd,UINT msg,WPARAM key,LPARAM info,
                                 UINT_PTR id,DWORD_PTR ref){
    (void)ref;
    if(msg==WM_NCDESTROY)RemoveWindowSubclass(hwnd,editKeys,id);
    if(msg==WM_KEYDOWN){
        if(key==VK_ESCAPE||key==VK_F8){
            if(!(info & (1L<<30)))PostMessageW(lookup,WM_CLOSE,0,0);
            return 0;
        }
        if(key=='A' && GetKeyState(VK_CONTROL)<0){
            SendMessageW(hwnd,EM_SETSEL,0,-1);
            return 0;
        }
    }
    if(msg==WM_CHAR && (key==1||key==VK_ESCAPE))return 0;
    return DefSubclassProc(hwnd,msg,key,info);
}

static LRESULT CALLBACK lookupProc(HWND hwnd,UINT msg,WPARAM w,LPARAM l){
    switch(msg){
    case WM_SIZE:
        if(editBox)MoveWindow(editBox,margin,margin,max(1,(int)LOWORD(l)-2*margin),
                               max(1,(int)HIWORD(l)-2*margin),TRUE);
        return 0;
    case WM_SETFOCUS:
        if(editBox)SetFocus(editBox);
        return 0;
    case WM_CTLCOLORSTATIC:
        SetBkColor((HDC)w,GetSysColor(COLOR_WINDOW));
        SetTextColor((HDC)w,GetSysColor(COLOR_WINDOWTEXT));
        return (LRESULT)GetSysColorBrush(COLOR_WINDOW);
    case WM_CLOSE:
        DestroyWindow(hwnd);
        return 0;
    case WM_DESTROY:
        wantLookup=0;lookup=NULL;editBox=NULL;lookupLanguage=-1;currentLine[0]=0;
        if(lookupFont){DeleteObject(lookupFont);lookupFont=NULL;}
        return 0;
    }
    return DefWindowProcW(hwnd,msg,w,l);
}

static int openLookup(HWND owner){
    if(!owner || GetWindowThreadProcessId(owner,NULL)!=GetCurrentThreadId())return 0;
    HINSTANCE app=GetModuleHandleW(NULL);
    WNDCLASSW wc={0};
    wc.hInstance=app;wc.lpszClassName=lookupClass;wc.lpfnWndProc=lookupProc;
    wc.hCursor=LoadCursorW(NULL,MAKEINTRESOURCEW(32512));
    wc.hbrBackground=GetSysColorBrush(COLOR_WINDOW);
    if(!RegisterClassW(&wc) && GetLastError()!=ERROR_CLASS_ALREADY_EXISTS)return 0;
    HDC dc=GetDC(owner);
    int scale=dc?GetDeviceCaps(dc,LOGPIXELSY):96;
    if(dc)ReleaseDC(owner,dc);
    margin=MulDiv(12,scale,96);
    MONITORINFO monitor={.cbSize=sizeof(MONITORINFO)};
    RECT game;
    if(!GetWindowRect(owner,&game) ||
       !GetMonitorInfoW(MonitorFromWindow(owner,MONITOR_DEFAULTTONEAREST),&monitor))return 0;
    RECT pos=lookupPosition(game,monitor.rcWork,scale);
    lookup=CreateWindowExW(WS_EX_TOOLWINDOW,lookupClass,L"",WS_POPUP|WS_CAPTION|WS_SYSMENU|
          WS_THICKFRAME|WS_CLIPCHILDREN,pos.left,pos.top,pos.right-pos.left,pos.bottom-pos.top,
          owner,NULL,app,NULL);
    if(!lookup)return 0;
    RECT r;GetClientRect(lookup,&r);
    editBox=CreateWindowExW(0,L"EDIT",L"",WS_CHILD|WS_VISIBLE|ES_MULTILINE|ES_READONLY|
              ES_AUTOVSCROLL|ES_NOHIDESEL|WS_VSCROLL,margin,margin,r.right-2*margin,r.bottom-2*margin,
              lookup,NULL,app,NULL);
    if(!editBox || !SetWindowSubclass(editBox,editKeys,1,0)){closeLookup();return 0;}
    return 1;
}

// This runs on text changes only. Repeated draws must not disturb a selection.
static void updateLookup(const B *cn,const B *jp,int segment){
    if(!wantLookup)return;
    static const B *lastJP;
    static B lastCN[1024];
    static int lastSegment;
    int fresh=!lookup;
    if(!fresh && segment==lastSegment && jp==lastJP &&
       (jp || !strncmp((const char*)lastCN,(const char*)cn,sizeof(lastCN))))return;
    if(fresh && !openLookup(keyWindow)){wantLookup=0;return;}
    lastSegment=segment;
    lastJP=jp;
    if(!jp)memcpy(lastCN,cn,min(sizeof(lastCN),strnlen((const char*)cn,sizeof(lastCN))+1));
    WCHAR text[LINE_CHARS];
    if(!copyText(text,jp?jp:cn,jp?2048:1024,jp!=NULL,segment))
        lstrcpyW(text,L"当前没有可复制的台词");
    if(lookupLanguage!=(jp!=NULL)){
        lookupLanguage=jp!=NULL;
        SetWindowTextW(lookup,jp?L"WA2  ·  日文原句      选中后按 Ctrl+C 复制    ·    F8 收起":
                                  L"WA2  ·  中文台词      选中后按 Ctrl+C 复制    ·    F8 收起");
        HDC dc=GetDC(editBox);
        int height=-MulDiv(16,dc?GetDeviceCaps(dc,LOGPIXELSY):96,72);
        if(dc)ReleaseDC(editBox,dc);
        HFONT next=CreateFontW(height,0,0,0,FW_NORMAL,FALSE,FALSE,FALSE,
                       jp?SHIFTJIS_CHARSET:GB2312_CHARSET,OUT_DEFAULT_PRECIS,CLIP_DEFAULT_PRECIS,
                       CLEARTYPE_QUALITY,DEFAULT_PITCH,jp?L"Yu Gothic UI":L"Microsoft YaHei UI");
        SendMessageW(editBox,WM_SETFONT,(WPARAM)next,TRUE);
        if(lookupFont)DeleteObject(lookupFont);
        lookupFont=next;
    }
    if(wcscmp(currentLine,text)){
        lstrcpyW(currentLine,text);
        SetWindowTextW(editBox,currentLine);
        SendMessageW(editBox,EM_SETSEL,0,0);
        SendMessageW(editBox,EM_SCROLLCARET,0,0);
    }
    if(fresh)ShowWindow(lookup,SW_SHOWNOACTIVATE);
}
