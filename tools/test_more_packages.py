#!/usr/bin/env python3
"""Install new packages offline and check native fixtures and independent oracles."""
import argparse
import contextlib
import hashlib
import hmac
import http.client
import queue
import socket
import threading
import urllib.parse
import json
import os
from pathlib import Path
import platform
import random
import subprocess
import struct
import tempfile
import zlib

ROOT = Path(__file__).resolve().parent.parent


def run(cmd, **kw):
    p = subprocess.run([str(x) for x in cmd], capture_output=True, encoding='utf-8', timeout=120, **kw)
    if p.returncode:
        raise AssertionError(str(cmd) + '\n' + p.stdout + p.stderr)
    return p.stdout.replace('\r\n', '\n')


def webui_network(binary, project, env):
    with socket.socket() as pick:
        pick.bind(('127.0.0.1', 0)); port = pick.getsockname()[1]
    process = subprocess.Popen([str(binary), str(port)], cwd=project, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8')
    ready = queue.Queue()
    threading.Thread(target=lambda: ready.put(process.stdout.readline()), daemon=True).start()
    def request(method, path, body=None, headers=None):
        c = http.client.HTTPConnection('127.0.0.1', port, timeout=8)
        try:
            c.request(method,path,body=body,headers=headers or {})
            r=c.getresponse(); return r.status,dict(r.getheaders()),r.read().decode('utf-8')
        finally:c.close()
    def event(data, **extra):
        headers={'X-Bit-UI':'1','Content-Type':'application/x-www-form-urlencoded','Origin':f'http://127.0.0.1:{port}'}
        headers.update(extra)
        return request('POST','/event',data,headers)
    try:
        assert f'http://127.0.0.1:{port}/' in ready.get(timeout=30)
        status,headers,page=request('GET','/')
        assert status==200 and '&lt;script&gt;not executable&lt;/script&gt;' in page and 'data-event="greet"' in page
        assert headers['Cache-Control']=='no-store' and "frame-ancestors 'none'" in headers['Content-Security-Policy']
        assert request('GET','/',headers={'Host':'evil.example'})[0]==403
        assert request('GET','/missing')[0]==404
        assert request('GET','/event')[0]==405
        assert request('OPTIONS','/event')[0]==405
        assert request('POST','/event','event=greet',{'Content-Type':'application/x-www-form-urlencoded'})[0]==403
        assert event('event=greet',Origin='http://evil.example')[0]==403
        assert event('event=greet',**{'Content-Type':'application/x-www-form-urlencoded-evil'})[0]==400
        name='Привет 😀 <&>'
        assert event(urllib.parse.urlencode({'event':'greet','name':name}))[::2]==(200,'Hello '+name)
        assert event('event=greet')[2]=='Hello bit'
        assert event('event=greet&event=stop')[0]==400
        assert event('event=missing')[0]==400
        assert event('event=greet&unknown=x')[0]==400
        for bad in ['%','%GG','%00','%FF','%C0%AF','%ED%A0%80','%F4%90%80%80']:
            assert event('event=greet&name='+bad)[0]==400,bad
        assert event('event=fail')[::2]==(500,'Event handler failed')
        # Fragment a request over multiple writes, preserving UTF-8 form bytes.
        form=b'event=greet&name=fragmented'
        head=f'POST /event HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nX-Bit-UI: 1\r\nContent-Type: application/x-www-form-urlencoded\r\nContent-Length: {len(form)}\r\n\r\n'.encode()
        with socket.create_connection(('127.0.0.1',port),timeout=8) as sock:
            for chunk in [head[:15],head[15:],form[:5],form[5:]]:sock.sendall(chunk)
            result=b''
            while True:
                part=sock.recv(4096)
                if not part:break
                result+=part
            assert result.startswith(b'HTTP/1.1 200 ') and result.endswith(b'Hello fragmented')
        for extra in [b'Content-Length: 1\r\nContent-Length: 1\r\n', b'Transfer-Encoding: chunked\r\n', b'Content-Length: 9000\r\n', b'Bad Name: x\r\n']:
            raw=f'POST /event HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n'.encode()+extra+b'\r\n'
            with socket.create_connection(('127.0.0.1',port),timeout=8) as sock:
                sock.sendall(raw); result=b''
                while True:
                    part=sock.recv(4096)
                    if not part:break
                    result+=part
                assert result.startswith(b'HTTP/1.1 400 '),result
        assert event('event=stop')[::2]==(200,'closed')
        assert process.wait(timeout=10)==0
        with socket.socket() as probe:
            probe.settimeout(1); assert probe.connect_ex(('127.0.0.1',port))!=0
        print('webui live HTTP: Unicode events, origin/host checks, malformed input, recovery and stop passed', flush=True)
    finally:
        if process.poll() is None:process.terminate()
        try:process.wait(timeout=5)
        except subprocess.TimeoutExpired:process.kill();process.wait()
        process.stdout.close();process.stderr.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler', type=Path, required=True)
    p.add_argument('--revision')
    p.add_argument('--stage', choices=['term-hash', 'webui', 'image', 'all'], default='term-hash')
    a = p.parse_args()
    if a.revision and (len(a.revision) != 40 or any(c not in '0123456789abcdef' for c in a.revision)):
        p.error('revision must be a full lowercase commit SHA')
    groups = {'term-hash': ['term-ui', 'hash'], 'webui': ['webui'], 'image': ['image']}
    selected = list(groups) if a.stage == 'all' else [a.stage]
    names = ['test', 'encoding'] + [name for group in selected for name in groups[group]]
    compiler = a.compiler.resolve()
    with tempfile.TemporaryDirectory(prefix='bit more packages ') as tmp:
        work = Path(tmp); origin = ROOT; sha = a.revision or '1'*40
        if a.revision:
            origin = work / 'snapshot'
            for f in run(['git','ls-tree','-r','--name-only',sha,'--','packages'], cwd=ROOT).splitlines():
                dest = origin / f; dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(subprocess.check_output(['git','show',sha+':'+f], cwd=ROOT))
        index = work / 'offline index'; index.mkdir()
        (index / 'names').write_text('\n'.join(names)+'\n')
        for name in names:
            manifest = (origin/'packages'/name/'bit.pkg').read_text()
            version = next(row.split()[1] for row in manifest.splitlines() if row.startswith('version '))
            (index/name).write_text(f'{version} {json.dumps(str(origin))} {sha} packages/{name}\n')
        project = work / 'project with spaces'; project.mkdir()
        env = dict(os.environ, BIT_HOME=str(work/'cache'), BIT_NIBBLE_INDEX=str(index), BIT_PLAIN='1', BIT_NO_UPDATE_CHECK='1')
        for name in names:
            run([compiler,'add',name], cwd=project, env=env)
            for file in ['bit.pkg','lib.bit','README.md','README.ru.md']:
                found = list((work/'cache/nibble'/name).rglob(file))
                assert len(found) == 1 and found[0].read_bytes() == (origin/'packages'/name/file).read_bytes()
        lock = (project/'bit.lock').read_bytes()
        flags = [['--arch','arm64'],['--arch','x86_64']] if platform.system() == 'Darwin' else [[]]
        for target in flags:
            def build(fixture):
                source = project / (fixture+'.bit')
                source.write_text((ROOT/'tests'/(fixture+'.bit')).read_text(encoding='utf-8'), encoding='utf-8')
                binary = work / (fixture+('.exe' if os.name == 'nt' else ''))
                binary.unlink(missing_ok=True)
                run([compiler,'build',source,*target,'-o',binary], cwd=project, env=env)
                return binary
            if 'term-hash' in selected:
                for fixture in ['term_ui_package','hash_package']:
                    output = run([build(fixture)], cwd=project, env=env)
                    assert 'прошло 4, упало 0' in output, output
                    print(f'{fixture}: four suites passed {target}', flush=True)
                session = build('term_ui_session')
                terminal = run([session], cwd=project, env=env, input='q')
                assert '\x1b[?1049h' in terminal and '+------+' in terminal and terminal.endswith('\x1b[?1049l')
                print('term-ui explicit terminal lifecycle and piped key passed', flush=True)
                oracle = build('hash_oracle'); rng = random.Random(152)
                for size in [0,1,2,3,55,56,57,63,64,65,127,128,255,4096]:
                    data = bytes(rng.randrange(256) for _ in range(size))
                    key = bytes(rng.randrange(256) for _ in range(size % 140))
                    got = run([oracle, data.hex(), key.hex()], cwd=project, env=env).splitlines()
                    assert got == [hashlib.sha256(data).hexdigest(), hmac.new(key,data,hashlib.sha256).hexdigest(), f'{zlib.crc32(data):08x}'], (size,got)
                print('SHA-256/HMAC/CRC32: Python oracle and padding/block/key boundaries passed', flush=True)
            if 'webui' in selected:
                output = run([build('webui_package')], cwd=project, env=env)
                assert 'прошло 2, упало 0' in output, output
                webui_network(build('webui_server'), project, env)
            if 'image' in selected:
                output = run([build('image_package')], cwd=project, env=env)
                assert 'прошло 4, упало 0' in output, output
                assert run([build('image_threads')], cwd=project, env=env).strip() == '2'
                exporter = build('image_export')
                for width in [1,2,3,4,5,7]:
                    bmp=project/'image with spaces.bmp'; ppm=project/'image with spaces.ppm'
                    run([exporter,bmp,ppm,width], cwd=project, env=env)
                    raw=bmp.read_bytes(); stride=((width*3+3)//4)*4
                    assert raw[:2]==b'BM' and struct.unpack_from('<I',raw,2)[0]==len(raw)==54+stride*2
                    assert struct.unpack_from('<I',raw,10)[0]==54
                    assert struct.unpack_from('<IiiHHI',raw,14)==(40,width,-2,1,24,0)
                    expected=bytes(c for y in range(2) for x in range(width) for c in [x*31+y,y*97+x,x*7+y])
                    assert ppm.read_bytes()==f'P6\n{width} 2\n255\n'.encode()+expected
                    decoded=bytes(raw[54+y*stride+x*3+c] for y in range(2) for x in range(width) for c in [2,1,0])
                    assert decoded==expected
                    for y in range(2): assert raw[54+y*stride+width*3:54+(y+1)*stride]==bytes(stride-width*3)
                print('image: independent BMP/PPM bytes, top-down rows, padding, colors and concurrent font init passed', flush=True)
        for name in names:
            assert 'Already installed ' in run([compiler,'add',name], cwd=project, env=env)
        assert (project/'bit.lock').read_bytes() == lock
        print('offline manifests, repeated add and stable lock passed', flush=True)


if __name__ == '__main__':
    main()
