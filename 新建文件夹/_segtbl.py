# -*- coding: utf-8 -*-
"""分段耗时精细表：把每局切成 5 段，看时间花在哪，找 <15s 的提速空间。
只读 runs/ 档案，不碰仿真器。
段定义（按赛道里程碑）：
  S0 起步      x<-1150
  S1 逼近障碍1  -1150..-900  (直线加速段)
  S2 绕障碍1    -900..-500   (圆周引导 1 圈)
  S3 过门走廊   -500..100    (含绕1出口下潜 + 门缝穿越)
  S4 绕障碍3    100..600     (出缝隙爬升 + 绕3 2圈)
  S5 收尾       600..停表
"""
import csv, glob, os, sys, statistics

ROOT = os.path.dirname(os.path.abspath(__file__))
RT = os.path.join(ROOT, 'runs')

def load(f):
    return list(csv.DictReader(open(f, encoding='utf-8', errors='ignore')))

def tcross(rows, xth, rising=True):
    """首次越过 xth 的时刻"""
    for r in rows:
        x = float(r['x'])
        if (x > xth) if rising else (x < xth):
            return float(r['t_run'])
    return None

def seg_profile(rows):
    t = lambda x: tcross(rows, x)
    marks = [(-1150, t(-1150)), (-900, t(-900)), (-500, t(-500)),
             (100, t(100)), (600, t(600))]
    tend = max(float(r['t_run']) for r in rows)
    out = []
    prev = 0.0
    names = ['S0起步', 'S1逼近', 'S2绕1', 'S3过门', 'S4绕3', 'S5收尾']
    vals = [m[1] for m in marks] + [tend]
    for i in range(6):
        cur = vals[i]
        out.append((names[i], (cur - prev) if cur is not None else None))
        prev = cur if cur is not None else prev
    return out, tend

def main():
    pat = sys.argv[1] if len(sys.argv) > 1 else '*'
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    fs = sorted(glob.glob(os.path.join(RT, f'fish_run_log_{pat}.csv')))[-n:]
    rows_all = []
    print(f"分析最近 {len(fs)} 局档案\n")
    hdr = f"{'档案':<22}{'总':>6}" + ''.join(f"{s:>8}" for s in
          ['S0起步','S1逼近','S2绕1','S3过门','S4绕3','S5收尾'])
    print(hdr)
    print('-' * len(hdr))
    segs = {k: [] for k in ['S0起步','S1逼近','S2绕1','S3过门','S4绕3','S5收尾']}
    tots = []
    for f in fs:
        r = load(f)
        if not r:
            continue
        prof, tend = seg_profile(r)
        # 跳过异常局（总时长 > 20s 视为失效局）
        if tend > 20:
            continue
        line = f"{os.path.basename(f)[14:]:<22}{tend:>6.2f}"
        for name, v in prof:
            line += f"{(v if v is not None else -1):>8.2f}"
            if v is not None:
                segs[name].append(v)
        print(line)
        tots.append(tend)
    print('-' * len(hdr))
    if tots:
        line = f"{'中位':<22}{statistics.median(tots):>6.2f}"
        for name in ['S0起步','S1逼近','S2绕1','S3过门','S4绕3','S5收尾']:
            v = segs[name]
            line += f"{(statistics.median(v) if v else -1):>8.2f}"
        print(line)
        line = f"{'最好':<22}{min(tots):>6.2f}"
        for name in ['S0起步','S1逼近','S2绕1','S3过门','S4绕3','S5收尾']:
            v = segs[name]
            line += f"{(min(v) if v else -1):>8.2f}"
        print(line)
        line = f"{'最差':<22}{max(tots):>6.2f}"
        for name in ['S0起步','S1逼近','S2绕1','S3过门','S4绕3','S5收尾']:
            v = segs[name]
            line += f"{(max(v) if v else -1):>8.2f}"
        print(line)
        line = f"{'极差':<22}{max(tots)-min(tots):>6.2f}"
        for name in ['S0起步','S1逼近','S2绕1','S3过门','S4绕3','S5收尾']:
            v = segs[name]
            line += f"{(max(v)-min(v) if v else -1):>8.2f}"
        print(line)
        print(f"\n有效局数 {len(tots)}")

if __name__ == '__main__':
    main()
