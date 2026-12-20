"""Checks JLC part assignments and mounting data against actual KiCad pad positions."""
from source_io import *

def table(path):
    with path.open(encoding='utf-8-sig',newline='')as f:
        return [[s.strip()for s in q]for q in csv.reader(f)if q]
def cplxy(q):
    return tuple(float(x.removesuffix('mm'))for x in q[1:3])
def centroid2(p,q):return tuple((a+b)/2 for a,b in zip(p,q))
def onepad(c,n):
    return unique(p['p']for p in c['pads']if p['pin']==n and p['kind']!='np_thru_hole')

def assembly(h,chips,bompath,cplpath,orientation=None,catalog=None):
    br=table(bompath);cr=table(cplpath)
    assert br[0]==['Comment','Designator','Footprint','LCSC Part #'],br[0]
    assert cr[0]==['Designator','Mid X','Mid Y','Layer','Rotation'],cr[0]
    b={};codes=defaultdict(set);supplier={};notes=[]
    for q in br[1:]:
        assert len(q)==4 and all(q[0:3]),q
        mpn,refs,fp,code=q
        if not re.fullmatch(r'C[0-9]+',code):issue(h,'unresolved SKU',q)
        if code:codes[code].add((mpn,fp))
        for r in re.split(r'\s*,\s*',refs):
            assert r and r not in b,r
            b[r]=q
    for code,mpns in codes.items():
        if len(mpns)!=1:issue(h,'part definition conflict',[code,sorted(mpns)])
    cpl={q[0]:q for q in cr[1:]}
    assert len(cpl)==len(cr)-1
    active={r for r,c in chips.items()if c['active']}
    assert active==set(cpl)==set(b),{'cpl_vs_cad':sorted(active^set(cpl)),'bom_vs_cad':sorted(active^set(b))}
    if catalog:
        rows=table(catalog)
        assert len(rows[0])>=4
        for q in rows[1:]:
            for r in re.split(r'\s*,\s*',q[0]):
                assert r not in supplier
                supplier[r]=q[1:4]
        for r,(mpn,code,fp)in supplier.items():
            if r not in b or [b[r][0],b[r][3]]!=[mpn,code]:issue(h,'SKU or MPN mismatch against supplied catalog',[r,mpn,code,b.get(r)])
            elif fp in ('0201','0402','0603','0805','0806','1206') and fp not in b[r][2] and not (fp=='0806'and '2016'in b[r][2]):
                issue(h,'catalog package label mismatch',[r,fp,b[r][2]],True)
    orientation=orientation if orientation and orientation.exists()else None
    if orientation:
        o=table(orientation)
        is_pnp='工程对位脚' in o[0] and '实际 CPL 度'in o[0]
        orient={q[0]:q for q in o[1:]}
        assert len(orient)==len(o)-1 and active==set(orient),'orientation refs'
    else:
        orient={}
        issue(h,'orientation reference unavailable',True,True)
    paired=0;markers=0;axes=0;max_rot=0;max_pos=0
    side=Counter();rows=[];board_offsets={};omitted=[]
    for r in sorted(cpl):
        c=chips[r];q=cpl[r];part=b[r]
        assert len(q)==5 and q[3]==c['side'] and all(x.endswith('mm')for x in q[1:3]),q
        side[c['side']]+=1
        x=cplxy(q);a=float(q[4])
        assert 0<=a<360 and all(math.isfinite(t)for t in x),q
        padset=[p for p in c['pads']if p['kind']=='smd'and'Paste'in p['layers']]
        ids=[p['pin']for p in padset]
        expected=c['center'];want=None
        def vector(n1,n2):
            return angle(onepad(c,n1),onepad(c,n2),c['side'])
        if re.fullmatch(r'[CRLD]\d+',r)or r.startswith('LED'):
            assert len(padset)==2,(r,ids)
            start='K'if r.startswith('LED')else '1'
            if r.startswith('D'):
                target='VCC'if r=='D1'else'NetC30_1'
                start=unique(p['pin']for p in padset if p['net']==target)
            other=unique(n for n in ids if n!=start)
            expected=centroid2(*[p['p']for p in padset])
            want=vector(start,other)
            pitch=math.dist(padset[0]['p'],padset[1]['p'])
            for lab,lo,hi in [('0201',.42,.73),('0402',.72,1.27),('0603',1.15,1.99),('0805',1.5,2.6)]:
                if lab==part[2] and not lo<=pitch<=hi:issue(h,'body size vs pad distance',[r,lab,pitch])
            paired+=1
            spare=[p['pin']for p in c['pads']if p['kind']=='smd'and 'Paste'not in p['layers']]
            if spare:omitted.append((r,ids,spare))
        else:
            if r in ('J2','TF1','SW1'):
                # Mechanical pickup centers are not footprint origins. Record
                # the actual offsets and require a matching pin position in
                # the engineering orientation table, including any revision.
                board_offsets[r]=[round(v-u,6)for v,u in zip(x,expected)]
                if not orient:issue(h,'mechanical center needs drawing confirmation',r,True)
                expected=x
            if r.startswith(('Q','SW')):want=vector('1','2')
            elif r.startswith('MIC'):want=vector('1','2')+90
            elif r.startswith('U')and r not in ('U16','U17','U18'):
                want=vector('1','2')+(-90 if '2020' in part[0]else 90)
            elif r in ('Y1',):want=vector('1','2')+90
            elif r in ('Y2','J5'):want=vector('1','2')
            elif r in ('H3','J1','TF1'):want=vector('1','2')-90
            elif r=='J9':want=vector('1','2')+90
            elif r=='J6':want=vector('1','2')+180
            elif r=='J4':want=angle(x,onepad(c,'2'),c['side'])-90
            elif r.startswith('Key'):want=angle(x,onepad(c,'2'),c['side'])-132.78
            elif r in ('U17','U18'):
                want=angle(x,onepad(c,'1'),c['side'])-225.379
            elif r=='U16':want=angle(x,onepad(c,'1'),c['side'])-68.907
            elif r=='J2':want=vector('A1/B12','A4/B9')+180
            elif r=='J3':want=vector('1','3')
        dp=math.dist(x,expected);max_pos=max(max_pos,dp)
        if dp>.00005:issue(h,'CPL offset',[r,x,expected,dp])
        if want is not None:
            axes+=1;err=angle_err(a,want);max_rot=max(max_rot,err)
            if err>.02:issue(h,'CPL rotation axis',[r,a,want%360,err])
        else:notes.append(r)
        if orient:
            o=orient[r]
            if is_pnp:
                assert o[1]==part[3]and o[2]==part[0]and o[3]==part[2],(r,'marker SKU')
                pt=tuple(float(v)for v in o[10:12])
                view={'正面':'Top','底面':'Bottom'}[o[4]]
                # Project the direction using the actual placement face.
                calculated=angle(x,pt,view)
                o=[r,view,*o[5:8],None,o[8],*o[10:12],str(calculated)]
            assert len(o)>=10 and o[1]==c['side']and math.dist([float(t)for t in o[2:4]],x)<.00005 and angle_err(float(o[4]),a)<.001,r
            m=tuple(float(t)for t in o[7:9])
            pp=onepad(c,o[6])
            if math.dist(pp,m)>.00005 or angle_err(float(o[9]),angle(x,pp,c['side']))>.01:issue(h,'orientation marker or bearing',[r,m,pp,o[9],angle(x,pp,c['side'])])
            markers+=1
        known=c['props']
        for field in ['LCSC','LCSC Part #','LCSC Code']:
            if known.get(field) and known[field]!=part[3]:issue(h,'Kicad part code conflict',[r,part[3],known[field]])
        if known.get('MPN')and known['MPN']!=part[0]:issue(h,'KiCad MPN conflict',[r,part[0],known['MPN']])
        rows.append([r,part[0],part[3],part[2],q[3],*x,a,''if want is None else round(want%360,5),round(dp,7),','.join(ids),c['fp'],known.get('Value'),known.get('Part','')])
    h['assembly']={'BOM_rows':len(br)-1,'SKU_count':len(codes),'mounted_count':len(cpl),'side':side,
        'catalog_assignments':len(supplier),'orientation_pin_checks':markers,'passive_midpoints':paired,
        'direction_checks':axes,'unverified_axes':notes,'max_angle_difference_deg':max_rot,'max_xy_difference_mm':max_pos,
        'mechanical_center_offsets_mm':board_offsets,'selectable_links_pasted_then_spare':omitted}
    if notes:issue(h,'no independent axis for these materials',notes,True)
    with (core.BASE/'assembly.csv').open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.writer(f);w.writerow(['ref','MPN','SKU','package','side','X','Y','CPL_deg','pin_axis_derived_deg','offset_mm','direct_paste_pins','KiCad_Footprint','KiCad_Value','KiCad_Part'])
        w.writerows(rows)
    return b
