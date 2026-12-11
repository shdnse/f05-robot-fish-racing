# -*- coding: utf-8 -*-
"""验证"不可压缩段"是否真的几何锁定，并找物理速度上限。
只读 runs/ 档案 + 离线几何，不碰仿真器。

问题1：S2 绕障碍1 恒为 4.65s —— 是几何锁定还是控制器限制？
       圆周周长 = 2*pi*R_eff，耗时 = 周长 / v。
问题2：S3 过门走廊恒为 1.55s。
问题3：S5 绕障碍3 两圈 6.42s —— 等效半径是多少？比 S2 慢还是快？
问题4：全程平均速度到底是多少（用 S1 纯直线段标定真实 v）。
"""
import csv, glob, os, math, statistics

ROOT = os.path.dirname(os.path.abspath(__file__))
RT = os.path.join(ROOT, 'runs')

def load(f):
    return list(csv.DictReader(open(f, encoding='utf-8', errors='ignore')))

def tcross(rows, xth):
    for r in rows:
        if float(r['x']) > xth:
            return float(r['t_run'])
    return None

def main():
    fs = sorted(glob.glob(os.path.join(RT, 'fish_run_log_2026*.csv')))[-30:]
    recs = []
    for f in fs:
        r = load(f)
        if not r:
            continue
        tend = max(float(x['t_run']) for x in r)
        if tend > 20:
            continue
        recs.append((f, r, tend))
    print(f"有效局 {len(recs)}\n")

    # ---- 问题4：S1 纯直线段标定真实速度 ----
    print("=" * 66)
    print("【问题4】用 S1 直线段（x=-1150→-900，250mm）标定真实航速")
    vs = []
    for f, r, tend in recs:
        t0, t1 = tcross(r, -1150), tcross(r, -900)
        if t0 is not None and t1 is not None and t1 > t0:
            vs.append(250.0 / (t1 - t0))
    if vs:
        print(f"  S1 段平均航速  中位 {statistics.median(vs):.1f} mm/s   范围 {min(vs):.1f}~{max(vs):.1f}")

    # ---- 问题1/3：绕柱段的等效半径 ----
    print()
    print("=" * 66)
    print("【问题1/3】绕柱段等效半径反推（假设匀速 v，绕柱为匀角速度圆周）")
    for tag, xlo, xhi, laps in [('S2 绕障碍1', -900, -500, 1), ('S5 绕障碍3', 600, 9999, 2)]:
        rs, ws = [], []
        for f, r, tend in recs:
            ta, tb = tcross(r, xlo), tcross(r, xhi)
            if ta is None or tb is None or tb <= ta:
                continue
            dt = tb - ta
            # 该段内 yaw 累计转过的总角度（度）
            seg = [x for x in r if ta <= float(x['t_run']) <= tb]
            if len(seg) < 3:
                continue
            yaw = [math.radians(float(x['yaw_deg'])) for x in seg]
            spin = sum(abs(yaw[i+1] - yaw[i]) for i in range(len(yaw)-1))
            # 消除 yaw 回绕
            spin = 0.0
            for i in range(len(yaw)-1):
                d = yaw[i+1] - yaw[i]
                while d > math.pi: d -= 2*math.pi
                while d < -math.pi: d += 2*math.pi
                spin += abs(d)
            beta = spin / (2*math.pi*laps)   # 每圈转过角
            if beta > 1e-3:
                R = (dt * 347.0) / (beta)    # R = 弧长/beta, 弧长≈v*dt
                rs.append(R); ws.append(beta)
        if rs:
            print(f"  {tag}: 用时中位 "
                  f"{statistics.median([tcross(r,xhi)-tcross(r,xlo) for f,r,t2 in recs if tcross(r,xlo) and tcross(r,xhi)]):.2f}s"
                  f"  等效半径 中位 {statistics.median(rs):.0f}mm"
                  f"  每圈转过角 中位 {math.degrees(statistics.median(ws)):.1f}°")

    # ---- 问题2：S3 走廊 ----
    print()
    print("=" * 66)
    print("【问题2】S3 过门走廊 x=-500→100（600mm）")
    for f, r, tend in recs[:5]:
        t0, t1 = tcross(r, -500), tcross(r, 100)
        if t0 and t1:
            print(f"  {os.path.basename(f)[14:]}  {t1-t0:.2f}s  → 等效均速 {600/(t1-t0):.0f} mm/s")

    # ---- 汇总：若 S4+S5 达到 S2 的效率，总时能到多少 ----
    print()
    print("=" * 66)
    print("【提速空间推算】")
    seg_med = {}
    keys = [('S0', None, -1150), ('S1', -1150, -900), ('S2', -900, -500),
            ('S3', -500, 100), ('S4', 100, 600), ('S5', 600, None)]
    for name, a, b in keys:
        vals = []
        for f, r, tend in recs:
            ta = 0.0 if a is None else tcross(r, a)
            tb = tend if b is None else tcross(r, b)
            if ta is not None and tb is not None:
                vals.append(tb - ta)
        seg_med[name] = statistics.median(vals)
    tot = sum(seg_med.values())
    for k in ['S0', 'S1', 'S2', 'S3', 'S4', 'S5']:
        print(f"  {k}: {seg_med[k]:.2f}s   ({seg_med[k]/tot*100:.1f}%)")
    print(f"  合计: {tot:.2f}s")
    print()
    print("  若 S4+S5 各压缩 10%，总时 = {:.2f} s".format(tot - 0.10*(seg_med['S4']+seg_med['S5'])))
    print("  若 S2+S4+S5 各压缩 10%，总时 = {:.2f} s".format(tot - 0.10*(seg_med['S2']+seg_med['S4']+seg_med['S5'])))
    var = seg_med['S2']+seg_med['S4']+seg_med['S5']
    print("  达到 14.99s 需要压缩 {:.2f} s（占 S2+S4+S5 的 {:.1f}%）".format(tot-14.99, (tot-14.99)/var*100))

if __name__ == '__main__':
    main()
