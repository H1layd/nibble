#!/usr/bin/env python3
"""Exercise standard packages directly and through a temporary offline index."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent


def run(command, *, cwd=ROOT, env=None, code=0, timeout=90):
    result = subprocess.run([str(x) for x in command], cwd=cwd, env=env,
        capture_output=True, encoding='utf-8', errors='strict', timeout=timeout)
    if result.returncode != code:
        raise AssertionError(f'{command}: expected exit {code}, got {result.returncode}\n{result.stdout}{result.stderr}')
    return result.stdout


def fixtures(compiler, work, flags):
    rejected = run([compiler, 'build', ROOT / 'tests/test_callbacks_invalid.bit', *flags,
                    '-o', work / 'invalid'], code=1)
    assert 'in an array of fn:' in rejected and 'expected fn:' in rejected, rejected
    print('callback contract: void callback rejected at build time', flush=True)
    for name, code, summary in [('test_import', 0, 'imported test'), ('test_empty', 0, 'прошло 0, упало 0'), ('test_package', 0, 'прошло 15, упало 0'),
                                ('test_failures', 1, 'прошло 1, упало 8'),
                                ('test_runner_guards', 1, 'прошло 0, упало 2'),
                                ('test_many', 0, 'прошло 10000, упало 0')]:
        binary = work / (name + ('.exe' if os.name == 'nt' else ''))
        run([compiler, 'build', ROOT / f'tests/{name}.bit', *flags, '-o', binary])
        output = run([binary], code=code)
        assert summary in output, output[-1000:]
        if name == 'test_package':
            lines = output.splitlines()
            assert lines.index('[PASS] order first') < lines.index('[PASS] order last')
            assert 'прошло 1, упало 0' in lines and lines[-1] == 'прошло 0, упало 0'
        if name == 'test_failures':
            assert '[FAIL] eq: ожидалось <2>, получено <1>' in output
            assert '[FAIL] returned false: ожидалось <true>, получено <false>' in output
            assert '[FAIL] unexpected error: unexpected failure' in output
            assert '[PASS] continues after errors' in output
        if name == 'test_many':
            assert output.splitlines()[:2] == ['[PASS] case-0', '[PASS] case-1']
            assert output.splitlines()[-2:] == ['[PASS] case-9999', summary]
        print(f'{name}: exit {code}, report and execution order checked', flush=True)


def offline(compiler, work, revision):
    index = work / 'offline index'
    index.mkdir()
    (index / 'names').write_text('test\n', encoding='utf-8')
    # Native local sources intentionally need no published GitHub repository.
    package_root = ROOT
    if revision:
        package_root = work / 'committed source'
        names = run(['git', 'ls-tree', '-r', '--name-only', revision, '--', 'packages/test']).splitlines()
        assert names, 'package is missing from the requested commit'
        for name in names:
            path = package_root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            content = subprocess.check_output(['git', 'show', revision + ':' + name], cwd=ROOT)
            path.write_bytes(content)
    source = json.dumps(str(package_root), ensure_ascii=False)
    sha = revision or '1' * 40
    (index / 'test').write_text('0.1.1 ' + source + ' ' + sha + ' packages/test\n', encoding='utf-8')
    project = work / 'project space'
    nested = project / 'nested'
    nested.mkdir(parents=True)
    env = dict(os.environ, BIT_HOME=str(work / 'package cache'), BIT_NIBBLE_INDEX=str(index), BIT_PLAIN="1", BIT_NO_UPDATE_CHECK="1")
    assert run([compiler, 'search'], cwd=project, env=env).strip() == 'test 0.1.1'
    assert 'Installed test@0.1.1' in run([compiler, 'add', 'test'], cwd=project, env=env)
    locked = (project / 'bit.lock').read_text(encoding='utf-8')
    assert 'test 0.1.1' in locked
    cached = list((work / 'package cache').rglob('lib.bit'))
    assert len(cached) == 1 and cached[0].read_bytes() == (ROOT / 'packages/test/lib.bit').read_bytes()
    for filename in ['README.md', 'README.ru.md']:
        assert (cached[0].parent / filename).is_file()
    source = nested / 'suite.bit'
    source.write_text('use test;\nhost {\n do(test.add("offline", () -> test.eq(42, 42)));\n do(test.run());\n}\n', encoding='utf-8')
    binary = work / ('offline.exe' if os.name == 'nt' else 'offline')
    run([compiler, 'build', source, '-o', binary], cwd=nested, env=env)
    assert run([binary], env=env).splitlines() == ['[PASS] offline', 'прошло 1, упало 0']
    source.write_text('use test;\nhost { do(test.add("offline failure", () -> test.eq("a", "b"))); do(test.run()); }\n', encoding='utf-8')
    run([compiler, 'build', source, '-o', binary], cwd=nested, env=env)
    assert 'offline failure: ожидалось <b>, получено <a>' in run([binary], code=1)
    assert (project / 'bit.lock').read_text(encoding='utf-8') == locked
    print('offline index: search, install, nested project, pass/fail and lock stability checked', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', type=Path, required=True)
    parser.add_argument('--revision', help='verify the package files from a full local commit SHA')
    args = parser.parse_args()
    if args.revision and not re.fullmatch(r'[0-9a-f]{40}', args.revision):
        parser.error('revision must be a full lowercase commit SHA')
    compiler = args.compiler.resolve()
    with tempfile.TemporaryDirectory(prefix='bit standard packages ') as name:
        work = Path(name)
        arches = ['arm64', 'x86_64'] if platform.system() == 'Darwin' and platform.machine() == 'arm64' else [None]
        for arch in arches:
            flags = ['--arch', arch] if arch else []
            fixtures(compiler, work, flags)
        offline(compiler, work, args.revision)


if __name__ == '__main__':
    main()
