// Magpie's public scaling-window contract. Only our F8 tool window changes
// position or Z order. Never treat another application's scaler as ours.
static const WCHAR magpieClass[]=L"Window_Magpie_967EB565-6F73-4E94-AE53-00CC42592A22";
static UINT magpieChanged;
enum { MAGPIE_TIMER=2 };
static struct {
    HWND scaler;
    RECT before,screen;
    int raised;
} overlay;

static int isTopmost(HWND h){
    return (GetWindowLongW(h,GWL_EXSTYLE)&WS_EX_TOPMOST)!=0;
}

static int scalerAbove(HWND viewer,HWND scaler){
    // Only examine the topmost band. A scaler can raise itself again on focus.
    HWND h=viewer;
    for(int n=0;n<64;n++){
        h=GetWindow(h,GW_HWNDPREV);
        if(!h || !isTopmost(h))break;
        if(h==scaler)return 1;
    }
    return 0;
}

static void syncScaler(HWND viewer,HWND scaler,HWND foreground){
    HWND owner=GetWindow(viewer,GW_OWNER);
    RECT screen;
    if(!owner || !scaler || !IsWindowVisible(scaler) || IsIconic(scaler) ||
       (HWND)GetPropW(scaler,L"Magpie.SrcHWND")!=owner ||
       GetPropW(scaler,L"Magpie.Windowed") ||
       !GetWindowRect(scaler,&screen) || IsRectEmpty(&screen))scaler=NULL;

    UINT flags=SWP_NOACTIVATE|SWP_NOOWNERZORDER;
    if(scaler && (!overlay.scaler || !EqualRect(&screen,&overlay.screen))){
        // GetWindowRect uses our own DPI context, unlike raw Magpie.Dest* values.
        if(!overlay.scaler && !GetWindowRect(viewer,&overlay.before))return;
        RECT pos=lookupPosition(screen,screen,lookupDpi);
        SetWindowPos(viewer,NULL,pos.left,pos.top,pos.right-pos.left,pos.bottom-pos.top,
                     flags|SWP_NOZORDER);
        overlay.screen=screen;
    }else if(!scaler && overlay.scaler){
        RECT r=overlay.before;
        if(!MonitorFromRect(&r,MONITOR_DEFAULTTONULL))positionLookup(owner);
        else SetWindowPos(viewer,NULL,r.left,r.top,r.right-r.left,r.bottom-r.top,
                          flags|SWP_NOZORDER);
    }
    overlay.scaler=scaler;

    // Keep selection, the context menu and the owned feedback dialog usable.
    int active=scaler && !IsIconic(owner) && foreground &&
        (foreground==owner || foreground==viewer || GetWindow(foreground,GW_OWNER)==viewer);
    flags|=SWP_NOMOVE|SWP_NOSIZE;
    if(active){
        if(!isTopmost(viewer)){
            if(SetWindowPos(viewer,HWND_TOPMOST,0,0,0,0,flags))overlay.raised=1;
        }else if(scalerAbove(viewer,scaler)){
            SetWindowPos(viewer,HWND_TOP,0,0,0,0,flags);
        }
    }else if(overlay.raised){
        // Do not demote a native fullscreen owner or change a pre-existing pin.
        if(isTopmost(owner) || !isTopmost(viewer) ||
           SetWindowPos(viewer,HWND_NOTOPMOST,0,0,0,0,flags))overlay.raised=0;
    }
}

static void checkScaler(HWND viewer){
    syncScaler(viewer,FindWindowW(magpieClass,NULL),GetForegroundWindow());
}

static void watchScaler(HWND viewer){
    // 0.11.x checks this property along the foreground window's owner chain.
    SetPropW(viewer,L"Magpie.ToolWindow",(HANDLE)1);
    if(!magpieChanged)magpieChanged=RegisterWindowMessageW(L"MagpieScalingChanged");
    // Also handle late initialization, missed broadcasts and scaler exits.
    SetTimer(viewer,MAGPIE_TIMER,400,NULL);
    checkScaler(viewer);
}

static void unwatchScaler(HWND viewer){
    KillTimer(viewer,MAGPIE_TIMER);
    RemovePropW(viewer,L"Magpie.ToolWindow");
    memset(&overlay,0,sizeof(overlay));
}
