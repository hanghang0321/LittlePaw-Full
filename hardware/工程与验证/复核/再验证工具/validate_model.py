"""A2.5 uniform cross-section sensitivity, SI approximations only."""
from line_model import *
import math
def check():
    w,h,er=.17,.1,4.1
    u=w/h
    ee=(er+1)/2+(er-1)/(2*sqrt(1+12/u))
    z0=120*math.pi/(sqrt(ee)*(u+1.393+.667*math.log(u+1.444)))
    comp=mesh(w,0,0,h,copper=0,edge=0,mask=0,mflat=0,mtop=0,delta=.0025,limit=5.)
    print('bare uniform zero-thickness validation FEM, reference:',comp['Z_ohm'],round(z0,4),flush=True)
    assert abs(comp['Z_ohm']/z0-1)<.025
    return {'approximate_bare_Z':z0,'FEM_bare':comp}
def sweep_actual():
    for h,dk in [(.0889,4.1),(.0994,4.1),(.11,4.1),(.2104,4.4)]:
        for w,g in [(.16,0),(.15,.15)]:
            for side in [0,.12,.18]:
                yield mesh(w,g,side,h,substrate=dk)
    for w,g in [(.16,0),(.15,.15)]:
        for h in [.0889,.0994]:
            yield mesh(w,g,.18,h,delta=.0025)
            yield mesh(w,g,.18,h,copper=.035)
    for side in [.28,.37,.4]:
        yield mesh(.12,0,side,1.,substrate=4.35,limit=6.,delta=.008)
    yield mesh(.15,.25,.18,.0994)
if __name__=='__main__':
    ex=check()
    out=Path(__file__).resolve().parent
    with (out/'Impedance-A25.csv').open('w',encoding='utf-8-sig',newline='')as f:
        rows=[]
        for i,v in enumerate(sweep_actual()):
            if not i:
                writer=csv.DictWriter(f,fieldnames=list(v));writer.writeheader()
            writer.writerow(v);f.flush();rows.append(v)
        err=[]
        for x in rows:
            if x['mesh_mm']!=.0025:continue
            y=next(t for t in rows if all(t[k]==x[k] for k in ('w_mm','height_mm','side_clearance_mm','copper_mm'))and t['mesh_mm']==.005)
            err.append(abs(y['Z_ohm']-x['Z_ohm']))
    ex['max_mesh_difference']=max(err)
    (out/'check_model.json').write_text(json.dumps(ex,indent=2),encoding='utf8')
    print(len(rows),ex)
