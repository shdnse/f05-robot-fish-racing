# -*- coding: utf-8 -*-
"""seg2.py —— 单局日志分段体检：各 mode 段耗时 / 绕柱角速度与半径 / 关键事件时刻 / 间隙分布"""
import csv, io, math, sys, statistics as st


def g(r, k, d=float('nan')):
    try:
        return float(r[k])
    except Exception:
        return d


def main():
    f = sys.argv[1]
    rows = list(csv.DictReader(io.open(f, encoding='utf-8-sig', errors='replace')))
    if not rows:
        print('空日志'); return
    print('文件 %s  rows=%d' % (f, len(rows)))
    ts = [g(r, 't_run') for r in rows]
    print('t_run: %.2f -> %.2f  (总 %.2fs)' % (ts[0], ts[-1], ts[-1] - ts[0]))

    modes = []
    for i, r in enumerate(rows):
        m = r.get('mode')
        if not modes or modes[-1][0] != m:
            modes.append([m, i, i])
        else:
            modes[-1][2] = i
    print('--- mode 段 ---')
    for m, a, b in modes:
        print('  %-6s %6.2f -> %6.2f = %5.2fs (%3d 帧)  x %.0f->%.0f' % (
            m, ts[a] - ts[0], ts[b] - ts[0], ts[b] - ts[a], b - a + 1,
            g(rows[a], 'x'), g(rows[b], 'x')))

    for cx, lab, lo, hi in ((-750, '绕1', -1e9, 0), (750, '绕3', 0, 1e9)):
        ang, rad, spd = [], [], []
        for i in range(1, len(rows)):
            r = rows[i]
            if r.get('mode') != 'orbit':
                continue
            x = g(r, 'x')
            if not (lo <= x < hi):
                continue
            x0, y0 = g(rows[i - 1], 'x'), g(rows[i - 1], 'y')
            x1, y1 = g(r, 'x'), g(r, 'y')
            a0 = math.atan2(y0, x0 - cx); a1 = math.atan2(y1, x1 - cx)
            d = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
            dt = ts[i] - ts[i - 1]
            if dt > 0:
                ang.append(d / dt * 180 / math.pi)
        for r in rows:
            if r.get('mode') == 'orbit' and lo <= g(r, 'x') < hi:
                rad.append(math.hypot(g(r, 'x') - cx, g(r, 'y')))
                if g(r, 'speed') > 50:
                    spd.append(g(r, 'speed'))
        print('%s: |w|中位 %6.1f deg/s  r中位 %5.1f (min %.0f max %.0f)  线速中位 %4.0f  n=%d' % (
            lab, st.median([abs(v) for v in ang]) if ang else float('nan'),
            st.median(rad) if rad else float('nan'),
            min(rad) if rad else float('nan'), max(rad) if rad else float('nan'),
            st.median(spd) if spd else float('nan'), len(rad)))

    print('--- 关键事件 ---')
    for i, r in enumerate(rows):
        if g(r, 'gate_pass', 0) >= 1:
            print('  过门完成 t=%.2f' % (ts[i] - ts[0])); break
    for i, r in enumerate(rows):
        if g(r, 'at_finish', 0) >= 1:
            print('  到终点   t=%.2f' % (ts[i] - ts[0])); break
    print('  最大绕1 %.2f 圈  最大绕3 %.2f 圈' % (
        max(abs(g(r, 'lap1', 0)) for r in rows),
        max(abs(g(r, 'lap3', 0)) for r in rows)))

    # 各障碍的最近距离序列（用 d_obs* 原始柱面距）
    for k, lab in (('d_obs1', '障碍1'), ('d_gateU', '上门柱'), ('d_gateL', '下门柱'), ('d_obs3', '障碍3')):
        v = [g(r, k) for r in rows if g(r, k) == g(r, k)]
        if v:
            print('  %s d 最小 %6.1f  中位 %6.1f' % (lab, min(v), st.median(v)))

    clr = [(g(r, 'clr_min'), i) for i, r in enumerate(rows)]
    clr = [(v, i) for v, i in clr if v == v]
    if clr:
        mn = min(clr)
        negi = [i for v, i in clr if v < -2.0]
        print('  clr_min 最小 %.1f mm @t=%.2f x=%.0f y=%.0f mode=%s   负(<-2mm)帧 %d/%d' % (
            mn[0], ts[mn[1]] - ts[0], g(rows[mn[1]], 'x'), g(rows[mn[1]], 'y'),
            rows[mn[1]].get('mode'), len(negi), len(clr)))
        if negi:
            print('    负间隙窗口 t %.2f~%.2f  x %.0f~%.0f' % (
                ts[min(negi)] - ts[0], ts[max(negi)] - ts[0],
                min(g(rows[i], 'x') for i in negi), max(g(rows[i], 'x') for i in negi)))

    # 采样诊断
    print('--- 采样(每60帧) ---')
    print('  %5s %5s %7s %7s %7s %7s %7s %7s %7s' % (
        't', 'mode', 'x', 'y', 'd_ob1', 'd_gtU', 'd_gtL', 'd_ob3', 'clr'))
    for i in range(0, len(rows), 60):
        r = rows[i]
        print('  %5.2f %5s %7.0f %7.0f %7.0f %7.0f %7.0f %7.0f %7.1f' % (
            ts[i] - ts[0], r.get('mode'), g(r, 'x'), g(r, 'y'),
            g(r, 'd_obs1'), g(r, 'd_gateU'), g(r, 'd_gateL'), g(r, 'd_obs3'),
            g(r, 'clr_min')))


if __name__ == '__main__':
    main()
