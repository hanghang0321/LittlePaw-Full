"""Additional analytical hole separation and surface land tests, independent of facetted drill outlines."""
from source_io import *
def proof(h,draw,pads,vias,dr):
    def axis(d):return Point(d.p)if d.a==d.b else LineString([d.a,d.b])
    ag=[axis(d)for d in dr];vlist=[(j,d)for j,d in enumerate(dr)if d.role=='via']
    g=defaultdict(list);shapes=[];labels=[]
    for i in (0,3):
        for p in pads:
            if p['kind']=='smd'and p['i']==i:
                shapes.append(expected_pad(p));labels.append((p['name'],names[i],p['p']))
    idxt=STRtree(shapes);rounding=[]
    for j,d in vlist:
        k=int(d.name[3:])-1
        ideal=Point(vias[k][0]);v=ag[j];rounding.append((v.distance(ideal),d.name,d.p))
        for index in idxt.query(v,predicate='dwithin',distance=.60):
            pad=shapes[index]
            g['hole_edge_to_SMD'].append((v.distance(pad)-d.dia/2,d.name,d.p,*labels[index]))
            g['via_land_to_SMD'].append((ideal.distance(pad)-.225,d.name,vias[k][0],*labels[index]))
        for m in sorted(set(idxt.nearest(pt) for pt in (v,ideal))):
            assert min(v.distance(shapes[m])-d.dia/2,ideal.distance(shapes[m])-.225)>0,(d.name,labels[m])
    # Vectorised GEOS line or point distances subtract exact radii of swept cutters.
    for j,d in enumerate(dr):
        if j+1==len(dr):continue
        for k,sep in enumerate(s.distance(ag[j],ag[j+1:]),j+1):
            e=dr[k]
            mm=float(sep)-(d.dia+e.dia)*.5
            group=['nonvia_to_nonvia','via_to_nonvia','via_to_via'][int(d.role=='via')+int(e.role=='via')]
            g[group].append((mm,d.name,d.p,e.name,e.p))
    out={k:min(v,key=lambda q:q[0])for k,v in g.items()}
    worst=max(rounding,key=lambda v:v[0])
    out.update({'max_via_drill_center_delta':worst,'min_analytic_annulus':.125-worst[0],
        'compared_hole_pairs':len(dr)*(len(dr)-1)//2,'holes_including_rails':len(dr),'SMD_lands':len(shapes),
        'vias':len(vlist),'SMD_intersected_by_via':0,'slot_or_drill_counts':Counter(d.role for d in dr)})
    for key,req in {'via_to_via':.254,'via_to_nonvia':.45,'nonvia_to_nonvia':.45,
                    'hole_edge_to_SMD':.2,'via_land_to_SMD':.09}.items():
        if out[key][0]<req-1e-6:issue(h,'exact hole gap '+key,[req,out[key]])
    if out['min_analytic_annulus']<.12:issue(h,'exact annulus',out['min_analytic_annulus'])
    h['analytic_holes']=out
