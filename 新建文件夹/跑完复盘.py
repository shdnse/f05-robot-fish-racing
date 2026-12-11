# -*- coding: utf-8 -*-
"""
跑完复盘.py —— 实机跑完一次后，一条命令看完结果。

用法（在项目目录下）：
    python 跑完复盘.py            # 官方成绩 + 最近一次跑次的逐段诊断
    python 跑完复盘.py 5          # 官方成绩只看最近 5 次
    python 跑完复盘.py all        # 把 runs/ 里每次跑的指标列成一张表横向对比

数据来源（两处，缺一不可）：
  1) Scripts/project1.csv  —— 仿真器官方成绩表（权威）。脚本名超过 9 字符会被截断，
     test-codex2.py 在表里记为 test-code / test-code。
  2) runs/fish_run_log_<时间戳>.csv —— test-codex2.py 自己写的 32 列明细档案
     （项目根目录的 fish_run_log.csv 是最新一次的副本，每次开跑都会被覆盖）。
"""
import csv
import glob
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCORE = os.path.join(HERE, 'Scripts', 'project1.csv')
LOGDIR = os.path.join(HERE, 'runs')
LATEST = os.path.join(HERE, 'fish_run_log.csv')

OBS1 = (-750.0, 0.0)
OBS3 = (750.0, 0.0)
TARGET_Z = 340.0


# ============================== 一、官方成绩表 ==============================

def show_score(n=8):
    print('=' * 78)
    print('【1】仿真器官方成绩表  Scripts/project1.csv（权威）')
    print('=' * 78)
    if not os.path.exists(SCORE):
        print('  找不到成绩表：', SCORE)
        return
    rows = []
    with open(SCORE, 'r', encoding='utf-8-sig', errors='replace') as f:
        for ln in f:
            # 该 CSV 每一行行首都带 BOM（\ufeff），必须逐字段剥掉，否则匹配不上脚本名
            parts = [p.strip().lstrip('\ufeff').strip() for p in ln.split(',')]
            if len(parts) >= 2 and parts[0]:
                rows.append(parts)

    def secs(t):
        if ':' not in t:
            return None
        try:
            mm, ss = t.split(':')
            return int(mm) * 60 + float(ss)
        except Exception:
            return None

    for tag, pref in (('我方 test-code*', 'test-code'), ('参考 test.py', 'test.py')):
        sel = [r for r in rows if r[0].startswith(pref)]
        ok = [secs(r[1]) for r in sel]
        ok = [v for v in ok if v is not None]
        line = '  %-16s 记录 %3d 条' % (tag, len(sel))
        if ok:
            line += '  有效 %3d 次  最好 %5.2fs  中位 %5.2fs  最近 %5.2fs' % (
                len(ok), min(ok), sorted(ok)[len(ok) // 2], ok[-1])
        print(line)
    mine = [r for r in rows if r[0].startswith('test-code')]
    print('  --- 我方最近 %d 次 ---' % n)
    for r in mine[-n:]:
        print('    %-12s %-10s %s %s' % (r[0], r[1],
                                         r[2] if len(r) > 2 else '',
                                         r[3] if len(r) > 3 else ''))


# ============================== 二、日志解析 ==============================

def read_log(path):
    rows = []
    with open(path, 'r', encoding='utf-8-sig', errors='replace') as f:
        for d in csv.DictReader(f):
            rows.append(d)
    return rows


def metrics(rows):
    """把一次跑次的 32 列日志压成一组指标。"""
    def fl(k):
        out = []
        for d in rows:
            try:
                out.append(float(d[k]))
            except Exception:
                out.append(float('nan'))
        return out

    t = fl('t_run')
    x, y, z = fl('x'), fl('y'), fl('z')
    spd, bc = fl('speed'), fl('body_clear')
    lap1, lap3 = fl('lap1'), fl('lap3')
    gp, af = fl('gate_pass'), fl('at_finish')
    wl, wr = fl('wing_l'), fl('wing_r')
    mode = [d['mode'] for d in rows]

    def rad(center, sel):
        rs = [math.hypot(x[i] - center[0], y[i] - center[1])
              for i in range(len(rows)) if mode[i] == 'orbit' and sel(i)]
        rs = sorted(r for r in rs if r > 50.0)
        return (rs[len(rs) // 2] if rs else None), len(rs)

    r1, n1 = rad(OBS1, lambda i: x[i] < 0)
    r3, n3 = rad(OBS3, lambda i: x[i] >= 0)
    good = [s for s in spd if s > 1.0]
    return dict(
        n=len(rows), T=t[-1] if t else 0.0,
        zmin=min(z), zmax=max(z),
        drift=max(abs(min(z) - TARGET_Z), abs(max(z) - TARGET_Z)),
        clear=min(bc), nb=len(bc),
        vmed=(sorted(good)[len(good) // 2] if good else 0.0),
        vmean=(sum(good) / len(good) if good else 0.0),
        lap1=abs(lap1[-1]), lap3=abs(lap3[-1]),
        gate=int(gp[-1]), fin=af[-1] > 0.5,
        r1=r1, r3=r3, n1=n1, n3=n3,
        diff=max(abs(a - b) for a, b in zip(wl, wr)) if wl else 0.0,
        modes=mode, t=t, x=x, y=y, z=z, spd=spd, bc=bc)


def analyze_log(path, detail=True):
    print()
    print('=' * 78)
    label = os.path.basename(path)
    print('【2】逐段诊断  %s' % label)
    print('=' * 78)
    if not os.path.exists(path):
        print('  找不到日志：', path)
        return None
    rows = read_log(path)
    if len(rows) < 20:
        print('  日志只有 %d 行数据 —— 本次多半没跑起来（或刚开始就被中断）。' % len(rows))
        return None
    m = metrics(rows)

    print('  总帧数 %d，覆盖 %.2fs（%.0f fps）' % (m['n'], m['T'], m['n'] / max(m['T'], 1e-6)))
    print('  轨迹范围：x %.0f~%.0f  y %.0f~%.0f' % (min(m['x']), max(m['x']),
                                                min(m['y']), max(m['y'])))
    print('  泳层 z：%.2f ~ %.2f（目标 340，最大漂移 %.2fmm）'
          % (m['zmin'], m['zmax'], m['drift']))
    print('  速度：中位 %.0f  均值 %.0f mm/s' % (m['vmed'], m['vmean']))
    print('  左右鳍推力最大差 %.1f（0 = 无差动，不引入滚转）' % m['diff'])
    print('  鱼体最小间隙 %.1fmm（负值=撞柱）' % m['clear'])
    print('  绕障碍1 %.2f 圈（>=1）；绕障碍3 %.2f 圈（>=2）；过门 %d 次；x>=1200 %s'
          % (m['lap1'], m['lap3'], m['gate'], '是' if m['fin'] else '否'))
    if m['r1'] is not None:
        print('  绕障碍1 半径中位 %.0fmm（目标 200，参考脚本 ~220）' % m['r1'])
    if m['r3'] is not None:
        print('  绕障碍3 半径中位 %.0fmm（目标 200，参考脚本 ~220）' % m['r3'])

    if not detail:
        return m

    # ---- 分段 ----
    mode, t = m['modes'], m['t']
    print('  --- 分段耗时 ---')
    i1 = next((i for i in range(len(mode)) if mode[i] == 'orbit'), None)
    i1e = next((i for i in range(len(mode)) if i1 is not None and i > i1
                and mode[i] != 'orbit'), None)
    ig = next((i for i in range(len(mode)) if mode[i] == 'gate'), None)
    ige = next((i for i in range(len(mode)) if ig is not None and i > ig
                and mode[i] != 'gate'), None)
    i3 = next((i for i in range(len(mode)) if i1e is not None and i > i1e
               and mode[i] == 'orbit'), None)
    def pr(name, v):
        print('    %-22s %s' % (name, ('%6.2fs' % v) if v is not None else '   ——  '))
    pr('起跑 -> 障碍1绕柱', t[i1] if i1 is not None else None)
    pr('绕障碍1 用时', (t[i1e] - t[i1]) if (i1 is not None and i1e is not None) else None)
    pr('到过门区', t[ig] if ig is not None else None)
    pr('过门段用时', (t[ige] - t[ig]) if (ig is not None and ige is not None) else None)
    pr('绕障碍3 开始', t[i3] if i3 is not None else None)
    pr('绕障碍3 用时(到日志末)', (t[-1] - t[i3]) if i3 is not None else None)
    pr('总用时(日志末)', t[-1])

    # ---- 掉速段 ----
    spd = m['spd']
    slow = [i for i in range(len(spd)) if 1.0 < spd[i] < 150.0]
    if slow:
        segs, st = [], slow[0]
        for a, b in zip(slow, slow[1:]):
            if b != a + 1:
                segs.append((st, a))
                st = b
        segs.append((st, slow[-1]))
        segs = [s for s in segs if s[1] - s[0] >= 10]
        if segs:
            print('  --- 掉速段（<150mm/s 且 >=10 帧）---')
            for a, b in segs[:6]:
                print('    t=%.2f~%.2f (%.2fs) 位置(%.0f,%.0f) 均速 %.0f 模式 %s'
                      % (t[a], t[b], t[b] - t[a], m['x'][a], m['y'][a],
                         sum(spd[a:b + 1]) / max(1, b - a + 1), mode[a]))

    # ---- 结论 ----
    print('  【结论】')
    print('    %s 碰撞：最小间隙 %.1fmm' % ('✗ 有' if m['clear'] < 0 else '✓ 无', m['clear']))
    print('    %s 泳层：z=340±%.2fmm' % ('✓' if m['drift'] < 8 else '!', m['drift']))
    if m['lap1'] < 0.95:
        print('    ✗ 绕障碍1 不足 1 圈')
    if m['lap3'] < 1.95:
        print('    ✗ 绕障碍3 不足 2 圈（未跑完）')
    for tag, v in (('障碍1', m['r1']), ('障碍3', m['r3'])):
        if v is not None and v > 245:
            print('    ! 绕%s 半径中位 %.0f > 245mm —— 圈偏大，多跑路程' % (tag, v))
    if m['diff'] > 1.0:
        print('    ! 左右鳍推力不对称（最大差 %.1f）—— 会引入滚转/俯仰，注意 z'
              % m['diff'])
    return m


def _stamp(name):
    """runs/fish_run_log_20260928_234902.csv -> 20260928_234902"""
    return name[len('fish_run_log_'):-len('.csv')]


def show_all():
    """把 runs/ 里每次跑的指标列成一张表。"""
    files = sorted(glob.glob(os.path.join(LOGDIR, 'fish_run_log_*.csv')))
    print()
    print('=' * 78)
    print('【3】历史跑次横向对比（runs/ 共 %d 次）' % len(files))
    print('=' * 78)
    if not files:
        print('  runs/ 里还没有档案。注意：档案功能是 2026-09-28 23:51 之后才加的，')
        print('  之前的跑次只有 project1.csv 里的成绩，没有明细。')
        return
    print('  %-16s %7s %8s %8s %8s %7s %7s %6s' %
          ('档案时间', '用时', '最低间隙', 'z漂移', '绕1半径', '绕3半径', '绕1圈', '过门'))
    for fp in files[-20:]:
        rows = read_log(fp)
        if len(rows) < 20:
            print('  %-16s  (只有 %d 行，未跑起来)' % (_stamp(os.path.basename(fp)), len(rows)))
            continue
        m = metrics(rows)
        print('  %-16s %6.2fs %8.1f %8.2f %8s %8s %7.2f %6d' % (
            _stamp(os.path.basename(fp)), m['T'], m['clear'], m['drift'],
            ('%.0f' % m['r1']) if m['r1'] else '-',
            ('%.0f' % m['r3']) if m['r3'] else '-',
            m['lap1'], m['gate']))


def newest_log():
    files = sorted(glob.glob(os.path.join(LOGDIR, 'fish_run_log_*.csv')))
    if files:
        return files[-1]
    return LATEST


if __name__ == '__main__':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    arg = sys.argv[1] if len(sys.argv) > 1 else ''
    if arg == 'all':
        show_score(4)
        show_all()
    else:
        n = 8
        try:
            n = int(arg) if arg else 8
        except Exception:
            pass
        show_score(n)
        analyze_log(newest_log())
        if glob.glob(os.path.join(LOGDIR, 'fish_run_log_*.csv')):
            show_all()
