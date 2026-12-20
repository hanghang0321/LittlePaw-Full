"""Independent physical copper proof for LittlePaw panel or unit. Python 3.12, Shapely 2.2 or higher. No network or upload."""
from pathlib import Path
from collections import Counter, defaultdict
from dataclasses import dataclass
from math import hypot, radians, cos, sin, pi, atan2
from io import BytesIO
from zipfile import ZipFile
import hashlib, re, json, time, sys, csv
import shapely as s
from shapely import Point, Polygon, LineString, STRtree, box
from shapely.ops import nearest_points
BASE=Path(__file__).resolve().parent
T=time.monotonic()
def say(*msg):print(round(time.monotonic()-T,2), *msg,flush=True)
def sha(data):return hashlib.sha256(data).hexdigest()
def save(name,obj): (BASE/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2,default=lambda x:x.item()),encoding='utf8')
def fstr(g): return [round(v,6) for v in g.coords[0]]
def xy(p): return [round(float(v),6) for v in p[:2]]
def unique(x):
    x=list(x)
    assert len(x)==1,x
    return x[0]
Q=64
names=('F.Cu','In1.Cu','In2.Cu','B.Cu')
def circle(p,d):
    return Point(p).buffer(d/2,quad_segs=Q)
def capsule(a,b,d):
    return (LineString([a,b]) if a!=b else Point(a)).buffer(d/2,quad_segs=Q)
def parts(g):
    if g.is_empty:return []
    if g.geom_type=='Polygon':return [g]
    if g.geom_type in ('MultiPolygon','GeometryCollection'):return [p for h in g.geoms for p in parts(h)]
    return []
def gcoord(x,y):
    return (round(float(x)-60,7),round(float(y)+140,7))
def GerberCoord(x,y):
    return gcoord(int(x)*1e-6,int(y)*1e-6)
def kcoord(x,y):return gcoord(x,-y)
def dist(g,h):
    p,q=nearest_points(g,h)
    return {'mm':round(p.distance(q),7),'point1':fstr(p),'point2':fstr(q)}
@dataclass
class Draw:
    g:object
    kind:str
    apt:str
    a:tuple
    b:tuple
    d:float
    dark:bool
def gerber(data):
    assert '%FSLAX46Y46*%' in data and '%MOMM*%' in data
    result=[];cmd={};profile=[];pts=None;t=None;prev=None;active=None;dark=True;gcode=1
    for line in data.splitlines():
        if line in ('%FSLAX46Y46*%','%MOMM*%','M02*','G75*'): continue
        if line.startswith('G04'):
            if 'TA.AperFunction' in line:t=line.replace('*','').split(',')[1]
            elif 'TD' in line:t=None
            continue
        if line.startswith('%ADD'):
            m=re.fullmatch(r'%ADD(\d+)([COR]),([\d.X]+)\*%',line)
            assert m and int(m[1]) not in cmd,line
            cmd[int(m[1])]=(m[2],[float(q)for q in m[3].split('X')],t);continue
        if line in ('%LPD*%','%LPC*%'):dark=line[3]=='D';continue
        if line.startswith('D'):
            active=int(line[1:-1]);assert active in cmd
            continue
        if line in ('G01*','G02*','G03*'):gcode=int(line[1:3]);continue
        if line=='G36*':
            assert pts is None
            pts=[];continue
        if line=='G37*':
            assert len(pts)>2 and pts[-1]==pts[0]
            shape=Polygon(pts)
            if not shape.is_valid:shape=s.union_all(parts(s.make_valid(shape)))
            assert shape.is_valid and shape.area>0
            result.append(Draw(shape,'region',t,tuple(pts[0]),tuple(pts[-1]),0,dark));pts=None;continue
        m=re.fullmatch(r'X(-?\d+)Y(-?\d+)(?:I(-?\d+)J(-?\d+))?D0([123])\*',line)
        assert m,line
        p=GerberCoord(m[1],m[2]);op=int(m[5])
        if pts is not None:
            assert op==(2 if not pts else 1) and gcode==1
            pts.append(p)
        elif op==3:
            shape,sizes,kind=cmd[active];x,y=p;w=sizes[0]
            if shape=='C':geom=circle(p,w)
            if shape=='R':
                h=sizes[1];geom=box(x-w/2,y-h/2,x+w/2,y+h/2)
            if shape=='O':
                h=sizes[1];dx=max(0,(w-h)*.5);dy=max(0,(h-w)*.5)
                geom=capsule((x-dx,y-dy),(x+dx,y+dy),min(w,h))
            result.append(Draw(geom,'flash',kind,p,p,w,dark))
        elif op==1:
            shape,size,kind=cmd[active];assert shape=='C';w=size[0]
            if gcode==1: geom=capsule(prev,p,w)
            else:
                assert m[3] and m[4]
                x=prev[0]+int(m[3])*1e-6;y=prev[1]+int(m[4])*1e-6
                r=hypot(x-prev[0],y-prev[1]);start=atan2(prev[1]-y,prev[0]-x)
                end=atan2(p[1]-y,p[0]-x)
                if gcode==2 and end>=start:end-=2*pi
                if gcode==3 and end<=start:end+=2*pi
                steps=int(abs(end-start)/(pi/(2*Q)))+1
                ps=[(x+r*cos(start+(end-start)*i/steps), y+r*sin(start+(end-start)*i/steps))for i in range(1,steps)]
                geom=LineString([prev]+ps+[p]).buffer(w/2,quad_segs=Q)
            result.append(Draw(geom,'line',kind,prev,p,w,dark))
        prev=p
    assert pts is None and data.strip().endswith('M02*') and data.count('M02*')==1
    return result
@dataclass
class Drill:
    role:str
    p:tuple
    a:tuple
    b:tuple
    dia:float
    shape:object
    name:str=''
    net:str=''
def holes(data,plated):
    assert ('TF.FileFunction,Plated,1,4,PTH' if plated else 'TF.FileFunction,NonPlated,1,4,NPTH') in data
    assert 'METRIC' in data and 'G90' in data and data.strip().endswith('M30')
    types={};result=[];selected=None;attr=None
    for line in data.splitlines():
        if line.startswith(';'):
            if 'TA.AperFunction' in line:attr=line.split(',')[-1]
            continue
        if line in ('G90','G05','M48','M30','FMAT,2','METRIC','%'):continue
        if line.startswith('T'):
            if 'C' in line:
                tool,w=line.split('C');types[tool]=(float(w),attr);attr=None
            else:selected=types[line]
            continue
        def getpt(sub):
            m=re.fullmatch(r'X([\d.-]+)Y([\d.-]+)',sub);assert m,sub
            return gcoord(m[1],m[2])
        pieces=line.split('G85')
        a,b=getpt(pieces[0]),getpt(pieces[-1])
        p=(round((a[0]+b[0])/2,7),round((a[1]+b[1])/2,7));d,att=selected
        kind='npth' if not plated else 'via' if att=='ViaDrill' else 'slot' if len(pieces)>1 else 'pin'
        result.append(Drill(kind,p,a,b,d,capsule(a,b,d)))
    return result
def profile(data):
    coords=[]
    for row in data.splitlines():
        m=re.fullmatch(r'X(-?\d+)Y(-?\d+)D0([12])\*',row)
        if not m:
            assert row.startswith(('G04','%','D','G01','M02')),row
            continue
        if m[3]=='2':coords.append([])
        coords[-1].append(GerberCoord(m[1],m[2]))
    coords=[list(p.coords)for p in s.get_parts(s.line_merge(s.MultiLineString(coords)))]
    assert all(p[0]==p[-1]for p in coords)
    polys=sorted([Polygon(p)for p in coords],key=lambda g:-g.area)
    assert all(g.is_valid for g in polys)
    fp=polys[0].difference(s.union_all(polys[1:]))
    assert fp.geom_type=='Polygon' and len(fp.interiors)==len(polys)-1
    return fp

def cad(source):
    src=source.read_text('utf8')
    def extract(t,txt,depth):
        tab='\t'*depth
        return re.findall(r'\n'+tab+r'\('+t+r'\b.*?\n'+tab+r'\)',txt,re.S)
    def tok(t,txt,default=None):
        m=re.search(r'\('+t+r' ((?:"[^"]*"|[^)"])*)\)',txt)
        return m[1].strip('"')if m else default
    def pos(t,txt):return tuple(map(float,tok(t,txt).split()))
    assert '(thickness 1.2)' in src
    pads=[];routes=[];vias=[]
    for fp in extract('footprint',src,1):
        ref=re.search(r'\(property "Reference" "([^"]+)"',fp)[1]
        x,y,*r=pos('at',fp);a=radians(r[0] if r else 0.)
        for pad in extract('pad',fp,2):
            pin,ptype,shape=re.search(r'\(pad "(.*?)" (\w+) (\w+)',pad).groups()
            u,v,*angle=pos('at',pad)
            p=kcoord(x+u*cos(a)+v*sin(a),y+v*cos(a)-u*sin(a))
            what=tok('layers',pad)
            net=tok('net',pad);drill=tok('drill',pad)
            if drill:
                q=list(map(float,drill.replace('oval ','').split()));drill=(q[0],q[-1])
            layer=names.index(what.split('"')[0])if ptype=='smd' else 0
            pads.append(dict(name=ref+'-'+pin,net=net,p=p,kind=ptype,shape=shape,i=layer,wh=pos('size',pad),drill=drill,angle=angle[0] if angle else 0,ref=ref,pin=pin,layers=what,fp_angle=r[0] if r else 0))
    for route in extract('segment',src,1):
        a=kcoord(*pos('start',route));b=kcoord(*pos('end',route))
        routes.append(dict(i=names.index(tok('layer',route)),a=a,b=b,w=float(tok('width',route)),net=tok('net',route)))
    for via in extract('via',src,1):
        assert tok('layers',via)=='F.Cu" "B.Cu'and pos('size',via)==(.45,) and pos('drill',via)==(.2,) and tok('filling',via,'no')=='no' and tok('capping',via,'no')=='no'
        vias.append((kcoord(*pos('at',via)),tok('net',via)))
    assert pads and routes and vias
    assert len(re.findall(r'\n\t\(via\b',src))==len(vias)
    assert not re.findall(r'\n\t\(arc\b',src)
    return pads,routes,vias
def match_sources(gg,draw,dr,cadpads,routes,vias):
    for i,k in enumerate(CU):
        assert 'TF.FileFunction,Copper,L'+str(i+1)+',' in gg[k] and 'TF.FilePolarity,Positive' in gg[k]
        assert all(obj.dark for obj in draw[k])
        f=lambda a,b,d:(tuple(sorted((a,b))),d)
        for o in draw[k]:
            if o.kind=='line':assert o.g.equals_exact(capsule(o.a,o.b,o.d),1e-10),'non-linear CAD trace'
            if o.apt=='ViaPad':assert o.g.equals_exact(circle(o.a,o.d),1e-10),'via not circular'
        ge=Counter(f(ob.a,ob.b,ob.d) for ob in draw[k] if ob.kind=='line')
        de=Counter(f(q['a'],q['b'],q['w']) for q in routes if q['i']==i)
        assert ge==de,(i,len(ge),len(de),list((ge-de).items())[:3],list((de-ge).items())[:3])
        gv=Counter((ob.a,ob.d) for ob in draw[k] if ob.apt=='ViaPad')
        assert gv==Counter((p,.45)for p,net in vias)
    dridx=STRtree([Point(d.p) for d in dr]);matched=set();deltas=[]
    for v,(p,net) in enumerate(vias):
        k=unique(dridx.query(Point(p),predicate='dwithin',distance=.00072));d=dr[k]
        assert d.role=='via' and d.dia==.20 and k not in matched
        d.name='via'+str(v+1);d.net=net;matched.add(k);deltas.append(Point(d.p).distance(Point(p)))
    for pad in cadpads:
        if not pad['drill']:continue
        k=unique(dridx.query(Point(pad['p']),predicate='dwithin',distance=.00072));d=dr[k]
        assert k not in matched and ((d.role=='npth')==(pad['kind']=='np_thru_hole'))
        assert abs(min(pad['drill'])-d.dia)<1e-7 and abs(max(pad['drill'])-d.dia-hypot(d.a[0]-d.b[0],d.a[1]-d.b[1]))<1e-6
        d.name=pad['name'];d.net=pad['net'];matched.add(k);deltas.append(Point(d.p).distance(Point(pad['p'])))
    assert len(dr)-len(matched)==0
    return {'cad_points_max_drill_rounding_mm':round(max(deltas),8),'cad_tracks_exact':len(routes),'cad_vias_exact':len(vias),'cad_pads_including_nonplated':len(cadpads),
            'drill_types':Counter(f'{d.role} d{d.dia:g} L{round(hypot(d.a[0]-d.b[0],d.a[1]-d.b[1])+d.dia,3)}' for d in dr)}
CU=['F_Cu.gtl','In1_Cu.g1','In2_Cu.g2','B_Cu.gbl']
MASK=['F_Mask.gts',None,None,'B_Mask.gbs']
PASTE=['F_Paste.gtp',None,None,'B_Paste.gbp']
SILK=['F_Silkscreen.gto',None,None,'B_Silkscreen.gbo']
def expose(objs):
    out=s.GeometryCollection()
    last=None;pending=[]
    for d in objs:
        if last!=None and last!=d.dark:
            q=s.union_all(pending)
            out=out.union(q) if last else out.difference(q)
            pending=[]
        pending.append(d.g);last=d.dark
    q=s.union_all(pending)
    return out.union(q) if last else out.difference(q)
class Index:
    def __init__(self,shapes):
        self.geom=shapes;self.idx=STRtree(shapes);s.prepare(shapes)
    def cover(self,point):
        p=Point(point)
        return [int(i)for i in self.idx.query(p) if self.geom[i].covers(p)]
    def overlap(self,g):
        return [int(i)for i in self.idx.query(g) if self.geom[i].intersects(g)]
class Groups:
    def __init__(self):self.rep={}
    def find(self,k):
        cur=self.rep.setdefault(k,k)
        if cur!=k: self.rep[k]=self.find(cur)
        return self.rep[k]
    def join(self,keys):
        for k in keys[1:]:
            a,b=self.find(keys[0]),self.find(k)
            if a!=b:self.rep[b]=a
def physical(h,cu,dr,pads,routes,erosion=0,write_network=True):
    # Make real circular/slot cutouts. Vertical connections are *only* added
    # where actual PTH walls touch remaining copper on a layer.
    holes_idx=Index([d.shape for d in dr])
    idx=[];open_holes=[];bad_pads=[];bad_tracks=[]
    for i,c in enumerate(cu):
        pieces=[]
        for g in parts(c):
            if erosion:g=g.buffer(-erosion,quad_segs=8)
            if g.is_empty:continue
            near=holes_idx.overlap(g)
            if near:g=g.difference(s.union_all([dr[j].shape for j in near]))
            pieces.extend([a for a in parts(g) if a.area>1e-11])
        idx.append(Index(pieces))
    groups=Groups();attachments=[]
    for d in dr:
        if d.role=='npth':continue
        keys=[]
        fringe=d.shape.buffer(.003,quad_segs=4)
        for i,ix in enumerate(idx):
            linked=ix.overlap(fringe)
            if len(linked)!=1:open_holes.append([d.name,d.net,d.p,i+1,len(linked)])
            keys.extend((i,j)for j in linked)
        groups.join(keys)
        if keys:attachments.append((keys[0],d.net,d.name,d.p))
    for pad in pads:
        if pad['kind']!='smd':continue
        i=pad['i'];hops=idx[i].cover(pad['p'])
        if len(hops)!=1:bad_pads.append(pad);continue
        attachments.append(((i,hops[0]),pad['net'],pad['name'],pad['p']))
    if not erosion:
        # Check named tracks against the physical net inferred from their
        # exposed endpoints. Whole centerlines are compared before drilling.
        for no,q in enumerate(routes):
            i=q['i'];p=LineString([q['a'],q['b']])
            hs=idx[i].overlap(p)
            if hs:attachments.extend(((i,j),q['net'],'trace#'+str(no),q['a'])for j in hs)
            elif not holes_idx.overlap(p):bad_tracks.append(q)
    bynet=defaultdict(set);bygroup=defaultdict(set);points=Counter();endpoints=defaultdict(list)
    for key,net,label,p in attachments:
        group=groups.find(key);bynet[net].add(group);bygroup[group].add(net)
        if not label.startswith('trace#'):
            points[net]+=1;endpoints[net].append((label,p))
    opens={name:sorted(q) for name,q in bynet.items() if len(q)>1}
    shorts={str(name):sorted(q)for name,q in bygroup.items() if len(q)>1}
    no_net=[];copper_nets={}
    for i,x in enumerate(idx):
        for j,g in enumerate(x.geom):
            rr=groups.find((i,j));nets=bygroup.get(rr,[])
            if nets:copper_nets[(i,j)]='+'.join(sorted(nets))
            elif g.area>0.0005:no_net.append([i+1,round(g.area,5),fstr(g.centroid)])
    results={'etch_inset_mm':erosion,'input_nets':len({p['net']for p in pads if p['net']}.union(d.net for d in dr if d.net)),
        'physical_nets':len(bygroup),'assigned_nets':len(bynet),'groups_per_layer':[len(a.geom) for a in idx],
        'captured_pin_via_endpoints':sum(points.values()),'unconnected_names':sum(v.startswith('unconnected-')for v in bynet),
        'shorts':shorts,'opens':opens,'broken_barrels':open_holes,'missing_pads':bad_pads,'missing_traces':bad_tracks,'unassigned_copper_mm2_over_0.0005':no_net}
    h['connectivity' if not erosion else 'stress_'+str(erosion)]=results
    say('physical',str(results)[:1100])
    if not erosion and write_network:
        with (BASE/'network.csv').open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f)
            writer.writerow(['net','distinct_copper_groups','pad_and_via_count','names'])
            for n in sorted(points):writer.writerow([n,len(bynet[n]),points[n],' '.join(x for x,p in endpoints[n])])
    return idx,copper_nets
def closest(shapes,targets=None,labels=None,targetlabels=None,tolerance=1.0,different=False):
    # Each element in 'shapes' is a small feature; optionally select one
    # from a second collection without considering overlapping same owner.
    if targets is None:
        targets=shapes;self_compare=True;targetlabels=labels
    else:self_compare=False
    idx=STRtree(targets);cut=tolerance;best=None
    for i,g in enumerate(shapes):
        for j in idx.query(g,predicate='dwithin',distance=cut):
            if self_compare and i>=j:continue
            if different and labels[i]==targetlabels[j]:continue
            d=g.distance(targets[j])
            if d<=cut:
                cut=d;best=(i,int(j))
    if best is None:return {'mm_min_exceeds':tolerance}
    i,j=best
    return {**dist(shapes[i],targets[j]),'id1':labels[i] if labels else i,'id2':targetlabels[j] if targetlabels else j}
def lines_of(polys,step=36):
    data=[];idx=[]
    for i,p in enumerate(polys):
        for line in s.get_rings(p):
            xy=s.get_coordinates(line)
            for start in range(0,len(xy)-1,step):
                data.append(LineString(xy[start:start+step+1]));idx.append(i)
    return data,idx
def bynets(idx,nets,i,shapes):
    return [nets.get((i,j),'mark') for j in range(len(idx[i].geom))]
def measure(h,draw,dr,pads,routes,vias,panel,unit,cu,indices,nets):
    minima=h['geometry']={}
    vp=[d for d in dr if d.role=='via'];hp=[d for d in dr if d.role!='via']
    np=[d for d in dr if d.role=='npth'];cp=[d for d in dr if d.role in ('pin','slot')]
    plating=[d for d in dr if d.role!='npth']
    vshapes=[d.shape for d in vp];vnames=[d.name+' '+d.net for d in vp]
    hshapes=[d.shape for d in hp];hnames=[d.name for d in hp]
    minima['via_to_via']=closest(vshapes,labels=vnames)
    minima['via_to_other_hole']=closest(vshapes,hshapes,vnames,hnames)
    minima['other_to_other_hole']=closest(hshapes,labels=hnames)
    for i,k in enumerate(CU):
        info=minima[k]={}
        ps=parts(cu[i]);pi=Index(ps)
        # Stable mapping from the uncut islands to the plated graph
        owners=[]
        for j,g in enumerate(ps):
            keys=indices[i].overlap(g);assert len(keys)==1
            owners.append(nets.get((i,keys[0]),'mark'))
        cl,ci=lines_of(ps)
        ci_idx=STRtree(cl)
        info['min_clearance']=closest(cl,labels=ci,tolerance=.200,different=True)
        for name in ('id1','id2'):
            info['min_clearance'][name]=owners[info['min_clearance'][name]]
        # Confirm minimum different-net number too. If the prior minimum is
        # already across two nets, a second computation is unnecessary.
        if info['min_clearance']['id1']!=info['min_clearance']['id2']:
            info['min_distinct_net']=info['min_clearance']
        else:
            info['min_distinct_net']=closest(cl,labels=[owners[n] for n in ci],tolerance=.25,different=True)
        tracks=[q for q in routes if q['i']==i]
        info['track_min']=min(tracks,key=lambda q:q['w']) if tracks else None
        info['npth_to_copper']=closest([d.shape for d in np],cl,[d.name for d in np],[owners[j]for j in ci],.500)
        info['edge_panel']=closest([panel.boundary],cl,['panel'],[owners[j]for j in ci],.700)
        info['edge_after_cut']=closest([unit.boundary],cl,['unit'],[owners[j]for j in ci],.700)
        for dd,kind in ((vp,'via'),(cp,'component')):
            slot=[];gap=[];related=[]
            for d in dd:
                j=unique(pi.cover(d.p))
                assert owners[j]==d.net and ps[j].covers(d.shape),(d.name,d.net,i)
                related.append(j)
                # Scalar arclength nearest value before subtracting the drill.
                near=ci_idx.query(d.shape,predicate='dwithin',distance=.360)
                for m in near:
                    if ci[m]==j:
                        slot.append((d.shape.distance(cl[m]),int(m),d))
                    else:
                        if ci[m]!=j:gap.append((d.shape.distance(cl[m]),int(m),d))
            if slot:
                a,ix,d=min(slot,key=lambda q:q[0])
                info[kind+'_ring']={**dist(d.shape,cl[ix]),'hole':d.name,'net':d.net,'center':d.p}
            if gap:
                a,ix,d=min(gap,key=lambda q:q[0])
                info[kind+'_to_other_copper']={**dist(d.shape,cl[ix]),'hole':d.name,'net':d.net,'net2':owners[ci[ix]],'center':d.p}
            else:info[kind+'_to_other_copper']={'mm_min_exceeds':.36}
        if MASK[i]:
            pads_d=[obj.g for obj in draw[k] if obj.apt in ('ComponentPad','SMDPad')]
            pm=[obj.g for obj in draw[MASK[i]]];md=expose(draw[MASK[i]]);ms=parts(md)
            pt=parts(expose(draw[PASTE[i]]));silk=expose(draw[SILK[i]])
            info['pad_count']=len(pads_d)
            info['mask_apertures']=len(ms);info['paste_apertures']=len(pt)
            info['via_drill_to_mask']=closest(vshapes,ms,vnames,tolerance=.400)
            info['via_annulus_to_mask']=closest([d.g for d in draw[k]if d.apt=='ViaPad'],ms,tolerance=.40)
            info['via_drill_to_smd']=closest(vshapes,pads_d,vnames,tolerance=.400)
            info['via_drill_to_paste']=closest(vshapes,pt,vnames,tolerance=.400)
            info['pad_to_pad']=closest(pads_d,tolerance=.350)
            info['mask_to_mask']=closest(ms,tolerance=.350)
            info['paste_to_paste']=closest(pt,tolerance=.350)
            info['silk_to_mask']=dist(silk,md)
            info['paste_area_min_ratio_at_0p10mm']=min(10*p.area/p.length for p in pt)
            info['paste_area_min_ratio_at_0p08mm']=min(12.5*p.area/p.length for p in pt)
            info['paste_outside_copper_area']=sum(g.difference(cu[i]).area for g in pt if not cu[i].covers(g))
            info['paste_outside_mask_area']=sum(g.difference(md).area for g in pt if not md.covers(g))
            info['paste_intersects_holes']=sum(any(g.intersects(d.shape) for d in dr)for g in pt)
            info['mask_gap_other_copper']=closest(pads_d,cl,[unique(pi.cover(g.centroid))for g in pads_d],ci,tolerance=.250,different=True)
            info['mask_gap_other_copper']['id1']=owners[info['mask_gap_other_copper']['id1']]
            info['mask_gap_other_copper']['id2']=owners[info['mask_gap_other_copper']['id2']]
            info['pads_not_1to1_mask']=[fstr(g.centroid) for g in pads_d if g.difference(md).area>1e-8]
            info['apertures_crossing_two_copper_areas']=[fstr(g.centroid) for g in ms if len(pi.overlap(g))>1]
            info['silk_min_stroke']=min(obj.d for obj in draw[SILK[i]] if obj.dark and obj.kind=='line')
            info['nonplated_without_mask']=sum(1 for d in np if d.name!='frame' and not md.covers(Point(d.p)))
            info['paste_on_non_smd']=sum(1 for g in pt if not any(x.contains(g.centroid) for x in pads_d))
        say(k,'geometry complete',str({x:q.get('mm') for x,q in info.items()if type(q)==dict})[:440])
        save('result.json',h)

