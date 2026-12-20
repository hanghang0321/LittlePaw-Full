"""A2.5 AP61200 regulator and LED DC sensitivity examples. Inputs are assumed test loads.
Uses actual Gerber copper, a linear 2D sheet model, and no active-device dynamics."""
from pathlib import Path
import json,sys,tempfile,zipfile
import dc_model
from itertools import product
import hashlib
P=Path(__file__).resolve().parent.parent/'PCB'
Z=P/'Fabrication/LittlePaw-4L-JLCPCB.zip';Q=P/'QA';A=P/'Assembly'
def sha(file):return hashlib.sha256(file.read_bytes()).hexdigest()
SHA=json.loads((Q/'CAM.json').read_bytes())['final_zip_sha256']
LEDS=['U9','U19','U14','U13','U12','U11','U10']
#  (sum CPU, codec+logic, current per pixel, amp return current), amperes.
conditions={'dim':(.140,.040,.004,0.),'busy':(.500,.100,.004,.300),
            'high':(.500,.100,.036,.500),'stress':(.700,.150,.036,.900)}
def balance(cpu,chip,pixel,amp):
 power={'U4-20':-.2*cpu,'U4-46':-.2*cpu,'U4-55':-.1*cpu,'L4-1':-.5*cpu,'U8-6':-.65*chip,'U15-24':-.35*chip}
 power.update({t+'-4':-pixel for t in LEDS});i=-sum(power.values());power['L1-2']=i
 # Return ~80% of the 3V3 current to the cable and the rest to converter GND.
 gnd={'U4-57':cpu,'U15-12':.35*chip,'R32-2':.65*chip+amp,
      'U2-2':-.2*i,'J2-A12/B1':-(.8*i+amp)/2,'J2-A1/B12':-(.8*i+amp)/2}
 gnd.update({t+'-2':pixel for t in LEDS})
 return power,gnd
def sample(metal,h):
 forcings={name:balance(*p) for name,p in conditions.items()}
 data={};mesh={}
 for k,(net,o,extra)in enumerate([('3V3','L1-2',['R9-1','C8-2','P1-2']),('GND','U2-2',['R12-2','C8-1','P1-3'])]):
  exc={c:q[k]for c,q in forcings.items()}; terms=[o]+sorted(set(next(iter(exc.values())))-{o})+extra
  assert all(any(p['name']==t and p['net']==net for p in dc_model.pd)for t in terms)
  volt,n,m=dc_model.calc(metal[0][net],metal[1][net],terms,h,exc)
  data[net]=volt;mesh[net]=(n,m)
 out={}
 for c in conditions:
  p=data['3V3'][c];g=data['GND'][c]
  # V_U2.2=0. With a regulated ideal divider, VFB=Vref.
  # V_R9.1=Vref+(Vref-V_R12.2)*R9/R12+I_FB*R9.
  def calc(v,rt,rb,ib,plus,minus):
   return v+(v-g['R12-2'])*rt/rb+ib*rt+p[plus]-p['R9-1']-g[minus]
  nodes=[('C8','C8-2','C8-1'),('P1','P1-2','P1-3')]+[(t,t+'-4',t+'-2')for t in LEDS]+[('U4.'+s,'U4-'+s,'U4-57')for s in ['20','46','55']]
  result={}
  for label,plus,minus in nodes:
   v=calc(.600,47e3,10e3,0,plus,minus)
   at=lambda e:[calc(fb,rt,rb,b,plus,minus)for fb,rt,rb,b in product([.588,.612],[47000*(1-e),47000*(1+e)],[10000*(1-e),10000*(1+e)],[-100e-9,100e-9])]
   room,wide=at(.001),at(.002625)
   result[label]=[round(x,6)for x in (v,min(room),max(room),min(wide),max(wide))]
  out[c]=dict(signed_injections_A=[{t:round(i,6)for t,i in d.items()}for d in forcings[c]],V=result)
 return dict(mesh=mesh,loads=out)
def run(metal):
 a,b=[sample(metal,s)for s in [.095,.030]]
 err=max(abs(y-x)for c in conditions for t in b['loads'][c]['V']for x,y in zip(a['loads'][c]['V'][t],b['loads'][c]['V'][t]))
 assert err<.001
 return dict(conditions_A_cpu_logic_eachpixel_amp=conditions,
     model='USB only. 20 C nominal copper on both grids. 4 load assumptions, 16 corners for each of 2 resistor tolerances at 12 locations. 80% return to USB, 20% converter. R9=47k/R12=10k, ±0.1% or ±0.2625% including 65 K x 25ppm/K. CCM VREF .588-.612 V, FB leakage ±100nA assumed as sensitivity, not a specification. No ripple, dropout, hot Cu, electrode contact, or transient predictions.',
     columns_V=['nominal','room_low','room_high','wide_R_low','wide_R_high'],
     coarse=a,fine=b,max_grid_shift_mV=round(err*1000,4),
     note='Measure peak and valley: ±100 nA is an assumption. Budget does not cover PFM or battery operation. Qualify VDD at U9 and U10 under load. This does not certify LED operation.')
if __name__=='__main__':
 import check_cam
 assert sha(Z)==SHA
 with tempfile.TemporaryDirectory() as x:
  art=Path(x)
  with zipfile.ZipFile(Z)as z:z.extractall(art)
  metal=[]
  assert not check_cam.analyze(art,Q/'LandMap.json',A/'Stencil',metal)['failed']
  r=run(metal)
  if len(sys.argv)==2:Path(sys.argv[1]).write_text(json.dumps(r,indent=2),encoding='utf8')
  print(r['max_grid_shift_mV'])
  for k,x in r['fine']['loads'].items():print(k,x['V']['U9'],x['V']['U10'])
