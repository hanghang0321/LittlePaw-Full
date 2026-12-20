from pathlib import Path
import argparse,json,os,subprocess,sys,hashlib
D=Path(sys.argv[1]if len(sys.argv)>1 else '.').resolve()
sys.path.insert(0,str(D))
import benchcheck as m
check={'readback':0,'timing':0,'serial':0};valid=check.copy()
def run(f,*args):
 try:f(*args)
 except ValueError as exc:
  check[f.__name__]+=1
  return str(exc)
 raise AssertionError(f.__name__)
def good(f,*args):
 res=f(*args);valid[f.__name__]+=1
 return res
firm=m.IMAGE.read_bytes()
good(m.readback,firm)
for mark in (0,1,3,24,17585,0x6000,0x8000,0x80c0,0x9000,0xffff,0x10000,0x10001,0x10011,125128,0x3eb0f):
 z=bytearray(firm);z[mark]^=1
 assert f'0x{mark:06X}'in run(m.readback,z)
for z in (firm[:-1],firm[5:],firm+b'\xff',firm+firm,b''):run(m.readback,z)
arg='ef4018'# test ID for target W25Q128JVSIQ
s=b'LP-A2.5 flash=16777216 id=ef4018 sample_psram=1 ack20=1 rtc51=1 ack18=1 ack40=1 result=3F\r\n'
for a in [s*2,b'ESP-ROM:1\n'+s*3,b'\xef\xbb\xbf'+s*2,b'abc\n'+s*10]:
 good(m.serial,a,arg)
for a in [b'',s,s[:7]+s,s*2+b'Brownout detector was triggered\n',s+b'rst:0x01\n'+s,s+b'ESP-ROM:\n'+s,s+b'Guru Meditation Error\n'+s,s+b'panic\'ed\n'+s,s+b'watchdog triggered\n'+s,s+b'flash read err\n'+s,s+b'assert failed\n'+s,s.replace(b'ef4018',b'000000')+s,s.replace(b'16777216',b'16777215')+s,s*2+s[:-5],s+s.replace(b'LP-A2.5',b'LP-A2.2')]:
 run(m.serial,a,arg)
for fid in ('','00','000000','FFFFFF','201718','?ef4018'):run(m.serial,s*2,fid)
for bit in range(63):
 sub=s.replace(b'3F',b'%02X'%bit)
 run(m.serial,sub+s,arg)
 for i,n in enumerate([b'sample_psram',b'ack20',b'rtc51',b'ack18',b'ack40'],1):
  if not bit&(1<<i):sub=sub.replace(n+b'=1',n+b'=0')
 run(m.serial,sub+s,arg)
def sim(bit):
 return subprocess.check_output([str(Path('samples.exe').resolve()),str(bit)])
edges=sim(63)
tim=m.timing
Path('synthetic.csv').write_bytes(edges)
res=good(tim,edges,'10','30')
lines=edges.decode().splitlines()
wrap=lambda ar:('\n'.join(ar)+'\n').encode()
good(tim,wrap(lines[:1]+lines[338:]),'2','1')
good(tim,wrap(lines[:2]+lines[338:]),'2','1')
good(tim,wrap(['Time [s],GPIO38']+[f'{m.Decimal(a)/10**9},{b}'for a,b in (z.split(',')for z in lines[1:])]),'12','50')
good(tim,wrap(lines[:2]+[f'{round(float(a),-1)},{b}'for a,b in (z.split(',')for z in lines[2:])]),'15','75')
for bit in range(63):
 err=run(tim,sim(bit),'10','30')
 assert 'diagnostic' in err,err
for z in (b'',edges[:-16],edges.splitlines()[1],edges+b'0,1\n',edges.replace(b'0,0\r\n2500',b'0,1\r\n2500')if b'\r\n'in edges else edges.replace(b'0,0\n2500',b'0,1\n2500'),edges.replace(b'time_ns',b'time_ps'),edges.replace(b'2500.0,1',b'2500.0,3'),wrap(lines[0:2]+lines[3:]),wrap(lines[:337]),wrap(lines[:338]+lines[674:]),wrap(lines[0:2]+lines[338:674]+lines[338:]),wrap(lines[0:2]+lines[674:]+['100000000000,0','100000000001,1'])):
 run(tim,z,'10','30')
for off,t in [(3,3200),(3,2999),(3,2700),(3,2890),(4,3700),(4,3755),(4,3930),(4,3100),(3,3175),(338,500000),(338,501000),(338,501000.01),(338,501000.02),(338,500092.5),(338,502443.5),(338,1e20)]:
 if off==338:t=float(lines[337].split(',')[0])+[280000,280100,280500,280990,281010,281018,281000][[500000,501000,501000.01,501000.02,500092.5,502443.5,1e20].index(t)]
 a=lines.copy();a[off]=str(t)+','+a[off].split(',')[1]
 run(tim,wrap(a),'10','30')
for x,y in [('0','20'),('abc','20'),('Infinity','20'),('20','NaN'),('38','2'),('42','50'),('50','5'),('10','0'),('0.00001','1000')]:run(tim,edges,x,y)
for key in ('nan','-1','1e99','Inf','1000.00001','000000000000000000000000000000001','9999999999999999999.34343'):
 run(tim,edges.replace(b'2500.0,1',(key+',1').encode()),'10','30')
for opt in ([],['-O']):
 def cli(params,expect):
  a=subprocess.run([sys.executable,'-B',*opt,str(D/'benchcheck.py'),*params],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  assert a.returncode==expect,(params,a.returncode,a.stderr[:150])
  if expect==0:assert json.loads(a.stdout)['file_check']=='MATCH'
 cli(['readback',str(m.IMAGE)],1)
 cli(['timing','synthetic.csv','--error-ns','10','--clock-ppm','30'],0)
 cli(['timing','synthetic.csv','--error-ns','50','--clock-ppm','30'],1)
print('good controls',valid,'rejections',check,sum(valid.values()),sum(check.values()))
if len(sys.argv)<2:
 result={'scope':'Synthetic records generated locally. No device used or accepted. Input captures are not supplied.','tool_sha256':m.digest((D/'benchcheck.py').read_bytes()),'pixels_sha256':m.digest((D/'main/pixels.h').read_bytes()),'host_C_simulation':{k:res[k]for k in ['complete_cycles','initial_blank','frames','decoded_bits','independently_observable_periods']},'expected_matches':valid,'expected_rejections':check,'checked_cli_under_python_O':True}
 (D/'Bench_validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')