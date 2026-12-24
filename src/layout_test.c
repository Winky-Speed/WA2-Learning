#include "text.c"
int main(){
    for(int language=0;language<2;language++)for(int mode=0;mode<=2;mode++){
        japanese=language;reading=mode;
        switchMode(VK_F5);
        if(japanese==language||reading!=mode)return 5;
        switchMode(VK_F5);
        if(japanese!=language||reading!=mode)return 6;
        for(int m=1;m<=2;m++){
            japanese=language;reading=mode;
            switchMode(m==KANA?VK_F6:VK_F7);
            if(!japanese||reading!=((language&&m==mode)?ORIGINAL:m))return 7;
        }
    }
    FILE *f=fopen("WA2Text.dat","rb");
    if(!f)return 2;
    fread(&count,4,1,f);fread(&bytes,4,1,f);
    entries=malloc(count*sizeof(Index));data=malloc(bytes);
    fread(entries,sizeof(Index),count,f);fread(data,1,bytes,f);
    fclose(f);
    int n=0,fail=0,clipped=0;int low=100;
    int checks=0,standard=0,timed=0;
    for(U i=0;i<count;i++){
        const Index *current=entries+i;
        int size=min(255,(int)i+1);
        if(byId(current->name,current->id)!=current)return 3;
        remember(current,size);
        int page=current->name[0]=='5'||current->name[0]=='7';
        int rows=page?1:min(4,size);
        int offsets[3]={0,(size-rows)/2,size-rows};
        for(int j=0;j<3;j++)for(int r=0;r<rows;r++){
            int expected=offsets[j]+rows-1-r;
            const B *cn=data+entries[i-expected].offset;
            int age=-1;
            const B *jp=historyLine(r,size,offsets[j],page,cn,current->name,current->id,&age);
            if(age!=expected||jp!=cn+strlen((const char*)cn)+1){
                printf("history mismatch %s %u row %d offset %d\n",current->name,current->id,r,offsets[j]);
                return 4;
            }
            checks++;
        }
    }
    printf("%d history rows matched\n",checks);
    for(U i=0;i<count;i++){
        B *cn=data+entries[i].offset;
        B *jp=cn+strlen((const char*)cn)+1;
        novel=entries[i].name[0]=='5'||entries[i].name[0]=='7';
        B line[2048], expected[2048];
        B *raw=jp+strlen((char*)jp)+1;
        if(!sentence(line,jp,0,0)||strcmp((char*)line,(char*)raw))return 11;
        int k=0,w=0;
        for(B *p=raw;*p;){
            if(*p=='\\'&&p[1]=='k'){
                expected[w]=0;
                if(!sentence(line,jp,1,k)||strcmp((char*)line,(char*)expected))return 12;
                k++;p+=2;
            }else{
                if(dbl(*p))expected[w++]=*p++;
                expected[w++]=*p++;
            }
        }
        expected[w]=0;
        if(!sentence(line,jp,1,k)||strcmp((char*)line,(char*)expected))return 13;
        if(k||strstr((char*)raw,"<W")||strstr((char*)raw,"<w")||strstr((char*)raw,"<S"))timed++;else standard++;
        for(reading=ORIGINAL;reading<=ROMAJI;reading++){
            n++;
            if(!layout(jp)){fail++;if(fail<=12)printf("layout %s:%u\n",entries[i].name,entries[i].id);continue;}
            for(int j=0;j<total;j++){
                Char q=items[j];
                if(q.small && (reading==ORIGINAL || q.advance<=0 || q.advance>LABEL_SIZE))return 14;
                if(q.small && q.advance<low)low=q.advance;
                if(q.small && reading==KANA){
                    if(!((q.code&255)==0x82 && q.code>>8>=159 && q.code>>8<=241)
                       && q.code!=0x5b81 && q.code!=0x4081)return 8;
                }
                if(q.small && reading==ROMAJI && (q.code>=128||!latin_index[q.code]))return 9;
                if(q.x>=(novel?1120:784)||q.y>(novel?616:99))clipped++;
            }
        }
    }
    printf("%u messages %d layouts %d skipped %d overflows minimum glyph width %d\n",count,n,fail,clipped,low);
    printf("%d regular entries, %d entries with timing controls\n",standard,timed);
    return fail||clipped;
}
