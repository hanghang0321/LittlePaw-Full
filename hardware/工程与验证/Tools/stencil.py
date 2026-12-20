"""Inspect actual paste openings relative to the exported board land map, in mm."""
from check_cam import *
def land(p):
 from shapely.affinity import rotate
 x,y,w,h,a=[p[k] for k in ['x','y','w','h','a']]
 q=box(x-w/2,y-h/2,x+w/2,y+h/2) if p['shape']=='rect' else Point(x,y).buffer(w/2,quad_segs=64)
 return rotate(q,a,origin=(x,y))
def validate(path,ref):
 pads=json.loads(Path(ref).read_text(encoding='utf8'));report={}
 failed=[]
 for i,side in enumerate(['F','B']):
  ink=assemble(path,['*.gtp','*.gbp'][i]);op=list(sh.get_parts(ink))
  tree=STRtree(op);used=collections.Counter();ep={};empty=0
  sizes=[]
  for p in pads:
   if p['side']!=side or p['drill']:continue
   q=land(p)
   ii=tree.query(q,predicate='intersects')
   target=0 if not p['paste'] else (9 if p['ref']=='U4' else 1 if p['ref']=='U1' else 2 if p['ref']=='U5' else 4) if p['thermal'] else 1
   if len(ii)!=target:failed.append(['count',p['name'],len(ii),target]);continue
   if not target:empty+=1;continue
   area=sum(op[j].area for j in ii)
   ratio=area/q.area
   for j in ii:
    used[j]+=1
    if not q.buffer(.002).covers(op[j]):failed.append(['overprint',p['name']])
    # stencil aspect ratio A/(sidewall perimeter x thickness) for 80/100 micron foils
    sizes.append((op[j].area/op[j].length,p['name']))
   if p['thermal']:
    ep[p['name']]=round(ratio*100,2)
    if not ((.865<ratio<.872) if p['name']=='U1-11' else .56<ratio<.66):failed.append(['thermal',p['name'],ratio])
   elif not .995<ratio<1.005:failed.append(['area',p['name'],ratio])
  missing=[j for j in range(len(op))if used[j]!=1]
  if missing:failed.append(['unmatched apertures',side,missing[:12]])
  s=min(sizes)
  report[side]=dict(openings=len(op),pads_skipped=empty,thermal_percent=ep,minimum_paste_web_mm=minspace(op),minimum_area_ratio_at_80um=round(s[0]/.08,3),minimum_area_ratio_at_100um=round(s[0]/.10,3),limiting_pad=s[1])
 report['failed']=failed
 return report
if __name__=='__main__':
 result=validate(*sys.argv[1:3]);print(str(result)[:1100])
 if len(sys.argv)>3:Path(sys.argv[3]).write_text(json.dumps(result,indent=2))
 if result['failed']:sys.exit(1)
