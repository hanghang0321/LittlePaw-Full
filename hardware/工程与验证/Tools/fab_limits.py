"""Check geometry directly against preselected Chinese JLCPCB process values.
This is a local engineering screen. It does not call, represent or simulate the factory.
"""
from pathlib import Path
import numpy as np,shapely as sh, re, json
import check_cam as cam
if not __debug__:raise SystemExit('Run without optimization')
def scan(art,tracks,report,nets):
 via=[];pth=[];slots=[]
 for p in cam.get(art,'*-PTH.drl'):
  g=cam.prim(p)
  if type(p).__name__=='Circle' and abs(p.r-.1)<1e-6:via.append(g)
  else:pth.append(g)
  if type(p).__name__=='Line':slots.append(g)
 npth=cam.read(art,'*-NPTH.drl')
 def w(g):
  a,b,c,d=g.bounds
  return min(c-a,d-b)
 def h(g):
  a,b,c,d=g.bounds
  return max(c-a,d-b)
 tests={};bad=[]
 def test(k,x,z):
  value=round(float(x),6)
  tests[k]=dict(observed_mm=value,limit_mm=z,margin_mm=round(value-z,6))
  if value<z-1e-7:bad.append(k)
 assert len(via)==395 and len(pth)==24 and len(slots)==4 and len(npth)==17
 test('via_drill',min(map(w,via)),.2)
 test('via_diameter',min(float(u)for u in re.findall(r'\n\t\(via\s+.*?\(size ([0-9.]+)\)',tracks,re.S)),.45)
 test('via_to_via_drill_edges',cam.minspace(via),.254)
 # The remaining drill sets are small. Use exhaustive vector comparisons beyond 0.5 mm.
 def mm(a,b=None):
  if b is None:
   i,k=np.triu_indices(len(a),k=1)
   a=np.array(a);return np.min(sh.distance(a[i],a[k]))
  return np.min(sh.distance(np.array(a)[:,None],np.array(b)[None,:]))
 test('component_and_mechanical_hole_edges',mm(pth+npth),.45)
 test('via_to_component_or_mechanical_drill',mm(via,pth+npth),.45)
 test('NPTH_width',min(map(w,npth)),.50)
 test('PTH_or_slot_width',min(map(w,pth)),.50)
 test('plated_slot_length_minus_two_widths',min(h(x)-2*w(x)for x in slots),0.)
 tet=re.findall(r'\n\t\(gr_text ".*?".*?\(size ([\d.]+) ([\d.]+)\).*?\(thickness ([\d.]+)\)',tracks,re.S)
 assert len(tet)==45
 test('legend_text_height_field',min(float(x[0])for x in tet),1)
 test('legend_text_stroke_field',min(float(x[2])for x in tet),.15)
 test('track_width',min(float(u)for u in re.findall(r'\n\t\(segment\s+.*?\(width ([0-9.]+)\)',tracks,re.S)),.09)
 test('via_to_exposed_mask_hole_edge',report['via_hole_edge_to_mask_opening_mm'],.20)
 def features(gs):return np.array(gs,dtype=object)
 def distinct(xs,gs,index,span=1.2):
  ids,j=index.query(xs,predicate='dwithin',distance=span)
  own=sh.covers(gs[j],sh.centroid(xs[ids]))
  count=np.bincount(ids[own],minlength=len(xs))
  assert all(count==1),np.where(count!=1)
  ids=ids[~own];j=j[~own]
  d=sh.distance(xs[ids],gs[j])
  assert len(d)>0
  return float(np.min(d))
 def ring(xs,gs,index):
  i,j=index.query(xs,predicate='intersects')
  assert len(xs)==len(i)==len(np.unique(i)) and all(sh.covers(gs[j],xs[i]))
  return float(np.min(sh.distance(xs[i],sh.boundary(gs[j]))))
 for i in range(4):
  tag='L'+str(i+1)
  gs=features([g for n,a in nets.items()for layer,g in a if layer==i])
  index=sh.STRtree(gs)
  sh.prepare(gs)
  test(tag+'_copper_to_copper',report[tag+'_copper_gap_mm'],.09)
  test(tag+'_routed_edge',report[tag+'_edge_mm'],.3)
  test(tag+'_NPTH_to_copper',report[tag+'_npth_gap_mm'],.20)
  test(tag+'_via_hole_to_other_region',distinct(features(via),gs,index),.30 if i in (1,2)else .20)
  test(tag+'_component_PTH_to_other_region',distinct(features(pth),gs,index,1.65),.30)
  test(tag+'_component_hole_ring',ring(features(pth),gs,index),.18)
  if i not in (0,3):continue
  face,pre=('t','F')if i==0 else('b','B')
  mask=cam.read(art,'*.g'+face+'s')
  test(pre+'_mask_web',report[pre+'_mask_web_mm'],.10)
  test(pre+'_pad_spacing_including_same_net',cam.minspace(mask),.15)
  drills=sh.STRtree(npth)
  lands=[m for m in mask if len(drills.query(m.centroid,predicate='intersects'))==0]
  assert len(mask)-len(lands)==len(npth)
  test(pre+'_mask_to_disjoint_copper',distinct(features(lands),gs,index,.56),.127)
  test(pre+'_silk_to_mask',report[pre+'_legend_to_mask_mm'],.15)
  test(pre+'_silk_line',min(f.width for f in cam.get(art,'*.g'+face+'o')if type(f).__name__=='Line'and f.polarity_dark),.15)
 return dict(process_reference='https://www.jlc.com/portal/1/serviceGuide',scope='Unit only. Dimensions in mm. Uses nominal plot and drill geometry before fabrication tolerances. Mask is 1:1. Other region excludes the copper island physically containing the feature centre. Holes are evaluated individually on all four layers. Some checks deliberately use tighter design targets. A component annulus of 0.25 is preferred. Excludes final copper width compensation, narrow same-net concave notches, physical stock, printing resolution, actual lamination, impedances, solder and assembly. Not factory DFM.',tests=tests,failed=bad)
