"""Independent physical audit for 4-layer SMT80 panel + KiCad."""
from source_io import *

def panel_proof(h,panel,unit,draw,dr,base):
    outside=unit.difference(panel).area
    framed=abs(panel.area-unit.area)>.0001
    assert outside<.0001,(outside,panel.bounds,unit.bounds)
    framepins=[d for d in dr if not unit.covers(Point(d.p))]
    marks={}
    for i in [0,3]:
        for k in [CU[i],MASK[i]]:
            ms=[o for o in draw[k]if o.kind=='flash' and not unit.covers(Point(o.a))]
            assert all(abs(m.d-(1.0 if k in CU else 2.0))<EPS and m.g.symmetric_difference(circle(m.a,m.d)).area<1e-9 and panel.contains(m.g) for m in ms)
            marks[k]=sorted(m.a for m in ms)
    assert all(marks[k]==marks[CU[0]] for k in marks)
    h['panel']={'framed':framed,'bounds_mm':panel.bounds,'outside_area_mm2':outside,'frame_holes':[(d.p,d.dia)for d in framepins],'fiducial_centers':marks[CU[0]]}
    if not framed:
        assert not framepins and not marks[CU[0]] and panel.symmetric_difference(unit).area<.0001
        return dr
    assert all(d.role=='npth'and abs(d.dia-2)<EPS and panel.contains(d.shape) for d in framepins)
    for d in framepins:d.name='frame'
    assert len(marks[CU[0]])>=3 and len(framepins)>=3
    frameholes=sorted([d.p+(d.dia/2,) for d in framepins])
    assert all(abs(a-b)<EPS for a,b in zip(panel.bounds,(0.,0.,80.,80.)))
    assert sorted(d.p for d in framepins)==[(4,4),(4,76),(76,4),(76,76)]
    assert len(marks[CU[0]])==5,'SMT80: four global fiducials plus one reject fiducial'
    slots=[Polygon(x)for x in panel.interiors]
    widths=[dist(a,b)for i,a in enumerate(slots)for b in slots[i+1:]if a.distance(b)<8]
    h['panel'].update({'tabs':widths,'slots':len(slots),'min_rail_mm':min(g.distance(panel.exterior)for g in slots)})
    assert len(widths)==len(slots)>=3 and min(q['mm']for q in widths)>3 and h['panel']['min_rail_mm']>5
    before=base/'Before-SMT-frame.dxf';after=base/'After-SMT-unit-outline.dxf'
    if before.exists()and after.exists():
        v0,c0=parse_dxf(before);v1,c1=parse_dxf(after)
        assert v0.symmetric_difference(panel).area<1e-5 and v1.symmetric_difference(unit).area<1e-5 and not c1 and c0==frameholes
        h['panel']['dxf_sha256']={p.name:sha(p.read_bytes())for p in [before,after]}
    else:issue(h,'DXF files not provided alongside BOM',True,True)
    return [d for d in dr if d.name!='frame']

def split_windows(path):
    """Read native thermal paste partitions, including the filled rectangle strokes."""
    rr=defaultdict(list);txt=path.read_text('utf8')
    for fp in extract('footprint',txt,1):
        ref=re.search(r'\(property "Reference" "([^"]+)"',fp)[1]
        x,y,*r=num('at',fp);theta=radians(r[0]if r else 0)
        for q in extract('fp_rect',fp,2):
            layer=token('layer',q)
            if layer not in ('F.Paste','B.Paste'):continue
            p0=num('start',q);p1=num('end',q)
            pts=[local((u,v),x,y,theta)for u,v in [(p0[0],p0[1]),(p1[0],p0[1]),(p1[0],p1[1]),(p0[0],p1[1])]]
            g=Polygon(pts);assert token('fill',q)=='yes'
            w=float(token('width',q))
            if w:g=g.buffer(w/2,quad_segs=Q)
            rr[0 if layer=='F.Paste'else 3].append((ref,g))
    return rr

def exact_regions(h,draw,zones):
    results={}
    for i,k in enumerate(CU):
        ger=[o.g for o in draw[k]if o.apt=='Conductor'and o.kind=='region']
        src=[(n,g)for j,n,g in zones if j==i]
        assert len(ger)==len(src),(k,len(ger),len(src))
        trees=Index(ger);seen=set();err=[]
        for net,g in src:
            candidates=[j for j in trees.cover(g.representative_point()) if j not in seen]
            assert candidates,(i,net,g.bounds)
            j=min(candidates,key=lambda j:g.symmetric_difference(ger[j]).area)
            d=g.symmetric_difference(ger[j]).area;err.append(d)
            assert d<1e-6,(i,net,d,g.bounds)
            seen.add(j)
        results[k]={'regions':len(ger),'net_zones':Counter(n for n,g in src),'max_diff_area_mm2':max(err,default=0)}
    h['zones']=results

def verify_capsules(h,pads,dr):
    for p in [q for q in pads if q['drill']]:
        d=unique(x for x in dr if x.name==p['name']and math.dist(x.p,p['p'])<.00072)
        w,t=p['drill']
        if abs(w-t)<EPS:assert d.a==d.b
        else:
            a=radians(p['angle']+(90 if t>w else 0));u=abs(w-t)*.5
            x,y=p['p'];ideal=capsule((x-u*cos(a),y-u*sin(a)),(x+u*cos(a),y+u*sin(a)),min(t,w))
            assert d.shape.hausdorff_distance(ideal)<.00072,p
    h['slot_axis_and_size_verified']=sum(d.a!=d.b for d in dr)

def paste_mask_proof(h,draw,pads,chips,unit,pcb):
    windows=split_windows(pcb);out=h['artwork']={}
    for i,k in enumerate(CU):
        objs=[o for o in draw[k] if o.apt in ('SMDPad','ComponentPad')]
        boardpads=[p for p in pads if p['kind']=='thru_hole' or p['kind']=='smd' and p['i']==i]
        assert len(objs)==len(boardpads),(k,len(objs),len(boardpads))
        for o in draw[k]:
            assert (o.kind,o.apt) in {('line','Conductor'),('region','Conductor'),('region','SMDPad'),('flash','SMDPad'),('flash','ComponentPad'),('flash','ViaPad'),('flash',None)},(k,o.kind,o.apt)
            if o.apt is None:assert i in (0,3) and not unit.covers(Point(o.a))
        idx=Index([o.g for o in objs]);matched=set();errs=[]
        for p in boardpads:
            j=unique(idx.cover(p['p']));assert j not in matched
            matched.add(j)
            expected=expected_pad(p);obj=objs[j]
            assert obj.apt==('SMDPad'if p['kind']=='smd'else'ComponentPad')
            err=expected.symmetric_difference(obj.g).area;errs.append(err)
            assert err<.00003 and expected.hausdorff_distance(obj.g)<.000005,(k,p,err,expected.bounds,obj.g.bounds)
        out[k]=dict(component_pads=len(boardpads),max_pad_difference_mm2=max(errs))
        if i not in (0,3):continue
        md=expose(draw[MASK[i]]);pt=expose(draw[PASTE[i]])
        masks=[expected_pad(p)for p in boardpads if 'Mask'in p['layers']]
        masks.extend(expected_pad(p)for p in pads if p['kind']=='np_thru_hole'and'Mask'in p['layers'])
        masks.extend(circle(o.a,2)for o in draw[k]if o.apt is None)
        pastes=[(p['ref'],expected_pad(p))for p in boardpads if 'Paste'in p['layers']]
        pastes.extend(windows[i])
        for ref,g in pastes:assert chips[ref]['active'],(ref,'DNP paste')
        raw=parts(pt);ix=Index(raw);used=set();deltas=[];per=Counter()
        for ref,g in pastes:
            j=unique(ix.cover(g.representative_point()));assert j not in used,(ref,j)
            err=g.symmetric_difference(raw[j]).area
            if err>.00003 or g.hausdorff_distance(raw[j])>.000005:issue(h,'stencil mismatch',[k,ref,err,g.bounds,raw[j].bounds])
            used.add(j);deltas.append(err);per[ref]+=1
        assert len(used)==len(raw),(k,'extra paste',len(used),len(raw))
        assert set(per)=={r for r,c in chips.items()if c['active'] and c['face']==names[i]}
        ix=Index(parts(md));used=set();merr=[]
        for g in masks:
            j=unique(ix.cover(g.representative_point()));assert j not in used,(k,'merged mask',j,g.bounds)
            err=g.symmetric_difference(ix.geom[j]).area
            if err>.00003 or g.hausdorff_distance(ix.geom[j])>.000005:issue(h,'mask mismatch',[k,err,g.bounds,ix.geom[j].bounds])
            used.add(j);merr.append(err)
        assert len(used)==len(ix.geom),(k,'extra mask',len(used),len(ix.geom))
        out[k].update({'mask_openings':len(masks),'max_mask_difference_mm2':max(merr,default=0),'paste_windows':len(raw),
            'max_paste_difference_mm2':max(deltas,default=0),'split_paste_footprints':Counter(r for r,g in windows[i]),'placed_parts':len(per)})

def inspect_u5(h,draw,dr,pads,routes,vias,panel,unit,cu,indices,nets):
    pp=unique(p for p in pads if p['name']=='U5-11')
    x,y=pp['p'];w,l=pp['wh']
    info=h['U5']={'pad_xy':pp['p'],'pad_dimensions':pp['wh'],'assignment':{p['name']:p['net']for p in pads if p['name'].startswith('U5-')}}
    for label,qx,qy in [('PCB_land',w,l),('NXP_fig37_test',1.30,2.20)]:
        u=box(x-qx/2,y-qy/2,x+qx/2,y+qy/2)
        area=info[label]={'bbox':u.bounds,'drills_in_projection':[d.name for d in dr if d.shape.intersects(u)]}
        for i,k in enumerate(CU):
            traces=[];lands=[];pours=[];close=[]
            for d in draw[k]:
                if d.g.distance(u)>.6:continue
                if d.kind=='line':
                    t=unique(q for q in routes if q['i']==i and {q['a'],q['b']}=={d.a,d.b}and abs(q['w']-d.d)<.000001)
                    close.append((u.distance(d.g),t))
                if not d.g.intersects(u):continue
                if d.kind=='line':traces.append(t)
                elif d.apt=='SMDPad':
                    p=unique(p for p in pads if p['i']==i and d.g.covers(Point(p['p'])))
                    lands.append([p['name'],p['net'],round(u.intersection(d.g).area,7)])
                elif d.kind=='region':pours.append(round(u.intersection(d.g).area,7))
            zones=[(nets.get((i,j),'n/a'),round(indices[i].geom[j].intersection(u).area,7))for j in indices[i].overlap(u)]
            area[k]={'traces':traces,'lands':lands,'pour_mm2':pours,'regions_mm2':zones,
                     'nearest_track_mm':round(min(q[0]for q in close),7) if close else '>0.6'}
        area['top_mask_area']=sum(g.g.intersection(u).area for g in draw[MASK[0]]if g.g.intersects(u))
        area['top_paste_area']=sum(g.intersection(u).area for g in parts(expose(draw[PASTE[0]]))if g.intersects(u))
    say('U5',label,info['assignment'],[(k,len(info['PCB_land'][k]['traces']),info['PCB_land'][k]['lands'])for k in CU])


def graph_sanity(h,stress,unit):
    c=h['connectivity' if not stress else 'stress_'+str(stress)]
    for k in ('shorts','opens','broken_barrels','missing_pads','missing_traces'):
        if c[k]:issue(h,'copper '+k,{'inset':stress,'offenders':c[k]})
    if not(c['physical_nets']==c['input_nets']==c['assigned_nets']):issue(h,'net count mismatch',stress)
    unassigned=c['unassigned_copper_mm2_over_0.0005']
    unclaimed=[(i,a,p)for i,a,p in unassigned if unit.contains(Point(p))]
    c['unit_unassigned_over_0.0005']=unclaimed
    if unclaimed:issue(h,'unclaimed copper within board',(stress,unclaimed),bool(stress))
    if len(unassigned)-len(unclaimed)!=2*len(h['panel']['fiducial_centers']):issue(h,'unmatched frame copper',stress)

def zone_nets(h,indices,nets,zones):
    n=0
    for i,net,g in zones:
        ids=indices[i].overlap(g)
        if not ids or any(nets.get((i,a))!=net for a in ids):issue(h,'zone physical net mismatch',[names[i],net,g.bounds,[nets.get((i,a))for a in ids]])
        else:n+=1
    h['physically_verified_zones']=n

def u5_rules(h,cu,indices,nets,pads,dr):
    info=h['U5'];q=info['assignment']
    for n in (3,5):
        if q['U5-'+str(n)]!='GND':issue(h,'U5 pin should be grounded',n)
    net=q['U5-11']
    if not net.startswith('unconnected-'):issue(h,'U5-11 must be electrically isolated',net)
    ep=expected_pad(unique(p for p in pads if p['name']=='U5-11'))
    j=unique(indices[0].cover(ep.centroid))
    actual=indices[0].geom[j]
    area=ep.symmetric_difference(actual).area
    info.update({'physical_net':nets.get((0,j)),'EP_copper_shape_diff_area_mm2':area})
    if area>1e-5:issue(h,'U5-11 attached copper',area)
    for projection in ['PCB_land','NXP_fig37_test']:
        d=info[projection]
        if d['drills_in_projection']:issue(h,'U5 drill below EP',[projection,d['drills_in_projection']])
        for key in CU:
            if d[key]['traces']:issue(h,'U5 track below EP',[projection,key,d[key]['traces']])
            if key==CU[3]and d[key]['lands']:issue(h,'opposite side pad under U5 projection',[projection,key,d[key]['lands']],True)

def thresholds(h,dr):
    # Project targets as well as ordinary multilayer 1oz/green / ENIG floors,
    # never representatives for a fab's acceptance or factory process control.
    req={'min_clearance':.10,'min_distinct_net':.10,'npth_to_copper':.20,'edge_panel':.30,
         'edge_after_cut':.30,'via_ring':.12,'via_to_other_copper':.20,'component_ring':.20,
         'component_to_other_copper':.30,'via_drill_to_mask':.20,'via_annulus_to_mask':.09,
         'via_drill_to_smd':.20,'via_drill_to_paste':.20,'pad_to_pad':.15,'mask_to_mask':.10,
         'paste_to_paste':.10,'silk_to_mask':.15,'mask_gap_other_copper':.127}
    holes={'via_to_via':.254,'via_to_other_hole':.45,'other_to_other_hole':.45}
    h['review_limits_mm']={**req,**holes,'track_width':.10,'silk_min_stroke':.15,'L2_L3_via_hole_to_other_copper':.30}
    mm=h['geometry']
    for k,v in holes.items():
        if mm[k].get('mm',999)<v-1e-5:issue(h,k,[v,mm[k]])
    for d in dr:
        if d.role=='slot' and (d.dia<.5 or math.dist(d.a,d.b)+d.dia<2*d.dia-1e-6):issue(h,'PTH slot dimensions',d.name)
    for k in CU:
        g=mm[k]
        for key,threshold in req.items():
            if key in g and g[key].get('mm',999)<threshold-.00001:issue(h,k+' '+key,[threshold,g[key]])
        if k in CU[1:3] and g['via_to_other_copper'].get('mm',999)<.30-.00001:
            issue(h,'internal via hole to other copper',[k,g['via_to_other_copper']])
        if g['track_min']and g['track_min']['w']<.1-1e-7:issue(h,'too narrow track',[k,g['track_min']])
        if 'mask_to_mask'not in g:continue
        if g['silk_min_stroke']<.15-1e-7:issue(h,'thin legend',k)
        if g['paste_area_min_ratio_at_0p10mm']<.66:issue(h,'low stencil transfer area ratio at 0.10mm',k)
        for key in ('paste_outside_copper_area','paste_outside_mask_area'):
            if g[key]>1e-6:issue(h,k+' '+key,g[key])
        for key in ('paste_intersects_holes','pads_not_1to1_mask','apertures_crossing_two_copper_areas','nonplated_without_mask','paste_on_non_smd'):
            if g[key]:issue(h,k+' '+key,g[key])
    h['via_process']={'plated_span':'L1-L4','drill_mm':sorted({d.dia for d in dr if d.role=='via'}),'diameter_mm':[.45],
        'unmasked_drill_overlaps_paste':sum(mm[k]['paste_intersects_holes']for k in (CU[0],CU[3])),
        'min_smd_land_to_via_hole_mm':min(mm[k]['via_drill_to_smd'].get('mm',999) for k in(CU[0],CU[3])),
        'intended':'conventional mechanical through vias, both masks tented. Drill technology cannot be measured from files.'}

def run(args,h):
    import assembly_check,pinproof
    pp=args.pcb
    if not args.orientation and args.bom:
        maybe=list(args.bom.parent.glob('*rientation*.csv'))
        if len(maybe)==1:args.orientation=maybe[0]
    h['input_sha256']={k:sha(v.read_bytes())for k,v in vars(args).items()if k!='out'and isinstance(v,Path)and v.is_file()}
    pads,routes,vias,unit,chips,zones=read_kicad(h,pp)
    if args.netlist:pinproof.compare_xml(h,args.netlist,chips,pads)
    pinproof.fab_reports(h,pp,pads)
    say('native KiCad',h['board']['revision'],len(pads),len(routes),len(vias),len(zones))
    gg,draw,dr,panel=read_cam(h,args.gerber)
    inside=panel_proof(h,panel,unit,draw,dr,args.bom.parent if args.bom else args.gerber.parent)
    h['cad_vs_cam']=match_sources(gg,draw,inside,pads,routes,vias)
    verify_capsules(h,pads,dr)
    from holeproof import proof
    proof(h,draw,pads,vias,dr)
    exact_regions(h,draw,zones)
    say('tracks, vias, drills, all four filled layers matched')
    paste_mask_proof(h,draw,pads,chips,unit,pp)
    say('pads, mask and paste openings matched')
    if args.bom and args.cpl:
        bom=assembly_check.assembly(h,chips,args.bom,args.cpl,args.orientation,args.catalog)
        if args.selection:pinproof.selected(h,args.selection,bom,chips)
        if args.contracts:
            from circuit_contracts import contracts
            contracts(h,chips,bom,routes,vias)
        say('assembly',h['assembly']['mounted_count'])
    else:
        issue(h,'BOM/CPL omitted, geometry only',True,True)
    save('result.json',h)
    cu=[expose(draw[k])for k in CU]
    say('merged copper',list(map(lambda g:len(parts(g)),cu)))
    indices,nets=physical(h,cu,dr,pads,routes)
    graph_sanity(h,0,unit)
    zone_nets(h,indices,nets,zones)
    if args.signals:
        from si_geometry import examine_signals
        signal_summary=examine_signals(pp.read_text('utf8'),cu,indices,nets,pads,routes,vias)
        h['SI_net_count']=len(signal_summary['signals'])
    if any(p['name']=='U5-11'for p in pads):
        inspect_u5(h,draw,dr,pads,routes,vias,panel,unit,cu,indices,nets)
        u5_rules(h,cu,indices,nets,pads,dr)
    else:issue(h,'no U5-11 in current design')
    save('result.json',h)
    measure(h,draw,dr,pads,routes,vias,panel,unit,cu,indices,nets)
    thresholds(h,dr)
    if not args.no_stress:
        physical(h,cu,dr,pads,routes,.025,False)
        graph_sanity(h,.025,unit)
    else:issue(h,'erosion stress test omitted',True,True)
    h['checks_completed']=True

def main():
    parser=argparse.ArgumentParser(description=TITLE)
    for k in ('pcb','gerber','out','bom','cpl','orientation','catalog','netlist','selection'):
        parser.add_argument('--'+k,type=Path,required=k in ('pcb','gerber','out'))
    parser.add_argument('--signals',action='store_true')
    parser.add_argument('--contracts',action='store_true')
    parser.add_argument('--no-stress',action='store_true')
    args=parser.parse_args()
    assert bool(args.bom)==bool(args.cpl),'BOM and CPL are a pair'
    if args.contracts and (not args.bom or not args.netlist):raise ValueError('--contracts requires BOM, CPL and schematic XML')
    core.BASE=args.out.resolve()
    core.BASE.mkdir(parents=True,exist_ok=True)
    if any((core.BASE/name).exists()for name in ('result.json','assembly.csv','network.csv')):
        raise FileExistsError('Choose a fresh --out path to avoid mixing revisions')
    h={'title':TITLE,'checks_completed':False,'status':'INCOMPLETE','notes':[],'failures':[],
        'software':{'Python':sys.version.split()[0],'Shapely':s.__version__,'GEOS':s.geos_version_string},
        'frame_coordinates':'mm, lower left of 80x80 frame. KiCad x = X + 60, y = 140 - Y'}
    try:
        run(args,h)
    except Exception as exc:
        issue(h,'exception: '+type(exc).__name__,str(exc)[:2000])
        traceback.print_exc()
    h['seconds']=round(time.monotonic()-core.T,2)
    h['status']='FAIL' if h['failures']else 'PASS_GEOMETRY_ONLY'if not args.bom or args.no_stress else 'PASS_WITH_NOTES'if h['notes']else'PASS'
    save('result.json',h)
    say('end',h['status'],'failures',len(h['failures']),str(h['failures'][:4])[:620],'notes',len(h['notes']))
    return int(bool(h['failures']))

if __name__=='__main__':sys.exit(main())
