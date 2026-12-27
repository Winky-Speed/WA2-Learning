// Modeless game-owned viewer. Never change the clipboard on open/selection.
#include <windowsx.h>
typedef struct {
    HWND box;
    HFONT font;
    WCHAR text[LINE_CHARS];
    SegmentMap segments;
    int start,end,valid,wheel,rows;
} LookupPane;
// Index 0 is always Chinese, index 1 Japanese. Swapping the display order
// never changes a pane's font, feedback language or ruby ownership.
static LookupPane panes[2];
static HFONT badgeFont,smallFont;
static int wantLookup,lookupLanguage=-1,activeLanguage,lineNovel,lookupDpi;
static int paired,visibleSegment,partCount,partIndex,parts[MAX_PARTS];
enum { LOOKUP_WIDTH=600, LOOKUP_HEIGHT=126, DOUBLE_HEIGHT=224, LOOKUP_FONT=17 };
static int lookupHeight(void){return paired?DOUBLE_HEIGHT:LOOKUP_HEIGHT;}
static void showPart(int index,int append);
static void scrollPane(int language,int delta);
static void activatePane(int language){
    if(activeLanguage!=language){
        SendMessageW(panes[activeLanguage].box,EM_SETSEL,0,0);
        activeLanguage=language;
    }
}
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
    for(int i=0;i<2;i++)if(panes[i].box)InvalidateRect(panes[i].box,NULL,TRUE);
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
    int h=min(MulDiv(lookupHeight(),scale,96),area.bottom-area.top-2*gap);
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
    LookupPane *pane=&panes[activeLanguage];
    if(!pane->valid)return;
    const WCHAR *currentLine=pane->text+pane->start;
    DWORD a=0,b=0;
    SendMessageW(pane->box,EM_GETSEL,(WPARAM)&a,(LPARAM)&b);
    if(a==b && !allIfEmpty)return;
    int length=a==b?pane->end-pane->start:(int)(b-a);
    if(!length || (a!=b && b>(DWORD)(pane->end-pane->start)))return;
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
    int jp=activeLanguage;
    const WCHAR *currentLine=panes[jp].text;
    menuLabel[0]=0;
    if(jp && s.kana[0])
        swprintf(menuLabel,ARRAYSIZE(menuLabel),L"%.*ls   %.60ls%ls",min(24,s.wordEnd-s.wordStart),
                 currentLine+s.wordStart,s.kana,s.locked?L"  · 原作注音":L"");
    else if(jp && s.locked)lstrcpyW(menuLabel,L"包含原作指定注音");
    if(*menuLabel)menuItem(m,5,1);
    menuItem(m,2,0);
    if(jp){menuItem(m,3,!s.source);menuItem(m,4,s.locked || !s.source);}
    else if(panes[0].valid)menuItem(m,6,0);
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

// During novel refreshes the native EDIT must not display its blank background
// or the text at line zero while it is being laid out and scrolled.
static int novelRefresh;
static int paintNovelFrame(HWND hwnd){
    RECT r;GetClientRect(hwnd,&r);
    if(!paper || IsRectEmpty(&r))return 0;
    HDC screen=GetDC(hwnd);
    if(!screen)return 0;
    HDC mem=CreateCompatibleDC(screen);
    HBITMAP frame=mem?CreateCompatibleBitmap(screen,r.right,r.bottom):NULL;
    ReleaseDC(hwnd,screen);
    HBITMAP old=frame?SelectObject(mem,frame):NULL;
    if(old){
        // Use the same pattern origin, font, selection and native wrapping as
        // ordinary EDIT painting. No changes to the clipboard or text model.
        SendMessageW(hwnd,WM_ERASEBKGND,(WPARAM)mem,0);
        DefSubclassProc(hwnd,WM_PRINTCLIENT,(WPARAM)mem,PRF_CLIENT);
        PAINTSTRUCT ps;
        HDC dst=BeginPaint(hwnd,&ps);
        if(!BitBlt(dst,0,0,r.right,r.bottom,mem,0,0,SRCCOPY))
            DefSubclassProc(hwnd,WM_PRINTCLIENT,(WPARAM)dst,PRF_CLIENT|PRF_ERASEBKGND);
        EndPaint(hwnd,&ps);
        SelectObject(mem,old);
    }
    if(frame)DeleteObject(frame);
    if(mem)DeleteDC(mem);
    return old!=NULL;
}
static LRESULT CALLBACK editKeys(HWND hwnd,UINT msg,WPARAM key,LPARAM info,
                                 UINT_PTR id,DWORD_PTR ref){
    int language=(int)ref;
    if(novelRefresh && msg==WM_PAINT && !key && paintNovelFrame(hwnd))return 0;
    if(msg==WM_SETFOCUS || msg==WM_LBUTTONDOWN || msg==WM_RBUTTONDOWN || msg==WM_CONTEXTMENU)
        activatePane(language);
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
        // A focused EDIT can receive the wheel even over its sibling.
        POINT pt={GET_X_LPARAM(info),GET_Y_LPARAM(info)};
        RECT other;
        if(paired && GetWindowRect(panes[language^1].box,&other) && PtInRect(&other,pt))
            language^=1;
        scrollPane(language,GET_WHEEL_DELTA_WPARAM(key));
        return 0;
    }
    if(dispatchShortcut(lookup,msg,key,info))
        return msg==WM_KEYDOWN || msg==WM_SYSKEYDOWN ? 0 : TRUE;
    if(msg==WM_KEYDOWN){
        if(key=='A' && GetKeyState(VK_CONTROL)<0){
            SendMessageW(hwnd,EM_SETSEL,0,-1);return 0;
        }
    }
    if(msg==WM_COPY && !panes[language].valid)return 0;
    if(msg==WM_CHAR && (key==1||key==VK_ESCAPE))return 0;
    // EDIT scrolls by moving pixels. Repaint the entire transparent viewport
    // against the stationary background, including after selection autoscroll.
    int scroll=msg==EM_LINESCROLL || msg==WM_VSCROLL || msg==EM_SCROLL ||
        msg==EM_SCROLLCARET || msg==WM_KEYDOWN || msg==WM_TIMER ||
        (msg==WM_MOUSEMOVE && (key&MK_LBUTTON));
    LRESULT top=scroll?SendMessageW(hwnd,EM_GETFIRSTVISIBLELINE,0,0):0;
    LRESULT result=DefSubclassProc(hwnd,msg,key,info);
    if(!novelRefresh && scroll && panes[language].box==hwnd && top!=SendMessageW(hwnd,EM_GETFIRSTVISIBLELINE,0,0))
        RedrawWindow(hwnd,NULL,NULL,RDW_INVALIDATE|RDW_ERASE|RDW_UPDATENOW);
    return result;
}

static void fitEdits(HWND hwnd){
    RECT r;GetClientRect(hwnd,&r);
    int left=px(52),width=max(1,r.right-left-px(58));
    for(int i=0;i<=paired;i++){
        LookupPane *pane=&panes[lookupLanguage^i];
        if(!pane->box || !pane->font)continue;
        int block=paired?r.bottom/2:r.bottom;
        int center=i*block+block/2;
        HDC dc=GetDC(pane->box);
        HFONT old=SelectObject(dc,pane->font);
        TEXTMETRICW tm;GetTextMetricsW(dc,&tm);
        SelectObject(dc,old);ReleaseDC(pane->box,dc);
        int line=max(1,tm.tmHeight);
        int maxRows=max(1,(block-px(paired?20:28))/line);
        RECT previous;GetClientRect(pane->box,&previous);
        if(previous.right!=width)
            MoveWindow(pane->box,left,center-line*maxRows/2,width,line*maxRows,FALSE);
        int rows=min(maxRows,max(1,(int)SendMessageW(pane->box,EM_GETLINECOUNT,0,0)));
        pane->rows=rows;
        MoveWindow(pane->box,left,center-rows*line/2,width,rows*line,FALSE);
    }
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
    if(dispatchShortcut(hwnd,msg,w,l))
        return msg==WM_KEYDOWN || msg==WM_SYSKEYDOWN ? 0 : TRUE;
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
        fitEdits(hwnd);redrawLookup();return 0;
    }
    case WM_NCHITTEST:{
        POINT p={GET_X_LPARAM(l),GET_Y_LPARAM(l)};
        ScreenToClient(hwnd,&p);
        if(hitButton(p))return HTCLIENT;
        for(int i=0;i<=paired;i++){
            RECT t;GetWindowRect(panes[lookupLanguage^i].box,&t);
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
    case WM_SETFOCUS:
        if(panes[activeLanguage].box)SetFocus(panes[activeLanguage].box);
        return 0;
    case WM_MOUSEWHEEL:
        {
            POINT pt={GET_X_LPARAM(l),GET_Y_LPARAM(l)};
            ScreenToClient(hwnd,&pt);
            RECT rect;GetClientRect(hwnd,&rect);
            scrollPane(lookupLanguage^(paired && pt.y>=rect.bottom/2),GET_WHEEL_DELTA_WPARAM(w));
        }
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
    case WM_CLOSE:if(!menuOpen)DestroyWindow(hwnd);return 0;
    case WM_DESTROY:
        unwatchScaler(hwnd);
        wantLookup=0;lookup=NULL;lookupLanguage=-1;paired=partCount=0;
        hoverButton=pressedButton=statusText[0]=0;lineSource=NULL;lineTags=NULL;
        clearArt();
        for(int i=0;i<2;i++)if(panes[i].font)DeleteObject(panes[i].font);
        memset(panes,0,sizeof(panes));
        if(badgeFont)DeleteObject(badgeFont);
        if(smallFont)DeleteObject(smallFont);
        badgeFont=smallFont=NULL;
        return 0;
    }
    return DefWindowProcW(hwnd,msg,w,l);
}

static int createPane(int language);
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
    if(lookupLanguage<0)lookupLanguage=0;
    activeLanguage=lookupLanguage;
    lookup=CreateWindowExW(WS_EX_TOOLWINDOW,lookupClass,L"WA2 · F8",WS_POPUP|WS_CLIPCHILDREN,
                           0,0,px(LOOKUP_WIDTH),px(lookupHeight()),owner,NULL,app,NULL);
    if(!lookup){DeleteObject(smallFont);DeleteObject(badgeFont);return 0;}
    positionLookup(owner);
    if(!createPane(0)||!createPane(1)){closeLookup();return 0;}
    return 1;
}
static int createPane(int language){
    LookupPane *p=&panes[language];
    p->font=uiFont(LOOKUP_FONT,FW_NORMAL,language?L"Yu Gothic":L"Microsoft YaHei UI");
    p->box=CreateWindowExW(0,L"EDIT",L"",WS_CHILD|ES_MULTILINE|ES_READONLY|
              ES_AUTOVSCROLL|ES_NOHIDESEL,0,0,1,1,lookup,NULL,GetModuleHandleW(NULL),NULL);
    if(!p->font || !p->box || !SetWindowSubclass(p->box,editKeys,1,language))return 0;
    SendMessageW(p->box,WM_SETFONT,(WPARAM)p->font,FALSE);
    SendMessageW(p->box,EM_SETMARGINS,EC_LEFTMARGIN|EC_RIGHTMARGIN,0);
    return 1;
}
static void resizeLookup(void){
    RECT r;GetWindowRect(lookup,&r);
    MONITORINFO mi={.cbSize=sizeof(mi)};
    GetMonitorInfoW(MonitorFromWindow(lookup,MONITOR_DEFAULTTONEAREST),&mi);
    RECT a=overlay.scaler?overlay.screen:mi.rcWork;
    int h=min(px(lookupHeight()),a.bottom-a.top);
    int y=max(a.top,min(r.top,a.bottom-h));
    HWND owner=GetWindow(lookup,GW_OWNER);
    RECT game;
    if(!overlay.scaler && GetWindowRect(owner,&game) && r.bottom<=game.top)
        y=max(a.top,r.bottom-h);
    if(overlay.scaler){
        overlay.before.top=max(mi.rcWork.top,min(overlay.before.top,mi.rcWork.bottom-h));
        overlay.before.bottom=overlay.before.top+h;
    }
    SetWindowPos(lookup,NULL,r.left,y,r.right-r.left,h,SWP_NOZORDER|SWP_NOACTIVATE);
}
// Count wrapped display lines, not script waits. The last screenful should
// end at the last visible line, even when a wheel notch spans two lines.
static int novelBottom(LookupPane *p){
    int lines=(int)SendMessageW(p->box,EM_GETLINECOUNT,0,0);
    return max(0,lines-max(1,p->rows));
}
static void showPart(int index,int append){
    if(!lookup)return;
    LookupPane *single=lineNovel && !paired?&panes[lookupLanguage]:NULL;
    int anchor=-1;
    DWORD a=0,b=0;
    // The EDIT still contains the previous text until SetWindowTextW below.
    if(single && append && single->valid){
        int top=(int)SendMessageW(single->box,EM_GETFIRSTVISIBLELINE,0,0);
        if(top<novelBottom(single))anchor=top;
        SendMessageW(single->box,EM_GETSEL,(WPARAM)&a,(LPARAM)&b);
    }
    HWND focus=GetFocus();
    int inside=focus==lookup || focus==panes[0].box || focus==panes[1].box;
    int oldRows=single?single->rows:0;
    novelRefresh=lineNovel;
    partIndex=index;
    lineSegment=partCount?parts[index]:visibleSegment;
    activeLanguage=lookupLanguage;
    for(int lang=0;lang<2;lang++){
        LookupPane *p=&panes[lang];
        if(!paired && lang!=lookupLanguage){
            p->valid=0;
            ShowWindow(p->box,SW_HIDE);
            continue;
        }
        int start=0,end=lstrlenW(p->text);
        if(partCount){
            end=p->segments.ends[lineSegment];
            start=lineSegment?p->segments.ends[lineSegment-1]:0;
            while(start<end && (p->text[start]=='\r'||p->text[start]=='\n'))start++;
        }
        p->start=start;p->end=end;p->valid=end>start;p->wheel=0;
        SendMessageW(p->box,WM_SETREDRAW,FALSE,0);
        WCHAR saved=p->text[end];
        p->text[end]=0;
        SetWindowTextW(p->box,p->valid?p->text+start:
            paired?(lang?L"本段没有日文":L"本段没有中文"):L"当前没有可复制的台词");
        p->text[end]=saved;
        if(single && a<b && b<=(DWORD)end)SendMessageW(p->box,EM_SETSEL,a,b);
        else SendMessageW(p->box,EM_SETSEL,0,0);
        if(!single)SendMessageW(p->box,EM_LINESCROLL,0,-LINE_CHARS);
    }
    fitEdits(lookup);
    if(single){
        int bottom=novelBottom(single);
        int target=anchor<0?bottom:min(anchor,bottom);
        int top=(int)SendMessageW(single->box,EM_GETFIRSTVISIBLELINE,0,0);
        if(target!=top)SendMessageW(single->box,EM_LINESCROLL,0,target-top);
    }
    for(int i=0;i<=paired;i++){
        HWND box=panes[lookupLanguage^i].box;
        SendMessageW(box,WM_SETREDRAW,TRUE,0);
        ShowWindow(box,SW_SHOWNOACTIVATE);
    }
    // Only redirect focus already inside this viewer. The old language's
    // edit may now be hidden, or moved to the lower half of the pair.
    if(inside && GetForegroundWindow()==lookup && GetFocus()!=panes[lookupLanguage].box)
        SetFocus(panes[lookupLanguage].box);
    // On same-page appends the single-language artwork never changes.
    // Repaint the parent only when the text area grew or shrank.
    int reuse=single && append && backdrop && paper;
    if(!reuse)clearArt();
    if(reuse && oldRows==single->rows)
        RedrawWindow(single->box,NULL,NULL,RDW_INVALIDATE|RDW_NOERASE|RDW_UPDATENOW);
    else
        RedrawWindow(lookup,NULL,NULL,RDW_INVALIDATE|RDW_ALLCHILDREN|RDW_UPDATENOW|
                     (lineNovel?RDW_NOERASE:RDW_ERASE));
    novelRefresh=0;
}
static void scrollPane(int language,int delta){
    LookupPane *p=&panes[language];
    p->wheel+=delta;
    int steps=p->wheel/WHEEL_DELTA;
    p->wheel%=WHEEL_DELTA;
    if(!steps || menuOpen)return;
    // Read a long paragraph to its edge first. A new notch there switches
    // both languages together and cannot cross the current page boundary.
    LRESULT before=SendMessageW(p->box,EM_GETFIRSTVISIBLELINE,0,0);
    int deltaRows=-2*steps;
    if(lineNovel && !paired && deltaRows>0)
        deltaRows=min(deltaRows,max(0,novelBottom(p)-(int)before));
    SendMessageW(p->box,EM_LINESCROLL,0,deltaRows);
    if(partCount && before==SendMessageW(p->box,EM_GETFIRSTVISIBLELINE,0,0)){
        int next=partIndex+(steps>0?-1:1);
        if(next>=0 && next<partCount)showPart(next,0);
    }
}

static void preparePanes(const B *cn,const B *annotated,int segment,int page,int jp){
    int both=settings.bilingual && annotated;
    paired=0;partCount=0;
    for(int i=0;i<=both;i++){
        int lang=jp^i;
        LookupPane *p=&panes[lang];
        const B *raw=lang?annotated+strlen((const char*)annotated)+1:cn;
        p->text[0]=0;
        if(!decodeSegments(p->text,raw,lang?2048:1024,lang,segment,
                           lang?lineLocked:NULL,&p->segments)){
            p->text[0]=0;
            if(!i)lineSource=NULL;
            return;
        }
    }
    if(!both)return;
    if(page){
        SegmentMap *a=&panes[0].segments,*b=&panes[1].segments;
        if(a->count!=b->count || a->count>MAX_PARTS)return;
        for(int j=0;j<a->count;j++){
            if(a->ends[j]>(j?a->ends[j-1]:0) || b->ends[j]>(j?b->ends[j-1]:0))
                parts[partCount++]=j;
        }
    }
    paired=1;
}

static void updateLookup(const B *cn,const B *annotated,int segment,const Index *source,int page,int jp,int history){
    if(!wantLookup || menuOpen)return;
    static B lastCN[1024];
    static int wasHistory,pendingBackstep;
    static DWORD backstepStart;
    int fresh=!lookup;
    int samePage=!fresh && lineNovel==page && annotated==lineTags &&
             source==lineSource && !strncmp((const char*)lastCN,(const char*)cn,sizeof(lastCN));
    // At the end of a reveal the live novel can briefly report N-1 between
    // two draws of N. Hold the already displayed text through that transition.
    // Don't block the game thread, infer future text, or delay real page changes.
    if(samePage && page && !history && !wasHistory && segment==visibleSegment-1){
        DWORD now=GetTickCount();
        if(!pendingBackstep)backstepStart=now;
        pendingBackstep=now-backstepStart<50;
        if(pendingBackstep)segment=visibleSegment;
    }else pendingBackstep=0;
    wasHistory=history;
    int same=samePage && segment==visibleSegment;
    if(same && lookupLanguage==jp)return;
    int append=samePage && page && !paired && lookupLanguage==jp && segment>visibleSegment;
    int oldPair=paired,previous=partIndex;
    lineNovel=page;visibleSegment=segment;lineTags=annotated;lineSource=source;
    memcpy(lastCN,cn,min(sizeof(lastCN),strnlen((const char*)cn,sizeof(lastCN))+1));
    lookupLanguage=jp;
    preparePanes(cn,annotated,segment,page,jp);
    if(fresh && !openLookup(keyWindow)){wantLookup=0;return;}
    if(!fresh && paired!=oldPair)resizeLookup();
    SetWindowTextW(lookup,paired?L"WA2 · 双语对照":jp?L"WA2 · 日文原句":L"WA2 · 中文台词");
    showPart(same && previous<partCount?previous:max(0,partCount-1),append);
    if(fresh){
        watchScaler(lookup);
        ShowWindow(lookup,SW_SHOWNOACTIVATE);
        if(configProblem)notice(configProblem==1?L"双语配置无效，已使用单语":configProblem==2?
            L"按键无效或重复，已使用默认快捷键":L"配置无效，已使用默认设置");
    }
}
