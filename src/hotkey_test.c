// Private, invisible ANSI window like the supported game. Never send real input.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <commctrl.h>
#include <stdio.h>
static int enabled, presses[4], passed;
static void closeLookup(void){}
static void switchMode(int key){presses[key-VK_F5]++;}
static int acceptsKeys(HWND window){(void)window;return enabled;}
#include "hotkeys.inc"

static LRESULT CALLBACK testWindow(HWND h,UINT msg,WPARAM key,LPARAM info){
    if(msg==WM_KEYDOWN)passed++;
    return DefWindowProcA(h,msg,key,info);
}

int main(void){
    WNDCLASSA wc={0};
    wc.lpfnWndProc=testWindow;
    wc.hInstance=GetModuleHandle(NULL);
    wc.lpszClassName="WA2LearningInputTest";
    if(!RegisterClassA(&wc))return 1;
    HWND h=CreateWindowExA(0,wc.lpszClassName,"",0,0,0,0,0,NULL,NULL,wc.hInstance,NULL);
    if(!h||!bindKeys(h))return 2;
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
    DestroyWindow(h);
    if(keyWindow)return 7;
    puts("F5-F8 taps, repeats, inactive state, forwarding and cleanup verified");
    return 0;
}
