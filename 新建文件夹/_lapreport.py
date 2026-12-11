# -*- coding: utf-8 -*-
"""_lapreport.py —— 批次对比报告：以"绕障碍1 过量绕圈(lap1)"为核心指标。

用法：
  python _lapreport.py <标签> [标签2 ...]
  python _lapreport.py            # 自动取 runs/ 下最近 N 局

输出：每局 lap1/lap3/总时/分段；汇总中位、≤14.99s 命中率、lap1 中位。
只读 runs/ 档案 + 官方成绩表，不碰仿真器。
"""
import csv, glob, os, sys, math, statistics as st, re

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, 'runs')
SCORE = os.path.join(HERE, 'Scripts', 'project1.csv')


def load(f):
    return list(csv.DictReader(open(f, encoding='utf-8', errors='ignore')))


def official_times():
    """官方成绩表 -> [(name, sec, stamp)]"""
    out = []
    if not os.path.exists(SCORE):
        return out
    for ln in open(SCORE, encoding='utf-8-sig', errors='ignore'):
        p = [x.strip() for x in ln.split(',')]
        if len(p) < 3:
            continue
        m = re.match(r'(\d+):(\d+(?:\.\d+)?)', p[1])
        if not m:
            continue
        out.append((p[0], int(m.group(1)) * 60 + float(m.group(2))))
    return out


def analyze(f):
    r = load(f)
    if not r:
        return None
    t = [float(x['t_run']) for x in r]
    tend = max(t)
    last = r[-1]
    try:
        lap1 = abs(float(last['lap1']))
        lap3 = abs(float(last['lap3']))
    except Exception:
        lap1 = lap3 = float('nan')

    def tc(xth):
        for q in r:
            if float(q['x']) > xth:
                return float(q['t_run'])
        return None

    def seg(a, b):
        """mode 段耗时"""
        s = 0.0
        for i in range(len(r) - 1):
            if r[i].get('mode') == a:
                s += float(r[i + 1]['t_run']) - float(r[i]['t_run'])
        return s

    # 绕柱段实测半径中位与离散度
    def radstat(cx, lo, hi):
        segs = [x for x in r if lo <= float(x['t_run']) <= hi]
        if len(segs) < 5:
            return float('nan'), float('nan')
        d = [math.hypot(float(x['x']) - cx, float(x['y'])) for x in segs]
        return st.median(d), st.pstdev(d)

    t1a, t1b = tc(-900), tc(-500)
    t3a = tc(600)
    r1, s1 = radstat(-750.0, t1a, t1b) if (t1a and t1b) else (float('nan'),) * 2
    r3, s3 = radstat(750.0, t3a, tend) if t3a else (float('nan'),) * 2

    return dict(f=os.path.basename(f), tend=tend, lap1=lap1, lap3=lap3,
                dur1=(t1b - t1a) if (t1a and t1b) else float('nan'),
                dur3=(tend - t3a) if t3a else float('nan'),
                r1=r1, sd1=s1, r3=r3, sd3=s3,
                orbit=seg('orbit', None), gate=seg('gate', None))


def main():
    args = sys.argv[1:]
    if args:
        files = []
        for tag in args:
            files += sorted(glob.glob(os.path.join(RUNS, f'log_{tag}*.csv')))
        if not files:
            files = sorted(glob.glob(os.path.join(RUNS, f'fish_run_log_*.csv')))[-12:]
    else:
        files = sorted(glob.glob(os.path.join(RUNS, 'fish_run_log_*.csv')))[-14:]

    rows = [a for a in (analyze(f) for f in files) if a]
    ok = [r for r in rows if r['tend'] <= 20]
    bad = [r for r in rows if r['tend'] > 20]
    print(f"有效局 {len(ok)} / 共 {len(rows)}" + (f"（剔除 {len(bad)} 局 >20s）" if bad else ""))
    print()
    hdr = f"{'档案':<22}{'总时':>7}{'lap1':>7}{'lap3':>7}{'绕1s':>7}{'绕3s':>7}{'r1':>6}{'sd1':>6}{'r3':>6}{'sd3':>6}"
    print(hdr)
    print('-' * len(hdr))
    for r in sorted(ok, key=lambda z: z['tend']):
        print(f"{r['f'][15:]:<22}{r['tend']:>7.2f}{r['lap1']:>7.2f}{r['lap3']:>7.2f}"
              f"{r['dur1']:>7.2f}{r['dur3']:>7.2f}{r['r1']:>6.0f}{r['sd1']:>6.1f}{r['r3']:>6.0f}{r['sd3']:>6.1f}")
    print('-' * len(hdr))
    if ok:
        L = lambda k: [r[k] for r in ok if r[k] == r[k]]
        med = lambda k: st.median(L(k)) if L(k) else float('nan')
        print(f"{'中位':<22}{med('tend'):>7.2f}{med('lap1'):>7.2f}{med('lap3'):>7.2f}"
              f"{med('dur1'):>7.2f}{med('dur3'):>7.2f}{med('r1'):>6.0f}{med('sd1'):>6.1f}{med('r3'):>6.0f}{med('sd3'):>6.1f}")
        ts = L('tend')
        print()
        print(f"  最好 {min(ts):.2f}s   中位 {st.median(ts):.2f}s   最差 {max(ts):.2f}s")
        print(f"  ≤14.99s: {sum(1 for x in ts if x<=14.99)}/{len(ts)}"
              f"   ≤15.5s: {sum(1 for x in ts if x<=15.5)}/{len(ts)}"
              f"   <16s: {sum(1 for x in ts if x<16)}/{len(ts)}")
        print(f"  ★ lap1 中位 {st.median(L('lap1')):.3f}  （目标 1.00；基线 1.44）")
        print(f"    lap1 过量 = {st.median(L('lap1'))-1.0:+.3f} 圈 ≈ {max(0,(st.median(L('lap1'))-1.0))*2*math.pi*203/369:.2f}s")


if __name__ == '__main__':
    main()
