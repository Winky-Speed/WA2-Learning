// F8 window art, in logical pixels. Build a supersampled background only
// when the size, language, mode or button state changes. No extra asset files.
#include <math.h>
enum { AA=3 };
static int hi(int x){return px(x)*AA;}
static HBITMAP backdrop;
static HBRUSH paper;
static int hoverButton,pressedButton;
static RECT buttons[3];
static WCHAR statusText[48];
static COLORREF mixColor(COLORREF a,COLORREF b,int pct){
    int k=100-pct;
    return RGB((GetRValue(a)*k+GetRValue(b)*pct)/100,
               (GetGValue(a)*k+GetGValue(b)*pct)/100,
               (GetBValue(a)*k+GetBValue(b)*pct)/100);
}

static void brushColor(HDC dc,COLORREF c){
    SelectObject(dc,GetStockObject(DC_BRUSH));SetDCBrushColor(dc,c);
    SelectObject(dc,GetStockObject(NULL_PEN));
}
static void strokePath(HDC dc,POINT *pts,int n,int width,COLORREF c){
    HPEN pen=CreatePen(PS_SOLID,max(1,width),c);
    HGDIOBJ was=SelectObject(dc,pen);Polyline(dc,pts,n);
    SelectObject(dc,was);DeleteObject(pen);
}

// All three designs have sixfold symmetry. Store one branch in each local frame.
typedef struct {float x,y;} Vertex;
static void project(POINT *p,const Vertex *v,int n,int x,int y,float unit,double angle,int mirror){
    double cs=cos(angle)*unit,sn=sin(angle)*unit;
    for(int i=0;i<n;i++){
        double a=mirror?-v[i].x:v[i].x,b=v[i].y;
        p[i].x=(LONG)(x+cs*a-sn*b+.5);
        p[i].y=(LONG)(y+sn*a+cs*b+.5);
    }
}
static void snowflake(HDC dc,int kind,int x,int y,int diameter,int opacity){
    const COLORREF bg=RGB(35,46,58);
    COLORREF ice=mixColor(bg,RGB(191,229,255),opacity);
    COLORREF frost=mixColor(bg,RGB(148,202,237),opacity);
    const double step=3.141592653589793/3;
    float u=(float)diameter/(kind==2?94:100);
    POINT points[800];
    brushColor(dc,ice);
    if(kind==2){
        static const Vertex side[]={
            {0,-44},{1.45,-41},{1.3,-39},{3,-39},{2.6,-38},{1.3,-37},{1.3,-36.2},
            {3.7,-36.5},{3,-35},{1.3,-34},{1.3,-32.5},{3,-33.5},{2.2,-31.3},
            {7.3,-33.8},{8.5,-33.3},{7.5,-31.7},{5,-30.5},{4.6,-29},{2.3,-28.6},
            {1.42,-26.6},{1.42,-20.2},{2.5,-20.2},{4.6,-22.6},{5.4,-22},{3.2,-19.3},
            {4.8,-19.35},{7.45,-21.8},{7.7,-25.65},{8.55,-26.5},{9.5,-25.9},
            {9.55,-23.2},{11.35,-24.6},{12.7,-24.7},{10.75,-21.55},{13.97,-24.197}};
        static const Vertex inner[]={
            {7.1,0},{8,-1.7},{10.25,-3.4},{12,-5.2},{12.35,-2.15},{13.95,-2.05},
            {14.6,-4.4},{15.9,-4.15},{16.52,-2.63},{17.05,-2.7},{17.6,-4.6},
            {18.7,-4.5},{21,-2.75},{21.7,0}};
        int sizes[7]={0},n=0;
        for(int i=0;i<6;i++){
            double theta=step*(i+.05);
            project(points+n,side,ARRAYSIZE(side)-1,x,y,u,theta,0);
            n+=ARRAYSIZE(side)-1;
            for(int j=ARRAYSIZE(side)-1;j>0;j--)project(points+n++,side+j,1,x,y,u,theta+step,1);
        }
        sizes[0]=n;
        for(int i=0;i<6;i++){
            double theta=step*(i+.05);
            project(points+n,inner,ARRAYSIZE(inner),x,y,u,theta,0);
            n+=ARRAYSIZE(inner);
            for(int j=ARRAYSIZE(inner)-2;j>0;j--)project(points+n++,inner+j,1,x,y,u,theta+3*step,1);
            sizes[i+1]=2*ARRAYSIZE(inner)-2;
        }
        SetPolyFillMode(dc,ALTERNATE);
        PolyPolygon(dc,points,sizes,7);
        return;
    }
    static const Vertex prism[]={{0,-48},{5,-38},{2.4,-30},{2.4,-10},{0,-4},{-2.4,-10},{-2.4,-30},{-5,-38}};
    static const Vertex barbs[]={{-10,-33},{0,-25},{10,-33},{8.8,-27.5},{0,-20},{-8.8,-27.5}};
    static const Vertex shard[]={{0,-35},{4.8,-17},{0,-11},{-4.8,-17}};
    static const Vertex fern[]={{0,-48},{1.9,-44},{1.7,-40},{6.4,-44},{6,-40},{1.65,-35},{1.65,-32},
        {10.1,-39},{9.4,-34.1},{1.9,-26},{1.9,-22},{13.8,-31.5},{13.3,-26.2},{2.25,-15},{2.5,-5},{0,-3}};
    static const Vertex spur[]={{0,-32},{2,-27},{1.6,-21},{5.4,-24.4},{4.4,-19},{1.9,-16},{0,-11},
        {-1.9,-16},{-4.4,-19},{-5.4,-24.4},{-1.6,-21},{-2,-27}};
    for(int i=0;i<6;i++){
        double angle=(i-(kind?0:4./60))*step;
        #define PETAL(v,a,m) project(points,v,ARRAYSIZE(v),x,y,u,a,m);Polygon(dc,points,ARRAYSIZE(v))
        brushColor(dc,frost);
        if(kind){PETAL(spur,angle+.5*step,0);}else{PETAL(shard,angle+.5*step,0);}
        brushColor(dc,ice);
        if(kind){PETAL(fern,angle,0);PETAL(fern,angle,1);}
        else{PETAL(prism,angle,0);PETAL(barbs,angle,0);}
        #undef PETAL
    }
    for(int j=0;j<=12;j++){
        float r=kind?(j%2?7:11.6):(j%2?13:18);
        points[j]=(POINT){(LONG)(x+r*u*sin(step*j*.5)+.5),(LONG)(y-r*u*cos(step*j*.5)+.5)};
    }
    strokePath(dc,points,13,(int)(3*u+.5),ice);
}

static void roundBox(HDC dc,RECT r,int radius,COLORREF color){
    brushColor(dc,color);
    RoundRect(dc,r.left,r.top,r.right,r.bottom,radius*2,radius*2);
}
static void drawIcon(HDC dc,int x,int y,int s,int icon,COLORREF ink){
    HPEN pen=CreatePen(PS_SOLID,max(1,s/6),ink);
    HGDIOBJ old=SelectObject(dc,pen);
    SelectObject(dc,GetStockObject(HOLLOW_BRUSH));
    if(icon==1){
        MoveToEx(dc,x-s,y-s,NULL);LineTo(dc,x+s+1,y+s+1);
        MoveToEx(dc,x-s,y+s,NULL);LineTo(dc,x+s+1,y-s-1);
    }else if(icon==2){
        RoundRect(dc,x-s/2,y-s/2,x+s,y+s,s/2,s/2);
        MoveToEx(dc,x-s/2,y+s/2,NULL);LineTo(dc,x-s,y+s/2);LineTo(dc,x-s,y-s);
        LineTo(dc,x+s/2,y-s);LineTo(dc,x+s/2,y-s/2);
    }else if(icon==3){
        MoveToEx(dc,x-s,y+s,NULL);LineTo(dc,x-s,y-s);LineTo(dc,x+s,y-s*2/3);
        LineTo(dc,x+s,y+s/3);LineTo(dc,x-s,y);
    }else{
        MoveToEx(dc,x-s,y+s,NULL);LineTo(dc,x-s*2/3,y+s/3);LineTo(dc,x+s/2,y-s);
        LineTo(dc,x+s,y-s/2);LineTo(dc,x-s/3,y+s*2/3);LineTo(dc,x-s,y+s);
    }
    SelectObject(dc,old);DeleteObject(pen);
}
static void clearArt(void){
    if(paper)DeleteObject(paper);
    if(backdrop)DeleteObject(backdrop);
    backdrop=NULL;paper=NULL;
}
static void buildArt(HDC dc,int width,int height){
    if(width<=0||height<=0)return;
    int w=width*AA,h=height*AA;
    HDC src=CreateCompatibleDC(dc),dst=CreateCompatibleDC(dc);
    HBITMAP big=CreateCompatibleBitmap(dc,w,h);
    backdrop=CreateCompatibleBitmap(dc,width,height);
    HGDIOBJ a=SelectObject(src,big),b=SelectObject(dst,backdrop);
    RECT all={0,0,w,h};
    roundBox(src,all,0,RGB(43,64,81));
    roundBox(src,(RECT){AA,AA,w-AA,h-AA},hi(10),RGB(32,42,53));
    for(int k=0;k<64;k++){
        COLORREF color=mixColor(RGB(32,42,53),RGB(36,46,58),k*100/63);
        RECT col={AA+(w-2*AA)*k/64,AA,AA+(w-2*AA)*(k+1)/64,h-AA};
        SetDCBrushColor(src,color);FillRect(src,&col,GetStockObject(DC_BRUSH));
    }
    for(int r=100;r>0;r-=3){
        brushColor(src,mixColor(RGB(32,42,53),RGB(43,69,89),100-r));
        Ellipse(src,hi(6-r),hi(18-r),hi(6+r),hi(18+r));
    }
    // C2 SVG coordinates and radii in hundredths of a logical pixel. Scale
    // the full diameter before rounding so small specks stay distinct at 96 DPI.
    static const struct { int x,y,r100; } specks[]={
        {27,86,100},{48,8,100},{71,77,135},{97,15,130},{108,71,75},{146,7,70},
        {165,41,110},{76,9,100},{188,88,90},{64,51,60},{108,92,85}
    };
    brushColor(src,RGB(102,136,149));
    for(int i=0;i<(int)ARRAYSIZE(specks);i++){
        int d=MulDiv(2*specks[i].r100*AA,lookupDpi,100*96);
        int left=w-hi(211-specks[i].x)-d/2,top=hi(1+specks[i].y)-d/2;
        Ellipse(src,left,top,left+d,top+d);
    }
    const int opacity=17;
    snowflake(src,0,w-hi(29),hi(20),hi(22),opacity);
    snowflake(src,1,w-hi(90),hi(17),hi(34),opacity);
    snowflake(src,2,w-hi(71),hi(70),hi(54),opacity);
    if(paired){
        RECT divider={hi(18),h/2-AA/2,w-hi(51),h/2-AA/2+AA};
        SetDCBrushColor(src,RGB(56,79,97));FillRect(src,&divider,GetStockObject(DC_BRUSH));
    }
    for(int row=0;row<=paired;row++){
        int cx=hi(27),cy=(paired?(1+2*row)*h/4:h/2)-hi(10);
        for(int i=0;i<6;i++){
            static const Vertex lines[]={{0,0},{0,-10},{0,-5},{-3,-8},{0,-5},{3,-8}};
            POINT pts[6];
            project(pts,lines,6,cx,cy,(float)hi(10)/10,i*3.14159265/3,0);
            strokePath(src,pts,6,hi(2),RGB(172,235,255));
        }
    }
    for(int i=1;i<=2;i++){
        RECT r=buttons[i];r.left*=AA;r.top*=AA;r.right*=AA;r.bottom*=AA;
        int focus=pressedButton==i||hoverButton==i;
        if(i==2||focus)roundBox(src,r,hi(7),i==1?RGB(183,65,73):focus?RGB(59,96,118):RGB(48,69,85));
        drawIcon(src,(r.left+r.right)/2,(r.top+r.bottom)/2,hi(i==1?5:7),i,
                 i==1?RGB(207,219,232):RGB(164,234,255));
    }
    SetStretchBltMode(dst,HALFTONE);
    SetBrushOrgEx(dst,0,0,NULL);
    StretchBlt(dst,0,0,width,height,src,0,0,w,h,SRCCOPY);
    SetBkMode(dst,TRANSPARENT);SetTextColor(dst,RGB(180,216,234));
    HGDIOBJ prev=SelectObject(dst,badgeFont);
    for(int row=0;row<=paired;row++){
        int cy=paired?(1+2*row)*height/4:height/2;
        RECT tag={0,cy+px(3),px(54),height};
        DrawTextW(dst,(lookupLanguage^row)?L"JP":L"中",-1,&tag,DT_CENTER|DT_SINGLELINE);
    }
    if(paired && partCount>1){
        WCHAR position[24];
        swprintf(position,ARRAYSIZE(position),L"%d/%d",partIndex+1,partCount);
        RECT page={width-px(56),height-px(28),width-px(3),height};
        DrawTextW(dst,position,-1,&page,DT_CENTER|DT_SINGLELINE);
    }
    SelectObject(dst,prev);
    SelectObject(src,a);SelectObject(dst,b);
    paper=CreatePatternBrush(backdrop);
    DeleteDC(src);DeleteDC(dst);DeleteObject(big);
}
