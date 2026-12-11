# -*- coding: utf-8 -*-
"""Oct5 批次归因：分段耗时 + 崩溃模式分类（绕3摆动 vs 过门尾扫）"""
import csv, glob, os, sys

RUNS = ['runs', 'Scripts/project1/runs']


def load():
    files = []
    for d in RUNS:
        files += glob.glob(d + '/fish_run_log_20261005_*.csv')
    files = sorted(set(files), key=lambda f: os.path.getmtime(f))
    out = []
    for f in files:
        rows = list(csv.DictReader(open(f, encoding='utf-8-sig')))
        if not rows:
            continue
        out.append((f, rows))
    return out


def fnum(r, k, d=0.0):
    try:
        return float(r[k])
    except Exception:
        return d


def seg_times(rows):
    """按 mode 累计耗时。"""
    seg = {}
    segl = {}
    for i, r in enumerate(rows):
        m = r['mode']
        if i == 0:
            continue
        dt = fnum(rows[i], 't_run') - fnum(rows[i - 1], 't_run')
        if dt < 0 or dt > 1.0:
            dt = 0.0
        if m not in seg:
            seg[m] = 0.0
            segl[m] = 0
        seg[m] += dt
        segl[m] += 1
    return seg, segl


def analyze(f, rows):
    T = fnum(rows[-1], 't_run')
    clr_min = min(fnum(r, 'body_clear', 999) for r in rows)
    zmin = min(fnum(r, 'z') for r in rows)
    zmax = max(fnum(r, 'z') for r in rows)
    zrange = zmax - zmin
    # 门区（x in [-420,400]）|yaw| 峰值
    yawpk = 0.0
    yawpk_x = None
    for r in rows:
        x = fnum(r, 'x')
        if -420 <= x <= 400:
            a = abs(fnum(r, 'yaw_deg'))
            if a > yawpk:
                yawpk = a
                yawpk_x = x
    # 绕3 半径摆动 r_std
    rs = []
    for r in rows:
        if r['mode'] == 'orbit':
            x, y = fnum(r, 'x'), fnum(r, 'y')
            # 绕3 柱心 (750,0)
            if x > 300:
                rs.append(((x - 750) ** 2 + y ** 2) ** 0.5)
    r_std = 0.0
    if len(rs) > 10:
        mu = sum(rs) / len(rs)
        r_std = (sum((v - mu) ** 2 for v in rs) / len(rs)) ** 0.5
    # 最低速（绕圈段外，x>-100）
    smin = 9999
    smin_t = None
    for r in rows:
        x = fnum(r, 'x')
        if x > -100:
            s = fnum(r, 'speed')
            if 0 < s < smin:
                smin = s
                smin_t = fnum(r, 't_run')
    # 分段
    seg, segl = seg_times(rows)
    gate_pass = int(fnum(rows[-1], 'gate_pass', 0))
    lap3 = fnum(rows[-1], 'lap3')
    return dict(f=os.path.basename(f), T=T, clr=clr_min, zr=zrange, zmin=zmin,
                yawpk=yawpk, yawpk_x=yawpk_x, r_std=r_std, smin=smin, smin_t=smin_t,
                seg=seg, gate_pass=gate_pass, lap3=lap3, nfr=len(rows))


def main():
    data = load()
    print('files:', len(data))
    print()
    hdr = ('%-34s %6s %7s %6s %7s %7s %7s %6s' %
           ('file', 'T', 'clr', 'zrng', 'yawpk', 'r_std', 'smin', 'lap3'))
    print(hdr)
    print('-' * len(hdr))
    recs = []
    for f, rows in data:
        d = analyze(f, rows)
        recs.append(d)
        print('%-34s %6.2f %7.1f %6.0f %7.1f %7.1f %7.1f %6.2f' %
              (d['f'][-26:], d['T'], d['clr'], d['zr'], d['yawpk'], d['r_std'], d['smin'], d['lap3']))
    # 分段平均
    print()
    segs = {}
    for d in recs:
        for m, v in d['seg'].items():
            segs.setdefault(m, []).append(v)
    for m, vs in segs.items():
        vs2 = sorted(vs)
        print('seg %-6s n=%2d  med=%.2f  min=%.2f  max=%.2f' %
              (m, len(vs), vs2[len(vs2) // 2], vs2[0], vs2[-1]))
    print()
    Ts = sorted(d['T'] for d in recs)
    n = len(Ts)
    print('T: med=%.2f  best=%.2f  worst=%.2f' % (Ts[n // 2], Ts[0], Ts[-1]))
    for thr in (14.6, 15.0, 16.0):
        print('  <=%.1f : %d/%d = %.0f%%' % (thr, sum(1 for t in Ts if t <= thr), n,
                                             100.0 * sum(1 for t in Ts if t <= thr) / n))
    hit = [d for d in recs if d['clr'] < 0]
    print('collision(clr<0): %d/%d = %.1f%%' % (len(hit), n, 100.0 * len(hit) / n))
    for d in hit:
        print('   HIT', d['f'][-26:], 'T=%.2f clr=%.1f yawpk=%.1f r_std=%.1f zr=%.0f' %
              (d['T'], d['clr'], d['yawpk'], d['r_std'], d['zr']))
    out = [d for d in recs if d['T'] > 15.0]
    print('outliers(T>15): %d' % len(out))
    for d in out:
        print('   OUT', d['f'][-26:], 'T=%.2f clr=%.1f yawpk=%.1f@x=%.0f r_std=%.1f zr=%.0f smin=%.0f@t=%.1f' %
              (d['T'], d['clr'], d['yawpk'], d['yawpk_x'] or 0, d['r_std'], d['zr'], d['smin'], d['smin_t'] or 0))
        print('       seg:', {k: round(v, 2) for k, v in d['seg'].items()})


if __name__ == '__main__':
    main()
