"""A2.5 decoupling and Flash screening. Nominal drawn geometry, not an SI or timing guarantee."""
import re,math,collections
from itertools import product
from shapely.geometry import box,Point,LineString
from shapely.affinity import rotate
import shapely as sh
def analyze(board,land,met):
 data=board.read_text(encoding='utf8')
 def get(k):
  for v in re.findall(r'^\t\('+k+r'\s+(.+?)^\t\)',data,re.S|re.M):
   row={k:t.strip('"') for k,t in re.findall(r'\((\w+) ([^()\n]+)\)',v)}
   for f in ['start','end','at']:
    if f in row:row[f]=tuple(round(float(z)-100,6)for z in row[f].split())
   yield row
 t=list(get('segment'));vias=list(get('via'))
 pp={q['name']:q for q in land}
 def xy(k):return (pp[k]['x'],pp[k]['y'])
 def shape(name):
  x,y=xy(name);p=pp[name];w=p['w']/2;h=p['h']/2
  return rotate(box(x-w,y-h,x+w,y+h),p['a'],origin=(x,y))
 def plane(n,l):return sh.union_all([p for u,p in met[n] if u==l])
 def ties(a,b,n,l):
  return any(g.covers(Point(a)) and g.covers(Point(b)) for g in sh.get_parts(plane(n,l)))
 def via2gnd(a):
  return min((math.dist(a,v['at']),v['at'])for v in vias if v['net']=='GND')
 g=plane('GND',1)
 local={}
 for a,b,c,n,r in [('U4-20','C16-1','C16-2','3V3',1.5),('U4-46','C17-1','C17-2','3V3',2.0),('U4-29','C9-2','C9-1','VDD_SPI',2.6),('U4-29','C114-2','C114-1','VDD_SPI',1.5),('U3-8','C115-2','C115-1','VDD_SPI',1.6)]:
  x,y,z=map(xy,(a,b,c));l=0 if pp[b]['side']=='F' else 3
  assert pp[a]['side']==pp[b]['side']==pp[c]['side']
  assert n==pp[a]['net']==pp[b]['net'] and pp[c]['net']=='GND'
  assert ties(x,y,n,l),a
  d,v=via2gnd(z)
  assert math.dist(x,y)<r and d<.65
  assert plane('GND',l).covers(LineString([z,v])) and g.covers(Point(v))
  path=LineString((x,y))
  straight=plane(n,l).buffer(.000002).covers(path)
  if a!='U4-29':assert straight
  local[b]=dict(pin=a,net=n,side=pp[b]['side'],distance_center_mm=round(path.length,5),edge_gap_mm=round(shape(a).distance(shape(b)),5),same_surface_copper=True,contains_straight_center_line=bool(straight),gnd_land=c,gnd_via_center_mm=round(d,5),return_pad_to_via_straight=True)
 flash={};ref3=[(n,plane(n,2))for n in met if any(k==2 for k,s in met[n])]
 for n,i,j in [('SPICLK',33,6),('SPICS0',32,1),('SPIQ',34,2),('SPID',35,5),('SPIHD',30,7),('SPIWP',31,3)]:
  a,b='U4-'+str(i),'U3-'+str(j)
  assert {x['name']for x in land if x['net']==n}=={a,b}
  v,=[q['at']for q in vias if q['net']==n]
  tt=[x for x in t if x['net']==n]
  assert {x['layer']for x in tt}=={'F.Cu','B.Cu'}
  d={'pins':[a,b],'gnd_via_distance_mm':round(via2gnd(v)[0],4)}
  for l,face,pin in [(0,'F.Cu',a),(3,'B.Cu',b)]:
   assert ties(xy(pin),v,n,l)
   u=sh.union_all([LineString((x['start'],x['end']))for x in tt if x['layer']==face])
   d[face]={'length_mm':round(u.length,5),'over_L2_GND_mm':round(u.intersection(g).length,5),'over_L2_GND_percent':round(100*u.intersection(g).length/u.length,3)}
   if l==3:
    d[face]['L3_center_projection_mm']={net:round(u.intersection(poly).length,4)for net,poly in sorted(ref3,key=lambda r:r[0])if u.intersection(poly).length>1e-5}
  L=d['F.Cu']['length_mm']+d['B.Cu']['length_mm']+1.2
  d['mm_with_barrel']=round(L,5)
  # A propagation-only sensitivity model, for two assumed effective relative permittivities.
  d['flight_ps']=[round(L*math.sqrt(er)/.299792458,4) for er in (2.6,4.6)]
  flash[n]=d
 cases=[]
 for signal,f,cap in product(['SPIQ','SPID','SPIHD','SPIWP'],[40,80],[30]):
  rt=sum(flash[x]['flight_ps'][1] for x in ['SPICLK',signal])/1000
  tv=6
  cases.append(dict(net=signal,clk_MHz=f,load_pF=cap,tCLQV_max_ns=tv,flight_there_and_back_high_ns=round(rt,5),half_cycle_minus_tv_and_flight_ns=round(500/f-tv-rt,5)))
 return {'description':'Connected continuous surface regions, through vias and drawn centerlines in plotted Gerber. Distances are not parasitic impedances. L2 coverage includes projected vias. B.Cu is not immediately adjacent to L2. In2.Cu (L3) is mixed supply and signals.','decoupling':local,'SPI':flash,'flight_screen':'Propagation sensitivity only. 1.20 mm via, effective er=2.6 and 4.6, ideal medium. Hypothetical next half-cycle sampler. Not the actual ESP32-S3 sampling phase or an eye diagram. No package, controller delay, setup time, impedance discontinuities, or crosstalk. Winbond W25Q128JV 30pF test conditions, tCLQV 6ns, sections 9.5 - 9.7.','examples':cases}
