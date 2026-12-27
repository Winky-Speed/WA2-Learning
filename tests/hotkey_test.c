// Private, invisible ANSI window like the supported game. Never send real input.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <commctrl.h>
#include <stdio.h>
static int enabled, presses[4], passed;

static void closeLookup(void){}
static void switchMode(int key){presses[key-VK_F5]++;}
static int dialogueActive(void){return enabled;}
static HWND foreground;
static DWORD menuFlags;
#define GetForegroundWindow() foreground
#define GetGUIThreadInfo(t,g) ((g)->flags=menuFlags,TRUE)
#include "hotkeys.inc"
#undef GetGUIThreadInfo
#undef GetForegroundWindow

static LRESULT CALLBACK testWindow(HWND h,UINT msg,WPARAM key,LPARAM info){
    if(msg==WM_KEYDOWN)passed++;
    return DefWindowProcA(h,msg,key,info);
}

int main(void){
    WNDCLASSA wc={0};
    wc.lpfnWndProc=testWindow;
    wc.hInstance=GetModuleHandle(NULL);
    wc.lpszClassName="WA2LearningInputTest";
    BYTE keyboard[256]={0};
    if(!SetKeyboardState(keyboard))return 20;
    if(!RegisterClassA(&wc))return 1;
    HWND h=CreateWindowExA(0,wc.lpszClassName,"",0,0,0,0,0,NULL,NULL,wc.hInstance,NULL);
    if(!h||!bindKeys(h))return 2;
    foreground=h;
    for(int k=VK_F5;k<=VK_F8;k++){
        enabled=0;
        SendMessageA(h,WM_KEYDOWN,k,1);
        SendMessageA(h,WM_KEYUP,k,0xc0000001);
        if(presses[k-VK_F5])return 3;
        enabled=1;
        // A complete tap without any rendering, then another press held down.
        SendMessageA(h,WM_KEYDOWN,k,1);
        SendMessageA(h,WM_KEYUP,k,0xc0000001);
        if(presses[k-VK_F5]!=1)return 4;
        SendMessageA(h,WM_KEYDOWN,k,1);
        for(int i=0;i<8;i++)SendMessageA(h,WM_KEYDOWN,k,0x40000001);
        SendMessageA(h,WM_KEYUP,k,0xc0000001);
        if(presses[k-VK_F5]!=2)return 5;
    }
    SendMessageA(h,WM_KEYDOWN,VK_F4,1);
    SendMessageA(h,WM_KEYDOWN,VK_F9,1);
    if(passed!=46)return 6;
    for(int k=VK_F5;k<=VK_F8;k++){
        SendMessageA(h,WM_SYSKEYDOWN,k,1);
        SendMessageA(h,WM_SYSKEYUP,k,0xc0000001);
        if(presses[k-VK_F5]!=3)return 23;
    }
    if(plainPress()){
        if(!SendMessageA(h,WM_XBUTTONDOWN,MAKEWPARAM(0,XBUTTON1),0))return 8;
        SendMessageA(h,WM_XBUTTONUP,MAKEWPARAM(0,XBUTTON1),0);
        if(presses[0]!=4)return 9;
    }
    char config[]="\xef\xbb\xbf[Lookup]\r\nBilingual=true\n[Hotkeys]\nLanguage = f8, xbutton2 ; test\nHiragana=F5\nRomaji=Insert\nLookup=F13";
    if(parseSettings(config,&settings)||!settings.bilingual||actionKey(VK_F8)!=VK_F5||
       actionKey(VK_XBUTTON1)||actionKey(VK_XBUTTON2)!=VK_F5||
       actionKey(VK_F5)!=VK_F6||actionKey(VK_INSERT)!=VK_F7||actionKey(VK_F13)!=VK_F8)return 10;
    int initial=presses[0];
    SendMessageA(h,WM_KEYDOWN,VK_F8,1);
    SendMessageA(h,WM_KEYDOWN,VK_F8,1L<<30);
    SendMessageA(h,WM_XBUTTONDOWN,MAKEWPARAM(0,XBUTTON2),0);
    SendMessageA(h,WM_XBUTTONUP,MAKEWPARAM(0,XBUTTON2),0);
    if(presses[0]!=initial+2)return 11;
    enabled=0;
    SendMessageA(h,WM_XBUTTONDOWN,MAKEWPARAM(0,XBUTTON2),0);
    if(presses[0]!=initial+2)return 12;
    // With no focused control, the active game receives WM_SYSKEYDOWN
    // without the Alt bit. Ignore repeats, Alt chords and background input.
    int before[4];
    memcpy(before,presses,sizeof(presses));
    const int remapped[4]={VK_F8,VK_F5,VK_INSERT,VK_F13};
    for(int i=0;i<4;i++){
        int k=remapped[i];
        enabled=0;
        SendMessageA(h,WM_SYSKEYDOWN,k,1);
        enabled=1;
        SendMessageA(h,WM_SYSKEYDOWN,k,1|(1L<<29));
        if(presses[i]!=before[i])return 21;
        SendMessageA(h,WM_SYSKEYDOWN,k,1);
        SendMessageA(h,WM_SYSKEYDOWN,k,1|(1L<<30));
        SendMessageA(h,WM_SYSKEYUP,k,0xc0000001);
        if(presses[i]!=before[i]+1)return 22;
    }
    char single[]="[Hotkeys]\nLanguage=F5";
    if(parseSettings(single,&settings)||actionKey(VK_XBUTTON1))return 13;
    char fourth[]="[Lookup]\nBilingual=true\n[Hotkeys]\nLanguage=F4,XButton1";
    if(parseSettings(fourth,&settings)||!settings.bilingual||actionKey(VK_F5)||
       actionKey(VK_F4)!=VK_F5||actionKey(VK_XBUTTON1)!=VK_F5)return 37;
    int count=presses[0];
    SendMessageA(h,WM_KEYDOWN,VK_F4,1);
    SendMessageA(h,WM_KEYDOWN,VK_F4,1L<<30);
    SendMessageA(h,WM_KEYUP,VK_F4,0xc0000001);
    if(presses[0]!=count+1 || dispatchShortcut(h,WM_SYSKEYDOWN,VK_F4,1L<<29))return 38;
    keyboard[VK_MENU]=0x80;
    if(!SetKeyboardState(keyboard)||dispatchShortcut(h,WM_KEYDOWN,VK_F4,1))return 39;
    keyboard[VK_MENU]=0;
    if(!SetKeyboardState(keyboard)||presses[0]!=count+1)return 40;
    const char *reserved="BGSV"
#ifdef WA2_CKGAL
        "N"
#endif
#ifdef WA2_ULTIMATE
        "J"
#endif
        ;
    for(char k='A';k<='Z';k++){
        char name[]={k+('a'-'A'),0};
        if(keyCode(name)!=(strchr(reserved,k)?0:k))return 42;
    }
    for(int i=1;i<=24;i++){
        char name[8];snprintf(name,sizeof(name),"f%d",i);
        if(keyCode(name)!=VK_F1+i-1)return 43;
    }
    if(keyCode("0")!='0'||keyCode("numpad0")!=VK_NUMPAD0||keyCode("NumAdd")!=VK_ADD||
       keyCode("comma")!=VK_OEM_COMMA||keyCode("Semicolon")!=VK_OEM_1||
       keyCode("Tab")!=VK_TAB||keyCode("Delete")!=VK_DELETE||keyCode("Pause")!=VK_PAUSE)return 44;
    char extended[]="[Hotkeys]\nLanguage=a,XButton1\nHiragana=F1\nRomaji=Comma\nLookup=Delete";
    if(parseSettings(extended,&settings))return 45;
    const UINT newKeys[]={'A',VK_F1,VK_OEM_COMMA,VK_DELETE};
    for(int i=0;i<4;i++){
        int start=presses[i];
        SendMessageA(h,WM_KEYDOWN,newKeys[i],1);
        SendMessageA(h,WM_KEYDOWN,newKeys[i],1L<<30);
        SendMessageA(h,WM_KEYUP,newKeys[i],0xc0000001);
        if(presses[i]!=start+1)return 46;
    }
    const char *bad[]={"b","G","s","V","1","9","Numpad1","Numpad9","F25","F0","Ctrl","Alt","Shift","Win",
        "Left","Up","Right","Down","Backspace","Home","End","PageUp","PageDown","Esc","Enter",
        "Alt+F4","F4,F4","F4\nLookup=F4","Space","Ctrl+J","F6","F5,F5","F5,XButton2,F13","F5\nLanguage=F7","F5\nLookup=XButton2\nRomaji=XButton2","F99",""};
    for(int i=0;i<ARRAYSIZE(bad);i++){
        char text[200];
        snprintf(text,sizeof(text),"[Lookup]\nBilingual=1\n[Hotkeys]\nLanguage=%s",bad[i]);
        if(parseSettings(text,&settings)!=2||!settings.bilingual||
            actionKey(VK_XBUTTON1)!=VK_F5||actionKey(VK_F6)!=VK_F6||actionKey('J'))return 14;
    }
    char badMode[]="[Lookup]\nBilingual=X\n[Hotkeys]\nLookup=XButton2";
    if(parseSettings(badMode,&settings)!=1||settings.bilingual||actionKey(VK_XBUTTON2)!=VK_F8)return 15;
    puts("Active window without focus, Alt exclusion and remapped system key repeats passed");
    puts("Edition-specific exclusions, F1-F24, letters, punctuation and number keys passed");
    puts("INI, dual binding, mouse side buttons, disabled state and conflict fallback passed");
    // A hidden, owned viewer avoids stealing focus or sending real keyboard input.
    settings=(Settings)LEARNING_DEFAULTS;
    lookup=CreateWindowExW(0,L"STATIC",L"",WS_POPUP,0,0,0,0,h,NULL,wc.hInstance,NULL);
    if(!lookup)return 24;
    if(dispatchShortcut(lookup,WM_KEYDOWN,VK_F5,1))return 25;
    foreground=lookup;
    count=presses[0];
    char viewerConfig[]="[Hotkeys]\nLanguage=f4,XButton1";
    if(parseSettings(viewerConfig,&settings)||
       !dispatchShortcut(lookup,WM_KEYDOWN,VK_F4,1)||
       dispatchShortcut(lookup,WM_SYSKEYDOWN,VK_F4,1L<<29)||presses[0]!=count+1)return 41;
    settings=(Settings)LEARNING_DEFAULTS;
    if(dispatchShortcut(h,WM_KEYDOWN,VK_F5,1))return 26;
    int mods[]={VK_SHIFT,VK_CONTROL,VK_MENU,VK_LWIN,VK_RWIN};
    for(int i=0;i<5;i++){
        keyboard[mods[i]]=0x80;
        if(!SetKeyboardState(keyboard) || dispatchShortcut(lookup,WM_KEYDOWN,VK_F5,1) ||
           dispatchShortcut(lookup,WM_XBUTTONDOWN,MAKEWPARAM(0,XBUTTON1),0))return 27;
        keyboard[mods[i]]=0;
    }
    if(!SetKeyboardState(keyboard))return 28;
    for(int i=0;i<4;i++){
        int n=presses[i];
        menuOpen=1;
        if(dispatchShortcut(lookup,WM_KEYDOWN,VK_F5+i,1))return 29;
        menuOpen=0;
        menuFlags=GUI_INMENUMODE;
        if(dispatchShortcut(lookup,WM_SYSKEYDOWN,VK_F5+i,1))return 30;
        menuFlags=0;
        if(!dispatchShortcut(lookup,WM_SYSKEYDOWN,VK_F5+i,1) ||
           !dispatchShortcut(lookup,WM_KEYDOWN,VK_F5+i,1L<<30))return 31;
        if(presses[i]!=n+(i!=3))return 32;
    }
    MSG m;
    if(!PeekMessageW(&m,lookup,WM_CLOSE,WM_CLOSE,PM_REMOVE) ||
       PeekMessageW(&m,lookup,WM_CLOSE,WM_CLOSE,PM_REMOVE))return 33;
    int num=presses[0];
    for(int nc=0;nc<2;nc++){
        if(!dispatchShortcut(lookup,nc?WM_NCXBUTTONDOWN:WM_XBUTTONDOWN,MAKEWPARAM(0,XBUTTON1),0) ||
           !dispatchShortcut(lookup,nc?WM_NCXBUTTONUP:WM_XBUTTONUP,MAKEWPARAM(0,XBUTTON1),0))return 34;
    }
    if(presses[0]!=num+2)return 35;
    EnableWindow(lookup,FALSE);
    if(dispatchShortcut(lookup,WM_KEYDOWN,VK_F8,1))return 36;
    DestroyWindow(lookup);lookup=NULL;
    puts("Viewer focus, modifiers, menu, disabled dialog owner, repeats and caption side keys passed");
    DestroyWindow(h);
    if(keyWindow)return 7;
    puts("F5-F8 taps, repeats, inactive state, forwarding and cleanup verified");
    return 0;
}
