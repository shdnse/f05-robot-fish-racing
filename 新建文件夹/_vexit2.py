# -*- coding: utf-8 -*-
"""_vexit2.py —— v_exit 归因：与绕1 段耗时/入口 y/相位的关系（2026-10-05）。"""
import os, csv, glob, statistics as st, sys

ROOT = os.path.dirname(os.path.abspath(__file__))


def load(fp):
    rows = []
    with open(fp, 'r', encoding='utf-8', errors='ignore') as f:
        for r in csv.DictReader(f):
            try:
                rows.append(dict(t=float(r['t_run']), x=float(r['x']), y=float(r['y']),
                                 mode=r['mode'], sp=float(r['speed']),
                                 spd_idx=float(r['path_idx']),
                                 bc=float(r['body_clear'] or 9e9),
                                 tgt_y=float(r['tgt_y'] or 0)))
            except Exception:
                continue
    return rows


def main():
    dirs = sys.argv[1:] or ['auto/archive_cl20b', 'auto/archive_cl20', 'runs',
                            'Scripts/project1/runs']
    recs = []
    for d in dirs:
        p = d if os.path.isabs(d) else os.path.join(ROOT, d)
        for fp in sorted(glob.glob(os.path.join(p, 'fish_run_log_*.csv'))):
            rows = load(fp)
            if len(rows) < 50:
                continue
            T = rows[-1]['t']
            if T < 10:
                continue
            # 绕1 段：mode==orbit1，或旧档案 mode==orbit 且到柱1 半径≈200
            o1 = [r for r in rows if r['mode'] == 'orbit1']
            if not o1:
                o1 = [r for r in rows
                      if r['mode'] == 'orbit'
                      and abs(((r['x'] + 750.0) ** 2 + r['y'] ** 2) ** 0.5 - 200.0) < 12.0]
            if not o1:
                continue
            t_o1 = o1[-1]['t'] - o1[0]['t']
            v_o1 = st.median([r['sp'] for r in o1])
            # 出口段巡速
            seg = [r['sp'] for r in rows if -920 <= r['x'] <= -640]
            v_exit = st.median(seg) if len(seg) > 3 else None
            # 绕1 出口 y / yaw
            # 取 x∈[-900,-700] 最后一帧的 y
            tail_seg = [r for r in rows if -900 <= r['x'] <= -700]
            y_exit = tail_seg[-1]['y'] if tail_seg else None
            # 绕1 段最大 speed
            vmax_o1 = max(r['sp'] for r in o1)
            neg = min(r['bc'] for r in rows)
            fail = (T > 14.6) or (neg < 0)
            recs.append(dict(fp=os.path.basename(fp), T=T, t_o1=t_o1, v_o1=v_o1,
                             v_exit=v_exit, y_exit=y_exit, vmax_o1=vmax_o1, fail=fail))
    if not recs:
        print('no data'); return
    print('N=%d  fail=%d (%.1f%%)' % (len(recs), sum(r['fail'] for r in recs),
                                      100.0 * sum(r['fail'] for r in recs) / len(recs)))
    for k in ('t_o1', 'v_o1', 'v_exit', 'y_exit', 'vmax_o1'):
        vs = [r[k] for r in recs if r[k] is not None]
        if vs:
            print('  %-8s min %.2f  median %.2f  max %.2f' % (k, min(vs), st.median(vs), max(vs)))
    # 分层：v_exit 高低 vs 失败
    ok = [r for r in recs if not r['fail']]
    bad = [r for r in recs if r['fail']]
    for k in ('t_o1', 'v_o1', 'v_exit', 'y_exit'):
        a = [r[k] for r in ok if r[k] is not None]
        b = [r[k] for r in bad if r[k] is not None]
        if a and b:
            print('  %-8s OK median %.2f (n=%d) | BAD median %.2f (n=%d)'
                  % (k, st.median(a), len(a), st.median(b), len(b)))
    print('\n--- 失败明细 ---')
    for r in sorted(bad, key=lambda r: -r['T'])[:15]:
        print('  T=%.2f t_o1=%s v_o1=%s v_exit=%s y_exit=%s' %
              (r['T'], ('%.2f' % r['t_o1']) if r['t_o1'] else 'NA',
               ('%.1f' % r['v_o1']) if r['v_o1'] else 'NA',
               ('%.1f' % r['v_exit']) if r['v_exit'] else 'NA',
               ('%.1f' % r['y_exit']) if r['y_exit'] is not None else 'NA'))


if __name__ == '__main__':
    main()
