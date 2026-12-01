#!/usr/bin/env python3
"""Install ui/test offline, run surface tests, optionally exercise a Windows desktop."""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile
import time
import uuid
ROOT=Path(__file__).resolve().parent.parent

def run(cmd, **kw):
    result=subprocess.run([str(x) for x in cmd],check=True,capture_output=True,encoding='utf-8',timeout=60,**kw)
    return result.stdout

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler',type=Path,required=True)
    parser.add_argument('--windows-host')
    parser.add_argument('--surface-only', action='store_true', help='skip the Windows cross-build (e.g. on Linux without MinGW)')
    parser.add_argument('--artifacts',type=Path,default=Path(tempfile.gettempdir())/'bit-ui-artifacts')
    args=parser.parse_args();compiler=args.compiler.resolve()
    with tempfile.TemporaryDirectory(prefix='bit ui offline ') as name:
        work=Path(name);index=work/'index';index.mkdir();project=work/'project';project.mkdir()
        (index/'names').write_text('test\nui\n')
        for package in ['test','ui']:
            version=next(line.split()[1] for line in (ROOT/'packages'/package/'bit.pkg').read_text().splitlines() if line.startswith('version '))
            (index/package).write_text(version+' '+json.dumps(str(ROOT))+' '+'1'*40+' packages/'+package+'\n')
        env=dict(os.environ,BIT_HOME=str(work/'cache'),BIT_NIBBLE_INDEX=str(index),BIT_PLAIN='1')
        for package in ['test','ui']:run([compiler,'add',package],cwd=project,env=env)
        locked=(project/'bit.lock').read_bytes()
        source=project/'surface.bit'
        source.write_text((ROOT/'tests/ui_surface.bit').read_text().replace('use "../packages/ui/lib.bit" as ui;','use ui;').replace('use "../packages/test/lib.bit" as test;','use test;'),encoding='utf-8')
        flags=[['--arch','arm64'],['--arch','x86_64']] if platform.system()=='Darwin' else [[]]
        for target in flags:
            binary=work/('surface.exe' if os.name=='nt' else 'surface')
            run([compiler,'build',source,*target,'-o',binary],cwd=project,env=env)
            output=run([binary],cwd=project,env=env)
            assert 'прошло 4, упало 0' in output,output
            print('offline ui/test: raster, state and errors passed '+str(target),flush=True)
        for file in ['lib.bit','README.md','README.ru.md','bit.pkg']:
            paths=list((work/'cache/nibble/ui').rglob(file));assert len(paths)==1,file
            assert paths[0].read_bytes()==(ROOT/'packages/ui'/file).read_bytes(),file
        assert (project/'bit.lock').read_bytes()==locked
        if args.surface_only:
            assert not args.windows_host, '--surface-only cannot be combined with --windows-host'
            return
        source=project/'window.bit';source.write_text((ROOT/'tests/ui_window.bit').read_text().replace('use "../packages/ui/lib.bit" as ui;','use ui;'),encoding='utf-8')
        binary=work/'probe.exe'
        run([compiler,'build',source,'--os','windows','-o',binary],cwd=project,env=env)
        print('offline ui: native widget window built for Windows',flush=True)
        if not args.windows_host:return
        opts=['-o','BatchMode=yes','-o','ConnectTimeout=10'];host=args.windows_host
        remote='bit-ui-'+uuid.uuid4().hex[:12];task='BitUI-'+remote[7:]
        run(['ssh',*opts,host,'mkdir '+remote])
        try:
            run(['scp','-q',*opts,binary,ROOT/'tests/ui/interactive.py',ROOT/'tests/ui/start.ps1',host+':'+remote+'/'])
            run(['ssh',*opts,host,f'powershell -NoProfile -ExecutionPolicy Bypass -File {remote}\\start.ps1 -TaskName {task}'])
            until=time.monotonic()+120
            while time.monotonic()<until:
                status=run(['ssh',*opts,host,f"python -c \"from pathlib import Path; p=Path.home()/'{remote}'; print('OK' if (p/'probe-result.json').exists() else 'FAIL' if (p/'probe-error.txt').exists() else 'WAIT')\""]).strip()
                if status!='WAIT':break
                time.sleep(1)
            else:raise TimeoutError('widget desktop test')
            args.artifacts.mkdir(parents=True,exist_ok=True)
            run(['scp','-q',*opts,host+':'+remote+'/*.*',args.artifacts])
            if status!='OK':raise AssertionError((args.artifacts/'probe-error.txt').read_text())
            print((args.artifacts/'probe-result.json').read_text(),flush=True)
        finally:
            run(['ssh',*opts,host,f'powershell -NoProfile -Command "Stop-ScheduledTask -TaskName {task} -ErrorAction SilentlyContinue; Unregister-ScheduledTask -TaskName {task} -Confirm:$false -ErrorAction SilentlyContinue; Remove-Item -Recurse -Force {remote}"'])

if __name__=='__main__':main()
