"""Static two-dimensional triangular FEM model for uniform flat sections only.

Coordinate units mm. Perfect conductors and no loss. Not a controlled impedance
certificate. Uses eps0*integral |grad(V)|^2 for unit voltage. Odd-mode pair uses
the antisymmetric half-plane. Single-ended line uses even symmetry (multiply C
by two). Unrelated nearby metal, bends, pads, vias, branch and radiation ignored.
"""
from pathlib import Path
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from math import ceil,sqrt
import json,csv,time
C=299792458.;EPS0=8.8541878128e-12

def axis(marks,delta,limit):
    pts=[0.]
    for stop in sorted(set(x for x in marks if x>0)):
        n=ceil((stop-pts[-1])/delta)
        pts.extend(np.linspace(pts[-1],stop,n+1)[1:])
    ds=delta
    while pts[-1]<limit:
        pts.append(min(pts[-1]+ds,limit));ds*=1.18
    return np.array(pts)
def mesh(w=.17,gap=0.,coplane=.18,height=.0994,copper=.04064,edge=.01778,
         substrate=4.1,mask=3.8,mflat=.03048,mtop=.01524,delta=.005,limit=2.6):
    left=gap/2
    right=left+w if gap else w/2
    ground=right+coplane if coplane else 1e6
    mside=min(mtop,.01524)
    top=height+copper
    sides=[left,right]
    xmarks=[right,right+mside]
    if gap:xmarks.extend([left-mside,left])
    if coplane:xmarks.extend([ground-mside,ground])
    else:xmarks.append(right+.12)
    x0=axis(xmarks,delta,limit)
    y0=axis([height,top,height+mflat,top+mtop,top+mtop+.04],delta,limit)
    xx,yy=np.meshgrid(x0,y0)
    # Align triangular cells to the trapezoid edges.
    taper=np.zeros_like(x0)
    if edge>0:
        knots=[(0,0.)]
        if gap:knots.extend([(left-mside,.5),(left,.5)])
        knots.extend([(right,-.5),(right+mside,-.5)])
        if coplane:knots.extend([(ground-mside,.5),(ground,.5)])
        knots.append((limit,0.))
        taper=np.interp(x0,*zip(*knots))
    physical_x=xx+taper[None,:]*edge*np.clip((yy-height)/max(copper,1e-10),0,1)
    x,y=physical_x.ravel(),yy.ravel();xref=xx.ravel()
    n=len(x);ids=np.arange(n).reshape(xx.shape)
    sw=ids[:-1,:-1].ravel();se=ids[:-1,1:].ravel()
    nw=ids[1:,:-1].ravel();ne=ids[1:,1:].ravel()
    triangles=np.column_stack((np.r_[sw,sw],np.r_[se,ne],np.r_[ne,nw]))
    xt=x[triangles];yt=y[triangles]
    cx=xref[triangles].mean(axis=1);cy=yt.mean(axis=1)
    twice=(xt[:,1]-xt[:,0])*(yt[:,2]-yt[:,0])-(xt[:,2]-xt[:,0])*(yt[:,1]-yt[:,0])
    assert np.min(twice)>0
    ux=np.roll(yt,-1,axis=1)-np.roll(yt,-2,axis=1)
    uy=np.roll(xt,-2,axis=1)-np.roll(xt,-1,axis=1)
    kel=(ux[:,:,None]*ux[:,None,:]+uy[:,:,None]*uy[:,None,:])/(2*twice[:,None,None])
    e=np.ones_like(cx)
    if mask:
        coat=(cy<height+mflat)|((cy<top+mtop)&(((cx>=left-mside)&(cx<=right+mside))|(cx>=ground-mside)))
        e[coat]=mask
    e[cy<height]=substrate
    conductor=(y>=height-1.e-10)&(y<=top+1.e-10)
    active=conductor&(xref>=left-1.e-10)&(xref<=right+1.e-10)
    zero=(y==0)|(y>=limit)|(xref>=limit)|(conductor&(xref>=ground-1.e-10))
    if gap:zero|=(xref==0)
    assert not np.any(active&zero) and np.any(active)
    free=np.flatnonzero(~(zero|active));a=np.flatnonzero(active)
    ii=triangles.repeat(3,axis=1).ravel();jj=np.tile(triangles,(1,3)).ravel()
    def capacitance(epsr):
        A=coo_matrix(((epsr[:,None,None]*kel).ravel(),(ii,jj)),shape=(n,n)).tocsr()
        v=active.astype(float);v[free]=spsolve(A[free,:][:,free],-(A@v)[free])
        q=(A@v)[a].sum()
        return EPS0*q*(1 if gap else 2)
    a0=capacitance(np.ones_like(e))
    ce=capacitance(e)
    return dict(w_mm=w,gap_mm=gap,side_clearance_mm=coplane,height_mm=height,er=substrate,copper_mm=copper,
        taper_mm=edge,mask_er=mask,mesh_mm=delta,nodes=n,c_air_pF_m=round(a0*1e12,5),c_pF_m=round(ce*1e12,5),
        eps_eff=round(ce/a0,5),Z_ohm=round((2 if gap else 1)/(C*sqrt(a0*ce)),3),
        delay_ps_mm=round(sqrt(ce/a0)/C*1e9,4))
def sweep():
    for h,dk in [(.0889,4.1),(.0994,4.1),(.11,4.1),(.2104,4.4)]:
        for w,g in [(.17,0),(.15,.15)]:
            for side in [0.,.18]:
                yield mesh(w,g,side,h,substrate=dk)
    for w,g in [(.17,0),(.15,.15)]:
        for h in [.0889,.0994]:
            yield mesh(w,g,.18,h,delta=.0025)
            yield mesh(w,g,.18,h,copper=.035)
    yield mesh(.15,.25,.18,.0994)
if __name__=='__main__':
    st=time.monotonic()
    with Path(__file__).with_name('Impedance.csv').open('w',encoding='utf-8-sig',newline='')as f:
        for i,v in enumerate(sweep()):
            if not i:
                writer=csv.DictWriter(f,fieldnames=list(v));writer.writeheader()
            writer.writerow(v);f.flush()
            print(i,v['height_mm'],v['gap_mm'],v['side_clearance_mm'],v['Z_ohm'],v['delay_ps_mm'],round(time.monotonic()-st,1))
