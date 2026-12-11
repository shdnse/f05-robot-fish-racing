# -*- coding: utf-8 -*-
"""对比绕障碍1 与 绕障碍3 的引导律工作点，找出 4.65s vs 3.22s 的差距来源。
两者到柱中位距离几乎相同（203 vs 204mm），但每圈耗时差 31%。
候选：① 引导圆半径不同（180 vs 185）② 前瞻弧长相同（95）但半径小→前瞻角大
      ③ 半径小 → 圆周引导与路径的偏差更大 → 反复拉扯
只读档案 + 离线复算，不碰仿真器。
"""
import csv, glob, os, math, statistics as st

ROOT = os.path.dirname(os.path.abspath(__file__))

ORBIT_R_GUIDE = 185.0     # 障碍3
ORBIT_R_GUIDE_1 = 180.0   # 障碍1
ORBIT_LOOKAHEAD = 95.0
BODY_HALF_W = 25.0
PILLAR_HALF = 100.0

print("=" * 70)
print("【离线几何】圆周引导的工作点")
print("=" * 70)
for tag, Rg, cx in [('障碍1', ORBIT_R_GUIDE_1, -750.0), ('障碍3', ORBIT_R_GUIDE, 750.0)]:
    # 引导圆 = 柱心 + (Rg + 柱半宽?) —— 从实测反推引导圆半径
    # 实测鱼中位到柱心 203/204mm。柱半宽 100 → 鱼贴着柱面 103/104mm
    # 引导圆半径应当 ≈ 103 (若引导以柱面为基准) 或 203 (若以柱心为基准)
    look_ang = math.degrees(ORBIT_LOOKAHEAD / Rg)
    print(f"  {tag}: 引导圆 R_g={Rg:.0f}mm  前瞻弧长={ORBIT_LOOKAHEAD:.0f}mm"
          f"  → 前瞻角 = {look_ang:.1f}°")
    print(f"        实测中位到柱心 20{'3' if tag=='障碍1' else '4'}mm"
          f"  → 到柱面 = {203 if tag=='障碍1' else 204 - PILLAR_HALF:.0f}mm")

print()
print("=" * 70)
print("【实测】绕柱段：圆周引导偏差与航向误差")
print("=" * 70)
fs = sorted(glob.glob(os.path.join(ROOT, 'runs', 'fish_run_log_2026*.csv')))[-14:]

def col(r, name):
    v = r.get(name, '')
    try:
        return float(v)
    except Exception:
        return None

for tag, cx, lo_x, hi_x, laps in [('绕1', -750.0, -900, -500, 1), ('绕3', 750.0, 600, 99999, 2)]:
    recs = []
    for f in fs:
        rows = list(csv.DictReader(open(f, encoding='utf-8', errors='ignore')))
        if not rows:
            continue
        tend = max(col(x, 't_run') for x in rows)
        if tend > 20:
            continue
        tc = lambda x: next((col(q, 't_run') for q in rows if col(q, 'x') > x), None)
        if tag == '绕1':
            a, b = tc(-900), tc(-500)
        else:
            a, b = tc(600), tend
        if not (a and b):
            continue
        seg = [x for x in rows if a <= col(x, 't_run') <= b]
        # 到柱心距离的离散度（越小=越贴着圆周走）
        d = [math.hypot(col(x, 'x') - cx, col(x, 'y')) for x in seg]
        # 航向与"切向"的偏差：理想圆周航行时 yaw 应与切向一致
        errs = []
        for x in seg:
            px, py = col(x, 'x') - cx, col(x, 'y')
            rr = math.hypot(px, py)
            if rr < 1:
                continue
            # 逆时针绕柱：切向 = 垂直半径，方向 (-py, px)/r 的某一符号
            # 判定绕行方向：用实际 yaw 与两个候选切向的夹角取小者
            yaw = math.radians(col(x, 'yaw_deg'))
            fw = (math.cos(yaw), math.sin(yaw))
            t1 = (-py / rr, px / rr)
            t2 = (py / rr, -px / rr)
            a1 = math.degrees(math.acos(max(-1, min(1, fw[0]*t1[0] + fw[1]*t1[1]))))
            a2 = math.degrees(math.acos(max(-1, min(1, fw[0]*t2[0] + fw[1]*t2[1]))))
            errs.append(min(a1, a2))
        # 是否有模式切换（mode 列）
        modes = set(x.get('mode', '') for x in seg)
        recs.append((st.median(d), st.pstdev(d), st.median(errs),
                     max(errs), len(seg), modes, b - a))
    if recs:
        print(f"\n  {tag}:")
        print(f"    到柱心距离  中位 {st.median([r[0] for r in recs]):.1f}mm"
              f"   标准差 {st.median([r[1] for r in recs]):.1f}mm")
        print(f"    航向-切向偏差  中位 {st.median([r[2] for r in recs]):.1f}°"
              f"   峰中位 {st.median([r[3] for r in recs]):.1f}°")
        print(f"    段内帧数 中位 {st.median([r[4] for r in recs]):.0f}"
              f"   用时 中位 {st.median([r[6] for r in recs]):.2f}s")
        allm = set()
        for r in recs:
            allm |= r[5]
        print(f"    出现的 mode: {sorted(allm)}")
