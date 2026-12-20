"""Read RS-274X and Excellon back into copper geometry. Independent of KiCad and of the router.
Usage: python check_cam.py GERBER_FOLDER pads_ref.json [audit.json] [PASTE_FOLDER].
Requires Python 3.12, shapely, numpy, gerbonara. Positive copper, metric, no aperture macros.
"""
from pathlib import Path
import sys,json,warnings,math,itertools,collections
import shapely as sh
from shapely.geometry import Point,LineString,Polygon,box
from shapely import STRtree
from gerbonara import GerberFile,ExcellonFile
from gerbonara.utils import MM
warnings.filterwarnings('ignore',message='.*G90 header statement found after end of header.*',category=SyntaxWarning)
def xy(x,y):return x-100,-y-100
def prim(p):
 k=type(p).__name__
 if k=='Circle':return Point(xy(p.x,p.y)).buffer(p.r,quad_segs=48)
 if k=='Rectangle':
  assert not p.rotation;x,y=xy(p.x,p.y)
  return box(x-p.w/2,y-p.h/2,x+p.w/2,y+p.h/2)
 if k=='ArcPoly':
  assert not any(p.arc_centers)
  g=Polygon([xy(x,y) for x,y in p.outline])
  return g if g.is_valid else g.buffer(0)
 if k=='Arc':
  a=math.atan2(p.y1-p.cy,p.x1-p.cx);b=math.atan2(p.y2-p.cy,p.x2-p.cx)
  r=math.hypot(p.y1-p.cy,p.x1-p.cx)
  sign=-1 if p.clockwise else 1
  sweep=(sign*(b-a))%(2*math.pi) or 2*math.pi
  count=max(48,round(sweep*math.sqrt(r/.00002)))
  return LineString([xy(p.cx+r*math.cos(a+sign*sweep*i/count),p.cy+r*math.sin(a+sign*sweep*i/count))for i in range(count+1)]).buffer(p.width/2,quad_segs=48)
 if k=='Line':return LineString([xy(p.x1,p.y1),xy(p.x2,p.y2)]).buffer(p.width/2,quad_segs=48)
 raise ValueError(k)
def get(folder,pat):
 paths=list(Path(folder).glob(pat))
 assert len(paths)==1,paths
 path=paths[0]
 f=(ExcellonFile if path.suffix=='.drl' else GerberFile).open(path)
 return [p for x in f.objects for p in x.to_primitives(unit=MM)]
def read(folder,pat):
 prims=get(folder,pat)
 assert all(p.polarity_dark for p in prims)
 return [prim(p) for p in prims]
def assemble(folder,pat):
 q=get(folder,pat)
 g=Polygon()
 for dark,group in itertools.groupby(q,key=lambda p:p.polarity_dark):
  r=sh.union_all([prim(p) for p in group])
  if dark:g=g.union(r)
  elif not g.is_empty:g=g.difference(r)
 return g
def minspace(a,b=None):
 bt=STRtree(b if b is not None else a);m=999.
 if not a:return None
 if b is None:
  for i,g in enumerate(a):
   for j in bt.query(g,predicate='dwithin',distance=min(.50,m+.00001)):
    if i<j:m=min(m,g.distance(a[j]))
 else:
  for g in a:
   j=bt.nearest(g);m=min(m,g.distance(b[j]))
 return round(m,6)
def analyze(folder,reference,extra=None,cache=None):
 padinfo=json.loads(Path(reference).read_text(encoding='utf8'))
 report={};test=[]
 def record(name,value,ok=True):
  if hasattr(value,'item'):value=value.item()
  report[name]=value
  if not ok:test.append(name)
  print(name,value,('' if ok else 'FAIL'),flush=True)
 panel=get(folder,'*.gm1')
 edges=[LineString([xy(i.x1,i.y1),xy(i.x2,i.y2)]) for i in panel]
 poly=list(sh.polygonize(edges).geoms);assert len(poly)==1
 outline=poly[0];record('closed_outline',bool(outline.is_valid and abs(sum(g.length for g in edges)-outline.length)<.00001),outline.is_valid and abs(sum(g.length for g in edges)-outline.length)<.00001)
 record('area_mm2',round(outline.area,4));record('board_size_mm',[round(x-u,5) for x,u in zip(outline.bounds[2:],outline.bounds[:2])])
 ptools=get(folder,'*-PTH.drl');ntools=get(folder,'*-NPTH.drl')
 plated=[prim(p)for p in ptools];unplated=[prim(p)for p in ntools];via=[prim(p)for p in ptools if type(p).__name__=='Circle' and abs(p.r-.100)<.00001]
 record('drill_files',len(list(Path(folder).glob('*.drl'))),len(list(Path(folder).glob('*.drl')))==2)
 record('full_through_only',True if all('1,4,' in f.read_text() for f in Path(folder).glob('*.drl')) else False,all('1,4,' in f.read_text() for f in Path(folder).glob('*.drl')))
 record('plated_count',len(plated));record('npth_count',len(unplated),len(unplated)==17)
 record('via_count_020mm',len(via),len(via)+24==len(plated))
 record('plated_slot_count',sum(type(p).__name__=='Line' for p in ptools),sum(type(p).__name__=='Line'for p in ptools)==4)
 platedparts=[prim(p)for p in ptools if type(p).__name__!='Circle' or p.r>.11]
 for tag,items in [('NPTH',unplated),('PTH',platedparts)]:
  expected=[p for p in padinfo if p['drill'] and (p['shape']=='npth')==(tag=='NPTH')]
  assert len(expected)==len(items)
  errors=[]
  for p in expected:
   a=Point(p['x'],p['y']);g=min(items,key=lambda g:g.centroid.distance(a));b=g.bounds
   errors.extend([a.distance(g.centroid),abs(b[2]-b[0]-p['drill'][0]),abs(b[3]-b[1]-p['drill'][1])])
  record(tag+'_max_xy_or_size_error_mm',round(max(errors),6),max(errors)<.0011)
 hd=minspace(plated+unplated);record('min_drill_to_drill_mm',hd,hd>=.2498)
 masks=[read(folder,'*.gts'),read(folder,'*.gbs')]
 allmask=sum(masks,[]);maskidx=STRtree(allmask)
 mh=minspace(via,allmask);record('via_hole_edge_to_mask_opening_mm',mh,mh>=.214)
 ma=minspace([g.centroid.buffer(.225,quad_segs=48) for g in via],allmask);record('via_land_edge_to_mask_opening_mm',ma,ma>=.099)
 record('via_holes_in_exposed_lands',sum(g.intersects(q)for g in via for q in [allmask[j]for j in maskidx.query(g)]),mh>0)
 if extra:
  for pat in ['*.gtp','*.gbp']:
   paste=read(extra,pat)
   md=minspace(via,paste);record('hole_edge_to_paste_'+pat[2:],md,md>=.15)
 for m,stem in enumerate(['F','B']):
  sm=assemble(folder,['*.gto','*.gbo'][m])
  if not sm.is_empty:
   mm=sm.distance(sh.union_all(masks[m]));record(stem+'_legend_to_mask_mm',round(mm,5),mm>=.095)
  mr=minspace(masks[m]);record(stem+'_mask_web_mm',mr,mr>=.074)
 parts=[];side=[];trees={};sides={}
 for i,pat in enumerate(['*.gtl','*.g1','*.g2','*.gbl']):
  copper=assemble(folder,pat)
  assert not copper.is_empty
  g=[p for p in sh.get_parts(copper) if p.area>1e-9]
  j=len(parts);sides[i]=j;parts+=g;side+=[i]*len(g);trees[i]=STRtree(g)
  ed=copper.distance(outline.exterior);record('L%d_edge_mm'%(i+1),round(ed,6),ed>=.2999 and outline.covers(copper))
  cs=minspace(g);record('L%d_copper_gap_mm'%(i+1),cs,cs>=.0998)
  up=minspace(unplated,g);record('L%d_npth_gap_mm'%(i+1),up,up>=.199)
  record('L%d_copper_area_mm2'%(i+1),round(copper.area,3))
 uf=list(range(len(parts)))
 def find(p):
  while p!=uf[p]:uf[p]=uf[uf[p]];p=uf[p]
  return int(p)
 def index(i,at):
  m=trees[i].query(at,predicate='intersects')
  assert len(m)==1,(i,str(at)[:80],m)
  return sides[i]+int(m[0])
 holesizes=[]
 for j,h in enumerate(plated):
  ids=[index(i,h.centroid) for i in range(4)]
  for k in ids[1:]:uf[find(k)]=find(ids[0])
  holesizes.extend(h.distance(parts[k].boundary) if parts[k].covers(h) else 0 for k in ids)
 record('min_plated_annulus_mm',round(min(holesizes),6),min(holesizes)>.119)
 names=collections.defaultdict(set);comp=collections.defaultdict(set);touched=0;missing=0
 for p in padinfo:
  if p['shape']=='npth':continue
  at=Point(p['x'],p['y']);i=0 if p['side']=='F' else 3
  g=find(index(i,at));n=p['net'] or '@NC_'+p['name']
  names[n].add(g);comp[g].add(n);touched+=1
  if not any(masks[i//3][j].covers(at) for j in STRtree(masks[i//3]).query(at)):missing+=1
 record('copper_lands_tested',touched,touched==len(padinfo)-17)
 record('pad_centres_without_open_mask',missing,missing==0)
 record('named_nets',len([k for k in names if not k.startswith('@')]))
 bad=[n for n,ids in names.items() if len(ids)>1];record('opens',bad,not bad)
 bad=[sorted(ns) for ns in comp.values() if len(ns)>1];record('shorts',bad,not bad)
 unattached=[(side[i],round(g.area,6))for i,g in enumerate(parts) if find(i) not in comp]
 record('unattached_copper_count',len(unattached),len(unattached)==0)
 if unattached:print('unattached',unattached[:10])
 if cache is not None:
  assert isinstance(cache,list) and not cache
  nets={n:[(side[i],parts[i]) for i in range(len(parts)) if find(i) in ids]for n,ids in names.items()}
  group={n:[h for h in plated if find(index(0,h.centroid))in ids] for n,ids in names.items() if n in ['3V3','GND','VCC','AGND','BAT','USB_5V','BAT_OUT','VDD3V3','VDD_SPI']}
  cache.extend([nets,group])
 report['failed']=test;return report
if __name__=='__main__':
 q=analyze(sys.argv[1],sys.argv[2],sys.argv[4] if len(sys.argv)>4 else None)
 if len(sys.argv)>3:Path(sys.argv[3]).write_text(json.dumps(q,indent=2))
 if q['failed']:sys.exit(1)
