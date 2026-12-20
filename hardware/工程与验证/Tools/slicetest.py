import json,re,subprocess,pathlib as pl,sys,shutil,hashlib
base=pl.Path(__file__).resolve().parent
sl=pl.Path(sys.argv[1]).resolve() if len(sys.argv)>1 else base/'pslice/PrusaSlicer-2.9.8/prusa-slicer-console.exe'
src=(base/'../Case').resolve()
dest=base/'slice-test'
dest.mkdir(exist_ok=True)
args=['--datadir',str(dest/'cache'),'--export-gcode','--no-binary-gcode','--threads','3','--center','105,105','--nozzle-diameter','0.4','--filament-diameter','1.75','--perimeter-generator','arachne','--layer-height','0.10','--first-layer-height','0.20','--perimeters','3','--top-solid-layers','6','--bottom-solid-layers','6','--fill-density','25%','--skirts','0','--output']
summary={}
obj=sorted(src.glob('Print/*.stl'))+sorted(src.glob('Options/*.stl'))
for p in obj:
 filename=dest/(p.stem+'.gcode')
 opt=[]
 if p.stem.startswith(('01_','02_')):
  opt+=['--support-material','--support-material-threshold','50','--support-material-interface-layers','3','--support-material-contact-distance','0.20','--support-material-spacing','1.8','--brim-width','3']
 if 'Foot' in p.name:opt+=['--fill-pattern','rectilinear','--fill-density','100%']
 if filename.exists():filename.unlink()
 cmd=[str(sl),*args,str(filename),*opt,str(p)]
 run=subprocess.run(cmd,capture_output=True,cwd=dest)
 log=(run.stdout+run.stderr).decode('utf8','replace')
 (dest/(p.stem+'.log')).write_text(log,encoding='utf8')
 if run.returncode!=0 or not filename.exists():
  print('failed',p,log[-460:],flush=True);break
 raw=filename.read_text(encoding='utf8',errors='replace')
 layers=re.split(r';LAYER_CHANGE\s*',raw)[1:]
 height=[round(float(re.search(r';Z:([.\d]+)',b)[1]),4) for b in layers]
 modelmoves=[];nomodel=0;last=''
 for layer in layers:
  body=re.split(r';TYPE:',layer);body[0]=last+'\n'+body[0];last=body[-1].split('\n')[0];count=0
  for path in body:
   if path.startswith(('Support','Skirt','Brim','Wipe')):continue
   count+=len(re.findall(r'^G1 [XY].*? E[0-9]',path,re.M))
  if count>0:modelmoves.append(count)
  else:
   assert any(x.startswith('Support material') for x in body) and re.search(r'^G1 [XY].*? E[0-9]',layer,re.M),p
   nomodel+=1
 war=[s for s in log.splitlines() if re.search(r'warn|error|detect|repaired|floating|manifold|empty',s,re.I)]
 res=dict(filename=p.name,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),args=args[2:-1]+opt,layers=len(layers),model_layers=len(modelmoves),support_only_layers=nomodel,min_model_moves=min(modelmoves),last_Z_mm=height[-1],has_support=';TYPE:Support material' in raw,warnings=war,filament_mm=float(re.search(r'^; filament used \[mm\] = (\d+\.?\d*)',raw,re.M)[1]))
 print(p.name,len(layers),height[-1],min(modelmoves),res['has_support'],war[:3],flush=True)
 summary[p.stem]=res
 (src/'QA'/'Slice_check.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
if len(summary)!=len(obj):raise RuntimeError('Incomplete')
