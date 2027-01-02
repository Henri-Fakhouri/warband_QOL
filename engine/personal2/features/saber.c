/* Single player release pulse. No per-frame timers, saved pointers or item numbers. */
#include <stdint.h>
typedef uint8_t *Ptr;
typedef struct { float x,y,z,w; } Vec;
#define I(p,o) (*(int32_t *)((p)+(o)))
#define F(p,o) (*(float *)((p)+(o)))
#define P(p,o) (*(Ptr *)((p)+(o)))

static Ptr agent(Ptr m, int i, int type) {
    if (i < 0 || i >= I(m,12) || !P(m,40)) return 0;
    Ptr page = P(P(m,40),8*(i>>4));
    if (!page) return 0;
    Ptr a = page + 0x9640*(i&15);
    return I(a,8) && I(a,12)==i && I(a,0x28)==type && I(a,0x30)==1 ? a : 0;
}

static int matches(Ptr name, const char *key, int n) {
    if (!P(name,8) || I(name,20) != n) return 0;
    for (int i=0; i<n; ++i)
        if (P(name,8)[i] != key[i]) return 0;
    return 1;
}

static int wielded(Ptr b, Ptr a, int *damage) {
    int slot = I(a,0xa78);
    if ((unsigned)slot >= 4) return -1;
    int id = I(a,0xa1c + 8*slot);
    if (id < 0 || id >= I(b,0x697e74) || !P(b,0x697e30)) return -1;
    Ptr name = P(b,0x697e30) + (uintptr_t)id*0x770 + 0x90;
    const char saberKey[] = "itm_qol_lightsaber";
    const char bonkKey[] = "itm_qol_giant_bonk";
    if (matches(name, bonkKey, sizeof(bonkKey)-1)) *damage = 2; /* blunt */
    else if (matches(name, saberKey, sizeof(saberKey)-1)) *damage = 1; /* pierce */
    else return -1;
    return id;
}

/* Return true to suppress the separate stock contact/parry pass. */
int saber(Ptr b, Ptr a, int release) {
    if (!(b[0x859f05]&16) || I(b,0x6e1978) || b[0x76c219]) return 0;
    Ptr m = P(b,0x697e48);
    if (!m || !a || I(a,0x2a0)!=2) return 0;
    int self = I(m,0xc0), count = I(m,12);
    if (count < 1 || count > 65536 || agent(m,self,0)!=a) return 0;
    int damage;
    int item = wielded(b,a,&damage);
    if (item < 0) return 0;
    if (!release) return 1;
    typedef int (*Relation)(Ptr,int,int);
    typedef void (*Shatter)(Ptr,int,Vec*,Vec*);
    typedef float (*Strike)(Ptr,int,int,Ptr);
    /* Pass 0 strikes hostile horses while their enemy riders are still alive (so
       getAgentRelation returns -1); Pass 1 then strikes all hostile humans. */
    for (int pass=0; pass<2; ++pass) {
        int type = pass==0 ? 1 : 0;
        for (int i=0; i<count; ++i) {
            if (i==self) continue;
            if (P(b,0x697e48)!=m || agent(m,self,0)!=a) return 1;
            if (type==1 && i==I(a,0x110)) continue;
            Ptr v=agent(m,i,type);
            if (!v) continue;
            float x=F(v,0x3c), y=F(v,0x40), z=F(v,0x44);
            float dx=x-F(a,0x3c), dy=y-F(a,0x40), dz=z-F(a,0x44);
            float d2=dx*dx+dy*dy;
            if (!(d2<=4.8f*4.8f && dz>=-2.0f && dz<=2.0f)) continue;
            if (((Relation)(b+0x170520))(m,self,i)!=-1) continue;
            float d;
            __asm__("sqrtss %1,%0" : "=x"(d) : "x"(d2));
            Vec pos={x,y,z+1.1f,0}, dir={d>0.001f?dx/d:1,d>0.001f?dy/d:0,0,0};
            /* damageShield checks the off-hand item kind and invokes the break effects. */
            if (type==0 && (unsigned)I(v,0xa7c)<4) {
                ((Shatter)(b+0x5bf50))(v,99999,&pos,&dir);
                if (P(b,0x697e48)!=m || agent(m,self,0)!=a) return 1;
                if (agent(m,i,0)!=v) continue;
            }
            _Alignas(16) uint8_t hit[0x90];
            for (int j=0;j<sizeof(hit);++j) ((volatile uint8_t *)hit)[j]=0;
            I(hit,8)=self;
            *(Vec *)(hit+12)=pos;
            *(Vec *)(hit+28)=dir;
            *(Vec *)(hit+44)=dir;
            I(hit,0x3c)=type==1 ? 0 : 8;
            F(hit,0x44)=10000.0f;
            I(hit,0x50)=damage;
            I(hit,0x54)=item;
            I(hit,0x8c)=1;
            ((Strike)(b+0x170c80))(m,self,i,hit);
        }
    }
    return 1;
}
