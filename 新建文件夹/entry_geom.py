# -*- coding: utf-8 -*-
"""
entry_geom.py —— 过渡几何扫描。

关注：过门直道(y=0) -> 过渡圆3 -> 绕障碍3(2圈) 的入弯。
  climb = 过渡直线段的航向角（越大越难转，实机就在这段跟不上）
  entry = 进入绕柱圆时的圆心角 θ（顺时针绕行，理想是接近 90~125°）
约束：过渡圆2、过渡圆3 都必须与 y=0 相切（保证过门落在 y=0）。
"""
import math

def geom(A, R2, B, R3, R4=200.0, X4=750.0):
    # ---- 圆2 (-A, R2, R2) -> 圆3 (B, R3, R3)，同向 => 外切线 ----
    dx, dy = B - (-A), R3 - R2
    LO = math.hypot(dx, dy)
    if LO + min(R2, R3) < max(R2, R3):
        return None                     # 外切线不存在
    DO = math.atan2(dy, dx)
    if LO < 1e-9:
        return None
    Dl = math.asin(max(-1.0, min(1.0, (R3 - R2) / LO)))
    C2 = math.pi / 2 + DO + (math.pi - Dl)      # path[2]=='L'
    C2_deg = math.degrees(C2 % (2 * math.pi))
    # 检查是否落在 y=0（切线点角 = 270°）
    ok_gate = abs(((C2_deg - 270.0 + 180) % 360) - 180) < 0.6
    # ---- 圆3 (B, R3, R3) -> 圆4 (X4, 0, R4)，反向 => 内切线 ----
    dx2, dy2 = X4 - B, 0.0 - R3
    L2 = math.hypot(dx2, dy2)
    if L2 < R3 + R4:
        return None
    DO2 = math.atan2(dy2, dx2)
    Du = math.asin(max(-1.0, min(1.0, (R3 + R4) / L2)))
    C1 = math.pi / 2 + DO2 + (-math.pi + Du)    # path[3]=='L'
    climb = math.degrees(C1) + 90.0             # 'L' => dir = C+90
    climb = ((climb + 180) % 360) - 180
    # 进入绕柱圆的位置角（path[4]=='R' => dir = ca-90 => ca = dir+90）
    ca = ((climb + 90.0 + 180) % 360) - 180
    # 从切线点到圆心延长线距离（弧长是否为正）
    return dict(ok_gate=ok_gate, climb=climb, ca=ca, L2=L2)


print("当前几何 A=300 R2=200 B=350 R3=160")
g = geom(300, 200, 350, 160)
print("   ", g)
print()
print("  B    R3   过门y=0  入弯航向  入柱圆心角   直线长")
for B in (300, 350, 400, 450, 500, 550):
    for R3 in (120, 140, 160, 180, 200, 220, 250, 300):
        g = geom(300, 200, B, R3)
        if not g:
            continue
        if not g['ok_gate']:
            continue
        print("%5d %5d   %-6s  %7.1f  %8.1f  %8.0f"
              % (B, R3, g['ok_gate'], g['climb'], g['ca'], g['L2']))
