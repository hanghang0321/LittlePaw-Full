"""IPC-D-356A record coverage, pad coordinates and drill positions vs released CAM and land map.
Coordinates in 0.0001 inches, relative to KiCad aux (-30,+30 in local Y-down).
This is an optional fabrication test reference, NOT an SMT file.
"""
from pathlib import Path
import sys,json,collections,math
import shapely as sh
from shapely import STRtree
from shapely.geometry import Point
from check_cam import read
def inspect(file,land,nets,cam):
 a=file.read_text(encoding='ascii').splitlines()
 assert a[-1].strip()=='999' and 'UNITS CUST 0' in a[2]
 nc={k[8:13]:k[14:].strip() for k in a if k.startswith('P  NNAME')}
 dr=read(cam,'*-PTH.drl')+read(cam,'*-NPTH.drl');bore=STRtree(dr)
 idx=STRtree([Point(p['x'],p['y'])for p in land])
 cu={};hits=set();ds=set();result=collections.Counter();sp=[];tol=[];names=set()
 for l in a:
  if not l.startswith('3'):continue
  n=l[3:20].strip();ref=l[20:26].strip();pin=l[27:31].strip()
  pt=Point(int(l[42:49])*.00254-30,30-int(l[50:57])*.00254);layer=int(l[39:41])
  if n in nc:assert nc[n].startswith('unconnected-');n=''
  if n=='N/C':n=''
  if n:
   n,=[k for k in nets if k.upper()==n]
   names.add(n)
   if n not in cu:
    cu[n]=[(j,p)for j,p in nets[n]]
   u=sorted({t for t,w in cu[n]if w.covers(pt)})
   if layer==0:assert u==[0,1,2,3],(l,u)
   else:assert layer-1 in u,(l,u)
  if l[:3]!='327':
   j,=bore.query(pt,predicate='intersects')
   assert j not in ds;ds.add(j)
   e=pt.distance(dr[j].centroid);tol.append(e);assert e<.0026,(l,e)
  if ref=='VIA':
   assert l[:3]=='317'and l[32:41]=='D0079PA00'and l[72:74]=='S3',l
   result['via']+=1;continue
  i=idx.nearest(pt);q=land[i]
  assert i not in hits and q['ref']==ref and q['net']==n,(l,q);hits.add(i)
  if l[:3]=='327':
   assert layer=={'F':1,'B':4}[q['side']] and (not q['drill'])
  else:assert bool(q['drill'])and ((q['shape']=='npth')==(l[:3]=='367'))
  if q['pin']!=pin:
   assert (q['pin'][:4]==pin or q['shape']=='npth'),(q,l)
   sp.append([q['name'],pin])
  p=idx.geometries[i];dist=p.distance(pt);tol.append(dist)
  assert dist<.00181,(q,l,dist)
  result[{'327':'SMD','317':'other_plated','367':'NPTH'}[l[:3]]]+=1
 assert len(hits)==853 and len(ds)==436 and len(names)==183 and sum(result.values())==1248
 return {'records':dict(result),'named_nets':len(names),'drilled_centres':len(ds),'max_deviation_mm':round(max(tol),7),'missing':0,'shortened_or_NPTH_pin_names':sp,'ipc_units_mm':.00254,'ipc_origin_CPL_mm':[-1.18550,-1.68667],'ipc_origin_Gerber_mm':[70,-130]}
