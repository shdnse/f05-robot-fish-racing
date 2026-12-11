# -*- coding: utf-8 -*-
"""restore_best.py —— 把 test-codex2.py 一键还原到"已知最好配置"。

为什么需要：Windows 上杀掉优化器是 TerminateProcess（等价 SIGKILL），
SIGTERM 处理器和 atexit 都不执行，策略文件会被留在半成品候选上。
优化器每接受一个候选就把配置快照写进 `auto/best_params.json`，本脚本负责还原。

用法：
    python restore_best.py            # 从 auto/best_params.json 还原
    python restore_best.py --show     # 只看快照，不改文件
"""
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STRAT = os.path.join(HERE, 'test-codex2.py')
BESTF = os.path.join(HERE, 'auto', 'best_params.json')


LINE_SINGLE = re.compile(r'^(\s*)([A-Z_][A-Z0-9_]*)\s*=\s*([^\s#]+)(.*)$')
LINE_TUPLE = re.compile(r'^(\s*)([A-Z_][A-Z0-9_]*(?:\s*,\s*[A-Z_][A-Z0-9_]*)+)'
                        r'\s*=\s*([^#\n]*?)\s*(#.*)?$')


def set_const(name, value):
    """改写常量（行级；元组里**任意位置**的那一项都能改）：

        NAME = v
        A, B, C = v1, v2, v3

    ⚠️ 2026-09-29 修的坑：旧版第二条正则 `^NAME\\s*,\\s*[^=\\n]*?=` 只认元组**首项**，
    而策略文件里是

        PATH_A, PATH_R2 = 290.0, 180.0
        PATH_B, PATH_R3 = 330.0, 155.0

    ⇒ `PATH_R2` / `PATH_B` / `PATH_R3` 全部匹配不到、被静默跳过。
    也就是说 `python restore_best.py` 从来没有真正把"过渡几何"还原回去过 ——
    强杀优化器后策略文件里那两个数会留在半成品候选上，非常阴险。返回改了几处。
    """
    lines = io.open(STRAT, encoding='utf-8').read().split('\n')
    val = repr(float(value))
    for i, ln in enumerate(lines):              # ① 单独赋值行
        m = LINE_SINGLE.match(ln)
        if m and m.group(2) == name:
            lines[i] = '%s%s = %s%s' % (m.group(1), name, val, m.group(4))
            io.open(STRAT, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
            return 1
    for i, ln in enumerate(lines):              # ② 元组赋值行（任意位置）
        m = LINE_TUPLE.match(ln)
        if not m:
            continue
        names = [x.strip() for x in m.group(2).split(',')]
        if name not in names:
            continue
        vals = [x.strip() for x in m.group(3).split(',')]
        if len(vals) != len(names):
            continue
        vals[names.index(name)] = val
        lines[i] = '%s%s = %s%s' % (m.group(1), m.group(2), ', '.join(vals),
                                    (' ' + m.group(4)) if m.group(4) else '')
        io.open(STRAT, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
        return 1
    return 0


def main():
    if not os.path.exists(BESTF):
        print('没有 %s，无法还原' % BESTF)
        return 1
    d = json.load(io.open(BESTF, encoding='utf-8'))
    print('最好配置快照 %s:' % BESTF)
    for k in sorted(d):
        print('   %-18s %s' % (k, d[k]))
    if '--show' in sys.argv:
        return 0
    for k, v in d.items():
        if not set_const(k, v):
            print('   ⚠️  %s 改写失败（常量名不在文件里？）' % k)
    print('已还原到 %s' % os.path.basename(STRAT))
    r = subprocess.run([sys.executable, os.path.join(HERE, 'smokecheck.py')],
                       cwd=HERE, capture_output=True, text=True)
    ok = 'SMOKE PASS' in ((r.stdout or '') + (r.stderr or ''))
    print('smokecheck:', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
