# -*- coding: utf-8 -*-
"""
autorun.py —— 无人值守实机回归（点"开始仿真"版）

机制（2026-09-29 实测）：
  仿真器（非调试模式）已选中 test-codex2.py，界面上有一个"开始仿真"按钮。
  点一次 = 跑一局，成绩写入 Scripts/project1.csv（脚本名记为 test-code，按 9 字符截断）。
  窗口客户区固定，"开始仿真"中心约在 (998, 889)。

本脚本：循环 N 次「点开始仿真 -> 轮询成绩表出现新行 -> 归档 runs/ 明细 -> 打印指标」。
       不修改策略文件；策略文件由外部先改好。

用法：python autorun.py [次数] [每局超时秒] [标签]
      python autorun.py 3 60 base
"""
import csv
import io
import math
import os
import shutil
import statistics as st
import sys
import time

import winctl

HERE = os.path.dirname(os.path.abspath(__file__))
SCORE = os.path.join(HERE, 'Scripts', 'project1.csv')
RUNS = os.path.join(HERE, 'runs')
OUT = os.path.join(HERE, 'auto')
WIN = 'Fish427'
BTN = (998, 889)            # 菜单页 "开始仿真" 客户区坐标
EXIT_BTN = (1858, 66)       # 结果页右上角 "退出仿真" 客户区坐标
NAME_MATCH = 'test-code'    # 我们的脚本在成绩表里的名字


def read_scores():
    if not os.path.exists(SCORE):
        return []
    raw = io.open(SCORE, encoding='utf-8-sig', errors='replace').read()
    out = []
    for ln in raw.splitlines():
        parts = [p.strip().lstrip('\ufeff') for p in ln.split(',')]
        if len(parts) >= 2 and parts[0]:
            out.append((parts[0], parts[1]))
    return out


def sec_of(t):
    p = t.split(':')
    if len(p) != 2:
        return None
    try:
        return int(p[0]) * 60 + float(p[1])
    except ValueError:
        return None


def metrics(log_path):
    try:
        with io.open(log_path, encoding='utf-8-sig', errors='replace') as fh:
            rows = list(csv.DictReader(fh))
    except Exception:
        return None
    if not rows:
        return None

    def f(r, k, d=float('nan')):
        try:
            return float(r[k])
        except (KeyError, TypeError, ValueError):
            return d

    zs = [f(r, 'z') for r in rows]
    lat = [abs(f(r, 'lap3')) for r in rows]
    clr = [f(r, 'clr_min', f(r, 'body_clear')) for r in rows]
    clr = [v for v in clr if v == v]
    rad1 = [math.hypot(f(r, 'x') + 750.0, f(r, 'y')) for r in rows
            if r.get('mode') == 'orbit' and f(r, 'x') < -500]
    rad3 = [math.hypot(f(r, 'x') - 750.0, f(r, 'y')) for r in rows
            if r.get('mode') == 'orbit' and f(r, 'x') > 480]
    spd = [f(r, 'speed') for r in rows if f(r, 'speed') > 50]
    slow = sum(1 for r in rows if f(r, 'speed') < 150)
    return dict(rows=len(rows), zmin=min(zs), zmax=max(zs),
                clr=min(clr) if clr else float('nan'),
                neg=sum(1 for v in clr if v < 0),
                r1=st.median(rad1) if rad1 else float('nan'),
                r3=st.median(rad3) if rad3 else float('nan'),
                lap1=abs(f(rows[-1], 'lap1')), lap3=abs(f(rows[-1], 'lap3')),
                gate=f(rows[-1], 'gate_pass'), fin=int(f(rows[-1], 'at_finish', 0)),
                spd=st.median(spd) if spd else float('nan'),
                slow_frac=slow / len(rows))


def one(tag, timeout):
    n0 = len(read_scores())
    log_before = set(os.listdir(RUNS)) if os.path.isdir(RUNS) else set()
    # 先退回菜单页（若停在"仿真结束"结果页，点右上角"退出仿真"），再开始新一局
    winctl.click(WIN, EXIT_BTN[0], EXIT_BTN[1])
    time.sleep(2.5)
    winctl.click(WIN, BTN[0], BTN[1])
    t0 = time.time()
    score = None
    while time.time() - t0 < timeout:
        time.sleep(1.0)
        sc = read_scores()
        if len(sc) > n0:
            new = [t for (nm, t) in sc[n0:] if nm.startswith(NAME_MATCH)]
            if new:
                score = sec_of(new[-1])
                break
    # 归档明细
    log_new = [f for f in os.listdir(RUNS) if f not in log_before] if os.path.isdir(RUNS) else []
    log_new.sort()
    lp = None
    if log_new:
        src = os.path.join(RUNS, log_new[-1])
        lp = os.path.join(OUT, 'log_%s.csv' % tag)
        try:
            shutil.copy2(src, lp)
        except Exception:
            lp = src
    m = metrics(lp) if lp else None
    line = '  [%s] 官方 %s  用 %4.0fs' % (tag, ('%.2fs' % score) if score else '无成绩',
                                         time.time() - t0)
    print(line)
    if m:
        print('       间隙 %6.1f (负 %d 帧)  z %4.0f~%4.0f  r1 %3.0f r3 %3.0f  '
              '绕1 %.2f 绕3 %.2f 过门 %d 终点 %d  巡速 %3.0f  慢帧 %2.0f%%'
              % (m['clr'], m['neg'], m['zmin'], m['zmax'], m['r1'], m['r3'],
                 m['lap1'], m['lap3'], int(m['gate']), m['fin'], m['spd'],
                 100 * m['slow_frac']))
    sys.stdout.flush()
    return dict(tag=tag, score=score, m=m)


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    timeout = float(sys.argv[2]) if len(sys.argv) > 2 else 60.0
    tag0 = sys.argv[3] if len(sys.argv) > 3 else 'r'
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    print('=== 实机回归 %d 局（标签 %s）===' % (n, tag0))
    res = []
    for i in range(n):
        r = one('%s%d' % (tag0, i + 1), timeout)
        res.append(r)
        time.sleep(2.0)
    ok = [r for r in res if r['score']]
    print()
    print('=== 汇总 ===')
    if ok:
        ss = sorted(r['score'] for r in ok)
        print('  有效 %d/%d  最好 %.2f  中位 %.2f  最差 %.2f'
              % (len(ok), len(res), ss[0], st.median(ss), ss[-1]))
    else:
        print('  无有效成绩')


if __name__ == '__main__':
    main()
