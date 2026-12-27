// Read only from this game's directory. ASCII INI names and values, UTF-8 comments.
#include <stdio.h>
#include <string.h>
enum { LANGUAGE, HIRAGANA, ROMAJI_KEY, LOOKUP_KEY, LANGUAGE_ALT, BIND_COUNT };
typedef struct { int bilingual; UINT key[BIND_COUNT]; } Settings;
#define LEARNING_DEFAULTS {0,{VK_F5,VK_F6,VK_F7,VK_F8,VK_XBUTTON1}}
static Settings settings=LEARNING_DEFAULTS;
static int configProblem;

static char *trimConfig(char *p){
    p+=strspn(p," \t\r");
    char *end=p+strlen(p);
    while(end>p && strchr(" \t\r",end[-1]))*--end=0;
    return p;
}
static UINT keyCode(const char *s){
    // WA2 polls whole keyboard ranges. Reserve the keys it actually consumes,
    // including 1-9 on both number rows (choice selection).
    if(*s && !s[1]){
        unsigned char c=(unsigned char)*s;
        if(c=='0')return c;
        if(c>='a' && c<='z')c-='a'-'A';
        if(c<'A'||c>'Z'||strchr("BGSV",c))return 0;
#ifdef WA2_CKGAL
        if(c=='N')return 0;
#endif
#ifdef WA2_ULTIMATE
        if(c=='J')return 0;
#endif
        return c;
    }
    if((*s=='f'||*s=='F') && s[1]>='1' && s[1]<='9'){
        int n=s[1]-'0';
        if(s[2]){
            if(s[2]<'0'||s[2]>'9'||s[3])return 0;
            n=n*10+s[2]-'0';
        }
        return n<=24?VK_F1+n-1:0;
    }
    // Use names for punctuation: comma, semicolon and equals have INI syntax.
    static const struct { const char *name; UINT vk; } named[]={
        {"XButton1",VK_XBUTTON1},{"XButton2",VK_XBUTTON2},
        {"Insert",VK_INSERT},{"Delete",VK_DELETE},{"Tab",VK_TAB},{"Pause",VK_PAUSE},
        {"CapsLock",VK_CAPITAL},{"NumLock",VK_NUMLOCK},{"ScrollLock",VK_SCROLL},
        {"Numpad0",VK_NUMPAD0},{"NumAdd",VK_ADD},{"NumSubtract",VK_SUBTRACT},
        {"NumMultiply",VK_MULTIPLY},{"NumDivide",VK_DIVIDE},{"NumDecimal",VK_DECIMAL},
        {"Minus",VK_OEM_MINUS},{"Equals",VK_OEM_PLUS},{"Comma",VK_OEM_COMMA},
        {"Period",VK_OEM_PERIOD},{"Semicolon",VK_OEM_1},{"Slash",VK_OEM_2},
        {"Backtick",VK_OEM_3},{"LeftBracket",VK_OEM_4},{"Backslash",VK_OEM_5},
        {"RightBracket",VK_OEM_6},{"Quote",VK_OEM_7},{"OEM102",VK_OEM_102}
    };
    for(int i=0;i<ARRAYSIZE(named);i++)
        if(!lstrcmpiA(s,named[i].name))return named[i].vk;
    return 0;
}

static int parseSettings(char *p,Settings *result){
    const Settings defaults=LEARNING_DEFAULTS;
    Settings opt=defaults;
    unsigned seen=0;
    int section=0,invalid=0;
    if(!strncmp(p,"\xef\xbb\xbf",3))p+=3;
    while(*p){
        char *line=p;
        p+=strcspn(p,"\n");
        if(*p)*p++=0;
        line[strcspn(line,";#")]=0;
        line=trimConfig(line);
        if(!*line)continue;
        if(*line=='['){
            section=!lstrcmpiA(line,"[Lookup]")?1:!lstrcmpiA(line,"[Hotkeys]")?2:0;
            if(!section)invalid|=2;
            continue;
        }
        char *value=strchr(line,'=');
        if(!value || !section){invalid|=section==1?1:2;continue;}
        *value++=0;
        line=trimConfig(line);value=trimConfig(value);
        if(section==1){
            if(lstrcmpiA(line,"Bilingual") || (seen&16))invalid|=1;
            else if(!lstrcmpiA(value,"true")||!lstrcmpA(value,"1"))opt.bilingual=1;
            else if(lstrcmpiA(value,"false") && lstrcmpA(value,"0"))invalid|=1;
            seen|=16;
        }else{
            static const char *names[]={"Language","Hiragana","Romaji","Lookup"};
            int i=0;
            while(i<4 && lstrcmpiA(line,names[i]))i++;
            if(i==4 || (seen&(1u<<i))){invalid|=2;continue;}
            seen|=1u<<i;
            if(i==LANGUAGE){
                char *other=strchr(value,',');
                opt.key[LANGUAGE_ALT]=0;
                if(other){
                    *other++=0;
                    opt.key[LANGUAGE_ALT]=keyCode(trimConfig(other));
                    if(!opt.key[LANGUAGE_ALT])invalid|=2;
                }
            }
            if(!(opt.key[i]=keyCode(trimConfig(value))))invalid|=2;
        }
    }
    for(int i=0;i<BIND_COUNT;i++)
        for(int j=0;j<i;j++)if(opt.key[i]==opt.key[j])invalid|=2;
    if(invalid&1)opt.bilingual=0;
    if(invalid&2)memcpy(opt.key,defaults.key,sizeof(opt.key));
    *result=opt;
    return invalid;
}

static void loadSettings(void){
    static int loadedSettings;
    if(loadedSettings)return;
    loadedSettings=1;
    WCHAR file[MAX_PATH];
    DWORD n=GetModuleFileNameW(NULL,file,MAX_PATH);
    if(!n || n>=MAX_PATH)return;
    while(n && file[n-1]!='\\')n--;
    if(!n || n+ARRAYSIZE(L"WA2-Learning.ini")>MAX_PATH)return;
    lstrcpyW(file+n,L"WA2-Learning.ini");
    FILE *f=_wfopen(file,L"rb");
    if(!f)return;
    char input[8193];
    size_t len=fread(input,1,sizeof(input),f);
    configProblem=ferror(f)||len==sizeof(input)||memchr(input,0,len)?3:0;
    fclose(f);
    if(!configProblem){
        input[len]=0;
        configProblem=parseSettings(input,&settings);
    }
}
static int actionKey(UINT code){
    if(!code)return 0;
    for(int i=0;i<BIND_COUNT;i++)if(settings.key[i]==code)
        return i==LANGUAGE_ALT?VK_F5:VK_F5+i;
    return 0;
}
static UINT sideKey(WPARAM w){
    return HIWORD(w)==XBUTTON1?VK_XBUTTON1:HIWORD(w)==XBUTTON2?VK_XBUTTON2:0;
}
static int plainPress(void){
    return GetKeyState(VK_CONTROL)>=0 && GetKeyState(VK_SHIFT)>=0 && GetKeyState(VK_MENU)>=0 &&
           GetKeyState(VK_LWIN)>=0 && GetKeyState(VK_RWIN)>=0;
}
