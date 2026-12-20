// Native test for the exact packing and diagnostic logic, no serial port.
#include "main/pixels.h"
#include <stdio.h>
#include <assert.h>
#ifdef NDEBUG
#error "Assertions are required."
#endif
static void check(uint8_t *target, unsigned r, unsigned g, unsigned b){
    assert(target[0]==g && target[1]==r && target[2]==b);
}
static unsigned words,ones,frames,zeros;
static void decode(lp_grb p) {
    uint32_t raw[171]={0x5a5a};
    raw[170]=0xa5a5;
    lp_pack(p,&raw[1]);
    assert(raw[170]==0xa5a5 && raw[0]==0x5a5a);
    for(unsigned k=0;k<168;k++){
        uint32_t sym=raw[1+k];
        assert((sym&0x80008000u)==0x8000u);
        unsigned h=(sym&0x7fffu)*25, l=(sym>>16)*25; // half nanoseconds
        bool one=h>=580*2;
        assert((one ? (h>=580*2 && h<=1000*2):(h>=220*2 && h<=380*2)) && l>=580*2 && l<=1000*2 && l+h>=1250*2);
        assert((h+l)==2600);
        assert(one==((p[k/24][(k%24)/8]>>(7-(k%8)))&1u));
        if(one)ones++;else zeros++;
        words++;
    }
    assert((raw[169]&0x80008000u)==0);
    assert((raw[169]&32767)+(raw[169]>>16)>=280*80);
    frames++;
}
int main(void){
    assert(LP_DI==38 && LP_HZ==80000000 && LP_N==7 && LP_NV==168);
    lp_grb b={{0}};
    for(unsigned n=0;n<256;n++){
        for(unsigned led=0;led<7;led++)for(unsigned c=0;c<3;c++)b[led][c]=(uint8_t)(n+led*49+c*73);
        decode(b);
    }
    for(unsigned flags=0;flags<64;flags++){
        unsigned total=0;
        for(unsigned step=0;step<12;step++){
            memset(b,0xdb,sizeof(b));
            unsigned ms=lp_frame(b,step,flags); total+=ms;
            for(unsigned i=0;i<7;i++){
                if(step<7){unsigned v=i==step?8:0;check(b[i],v,v,v);}
                else if(step<10)check(b[i],12*(step==7),12*(step==8),12*(step==9));
                else if(step==10){for(unsigned j=0;j<i;j++)assert(memcmp(b[i],b[j],3));}
                else{
                    bool good=(i==6)?(flags==63):(flags&(1u<<i))!=0;
                    check(b[i],good?0:12,good?12:0,0);
                }
                for(unsigned c=0;c<3;c++)assert(b[i][c]<=12);
            }
            decode(b);
        }
        assert(total==13800);
    }
    assert(frames==1024 && words==172032 && ones+zeros==words && ones && zeros);
    printf("PASS: 256 byte patterns, 64 diagnostic bitmaps, %u frames, %u symbols, %u zeros, %u ones.\n",frames,words,zeros,ones);
}
