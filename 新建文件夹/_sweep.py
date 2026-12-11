# -*- coding: utf-8 -*-
"""_sweep.py —— 单变量参数扫描驱动（改 test-codex2.py -> smokecheck -> deploy -> autorun2）。

用法：
  python _sweep.py NAME=VALUE [NAME=VALUE ...] -- N [TIMEOUT] [TAG]
例：
  python _sweep.py TAIL_FREQ=3.6 -- 4 60 tf36
  python _sweep.py ORBIT_YAW_GAIN=1.0 FORCE_CRUISE=50 -- 4 60 fc50

只改「形如  NAME = 123.0   # ...」的顶层常量行；改完先备份到 auto/_sweep_<tag>.py。
"""
import io, os, re, shutil, subprocess, sys, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'test-codex2.py')
PY = sys.executable
DEPLOY = os.path.join(HERE, '_deploy.py')


def patch(sets):
    src = io.open(SRC, encoding='utf-8').read()
    for name, val in sets:
        pat = re.compile(r'^(%s\s*=\s*)[-0-9.]+' % re.escape(name), re.M)
        new, cnt = pat.subn(lambda m: m.group(1) + val, src)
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
    to = rest[1] if len(rest) > 1 else '60'
    tag = rest[2] if len(rest) > 2 else 'sw'

    shutil.copy2(SRC, os.path.join(HERE, 'auto', '_sweep_%s.py' % tag))
    patch(sets)
    rc, out = run([PY, os.path.join(HERE, 'smokecheck.py')])
    print(out.strip().splitlines()[-1] if out.strip() else '')
    if rc != 0 or 'SMOKE PASS' not in out:
        print('!! SMOKE FAIL —— 已中止，未部署'); return 1
    rc, out = run([PY, DEPLOY])
    print(out.strip().replace('\n', ' | '))

    OPT = r'C:\Users\Administrator\Desktop\最优'
    print('=== 跑 %s 局 (tag=%s) ===' % (n, tag))
    rc, out = run([PY, os.path.join(OPT, 'autorun2.py'), n, to, tag], cwd=OPT)
    sys.stdout.write(out)
    return 0


main()
