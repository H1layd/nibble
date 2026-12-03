#!/usr/bin/env python3
"""Install chart/zip/datetime offline and check package suites and format oracles."""
import argparse,contextlib,json,math,os,platform,subprocess,tempfile,xml.etree.ElementTree as ET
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

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--compiler',type=Path,required=True);p.add_argument('--revision');a=p.parse_args()
 compiler=a.compiler.resolve()
 with tempfile.TemporaryDirectory(prefix='bit next packages ') as tmp:
  work=Path(tmp);origin=ROOT;sha=a.revision or '1'*40
  if a.revision:
   assert len(sha)==40 and all(c in '0123456789abcdef' for c in sha)
   origin=work/'snapshot'
   for name in run(['git','ls-tree','-r','--name-only',sha,'--','packages'],cwd=ROOT).splitlines():
    dest=origin/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(subprocess.check_output(['git','show',sha+':'+name],cwd=ROOT))
  names=['test','svg','chart'];index=work/'offline index';index.mkdir();(index/'names').write_text('\n'.join(names)+'\n')
  for name in names:
   manifest=(origin/'packages'/name/'bit.pkg').read_text();version=next(r.split()[1] for r in manifest.splitlines() if r.startswith('version '))
   (index/name).write_text(f'{version} {json.dumps(str(origin))} {sha} packages/{name}\n')
  project=work/'project with spaces';project.mkdir();env=dict(os.environ,BIT_HOME=str(work/'cache'),BIT_NIBBLE_INDEX=str(index),BIT_PLAIN='1',BIT_NO_UPDATE_CHECK='1')
  for name in ['test','chart']:run([compiler,'add',name],cwd=project,env=env)
  for name in names:
   for file in ['bit.pkg','lib.bit','README.md','README.ru.md']:
    found=list((work/'cache/nibble'/name).rglob(file));assert len(found)==1 and found[0].read_bytes()==(origin/'packages'/name/file).read_bytes()
  flags=[['--arch','arm64'],['--arch','x86_64']] if platform.system()=='Darwin' and platform.machine()=='arm64' else [[]]
  for target in flags:
   source=project/'chart_package.bit';source.write_text((ROOT/'tests/chart_package.bit').read_text());binary=work/('chart.exe' if os.name=='nt' else 'chart')
   binary.unlink(missing_ok=True);run([compiler,'build',source,*target,'-o',binary],cwd=project,env=env)
   output=run([binary],cwd=project,env=env);assert 'прошло 3, упало 0' in output,output;check_chart(project)
   print('chart: three suites passed',target,flush=True)
  lock=(project/'bit.lock').read_bytes();assert 'Already installed ' in run([compiler,'add','chart'],cwd=project,env=env);assert (project/'bit.lock').read_bytes()==lock
  print('offline manifests, dependency install and stable repeated add passed',flush=True)
if __name__=='__main__':main()
