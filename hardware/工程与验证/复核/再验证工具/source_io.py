"""Inputs for LittlePaw independent panel audit, no network access.

Assumes panel centered at native CAD (100,100) and 80x80 mm. Standalone
board uses the same datum. G04 X2 comments, KiCad v10 geometry.
"""
import argparse, os, traceback, math
from shapely import affinity
import cam_geometry as core
from cam_geometry import *

TITLE='LittlePaw independent geometry and assembly audit'
if not __debug__:
    raise RuntimeError("Runtime assertions must be enabled")
EPS=.000005
FUNC=['Copper,L1,Top','Copper,L2,Inr','Copper,L3,Inr','Copper,L4,Bot',
      'Soldermask,Top','Soldermask,Bot','Paste,Top','Paste,Bot','Legend,Top','Legend,Bot',
      'Plated,1,4,PTH','NonPlated,1,4,NPTH','Profile,NP']
LABELS=CU+[MASK[0],MASK[3],PASTE[0],PASTE[3],SILK[0],SILK[3],'PTH.drl','NPTH.drl','Edge_Cuts.gm1']
CODES=dict(zip(FUNC,LABELS))
def issue(h,what,detail=True,warning=False):
    h['notes' if warning else 'failures'].append({'check':what,'data':detail})

def read_cam(h,path):
    if path.is_dir():
        data={x.name:x.read_bytes()for x in sorted(path.iterdir()) if x.is_file() and x.suffix.lower() in {Path(k).suffix for k in LABELS}.union({'.gbr'})}
    else:
        with ZipFile(path) as z:
            assert not z.testzip(),'CRC'
            assert len(z.namelist())==len(set(z.namelist())),'ZIP duplicates'
            data={x.filename:z.read(x)for x in z.infolist()if not x.is_dir()}
    h['gerber_members']={}
    gg={}
    for file,b in data.items():
        text=b.decode('utf-8-sig')
        function=unique(re.findall(r'TF\.FileFunction,([^*\r\n]+)',text))
        key=CODES[function]
        assert key not in gg and Path(file).suffix.lower() in (Path(key).suffix,'.gbr'),(key,file)
        gg[key]=text
        h['gerber_members'][file]={'function':function,'sha256':sha(b),'size':len(b)}
        if key in MASK:assert 'TF.FilePolarity,Negative' in text
        if key in PASTE or key in SILK:assert 'TF.FilePolarity,Positive' in text
    assert set(gg)==set(LABELS),sorted(set(gg)^set(LABELS))
    draw={k:gerber(gg[k])for k in LABELS[:-3]}
    assert all(o.dark for key in [PASTE[0],PASTE[3],MASK[0],MASK[3]]for o in draw[key])
    drill=holes(gg['PTH.drl'],True)+holes(gg['NPTH.drl'],False)
    assert all(d.dia>=.199999 and d.dia<8 for d in drill)
    return gg,draw,drill,profile(gg['Edge_Cuts.gm1'])

def extract(key,txt,depth):
    ind='\t'*depth
    return re.findall(r'\n'+ind+r'\('+key+r'\b.*?\n'+ind+r'\)',txt,re.S)
def token(key,txt,default=None):
    m=re.search(r'\('+key+r' ((?:"[^"]*"|[^)"])*)\)',txt)
    return m[1].strip('"')if m else default
def num(key,txt):
    return tuple(map(float,token(key,txt).split()))
def local(p,x,y,a):
    u,v=p;return kcoord(x+u*cos(a)+v*sin(a),y+v*cos(a)-u*sin(a))
def angle(p,q,side):
    return math.degrees(atan2(q[1]-p[1],(q[0]-p[0])*(-1 if side=='Bottom'else 1)))%360
def angle_err(a,b):return abs((a-b+180)%360-180)

def read_kicad(h,path):
    cadpads,routes,vias=cad(path)
    src=path.read_text(encoding='utf-8-sig')
    layers=unique(extract('layers',src,1))
    assert tuple(re.findall(r'\(\d+ "([^"]+\.Cu)"',layers))==names
    assert float(token('thickness',unique(extract('general',src,1))))==1.2
    for name,actual in [('via',len(vias)),('segment',len(routes)),('pad',len(cadpads))]:
        assert actual==len(re.findall(r'\n\t+\('+name+r'\b',src)),name
    assert not re.search(r'\n\t\(via (?:micro|blind|buried)|\((?:filling|capping) yes\)',src)
    units=[(kcoord(*num('start',q)),kcoord(*num('end',q)))for q in extract('gr_line',src,1)if token('layer',q)=='Edge.Cuts']
    g=s.line_merge(s.MultiLineString(units))
    assert g.geom_type=='LineString' and g.is_ring and g.is_simple
    board=Polygon(g)
    chips={}
    for fp in extract('footprint',src,1):
        props=dict(re.findall(r'\(property "([^"]+)" "([^"]*)"',fp))
        ref=props['Reference'];assert ref not in chips,ref
        x,y,*r=num('at',fp);attr=token('attr',fp,'').split()
        face=token('layer',fp);assert face in ('F.Cu','B.Cu')
        chips[ref]=dict(ref=ref,center=kcoord(x,y),a=r[0]if r else 0,face=face,
            side='Top'if face=='F.Cu'else'Bottom',attr=attr,props=props,
            fp=re.search(r'\(footprint "([^"]+)"',fp)[1],pads=[])
    for p in cadpads:
        chip=chips[p['ref']];chip['pads'].append(p)
        if p['kind']=='smd':assert chip['face']==names[p['i']],p
        if p['kind']!='np_thru_hole':assert p['net'],p
    for c in chips.values():
        c['active']='dnp'not in c['attr'] and 'exclude_from_bom'not in c['attr'] and any(p['kind']=='smd'for p in c['pads'])
    assert len(chips)==len(re.findall(r'\n\t\(footprint ',src))
    zones=[]
    for z in extract('zone',src,1):
        net=token('net',z)
        for pol in extract('filled_polygon',z,2):
            i=names.index(token('layer',pol))
            pts=[kcoord(float(x),float(y))for x,y in re.findall(r'\(xy ([\d.-]+) ([\d.-]+)\)',pol)]
            shape=Polygon(pts)
            if not shape.is_valid:shape=s.union_all(parts(s.make_valid(shape)))
            assert shape.is_valid and not shape.is_empty and net
            zones.append((i,net,shape))
    h['board']={'revision':token('rev',src),'kicad':token('generator_version',src),'layers':names,'thickness_mm':1.2,
        'outline_segments':len(units),'bounds':board.bounds,'area':board.area,'footprints':len(chips),'filled_polygons':len(zones),
        'active_smd':sum(c['active']for c in chips.values()),'DNP':sorted(c['ref']for c in chips.values() if 'dnp'in c['attr'])}
    assert len(zones)==len(re.findall(r'\n\t+\(filled_polygon\b',src)) and zones
    return cadpads,routes,vias,board,chips,zones

def expected_pad(p):
    x,y=p['p'];w,t=p['wh']
    if p['shape']=='rect':g=box(x-w/2,y-t/2,x+w/2,y+t/2)
    elif p['shape']=='circle':
        assert abs(w-t)<EPS
        return circle((x,y),w)
    elif p['shape']=='oval':
        dx=max(0,(w-t)/2);dy=max(0,(t-w)/2);g=capsule((x-dx,y-dy),(x+dx,y+dy),min(w,t))
    else:raise ValueError(p)
    return affinity.rotate(g,p['angle'],origin=(x,y))

def parse_dxf(path):
    txt=path.read_text(encoding='utf8').split('ENTITIES\n')[1].split('ENDSEC')[0]
    ents=re.split(r'(?m)^\s*0\s*\n(?=LWPOLYLINE|CIRCLE)',txt)
    polys=[];circles=[]
    for q in ents:
        if not q.strip():continue
        fields=q.strip().splitlines()
        kind=fields.pop(0)
        props=defaultdict(list)
        for key,val in zip(fields[::2],fields[1::2]):
            props[int(key)].append(val.strip())
        if kind=='LWPOLYLINE':
            assert props[70]==['1'] and len(props[10])==len(props[20])==int(props[90][0]) and 42 not in props
            p=Polygon([(float(x),float(y)) for x,y in zip(props[10],props[20])]);assert p.is_valid
            polys.append(p)
        else:
            assert kind=='CIRCLE'
            circles.append(tuple(float(props[h][0])for h in [10,20,40]))
    polys=sorted(polys,key=lambda q:-q.area)
    return polys[0].difference(s.union_all(polys[1:])),sorted(circles)
