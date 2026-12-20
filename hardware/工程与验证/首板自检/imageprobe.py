"""Offline validation for the specific LittlePaw A2 first-article test fixture.
Only files are read. The script never enumerates serial ports or writes flash.
"""
from pathlib import Path
from functools import reduce
import struct, hashlib, operator, json, sys

def check(cond,label):
 if not cond: raise ValueError(label)
def image(data,start,end):
 head=data[start:start+24]
 check(len(head)==24 and head[0]==0xe9 and head[1]in range(1,17),"header")
 check(head[2:4]==bytes([2,0x40]) and head[12:14]==b'\x09\x00' and head[23]==1,"requires ESP32-S3 DIO 40MHz 16MB+digest")
 pos=start+24; checksum=0xef
 segments=[]
 for _ in range(head[1]):
  check(pos+8<=end,'truncated header')
  addr,n=struct.unpack_from('<II',data,pos);pos+=8
  check(n%4==0 and n<=16*1024*1024 and pos+n<=end,'segment size')
  checksum=reduce(operator.xor,data[pos:pos+n],checksum)
  pos+=n;segments.append([hex(addr),n])
 pos=(pos|15)+1
 check(pos+32<=end and data[pos-1]==checksum,'image checksum')
 sha=hashlib.sha256(data[start:pos]).digest()
 check(data[pos:pos+32]==sha,'image digest')
 return dict(offset=hex(start),size=pos+32-start,esp32s3_dio_40MHz_16MB=True,checksum=hex(checksum),sha256_trailer=sha.hex(),segments=segments)
def inspect(a,*,test=True,match=None):
 check(0x10030<len(a)<=16*1024*1024,'size')
 h=hashlib.sha256(a).hexdigest()
 if match is not None: check(match.lower()==h,'whole-file digest')
 boot=image(a,0,0x8000)
 check(a[boot['size']:0x8000]==b'\xff'*(0x8000-boot['size']),'padding')
 parts={};used=0x9000
 for pos in range(0x8000,0x9000,32):
  entry=a[pos:pos+32]
  if entry[0:2]==b'\xeb\xeb':
   check(entry[2:16]==b'\xff'*14 and entry[16:]==hashlib.md5(a[0x8000:pos]).digest(),'table MD5')
   break
  tag,kind,sub,offset,size,s,flags=struct.unpack('<HBBII16sI',entry)
  label=s.strip(b'\x00').decode('ascii')
  check(tag==0x50aa and label not in parts and offset>=used and offset%4096==0 and size>0 and size%4096==0 and flags==0,'partition definitions')
  parts[label]=[kind,sub,hex(offset),hex(size)]
  used=offset+size; check(used<=16*1024*1024,'overlapping or excess size')
 else:raise ValueError('no valid MD5')
 check(a[pos+32:0x10000]==b'\xff'*(0x10000-pos-32),'unexpected data in NVS / PHY')
 check(parts['factory'][:3]==[0,0,'0x10000'] and parts['nvs']==[1,2,'0x9000','0x6000'] and parts['phy_init']==[1,1,'0xf000','0x1000'],'partitions')
 app=image(a,0x10000,min(len(a),0x10000+int(parts['factory'][-1],16)))
 check(a[0x10020:0x10024]==b'\x32\x54\xcd\xab','app descriptor')
 if test:
  check(set(parts)=={'nvs','phy_init','factory'} and parts['factory'][-1]=='0x100000' and len(a)==0x10000+app['size'],'fixture table / trailing bytes')
  check(a[0x10050:0x10070].split(b'\x00')[0]==b'lp_a25_fixture','fixture program')
  check(b'LP-A2.5 flash=' in a,'fixture log marker')
 return dict(size=len(a),sha256=h,bootloader=boot,table_offset='0x8000',table_md5=entry[16:].hex(),partitions=parts,unused_nvs_phy_ff=True,factory=app)
if __name__=='__main__':
 p=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).with_name('LP-A25-LIGHT-0x0.bin')
 print(json.dumps(inspect(p.read_bytes(),match=sys.argv[2] if len(sys.argv)>2 else None),indent=2))
