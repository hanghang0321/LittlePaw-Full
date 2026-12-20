"""Optional LittlePaw A2.5 assembly intent checks, separate from CAM physical tests."""
from source_io import *
from assembly_check import onepad

def contracts(h,chips,bom,routes,vias):
    roles={};nc='NC'
    def require(ok,label,d):
        if not ok:issue(h,'functional assignment / '+label,d)
    def pins(r,exp,code=None,paste=None):
        c=chips[r]
        exp=exp if isinstance(exp,dict)else dict(enumerate(exp.split(),1))
        assigns={}
        for n,want in exp.items():
            val=unique(p['net']for p in c['pads']if p['pin']==str(n))
            require(bool(val and val.startswith('unconnected-')) if want==nc else val==want,r,[n,want,val])
            assigns[str(n)]=val
        if code:require(r in bom and bom[r][3]==code,r+' source',[code,bom.get(r)])
        if paste:
            pp={p['pin']for p in c['pads']if 'Paste'in p['layers']}
            require(pp==set(paste.split()),r+' selected pads',[paste,sorted(pp)])
        roles[r]=assigns
    omitted='C26 C27 C61 D3 R83 R41 P1'.split()
    for r in omitted:
        require(r in chips and r not in bom and not any('Paste'in p['layers'] for p in chips[r]['pads']),'omit from SMT',r)
    pins('P1','USB_5V 3V3 GND GND D_N ESP32_SCL D_P ESP32_SDA GPIO3 GPIO8 GPIO4 GPIO9 BL_PWM EXTEND_IO1 GPIO6 EXTEND_IO2 GPIO7 EXTEND_IO3')
    pins('R19','NetC12_2 NetJ5_1 NetJ4_2','C106227','1 2')
    pins('R53','GPIO1 CAM_HREF NetR53_3','C21189','1 2')
    pins('R78','BAT_ADC NetR53_3 GPIO6','C23162','1 3')
    pins('R32','AGND GND','C346504')
    pins('R56','USB_5V GND','C320759')
    pins('R85','RTC_IN NetD4_1','C320759')
    pins('R86','GND CAM_D4','C106225')
    for r in ['C5','C116','C8']:pins(r,'GND 3V3'if r=='C8'else'GND VCC','C2980159')
    pins('U1','USB_5V NetR6_1 GND NC NC NC GND NetLED1_K TS_SET BAT GND','C81080')
    pins('U2','FB:0.6V GND VCC NetL1_1 NetR5_2 3V3','C5244556')
    pins('L1','NetL1_1 3V3','C4945095')
    pins('R9','3V3 FB:0.6V','C728561')
    pins('R12','FB:0.6V GND','C852211')
    pins('Q1','USB_5V VCC BAT_OUT','C110499')
    pins('Q2','NetQ2_1 BAT BAT_OUT','C110499')
    pins('D1','VCC USB_5V','C126673')
    pins('D2','NetC30_1 3V3','C460168')
    pins('D4','NetC30_1 NetD4_1','C460168')
    pins('U3','SPICS0 SPIQ SPIWP GND SPID SPICLK SPIHD VDD_SPI','C97521')
    pins('U4',{1:'LNA_IN',5:'GPIO0',11:'GPIO6',25:"D'_N",26:"D'_P",29:'VDD_SPI',30:'SPIHD',31:'SPIWP',32:'SPICS0',33:'SPICLK',34:'SPIQ',35:'SPID',43:'GPIO38',51:'CAM_D4',57:'GND'},'C2913194')
    pins('U5',{3:'GND',5:'GND',6:'ESP32_SDA',7:'ESP32_SCL',10:'NetC30_1',11:nc},'C404360')
    pins('U7','NetR30_1 NC PA_INL+ PA_INL- PA_OUTL+ VCC AGND PA_OUTL-','C113367')
    pins('J2',{'A6':'D_P','B6':'D_P','A7':'D_N','B7':'D_N'})
    pins('U16',{4:'D_N',5:'D_P'})
    pins('TF1',{1:'SDIO_D2',2:'SDIO_D3',3:'GPIO42',4:'3V3',5:'GPIO40',6:'GND',7:'GPIO41',8:'SDIO_D1'})
    pins('U4',{**roles['U4'],45:'GPIO40',47:'GPIO41',48:'GPIO42'},'C2913194')
    pins('R71','SDIO_D1 SD_D1','C106227')
    pins('R64','SDIO_D2 SD_D2','C106227')
    pins('R24',"D'_N D_N",'C155743')
    pins('R29',"D'_P D_P",'C155743')
    pins('L5','PA_OUTL+ NetC42_1','C285596')
    pins('L8','PA_OUTL- NetC39_2','C285596')
    pins('C39','AGND NetC39_2','C307445')
    pins('C43','NetC42_1 AGND','C307445')
    pins('H3','NetC42_1 NetC39_2')
    pins('C12','GND NetC12_2','C88905')
    pins('C13','GND LNA_IN','C88905')
    pins('R20','LNA_IN NetC12_2','C98042')
    ring='U9 U19 U14 U13 U12 U11 U10'.split()
    dc=['C'+str(i)for i in range(117,124)]
    for r in dc:pins(r,'GND 3V3','C18164586')
    local={};prev='GPIO38'
    for i,r in enumerate(ring):
        nxt='DOUT'if i==len(ring)-1 else unique(p['net']for p in chips[ring[i+1]]['pads']if p['pin']=='3')
        pins(r,f'{nxt} GND {prev} 3V3','C52917434')
        prev=nxt
        xy4=onepad(chips[r],'4')
        dist,c=min((math.dist(xy4,onepad(chips[t],'2')),t)for t in dc if chips[t]['side']==chips[r]['side'])
        local[r]=[c,round(dist,5)]
    require({c for c,dist in local.values()}==set(dc),'LED local decoupling',local)
    links={};g=Groups()
    for r,q in bom.items():
        if q[3]not in ('C346504','C17168','C106227','C21189'):continue
        ab=[p['net']for p in chips[r]['pads']if 'Paste'in p['layers']]
        require(len(set(ab))==2,r+' actual zero-ohm pins',ab)
        links[r]=ab
        if r!='R32':g.join(ab)
    require(g.find('GND')!=g.find('AGND'),'separate without R32',links)
    g.join(links['R32'])
    rails='GND 3V3 VCC USB_5V BAT BAT_OUT VDD_SPI'.split()
    require(len({g.find(n)for n in rails})==len(rails),'no zero-ohm rail shorts',links)
    require(g.find('GND')==g.find('AGND'),'R32 must bridge analog and digital',links)
    require(g.find('NetC12_2')!=g.find('NetJ4_2'),'J4 disconnected as shipped',links)
    require(g.find('GPIO1')!=g.find('NetR53_3'),'R53 unused pad isolated',links)
    require(g.find('GPIO6')!=g.find('NetR53_3'),'R78 unused pad isolated',links)
    h['role_checks']={'pin_checks':sum(map(len,roles.values())),'pins':roles,'zero_ohm_links':links,
                       'LED_bypass_3V3_pin_distances_mm':local,'no_paste':omitted}
