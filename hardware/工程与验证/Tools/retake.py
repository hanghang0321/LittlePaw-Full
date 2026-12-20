"""Replay geometry and copper checks. Use a new output folder outside the delivered project."""
import json,sys,io,hashlib,zipfile,traceback,tempfile
from contextlib import redirect_stdout
from pathlib import Path as P
if not __debug__:raise RuntimeError('Do not use -O')
import check_cam,traceaudit,ipcprobe,local_rails,rail_check,dc_model,fab_limits,stencil,panel80
root=P(__file__).resolve().parent.parent
pcb=root/'PCB';qa=pcb/'QA';board=pcb/'KiCad/LittlePaw.kicad_pcb';unit=pcb/'Fabrication/LittlePaw-4L-JLCPCB.zip'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def main(out):
 out.mkdir(exist_ok=False,parents=True)
 def save(n,d):
  (out/(n+'.json')).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8')
  print(n,'ok',flush=True)
 assert panel80.hashfile(unit)==read(qa/'CAM.json')['final_zip_sha256']
 keep=[];land=read(qa/'LandMap.json')
 with tempfile.TemporaryDirectory()as tmp:
  a=P(tmp);panel80.readzip(unit,a)
  with (out/'cam.log').open('w',encoding='utf8')as f,redirect_stdout(f):
   r=check_cam.analyze(a,qa/'LandMap.json',pcb/'Assembly/Stencil',keep)
  assert not r['failed']
  assert all(read(qa/'CAM.json')[k]==v for k,v in r.items())
  save('ReplayCam',r)
  d=fab_limits.scan(a,board.read_text('utf8'),r,keep[0])
  assert not d['failed'];save('ReplayProcess',d)
  d=stencil.validate(pcb/'Assembly/Stencil',qa/'LandMap.json');assert not d['failed'];save('ReplayStencil',d)
  errors=[]
  def trial(n,do):
   try:save(n,do())
   except Exception:
    errors.append(n);traceback.print_exc()
  trial('IPC',lambda:ipcprobe.inspect(qa/'LittlePaw-D356.net',land,keep[0],a))
  trial('Routes',lambda:traceaudit.run(board,land,keep[0]))
  trial('Positions',lambda:local_rails.analyze(board,land,keep[0]))
  trial('Rail',lambda:rail_check.run(keep))
  for code,h in [('DC-coarse',.095),('DC-fine',.030)]:trial(code,lambda:dc_model.solve(*keep,h))
  trial('ReplayFrame',lambda:panel80.validate(pcb/'Panel80',metal=True))
  assert not errors,errors
if __name__=='__main__':main(P(sys.argv[1]).resolve())
