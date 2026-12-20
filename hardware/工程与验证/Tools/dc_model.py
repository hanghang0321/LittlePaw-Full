"""2-D linear DC sheet-resistance estimate from regenerated copper, at nominal 20 C.
Per path, apply 1 A at the source and draw at one load. Components excluded. Via barrels are
series edges between 4 layer meshes. A single electrical node represents each plated bore.
"""
import json,sys,math
from pathlib import Path
import numpy as np,scipy.sparse as sp, scipy.sparse.linalg as sla, triangle as tri, shapely as sh
from shapely.geometry import Point,Polygon
from shapely.ops import unary_union
pd=json.loads((Path(__file__).resolve().parent.parent/'PCB/QA/LandMap.json').read_text(encoding='utf8'))
rho=1.724e-5 # ohm.mm, nominal Cu at 20 deg
cuthick=[.035,.0175,.0175,.035]
stack=[.126,.895,.126]
plating=.020
jobs={'3V3':['L1-2','U4-20','U4-46','U4-55','L4-1','U8-6','U8-22','U17-2','U18-2','U16-9','U15-24','P1-2','TF1-4','U9-4','U10-4','U11-4','U12-4','U13-4','U14-4','U19-4','J6-1','C16-1','R54-3'],
      'VCC':['D1-1','U2-3','U7-6','Q1-2'],'USB_5V':['J2-A9/B4','D1-2','U1-1','P1-1','J2-A4/B9'],'BAT':['J1-2','Q2-2','U1-10'],'BAT_OUT':['Q2-3','Q1-3'],
      'AGND':['R32-1','U7-7','U6-21','U8-33','MIC1-2','MIC2-2'],'GND':['J2-A12/B1','U4-57','U1-11','U2-2','P1-3','R32-2','J1-1'],'VDD3V3':['L4-2','U4-2','U4-3'],'VDD_SPI':['U4-29','U3-8','C9-2','C114-2']}
def calc(parts,hole,terms,scale=.13,injections=None):
 sites=[next(p for p in pd if p['name']==r)for r in terms]
 ns=len(sites);holes=[g.centroid for g in hole]
 anchor=[(h,i) for i in range(4)for h in holes]+[(Point(p['x'],p['y']),0 if p['side']=='F' else 3)for p in sites]
 pos=[None]*len(anchor);nodeL=[];coords=[];cells=[];lo=0
 for l,pg in parts:
  # Start with constrained triangulation. Additional injection points are included in the triangulation.
  pg=pg.simplify(.003,preserve_topology=True)
  pts=[];segs=[];voids=[]
  for j,ring in enumerate([pg.exterior,*pg.interiors]):
   arr=list(ring.coords)[:-1]
   if j:voids.append(tuple(Polygon(arr).representative_point().coords[0]))
   k=len(pts);pts.extend(arr);segs.extend([(k+n,k+(n+1)%len(arr)) for n in range(len(arr))])
  index={(round(x,7),round(y,7)):i for i,(x,y)in enumerate(pts)}
  for i,(h,level) in enumerate(anchor):
   if level!=l or pos[i]!=None or not pg.covers(h):continue
   x,y=h.coords[0];key=round(x,7),round(y,7)
   if key not in index:index[key]=len(pts);pts.append((x,y))
   pos[i]=index[key]+lo
  data={'vertices':np.array(pts),'segments':np.asarray(segs,dtype='int32')}
  if voids:data['holes']=np.array(voids)
  res=tri.triangulate(data,f'pq23a{scale}Q')
  vs=res['vertices'];faces=res['triangles']+lo
  cells.append(faces);coords.extend(vs);nodeL.extend([l]*len(vs));lo+=len(vs)
 assert all(p is not None for p in pos),[i for i,p in enumerate(pos) if p is None]
 coords=np.array(coords);layer=np.array(nodeL);cells=np.vstack(cells)
 t=coords[cells];tx=t[:,:,0];ty=t[:,:,1]
 b=np.roll(ty,1,axis=1)-np.roll(ty,-1,axis=1)
 c=np.roll(tx,-1,axis=1)-np.roll(tx,1,axis=1)
 area=np.abs((tx*b).sum(axis=1))/2
 assert area.min()>1e-16
 thick=np.array(cuthick)[layer[cells[:,0]]]
 K=(b[:,:,None]*b[:,None,:]+c[:,:,None]*c[:,None,:])*(thick/rho/4/area)[:,None,None]
 rows=[np.repeat(cells,3,axis=1).flatten()];cols=[np.tile(cells,(1,3)).flatten()];vals=[K.flatten()]
 nv=len(holes)
 for i,h in enumerate(hole):
  for l,d in enumerate(stack):
   m=pos[i+l*nv];n=pos[i+(l+1)*nv];v=h.length*plating/rho/d
   rows.append([m,m,n,n]);cols.append([m,n,m,n]);vals.append([v,-v,-v,v])
 A=sp.coo_matrix((np.concatenate(vals),(np.concatenate(rows),np.concatenate(cols))),shape=(lo,lo)).tocsc()
 ref=pos[-ns];A[ref,ref]+=1.e4
 lu=sla.splu(A)
 # For simultaneous loads, signed injections at all terminals, in amperes.
 if injections is not None:
  out={}
  for name,currents in injections.items():
   assert abs(sum(currents.values()))<1e-10 and set(currents)<=set(terms)
   rhs=np.zeros(lo)
   for k,i in enumerate(terms):rhs[pos[-ns+k]]+=currents.get(i,0.0)
   v=lu.solve(rhs)
   assert np.max(np.abs(A@v-rhs))<1e-7
   assert np.dot(v,rhs)>0
   out[name]={t:float(v[pos[-ns+k]]-v[ref])for k,t in enumerate(terms)}
  return out,len(coords),len(cells)
 out={}
 for j,load in enumerate(terms[1:]):
  rhs=np.zeros(lo);rhs[ref]=1;rhs[pos[1-ns+j]]-=1
  V=lu.solve(rhs);res=V[ref]-V[pos[1-ns+j]]
  assert .000001<res<10
  val=V[cells];lost=np.einsum('ni,nij,nj->n',val,K,val)
  grid=np.floor(np.mean(t,axis=1)*2+60).astype(int)
  code=grid[:,0]+grid[:,1]*120+layer[cells[:,0]]*14400
  bins=np.bincount(code,lost)
  hot=np.argsort(-bins)[:4]
  out[load]=[round(float(res*1000),3),[(int(i//14400)+1,float(i%120)/2-30,float(i%14400//120)/2-30,round(float(bins[i]*1000),3)) for i in hot]]
 return out,len(coords),len(cells)

def solve(nets,holes,scale):
 result={}
 for n in jobs:
  assert all(any(item['name']==name and item['net']==n for item in pd)for name in jobs[n]),n
  r,np1,nt1=calc(nets[n],holes[n],jobs[n],scale)
  print(n,'mesh',np1,nt1,'mOhm',{k:z[0]for k,z in r.items()},flush=True)
  result[n]={'source':jobs[n][0],'nodes':np1,'elements':nt1,'paths_mOhm':r}
 return result
