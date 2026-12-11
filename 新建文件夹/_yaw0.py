# -*- coding: utf-8 -*-
"""_yaw0.py —— 起步段 yaw0 判据统计（2026-10-05 新建，本轮最强上游判据）。

判据: yaw0 = median(yaw_deg) for t_run in [0.8, 1.2]   （起步段末的航向角）
  89 局基线: OK 中位 19.23（84 局全部 <=20.29）；BAD 24.27；
  **yaw0 > 21 的局 100% 失败** => 发散在开局 1 秒内已注定。
用法: python _yaw0.py [目录...]
"""
import sys, os, csv, glob, statistics as st

ROOT = os.path.dirname(os.path.abspath(__file__))
DEF = ['auto/archive_soft12', 'auto/archive_yov2', 'auto/archive_cl20b',
       'auto/archive_cl20', 'auto/archive_oct5', 'runs', 'Scripts/project1/runs']


def one(fp):
    rows = []
    with open(fp, 'r', encoding='utf-8', errors='ignore') as f:
        for r in csv.DictReader(f):
            if not r.get('t_run'):
                continue
            try:
                rows.append((float(r['t_run']), float(r['yaw_deg']),
                             float(r['y']), float(r['x']),
                             float(r['body_clear'] or 9e9)))
            except Exception:
                continue
    if len(rows) < 50 or rows[-1][0] < 10:
        return None
    T = rows[-1][0]
    s = [r for r in rows if 0.8 <= r[0] <= 1.2]
    if not s:
        return None
    yaw0 = st.median([r[1] for r in s])
    y0 = st.median([r[2] for r in s])
    neg = min(r[4] for r in rows)
    # 起步段耗时 = 首次 x > -950 的时刻（离开起步直线）
    tstart = None
    for r in rows:
        if r[3] > -950.0:
            tstart = r[0]
            break
    return dict(fp=os.path.basename(fp), T=T, yaw0=yaw0, y0=y0,
                tstart=tstart, neg=neg, fail=(T > 14.6 or neg < 0))


def main():
    dirs = sys.argv[1:] or DEF
    recs = []
    for d in dirs:
        p = d if os.path.isabs(d) else os.path.join(ROOT, d)
        for fp in sorted(glob.glob(os.path.join(p, 'fish_run_log_*.csv'))):
            r = one(fp)
            if r:
                recs.append(r)
    if not recs:
        print('no data'); return
    bad = [r for r in recs if r['fail']]
    ok = [r for r in recs if not r['fail']]
    Ts = [r['T'] for r in recs]
    print('N=%d  OK=%d  BAD=%d (%.1f%%)' %
          (len(recs), len(ok), len(bad), 100.0 * len(bad) / len(recs)))
    print('T: best %.2f  median %.2f  worst %.2f' % (min(Ts), st.median(Ts), max(Ts)))
    a = [r['yaw0'] for r in ok]
    print('OK  yaw0 中位 %.2f ± %.2f  范围 [%.2f, %.2f]' %
          (st.median(a), st.pstdev(a), min(a), max(a)))
    if bad:
        b = [r['yaw0'] for r in bad]
        print('BAD yaw0 中位 %.2f ± %.2f  范围 [%.2f, %.2f]' %
              (st.median(b), st.pstdev(b), min(b), max(b)))
    hi = [r for r in recs if r['yaw0'] > 20.6]
    print('yaw0>20.6: %d 局，失败 %d (%.0f%%)' %
          (len(hi), sum(r['fail'] for r in hi),
           100.0 * sum(r['fail'] for r in hi) / max(1, len(hi))))
    ts = [r['tstart'] for r in recs if r['tstart'] is not None]
    if ts:
        print('起步段结束时刻 tstart: 中位 %.3f  范围 [%.3f, %.3f]'
              % (st.median(ts), min(ts), max(ts)))
    print()
    print('--- 失败明细 ---')
    for r in sorted(bad, key=lambda r: -r['T']):
        print('  %-36s T=%.2f yaw0=%.2f y0=%.1f tstart=%s' %
              (r['fp'], r['T'], r['yaw0'], r['y0'],
               ('%.3f' % r['tstart']) if r['tstart'] else 'NA'))
    print()
    print('--- yaw0 最高的 6 局 ---')
    for r in sorted(recs, key=lambda r: -r['yaw0'])[:6]:
        print('  %-36s T=%.2f yaw0=%.2f %s' %
              (r['fp'], r['T'], r['yaw0'], 'FAIL' if r['fail'] else 'ok'))


if __name__ == '__main__':
    main()
