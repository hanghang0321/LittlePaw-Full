"""Physical proof for shared USB return and RF C13 stub on A2.5.
Pre-drill position measurements are deliberately distinguished from barrel proof.
"""
from source_io import *
from si_geometry import r,native,segments
def return_geometry(h,by,pads,routes,vias):
    def local(glist,named):
        return min(((v,p)for v,p in glist if p==named))
    ground=[p for p,n in vias if n=='GND']
    pn=[[p for p,n in vias if n==name]for name in ('D_P','D_N')]
    if all(pn):
        branches=[]
        for plus in pn[0]:
            minus=min(pn[1],key=lambda p:math.dist(p,plus))
            candidate=min(ground,key=lambda p:math.dist(plus,p)+math.dist(minus,p))
            ref=Point(candidate)
            row={'D_P':native(plus),'D_N':native(minus),'nearest_common_ground':native(candidate),
                 'distance_plus_minus':[r(math.dist(pt,candidate))for pt in (plus,minus)],
                 'ground_local_by_layer':{}}
            for i,tab in enumerate(by):
                g=unique(t for t in parts(tab['GND'])if t.covers(ref))
                # Avoid claiming attachment simply from a common global GND.
                # Stay within a two mm disk while testing local pad reachability.
                p=unique(t for t in parts(g.intersection(ref.buffer(2,quad_segs=64)))if t.covers(ref))
                v=[x['name']for x in pads if x['net']=='GND' and (x['i']==i or x['kind']=='thru_hole')and p.covers(Point(x['p']))]
                other=min((ref.distance(obj),net)for net,obj in tab.items()if net!='GND')
                row['ground_local_by_layer'][names[i]]={'continuous_GND_area_within_2mm':r(p.area),
                    'pads_within_2mm':v,'center_to_nearest_other_net_mm':[r(other[0]),other[1]],
                    'via_only':bool(p.area<.16)}
            branches.append(row)
        h['USB_common_GND']=branches
    targets=[p for p in pads if p['name']=='C13-1' and p['net']=='GND']
    if not targets:return
    p=unique(targets);pad=expected_pad(p)
    start=p['p'];qs=[q for q in routes if q['i']==p['i']and q['net']=='GND'and start in [q['a'],q['b']]]
    if len(qs)!=1:return
    q=qs[0];end=q['a']if q['a']!=start else q['b']
    if end not in ground:return
    # Via diameter restricted to 0.45 mm by read_kicad and match_sources.
    run=LineString([start,end]).difference(pad).difference(circle(end,.45))
    if run.geom_type!='LineString' or run.is_empty:return
    mid=run.interpolate(.5,normalized=True)
    axis=LineString([(mid.x-.70,mid.y),(mid.x+.70,mid.y)])
    strip=unique(t for t in segments(axis.intersection(by[0]['GND']))if t.distance(mid)<1e-6)
    h['C13_stub']={'land_center':native(start),'via_center':native(end),'free_start':native(run.coords[0]),
        'free_end':native(run.coords[-1]),'free_length_mm':r(run.length),'free_length_mil':r(run.length/.0254),
        'design_width_mm':q['w'],'copper_midspan_width_mm':r(strip.length),
        'reference_overlaps_mm':{names[i]:{net:r(run.intersection(g).length)for net,g in tab.items()if run.intersects(g)}for i,tab in enumerate(by)},
        'midpoint_to_nearest_other_net_mm':r(min(mid.distance(g)for net,g in by[0].items()if net!='GND'))}
