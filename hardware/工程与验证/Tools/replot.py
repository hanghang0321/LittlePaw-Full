"""A2.5. Re-run KiCad from copies in a new folder, recheck all Gerber, drill, IPC and netlist exports.
Python 3.12 and KiCad CLI 10.0.9. Does not change the source package or access hardware."""
import sys,os,hashlib,zipfile,subprocess,shutil,re,json,csv
from pathlib import Path as P
from xml.etree import ElementTree as ET
if not __debug__:raise RuntimeError('Remove Python -O')
def j(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def primitives(data):
 return [s for s in data.decode('ascii').splitlines() if s.strip()and not s.startswith(('G04',';'))]
def netmap(path):
 t=ET.parse(path)
 nets={k.get('name'):sorted((v.get('ref'),v.get('pin'),v.get('pinfunction'),v.get('pintype'))for v in k.findall('node'))for k in t.findall('nets/net')}
 comps={c.get('ref'):[c.findtext('value'),c.findtext('footprint'),{f.get('name'):f.text for f in c.findall('fields/field')}]for c in t.findall('components/comp')}
 return nets,comps
def parsed_erc(r):
 return sorted((x.get('severity'),x['type'],tuple(t['uuid']for t in x['items']))for q in r['sheets']for x in q['violations'])
def main(pcb,out,cli):
 pcb=pcb.resolve();out=out.resolve()
 if out.is_relative_to(pcb):raise RuntimeError('Choose output directory outside PCB')
 out.mkdir(exist_ok=False,parents=True)
 src=pcb/'KiCad';cad=out/'KiCad';qa=pcb/'QA';b='LittlePaw.kicad_pcb';sc='LittlePaw.kicad_sch'
 shutil.copytree(src,cad,ignore=shutil.ignore_patterns('*.kicad_prl','*backups*','*.lck'))
 env=os.environ.copy()
 for k in ('PYTHONHOME','PYTHONPATH'):env.pop(k,None)
 def call(*args):
  proc=subprocess.run([cli,*args],cwd=cad,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
  if proc.returncode:print(proc.stdout.decode('utf8','replace')[-900:])
  proc.check_returncode()
  return proc.stdout.decode('utf8','replace').strip()
 h=sha(cad/b)
 assert h==sha(src/b)=='2fc477b91cf653ec73369e06a2c84a9e834b94d612ff8f34ce603f394c2525c0'
 board=(src/b).read_text('utf8')
 names=set(re.findall(r'\(model "\$\{KIPRJMOD\}/3D/(.*?)"',board))
 assert len(names)==70 and {n:sha(src/'3D'/n)for n in names}==j(qa/'Models.json')
 rr={'kicad':call('version'),'board_sha256':h,'models_checked':len(names),'reports':{}}
 print('KiCad',rr['kicad'],'native hash and models confirmed',flush=True)
 for title,opts in [('as_supplied',[]),('new_fill',['--refill-zones','--save-board']),('reopened',[])]:
  dest='../'+title+'.json';call('pcb','drc',*opts,'--schematic-parity','--all-track-errors','--severity-all','--format','json','-o',dest,b)
  r=j(out/(title+'.json'))
  keep={k:len(r[k])for k in ('ignored_checks','unconnected_items','violations','schematic_parity')}
  print(title,keep,flush=True);assert not any(keep.values()),keep
  rr['reports'][title]=keep
 call('sch','erc','--format','json','--severity-all','-o','../erc.json',sc)
 er=parsed_erc(j(out/'erc.json'))
 assert not er and not parsed_erc(j(qa/'erc.json')),er
 rr['erc']={'errors':0,'warnings':len(er),'same_items':True,'ignored_by_kicad':[a['key']for a in j(out/'erc.json')['ignored_checks']]}
 call('sch','export','netlist','--format','kicadxml','-o','../nets.xml',sc)
 x=netmap(out/'nets.xml');y=netmap(qa/'nets.xml');assert x==y,[(s,len(a),len(z))for a,z,s in zip(x,y,['nets','components'])]
 expected={'EXTEND_IO8': ('U15', '11'), 'EXTEND_IO13': ('U15', '17'), 'EXTEND_IO14': ('U15', '18'), 'EXTEND_IO15': ('U15', '19'), 'EXTEND_IO16': ('U15', '20'), 'DOUT': ('U10', '1'), 'SD_D1': ('R71', '2'), 'SD_D2': ('R64', '2')}
 for n,(r,idx)in expected.items():
  got=x[0][n]
  assert len(got)==1 and got[0][:2]==(r,idx) and got[0][-1]=='passive+no_connect',(n,got)
 rr['explicit_nc']=list(expected)
 rr['netlist']={'named_and_floating_nets':len(x[0]),'components':len(x[1]),'matches_references':True}
 print('ERC and netlist',rr['netlist'],flush=True)
 call('pcb','export','ipcd356','-o','../LittlePaw-D356.net',b)
 io=[(k/'LittlePaw-D356.net').read_bytes().splitlines() for k in (qa,out)]
 assert io[0]==io[1],'IPC-D356A differs'
 rr['IPC_D356A']='identical'
 call('pcb','export','gerbers','--layers','F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts,F.Paste,B.Paste','--precision','6','--no-x2','--no-netlist','--disable-aperture-macros','--subtract-soldermask','-o','../sim/',b)
 call('pcb','export','drill','--excellon-separate-th','--excellon-zeros-format','decimal','--excellon-oval-format','alternate','--excellon-units','mm','--drill-origin','absolute','-o','../sim/',b)
 with zipfile.ZipFile(pcb/'Fabrication/LittlePaw-4L-JLCPCB.zip')as z:unit={a:z.read(a)for a in z.namelist()}
 unit.update({p.name:p.read_bytes()for p in (pcb/'Assembly/Stencil').glob('*.g?p')})
 assert len(unit)==13 and set(unit)=={p.name for p in (out/'sim').glob('*')if p.suffix!='.gbrjob'}
 rr['primitive_comparisons']={}
 for name,data in sorted(unit.items()):
  ref=primitives(data);new=primitives((out/'sim'/name).read_bytes())
  record={'same_instructions':ref==new,'reference_lines':len(ref),'new_lines':len(new)}
  if ref!=new:
   # KiCad can reorder D-codes, zones or add a collinear point on a refill.
   # Never accept differences in non-copper layers, drill order or IPC-D356A.
   assert P(name).suffix in ('.gbl','.gtl','.g1','.g2'),name
   import check_cam
   refdir=out/'reference';refdir.mkdir(exist_ok=True)
   (refdir/name).write_bytes(data)
   u=check_cam.assemble(refdir,name);v=check_cam.assemble(out/'sim',name)
   assert u.is_valid and v.is_valid
   area=u.symmetric_difference(v).area
   within=u.buffer(.001).covers(v) and v.buffer(.001).covers(u)
   assert area<.00001 and within,(name,area,within)
   record.update(xor_area_mm2=area,mutual_coverage_within_1um=within)
   print('re-exposed',name,'xor mm2',area,flush=True)
  rr['primitive_comparisons'][name]=record
 print('13 exports compared by instructions or final copper geometry',flush=True)
 assert sha(src/b)==h
 rr['pcb_source_unmodified']=True
 rr['panel_instruction']='Use retake.py to compare the 80 mm production frame to the reverified single unit.'
 (out/'Replot.json').write_text(json.dumps(rr,indent=2),encoding='utf8')
if __name__=='__main__':
 if len(sys.argv) not in (2,3):raise SystemExit('replot.py NEW_OUTPUT_FOLDER [FULL_KICAD_CLI_PATH]')
 main(P(__file__).resolve().parent.parent/'PCB',P(sys.argv[1]),sys.argv[2]if len(sys.argv)==3 else 'kicad-cli')

