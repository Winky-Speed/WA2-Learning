// Modeless game-owned viewer. Never change the clipboard on open/selection.
#include <windowsx.h>
static HWND lookup,editBox;
static HFONT lookupFont,badgeFont,smallFont;
static int wantLookup,lookupLanguage=-1,lineNovel,lookupDpi,menuOpen;
static int wheelDelta,lineValid;
// Logical pixels. Four lines leave room for segmented dialogue in either font.
enum { LOOKUP_WIDTH=600, LOOKUP_HEIGHT=126, LOOKUP_FONT=17 };
static WCHAR currentLine[LINE_CHARS];
static const WCHAR lookupClass[]=L"WA2Learning.CopyLine";
static int px(int n){return MulDiv(n,lookupDpi,96);}
static HFONT uiFont(int size,int weight,const WCHAR *name){
    return CreateFontW(-px(size),0,0,0,weight,0,0,0,DEFAULT_CHARSET,OUT_DEFAULT_PRECIS,
        CLIP_DEFAULT_PRECIS,CLEARTYPE_QUALITY,DEFAULT_PITCH,name);
}
#include "lookup_art.inc"

static void closeLookup(void){
    wantLookup=0;
    if(lookup)DestroyWindow(lookup);
}
static void toggleLookup(void){
    if(wantLookup)closeLookup();
    else wantLookup=1;
}
static void redrawLookup(void){
    clearArt();
    if(lookup)InvalidateRect(lookup,NULL,FALSE);
    if(editBox)InvalidateRect(editBox,NULL,TRUE);
}
static void notice(const WCHAR *s){
    if(!lookup)return;
    lstrcpynW(statusText,s,ARRAYSIZE(statusText));
    SetTimer(lookup,1,1450,NULL);
    InvalidateRect(lookup,NULL,FALSE);
}

#include "feedback.inc"
static RECT lookupPosition(RECT game,RECT area,int scale){
    int gap=MulDiv(12,scale,96);
    int w=min(MulDiv(LOOKUP_WIDTH,scale,96),area.right-area.left-2*gap);
    int h=min(MulDiv(LOOKUP_HEIGHT,scale,96),area.bottom-area.top-2*gap);
    int x=(game.left+game.right-w)/2,y=game.top-h-gap;
    if(y<area.top){
        if(game.bottom+h+gap<=area.bottom)y=game.bottom+gap;
        else if(max(game.left-area.left,area.right-game.right)>=w+2*gap){
            int left=(game.left-area.left>area.right-game.right);
            x=left?game.left-gap-w:game.right+gap;
            y=game.top+gap;
        }else y=game.top+gap;
    }
    x=max(area.left,min(x,area.right-w));
    y=max(area.top,min(y,area.bottom-h));
    return (RECT){x,y,x+w,y+h};
}

static WCHAR menuLabel[136];
static void menuItem(HMENU m,int id,int disabled){
    AppendMenuW(m,MF_OWNERDRAW|(disabled?MF_GRAYED:0),id,(LPCWSTR)(UINT_PTR)id);
}
static void drawMenuItem(DRAWITEMSTRUCT *item){
    HDC dc=item->hDC;
    RECT r=item->rcItem;
    int id=(int)item->itemData;
    int active=(item->itemState&ODS_SELECTED) && !(item->itemState&ODS_DISABLED);
    COLORREF tint=(item->itemState&ODS_DISABLED)?RGB(159,179,198):RGB(181,228,249);
    SetDCBrushColor(dc,active?RGB(66,86,104):RGB(35,46,59));
    FillRect(dc,&r,GetStockObject(DC_BRUSH));
    HGDIOBJ prev=SelectObject(dc,smallFont);
    SetBkMode(dc,TRANSPARENT);SetTextColor(dc,tint);
    r.left+=px(14);r.right-=px(14);
    if(id==5)DrawTextW(dc,menuLabel,-1,&r,DT_SINGLELINE|DT_VCENTER|DT_NOPREFIX|DT_END_ELLIPSIS);
    else{
        drawIcon(dc,r.left+px(6),(r.top+r.bottom)/2,px(6),id,tint);
        r.left+=px(24);
        if(id==2)DrawTextW(dc,L"Ctrl+C",-1,&r,DT_SINGLELINE|DT_VCENTER|DT_RIGHT);
        if(!(item->itemState&ODS_DISABLED))SetTextColor(dc,RGB(241,247,252));
        DrawTextW(dc,id==2?L"复制选中内容":id==3?L"标记存疑":id==6?L"译文报错":L"纠错",
                  -1,&r,DT_SINGLELINE|DT_VCENTER);
    }
    SelectObject(dc,prev);
}
static void copySelection(int allIfEmpty){
    DWORD a,b;
    SendMessageW(editBox,EM_GETSEL,(WPARAM)&a,(LPARAM)&b);
    if(a==b && !allIfEmpty)return;
    int length=a==b?lstrlenW(currentLine):(int)(b-a);
    if(!length || (a!=b && b>wcslen(currentLine)))return;
    HGLOBAL mem=GlobalAlloc(GMEM_MOVEABLE,(length+1)*sizeof(WCHAR));
    WCHAR *out=mem?GlobalLock(mem):NULL;
    if(out){
        memcpy(out,currentLine+(a==b?0:a),length*sizeof(WCHAR));
        out[length]=0;
        GlobalUnlock(mem);
        if(OpenClipboard(lookup)){
            if(EmptyClipboard()&&SetClipboardData(CF_UNICODETEXT,mem))mem=NULL;
            CloseClipboard();
        }
    }
    if(mem)GlobalFree(mem);
    notice(!mem && out?L"已复制":L"复制失败");
}
static void contextMenu(int x,int y){
    Selection s=currentSelection();
    if(s.start==s.end || menuOpen)return;
    HMENU m=CreatePopupMenu();
    if(!m)return;
    int jp=lookupLanguage==1;
    menuLabel[0]=0;
    if(jp && s.kana[0])
        swprintf(menuLabel,ARRAYSIZE(menuLabel),L"%.*ls   %.60ls%ls",min(24,s.wordEnd-s.wordStart),
                 currentLine+s.wordStart,s.kana,s.locked?L"  · 原作注音":L"");
    else if(jp && s.locked)lstrcpyW(menuLabel,L"包含原作指定注音");
    if(*menuLabel)menuItem(m,5,1);
    menuItem(m,2,0);
    if(jp){menuItem(m,3,!s.source);menuItem(m,4,s.locked || !s.source);}
    else if(lineValid)menuItem(m,6,0);
    RECT box;GetWindowRect(lookup,&box);
    MONITORINFO mi={.cbSize=sizeof(mi)};
    GetMonitorInfoW(MonitorFromWindow(lookup,MONITOR_DEFAULTTONEAREST),&mi);
    int up=box.bottom+px(jp?160:88)>mi.rcWork.bottom;
    if(x==-1 && y==-1)x=box.left+px(52);
    menuOpen=1;
    int id=TrackPopupMenu(m,TPM_RETURNCMD|TPM_NONOTIFY|TPM_RIGHTBUTTON|
        (up?TPM_BOTTOMALIGN:TPM_TOPALIGN),x,up?box.top-px(4):box.bottom+px(4),0,lookup,NULL);
    DestroyMenu(m);
    if(lookup && id==2)copySelection(0);
    if(lookup && (id==3||id==4||id==6))
        reportSelection(s,id==6?TRANSLATION:id==4?CORRECTION:UNSURE);
    menuOpen=0;
}

static LRESULT CALLBACK editKeys(HWND hwnd,UINT msg,WPARAM key,LPARAM info,
                                 UINT_PTR id,DWORD_PTR ref){
    (void)ref;
    if(msg==WM_NCDESTROY)RemoveWindowSubclass(hwnd,editKeys,id);
    if(msg==WM_SETFOCUS || msg==WM_SETFONT || msg==WM_LBUTTONDOWN || msg==WM_LBUTTONUP){
        LRESULT result=DefSubclassProc(hwnd,msg,key,info);
        // EDIT may recreate the caret when switching languages (WM_SETFONT).
        // Hide once per visible caret, leaving selection and report inputs alone.
        GUITHREADINFO gui={.cbSize=sizeof(gui)};
        if(GetGUIThreadInfo(GetCurrentThreadId(),&gui) && gui.hwndCaret==hwnd &&
           (gui.flags&GUI_CARETBLINKING))HideCaret(hwnd);
        return result;
    }
    if(msg==WM_ERASEBKGND && paper){
        HDC dc=(HDC)key;
        RECT r;GetClientRect(hwnd,&r);
        POINT origin={0},old;
        MapWindowPoints(hwnd,lookup,&origin,1);
        SetBrushOrgEx(dc,-origin.x,-origin.y,&old);
        FillRect(dc,&r,paper);
        SetBrushOrgEx(dc,old.x,old.y,NULL);
        return 1;
    }
    if(msg==WM_CONTEXTMENU){
        contextMenu(GET_X_LPARAM(info),GET_Y_LPARAM(info));return 0;
    }
    if(msg==WM_RBUTTONDOWN){SetFocus(hwnd);return 0;}
    if(msg==WM_RBUTTONUP){
        POINT p={GET_X_LPARAM(info),GET_Y_LPARAM(info)};
        ClientToScreen(hwnd,&p);contextMenu(p.x,p.y);return 0;
    }
    if(msg==WM_MOUSEWHEEL){
        wheelDelta+=GET_WHEEL_DELTA_WPARAM(key);
        int steps=wheelDelta/WHEEL_DELTA;
        wheelDelta%=WHEEL_DELTA;
        if(steps)SendMessageW(hwnd,EM_LINESCROLL,0,-2*steps);
        return 0;
    }
    if(msg==WM_KEYDOWN){
        if(key==VK_ESCAPE||key==VK_F8){
            if(!(info & (1L<<30)))PostMessageW(lookup,WM_CLOSE,0,0);
            return 0;
        }
        if(key=='A' && GetKeyState(VK_CONTROL)<0){
            SendMessageW(hwnd,EM_SETSEL,0,-1);return 0;
        }
    }
    if(msg==WM_CHAR && (key==1||key==VK_ESCAPE))return 0;
    // EDIT scrolls by moving pixels. Repaint the entire transparent viewport
    // against the stationary background, including after selection autoscroll.
    int scroll=msg==EM_LINESCROLL || msg==WM_VSCROLL || msg==EM_SCROLL ||
        msg==EM_SCROLLCARET || msg==WM_KEYDOWN || msg==WM_TIMER ||
        (msg==WM_MOUSEMOVE && (key&MK_LBUTTON));
    LRESULT top=scroll?SendMessageW(hwnd,EM_GETFIRSTVISIBLELINE,0,0):0;
    LRESULT result=DefSubclassProc(hwnd,msg,key,info);
    if(scroll && editBox==hwnd && top!=SendMessageW(hwnd,EM_GETFIRSTVISIBLELINE,0,0))
        RedrawWindow(hwnd,NULL,NULL,RDW_INVALIDATE|RDW_ERASE|RDW_UPDATENOW);
    return result;
}

static void fitEdit(HWND hwnd){
    if(!editBox || !lookupFont)return;
    RECT r;GetClientRect(hwnd,&r);
    int left=px(52),width=max(1,r.right-left-px(58));
    HDC dc=GetDC(editBox);
    HFONT old=SelectObject(dc,lookupFont);
    TEXTMETRICW tm;GetTextMetricsW(dc,&tm);
    SelectObject(dc,old);ReleaseDC(editBox,dc);
    int line=max(1,tm.tmHeight),area=max(line,r.bottom-px(28));
    int maxRows=max(1,area/line);
    RECT previous;GetClientRect(editBox,&previous);
    if(previous.right!=width)
        MoveWindow(editBox,left,(r.bottom-line*maxRows)/2,width,line*maxRows,FALSE);
    int rows=min(maxRows,max(1,(int)SendMessageW(editBox,EM_GETLINECOUNT,0,0)));
    int height=rows*line;
    MoveWindow(editBox,left,(r.bottom-height)/2,width,height,FALSE);
}
static void positionLookup(HWND owner){
    MONITORINFO mi={.cbSize=sizeof(mi)};
    RECT game;
    if(GetWindowRect(owner,&game)&&GetMonitorInfoW(MonitorFromWindow(owner,MONITOR_DEFAULTTONEAREST),&mi)){
        RECT pos=lookupPosition(game,mi.rcWork,lookupDpi);
        SetWindowPos(lookup,NULL,pos.left,pos.top,pos.right-pos.left,pos.bottom-pos.top,
                     SWP_NOZORDER|SWP_NOACTIVATE);
    }
}
#include "magpie.inc"
static int hitButton(POINT point){
    return PtInRect(&buttons[1],point)?1:PtInRect(&buttons[2],point)?2:0;
}
static LRESULT CALLBACK lookupProc(HWND hwnd,UINT msg,WPARAM w,LPARAM l){
    if(magpieChanged && msg==magpieChanged){
        checkScaler(hwnd);
        return 0;
    }
    switch(msg){
    case WM_ERASEBKGND:return 1;
    case WM_SIZE:{
        int width=LOWORD(l),height=HIWORD(l);
        if(!width||!height)return 0;
        int x=width-px(29),y=height/2,half=px(14);
        for(int i=1;i<=2;i++){
            int center=y+(i==1?-px(17):px(17));
            buttons[i]=(RECT){x-half,center-half,x+half,center+half};
        }
        HRGN shape=CreateRoundRectRgn(0,0,width+1,height+1,px(22),px(22));
        if(shape&&!SetWindowRgn(hwnd,shape,TRUE))DeleteObject(shape);
        fitEdit(hwnd);redrawLookup();return 0;
    }
    case WM_NCHITTEST:{
        POINT p={GET_X_LPARAM(l),GET_Y_LPARAM(l)};
        ScreenToClient(hwnd,&p);
        if(hitButton(p))return HTCLIENT;
        if(editBox){
            RECT t;GetWindowRect(editBox,&t);
            POINT screen={GET_X_LPARAM(l),GET_Y_LPARAM(l)};
            if(PtInRect(&t,screen))return HTCLIENT;
        }
        return HTCAPTION;
    }
    case WM_MOUSEMOVE:{
        POINT p={GET_X_LPARAM(l),GET_Y_LPARAM(l)};
        int hit=hitButton(p);
        if(hit!=hoverButton){
            hoverButton=hit;redrawLookup();
            TRACKMOUSEEVENT track={sizeof(track),TME_LEAVE,hwnd,0};
            TrackMouseEvent(&track);
        }
        return 0;
    }
    case WM_MOUSELEAVE:hoverButton=0;redrawLookup();return 0;
    case WM_LBUTTONDOWN:{
        POINT p={GET_X_LPARAM(l),GET_Y_LPARAM(l)};
        pressedButton=hitButton(p);if(pressedButton)SetCapture(hwnd);return 0;
    }
    case WM_CAPTURECHANGED:pressedButton=0;return 0;
    case WM_LBUTTONUP:{
        POINT p={GET_X_LPARAM(l),GET_Y_LPARAM(l)};
        int hit=hitButton(p),down=pressedButton;
        if(GetCapture()==hwnd)ReleaseCapture();
        if(hit && hit==down){
            if(hit==1)closeLookup();else copySelection(1);
        }
        return 0;
    }
    case WM_SETFOCUS:if(editBox)SetFocus(editBox);return 0;
    case WM_MOUSEWHEEL:
        if(editBox)SendMessageW(editBox,msg,w,l);
        return 0;
    case WM_CTLCOLORSTATIC:case WM_CTLCOLOREDIT:{
        HDC dc=(HDC)w;
        if(!paper){
            RECT box;GetClientRect(hwnd,&box);
            buildArt(dc,box.right,box.bottom);
        }
        POINT p={0};MapWindowPoints((HWND)l,hwnd,&p,1);
        SetBrushOrgEx(dc,-p.x,-p.y,NULL);
        SetBkMode(dc,TRANSPARENT);
        SetBkColor(dc,RGB(33,44,56));SetTextColor(dc,RGB(248,251,255));
        return (LRESULT)(paper?paper:GetStockObject(BLACK_BRUSH));
    }
    case WM_PAINT:{
        PAINTSTRUCT ps;
        HDC dc=BeginPaint(hwnd,&ps);
        RECT r;GetClientRect(hwnd,&r);
        if(!backdrop)buildArt(dc,r.right,r.bottom);
        if(backdrop){
            HDC tmp=CreateCompatibleDC(dc);
            HBITMAP was=SelectObject(tmp,backdrop);
            BitBlt(dc,0,0,r.right,r.bottom,tmp,0,0,SRCCOPY);
            SelectObject(tmp,was);DeleteDC(tmp);
        }
        if(statusText[0]){
            RECT bar={0,r.bottom-px(15),r.right,r.bottom};
            SetTextColor(dc,RGB(164,234,255));SetBkMode(dc,TRANSPARENT);
            HFONT old=SelectObject(dc,badgeFont);
            DrawTextW(dc,statusText,-1,&bar,DT_CENTER|DT_VCENTER|DT_SINGLELINE);
            SelectObject(dc,old);
        }
        EndPaint(hwnd,&ps);return 0;
    }
    case WM_MEASUREITEM:{
        MEASUREITEMSTRUCT *item=(MEASUREITEMSTRUCT*)l;
        if(item->CtlType!=ODT_MENU)break;
        item->itemWidth=px(*menuLabel?222:182);item->itemHeight=px(35);return TRUE;
    }
    case WM_DRAWITEM:
        if(((DRAWITEMSTRUCT*)l)->CtlType==ODT_MENU){drawMenuItem((DRAWITEMSTRUCT*)l);return TRUE;}
        break;
    case WM_TIMER:
        if(w==MAGPIE_TIMER)checkScaler(hwnd);
        if(w==1){KillTimer(hwnd,1);statusText[0]=0;InvalidateRect(hwnd,NULL,FALSE);}
        return 0;
    case WM_CLOSE:DestroyWindow(hwnd);return 0;
    case WM_DESTROY:
        unwatchScaler(hwnd);
        wantLookup=0;lookup=NULL;editBox=NULL;lookupLanguage=-1;currentLine[0]=0;
        hoverButton=pressedButton=statusText[0]=0;lineSource=NULL;lineTags=NULL;
        clearArt();
        if(lookupFont)DeleteObject(lookupFont);
        if(badgeFont)DeleteObject(badgeFont);
        if(smallFont)DeleteObject(smallFont);
        lookupFont=badgeFont=smallFont=NULL;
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
    if(!RegisterClassW(&wc) && GetLastError()!=ERROR_CLASS_ALREADY_EXISTS)return 0;
    HDC dc=GetDC(owner);
    lookupDpi=dc?GetDeviceCaps(dc,LOGPIXELSY):96;
    if(dc)ReleaseDC(owner,dc);
    badgeFont=uiFont(12,FW_SEMIBOLD,L"Microsoft YaHei UI");
    smallFont=uiFont(14,FW_NORMAL,L"Microsoft YaHei UI");
    lookup=CreateWindowExW(WS_EX_TOOLWINDOW,lookupClass,L"WA2 · F8",WS_POPUP|WS_CLIPCHILDREN,
                           0,0,px(LOOKUP_WIDTH),px(LOOKUP_HEIGHT),owner,NULL,app,NULL);
    if(!lookup){DeleteObject(smallFont);DeleteObject(badgeFont);return 0;}
    positionLookup(owner);
    editBox=CreateWindowExW(0,L"EDIT",L"",WS_CHILD|WS_VISIBLE|ES_MULTILINE|ES_READONLY|
              ES_AUTOVSCROLL|ES_NOHIDESEL,0,0,1,1,lookup,NULL,app,NULL);
    if(!editBox || !SetWindowSubclass(editBox,editKeys,1,0)){closeLookup();return 0;}
    SendMessageW(editBox,EM_SETMARGINS,EC_LEFTMARGIN|EC_RIGHTMARGIN,0);
    return 1;
}

static void updateLookup(const B *cn,const B *annotated,int segment,const Index *source,int page){
    if(!wantLookup || menuOpen)return;
    static B lastCN[1024];
    int fresh=!lookup,jp=annotated!=NULL,pageChange=lineNovel!=page;
    if(!fresh && !pageChange && segment==lineSegment && annotated==lineTags &&
       source==lineSource && (jp || !strncmp((const char*)lastCN,(const char*)cn,sizeof(lastCN))))return;
    lineNovel=page;
    if(fresh && !openLookup(keyWindow)){wantLookup=0;return;}
    lineSegment=segment;lineTags=annotated;lineSource=source;
    if(!jp)memcpy(lastCN,cn,min(sizeof(lastCN),strnlen((const char*)cn,sizeof(lastCN))+1));
    const B *raw=jp?annotated+strlen((const char*)annotated)+1:cn;
    WCHAR text[LINE_CHARS];
    lineValid=decodeLine(text,raw,jp?2048:1024,jp,segment,lineLocked)>0;
    if(!lineValid){
        lstrcpyW(text,L"当前没有可复制的台词");lineSource=NULL;
    }
    int languageChange=lookupLanguage!=jp;
    int changed=wcscmp(currentLine,text)!=0;
    if(!changed && !languageChange && !pageChange)return;
    // Replacing a history row can leave the transparent EDIT at exactly the
    // same bounds. Suppress incremental painting until text and layout agree.
    SendMessageW(editBox,WM_SETREDRAW,FALSE,0);
    if(languageChange){
        lookupLanguage=jp;
        SetWindowTextW(lookup,jp?L"WA2 · 日文原句":L"WA2 · 中文台词");
        HFONT next=uiFont(LOOKUP_FONT,FW_NORMAL,jp?L"Yu Gothic":L"Microsoft YaHei UI");
        SendMessageW(editBox,WM_SETFONT,(WPARAM)next,FALSE);
        if(lookupFont)DeleteObject(lookupFont);
        lookupFont=next;
    }
    if(changed || languageChange){
        wheelDelta=0;
        lstrcpyW(currentLine,text);
        SetWindowTextW(editBox,currentLine);
        SendMessageW(editBox,EM_SETSEL,0,0);
        SendMessageW(editBox,EM_SCROLLCARET,0,0);
    }
    fitEdit(lookup);
    SendMessageW(editBox,WM_SETREDRAW,TRUE,0);
    if(languageChange)clearArt();
    // Restore both the old text footprint and the newly centred viewport.
    RedrawWindow(lookup,NULL,NULL,RDW_INVALIDATE|RDW_ERASE|RDW_ALLCHILDREN|RDW_UPDATENOW);
    if(fresh){
        watchScaler(lookup);
        ShowWindow(lookup,SW_SHOWNOACTIVATE);
    }
}
