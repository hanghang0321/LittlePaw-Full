// LP A2 production test, low-level V6 symbols at 80 MHz. Not application firmware.
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
enum { LP_N=7, LP_DI=38, LP_HZ=80000000, LP_NV=24*LP_N,
       LP_T0H=27, LP_T0L=77, LP_T1H=54, LP_T1L=50,
       LP_GAP_HALF=16000, LP_DIM=12 };
typedef uint8_t lp_grb[LP_N][3];
static inline uint32_t lp_word(bool one) {
    return (uint32_t)(one ? LP_T1H : LP_T0H) | 0x8000u |
        ((uint32_t)(one ? LP_T1L : LP_T0L) << 16);
}
static inline void lp_pack(const lp_grb pix, uint32_t *out) {
    size_t k=0;
    for (unsigned i=0; i<LP_N; ++i)
        for (unsigned chan=0; chan<3; ++chan)
            for (unsigned bit=128; bit; bit>>=1) {
                out[k++]=lp_word((pix[i][chan]&bit)!=0);
            }
    out[k]=(uint32_t)LP_GAP_HALF | ((uint32_t)LP_GAP_HALF<<16);
}
static inline void lp_rgb(uint8_t g[3], uint8_t r, uint8_t green, uint8_t b) {
    g[0]=green; g[1]=r; g[2]=b;
}
// Steps 0..6 scan the chain, 7..9 use single colours, 10 a rainbow, 11 a diagnostic bar.
static inline unsigned lp_frame(lp_grb out, unsigned step, unsigned tests) {
    memset(out,0,sizeof(lp_grb));
    if (step<LP_N) {lp_rgb(out[step],8,8,8); return 400;}
    if (step<10) {
        const unsigned ix[3]={1,0,2};
        for (unsigned i=0;i<LP_N;i++) out[i][ix[step-7]]=LP_DIM;
        return 1000;
    }
    if (step==10) {
        const uint8_t rgb[LP_N][3]={{12,0,0},{12,4,0},{10,9,0},{0,12,0},{0,8,9},{0,0,12},{8,0,10}};
        for (unsigned i=0;i<LP_N;i++) lp_rgb(out[i],rgb[i][0],rgb[i][1],rgb[i][2]);
        return 2000;
    }
    for(unsigned i=0; i<LP_N; i++) {
        bool pass=(i==6) ? tests==0x3fu : ((tests>>i)&1u);
        if(pass)lp_rgb(out[i],0,LP_DIM,0);
        else lp_rgb(out[i],LP_DIM,0,0);
    }
    return 6000;
}
