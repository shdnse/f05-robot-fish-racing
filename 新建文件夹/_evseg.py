# -*- coding: utf-8 -*-
"""_evseg.py —— 事件切窗：把一局的耗时精确拆成 7 段（不依赖 x 单调）。

切窗事件（按时间顺序）：
  A 起步    t=0            -> 首次 r1 < 330          （起点直线冲向障碍1）
  B 进绕1   首次 r1<330     -> 首次 r1 与 200 之差<1.5 且已扫过 >30°
  C 绕圈1   B              -> 绕1 累计扫掠达到 360° 之后首次 r1>330
  D 出弯爬升 退出绕1        -> 首次 x > -420（进入过门走廊）
  E 过门     x>-420        -> 首次 x > 400（离开走廊）
  F 进绕3    x>400         -> 首次 r3 < 330
  G 绕圈3   首次 r3<330     -> 最后一次 r3<330
  H 收尾    退出绕3         -> 结束（t 最大值）

用法：python _evseg.py [N] [runs目录]    默认 N=12, runs 目录自动探测
只读，输出 auto/_evseg.txt
"""
import csv
import glob
import io
import math
import os
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# 候选 runs 目录：工作区 与 仿真器实际写入处
RUNS_CANDS = [
    os.path.join(HERE, 'runs'),
    r'C:\Users\Administrator\Desktop\最优\runs',
]


def pick_runs():
    if len(sys.argv) > 2 and os.path.isdir(sys.argv[2]):
        return sys.argv[2]
    best = None
    for d in RUNS_CANDS:
        if not os.path.isdir(d):
            continue
        fs = glob.glob(os.path.join(d, 'fish_run_log_*.csv'))
        if not fs:
            continue
        m = max(os.path.getmtime(f) for f in fs)
        if best is None or m > best[0]:
            best = (m, d)
    return best[1] if best else os.path.join(HERE, 'runs')


def ang_norm(d):
    while d > math.pi:
        d -= 2 * math.pi
    while d < -math.pi:
        d += 2 * math.pi
    return d


def analyse(path):
    rows = list(csv.DictReader(io.open(path, encoding='utf-8-sig', errors='replace')))
    if len(rows) < 50:
        return None

    def f(r, k, d=0.0):
        try:
            return float(r[k])
        except Exception:
            return d

    # 用与计圈器一致的口径（330mm 门限）累计绕1 / 绕3 方位角
    sweep1 = 0.0
    p1 = None
    sweep3 = 0.0
    p3 = None
    ev = dict(t0=None, in1=None, cyc1=None, out1=None, corr_in=None,
              corr_out=None, in3=None, out3=None, t_end=None)
    for r in rows:
        t, x, y = f(r, 't_run'), f(r, 'x'), f(r, 'y')
        ev['t_end'] = t
        r1 = math.hypot(x + 750.0, y)
        r3 = math.hypot(x - 750.0, y)
        if ev['in1'] is None and r1 < 330.0:
            ev['in1'] = t
        if r1 < 330.0:
            a = math.atan2(y, x + 750.0)
            if p1 is not None:
                sweep1 += ang_norm(a - p1)
            p1 = a
            if ev['cyc1'] is None and abs(sweep1) >= 2 * math.pi:
                ev['cyc1'] = t
        else:
            if ev['cyc1'] is not None and ev['out1'] is None:
                ev['out1'] = t
            p1 = None
        if ev['corr_in'] is None and x > -420.0:
            ev['corr_in'] = t
        if ev['corr_out'] is None and x > 400.0:
            ev['corr_out'] = t
        if ev['in3'] is None and r3 < 330.0 and x > 400.0:
            ev['in3'] = t
        if r3 < 330.0 and x > 400.0:
            a = math.atan2(y, x - 750.0)
            if p3 is not None:
                sweep3 += ang_norm(a - p3)
            p3 = a
            ev['out3'] = t
        else:
            p3 = None
    if ev['out1'] is None:
        ev['out1'] = ev['corr_in'] or ev['t_end']
    if ev['in3'] is None:
        ev['in3'] = ev['out1']
    if ev['out3'] is None:
        ev['out3'] = ev['t_end']
    if ev['corr_in'] is None:
        ev['corr_in'] = ev['out1']
    if ev['corr_out'] is None:
        ev['corr_out'] = ev['in3']
    return dict(
        official=ev['t_end'],
        A=ev['in1'],
        B=(ev['cyc1'] - ev['in1']) if ev['cyc1'] else None,
        C=(ev['out1'] - ev['cyc1']) if ev['cyc1'] else None,
        D=(ev['corr_in'] - ev['out1']),
        E=(ev['corr_out'] - ev['corr_in']),
        F=(ev['in3'] - ev['corr_out']),
        G=(ev['out3'] - ev['in3']),
        H=(ev['t_end'] - ev['out3']),
        lap1=abs(sweep1) / 360.0,
        lap3=abs(sweep3) / 360.0,
    )


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    runs = pick_runs()
    fs = sorted(glob.glob(os.path.join(runs, 'fish_run_log_*.csv')))[-n:]
    out = []
    w = out.append
    w('runs 目录: %s' % runs)
    w('=== 事件切窗（%d 局）===  A起步 B进绕1 C绕圈1 D出弯 E过门 F进绕3 G绕圈3 H收尾' % len(fs))
    w('')
    hdr = '%-18s %-7s %-6s %-6s %-6s %-6s %-6s %-6s %-6s %-6s %-6s %-6s' % (
        '档案', '官方', 'A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'lap1', 'lap3')
    w(hdr)
    keys = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']
    acc = {k: [] for k in keys}
    laps = {'lap1': [], 'lap3': []}
    offs = []
    for p in fs:
        d = analyse(p)
        if not d:
            continue
        tag = os.path.basename(p)[-19:-4]
        cells = []
        for k in keys:
            v = d[k]
            if v is None:
                cells.append('  n/a ')
            else:
                acc[k].append(v)
                cells.append('%6.2f' % v)
        laps['lap1'].append(d['lap1'])
        laps['lap3'].append(d['lap3'])
        offs.append(d['official'])
        w('%-18s %-7.2f %s %6.2f %6.2f' % (tag, d['official'], ' '.join(cells),
                                           d['lap1'], d['lap3']))
    w('')
    w('%-18s %-7s %s' % ('中位', '%.2f' % st.median(offs) if offs else '-',
                         ' '.join('%6.2f' % st.median(acc[k]) if acc[k] else '  n/a '
                                  for k in keys)))
    w('%-18s %-7s %s' % ('最好', '%.2f' % min(offs) if offs else '-',
                         ' '.join('%6.2f' % min(acc[k]) if acc[k] else '  n/a '
                                  for k in keys)))
    w('%-18s %-7s %s' % ('最差', '%.2f' % max(offs) if offs else '-',
                         ' '.join('%6.2f' % max(acc[k]) if acc[k] else '  n/a '
                                  for k in keys)))
    w('')
    w('lap1 中位 %.3f   lap3 中位 %.3f   （合规需 1.00 / 2.00）'
      % (st.median(laps['lap1']), st.median(laps['lap3'])))
    w('')
    w('读法：B+C 是绕1 全程；G 是绕3 全程；E 是过门走廊。极差大的段才是方差来源。')
    txt = '\n'.join(out)
    io.open(os.path.join(HERE, 'auto', '_evseg.txt'), 'w', encoding='utf-8').write(txt)
    sys.stdout.write(txt + '\nok -> auto/_evseg.txt\n')


if __name__ == '__main__':
    main()
