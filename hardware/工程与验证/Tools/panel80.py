"""One-up 80 mm manufacturing frame over the checked A2 artwork. No router toolpaths or public upload.
Recreate in a clean, user-provided scratch directory. PCB data fully retained in original coordinates.
Local XY is centre referenced, +Y down. Gerber absolute XY = 100+x,-100-y, panel lower left = 60,-140.
"""
from pathlib import Path
import math,zipfile,json,hashlib,csv,io,sys,tempfile
import shapely as sh
from shapely.geometry import Point,LineString,Polygon,box,MultiPoint
from shapely.affinity import rotate
from check_cam import read,assemble,xy,get
from collections import Counter
if not __debug__:raise SystemExit('Do not run with optimization')
D=Path(__file__).resolve().parent.parent;P=D/'PCB'
M=[(-29,-36.15),(29,-36.15),(24,36.15),(-29,36.15)]
H=[(-36,-36),(36,-36),(36,36),(-36,36)]
B=(-26.5,-25)
angles=[2.35,90.,147.,206.]
name='LittlePaw-A2.5-SMT80-Gerber.zip'
def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def clean(p):return [x for x in p.read_text(encoding='ascii').splitlines()if not x.startswith(('G04',';'))]
def out(p,v):p.write_text(json.dumps(v,indent=2,ensure_ascii=False),encoding='utf8')
def plate(a):
 lines=[LineString([xy(k.x1,k.y1),xy(k.x2,k.y2)])for k in get(a,'*.gm1')]
 assert len(lines)>100
 g=sh.get_parts(sh.polygonize(lines))
 assert all(p.is_valid for p in g)
 bg=max(g,key=lambda p:p.area)
 assert abs(sum(q.length for q in lines)-bg.length)<.0001
 return bg
def local(q):return round(float(q[0]),6),round(float(q[1]),6)
def stations(u):
 return [local(p)for p in list(u.coords)]
def contours(core):
 rail=box(-38,-38,38,38).buffer(2,quad_segs=32)
 blank=Point(0,0).buffer(32.4,quad_segs=160)
 tabs=[rotate(box(24,-2.10,36,2.10),a,origin=(0,0))for a in angles]
 cuts=sh.get_parts(blank.difference(sh.union_all([core,*tabs])))
 assert len(cuts)==4
 actual=[]
 for z in cuts:
  # 1.16 mm minimum nominal end fillets. 1 um coordinates. No polygon or slot overcuts the product outline.
  j=z.buffer(-1.16,quad_segs=32).buffer(1.16,quad_segs=32).intersection(z)
  j=j.simplify(.0008).difference(core)
  assert j.geom_type=='Polygon'
  j=Polygon(stations(j.exterior))
  assert j.is_valid and not j.interiors
  actual.append(j)
 return rail,actual
def readzip(z,d):
 with zipfile.ZipFile(z)as t:
  assert len(t.namelist())in [11,13] and len(t.namelist())==len(set(t.namelist()))and t.testzip()is None
  assert all(':'not in k and '/'not in k and '\\'not in k for k in t.namelist())
  t.extractall(d)
def gxy(p):
 x,y=p;return 'X%dY%d'%(round((x+100)*1e6),round((-y-100)*1e6))
def loop(k):
 q=stations(k.exterior)
 return ''.join(gxy(pt)+('D02*\n'if j==0 else'D01*\n')for j,pt in enumerate(q))
def remake(core,work):
 rail,cuts=contours(core)
 new={}
 for path in sorted([*work.iterdir(),*(P/'Assembly/Stencil').glob('*.g?p')]):
  b=path.read_bytes()
  if path.suffix=='.gm1':
   head=b.decode('ascii').replace('\r\n','\n').split('\nD10*\n')[0]+'\nD10*\n'
   b=(head+'G04 SINGLE-UP 80x80 A2.5 R2. 4 FILLETED CUTOUTS. 4 SOLID BRIDGES ROUTE AFTER ASSEMBLY.*\n'+''.join(loop(q)for q in [rail,*cuts])+'M02*\n').encode('ascii')
  if path.suffix in ('.gtl','.gbl','.gts','.gbs'):
   ismask=path.suffix in ('.gts','.gbs')
   dia=2 if ismask else 1
   s=b.decode('ascii').replace('\r\n','\n')
   assert '%ADD150'not in s and 'G04 APERTURE END LIST*'in s and s.rstrip().endswith('M02*')
   s=s.replace('G04 APERTURE END LIST*','%ADD150C,'+f'{dia:.6f}'+'*%\nG04 APERTURE END LIST*')
   s=s.split('M02*')[0]+'G04 FOUR FIDUCIALS AND ONE UNIT REJECT MARK OUTSIDE THE BOARD*\n%LPD*%\nG01*\nD150*\n'
   s+=''.join(gxy(k)+'D03*\n'for k in M+[B])+'M02*\n'
   b=s.encode('ascii')
  if path.name.endswith('-NPTH.drl'):
   s=b.decode('ascii').replace('\r\n','\n')
   assert 'T6'not in s and '\n%\n' in s
   s=s.replace('\n%\n','\nT6C2.000\n%\n').split('M30')[0]+'T6\n'
   s+=''.join('X%.3fY%.3f\n'%(100+x,-100-y)for x,y in H)+'M30\n'
   b=s.encode('ascii')
  new[path.name.replace('LittlePaw-','LP80-')]=b
 assert len(new)==13
 return new
def align(file):
 rows=list(csv.reader((P/'SMT/CPL.csv').read_text(encoding='utf-8-sig').splitlines()))
 out=[rows[0]]
 for k,x,y,face,rot in rows[1:]:
  out.append([k,'%.5fmm'%(float(x[:-2])+11.18550),'%.5fmm'%(float(y[:-2])+11.68667),face,rot])
 a=io.StringIO();csv.writer(a).writerows(out)
 return a.getvalue().encode('utf-8-sig')
def validate(dest,metal=True):
 orig=P/'Fabrication/LittlePaw-4L-JLCPCB.zip'
 assert hashfile(orig)==json.loads((P/'QA/CAM.json').read_bytes())['final_zip_sha256']
 with tempfile.TemporaryDirectory()as t:
  a=Path(t)/'ref';z=Path(t)/'pnl';a.mkdir();z.mkdir()
  readzip(orig,a);readzip(dest/name,z)
  core=plate(a);u=plate(z)
  expect=remake(core,a);opened={p.name:p.read_bytes()for p in z.iterdir()}
  assert expect==opened
  slots=[Polygon(k)for k in u.interiors]
  assert len(slots)==4 and u.bounds==(-40.,-40.,40.,40.)
  assert core.difference(u).area<.00001,core.difference(u).area
  web=min(i.distance(j)for k,i in enumerate(slots)for j in slots[k+1:]);edge=min(i.distance(u.exterior)for i in slots)
  assert web>=4.199 and edge>=7.59,(web,edge)
  assert all(q.buffer(-1.065).geom_type=='Polygon'and not q.buffer(-1.065).is_empty for q in slots)
  PTH=read(z,'*-PTH.drl');NP=read(z,'*-NPTH.drl')
  assert len(PTH)==419 and len(NP)==21
  assert min(s.distance(u.boundary)for s in NP+PTH)>.24
  assert all(u.covers(s)for s in NP+PTH)
  for x,y in H:
   m,=[p for p in NP if p.centroid.distance(Point(x,y))<.0001];assert abs(m.bounds[2]-m.bounds[0]-2)<.00001
  assert (a/'LittlePaw-PTH.drl').read_bytes()==(z/'LP80-PTH.drl').read_bytes()
  for suf in ['g1','g2','gto','gbo']:assert next(a.glob('*.'+suf)).read_bytes()==next(z.glob('*.'+suf)).read_bytes()
  for suf in ['gtp','gbp']:assert next((P/'Assembly/Stencil').glob('*.'+suf)).read_bytes()==next(z.glob('*.'+suf)).read_bytes()
  for suf in ['gtl','gbl','gts','gbs']:
   old=get(a,'*.'+suf);new=get(z,'*.'+suf)
   assert len(new)==len(old)+5 and old==new[:-5],suf
   for pos,c in zip(M+[B],new[-5:]):
    assert type(c).__name__=='Circle' and c.polarity_dark
    assert math.dist(pos,xy(c.x,c.y))<1e-5 and abs(c.r-(.50 if suf in ['gtl','gbl']else 1.0))<1e-5
    assert min(Point(pos).distance(s)for s in NP+PTH)>3 and Point(pos).distance(u.boundary)>3.8
   if metal and suf in ('gtl','gbl'):
    base=assemble(a,'*.'+suf);pl=assemble(z,'*.'+suf);inboard=pl.intersection(core)
    assert inboard.symmetric_difference(base).area<1e-6
    assert u.covers(pl)and pl.distance(u.boundary)>.30
    assert abs(pl.area-base.area-5*math.pi*.25)<.005
  assert (dest/'CPL.csv').read_bytes()==align(None) and (dest/'BOM.csv').read_bytes()==(P/'SMT/BOM.csv').read_bytes()
  rr=list(csv.reader((dest/'CPL.csv').read_text(encoding='utf-8-sig').splitlines()))[1:]
  assert len(rr)==231 and all(core.covers(Point(float(x[:-2])-40,40-float(y[:-2])))for k,x,y,face,rot in rr)
  info=dict(variant='LP80 A2.5 1-up SMT carrier. Solid tabs, secondary routing along finished outline after assembly.',zip_sha256=hashfile(dest/name),unit_zip_sha256=hashfile(orig),board_count=1,total_gerber_and_drill_files=len(opened),panel_bounds_mm=[80,80],panel_radius_mm=2.0,profile_loops=5,closed_interior_pockets=len(slots),D2_NPTH_tooling_centres_from_lower_left_mm=[[40+x,40-y]for x,y in H],D1_fiducials_each_side_mm=[[round(40+x,3),round(40-y,3)]for x,y in M],extra_reject_mark_each_side_mm=[40+B[0],40-B[1]],opening_mm=2,rail_min_mm=round(edge,4),bridges_min_throat_mm=round(web,4),bridge_axes_CW_deg_from_right=angles,outline_overlap_into_unit_mm2=round(core.difference(u).area,9),PTH=len(PTH),NPTH=len(NP),per_unit_vias=395,unit_copper_difference_test=bool(metal),unit_mask_matches=True,unit_paste_matches=True,unit_plated_drill_bytes_equal=True,pick_place_origin_Gerber_mm=[60,-140],pick_place_shift_vs_single_mm=[11.1855,11.68667],CPL_count=len(rr))
  return info
def build(dest):
 orig=P/'Fabrication/LittlePaw-4L-JLCPCB.zip'
 assert not dest.exists() or not any(dest.iterdir()),'use a new empty directory'
 dest.mkdir(parents=True,exist_ok=True)
 with tempfile.TemporaryDirectory()as t:
  a=Path(t);readzip(orig,a);items=remake(plate(a),a)
  with zipfile.ZipFile(dest/name,'w')as outzip:
   for k,v in items.items():outzip.writestr(zipfile.ZipInfo(k,(2026,12,19,0,0,0)),v,compress_type=zipfile.ZIP_DEFLATED,compresslevel=7)
 (dest/'BOM.csv').write_bytes((P/'SMT/BOM.csv').read_bytes())
 (dest/'CPL.csv').write_bytes(align(None))
if __name__=='__main__':
 dest=Path(sys.argv[1]);build(dest);res=validate(dest)
 print(res);out(dest/'QA.json',res)
