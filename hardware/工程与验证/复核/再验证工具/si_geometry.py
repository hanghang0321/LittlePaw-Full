"""LittlePaw USB, RF and serial flash trace geometry, using exposed final Gerber copper."""
from production_audit import *
import networkx as nx
from shapely.ops import substring
USB=["D_N","D_P","D'_N","D'_P"]
RF=['LNA_IN','NetC12_2','NetJ5_1','NetJ4_2']
FLASH=['SPICLK','SPICS0','SPID','SPIHD','SPIQ','SPIWP']
XTAL=['XTALP','XTALN','NetC14_2']
WANTED=USB+RF+FLASH+XTAL

def segments(g):
    if g.is_empty:return []
    if g.geom_type=='LineString':return [g]
    if g.geom_type in ('GeometryCollection','MultiLineString'):return [line for p in g.geoms for line in segments(p)]
    return []
def native(a):
    return [round(float(a[0])+60,5),round(140-float(a[1]),5)]
def rangepoint(line):return [native(line.coords[0]),native(line.coords[-1])]
def r(x):return round(float(x),5)

def layers_by_net(cu,indices,nets):
    by=[]
    for i in range(4):
        reg=defaultdict(list)
        for g in parts(cu[i]):
            z=unique(indices[i].overlap(g))
            reg[nets.get((i,z),'fid')].append(g)
        by.append({net:(s.union_all(v)if len(v)>1 else v[0])for net,v in reg.items()})
    return by

def parallel(a,b):
    # Matching parallel straight segments only, excluding bends, series
    # component body and connector breakout.
    dist_bins=Counter();par=0
    for p in a:
        x,y=p['a'];u,v=p['b'];len0=hypot(u-x,v-y)
        if len0<1e-6:continue
        dx,dy=(u-x)/len0,(v-y)/len0
        for q in b:
            if q['i']!=p['i']:continue
            uu=[(axis[0]-x)*dx+(axis[1]-y)*dy for axis in [q['a'],q['b']]]
            vv=[(axis[0]-x)*dy-(axis[1]-y)*dx for axis in [q['a'],q['b']]]
            if abs(vv[1]-vv[0])>.03 or abs(vv[1]-vv[0])>abs(uu[1]-uu[0])*.04:continue
            fit=min(max(uu),len0)-max(min(uu),0.)
            if fit<=1e-6:continue
            gap=abs(sum(vv))*.5-.5*(q['w']+p['w'])
            if gap>.8:continue
            dist_bins[(p['i']+1,round(gap,2))]+=fit
            if .12<=gap<=.18:par+=fit
    return {'parallel_overlap_gap_0p12_to_0p18':r(par),'overlap_by_layer_and_gap':[[i,gap,r(x)]for(i,gap),x in sorted(dist_bins.items())]}

def topology(net,routes,pads,vias):
    # Split the linework at all T junctions, then join actual pin and via
    # disks to touching endpoints. Via traversal follows nominal z values.
    graph=nx.Graph()
    depths=[0,.11,1.09,1.20]
    branches=[];pins=[];spans=Counter()
    per=[[]for i in names]
    for p in pads:
        if p['net']!=net:continue
        key=p['name'];pins.append(key)
        for i in ([p['i']]if p['kind']=='smd'else range(4)):
            per[i].append(((key,i),p['p'],expected_pad(p)))
            if i!=p['i']and p['kind']!='smd':
                graph.add_edge((key,i),(key,p['i']),weight=abs(depths[i]-depths[p['i']]),kind='depth')
    for k,(pt,n) in enumerate(vias):
        if n!=net:continue
        key='via_'+str(k+1)
        for i in range(4):
            per[i].append(((key,i),pt,circle(pt,.45)))
            if i:graph.add_edge((key,i-1),(key,i),weight=depths[i]-depths[i-1],kind='depth')
    for i in range(4):
        long=[LineString([q['a'],q['b']])for q in routes if q['i']==i and q['net']==net]
        if not long:continue
        for line in segments(s.union_all(long)):
            spans[i+1]+=line.length
            pts=list(line.coords)
            for p,q in zip(pts,pts[1:]):
                graph.add_edge((p,i),(q,i),weight=math.dist(p,q),kind='line')
            for key,center,g in per[i]:
                for p in pts:
                    if g.distance(Point(p))<1.e-6:
                        graph.add_edge(key,(p,i),weight=math.dist(p,center),kind='land')
    paths={}
    for a in sorted(pins):
        for b in sorted(pins):
            if a>=b:continue
            ka=next(q for q in graph if q[0]==a);kb=next(q for q in graph if q[0]==b)
            try:p=nx.shortest_path(graph,ka,kb,weight='weight')
            except nx.NetworkXNoPath:
                paths[a+'>'+b]={'unresolved_centerline':True};continue
            sizes=Counter()
            for u,v in zip(p,p[1:]):
                edge=graph.edges[(u,v)];sizes[edge['kind']]+=edge['weight']
            paths[a+'>'+b]={'xy_mm':r(sizes['land']+sizes['line']),'z_estimate_mm':r(sizes['depth']),'overall_estimate_mm':r(sum(sizes.values()))}
    return dict(signal_net=net,trace_length_by_layer_mm={str(k):r(v)for k,v in sorted(spans.items())},pad_pair_lengths=paths)

def one_signal(net,rs,by,via_centers,gd):
    out={};gnds=[Point(p)for p in gd]
    for i in range(4):
        lines=[LineString([q['a'],q['b']])for q in rs if q['i']==i]
        if not lines:continue
        path=s.union_all(lines);reference={}
        for j in [[1],[0,2],[1,3],[2]][i]:
            tbl=by[j];gd_geom=tbl['GND'];ungrounded=path.difference(gd_geom)
            refs={k:r(path.intersection(g).length)for k,g in tbl.items()if path.intersects(g)}
            gap=max(0.,path.length-sum(refs.values()))
            groups=segments(s.line_merge(ungrounded))
            worst=sorted(groups,key=lambda g:-g.length)[:4]
            reference[names[j]]={'same_layer_as_signal':False,'projected_net_mm':refs,'void_mm':r(gap),'gnd_pct':round(100*refs.get('GND',0)/path.length,1),
                'over_gnd_or_3v3_pct':round(100*(refs.get('GND',0)+refs.get('3V3',0))/path.length,1),
                'non_gnd_runs_mm_CAD_xy':[[r(a.length),*rangepoint(a)]for a in worst if a.length>.03]}
        out[names[i]]={'centerline_mm':r(path.length),'widths':sorted(set(q['w']for q in rs if q['i']==i)),
           'reference':reference,'nearby_ground_drills':len([p for p in gnds if p.distance(path)<1.5])}
    nearby=[]
    for p in via_centers:
        ranked=sorted((math.dist(p,q),native(q))for q in gd)[:3]
        nearby.append({'signal_via':native(p),'nearest_gnd_vias':[[r(d),q]for d,q in ranked]})
    return out,nearby

def antenna_zone(h,src,by):
    keep=defaultdict(list)
    for z in extract('zone',src,1):
        n=token('name',z,'')
        if 'J5'not in n:continue
        layer=token('layer',z);i=names.index(layer)
        p=Polygon([kcoord(float(x),float(y))for x,y in re.findall(r'\(xy ([\d.-]+) ([\d.-]+)\)',z)])
        assert p.is_valid and '(vias not_allowed)'in z and '(copperpour not_allowed)'in z
        xs=sorted((net,r(p.intersection(g).area))for net,g in by[i].items()if p.intersects(g)and p.intersection(g).area>1.e-7)
        keep[layer].append({'name':n,'area_mm2':r(p.area),'projected_copper_mm2':xs,'corners':[native(q)for q in p.exterior.coords[:-1]]})
    h['antenna_clearance']=keep

def examine_signals(src,cu,indices,nets,pads,routes,vias):
    by=layers_by_net(cu,indices,nets)
    h={'signals':{},'method':'nominal exposed copper, pre-drill projections. CAD coordinate origin. Via z 0.11/0.98/0.11 mm estimated for 1.2 mm board.'}
    active={net:[q for q in routes if q['net']==net]for net in WANTED}
    for net,rs in active.items():
        if not rs:continue
        record=topology(net,rs,pads,vias)
        record['projection'],record['transition_ground']=one_signal(net,rs,by,[p for p,n in vias if n==net],[p for p,n in vias if n=='GND'])
        h['signals'][net]=record
    h['USB_pair']={'connector':parallel(active['D_N'],active['D_P']),'chip':parallel(active["D'_N"],active["D'_P"])}
    antenna_zone(h,src,by)
    from return_geometry import return_geometry
    return_geometry(h,by,pads,routes,vias)
    save('signals.json',h)
    return h

def main():
    p=Path(sys.argv[1]).resolve()
    core.BASE=Path(sys.argv[2]).resolve()
    core.BASE.mkdir(exist_ok=False)
    pcb=unique((p/'KiCad').glob('*.kicad_pcb'))
    h={'notes':[],'failures':[]}
    pads,routes,vias,unit,chips,zones=read_kicad(h,pcb)
    gg,draw,dr,panel=read_cam(h,p/'sim')
    inside=panel_proof(h,panel,unit,draw,dr,p)
    h['cad_vs_cam']=match_sources(gg,draw,inside,pads,routes,vias)
    exact_regions(h,draw,zones)
    cu=[expose(draw[k])for k in CU]
    idx,nets=physical(h,cu,dr,pads,routes)
    ex=examine_signals(pcb.read_text('utf8'),cu,idx,nets,pads,routes,vias)
    print(ex['USB_pair']);print(ex['antenna_clearance'])
    save('sources.json',h)
if __name__=='__main__':main()
