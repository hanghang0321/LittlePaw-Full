"""Read KiCad 10 segments & holes and compare nominal hot paths against independently reconstructed Gerber nets."""
import re,sys,json,math,csv,collections
from pathlib import Path
import shapely as sh
from shapely.affinity import rotate,translate
from shapely.geometry import Point,LineString,box
def run(board,mp,net):
 data=board.read_text(encoding='utf8')
 def items(kind):
  for f in re.findall(r'^\t\('+kind+r'\s+(.+?)^\t\)',data,re.S|re.M):
   kw={k:v.strip('"') for k,v in re.findall(r'\((\w+) ([^()\n]+)\)',f)}
   for k in ['start','end','at']:
    if k in kw:kw[k]=tuple(round(float(z)-100,6)for z in kw[k].split())
   yield kw
 tracks=list(items('segment'));vias=list(items('via'));pads={p['name']:p for p in mp}
 assert len(vias)==395 and all(w['layers']=='F.Cu" "B.Cu' and float(w['size'])==.45 and float(w['drill'])==.20 for w in vias)
 assert not any(k in data for k in ('(via micro','(via blind','(via buried','(via through_blind','(filling yes)','(capping yes)'))
 assert '(tenting\n\t\t\t(front yes)\n\t\t\t(back yes)' in data
 def pos(k):return pads[k]['x'],pads[k]['y']
 def length(t):return math.dist(t['start'],t['end'])
 def select(n):return [z for z in tracks if z['net']==n]
 def ctr(g):return [round(g.x,5),round(g.y,5)]
 def viasfor(n):return [z for z in vias if z['net']==n]
 def plane(n,i):return sh.union_all([p for l,p in net[n] if l==i])
 def line(t):return LineString([t['start'],t['end']])
 def info(t):
  return dict(total_mm=round(sum(length(x)for x in t),4),widths_mm=sorted(set(float(i['width'])for i in t)),layers=sorted(set(i['layer']for i in t)))
 gnd=plane('GND',1);sh.prepare(gnd)
 def planecheck(path):
  L=sum(length(t)for t in path);cov=0.
  for z in path:cov+=line(z).intersection(gnd).length
  return {'centerline_over_L2_GND_percent':round(100*cov/L,3),'non_GND_centerline_mm':round(max(0,L-cov),4)}
 def shortest(n,a,b):
  # Resolve shared tees and track points with shapely. Length across a resistor body is handled separately.
  from heapq import heappop,heappush
  elements=sh.get_parts(sh.union_all([line(t) for t in select(n) if t['layer']=='F.Cu']))
  graph=collections.defaultdict(list)
  for e in elements:
   u,v=e.coords[0],e.coords[-1];graph[u].append((v,e.length));graph[v].append((u,e.length))
  src=pos(a);dst=pos(b);done=set();q=[(0,src,[])]
  while q:
   d,p,path=heappop(q)
   if p in done:continue
   done.add(p)
   if p==dst:return path
   for j,w in graph[p]:heappush(q,(d+w,j,path+[dict(start=p,end=j)]))
  raise ValueError((n,a,b))
 res={'total_segments':len(tracks),'track_min_mm':min(float(t['width'])for t in tracks),'vias':len(vias),'mechanical_through_L1_L4_045_020':True,'front_and_back_tenting':True}
 assert res['track_min_mm']>=.1
 split=collections.Counter(t['layer']for t in tracks);res['segment_by_layer']=dict(split)
 res['L2_non_GND_bridge_nets']=sorted(set(t['net']for t in tracks if t['layer']=='In1.Cu'and t['net']not in ['GND','AGND']))
 r={}
 for sym,k,i,j,c in [('P','R29','B6','A6','26'),('N','R24','B7','A7','25')]:
  n='D_'+sym;post="D'_"+sym
  a=shortest(n,'J2-'+i,k+'-2');b=shortest(n,'J2-'+j,k+'-2');t=shortest(post,k+'-1','U4-'+c)
  def val(path):return round(sum(length(x)for x in path+t),5)
  r[sym]=dict(primary_pin=i,other_pin=j,primary_top_route_mm=val(a),other_top_route_mm=val(b),series_pad_centres_mm=round(math.dist(pos(k+'-1'),pos(k+'-2')),4),series_to_soc_mm=round(sum(length(v)for v in t),4),all_segments_before_resistor=info(select(n)),vias_in_branches=len(viasfor(n)),**planecheck(a+t))
  assert not viasfor(post) and not any(t['layer']!='F.Cu' for t in select(post))
 r['primary_length_difference_mm']=round(abs(r['P']['primary_top_route_mm']-r['N']['primary_top_route_mm']),6)
 r['other_length_difference_mm']=round(abs(r['P']['other_top_route_mm']-r['N']['other_top_route_mm']),6)
 r['includes']='shortest connected top copper centerlines only; lengths exclude the two resistor bodies, package paths, branch loading and connector contacts'
 res['USB']=r
 res['flash']={}
 for n in ['SPICLK','SPICS0','SPIQ','SPID','SPIHD','SPIWP','VDD_SPI']:
  t=select(n);res['flash'][n]=dict(info(t),via_count=len(viasfor(n)))
 res['XTAL_RF']={}
 for n in ['XTALN','XTALP','NetC14_2','LNA_IN','NetC12_2','NetJ5_1','NetJ4_2','VDD3V3']:
  tt=select(n);assert not viasfor(n) and all(t['layer']=='F.Cu'for t in tt)
  res['XTAL_RF'][n]={**info(tt),**planecheck(tt)}
 u,v=pos('U4-57');groundvias=[w for w in viasfor('GND') if max(abs(w['at'][0]-u),abs(w['at'][1]-v))<2.85]
 assert len(groundvias)==12
 res['U4_EP']={'adjacent_GND_via_count':len(groundvias),'peripheral_via_centers_y_down':[w['at'] for w in groundvias],'min_EP_edge_to_hole_mm':round(min(box(u-2,v-2,u+2,v+2).distance(Point(w['at']))-.1 for w in groundvias),5)}
 assert res['U4_EP']['min_EP_edge_to_hole_mm']>.30
 # Manufacturer exclusion between J4 ground pads and the RF contact.
 regions={'J4':(translate(rotate(box(-.949,-.999,.949,1.099),36,(0,0)),21.249,15.628),[0]),'J5':(translate(rotate(box(-1.98,-1.06,1.98,1.06),-72,(0,0)),25.7526,8.1847),[0,1,2,3])}
 for k,(g,levels) in regions.items():
  cross=[(n,l,round(z.intersection(g).area,7)) for n,w in net.items()for l,z in w if l in levels and z.intersection(g).area>1e-6]
  res[k+'_core']={'checked_layers':[i+1 for i in levels],'copper_intersections':cross}
  assert not cross,(k,cross)
 # Traverse geometric feature centers to confirm that the local routing data matches the final CAM material.
 nmiss=[]
 by={(n,l):plane(n,l)for n in {v['net']for v in tracks}for l in range(4)}
 for g in by.values():sh.prepare(g)
 for t in tracks:
  l={'F.Cu':0,'In1.Cu':1,'In2.Cu':2,'B.Cu':3}[t['layer']]
  if not by[t['net'],l].covers(line(t)):nmiss.append(t)
 res['segments_not_in_own_CAM_net']=len(nmiss);assert not nmiss,nmiss[:2]
 return res
if __name__=='__main__':
 # Standalone use with the co-located CAM parser, always from the closed project archive.
 from check_cam import analyze
 import tempfile,zipfile
 root=Path(__file__).resolve().parent.parent/'PCB'
 with tempfile.TemporaryDirectory()as tmp:
  p=Path(tmp);arc=root/'Fabrication/LittlePaw-4L-JLCPCB.zip';ref=root/'QA/LandMap.json'
  with zipfile.ZipFile(arc)as z:
   assert len(z.namelist())==11 and all('/'not in k and '\\'not in k and ':'not in k for k in z.namelist())
   z.extractall(p)
  metal=[]; parsed=analyze(p,ref,root/'Assembly/Stencil',metal);assert not parsed['failed']
  nets,_=metal
  r=run(root/'KiCad/LittlePaw.kicad_pcb',json.loads(ref.read_text(encoding='utf8')),nets)
 print(r['USB']);print(r['XTAL_RF'])
 if len(sys.argv)>1:Path(sys.argv[1]).write_text(json.dumps(r,indent=2),encoding='utf8')
