/* WSE2 x64 1.1.5.9 only. Invoked immediately before updateGridActions.
   Use native slots, not equipment or pixel coordinates. No input injection. */
typedef unsigned char *Ptr;
typedef unsigned char Byte;
typedef unsigned long long U64;
typedef struct { float x,y; } Point;
#define AT(t,p,o) (*(t *)((p)+(o)))
#define I(p,o) AT(int,p,o)
#define P(p,o) AT(Ptr,p,o)
#define Q(p,o) AT(U64,p,o)
#define FN(off,type) ((type)(base+(off)))
typedef int (*Count)(Ptr);
typedef int (*Price)(Ptr,Ptr,int);
typedef void (*Action)(Ptr,Ptr,int,int);
typedef Byte (*Inside)(Ptr,Ptr,Point*);

typedef struct {
    Ptr window;                    /* cleared by native window open hook */
    Point previous;
    U64 origin, scroll;
    int side,mode,other;
    Byte seen[96];
} Stroke;
typedef struct {
    Ptr window;
    int amount,side;
    U64 item;
} Quote;

static Ptr slot(Ptr w,int side,int n) {return P(w,0xd8+8*(96*side+n));}
static Ptr item(Ptr troop,int n) {return troop+0x1a0+8*n;}
static int visible(Ptr p) {return p && !(p[0x174]&3);}
static int pressed(Ptr p) {return visible(p) && (I(p,0xd8)&0x10000);}
static int held(Ptr input) {
    return I(input,0x398) && (I(input,0x8c)||I(input,0x28c)) && !I(input,0x39c);
}
static int valid(Ptr w) {
    return (unsigned)I(w,8)<=4 && I(w,0xcd8)==2 && !I(w,0xea0)
        && I(w,0xeb8)==-1 && I(w,0xebc)==-1;
}

/* Return false to end the stroke. Don't pick up anything without space.
   Price convention in mbInventoryWindow::addCost: positive = merchant owes
   player. Reversing an uncommitted transaction uses the stored price. */
static int transfer(Ptr base,Ptr w,Ptr *troops,int side,int n,int capacity) {
    Ptr src=item(troops[side],n);
    int id=I(src,0);
    if ((unsigned)id >= (unsigned)I(base,0x697e74)) return 1;
    int other=1-side, j=0;
    while(j<capacity && I(item(troops[other],j),0)!=-1) ++j;
    if(j==capacity) return 0;
    Ptr dst=item(troops[other],j);
    /* A free backpack slot may be outside the visible scroll area. */
    /* Native chest drop rejects item kind 1 (horses). */
    if (I(w,8)==3 && other==1 && P(base,0x697e30)[id*0x770+0x6c0]==1) return 1;
    Quote *quote=(Quote *)(base+0x85a100);
    U64 original=Q(src,0);
    if(I(w,8)==2) {
        int offset=4*(96*side+n);
        int borrowed=I(w,0x6d8+offset)&1;
        int cost=borrowed ? I(w,0x9d8+offset) : FN(0x13d560,Price)(w,src,side);
        if(cost<0) return 0;
        long long balance=(long long)I(w,0xe90)+(side ? -cost : cost);
        if(!valid(w) || Q(src,0)!=original || I(dst,0)!=-1) return 0;
        /* An expensive slot must not cancel the rest of the gesture. */
        if(balance < -(long long)I(troops[0],0x4a0) || balance>I(troops[1],0x4a0)) return 1;
        if(!borrowed) {
            quote->amount=cost;
            quote->side=side;
            quote->item=original;
        }
    }
    Action action=FN(0x13e210,Action);
    action(w,src,side,n);
    if(I(w,0xea0)!=1) return I(w,0xea0)==0 && Q(src,0)==original;
    if(I(src,0)!=-1 || Q(w,0xea4)!=original || I(dst,0)!=-1) return 0;
    if(I(w,8)==2 && !w[0xeac]) quote->window=w;
    action(w,dst,other,j);
    quote->window=0;
    return !I(w,0xea0) && Q(dst,0)==original;
}

void sweep(Ptr w,Ptr base) {
    Stroke *s=(Stroke *)(base+0x85a040);
    Ptr in=base+0x6dbd10, wm=base+0x6c1aa0;
    Ptr active=s->window;
    s->window=0;
    /* mbGameScreen::openWindow writes m_showCursor here. m_blockCursor
       can be set during normal trades. +0xd30 is the context menu mesh. */
    if(!held(in) || !valid(w) || !wm[0xd00]) return;
    Ptr g=P(base,0x697e40);
    if(!g || !P(g,0x13e70)) return;
    int ids[2]={I(g,0x42c),I(w,0x14)};
    if(ids[0]==ids[1]) return;
    Ptr troops[2];
    int count[2];
    for(int k=0;k<2;k++) {
        if((unsigned)ids[k]>=(unsigned)I(g,0x13e78)) return;
        troops[k]=P(g,0x13e70)+(U64)ids[k]*0xa28;
        /* updateGridActions and open use nine slots for the temporary
           discard inventory, even if its backing troop has more storage. */
        count[k]=(!I(w,8) && ids[k]==I(g,0x430)) ? 9 : FN(0x28c620,Count)(troops[k]);
        if(count[k]<=0 || count[k]>96) return;
    }
    Point now=AT(Point,wm,0x20);
    if(pressed(P(w,0x68)) || pressed(P(w,0x70))) {
        /* Only arm from an actual native inventory press. Leave that click,
           including the engine's normal full-bag behaviour, to Warband. */
        for(int k=0;k<2;k++) {
            Ptr grid=P(w,0x68+k*8),view=P(w,0x78+k*8);
            if(!pressed(grid) || !visible(view) || !slot(w,k,0)) continue;
            for(int i=0;i<count[k];i++) if(pressed(slot(w,k,i))) {
                s->side=k;
                s->other=ids[1];
                s->mode=I(w,8);
                s->previous=now;
                s->origin=Q(slot(w,k,0),0x154);
                s->scroll=Q(view,0x7a8);
                for(int j=0;j<96;j++) s->seen[j]=(i==j);
                s->window=w;
                return;
            }
        }
        return;
    }
    if(active!=w || s->mode!=I(w,8) || s->other!=ids[1]) return;
    int side=s->side;
    Ptr grid=P(w,0x68+8*side),view=P(w,0x78+8*side);
    if(!visible(grid)||!visible(view)||!grid[0x1db]||!slot(w,side,0)) return;
    if(Q(view,0x7a8)!=s->scroll || Q(slot(w,side,0),0x154)!=s->origin) return;
    Point prev=s->previous;
    float dx=now.x-prev.x,dy=now.y-prev.y;
    if(dx==0 && dy==0) {s->window=w;return;}
    /* Sample the segment in travel order. Use the same native aspect and
       clipping transforms as the container. Never continue across panels. */
    Inside hit=FN(0x2e2200,Inside);
    if(!hit(P(view,0x260),view,&now)) return;
    float length=(dx<0?-dx:dx)+(dy<0?-dy:dy);
    if(!(length<=1.5f)) return;
    int steps=1+(int)(length*256);
    for(int i=1;i<=steps;i++) {
        float t=(float)i/(float)steps;
        Point p={prev.x+t*dx,prev.y+t*dy};
        if(i==steps) p=now;
        if(!hit(P(view,0x260),view,&p)) continue;
        for(int j=0;j<count[side];j++) {
            Ptr cell=slot(w,side,j);
            if(s->seen[j] || !visible(cell) || !hit(grid,cell,&p)) continue;
            s->seen[j]=1;
            if(!held(in) || !valid(w) ||
               !transfer(base,w,troops,side,j,count[1-side])) return;
            break;
        }
    }
    s->previous=now;
    s->window=w;
}
