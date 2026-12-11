# -*- coding: utf-8 -*-
"""_stat.py —— 批次总账统计（权威口径，2026-10-05 重建）

输出每批的:
  n / OK / 碰撞(neg<0) / 无碰撞慢(T>14.6) / 稳定性
  T: best / median / worst
  spmin(绕3窗口最低速): OK vs BAD
  yaw0(t 0.8-1.2 yaw 中位): OK vs BAD
  zstd(绕3段z标准差): OK vs BAD
用法: python _stat.py [目录...]        默认扫所有 auto/archive_*
"""
import csv, io, glob, os, sys, math, statistics as st

ROOT = os.path.dirname(os.path.abspath(__file__))


def one(fp):
    rows = [r for r in csv.DictReader(io.open(fp, encoding='utf-8', errors='ignore')) if r.get('t_run')]
    if len(rows) < 50:
        return None
    try:
        T = float(rows[-1]['t_run'])
    except Exception:
        return None
    if T < 3:
        return None
    neg = min(float(r.get('body_clear') or 9e9) for r in rows)
    s = [float(r['yaw_deg']) for r in rows if 0.8 <= float(r['t_run']) <= 1.2]
    yaw0 = st.median(s) if s else 0.0
    w3 = [float(r['speed']) for r in rows if 10.0 <= float(r['t_run']) <= 14.5 and float(r['x']) > 600]
    spmin = min(w3) if w3 else 999.0
    zw = [float(r['z']) for r in rows if 9.0 <= float(r['t_run']) <= 14.0]
    zstd = st.pstdev(zw) if len(zw) > 2 else 0.0
    return dict(T=T, neg=neg, yaw0=yaw0, spmin=spmin, zstd=zstd)


def main():
    dirs = sys.argv[1:] or sorted(glob.glob(os.path.join(ROOT, 'auto/archive_*')))
    print('%-16s %3s %3s %4s %4s %7s %6s %6s %6s | %8s %8s | %7s %7s | %6s %6s' % (
        '批', 'n', 'OK', '碰', '慢', '稳定%', 'best', 'med', 'worst',
        'spminOK', 'spminBAD', 'yaw0OK', 'yaw0BAD', 'zsdOK', 'zsdBAD'))
    for d in dirs:
        if not os.path.isdir(d):
            continue
        recs = [one(fp) for fp in sorted(glob.glob(os.path.join(d, 'fish_run_log_*.csv')))]
        recs = [r for r in recs if r]
        if not recs:
            continue
        ok = [r for r in recs if r['T'] <= 14.6 and r['neg'] >= 0]
        coll = [r for r in recs if r['neg'] < 0]
        slow = [r for r in recs if r['neg'] >= 0 and r['T'] > 14.6]
        bad = coll + slow
        Ts = sorted(r['T'] for r in recs)
        f = lambda k, g: (st.median([r[k] for r in g]) if g else float('nan'))
        print('%-16s %3d %3d %4d %4d %7.1f %6.2f %6.2f %6.2f | %8.1f %8.1f | %7.2f %7.2f | %6.2f %6.2f' % (
            os.path.basename(d)[8:], len(recs), len(ok), len(coll), len(slow),
            100.0 * len(ok) / len(recs), Ts[0], st.median(Ts), Ts[-1],
            f('spmin', ok), f('spmin', bad), f('yaw0', ok), f('yaw0', bad),
            f('zstd', ok), f('zstd', bad)))


if __name__ == '__main__':
    main()
