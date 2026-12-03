#!/usr/bin/env python3
"""Validate index SHAs and install every indexed package from exact local snapshots."""
import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
ROOT=Path(__file__).resolve().parent.parent

def run(cmd,**kw):
 result=subprocess.run([str(x) for x in cmd],capture_output=True,encoding='utf-8',timeout=90,**kw)
 if result.returncode:raise RuntimeError(str(cmd)+'\n'+result.stdout+result.stderr)
 return result.stdout

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--compiler',type=Path,required=True);a=parser.parse_args();compiler=a.compiler.resolve()
 names=(ROOT/'index/names').read_text().splitlines();assert len(names)==len(set(names))
 with tempfile.TemporaryDirectory(prefix='nibble exact index ') as folder:
  work=Path(folder);index=work/'index';index.mkdir();(index/'names').write_text('\n'.join(names)+'\n')
  for name in names:
   records=[]
   for line in (ROOT/'index'/name).read_text().splitlines():
    if not line.strip() or line.startswith('#'):continue
    version,source,sha,path=shlex.split(line);assert len(sha)==40
    files=run(['git','ls-tree','-r','--name-only',sha,'--',path],cwd=ROOT).splitlines();assert files,(name,sha)
    snapshot=work/'snapshots'/sha
    for file in files:
     target=snapshot/file;target.parent.mkdir(parents=True,exist_ok=True)
     target.write_bytes(subprocess.check_output(['git','show',sha+':'+file],cwd=ROOT))
    manifest=(snapshot/path/'bit.pkg').read_text();assert 'name '+name+'\n' in manifest and 'version '+version+'\n' in manifest
    records.append(version+' '+json.dumps(str(snapshot))+' '+sha+' '+path)
   (index/name).write_text('\n'.join(records)+'\n')
  project=work/'project';project.mkdir();env=dict(os.environ,BIT_HOME=str(work/'cache'),BIT_NIBBLE_INDEX=str(index),BIT_PLAIN='1')
  failures=[]
  for name in names:
   try:
    run([compiler,'add',name],cwd=project,env=env)
    alias=' as '+name.replace('-', '_') if '-' in name else ''
    source=project/'main.bit';source.write_text('use '+name+alias+';\nhost { print("installed '+name+'"); }\n')
    binary=project/('check.exe' if os.name=='nt' else 'check')
    run([compiler,'build',source,'-o',binary],cwd=project,env=env)
    assert run([binary],cwd=project,env=env).strip()=='installed '+name
    if name=='strx':
     source.write_text((ROOT/'tests/strx_package.bit').read_text(encoding='utf-8'),encoding='utf-8')
     run([compiler,'add','test'],cwd=project,env=env)
     run([compiler,'build',source,'-o',binary],cwd=project,env=env)
     output=run([binary],cwd=project,env=env)
     assert output.splitlines()[0]=='HI!' and 'прошло 3, упало 0' in output,output
    print(name+': index SHA, manifest, exact-commit offline installation and import passed',flush=True)
   except Exception as error:
    failures.append(name+': '+str(error));print(name+': FAILED',flush=True)
  if failures:raise RuntimeError('\n'.join(failures))

if __name__=='__main__':main()
