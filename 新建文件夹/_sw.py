# -*- coding: utf-8 -*-
"""_sw.py —— workspace 版扫描驱动（改 test-codex2.py -> smokecheck -> deploy -> _autorun.py）。

与 _sweep.py 的差别：
  1) 执行器用 workspace 的 _autorun.py（日志/档案/成绩都在本地，仿真器当前加载的就是
     workspace 里的 test-codex2.py，日志按 __file__ 落在 workspace/runs）。
  2) 可选 --vg 额外过 verify_guide.py（改引导几何时用）。

用法：
  python _sw.py NAME=VALUE [NAME=VALUE ...] -- N [TIMEOUT] [TAG] [--vg]
例：
  python _sw.py ORBIT_R_GUIDE=150 ORBIT_R_GUIDE_1=150 -- 8 40 rg150
"""
import io, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'test-codex2.py')
PY = sys.executable
DEPLOY = os.path.join(HERE, '_deploy.py')
RUNNER = os.path.join(HERE, '_autorun3.py')


def patch(sets):
    src = io.open(SRC, encoding='utf-8').read()
    for name, val in sets:
        pat = re.compile(r'^(%s\s*=\s*)([-0-9.]+)' % re.escape(name), re.M)

        def repl(m):
            old, v = m.group(2), val
            if '.' in old and '.' not in v:      # 保留原小数字面风格，避免无意义改 md5
                v = v + '.0'
            return m.group(1) + v

        new, cnt = pat.subn(repl, src)
        if cnt == 0:
            print('  [WARN] 未找到常量: %s' % name)
        src = new
        print('  set %s = %s' % (name, val))
    io.open(SRC, 'w', encoding='utf-8').write(src)


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', **kw)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


def main():
    argv = sys.argv[1:]
    want_vg = '--vg' in argv
    argv = [a for a in argv if a != '--vg']
    if '--' in argv:
        i = argv.index('--')
        sets_arg, rest = argv[:i], argv[i + 1:]
    else:
        sets_arg, rest = argv, []
    sets = []
    for a in sets_arg:
        k, v = a.split('=', 1)
        sets.append((k.strip(), v.strip()))
    n = rest[0] if rest else '4'
    to = rest[1] if len(rest) > 1 else '45'
    tag = rest[2] if len(rest) > 2 else 'sw'

    shutil.copy2(SRC, os.path.join(HERE, 'auto', '_sw_%s.py' % tag))
    patch(sets)
    rc, out = run([PY, os.path.join(HERE, 'smokecheck.py')])
    print(out.strip().splitlines()[-1] if out.strip() else '')
    if rc != 0 or 'SMOKE PASS' not in out:
        print('!! SMOKE FAIL —— 已中止，未部署'); return 1
    if want_vg:
        rc2, out2 = run([PY, os.path.join(HERE, 'verify_guide.py')])
        print('verify_guide: ' + (out2.strip().splitlines()[-1] if out2.strip() else '(空)'))
        if rc2 != 0:
            print('!! verify_guide 失败 —— 已中止，未部署'); return 1
    rc, out = run([PY, DEPLOY])
    print(out.strip().replace('\n', ' | '))

    print('=== 跑 %s 局 (tag=%s) ===' % (n, tag))
    rc, out = run([PY, RUNNER, n, to, tag], cwd=HERE)
    sys.stdout.write(out)
    return 0


main()
