# -*- coding: utf-8 -*-
"""诊断 z 漂移根因：鱼的垂直速度是否等于 speed * fwd_z（推力沿鱼体前向轴）。"""
import csv
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, 'runs')


def load(p):
    with open(p, newline='') as f:
        rd = csv.DictReader(f)
        return [r for r in rd]


def fnum(r, k):
    try:
        return float(r[k])
    except Exception:
        return float('nan')


def analyze(name):
    p = os.path.join(RUNS, name)
    rows = load(p)
    if not rows:
        return
    print('=' * 70)
    print(name, ' 帧数', len(rows))

    # 1. wing_angle 是否恒定 -90
    wa = [fnum(r, 'wing_angle') for r in rows]
    print('wing_angle: min %.2f max %.2f  唯一值数=%d'
          % (min(wa), max(wa), len(set('%.3f' % v for v in wa))))

    # 2. wl/wr 是否相等（差动）
    d = [abs(fnum(r, 'wing_l') - fnum(r, 'wing_r')) for r in rows]
    print('|wing_l-wing_r|: max %.3f' % max(d))

    # 3. 预测 vz = speed * fwd_z 的积分 vs 实测 z 变化
    t0 = fnum(rows[0], 't_run')
    pred = 0.0
    prev_t = t0
    for r in rows:
        t = fnum(r, 't_run')
        dt = max(0.0, t - prev_t)
        prev_t = t
        pred += fnum(r, 'speed') * fnum(r, 'fwd_z') * dt
    z0 = fnum(rows[0], 'z')
    zN = fnum(rows[-1], 'z')
    print('z: %.0f -> %.0f (实测漂 %.0f)   推力垂直分量积分预测漂 %.0f'
          % (z0, zN, zN - z0, pred))

    # 4. 分段（按 mode + path_idx 变化）打印关键量
    print('--- 分段（每 0.5s） ---')
    print('  t     x      y      z    pitch  roll  fwd_z  speed  mode   lap1  lap3  clr')
    last_print = -1.0
    for r in rows:
        t = fnum(r, 't_run')
        if t - last_print < 0.5:
            continue
        last_print = t
        print('%6.2f %7.0f %6.0f %6.0f %6.1f %6.1f %6.3f %6.0f %-6s %5.2f %5.2f %6.1f'
              % (t, fnum(r, 'x'), fnum(r, 'y'), fnum(r, 'z'),
                 fnum(r, 'pitch_deg'), fnum(r, 'roll_deg'), fnum(r, 'fwd_z'),
                 fnum(r, 'speed'), r['mode'], fnum(r, 'lap1'), fnum(r, 'lap3'),
                 fnum(r, 'body_clear')))


if __name__ == '__main__':
    names = sys.argv[1:] or sorted(os.listdir(RUNS))
    for n in names:
        if n.endswith('.csv'):
            analyze(n)
