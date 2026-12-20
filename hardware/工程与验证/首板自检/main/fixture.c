// LittlePaw A2.5, standalone first-article visual aid. No network, no eFuse or app flash writes.
#include <stdio.h>
#include <inttypes.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_flash.h"
#include "esp_psram.h"
#include "esp_heap_caps.h"
#include "driver/i2c_master.h"
#include "driver/rmt_tx.h"
#include "driver/rmt_encoder.h"
#include "pixels.h"

_Static_assert(sizeof(rmt_symbol_word_t)==sizeof(uint32_t),"RMT layout changed");
_Static_assert(LP_NV+2<192,"One complete frame must fit");
static rmt_channel_handle_t led;
static rmt_encoder_handle_t copy_encoder;
static uint32_t txbuf[LP_NV+1];
static i2c_master_bus_handle_t i2c;
static const uint8_t addresses[4]={0x20,0x51,0x18,0x40}; // U15,U5,U6,U8

static void open_led(void) {
    rmt_tx_channel_config_t cfg={
        .gpio_num=LP_DI,.clk_src=RMT_CLK_SRC_APB,.resolution_hz=LP_HZ,
        .mem_block_symbols=192,.trans_queue_depth=1
    };
    rmt_copy_encoder_config_t enc={};
    ESP_ERROR_CHECK(rmt_new_tx_channel(&cfg,&led));
    ESP_ERROR_CHECK(rmt_new_copy_encoder(&enc,&copy_encoder));
    ESP_ERROR_CHECK(rmt_enable(led));
}

static void show(const lp_grb pix) {
    rmt_transmit_config_t cfg={.loop_count=0,.flags.eot_level=0};
    lp_pack(pix,txbuf);
    ESP_ERROR_CHECK(rmt_transmit(led,copy_encoder,txbuf,sizeof(txbuf),&cfg));
    ESP_ERROR_CHECK(rmt_tx_wait_all_done(led,1000));
}

static bool psram_sample(void) {
    if(!esp_psram_is_initialized()||esp_psram_get_size()!=8u*1024*1024)return false;
    const unsigned n=256u*1024u/sizeof(uint32_t);
    volatile uint32_t *p=heap_caps_malloc(n*sizeof(uint32_t),MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
    if(!p)return false;
    bool ok=true;
    for(unsigned inv=0;ok && inv<2;inv++){
        uint32_t seed=inv?0x5aa53cc3u:0xa55ac33cu;
        for(unsigned j=0;j<n;j++) p[j]=seed^(0x9E3779B9u*j);
        for(unsigned j=0;j<n;j++) if(p[j]!=(seed^(0x9E3779B9u*j))){ok=false;break;}
    }
    heap_caps_free((void*)p);
    return ok;
}

// Register pointer selections only. Do not set the time or erase a pre-existing OS flag.
static i2c_master_dev_handle_t rtc_dev;
static bool rtc_sample(uint8_t *sec,uint8_t *ctl,unsigned *stopped) {
    uint8_t first=0,regs[5]={0};
    if(i2c_master_transmit_receive(rtc_dev,&first,1,regs,sizeof(regs),100)!=ESP_OK)return false;
    *ctl=regs[0];
    *stopped=(regs[4]>>7)&1;
    uint8_t tens=(regs[4]>>4)&7,ones=regs[4]&15;
    if((*ctl&0xa1u)||tens>5||ones>9)return false; // no test mode, running, 7pF
    *sec=(uint8_t)(10*tens+ones);
    return true;
}
static bool rtc_ticks(void) {
    if(!rtc_dev){
        i2c_device_config_t dev={.dev_addr_length=I2C_ADDR_BIT_LEN_7,
            .device_address=0x51,.scl_speed_hz=100000};
        if(i2c_master_bus_add_device(i2c,&dev,&rtc_dev)!=ESP_OK){
            rtc_dev=NULL;return false;
        }
    }
    uint8_t a=255,b=255,ctl=255;
    unsigned os=0;
    bool ok=rtc_sample(&a,&ctl,&os);
    if(ok){
        vTaskDelay(pdMS_TO_TICKS(1220));
        ok=rtc_sample(&b,&ctl,&os);
    }
    unsigned delta=(60u+b-a)%60u;
    ok=ok&&(delta==1||delta==2);
    printf("RTC 7pF control=%02x seconds=%u,%u os=%u tick=%u\n",ctl,a,b,os,(unsigned)ok);
    return ok;
}

static unsigned measure(void) {
    uint32_t size=0,id=0;
    bool flash=esp_flash_get_physical_size(NULL,&size)==ESP_OK && size==16u*1024*1024 &&
               esp_flash_read_id(NULL,&id)==ESP_OK && id==0xef4018u;
    bool dram=psram_sample();
    unsigned bits=(flash?1u:0u)|(dram?2u:0u);
    if(!i2c){
        i2c_master_bus_config_t bus={
          .i2c_port=I2C_NUM_0,.sda_io_num=11,.scl_io_num=10,
          .clk_source=I2C_CLK_SRC_DEFAULT,.glitch_ignore_cnt=7,
          .flags.enable_internal_pullup=false
        };
        if(i2c_new_master_bus(&bus,&i2c)!=ESP_OK)i2c=NULL;
    }
    for(unsigned i=0;i<4;i++){
        if(i2c && i2c_master_probe(i2c,addresses[i],50)==ESP_OK)bits|=1u<<(i+2);
    }
    if((bits&8u) && !rtc_ticks())bits&=~8u;
    printf("LP-A2.5 flash=%"PRIu32" id=%06"PRIx32" sample_psram=%u ack20=%u rtc51=%u ack18=%u ack40=%u result=%02X\n",
           size,id,(bits>>1)&1u,(bits>>2)&1u,(bits>>3)&1u,(bits>>4)&1u,(bits>>5)&1u,bits);
    fflush(stdout);
    return bits;
}

void app_main(void) {
    lp_grb pix={{0}};
    open_led();
    show(pix);
    vTaskDelay(pdMS_TO_TICKS(10));
    for(;;) {
        unsigned flags=0;
        for(unsigned step=0;step<12;step++){
            if(step==11)flags=measure();
            unsigned ms=lp_frame(pix,step,flags);
            show(pix);
            vTaskDelay(pdMS_TO_TICKS(ms));
        }
    }
}
