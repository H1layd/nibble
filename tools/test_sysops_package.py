#!/usr/bin/env python3
"""Install sysops offline, check the cached files and run its ten suites."""
import argparse
import json
import os
import platform
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent
NAMES = ['test', 'sysops']
FILES = ['bit.pkg', 'lib.bit', 'README.md', 'README.ru.md',
         'examples/agent.bit', 'examples/deploy.bit', 'examples/inventory.bit',
         'examples/console.bit']


def run(cmd, **kw):
    p = subprocess.run([str(x) for x in cmd], capture_output=True, encoding='utf-8', timeout=180, **kw)
    if p.returncode:
        raise AssertionError(str(cmd) + '\n' + p.stdout + p.stderr)
    return p.stdout.replace('\r\n', '\n')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler', type=Path, required=True)
    p.add_argument('--revision')
    args = p.parse_args()
    if args.revision and (len(args.revision) != 40 or any(c not in '0123456789abcdef' for c in args.revision)):
        p.error('revision must be a full lowercase commit SHA')
    compiler = args.compiler.resolve()
    with tempfile.TemporaryDirectory(prefix='bit sysops package ') as tmp:
        work = Path(tmp)
        origin = ROOT
        sha = args.revision or '1' * 40
        if args.revision:
            origin = work / 'snapshot'
            for f in run(['git', 'ls-tree', '-r', '--name-only', sha, '--', 'packages'], cwd=ROOT).splitlines():
                dest = origin / f
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(subprocess.check_output(['git', 'show', sha + ':' + f], cwd=ROOT))
        index = work / 'offline index'
        index.mkdir()
        (index / 'names').write_text('\n'.join(NAMES) + '\n')
        for name in NAMES:
            manifest = (origin / 'packages' / name / 'bit.pkg').read_text()
            version = next(row.split()[1] for row in manifest.splitlines() if row.startswith('version '))
            (index / name).write_text(f'{version} {json.dumps(str(origin))} {sha} packages/{name}\n')
        project = work / 'project with spaces'
        project.mkdir()
        env = dict(os.environ, BIT_HOME=str(work / 'cache'), BIT_NIBBLE_INDEX=str(index),
                   BIT_PLAIN='1', BIT_NO_UPDATE_CHECK='1')
        for name in NAMES:
            run([compiler, 'add', name], cwd=project, env=env)
        for file in FILES:
            found = list((work / 'cache/nibble/sysops').rglob(file))
            assert len(found) == 1, file
            assert found[0].read_bytes() == (origin / 'packages/sysops' / file).read_bytes(), file
        lock = (project / 'bit.lock').read_bytes()

        flags = [['--arch', 'arm64'], ['--arch', 'x86_64']] if platform.system() == 'Darwin' else [[]]
        for target in flags:
            suite = project / 'sysops_package.bit'
            suite.write_text((ROOT / 'tests/sysops_package.bit').read_text(encoding='utf-8'), encoding='utf-8')
            binary = work / ('sysops_package' + ('.exe' if os.name == 'nt' else ''))
            binary.unlink(missing_ok=True)
            run([compiler, 'build', suite, *target, '-o', binary], cwd=project, env=env)
            output = run([binary], cwd=project, env=env)
            assert 'прошло 10, упало 0' in output, output
            for example in ['agent', 'deploy', 'inventory', 'console']:
                source = project / (example + '.bit')
                source.write_text((ROOT / 'packages/sysops/examples' / (example + '.bit')).read_text(encoding='utf-8'),
                                  encoding='utf-8')
                run([compiler, 'build', source, *target, '-o', work / (example + '.bin')], cwd=project, env=env)
            print(f'sysops: ten suites and four examples passed {target or ["native"]}', flush=True)

        for name in NAMES:
            assert 'Already installed ' in run([compiler, 'add', name], cwd=project, env=env)
        assert (project / 'bit.lock').read_bytes() == lock
        print('offline manifests, repeated add and stable lock passed', flush=True)


if __name__ == '__main__':
    main()
