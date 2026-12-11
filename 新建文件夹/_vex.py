# -*- coding: utf-8 -*-
"""_vex.py —— 绕1 出口巡速 v_exit 与失败相关性统计（2026-10-05 新建）。

用法: python _vex.py [目录1] [目录2] ...
默认扫 auto/archive_cl20b auto/archive_cl20 auto/archive_oct5 与 runs/。

口径:
  v_exit = 绕1 出口段（x in [-920, -640]）的 guide.speed 中位数
  失败   = 完赛用时 T > 14.6 或 有负间隙帧（碰撞）
"""
import sys, os, csv, glob, statistics as st

ROOT = os.path.dirname(os.path.abspath(__file__))
DEF_DIRS = ['auto/archive_cl20b', 'auto/archive_cl20', 'auto/archive_oct5',
            'auto/archive_cl820', 'auto/archive_cl1014', 'runs',
            'Scripts/project1/runs']


def load(fp):
    rows = []
    with open(fp, 'r', encoding='utf-8', errors='ignore') as f:
        for r in csv.DictReader(f):
            try:
                rows.append({
                    't': float(r.get('t_run') or r.get('t') or 0),
                    'x': float(r.get('x', 0) or 0),
                    'y': float(r.get('y', 0) or 0),
                    'sp': float(r.get('speed', 0) or 0),
                    'bc': float(r.get('body_clear', 1e9) or 1e9),
                })
            except Exception:
                continue
    return rows


def analyse(fp):
    rows = load(fp)
    if len(rows) < 50:
        return None
    T = rows[-1]['t']
    if T < 10.0:            # 剔除无效/未完成
        return None
    seg = [r for r in rows if -920.0 <= r['x'] <= -640.0]
    v_exit = st.median([r['sp'] for r in seg]) if len(seg) > 3 else None
    neg = min(r['bc'] for r in rows)
    fail = (T > 14.6) or (neg < 0.0)
    return dict(fp=os.path.basename(fp), T=T, v_exit=v_exit,
                neg=neg, fail=fail)


def main():
    dirs = sys.argv[1:] or DEF_DIRS
    recs = []
    for d in dirs:
        p = d if os.path.isabs(d) else os.path.join(ROOT, d)
        for fp in sorted(glob.glob(os.path.join(p, 'fish_run_log_*.csv'))):
            r = analyse(fp)
            if r:
                recs.append(r)
    if not recs:
        print('no data'); return
    print('总局数 %d，有效 %d' % (len(recs), len(recs)))
    ok = [r for r in recs if not r['fail']]
    bad = [r for r in recs if r['fail']]
    print('OK %d  BAD %d  (失败率 %.1f%%)' % (len(ok), len(bad),
                                              100.0 * len(bad) / len(recs)))
    Ts = [r['T'] for r in recs]
    print('T: best %.2f  median %.2f  worst %.2f' % (min(Ts), st.median(Ts), max(Ts)))
    ve = [r['v_exit'] for r in recs if r['v_exit'] is not None]
    if ve:
        print('v_exit: min %.1f  median %.1f  max %.1f' % (min(ve), st.median(ve), max(ve)))
        hi = [r for r in recs if r['v_exit'] is not None and r['v_exit'] >= 374.0]
        lo = [r for r in recs if r['v_exit'] is not None and r['v_exit'] <= 368.4]
        print('  v_exit>=374: %d 局，失败 %d (%.0f%%)' %
              (len(hi), sum(1 for r in hi if r['fail']),
               100.0 * sum(1 for r in hi if r['fail']) / max(1, len(hi))))
        print('  v_exit<=368.4: %d 局，失败 %d (%.0f%%)' %
              (len(lo), sum(1 for r in lo if r['fail']),
               100.0 * sum(1 for r in lo if r['fail']) / max(1, len(lo))))
    print()
    print('--- 失败清单 ---')
    for r in sorted(bad, key=lambda r: -r['T'])[:20]:
        print('  %-36s T=%.2f  v_exit=%s  neg=%.1f' %
              (r['fp'], r['T'],
               ('%.1f' % r['v_exit']) if r['v_exit'] is not None else 'NA',
               r['neg']))


if __name__ == '__main__':
    main()
