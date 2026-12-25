// Register on the game's own UI thread only. A tap can begin and end between
// text draws. Windows reports the original press with bit 30 clear.
static HWND keyWindow;
static unsigned previousKeys;
static LRESULT CALLBACK subtitleKeys(HWND hwnd,UINT msg,WPARAM key,LPARAM info,
                                     UINT_PTR id,DWORD_PTR ref){
    (void)ref;
    if(msg==WM_NCDESTROY){
        RemoveWindowSubclass(hwnd,subtitleKeys,id);
        if(keyWindow==hwnd){closeLookup();keyWindow=NULL;previousKeys=0;}
    }else if(msg==WM_KEYDOWN && key>=VK_F5 && key<=VK_F8 &&
             !(info & (1L<<30)) && acceptsKeys(hwnd)){
        switchMode((int)key);
    }
    return DefSubclassProc(hwnd,msg,key,info);
}

static int bindKeys(HWND hwnd){
    if(GetWindowThreadProcessId(hwnd,NULL)!=GetCurrentThreadId())return 0;
    if(!SetWindowSubclass(hwnd,subtitleKeys,1,0))return 0;
    keyWindow=hwnd;
    return 1;
}

static void keys(void){
    if(keyWindow)return;
    HWND hwnd=GetForegroundWindow();
    DWORD pid=0;
    if(!hwnd || !GetWindowThreadProcessId(hwnd,&pid) || pid!=GetCurrentProcessId() ||
       GetAncestor(hwnd,GA_ROOTOWNER)!=hwnd){
        previousKeys=0;
        return;
    }
    // If the game renders on another thread, retain the original polling path.
    // Switch to window events only between presses to avoid double toggles.
    unsigned down=0;
    for(int i=0;i<4;i++)if(GetAsyncKeyState(VK_F5+i)<0)down|=1u<<i;
    if(!down && bindKeys(hwnd)){previousKeys=0;return;}
    if(acceptsKeys(hwnd)){
        for(int i=0;i<4;i++)
            if((down & ~previousKeys) & (1u<<i))switchMode(VK_F5+i);
    }
    previousKeys=down;
}
