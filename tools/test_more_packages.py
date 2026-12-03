#!/usr/bin/env python3
"""Install new packages offline and check native fixtures and independent oracles."""
import argparse
import contextlib
import hashlib
import hmac
import json
import os
from pathlib import Path
import platform
import random
import subprocess
import tempfile
import zlib

ROOT = Path(__file__).resolve().parent.parent


def run(cmd, **kw):
    p = subprocess.run([str(x) for x in cmd], capture_output=True, encoding='utf-8', timeout=120, **kw)
    if p.returncode:
        raise AssertionError(str(cmd) + '\n' + p.stdout + p.stderr)
    return p.stdout.replace('\r\n', '\n')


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
        for name in names:
            assert 'Already installed ' in run([compiler,'add',name], cwd=project, env=env)
        assert (project/'bit.lock').read_bytes() == lock
        print('offline manifests, repeated add and stable lock passed', flush=True)


if __name__ == '__main__':
    main()
