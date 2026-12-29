/* Warband 1.174 WSE2 x64 1.1.5.9. Only UI and camera state are written.
   Pendor Enhanced mission slots verified in the compiled campaign scripts. */
typedef unsigned char *Ptr;
typedef unsigned long long U;
typedef struct {float x,y;} Vec;
typedef struct {float x,y,z,w;} Pos;
#define A(t,p,o) (*(t*)((p)+(o)))
#define I(p,o) A(int,p,o)
#define P(p,o) A(Ptr,p,o)
#define F(p,o) A(float,p,o)
#define FN(off,t) ((t)(base+(off)))
#define LIMIT 24
typedef struct {Ptr party; const char *label;} Target;
typedef struct {Ptr widget; const char *label; int arrow;} Pin;
typedef struct {Ptr popup; int cursor, giverCursor; Pin pins[LIMIT]; char names[LIMIT][24];} State;
typedef struct {int n; Target t[LIMIT];} List;
typedef void (*Update)(Ptr,float);
typedef unsigned char (*Key)(Ptr,int);
typedef void (*Init)(Ptr,const char*);
typedef Ptr (*Make)(Ptr,Ptr,Ptr,float,float,float);
typedef void (*One)(Ptr);
typedef void (*Color)(Ptr,unsigned);
typedef void (*Text)(Ptr,Vec*,Ptr);
typedef void (*Move)(Ptr,Vec*);
static int eq(Ptr s,const char *id){
    int n=I(s,20); Ptr str=P(s,8);
    if(!str || (unsigned)n>64)return 0;
    for(int i=0;i<n;i++)if(!id[i] || str[i]!=id[i])return 0;
    return !id[n];
}
static int slot(Ptr s,int i){
    if(!P(s,0) || A(U,s,8)<A(U,s,0)+8*(i+1))return -1;
    U x=A(U,P(s,0),8*i);
    return x<=0x7fffffff?(int)x:-1;
}
static Ptr raw(Ptr g,int i){
    if(i<0 || i>=I(g,0x13db4))return 0;
    Ptr page=P(P(g,0x13dd0),8*(i>>4));
    if(!page)return 0;
    Ptr p=page+0x5810*(i&15);
    return I(p,8)==1 && I(p,12)>0?p:0;
}
static Ptr party(Ptr base,Ptr g,int id){
    if(id<=0 || id>=I(g,0x13de8))return 0;
    int i=FN(0x86160,int(*)(Ptr,int))(g+0x4f8,id);
    Ptr p=raw(g,i);
    return p && I(p,12)==id?p:0;
}
static int kind(Ptr base,Ptr p,const char *id){
    if(!p)return 0;
    unsigned t=I(p,0x134);
    return t<(unsigned)I(base,0x697e6c) && eq(P(base,0x697eb0)+t*0x128+0x48,id);
}
static void pin(List *l,Ptr p,const char *text){
    if(!p || l->n>=LIMIT)return;
    for(int i=0;i<l->n;i++)if(l->t[i].party==p)return;
    l->t[l->n].party=p;l->t[l->n++].label=text;
}
static void add(List *l,Ptr p,const char *text){
    if(p && !(I(p,0x158)&0x100))pin(l,p,text);
}
static Ptr lord(Ptr base,Ptr g,int id){
    if(id<=0 || id>=I(g,0x13e78))return 0;
    Ptr t=P(g,0x13e70)+id*0xa28;
    Ptr p=party(base,g,slot(t+0xa08,10));
    if(!p || I(p,0x178)<=0 || !P(p,0x160) || I(P(p,0x160),4)!=id)return 0;
    if(p[0x1ac])return party(base,g,I(p,0x1a8));
    return p;
}
/* Verify the actual prisoner roster rather than assuming a captive is
   still at the castle named when the quest was issued. */
static Ptr captive(Ptr g,int id){
    if(id<=0 || id>=I(g,0x13e78))return 0;
    for(int i=0;i<I(g,0x13db4);i++){
        Ptr p=raw(g,i);
        if(!p || !P(p,0x160) || (unsigned)I(p,0x178)>4096)continue;
        for(int j=0;j<I(p,0x178);j++){
            Ptr row=P(p,0x160)+28*j;
            if(I(row,4)==id && (row[8]&1) && I(row,0)>0)return p;
        }
    }
    return 0;
}
/* The native quest giver survives the objective stage. Resolve the
   current roster, never a noble's home fief or last sighting. */
static Ptr giver(Ptr base,Ptr g,int id,int *held){
    Ptr t=P(g,0x13e70)+id*0xa28;
    Ptr p=lord(base,g,id);
    if(p)return p;
    Ptr prison=party(base,g,slot(t+0xa08,8));
    if(prison && P(prison,0x160) && (unsigned)I(prison,0x178)<4096){
        for(int j=0;j<I(prison,0x178);j++){
            Ptr r=P(prison,0x160)+28*j;
            if(I(r,4)==id && I(r,0)>0 && (r[8]&1)){
                *held=1;
                return prison[0x1ac]?party(base,g,I(prison,0x1a8)):prison;
            }
        }
    }
    /* Pendor center slots 24 and 25 contain the local merchant and
       guildmaster/elder. Restrict lookups to towns and villages. */
    for(int i=0;i<I(g,0x13db4);i++){
        p=raw(g,i);
        if(!p)continue;
        int type=slot(p+0x52d0,0);
        if((type==3 || type==4) && (slot(p+0x52d0,25)==id ||
            (type==3 && slot(p+0x52d0,24)==id)))return p;
    }
    return 0;
}
static void givers(Ptr base,Ptr g,List *l,State *s){
    if(!P(g,0x13ed0)||!P(g,0x13dd0)||!P(g,0x13e70)||
       (unsigned)I(g,0x13db4)>100000 || (unsigned)I(g,0x13ed8)>4096)return;
    for(int i=0;i<I(g,0x13ed8) && l->n<LIMIT;i++){
        Ptr q=P(g,0x13ed0)+i*0x6b8;
        if((I(q,0x1b8)&0x300)!=0x100)continue;
        int id=I(q,0x694);
        if(id<=0 || id>=I(g,0x13e78))id=slot(q+0x6a0,6);
        if(id<=0 || id>=I(g,0x13e78))continue;
        int held=0;
        Ptr p=giver(base,g,id,&held);
        if(!p || (I(p,0x158)&0x100))continue;
        Ptr name=P(g,0x13e70)+id*0xa28+8;
        Ptr str=P(name,8);
        int n=I(name,20);
        char *buf=s->names[l->n];
        const char *prefix=held?"Held: ":"";
        int j=0;
        while(prefix[j]){buf[j]=prefix[j];j++;}
        if(str && (unsigned)n<256){
            int len=n<20-j?n:20-j;
            while(len && len<n && (str[len]&192)==128)len--;
            for(int k=0;k<len;k++)buf[j++]=str[k];
        }
        buf[j]=0;
        pin(l,p,j?buf:"Giver");
    }
}
static void find(Ptr base,Ptr g,List *l){
    int groups=0;
    if(!P(g,0x13ed0)||!P(g,0x13dd0)||!P(g,0x13e70)||!P(base,0x697eb0)
       ||(unsigned)I(g,0x13db4)>100000 || (unsigned)I(g,0x13ed8)>4096)return;
    for(int i=0;i<I(g,0x13ed8);i++){
        Ptr q=P(g,0x13ed0)+i*0x6b8, s=q+0x6a0;
        if((I(q,0x1b8)&0x1f00)!=0x100)continue;
#define Q(id) eq(q+0x170,"qst_" #id)
        if(Q(deal_with_looters))groups|=1;
        else if(Q(bring_back_runaway_serfs))groups|=2;
        else if(Q(follow_spy))groups|=4;
        else if(Q(learn_where_merchant_brother_is))groups|=8;
        /* Lairs keep pf_disabled until discovered. Mark the quest's exact
           live party without enabling it or touching spotting flags. */
        else if(Q(destroy_bandit_lair))pin(l,party(base,g,slot(s,8)),"Lair");
        else if(Q(track_down_bandits)||Q(troublesome_bandits))
            add(l,party(base,g,slot(s,8)),"Bandits");
        else if(Q(marauding_jatu))add(l,party(base,g,slot(s,8)),"Jatu");
        else if(Q(kidnapped_girl)){
            Ptr p=party(base,g,slot(s,8));
            if(kind(base,p,"pt_bandits_awaiting_ransom"))add(l,p,"Ransom");
        }
        else if(Q(escort_merchant_caravan))add(l,party(base,g,slot(s,8)),"Caravan");
        else if(Q(hunt_down_fugitive))add(l,party(base,g,slot(s,1)),"Fugitive");
        else if(Q(rescue_prisoner)||Q(rescue_lord_by_replace)||Q(deliver_message_to_prisoner_lord))
            add(l,captive(g,slot(s,2)),"Prisoner");
        else if(Q(deal_with_night_bandits)||Q(deliver_cattle)||Q(deal_with_bandits_at_lords_village)||Q(collect_taxes)||Q(deliver_wine)||
                Q(move_cattle_herd)||Q(train_peasants_against_bandits)||Q(eliminate_bandits_infesting_village))
            add(l,party(base,g,slot(s,1)),"Quest");
        else if(Q(deliver_message)||Q(deliver_message_to_enemy_lord)||Q(collect_debt)||
                Q(capture_enemy_hero)||Q(report_to_army))add(l,lord(base,g,slot(s,2)),"Lord");
#undef Q
    }
    if(!groups)return;
    for(int i=0;i<I(g,0x13db4);i++){
        Ptr p=raw(g,i);
        if(!p || p[0x1ac])continue;
        if((groups&1)&&kind(base,p,"pt_looters_quest"))add(l,p,"Looters");
        if((groups&2)&&kind(base,p,"pt_runaway_serfs"))add(l,p,"Serfs");
        if((groups&4)&&kind(base,p,"pt_spy"))add(l,p,"Spy");
        if((groups&8)&&kind(base,p,"pt_leaded_looters"))add(l,p,"Hostages");
    }
}
static float ab(float x){return x<0?-x:x;}
static void draw(Ptr base,Ptr popup,Pin *pin,const char *text,int arrow,Vec pos){
    U a[9],b[9]; Vec size;
    Init init=FN(0x371f70,Init);
    if(!pin->widget){
        init((Ptr)a,"");
        pin->widget=FN(0x385a70,Make)(popup,(Ptr)a,(Ptr)a,pos.x,pos.y,.021f);
        if(!pin->widget)return;
        FN(0x384b30,One)(pin->widget); /* skip hit testing */
        FN(0x383730,Color)(pin->widget,0x10000); /* native font outline */
    }
    int named=(U)text>=(U)(base+0x85a200) && (U)text<(U)(base+0x85b000);
    char msg[24];msg[0]=(char)arrow;msg[1]=' ';
    int j=0;while(text[j]&&j<20){msg[j+2]=text[j];j++;}
    msg[j+2]=0;
    if(pin->label!=text || pin->arrow!=arrow || (named && !eq(pin->widget+0x1e8,msg))){
        FN(0x384780,Color)(pin->widget,named?0xff7cfff1:0xffffd253);
        init((Ptr)b,msg);
        FN(0x3847c0,Text)(pin->widget,&size,(Ptr)b);
        pin->label=text;pin->arrow=arrow;
    }
    FN(0x384c10,Move)(pin->widget,&pos);
    FN(0x384b20,One)(pin->widget);
}
static float dot(Pos *a,Pos d){return a->x*d.x+a->y*d.y+a->z*d.z;}
void track(Ptr w,float dt,Ptr base){
    State *s=(State*)(base+0x85a200);
    Ptr g=P(base,0x697e40),wm=base+0x6c1aa0,pop=P(w,0x68);
    Update update=FN(0x14c5d0,Update);
    if(!(base[0x859f02]&1) || !g || !pop || P(wm,8)==P(wm,0) ||
       P(P(wm,8),-8)!=pop || P(pop,0)!=base+0x5d09f0){
        update(w,dt);return;
    }
    if(s->popup!=pop){
        s->popup=pop;s->cursor=s->giverCursor=0;
        for(int i=0;i<LIMIT;i++){s->pins[i].widget=0;s->pins[i].label=0;}
    }
    List list;list.n=0;
    find(base,g,&list);
    List people;people.n=0;
    givers(base,g,&people,s);
    Ptr in=base+0x6dbd10;
    int keys=(base[0x859f00]&128) && !P(wm,24) && !I(in,0x398) && !I(in,0x39c)
       && !I(in,0x8c) && !I(in,0x28c) && !I(in,0xc0) && !I(in,0xf0);
    if(keys && people.n && FN(0x306f70,Key)(in,63)){
        if(s->giverCursor>=people.n)s->giverCursor=0;
        Ptr p=people.t[s->giverCursor++].party;
        A(Vec,w,0x2a8)=A(Vec,p,0xa8);
    }else if(keys && list.n && FN(0x306f70,Key)(in,64)){
        if(s->cursor>=list.n)s->cursor=0;
        Ptr p=list.t[s->cursor++].party;
        A(Vec,w,0x2a8)=A(Vec,p,0xa8);
    }
    for(int i=0;i<people.n;i++){
        Target t=people.t[i];
        int j=0;
        while(j<list.n && list.t[j].party!=t.party)j++;
        if(j<list.n)list.t[j].label=t.label;
        else pin(&list,t.party,t.label);
    }
    update(w,dt);
    /* Camera basis and perspective frustum from mbMapWindow::updateCamera. */
    Ptr cam=w+0x184;
    Pos *axis=(Pos*)(cam+0xc8);
    float h=F(pop,0x168),width=F(pop,0x164);
    int used=0;
    Vec positions[LIMIT];
    for(int i=0;i<list.n && cam[0] && h>.3f && width>.5f;i++){
        Pos d=A(Pos,list.t[i].party,0xa8);
        d.x-=axis[3].x;d.y-=axis[3].y;d.z-=axis[3].z;
        float z=-dot(axis+2,d);
        float x=dot(axis,d)*F(cam,0x118)/F(cam,0x10c);
        float y=dot(axis+1,d)*F(cam,0x118)/F(cam,0x110);
        int arrow='v';
        if(z>.01f && ab(x)<.79f*z && ab(y)<.77f*z){x/=z;y/=z;}
        else {
            /* Behind the camera, point along the ground plane. */
            if(z<=.01f){x=d.x*axis->x+d.y*axis->y;y=d.x*axis[1].x+d.y*axis[1].y;}
            float m=ab(x)>ab(y)?ab(x):ab(y);
            if(!(m>0))continue;
            arrow=ab(x)>ab(y)?(x>0?'>':'<'):(y>0?'^':'v');
            x=x/m*.79f;y=y/m*.77f;
        }
        Vec pos={width*.5f*(1+x)-.006f,h*.5f*(1+y)+.008f};
        if(!(pos.x>=0 && pos.x<width && pos.y>=0 && pos.y<h))continue;
        /* Leave space for names at the right edge. */
        int named=(U)list.t[i].label>=(U)s && (U)list.t[i].label<(U)(s+1);
        if(named && pos.x>width-.205f)pos.x=width-.205f;
        if(named || ab(y)>.769f || ab(x)>.789f){
            for(int j=0;j<used;j++)if(ab(positions[j].x-pos.x)<(named?.20f:.106f) && ab(positions[j].y-pos.y)<.022f){
                pos.y+=y>0?-.024f:.024f;
            }
        }
        positions[used]=pos;
        draw(base,pop,&s->pins[used++],list.t[i].label,arrow,pos);
    }
    for(int i=used;i<LIMIT;i++)if(s->pins[i].widget)FN(0x384b10,One)(s->pins[i].widget);
}
