#!/usr/bin/env python3
"""Install chart/zip/datetime offline and check package suites and format oracles."""
import argparse,contextlib,datetime,io,json,math,os,platform,random,struct,subprocess,tempfile,warnings,zipfile,zlib,xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent

def run(command,**kwargs):
 p=subprocess.run([str(x) for x in command],capture_output=True,text=True,timeout=120,**kwargs)
 if p.returncode:raise AssertionError(str(command)+'\n'+p.stdout+p.stderr)
 return p.stdout.replace('\r\n','\n')

def check_chart(project):
 ns={'s':'http://www.w3.org/2000/svg'}
 trees={name:ET.parse(project/(name+'.svg')).getroot() for name in ['line','bar','huge','flat','tiny','single']}
 for tree in trees.values():
  assert (tree.attrib['width'],tree.attrib['height'])==('640','360')
  for element in tree.iter():
   assert element.tag.startswith('{http://www.w3.org/2000/svg}')
   for key in ['x','y','x1','y1','x2','y2','cx','cy','width','height','r']:
    if key in element.attrib:assert math.isfinite(float(element.attrib[key]))
 points=trees['line'].findall('s:circle',ns)
 assert [(int(p.attrib['cx']),int(p.attrib['cy'])) for p in points]==[(64,304),(342,226),(620,32)]
 assert '<&' in [p.text for p in trees['line'].findall('s:text',ns)]
 rectangles=trees['bar'].findall('s:rect',ns)[1:]
 assert [(int(r.attrib['x']),int(r.attrib['y']),int(r.attrib['width']),int(r.attrib['height'])) for r in rectangles]==[(65,226,183,78),(250,226,183,0),(435,32,184,194)]
 point=trees['single'].find('s:circle',ns);assert (point.attrib['cx'],point.attrib['cy'])==('342','168')
 assert len({p.attrib['cy'] for p in trees['flat'].findall('s:circle',ns)})==1
 assert [int(p.attrib['cy']) for p in trees['huge'].findall('s:circle',ns)]==[32,304]
 print('chart: independent SVG geometry, XML escaping and finite extremes passed',flush=True)

def check_zip(project,oracle,packer,env):
 rng=random.Random(152);checks=0
 def archive(payload,raw=None,name=b'data',descriptor=None,extra=b'',declared=None):
  method=0 if raw is None else 8;body=payload if raw is None else raw
  size=len(payload) if declared is None else declared;crc=zlib.crc32(payload);flags=2048+(8 if descriptor else 0)
  local=struct.pack('<IHHHHHIIIHH',0x04034b50,20,flags,method,0,33,0 if descriptor else crc,0 if descriptor else len(body),0 if descriptor else size,len(name),len(extra))+name+extra+body
  if descriptor:local+=(struct.pack('<I',0x08074b50) if descriptor=='signed' else b'')+struct.pack('<III',crc,len(body),size)
  central=struct.pack('<IHHHHHHIIIHHHHHII',0x02014b50,20,20,flags,method,0,33,crc,len(body),size,len(name),len(extra),0,0,0,0,0)+name+extra
  return local+central+struct.pack('<IHHHHIIH',0x06054b50,0,0,1,1,len(central),len(local),0)
 def raw_deflate(data,strategy=zlib.Z_DEFAULT_STRATEGY,level=6):
  c=zlib.compressobj(level,zlib.DEFLATED,-15,8,strategy);return c.compress(data)+c.flush()
 def check(data,expected,name='data',limit=1048576,error_contains=None):
  nonlocal checks
  source=project/'read input.zip';out=project/'decoded.bin';source.write_bytes(data);out.unlink(missing_ok=True)
  r=subprocess.run([str(oracle),str(source),name,str(limit),str(out)],cwd=project,env=env,capture_output=True,text=True,timeout=60)
  if expected is None:assert r.returncode!=0 and 'error:' in r.stdout and not out.exists(),(checks,r.returncode,r.stdout,r.stderr)
  else:assert r.returncode==0 and out.read_bytes()==expected,(checks,r.returncode,r.stdout,r.stderr)
  if error_contains is not None:assert any(text in r.stdout for text in error_contains),(checks,r.stdout)
  checks+=1
 with zipfile.ZipFile(project/'packed.zip') as z:
  assert z.namelist()==['a','empty','путь/🙂.txt'];assert [z.read(n) for n in z.namelist()]==[b'hello',b'',b'hello']
  assert all(i.compress_type==zipfile.ZIP_STORED and i.date_time==(1980,1,1,0,0,0) and i.flag_bits&2048 for i in z.infolist())
 with zipfile.ZipFile(project/'empty.zip') as z:assert z.namelist()==[]
 block_types=set()
 payloads=[b'',b'a',b'hello'*500,bytes(range(256))*100,bytes(rng.randrange(256) for _ in range(5000))]
 for payload in payloads:
  source=project/'pack input.bin';packed=project/'pack output.zip';source.write_bytes(payload)
  run([packer,source,packed,'путь/🙂.bin'],cwd=project,env=env)
  first=packed.read_bytes();run([packer,source,packed,'путь/🙂.bin'],cwd=project,env=env);assert packed.read_bytes()==first
  with zipfile.ZipFile(packed) as z:assert z.namelist()==['путь/🙂.bin'] and z.read('путь/🙂.bin')==payload
  check(archive(payload),payload,limit=len(payload))
  for strategy in [zlib.Z_DEFAULT_STRATEGY,zlib.Z_FIXED,zlib.Z_HUFFMAN_ONLY]:
   compressed=raw_deflate(payload,strategy);block_types.add((compressed[0]>>1)&3);assert zlib.decompress(compressed,-15)==payload;check(archive(payload,compressed),payload,limit=len(payload))
  compressed=raw_deflate(payload,level=0);block_types.add((compressed[0]>>1)&3);check(archive(payload,compressed),payload)
 payload=b'multiple blocks '*1000;c=zlib.compressobj(wbits=-15);compressed=c.compress(payload[:5000])+c.flush(zlib.Z_SYNC_FLUSH)+c.compress(payload[5000:])+c.flush();check(archive(payload,compressed),payload)
 payload=b'descriptor payload'*100
 for signature in ['signed','unsigned']:check(archive(payload,raw_deflate(payload),descriptor=signature),payload)
 unicode='путь/🙂.txt';check(archive(b'unicode',name=unicode.encode()),b'unicode',unicode)
 with warnings.catch_warnings():
  warnings.simplefilter('ignore');stream=io.BytesIO()
  with zipfile.ZipFile(stream,'w') as z:z.writestr('data',b'a');z.writestr('data',b'b')
 check(stream.getvalue(),None)
 base=archive(b'hello');end=len(base)-22;central=struct.unpack_from('<I',base,end+16)[0]
 for n in range(len(base)):check(base[:n],None)
 for name in [b'../x',b'/abs',b'a//b',b'a\\xx',b'x:xx',b'a\nxx',b'a\x00xx',b'a\x7fxx',b'\xc0\xafx?',b'\xed\xa0\x80x',b'\xf4\x90\x80\x80',b'xx\xc2x',b'']:
  check(archive(b'hello',name=name),None,error_contains=['unsafe entry','UTF-8','entry name must'])
 check(archive(b'x',name=b'dir/'),None,'dir/')
 for extra in [b'\x01\x00\x00\x00',b'\x99\x99\x05\x00x']:check(archive(b'hello',extra=extra),None)
 for offset,value,fmt in [(end+4,1,'H'),(end+10,2,'H'),(central+42,0xfffffffe,'I'),(central+6,45,'H')]:
  corrupt=bytearray(base);struct.pack_into('<'+fmt,corrupt,offset,value);check(corrupt,None)
 for flag in [1,64,8192]:
  corrupt=bytearray(base);struct.pack_into('<H',corrupt,6,2048|flag);struct.pack_into('<H',corrupt,central+8,2048|flag);check(corrupt,None)
 corrupt=bytearray(archive(b'x',name=unicode.encode()));cd=struct.unpack_from('<I',corrupt,len(corrupt)-6)[0];struct.pack_into('<H',corrupt,6,0);struct.pack_into('<H',corrupt,cd+8,0);check(corrupt,None,unicode)
 corrupt=bytearray(base);struct.pack_into('<I',corrupt,14,123);struct.pack_into('<I',corrupt,central+16,123);check(corrupt,None)
 check(base,None,limit=4,error_contains=['maximum output size']);check(base,None,name='missing',error_contains=['entry not found']);check(base,None,limit=-1,error_contains=['nonnegative'])
 check(archive(b'hello',raw_deflate(b'hello'),declared=4),None)
 check(archive(b'hello',raw_deflate(b'hello'),declared=6),None)
 check(archive(b'hello',raw_deflate(b'hello')+b'\x00'),None)
 def bits_bytes(fields):
  bits=[]
  for value,width in fields:bits += [(value>>i)&1 for i in range(width)]
  return bytes(sum(bits[j+k]<<k for k in range(min(8,len(bits)-j))) for j in range(0,len(bits),8))
 def huff(value,width):return [(value>>i&1,1) for i in range(width-1,-1,-1)]
 def dynamic(lengths,distances,encoded):
  order=[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15]
  fields=[(1,1),(2,2),(len(lengths)-257,5),(len(distances)-1,5),(15,4)]+[(4 if n<16 else 0,3) for n in order]
  for n in lengths+distances:fields+=huff(n,4)
  return bits_bytes(fields+[(bit,1) for bit in encoded])
 # Legal degenerate literal and distance alphabets, not only compressor defaults.
 lengths=[0]*257;lengths[256]=1;compressed=dynamic(lengths,[0],[0]);assert zlib.decompress(compressed,-15)==b'';check(archive(b'',compressed),b'')
 lengths[65]=1;payload=b'A'*100;compressed=dynamic(lengths,[0],[0]*100+[1]);assert zlib.decompress(compressed,-15)==payload;check(archive(payload,compressed),payload)
 lengths=[0]*258;lengths[65]=1;lengths[256]=2;lengths[257]=2;compressed=dynamic(lengths,[1],[0,1,1,0,1,0]);assert zlib.decompress(compressed,-15)==b'AAAA';check(archive(b'AAAA',compressed),b'AAAA')
 # Maximum distance and match length across a stored/fixed block boundary.
 payload=bytes(range(256))*128;prefix=b'\x00'+struct.pack('<HH',32768,32767)+payload
 suffix=bits_bytes([(1,1),(1,2)]+huff(197,8)+huff(29,5)+[(8191,13)]+huff(0,7))
 compressed=prefix+suffix;expanded=payload+payload[:258];assert zlib.decompress(compressed,-15)==expanded;check(archive(expanded,compressed),expanded)
 assert block_types=={0,1,2},block_types
 bad_raw=[b'\x07',b'\x01\x01\x00\x00\x00A',b'\x03\x02\x00',b'']
 header=[(1,1),(2,2),(0,5),(0,5),(0,4)]
 bad_raw += [bits_bytes(header+[(n,3) for n in [1,1,1,1]]),bits_bytes(header+[(0,3)]*4),bits_bytes(header+[(n,3) for n in [0,0,0,2]])]
 bad_raw += [bits_bytes(header+[(n,3) for n in [1,0,0,1]]+[(1,1),(0,2)]),bits_bytes(header+[(n,3) for n in [0,0,1,1]]+[(1,1),(127,7),(1,1),(127,7)])]
 missing_end=[(1,1),(2,2),(0,5),(0,5),(14,4)]+[(1 if i in [3,17] else 0,3) for i in range(18)]+[(1 if i==65 else 0,1) for i in range(258)]
 bad_raw.append(bits_bytes(missing_end))
 for raw in bad_raw:
  try:zlib.decompress(raw,-15)
  except zlib.error:pass
  else:raise AssertionError(('oracle accepted malformed stream',raw.hex()))
  check(archive(b'A',raw),None)
 stream=io.BytesIO()
 with zipfile.ZipFile(stream,'w') as z:z.writestr('data',b'long comment');z.comment=b'x'*65535
 check(stream.getvalue(),b'long comment')
 check(archive(b'',name=b'dir/'),b'','dir/')
 # Both data-descriptor forms must be checked, not simply skipped.
 for signature in ['signed','unsigned']:
  corrupt=bytearray(archive(b'hello',raw_deflate(b'hello'),descriptor=signature));cd=struct.unpack_from('<I',corrupt,len(corrupt)-6)[0];corrupt[cd-1]^=1;check(corrupt,None)
 # A long comment containing a signature must not hide the real end record.
 stream=io.BytesIO()
 with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED) as z:z.writestr('data',b'comment');z.comment=b'comment PK\x05\x06'+b'x'*100
 check(stream.getvalue(),b'comment')
 print(f'zip: {checks} Python/zlib cases, metadata, descriptors, CRC, limits, UTF-8 and malformed trees passed',flush=True)

def check_datetime(project,oracle,env):
 rng=random.Random(3339);rows=[];expected=[];epoch=datetime.date(1970,1,1).toordinal()
 def add(day,clock,offset):
  value=datetime.date.fromordinal(day);hours,tail=divmod(clock,3600);minutes,seconds=divmod(tail,60)
  suffix='Z' if offset==0 else ('+' if offset>0 else '-')+f'{abs(offset)//60:02d}:{abs(offset)%60:02d}'
  text=f'{value.year:04d}-{value.month:02d}-{value.day:02d}T{hours:02d}:{minutes:02d}:{seconds:02d}'+suffix
  stamp=(day-epoch)*86400+clock-offset*60
  rows.append(f'from {stamp} {offset}');expected.append(f'{text}|{stamp}|{stamp}')
  rows.append('parse '+text);expected.append(f'{text}|{stamp}|{stamp}')
 for year in [1,4,100,400,1582,1600,1700,1800,1900,1969,1970,2000,2100,2400,9999]:
  for month,day in [(1,1),(2,28),(3,1),(12,31)]:
   for clock in [0,86399]:
    for offset in [-840,-1,0,1,840]:add(datetime.date(year,month,day).toordinal(),clock,offset)
 for i in range(1000):add(rng.randint(1,datetime.date.max.toordinal()),rng.randrange(86400),rng.randint(-840,840))
 source=project/'calendar cases.txt';source.write_text('\n'.join(rows)+'\n')
 actual=run([oracle,source],cwd=project,env=env).splitlines();assert actual==expected,next(((i,a,b) for i,(a,b) in enumerate(zip(actual,expected)) if a!=b),(len(actual),len(expected)))
 bad=['parse '+t for t in ['1900-02-29T00:00:00Z','2000-02-30T00:00:00Z','2000-00-01T00:00:00Z','2000-13-01T00:00:00Z','2000-01-00T00:00:00Z','2000-01-01T24:00:00Z','2000-01-01T00:60:00Z','2000-01-01T00:00:60Z','0000-01-01T00:00:00Z','2000-01-01T00:00:00.0Z','2000-01-01T00:00:00-00:00','2000-01-01T00:00:00+14:01','2000-01-01T00:00:00+00:60','2000-01-01T00:00:00-15:00','2000-01-01 00:00:00Z','2000-01-01T00:00:00Zx']]
 for offset in [-840,0,840]:
  bad += [f'from {-62135596800-offset*60-1} {offset}',f'from {253402300799-offset*60+1} {offset}']
 bad += ['from 9223372036854775807 0','from -9223372036854775808 0','from 0 841','from 0 -841','from 0 9223372036854775807']
 for row in bad:
  source.write_text(row+'\n');r=subprocess.run([str(oracle),str(source)],cwd=project,env=env,capture_output=True,text=True,timeout=60)
  assert r.returncode==1 and 'error: datetime:' in r.stdout,(row,r.stdout,r.stderr,r.returncode)
 print(f'datetime: {len(expected)} Python calendar comparisons and {len(bad)} invalid/range cases passed',flush=True)

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--compiler',type=Path,required=True);p.add_argument('--revision');p.add_argument('--stage',choices=['chart','zip','datetime','all'],default='chart');a=p.parse_args()
 compiler=a.compiler.resolve()
 with tempfile.TemporaryDirectory(prefix='bit next packages ') as tmp:
  work=Path(tmp);origin=ROOT;sha=a.revision or '1'*40
  if a.revision:
   assert len(sha)==40 and all(c in '0123456789abcdef' for c in sha)
   origin=work/'snapshot'
   for name in run(['git','ls-tree','-r','--name-only',sha,'--','packages'],cwd=ROOT).splitlines():
    dest=origin/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(subprocess.check_output(['git','show',sha+':'+name],cwd=ROOT))
  selected=['chart','zip','datetime'] if a.stage=='all' else [a.stage]
  names=['test']+(['svg','chart'] if 'chart' in selected else [])+(['zip'] if 'zip' in selected else [])+(['datetime'] if 'datetime' in selected else []);index=work/'offline index';index.mkdir();(index/'names').write_text('\n'.join(names)+'\n')
  for name in names:
   manifest=(origin/'packages'/name/'bit.pkg').read_text();version=next(r.split()[1] for r in manifest.splitlines() if r.startswith('version '))
   (index/name).write_text(f'{version} {json.dumps(str(origin))} {sha} packages/{name}\n')
  project=work/'project with spaces';project.mkdir();env=dict(os.environ,BIT_HOME=str(work/'cache'),BIT_NIBBLE_INDEX=str(index),BIT_PLAIN='1',BIT_NO_UPDATE_CHECK='1')
  for name in names:run([compiler,'add',name],cwd=project,env=env)
  for name in names:
   for file in ['bit.pkg','lib.bit','README.md','README.ru.md']+(['inflate.bit'] if name=='zip' else []):
    found=list((work/'cache/nibble'/name).rglob(file));assert len(found)==1 and found[0].read_bytes()==(origin/'packages'/name/file).read_bytes()
  flags=[['--arch','arm64'],['--arch','x86_64']] if platform.system()=='Darwin' and platform.machine()=='arm64' else [[]]
  for target in flags:
   for group in selected:
    source=project/(group+'_package.bit');source.write_text((ROOT/'tests'/(group+'_package.bit')).read_text());binary=work/(group+('.exe' if os.name=='nt' else ''))
    binary.unlink(missing_ok=True);run([compiler,'build',source,*target,'-o',binary],cwd=project,env=env)
    output=run([binary],cwd=project,env=env);expected=4 if group=='zip' else 3;assert f'прошло {expected}, упало 0' in output,output
    if group=='chart':check_chart(project)
    elif group=='zip':
     source=project/'zip_oracle.bit';source.write_text((ROOT/'tests/zip_oracle.bit').read_text());oracle=work/('zip-oracle'+('.exe' if os.name=='nt' else ''))
     oracle.unlink(missing_ok=True);run([compiler,'build',source,*target,'-o',oracle],cwd=project,env=env)
     source=project/'zip_pack_oracle.bit';source.write_text((ROOT/'tests/zip_pack_oracle.bit').read_text());packer=work/('zip-packer'+('.exe' if os.name=='nt' else ''))
     packer.unlink(missing_ok=True);run([compiler,'build',source,*target,'-o',packer],cwd=project,env=env);check_zip(project,oracle,packer,env)
    else:
     source=project/'datetime_oracle.bit';source.write_text((ROOT/'tests/datetime_oracle.bit').read_text());oracle=work/('datetime-oracle'+('.exe' if os.name=='nt' else ''))
     oracle.unlink(missing_ok=True);run([compiler,'build',source,*target,'-o',oracle],cwd=project,env=env);check_datetime(project,oracle,env)
    print(group+': package suites passed',target,flush=True)
  lock=(project/'bit.lock').read_bytes();assert 'Already installed ' in run([compiler,'add',selected[0]],cwd=project,env=env);assert (project/'bit.lock').read_bytes()==lock
  print('offline manifests, dependency install and stable repeated add passed',flush=True)
if __name__=='__main__':main()
