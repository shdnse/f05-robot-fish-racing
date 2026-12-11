# -*- coding: utf-8 -*-
"""
optimizer.py —— 真机自主调参循环（F05 科目一 障碍竞速）v3

为什么必须用真机：`tune_fish.py` 是离线物理模型调参器，结论已被实机推翻
（见 test-codex2-15s版(实机已证伪).py）。本脚本只以**仿真器跑出的官方成绩**为准。

★ v3 的核心修正：**目标函数从"中位数"改为"最优单局"**
   规则原文：「比赛平台记录比赛用时，并按照比赛时长升序进行排序」⇒ 排位赛看的是
   最好成绩，不是平均。而实测成绩分布是**右偏**的：大多数局 16.3~17.0s，
   偶尔蹦到 18~23s（碰撞导致）。所以"中位数更低"不代表"能跑出的最好成绩更低"。
   新判定：`最优单局`改善 >0.15s  且  `中位数`不劣于基线 +0.35s（安全网）。
   （决策依据见 .workbuddy/memory/2026-09-29.md 的"自主调参 v1/v2 结果"。）

每个候选的流程：
    1) 备份 test-codex2.py（回滚点 = 当前最好配置）
    2) 改写候选里列出的每个参数（支持 `NAME = v` 与元组 `NAME, X = v, a` 两种写法）
    3) 跑 smokecheck.py —— 不过就立刻回滚（防 NameError 那种整局空跑）
    4) autorun.py N 局，取 最优单局 / 中位数 / 每局明细
    5) 按上面的双条件判定：保留或回滚
    6) 追加到 auto/optimizer_log.txt

用法：python optimizer.py [每候选局数]
"""
import atexit
import io
import os
import re
import shutil
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STRAT = os.path.join(HERE, 'test-codex2.py')
AUTO = os.path.join(HERE, 'auto')
LOGF = os.path.join(AUTO, 'optimizer_log.txt')
BASE_BAK = os.path.join(AUTO, 'test-codex2.optimizer_base.bak')
PY = sys.executable


def _restore(_signum=None, _frame=None):
    """被 kill / Ctrl-C 时也必须把策略文件还原到"当前最好配置"。

    2026-09-29 踩过：v2 在候选 A21+R180 中途被 TaskStop 强杀，atexit 不执行，
    test-codex2.py 被留在 ORBIT_R_GUIDE=180 的半成品状态。信号处理堵住这个洞。
    """
    try:
        if os.path.exists(BASE_BAK):
            shutil.copy2(BASE_BAK, STRAT)
            sys.stderr.write('[optimizer] 已还原 %s\n' % os.path.basename(STRAT))
    finally:
        os._exit(1)


for _s in (signal.SIGTERM, signal.SIGINT):
    try:
        signal.signal(_s, _restore)
    except (ValueError, OSError):
        pass

# ---------------------------------------------------------------- 候选清单
# (标签, {参数: 值, ...}, 理由)
CANDIDATES = [
    # 基线 = A24+FO20+R190（最优单局 15.88s）。围绕它做精细组合。
    ('A24+FO20+R180', {'TAIL_AMP': 24.0, 'FORCE_ORBIT': 20.0, 'ORBIT_R_GUIDE': 180.0},
     'A21 时 R180 给了最稳中位 16.46，配 A24 试'),
    ('A24+FO20+R185', {'TAIL_AMP': 24.0, 'FORCE_ORBIT': 20.0, 'ORBIT_R_GUIDE': 185.0},
     '半径收半档'),
    ('A26+FO20', {'TAIL_AMP': 26.0, 'FORCE_ORBIT': 20.0}, '尾幅 24 与 28 之间取 26'),
    ('A22+FO20', {'TAIL_AMP': 22.0, 'FORCE_ORBIT': 20.0}, '尾幅往回取 22'),
    ('A24+FO16', {'TAIL_AMP': 24.0, 'FORCE_ORBIT': 16.0}, '绕柱推力再降'),
    ('A24+FO20+CR24', {'TAIL_AMP': 24.0, 'FORCE_ORBIT': 20.0, 'FORCE_CRUISE': 24.0},
     'CRUISE24 单独测出过 15.93，叠加试'),
    ('A24+FO20+LA120', {'TAIL_AMP': 24.0, 'FORCE_ORBIT': 20.0, 'ORBIT_LOOKAHEAD': 120.0},
     '加长绕柱前瞻，试引导更平滑'),
    ('A24+FO20+R180+CR24', {'TAIL_AMP': 24.0, 'FORCE_ORBIT': 20.0,
                            'ORBIT_R_GUIDE': 180.0, 'FORCE_CRUISE': 24.0},
     '四项叠加'),
]

RUNS_DEFAULT = 5
TIMEOUT = 75
GAP = 0.15          # 最优单局至少要改善这么多
SLACK = 0.35        # 中位数允许比基线差这么多（安全网）


def sh(cmd, timeout=1800):
    return subprocess.run(cmd, cwd=HERE, capture_output=True, text=True,
                          timeout=timeout, shell=False)


def set_const(name, value):
    """改写 `^NAME = v` 或元组形式 `^NAME, X, Y = v, a, b`。返回改了几处。"""
    s = io.open(STRAT, encoding='utf-8').read()
    val = repr(float(value))
    for pat in (re.compile(r'^(%s\s*=\s*)([^\s#\n]+)' % re.escape(name), re.M),
                re.compile(r'^(%s\s*,\s*[^=\n]*?=\s*)([^\s,#\n]+)' % re.escape(name), re.M)):
        new, cnt = pat.subn(lambda m: m.group(1) + val, s)
        if cnt:
            io.open(STRAT, 'w', encoding='utf-8', newline='').write(new)
            return cnt
    return 0


def smoke():
    return sh([PY, 'smokecheck.py'], timeout=300).returncode == 0


# 需要跟踪/还原的参数（YAW_KP 在元组行里，单独处理）
TRACKED = ['ORBIT_R_GUIDE', 'TAIL_AMP', 'FORCE_ORBIT', 'FORCE_CRUISE',
           'TAIL_FREQ', 'ORBIT_LOOKAHEAD']
BESTF = os.path.join(AUTO, 'best_params.json')


def snapshot():
    """把当前 test-codex2.py 的参数快照写入 auto/best_params.json。

    为什么需要：Windows 上 `TaskStop`/`kill` 是 TerminateProcess（等价 SIGKILL），
    Python 的 SIGTERM 处理器和 atexit **都不会执行** ⇒ 强杀会把策略文件留在
    半成品候选上（2026-09-29 实测踩过两次）。所以每接受一个候选就把"最好配置"
    落盘，事后用 `python restore_best.py` 一键还原。
    """
    import json
    s = io.open(STRAT, encoding='utf-8').read()
    d = {}
    for name in TRACKED:
        m = re.search(r'^%s\s*=\s*([^\s#\n]+)' % re.escape(name), s, re.M)
        if m:
            d[name] = float(m.group(1))
    m = re.search(r'^YAW_KP\s*,\s*[^=\n]*?=\s*([^\s,#\n]+)', s, re.M)
    if m:
        d['YAW_KP'] = float(m.group(1))
    io.open(BESTF, 'w', encoding='utf-8').write(json.dumps(d, indent=2, sort_keys=True))
    return d


def batch(tag, n):
    """跑 n 局真机，返回 (中位数, 最优单局, 原始输出)。"""
    r = sh([PY, 'autorun.py', str(n), str(TIMEOUT), tag], timeout=TIMEOUT * n + 300)
    txt = (r.stdout or '') + (r.stderr or '')
    p = os.path.join(AUTO, 'run_%s_console.log' % tag)
    if os.path.exists(p):
        txt = io.open(p, encoding='utf-8', errors='replace').read() or txt
    times = []
    for m in re.finditer(r'\[(\w+)\]\s+官方\s+([\d.]+)s', txt):
        times.append(float(m.group(2)))
    if not times:
        return None, None, txt
    times.sort()
    med = times[len(times) // 2] if len(times) % 2 else \
        0.5 * (times[len(times) // 2 - 1] + times[len(times) // 2])
    return med, times[0], txt


def detail(txt):
    out = []
    for m in re.finditer(r'间隙\s+(-?[\d.]+)\s+\(负\s+(\d+)\s+帧\).*?r1\s+(\d+)\s+r3\s+(\d+).*?巡速\s+(\d+)',
                         txt, re.S):
        out.append('间隙%s 负%s帧 r1=%s r3=%s 巡速%s' % m.groups())
    return out


def all_times(txt):
    return sorted(float(m.group(2))
                  for m in re.finditer(r'\[(\w+)\]\s+官方\s+([\d.]+)s', txt))


def main():
    n_runs = next((int(a) for a in sys.argv[1:] if a.isdigit()), RUNS_DEFAULT)
    if not os.path.isdir(AUTO):
        os.makedirs(AUTO)
    base_bak = BASE_BAK
    if not os.path.exists(base_bak):
        shutil.copy2(STRAT, base_bak)
    atexit.register(lambda: (shutil.copy2(base_bak, STRAT)
                             if os.path.exists(base_bak) else None))
    log = io.open(LOGF, 'a', encoding='utf-8')

    def w(s):
        log.write(s + '\n')
        log.flush()

    w('\n===== optimizer v3 启动 %s  每候选 %d 局（目标=最优单局）====='
      % (time.strftime('%Y-%m-%d %H:%M:%S'), n_runs))
    print('[base] 测当前配置 ...', flush=True)
    med, mn, txt = batch('base' + str(int(time.time()) % 10000), n_runs)
    base_med = med
    if mn is not None:
        best_min = mn
        w('[base] 最优 %.2fs  中位 %.2fs  %s' % (mn, med, all_times(txt)))
    else:
        best_min = None
        w('[base] 无有效成绩')
    print('[base] 最优 %s 中位 %s' % (best_min, base_med), flush=True)

    for i, (label, params, why) in enumerate(CANDIDATES, 1):
        shutil.copy2(STRAT, base_bak)
        ok = True
        for k, v in params.items():
            if not set_const(k, v):
                w('[%s] %s 改写失败，跳过' % (label, k))
                ok = False
                break
        if not ok:
            shutil.copy2(base_bak, STRAT)
            continue
        if not smoke():
            w('[%s] %s 冒烟失败，回滚' % (label, params))
            shutil.copy2(base_bak, STRAT)
            continue
        print('[%s] %s（%s）' % (label, params, why), flush=True)
        med, mn, txt = batch('q%d' % i, n_runs)
        w('[%-14s] 最优 %-6s 中位 %-6s  %s'
          % (label, ('%.2f' % mn) if mn else '无效',
             ('%.2f' % med) if med else '无效', all_times(txt)))
        for d in detail(txt):
            w('      ' + d)
        better = (mn is not None and best_min is not None
                  and mn < best_min - GAP and med <= base_med + SLACK)
        if mn is not None and best_min is None:
            better = True
        if better:
            best_min = mn
            base_med = med           # 中位数安全网跟着走
            shutil.copy2(STRAT, base_bak)
            snap = snapshot()        # 落盘"最好配置"，供强杀后 restore_best.py 还原
            w('   ↑ 新最好最优单局 %.2fs（%s）  %s' % (mn, label, snap))
            print('   ↑ 最优 %.2f 中位 %.2f' % (mn, med), flush=True)
        else:
            shutil.copy2(base_bak, STRAT)
            w('   ↓ 未改善，回滚')
            print('   ↓ 最优 %s 中位 %s' % (mn, med), flush=True)
    w('===== 结束：最优单局 %.2fs =====' % (best_min or -1))
    log.close()
    print('=== 最优单局 %.2fs ===' % (best_min or -1), flush=True)


if __name__ == '__main__':
    main()
