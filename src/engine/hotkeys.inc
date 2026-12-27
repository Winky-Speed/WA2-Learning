// Only the game window and its own lookup UI can dispatch learning actions.
static HWND keyWindow,lookup;
static int menuOpen;
static unsigned previousKeys;
#include "config.inc"

static int inputReady(HWND root){
    if(!root || menuOpen || GetForegroundWindow()!=root || !IsWindowEnabled(root) ||
       !plainPress())return 0;
    GUITHREADINFO gui={.cbSize=sizeof(gui)};
    return GetGUIThreadInfo(GetCurrentThreadId(),&gui) &&
           !(gui.flags & (GUI_INMENUMODE|GUI_SYSTEMMENUMODE|GUI_POPUPMENUMODE|GUI_INMOVESIZE));
}

// Return nonzero for a handled binding. The caller preserves the original
// game's normal key forwarding. Never destroy an EDIT inside its callback.
static int dispatchShortcut(HWND root,UINT msg,WPARAM key,LPARAM info){
    int viewer=root && root==lookup;
    int side=msg==WM_XBUTTONDOWN || msg==WM_XBUTTONDBLCLK || msg==WM_XBUTTONUP;
    // The viewer's draggable background is HTCAPTION (non-client).
    if(viewer && (msg==WM_NCXBUTTONDOWN || msg==WM_NCXBUTTONDBLCLK || msg==WM_NCXBUTTONUP))
        side=1;
    if(!side && msg!=WM_KEYDOWN && msg!=WM_SYSKEYDOWN)return 0;
    // With no focused control, even an ordinary key can arrive as a system
    // key. Leave Alt shortcuts (context bit 29) to the window manager.
    if(!side && (info & (1L<<29)))return 0;
    int action=actionKey(side?sideKey(key):(UINT)key);
    if(viewer && !side && key==VK_ESCAPE)action=VK_F8;
    if(!action || !inputReady(root))return 0;
    if(viewer && (!keyWindow || GetWindow(root,GW_OWNER)!=keyWindow))return 0;
    int close=viewer && action==VK_F8;
    if(!close && !dialogueActive())return 0;
    if(side ? (msg!=WM_XBUTTONUP && msg!=WM_NCXBUTTONUP) : !(info & (1L<<30))){
        if(close)PostMessageW(root,WM_CLOSE,0,0);
        else switchMode(action);
    }
    return 1;
}

static LRESULT CALLBACK subtitleKeys(HWND hwnd,UINT msg,WPARAM key,LPARAM info,
                                     UINT_PTR id,DWORD_PTR ref){
    (void)ref;
    if(msg==WM_NCDESTROY){
        RemoveWindowSubclass(hwnd,subtitleKeys,id);
        if(keyWindow==hwnd){closeLookup();keyWindow=NULL;previousKeys=0;}
    }else if(dispatchShortcut(hwnd,msg,key,info) && msg!=WM_KEYDOWN){
        return msg==WM_SYSKEYDOWN?0:TRUE;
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
    loadSettings();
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
    for(int i=0;i<BIND_COUNT;i++)
        if(settings.key[i] && GetAsyncKeyState(settings.key[i])<0)down|=1u<<i;
    if(!down && bindKeys(hwnd)){previousKeys=0;return;}
    if((down & ~previousKeys) && inputReady(hwnd) && dialogueActive()){
        for(int i=0;i<BIND_COUNT;i++)
            if((down & ~previousKeys) & (1u<<i))switchMode(actionKey(settings.key[i]));
    }
    previousKeys=down;
}
