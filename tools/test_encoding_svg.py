#!/usr/bin/env python3
"""Install encoding/svg/test offline, check native results and exact package snapshots."""
import argparse
import base64
import json
import os
from pathlib import Path
import platform
import random
import subprocess
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent


def run(command, **kw):
    p = subprocess.run([str(x) for x in command], capture_output=True, encoding='utf-8', timeout=90, **kw)
    if p.returncode:
        raise AssertionError(str(command) + '\n' + p.stdout + p.stderr)
    return p.stdout.replace('\r\n', '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', type=Path, required=True)
    parser.add_argument('--revision', help='install files from this local commit, not the working tree')
    a = parser.parse_args()
    if a.revision and (len(a.revision) != 40 or any(c not in '0123456789abcdef' for c in a.revision)):
        parser.error('revision must be a full lowercase commit SHA')
    compiler = a.compiler.resolve()
    with tempfile.TemporaryDirectory(prefix='bit encoding svg offline ') as name:
        work = Path(name)
        origin = ROOT
        sha = a.revision or '1' * 40
        if a.revision:
            origin = work / 'snapshot'
            for f in run(['git', 'ls-tree', '-r', '--name-only', sha, '--', 'packages'], cwd=ROOT).splitlines():
                target = origin / f
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(subprocess.check_output(['git', 'show', sha + ':' + f], cwd=ROOT))
        index = work / 'offline index'; index.mkdir()
        names = ['test', 'encoding', 'svg']
        (index / 'names').write_text('\n'.join(names) + '\n')
        for package in names:
            manifest = (origin / 'packages' / package / 'bit.pkg').read_text()
            version = next(row.split()[1] for row in manifest.splitlines() if row.startswith('version '))
            (index / package).write_text(f'{version} {json.dumps(str(origin))} {sha} packages/{package}\n')
        project = work / 'project with spaces'; project.mkdir()
        env = dict(os.environ, BIT_HOME=str(work / 'cache'), BIT_NIBBLE_INDEX=str(index), BIT_PLAIN='1', BIT_NO_UPDATE_CHECK='1')
        for package in names:
            run([compiler, 'add', package], cwd=project, env=env)
            for filename in ['bit.pkg', 'lib.bit', 'README.md', 'README.ru.md']:
                cached = list((work / 'cache' / 'nibble' / package).rglob(filename))
                assert len(cached) == 1, (package, filename)
                assert cached[0].read_bytes() == (origin / 'packages' / package / filename).read_bytes()
        lock = (project / 'bit.lock').read_bytes()
        for package in ['encoding', 'svg']:
            assert 'Already installed ' + package + '@0.1.0' in run([compiler, 'add', package], cwd=project, env=env)
        flags = [['--arch', 'arm64'], ['--arch', 'x86_64']] if platform.system() == 'Darwin' else [[]]
        for target in flags:
            def build(fixture):
                source = project / (fixture + '.bit')
                source.write_text((ROOT / 'tests' / (fixture + '.bit')).read_text(encoding='utf-8'), encoding='utf-8')
                binary = work / (fixture + ('.exe' if os.name == 'nt' else ''))
                # Avoid overwriting an executable inode already cached by macOS.
                binary.unlink(missing_ok=True)
                run([compiler, 'build', source, *target, '-o', binary], cwd=project, env=env)
                return binary
            for fixture in ['encoding_package', 'svg_package']:
                output = run([build(fixture)], cwd=project, env=env)
                assert 'прошло 4, упало 0' in output, output
                print(f'{fixture}: four suites passed {target}', flush=True)
            oracle = build('encoding_oracle')
            rng = random.Random(152)
            samples = [b'', bytes(range(256)), 'Привет 😀'.encode(), *[bytes(rng.randrange(256) for _ in range(n)) for n in [1, 2, 3, 4, 5, 6, 31, 32, 63, 64, 255, 511, 4096]]]
            for data in samples:
                output = run([oracle, data.hex()], cwd=project, env=env).splitlines()
                assert output == [base64.b64encode(data).decode(), data.hex()], (len(data), output)
            print('Base64/hex: Python oracle, all bytes, UTF-8 and 13 boundary lengths passed', flush=True)
            image = project / 'drawing with spaces.svg'
            output = run([build('svg_export'), image], cwd=project, env=env)
            xml = image.read_bytes()
            assert output.strip() == xml.decode().strip()
            tree = ET.fromstring(xml)
            ns = '{http://www.w3.org/2000/svg}'
            assert tree.tag == ns + 'svg' and tree.attrib['viewBox'] == '0 0 320 120'
            assert tree.attrib['width'] == '320' and tree.attrib['height'] == '120'
            assert [c.tag for c in tree] == [ns+x for x in ['rect', 'circle', 'line', 'text']]
            assert tree[0].attrib['fill'] == '#18202a' and tree[0].attrib['x'] == '-2'
            assert abs(float(tree[1].attrib['fill-opacity']) - 128 / 255) < 0.000001
            assert tree[2].attrib['stroke'] == '#00ff00' and tree[2].attrib['stroke-width'] == '2'
            assert tree[3].text == 'Привет 😀 <&>"\''
            print('SVG: saved XML, namespace, geometry, alpha and escaped UTF-8 passed', flush=True)
        assert (project / 'bit.lock').read_bytes() == lock
        print('offline manifests, repeated add and stable lock passed', flush=True)


if __name__ == '__main__':
    main()
