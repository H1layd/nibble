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
    result=subprocess.run([str(x) for x in cmd],capture_output=True,encoding='utf-8',timeout=60,**kw)
    if result.returncode:raise RuntimeError(str(cmd)+"\n"+result.stdout+result.stderr)
    return result.stdout

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler',type=Path,required=True)
    parser.add_argument('--windows-host')
    parser.add_argument('--revision', help='install the exact committed package sources')
    parser.add_argument('--surface-only', action='store_true', help='skip the Windows cross-build (e.g. on Linux without MinGW)')
    parser.add_argument('--artifacts',type=Path,default=Path(tempfile.gettempdir())/'bit-ui-artifacts')
    args=parser.parse_args();compiler=args.compiler.resolve()
    with tempfile.TemporaryDirectory(prefix='bit ui offline ') as name:
        work=Path(name);index=work/'index';index.mkdir();project=work/'project';project.mkdir()
        origin=ROOT;revision=args.revision or '1'*40
        if args.revision:
            if len(revision)!=40 or any(c not in '0123456789abcdef' for c in revision):parser.error('revision must be a full lowercase commit SHA')
            origin=work/'source snapshot'
            names=run(['git','ls-tree','-r','--name-only',revision,'--','packages/ui','packages/test'],cwd=ROOT).splitlines()
            for path in names:
                target=origin/path;target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(subprocess.check_output(['git','show',revision+':'+path],cwd=ROOT))
        (index/'names').write_text('test\nui\n')
        for package in ['test','ui']:
            version=next(line.split()[1] for line in (origin/'packages'/package/'bit.pkg').read_text().splitlines() if line.startswith('version '))
            (index/package).write_text(version+' '+json.dumps(str(origin))+' '+revision+' packages/'+package+'\n')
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
        font_source=project/'font_surface.bit'
        font_source.write_text((ROOT/'tests/ui_font_surface.bit').read_text().replace('use "../packages/ui/lib.bit" as ui;','use ui;').replace('use "../packages/test/lib.bit" as test;','use test;'),encoding='utf-8')
        for target in flags:
            binary=work/('font-surface.exe' if os.name=='nt' else 'font-surface')
            binary.unlink(missing_ok=True)
            run([compiler,'build',font_source,*target,'-o',binary],cwd=project,env=env)
            output=run([binary],cwd=project,env=env)
            assert 'прошло 1, упало 0' in output,output
            print('offline ui font scale/layout passed '+str(target),flush=True)
        design_source=project/'design_tests.bit'
        design_source.write_text((ROOT/'tests/ui_design.bit').read_text().replace('use "../packages/ui/lib.bit" as ui;','use ui;').replace('use "../packages/test/lib.bit" as test;','use test;'),encoding='utf-8')
        for target in flags:
            binary=work/('design-tests.exe' if os.name=='nt' else 'design-tests')
            binary.unlink(missing_ok=True)
            run([compiler,'build',design_source,*target,'-o',binary],cwd=project,env=env)
            output=run([binary],cwd=project,env=env)
            assert 'прошло 5, упало 0' in output,output
            print('offline ui contexts/styles/layout/animation passed '+str(target),flush=True)
        input_source=project/'text_field.bit'
        input_source.write_text((ROOT/'tests/ui_text_field.bit').read_text(encoding='utf-8').replace('use "../packages/ui/lib.bit" as ui;','use ui;').replace('use "../packages/test/lib.bit" as test;','use test;'),encoding='utf-8')
        for target in flags:
            binary=work/('text-field.exe' if os.name=='nt' else 'text-field')
            run([compiler,'build',input_source,*target,'-o',binary],cwd=project,env=env)
            result=run([binary],cwd=project,env=env)
            assert 'прошло 5, упало 0' in result,result
            print('offline ui: UTF-8 input/editing/selection/focus/repeat passed '+str(target),flush=True)
        for file in ['lib.bit','README.md','README.ru.md','bit.pkg']:
            paths=list((work/'cache/nibble/ui').rglob(file));assert len(paths)==1,file
            assert paths[0].read_bytes()==(origin/'packages/ui'/file).read_bytes(),file
        assert (project/'bit.lock').read_bytes()==locked
        if platform.system()!='Linux':
            installed_ui=next((work/'cache/nibble/ui').rglob('lib.bit')).parent
            for name in ['input.bit','scroll.bit']:
                for target in flags:
                    run([compiler,'build',installed_ui/'examples'/name,*target,'-o',work/('example.exe' if os.name=='nt' else 'example')],cwd=project,env=env)
            print('installed ui examples: text input and wheel/page scrolling built',flush=True)
        if args.surface_only:
            assert not args.windows_host, '--surface-only cannot be combined with --windows-host'
            return
        source=project/'window.bit';source.write_text((ROOT/'tests/ui_window.bit').read_text().replace('use "../packages/ui/lib.bit" as ui;','use ui;'),encoding='utf-8')
        binary=work/'probe.exe'
        run([compiler,'build',source,'--os','windows','-o',binary],cwd=project,env=env)
        print('offline ui: native widget window built for Windows',flush=True)
        font_windows_source=project/'fonts_windows.bit'
        font_windows_source.write_text((ROOT/'tests/ui_fonts_windows.bit').read_text().replace('use "../packages/ui/lib.bit" as ui;','use ui;').replace('use "../packages/test/lib.bit" as test;','use test;'),encoding='utf-8')
        font_binary=work/'fonts.exe'
        run([compiler,'build',font_windows_source,'--os','windows','-o',font_binary],cwd=project,env=env)
        args.artifacts.mkdir(parents=True,exist_ok=True)
        import shutil
        shutil.copy2(font_binary,args.artifacts/'fonts.exe')
        shutil.copy2(ROOT/'tests/ui/font_resources.py',args.artifacts/'font_resources.py')
        print('offline ui: native font suites/resource fixture built (Windows execution required)',flush=True)
        demo_source=project/'fonts_demo.bit'
        demo_source.write_text((ROOT/'tests/ui_fonts_demo.bit').read_text().replace('use "../packages/ui/lib.bit" as ui;','use ui;'),encoding='utf-8')
        run([compiler,'build',demo_source,'--os','windows','-o',args.artifacts/'fonts-demo.exe'],cwd=project,env=env)
        design_binary=args.artifacts/'design-tests.exe'
        run([compiler,'build',design_source,'--os','windows','-o',design_binary],cwd=project,env=env)
        design_native=project/'design_native.bit'
        design_native.write_text((ROOT/'tests/ui_design_windows.bit').read_text().replace('use "../packages/ui/lib.bit" as ui;','use ui;').replace('use "../packages/test/lib.bit" as test;','use test;').replace('use "../packages/ui/examples/scene.bit" as scene;', 'use "scene.bit" as scene;'),encoding='utf-8')
        installed=next((work/'cache/nibble/ui').rglob('lib.bit')).parent
        for name in ['design.bit','scene.bit']:
            (project/name).write_text((installed/'examples'/name).read_text().replace('use "../lib.bit" as ui;','use ui;'),encoding='utf-8')
        run([compiler,'build',design_native,'--os','windows','-o',args.artifacts/'design-native.exe'],cwd=project,env=env)
        run([compiler,'build',project/'design.bit','--os','windows','-o',args.artifacts/'design-demo.exe'],cwd=project,env=env)
        text_window=project/'text-window.bit'
        text_window.write_text((ROOT/'tests/ui_text_window.bit').read_text(encoding='utf-8').replace('use "../packages/ui/lib.bit" as ui;','use ui;'),encoding='utf-8')
        run([compiler,'build',text_window,'--os','windows','-o',args.artifacts/'text-field.exe'],cwd=project,env=env)
        if not args.windows_host:return
        opts=['-o','BatchMode=yes','-o','ConnectTimeout=10'];host=args.windows_host
        remote='bit-ui-'+uuid.uuid4().hex[:12];task='BitUI-'+remote[7:]
        run(['ssh',*opts,host,'mkdir '+remote])
        try:
            run(['scp','-q',*opts,args.artifacts/'text-field.exe',ROOT/'tests/ui/text_input.py',font_binary,ROOT/'tests/ui/font_resources.py',args.artifacts/'fonts-demo.exe',ROOT/'tests/ui/font_demo.py',binary,design_binary,args.artifacts/'design-native.exe',args.artifacts/'design-demo.exe',ROOT/'tests/ui/design_demo.py',ROOT/'tests/ui/interactive.py',ROOT/'tests/ui/start.ps1',host+':'+remote+'/'])
            print(run(['ssh',*opts,host,f'cd {remote} && design-tests.exe && design-native.exe']),flush=True)
            run(['ssh',*opts,host,f'cd {remote} && python -X utf8 font_resources.py fonts.exe'])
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
            run(['ssh',*opts,host,f'powershell -NoProfile -ExecutionPolicy Bypass -File {remote}\\start.ps1 -TaskName {task} -ScriptName font_demo.py'])
            until=time.monotonic()+120
            while time.monotonic()<until:
                status=run(['ssh',*opts,host,f"python -c \"from pathlib import Path; p=Path.home()/'{remote}'; print('OK' if (p/'font-demo-result.json').exists() else 'FAIL' if (p/'font-demo-error.txt').exists() else 'WAIT')\""]).strip()
                if status!='WAIT':break
                time.sleep(1)
            else:raise TimeoutError('font demo desktop test')
            run(['scp','-q',*opts,host+':'+remote+'/*.*',args.artifacts])
            if status!='OK':raise AssertionError((args.artifacts/'font-demo-error.txt').read_text())
            print('native font demo window opened, captured and closed',flush=True)
            run(['ssh',*opts,host,f'powershell -NoProfile -ExecutionPolicy Bypass -File {remote}\\start.ps1 -TaskName {task} -ScriptName design_demo.py'])
            until=time.monotonic()+120
            while time.monotonic()<until:
                status=run(['ssh',*opts,host,f"python -c \"from pathlib import Path; p=Path.home()/'{remote}'; print('OK' if (p/'design-result.json').exists() else 'FAIL' if (p/'design-error.txt').exists() else 'WAIT')\""]).strip()
                if status!='WAIT':break
                time.sleep(1)
            else:raise TimeoutError('design demo desktop test')
            run(['scp','-q',*opts,host+':'+remote+'/*.*',args.artifacts])
            if status!='OK':raise AssertionError((args.artifacts/'design-error.txt').read_text())
            print('native design demo: animation changed pixels; closed successfully',flush=True)
            run(['ssh',*opts,host,f'powershell -NoProfile -ExecutionPolicy Bypass -File {remote}\\start.ps1 -TaskName {task} -ScriptName text_input.py'])
            until=time.monotonic()+120
            while time.monotonic()<until:
                status=run(['ssh',*opts,host,f"python -c \"from pathlib import Path; p=Path.home()/'{remote}'; print('OK' if (p/'text-input-result.json').exists() else 'FAIL' if (p/'text-input-error.txt').exists() else 'WAIT')\""]).strip()
                if status!='WAIT':break
                time.sleep(1)
            else:raise TimeoutError('text input desktop test')
            run(['scp','-q',*opts,host+':'+remote+'/*.*',args.artifacts])
            if status!='OK':raise AssertionError((args.artifacts/'text-input-error.txt').read_text())
            print('native text field: Cyrillic, cursor, selection, editing and Enter passed',flush=True)



        finally:
            args.artifacts.mkdir(parents=True,exist_ok=True)
            subprocess.run(['scp','-q',*opts,host+':'+remote+'/*.*',str(args.artifacts)],capture_output=True,timeout=30)
            run(['ssh',*opts,host,f'powershell -NoProfile -Command "Stop-ScheduledTask -TaskName {task} -ErrorAction SilentlyContinue; Unregister-ScheduledTask -TaskName {task} -Confirm:$false -ErrorAction SilentlyContinue; Remove-Item -Recurse -Force {remote}"'])

if __name__=='__main__':main()
