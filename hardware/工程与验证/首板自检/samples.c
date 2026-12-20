#include "main/pixels.h"
#include <stdio.h>
#include <stdlib.h>
#include <inttypes.h>

int main(int argc,char **argv) {
    unsigned flags=argc>1?(unsigned)atoi(argv[1]):63;
    uint64_t ticks=0;
    uint32_t words[LP_NV+1];
    lp_grb pix={{0}};
    printf("time_ns,level\n0,0\n");
    ticks=200;
    for(int i=-1;i<24;i++){
        unsigned ms=i<0?10:lp_frame(pix,(unsigned)i%12,flags);
        if(i>=0 && (i%12)==11) ticks+=(uint64_t)1220*80000;
        lp_pack(pix,words);
        for(int j=0;j<=LP_NV;j++) {
            for(int k=0;k<=16;k+=16) {
                unsigned w=(words[j]>>k)&65535;
                if(j<LP_NV){
                    uint64_t t=ticks*25;
                    printf("%"PRIu64".%d,%u\n",t/2,(int)((t&1)*5),w>>15);
                }
                ticks+=w&32767;
            }
        }
        ticks+=(uint64_t)ms*80000;
    }
    printf("%"PRIu64".0,1\n",ticks*25/2);
    return 0;
}