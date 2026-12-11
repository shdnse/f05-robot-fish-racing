# -*- coding: utf-8 -*-
"""_ypeak.py —— 出缝段 y 峰值（ypeak）分布与失败相关性（2026-10-05 新建）。

判据: ypeak = max(y) for x in [0, 250]
  干净局包络 [11.4, 18.1]，崩溃局 29.0~35.6 ==> ypeak>18.1 是 100% 失败前兆。
用法: python _ypeak.py [目录...]
"""
import sys, os, csv, glob, statistics as st

ROOT = os.path.dirname(os.path.abspath(__file__))
DEF = ['auto/archive_yov', 'auto/archive_cl20b', 'auto/archive_cl20',
       'auto/archive_oct5', 'runs', 'Scripts/project1/runs']


def one(fp):
    rows = []
    with open(fp, 'r', encoding='utf-8', errors='ignore') as f:
        for r in csv.DictReader(f):
            if not r.get('t_run'):
                continue
            try:
                rows.append((float(r['t_run']), float(r['x']), float(r['y']),
                             float(r['body_clear'] or 9e9), float(r['z']),
                             float(r['tgt_y'] or 0), r['mode']))
            except Exception:
                continue
    if len(rows) < 50 or rows[-1][0] < 10:
        return None
    T = rows[-1][0]
    seg = [r for r in rows if 0.0 <= r[1] <= 250.0]
    if not seg:
        return None
    ypeak = max(r[2] for r in seg)
    ylat = None
    for r in rows:
        if r[6] == 'gate':          # 进走廊首帧的 tgt_y = y_latch
            ylat = r[5]
            break
    neg = min(r[3] for r in rows)
    return dict(fp=os.path.basename(fp), T=T, ypeak=ypeak, ylat=ylat,
                zmax=max(r[4] for r in rows), zmin=min(r[4] for r in rows),
                neg=neg, fail=(T > 14.6 or neg < 0))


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
    yk = [r['ypeak'] for r in recs]
    print('ypeak: min %.1f  median %.1f  max %.1f' % (min(yk), st.median(yk), max(yk)))
    over = [r for r in recs if r['ypeak'] > 18.1]
    print('ypeak>18.1: %d 局，其中失败 %d (%.0f%%)' %
          (len(over), sum(r['fail'] for r in over),
           100.0 * sum(r['fail'] for r in over) / max(1, len(over))))
    if ok:
        a = [r['ypeak'] for r in ok]
        print('OK  ypeak 中位 %.1f  范围 [%.1f, %.1f]' % (st.median(a), min(a), max(a)))
    if bad:
        b = [r['ypeak'] for r in bad]
        print('BAD ypeak 中位 %.1f  范围 [%.1f, %.1f]' % (st.median(b), min(b), max(b)))
    print()
    print('--- 失败明细 ---')
    for r in sorted(bad, key=lambda r: -r['T']):
        print('  %-36s T=%.2f ypeak=%.1f ylat=%s z=%.0f~%.0f neg=%.1f' %
              (r['fp'], r['T'], r['ypeak'],
               ('%.1f' % r['ylat']) if r['ylat'] is not None else 'NA',
               r['zmin'], r['zmax'], r['neg']))
    print()
    print('--- ypeak 最高的 8 局（含 OK）---')
    for r in sorted(recs, key=lambda r: -r['ypeak'])[:8]:
        print('  %-36s T=%.2f ypeak=%.1f %s' %
              (r['fp'], r['T'], r['ypeak'], 'FAIL' if r['fail'] else 'ok'))


if __name__ == '__main__':
    main()
