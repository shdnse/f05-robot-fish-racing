# -*- coding: utf-8 -*-
"""
================================================================================
 【历史记录·已证伪】曾被模型预测为 15 秒的版本 —— 请勿用于比赛
================================================================================
 这个文件保留下来是为了让你亲眼核对「15 秒」这个说法。

 它当时依据的假设：
   手册"鱼尾摆动频率与动力成正比"  =>  把 TAIL_FREQ 从 1.8 提到 3.6 就能提速
   内置运动学模型据此预测：v∝f 时 10.78s，v∝√f 时 14.08s，最坏 14.08s < 15s

 实机验证结果（2026-09-28 23:28 用本文件参数在仿真器里跑）：
   * 日志实测尾摆振荡频率 = 3.75 Hz（说明 TAIL_FREQ=3.6 确实生效了）
   * 但鱼的平均速度 = 345 mm/s，与 TAIL_FREQ=1.8 时的 347 mm/s 完全相同
   * 对照：参考脚本 test.py（1.8Hz、推力用满 50）速度中位也只有 342 mm/s
   => 该仿真器里"提高尾摆频率并不能提速"，本文件的提速前提不成立，
      **15 秒预测被实机数据证伪，勿用于比赛**。

 真正可用的版本请用同目录的 test-codex2.py（已按实机标定重新调参，
 模型预测 19.93s / 最小间隙 25.6mm，实测基准与模型误差仅 0.8%）。

 本文件内容 = 当时的 15s 候选参数（TAIL_FREQ=3.6, TAIL_AMP=20.5,
 TURN_ASSIST_GAIN=0.6, ORBIT_K=4, PATH_A/PATH_R2=240/160, PATH_B/PATH_R3=240/150,
 FORCE_ORBIT=40），仅作存档与对照。
================================================================================
"""
"""
============================================================
 F05 个人赛 · 水中机器鱼仿真组（第三赛季）· 科目一：障碍竞速
 参赛队ID：F05012589
------------------------------------------------------------
 任务：起点 -> 绕障碍1(1圈) -> 从障碍2中间穿过 -> 绕障碍3(2圈) -> 终点
 排名：完赛用时升序；超过 60s 记为失败。

 场地（坐标单位 mm，水池 3000 x 2000 x 1500，底面中心为原点）：
     起点  (-1250, 0, 340)      终点  (1250, 0, 340)
     障碍1 单柱   (-750,   0)     -> 绕 1 圈
     障碍2 双柱   (   0, +175) 与 (   0, -175)  -> 中间 150mm 缝隙，需"穿过"
     障碍3 单柱   (750,    0)     -> 绕 2 圈
     柱体 200 x 200 x 1500（半宽 100）

 控制量硬性限制（不能越界）：
     tail_target_angel            鱼尾舵机角   -80° ~ +80°
     wing_force_left/right        胸鳍推力     |F| <= 50
     wing_target_angel_left/right 胸鳍转角     沿 y 轴自由旋转
 其中胸鳍转角语义：0°=向上推(上浮抬头)，-45°=朝前上(缓前进)，
     -90°=完全朝前(z/pitch 不变)，-100°=朝前偏下(缓下潜)。
     => 巡航时用 -90°，推力全部用于前进，鱼不会上浮/下沉。

 本文件的设计（相对"框架示例"的改进点）：
   1) 路径：Dubins（直线+相切圆弧）离线生成，全程无折点、航向连续。
   2) 引导：三种模式自动切换——
        orbit  绕柱段：圆周向量场 + 半径闭环，主动把半径压在 200mm；
        gate   过门段：把目标钉在 y=0 直线上，杜绝漂移撞柱；
        path   其余段：变前瞻纯追踪（越靠近障碍前瞻越小，防切内弯）。
   3) 控制：鱼尾 = 正弦摆动 + 航向 PID；绕柱时段提高推力；
        并用左右胸鳍差动推力辅助转向（总推力不变），提升贴圈能力。
   4) 深度：胸鳍角 -90° + 温和闭环修正，稳定在 z=340。
   5) 日志：每帧记录全部状态到 fish_run_log.csv（含碰撞间隙/绕圈进度），
        跑完自动写 fish_run_summary.txt，便于复盘定位问题。
============================================================
"""

import math
import os
import time
import atexit
import traceback
from typing import List, Tuple, Optional

import cue as mycue


# ======================== 一、场地 / 规则常量 ========================

POOL_HALF_X = 1500.0            # 水池半长
POOL_HALF_Y = 1000.0            # 水池半宽
TARGET_Z = 340.0                # 目标泳层

START = (-1250.0, 0.0)
FINISH = (1250.0, 0.0)

OBS_1 = (-750.0, 0.0)           # 障碍1 单柱
GATE_UPPER = (0.0, 175.0)       # 障碍2 上门柱
GATE_LOWER = (0.0, -175.0)      # 障碍2 下门柱
OBS_3 = (750.0, 0.0)            # 障碍3 单柱

OBS_HALF = 100.0                # 柱体半宽（200 x 200）
ORBIT_R = 200.0                 # 绕柱半径（柱心 -> 航线中心线）
ORBIT_DIR = -1.0                # -1 = 顺时针（与 path 中的 'R' 一致）

WING_FORCE_LIMIT = 50.0         # 规则：推力 <= 50
TAIL_LIMIT = 80.0               # 规则：鱼尾角 -80 ~ +80

# 鱼体俯视几何（pivot = 鱼身中心）
BODY_FRONT = 105.0              # pivot 到吻端
BODY_BACK = 135.0               # pivot 到尾尖
BODY_HALF_W = 25.0              # 半宽

# ------------------------ 可调参数区（由 tune_fish.py 自动搜索） ------------------------
# 规则硬限：胸鳍推力 |F| <= 50；鱼尾角 -80 ~ +80
# 依据《使用手册》：“鱼尾摆动是仿真鱼游动及转向的主要动力方式，摆动频率与动力成正比”
#   => TAIL_FREQ 是主要提速手段；实测 177 份 trace 中 wing 推力与平均速度相关系数仅 0.048。

# 运动整定
FORCE_CRUISE = 33             # 巡航推力（<=50）
FORCE_ORBIT = 40              # 绕柱推力（<=50）
TAIL_FREQ = 3.6                # 尾摆频率 Hz（基准 1.8 = 已验证策略取值；提高->更快）
TAIL_AMP = 20.5                 # 尾摆幅度（度）
YAW_KP, YAW_KI, YAW_KD = 2.2, 0.01, 0.95

WING_ANGLE_BASE = -90.0         # 胸鳍基准角（纯前进）
WING_ANGLE_MIN, WING_ANGLE_MAX = -106.0, -72.0

TURN_ASSIST_MAX = 10.0          # 差动推力辅助转向上限
TURN_ASSIST_GAIN = 0.6

# 航迹几何（过渡圆节点，(-a, +r2) 与 (+b, +r3)，公切线正好 y=0）
PATH_A, PATH_R2 = 240, 160
PATH_B, PATH_R3 = 240, 150
PATH_CIRCLES1, PATH_CIRCLES3 = 1, 2      # 绕障碍1/障碍3 的整圈数

# 引导参数
LOOKAHEAD_MIN, LOOKAHEAD_MAX = 60.0, 170.0
LOOKAHEAD_GAIN = 0.25           # 前瞻 = 下限 + GAIN * 速度
LOOKAHEAD_NEAR = 95           # 障碍区(|x|<LOAD_NEAR_X)收缩后的前瞻
LOOKAHEAD_NEAR_X = 520.0
CORRIDOR_XMIN, CORRIDOR_XMAX = -420.0, 400.0   # 过门直道识别范围
ORBIT_K = 4                   # 绕柱径向回中增益
ORBIT_LOOKAHEAD = 110


# ======================== 二、路径生成（Dubins） ========================

def theta(T):
    """角度标准化到 [0, 2π)"""
    return T % (2 * math.pi)


def up_theta(T, B):
    """返回 >= theta(B) 且模 2π 等于 T 的角度（处理圆弧缠绕）"""
    return theta(B) + theta(T - B)


def _clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def _norm_angle(a):
    """角度标准化到 [-π, π]"""
    return math.atan2(math.sin(a), math.cos(a))


class Points:
    """路径节点：r>0 表示圆弧（x,y 为圆心），r=0 表示路径点。"""

    def __init__(self, x, y, r, circles):
        self.x, self.y, self.r, self.circles = x, y, r, circles
        self.ARR = None
        self.DEP = None


class Dubins:
    """相邻节点用公切线连接、节点处为圆弧，得到航向连续的路径。"""

    def __init__(self, points_list, path):
        self.points = [Points(p[0], p[1], p[2], p[3]) for p in points_list]
        self.path = path
        self.RAT = True
        self.points[0].ARR = 0
        self.points[-1].DEP = 0
        self.set_arr_dep()
        self.sampled_points = []

    def calculate_arr_dep(self, i):
        C_1 = C_2 = None
        if not self.RAT:
            return C_1, C_2
        dx = self.points[i + 1].x - self.points[i].x
        dy = self.points[i + 1].y - self.points[i].y
        L_O = math.hypot(dx, dy)
        if L_O < 1e-9:
            self.RAT = False
            return None, None
        D_O = theta(math.atan2(dy, dx))
        if self.path[i] == self.path[i + 1]:
            # 同向圆弧 -> 外切线
            if L_O + min(self.points[i + 1].r, self.points[i].r) < \
                    max(self.points[i + 1].r, self.points[i].r):
                self.RAT = False
            else:
                D_like = math.asin(_clamp(
                    (self.points[i + 1].r - self.points[i].r) / L_O, -1.0, 1.0))
                C_1 = C_2 = math.pi / 2 + D_O + (
                    D_like if self.path[i] == "R" else math.pi - D_like)
        else:
            # 反向圆弧 -> 内切线
            if L_O < self.points[i + 1].r + self.points[i].r:
                self.RAT = False
            else:
                D_unlike = math.asin(_clamp(
                    (self.points[i + 1].r + self.points[i].r) / L_O, -1.0, 1.0))
                C_1 = math.pi / 2 + D_O + (
                    -D_unlike if self.path[i] == "R" else -math.pi + D_unlike)
                C_2 = 3 * math.pi / 2 + D_O + (
                    -D_unlike if self.path[i] == "R" else -math.pi + D_unlike)
        return C_1, C_2

    def tidy_arr_dep(self, i):
        if self.path[i] == "R":
            return (up_theta(theta(self.points[i].ARR), theta(self.points[i].DEP)),
                    theta(self.points[i].DEP))
        return (theta(self.points[i].ARR),
                up_theta(theta(self.points[i].DEP), theta(self.points[i].ARR)))

    def set_arr_dep(self):
        for i in range(len(self.points) - 1):
            self.points[i].DEP, self.points[i + 1].ARR = self.calculate_arr_dep(i)
            if not self.RAT:
                break
        if self.RAT:
            for i in range(len(self.points)):
                self.points[i].ARR, self.points[i].DEP = self.tidy_arr_dep(i)

    def sample_path_points(self, step=8):
        """按弧长均匀采样，返回 (x, y, 340, cos(dir), sin(dir), 0)。"""
        if not self.RAT:
            return []
        out = []
        for i in range(len(self.points)):
            p = self.points[i]
            if p.r > 0:
                ad = p.DEP - p.ARR
                total = ad + 2 * math.pi * p.circles * (1 if ad >= 0 else -1)
                arc = abs(total) * p.r
                n = int(arc / step) + 1
                for j in range(n):
                    t = j / max(1, n - 1)
                    ca = p.ARR + t * total
                    x = p.x + p.r * math.cos(ca)
                    y = p.y + p.r * math.sin(ca)
                    d = ((ca - math.pi / 2) if self.path[i] == 'R'
                         else (ca + math.pi / 2)) % (2 * math.pi)
                    out.append((x, y, 340, math.cos(d), math.sin(d), 0))
            if i < len(self.points) - 1:
                q = self.points[i + 1]
                sx = p.x + p.r * math.cos(p.DEP)
                sy = p.y + p.r * math.sin(p.DEP)
                ex = q.x + q.r * math.cos(q.ARR)
                ey = q.y + q.r * math.sin(q.ARR)
                ln = math.hypot(ex - sx, ey - sy)
                ld = math.atan2(ey - sy, ex - sx)
                n = int(ln / step) + 1
                for j in range(n):
                    t = j / max(1, n - 1)
                    out.append((sx + t * (ex - sx), sy + t * (ey - sy), 340,
                                math.cos(ld), math.sin(ld), 0))
        return out


def generate_path(step=8):
    """
    赛道航线。节点与路径类型经几何校验：
        起点 -> 绕障碍1(1圈) -> 过渡弧 -> 过渡弧 -> 绕障碍3(2圈) -> 终点
    关键性质：
      * 全程无折点（航向连续，机械鱼跟得住）；
      * 两个过渡圆的圆心都在 y=r 上方，其公切线正好是 y=0，
        所以机械鱼会"正对、居中、平直"地穿过 (0,+175)/(0,-175) 的缝隙；
      * 过渡圆位置(a,r2,b,r3)=(280,170,300,150) 是参数搜索的结果：
        在 12 组"真实标定 ± 裕量"的动力学工况下，它把过门处的最低
        间隙从 ~0.9mm（旧值 a=340）提到 ~9.4mm，且路径长度只差 0.3%。
        关键：a 越小，过渡弧越早把航向喂给过门直线段；a=340 时鱼带着
        残余横偏冲进门缝，前外角几乎擦到下方门柱顶面(y=-75)。
    """
    points_list = [(-1250.0,         0.0,      0.0, 0),
                   ( -750.0,         0.0,    200.0, PATH_CIRCLES1),   # 障碍1
                   (-PATH_A,      PATH_R2, PATH_R2, 0),               # 过渡弧
                   ( PATH_B,      PATH_R3, PATH_R3, 0),               # 过渡弧
                   (  750.0,         0.0,    200.0, PATH_CIRCLES3),   # 障碍3
                   ( 1250.0,         0.0,      0.0, 0)]
    path = 'LRLLRR'
    d = Dubins(points_list, path)
    return d.sample_path_points(step=step)


# ======================== 三、控制器 ========================

class PIDController:
    """航向 PID（输入单位：度）"""

    def __init__(self, kp=YAW_KP, ki=YAW_KI, kd=YAW_KD, max_integral=50.0):
        self.kp, self.ki, self.kd = kp, ki, kd
        self.max_integral = max_integral
        self.error_prev = 0.0
        self.integral = 0.0
        self.output = 0.0

    def calculate(self, error, dt=0.016):
        p = self.kp * error
        self.integral = _clamp(self.integral + error * dt,
                               -self.max_integral, self.max_integral)
        i = self.ki * self.integral
        d = self.kd * (error - self.error_prev) / dt if dt > 0 else 0.0
        self.output = p + i + d
        self.error_prev = error
        return self.output

    def reset(self):
        self.error_prev = 0.0
        self.integral = 0.0
        self.output = 0.0


class PathGuide:
    """
    路径跟踪器：把"我在哪"翻译成"该朝哪走"。
    三种模式（orbit / gate / path）按当前路径索引自动切换。
    """

    def __init__(self, path_points, orbit_r=ORBIT_R):
        self.pts = [(float(p[0]), float(p[1])) for p in path_points]
        self.n = len(self.pts)
        self.idx = 0
        self.orbit_r = orbit_r
        self.prev = None
        self.speed = 0.0
        self.mode = 'path'
        self.orbits = self._find_orbits()
        self.corridor = self._find_corridor()
        print("[path] samples=%d orbits=%s corridor=%s"
              % (self.n, [(o['i0'], o['i1']) for o in self.orbits], self.corridor))

    # ---------- 区间识别 ----------
    def _find_orbits(self):
        """找出落在 ORBIT_R 圆上的连续采样区间，即真正的绕柱段。"""
        found = []
        for center in (OBS_1, OBS_3):
            on = [abs(math.hypot(x - center[0], y - center[1]) - self.orbit_r) < 8.0
                  for (x, y) in self.pts]
            i = 0
            while i < self.n:
                if not on[i]:
                    i += 1
                    continue
                j = i
                while j + 1 < self.n and on[j + 1]:
                    j += 1
                if j - i >= 80:                       # 至少 640mm 弧长
                    found.append(dict(center=center, sign=ORBIT_DIR, i0=i, i1=j))
                i = j + 1
        found.sort(key=lambda o: o['i0'])
        return found

    def _find_corridor(self):
        """找出 y≈0 的过门直道区间。"""
        idx = [i for i, (x, y) in enumerate(self.pts)
               if abs(y) <= 1.5 and CORRIDOR_XMIN <= x <= CORRIDOR_XMAX]
        if len(idx) < 10:
            return None
        return (idx[0], idx[-1])

    # ---------- 速度估计 + 索引推进 ----------
    def update(self, x, y, now=None):
        now = time.monotonic() if now is None else now
        if self.prev is not None:
            dt = now - self.prev[2]
            if dt > 1e-6:
                v = math.hypot(x - self.prev[0], y - self.prev[1]) / dt
                dtc = _clamp(dt, 1e-3, 0.1)
                self.speed += (dtc / (0.15 + dtc)) * (v - self.speed)
        self.prev = (x, y, now)

        hi = min(self.n - 1, self.idx + 80)
        best, best_d = self.idx, 1e18
        for i in range(self.idx, hi + 1):
            d = math.hypot(self.pts[i][0] - x, self.pts[i][1] - y)
            if d < best_d:
                best_d, best = d, i
        if best_d < 200.0 and best > self.idx:
            self.idx = best
        return best_d

    # ---------- 前瞻 ----------
    def _lookahead(self, x):
        L = LOOKAHEAD_MIN + LOOKAHEAD_GAIN * self.speed
        if abs(x) < LOOKAHEAD_NEAR_X:     # 障碍区：收缩前瞻，避免切内弯
            L = min(L, LOOKAHEAD_NEAR)
        return _clamp(L, LOOKAHEAD_MIN, LOOKAHEAD_MAX)

    # ---------- 目标点 ----------
    def desired_point(self, x, y):
        # 1) 绕柱：圆周向量场 + 半径闭环
        for orb in self.orbits:
            if orb['i0'] <= self.idx <= orb['i1']:
                cx, cy = orb['center']
                rx, ry = x - cx, y - cy
                r = math.hypot(rx, ry)
                if r > 1e-3:
                    s = orb['sign']
                    tx, ty = s * (-ry / r), s * (rx / r)     # 单位切向
                    # 归一化半径误差（无量纲），否则径向项会盖掉切向项
                    e = (r - self.orbit_r) / self.orbit_r
                    k = ORBIT_K
                    vx = tx - k * e * (rx / r)               # 径向回中
                    vy = ty - k * e * (ry / r)
                    nv = math.hypot(vx, vy) or 1.0
                    L = ORBIT_LOOKAHEAD
                    self.mode = 'orbit'
                    return x + L * vx / nv, y + L * vy / nv, 'orbit'
        # 2) 过门：目标钉在 y = 0
        if self.corridor and self.corridor[0] <= self.idx <= self.corridor[1]:
            L = self._lookahead(x)
            self.mode = 'gate'
            return x + L, 0.0, 'gate'
        # 3) 常规纯追踪
        L = self._lookahead(x)
        acc = 0.0
        i = self.idx
        while i + 1 < self.n and acc < L:
            acc += math.hypot(self.pts[i + 1][0] - self.pts[i][0],
                              self.pts[i + 1][1] - self.pts[i][1])
            i += 1
        self.mode = 'path'
        return self.pts[i][0], self.pts[i][1], 'path'

    def finished(self):
        return self.idx >= self.n - 1


class SwimController:
    """
    航向 -> 鱼尾角；胸鳍给前进推力（可差动辅助转向）。
        tail  = 幅度 * sin(相位) + PID(航向误差)
        推力  = 巡航/绕柱基准 ± 差动辅助（总推力不变）
    """

    def __init__(self):
        self.pid = PIDController()
        self.phase = 0.0
        self.last_time = None
        self.last_tail = 0.0
        self.last_force = FORCE_CRUISE

    def step(self, current_yaw, target_direction, mode, now=None):
        now = time.monotonic() if now is None else now
        if self.last_time is None:
            dt = 1.0 / 60.0
        else:
            dt = _clamp(now - self.last_time, 0.004, 0.1)
        self.last_time = now

        err = _norm_angle(target_direction - current_yaw)
        err_deg = math.degrees(err)
        corr = self.pid.calculate(err_deg, dt)
        corr = _clamp(corr, -TAIL_LIMIT * 0.8, TAIL_LIMIT * 0.8)
        tail = _clamp(TAIL_AMP * math.sin(self.phase) + corr,
                      -TAIL_LIMIT, TAIL_LIMIT)

        base = FORCE_ORBIT if mode == 'orbit' else FORCE_CRUISE
        # 差动推力辅助转向：需要右转(顺时针)时左鳍加力、右鳍减力
        if mode == 'orbit' or mode == 'gate':
            assist = _clamp(-TURN_ASSIST_GAIN * err_deg,
                            -TURN_ASSIST_MAX, TURN_ASSIST_MAX)
        else:
            assist = 0.0
        wl = _clamp(base + assist, -WING_FORCE_LIMIT, WING_FORCE_LIMIT)
        wr = _clamp(base - assist, -WING_FORCE_LIMIT, WING_FORCE_LIMIT)

        self.phase = (self.phase + 2 * math.pi * TAIL_FREQ * dt) % (2 * math.pi)
        self.last_tail, self.last_force = tail, base
        return tail, wl, wr


class DepthController:
    """以 z=340 为目标，输出两侧相同的胸鳍角（度）。-90° = 纯前进。"""

    def __init__(self, target_z=TARGET_Z, base_angle=WING_ANGLE_BASE,
                 kp=0.015, kv=0.03, pitch_gain=1.0,
                 max_correction=14.0, slew_rate=40.0):
        self.target_z = target_z
        self.base_angle = base_angle
        self.kp, self.kv, self.pitch_gain = kp, kv, pitch_gain
        self.max_correction, self.slew_rate = max_correction, slew_rate
        self.start_time = None
        self.prev_time = None
        self.prev_z = None
        self.vertical_speed = 0.0
        self.pitch_deg = 0.0
        self.angle = base_angle
        self.elapsed = 0.0
        self.last_log_time = -1.0

    def calculate(self, z, fx, fy, fz, now=None):
        now = time.monotonic() if now is None else now
        if not all(math.isfinite(v) for v in (z, fx, fy, fz, now)):
            return self.angle
        self.pitch_deg = math.degrees(math.atan2(fz, math.hypot(fx, fy)))
        if self.prev_time is None:
            self.start_time = self.prev_time = now
            self.prev_z = z
            return self.angle
        raw_dt = now - self.prev_time
        if raw_dt <= 0.0:
            return self.angle
        dt = min(raw_dt, 0.1)
        self.elapsed = now - self.start_time
        raw_vz = _clamp((z - self.prev_z) / raw_dt, -600.0, 600.0)
        blend = dt / (0.12 + dt)
        self.vertical_speed += blend * (raw_vz - self.vertical_speed)
        # 过高/上浮/抬头 -> 向下修正；过低/下沉/低头 -> 向上修正
        correction = (self.kp * (self.target_z - z)
                      - self.kv * self.vertical_speed
                      - self.pitch_gain * self.pitch_deg)
        correction = _clamp(correction, -self.max_correction, self.max_correction)
        requested = _clamp(self.base_angle + correction,
                           WING_ANGLE_MIN, WING_ANGLE_MAX)
        mc = self.slew_rate * dt
        self.angle += _clamp(requested - self.angle, -mc, mc)
        self.prev_z, self.prev_time = z, now
        return self.angle


# ======================== 四、诊断（绕圈 / 过门 / 碰撞间隙） ========================

def rect_clear(px, py, cx, cy, half=OBS_HALF):
    """点到正方形柱体的有符号距离：>0 间隙，<0 侵入深度。"""
    dx = abs(px - cx) - half
    dy = abs(py - cy) - half
    if dx > 0 or dy > 0:
        return math.hypot(max(dx, 0.0), max(dy, 0.0))
    return max(dx, dy)


BODY_US = (-BODY_BACK, -BODY_BACK * 0.5, 0.0, BODY_FRONT * 0.5, BODY_FRONT)
BODY_VS = (-BODY_HALF_W, 0.0, BODY_HALF_W)
OBSTACLES = (OBS_1, GATE_UPPER, GATE_LOWER, OBS_3)


def body_clearance(x, y, yaw):
    """鱼体（含头尾）对全部柱体的最小有符号间隙。"""
    cs, sn = math.cos(yaw), math.sin(yaw)
    m = 1e9
    for u in BODY_US:
        for v in BODY_VS:
            px = x + u * cs - v * sn
            py = y + u * sn + v * cs
            for (cx, cy) in OBSTACLES:
                d = rect_clear(px, py, cx, cy)
                if d < m:
                    m = d
    return m


class Diag:
    """累计绕圈进度 / 过门 / 到终点，用于日志复盘。"""

    def __init__(self):
        self.lap1 = 0.0
        self.lap3 = 0.0
        self._p1 = None
        self._p3 = None
        self.gate_pass = 0
        self._prev_x = None
        self.finished = False
        self.min_clear = 1e9
        self.min_clear_at = None

    def update(self, x, y, yaw):
        # 绕圈：靠近柱体时累计航向扫过的角度
        for center, key in ((OBS_1, 'lap1'), (OBS_3, 'lap3')):
            cx, cy = center
            if math.hypot(x - cx, y - cy) < 330.0:
                a = math.atan2(y - cy, x - cx)
                prev = self._p1 if key == 'lap1' else self._p3
                if prev is not None:
                    da = (a - prev + math.pi) % (2 * math.pi) - math.pi
                    setattr(self, key, getattr(self, key) + da / (2 * math.pi))
            else:
                if key == 'lap1':
                    self._p1 = None
                else:
                    self._p3 = None
                continue
            if key == 'lap1':
                self._p1 = a
            else:
                self._p3 = a
        # 过门：跨越 x=0 且 |y| 在缝隙内
        if self._prev_x is not None and (self._prev_x < 0) != (x < 0) and abs(y) < 90.0:
            self.gate_pass += 1
        self._prev_x = x
        if x >= 1200.0:
            self.finished = True
        c = body_clearance(x, y, yaw)
        if c < self.min_clear:
            self.min_clear = c
            self.min_clear_at = (round(x, 1), round(y, 1), round(math.degrees(yaw), 1))


# ======================== 五、日志（每帧记录 + 收尾摘要） ========================

try:
    _HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    _HERE = os.getcwd()
if not os.path.isdir(_HERE):
    _HERE = os.getcwd()

LOG_CSV = os.path.join(_HERE, 'fish_run_log.csv')
LOG_SUMMARY = os.path.join(_HERE, 'fish_run_summary.txt')

LOG_HEADER = (
    'frame,t_run,wall,x,y,z,yaw_deg,pitch_deg,roll_deg,'
    'fwd_x,fwd_y,fwd_z,speed,'
    'mode,path_idx,tgt_x,tgt_y,des_dir_deg,yaw_err_deg,'
    'tail_cmd,wing_l,wing_r,wing_angle,'
    'd_obs1,d_gateU,d_gateL,d_obs3,body_clear,'
    'lap1,lap3,gate_pass,at_finish\n')

_log_file = None
_log_state = {'frame': 0, 'rows': 0, 'err': 0, 'last_write': -1.0}


def _open_log():
    global _log_file
    try:
        _log_file = open(LOG_CSV, 'w')
        _log_file.write(LOG_HEADER)
        _log_file.flush()
    except Exception as exc:                       # 日志失败也不能影响控制
        print('[log] 无法打开日志文件 %s : %s' % (LOG_CSV, exc))
        _log_file = None
    print('[log] 每帧日志 -> %s' % LOG_CSV)
    print('[log] 收尾摘要 -> %s' % LOG_SUMMARY)


def _fmt(v):
    """CSV 单元格格式化：bool -> 0/1；int -> %d；str(如 mode) -> 原样；其余 -> %.4f"""
    if isinstance(v, bool):
        return '1' if v else '0'
    if isinstance(v, int):
        return '%d' % v
    if isinstance(v, str):
        return v
    return '%.4f' % v


def _write_row(row):
    # 仿真 tick 约 60Hz(16.7ms)，阈值取 5ms => 基本"每帧都记"；
    # 仅当回调被异常高速调用时才限流，避免日志爆量。
    if (time.monotonic() - _log_state['last_write']) < 0.005:
        return
    _log_state['last_write'] = time.monotonic()
    _log_state['frame'] += 1
    row[0] = _log_state['frame']
    if _log_file is None:
        return
    try:
        _log_file.write(','.join(_fmt(v) for v in row) + '\n')
        _log_file.flush()
        _log_state['rows'] = _log_state.get('rows', 0) + 1
    except Exception:
        # 只报前几次，避免刷屏；不静默吞掉（否则日志会"看起来在写、其实为空"）
        _log_state['err'] = _log_state.get('err', 0) + 1
        if _log_state['err'] <= 3:
            traceback.print_exc()


# ======================== 六、主程序 ========================

points = generate_path()
guide = PathGuide(points)
swim = SwimController()
depth = DepthController()
diag = Diag()
T0 = None

_open_log()


def _summary():
    """退出时写一份人类可读的复盘摘要。"""
    try:
        lines = []
        lines.append('================ 机械鱼运行摘要 ================')
        lines.append('日志文件: %s' % LOG_CSV)
        lines.append('总用时(仿真内): %.2f s' % (depth.elapsed if depth.elapsed else 0.0))
        lines.append('写入帧数: %d 行（日志实际落盘）%s'
                     % (_log_state.get('rows', 0),
                        ('' if not _log_state.get('err') else
                         '  写入异常 %d 次!' % _log_state['err'])))
        # 绕圈量 = 柱心视角累计转角（顺时针为负，取绝对值）；含入弯/出弯，
        # 所以会略大于路径设计值（1 圈 / 2 圈），只要 >= 设计值即达标。
        lines.append('绕障碍1累计转角: %.2f 圈 (路径设计1圈, 要求 >= 1)' % abs(diag.lap1))
        lines.append('绕障碍3累计转角: %.2f 圈 (路径设计2圈, 要求 >= 2)' % abs(diag.lap3))
        lines.append('穿过障碍2次数(|y|<90 跨越 x=0): %d' % diag.gate_pass)
        lines.append('到达终点(x>=1200): %s' % ('是' if diag.finished else '否'))
        lines.append('鱼体最小间隙: %.1f mm  位置=%s (负值表示撞柱)'
                     % (diag.min_clear, diag.min_clear_at))
        lines.append('------------------------------------------------')
        if not _log_state.get('rows') or _log_state.get('err'):
            lines.append('警告: 日志未正常落盘（rows=%d err=%d），诊断可能不完整'
                         % (_log_state.get('rows', 0), _log_state.get('err', 0)))
        if diag.min_clear < 0:
            lines.append('结论: 发生碰撞（见日志最小间隙处前后若干帧）')
        elif abs(diag.lap1) < 0.95 or abs(diag.lap3) < 1.95:
            lines.append('结论: 绕圈不足，未完成规定圈数')
        elif not diag.finished:
            lines.append('结论: 未记录到到达终点')
        else:
            lines.append('结论: 全程完成且无碰撞')
        lines.append('================================================')
        open(LOG_SUMMARY, 'w').write('\n'.join(lines) + '\n')
        print('[log] 摘要已写入 %s' % LOG_SUMMARY)
        for ln in lines:
            print(ln)
    except Exception:
        traceback.print_exc()
    try:
        if _log_file is not None:
            _log_file.close()
    except Exception:
        pass


atexit.register(_summary)


def avoid_walls(x, y, dx, dy, margin=280.0):
    """靠近池壁时给一个向内的排斥分量。"""
    ax = ay = 0.0
    if x > POOL_HALF_X - margin:
        ax -= (x - (POOL_HALF_X - margin)) / margin
    elif x < -POOL_HALF_X + margin:
        ax += ((-POOL_HALF_X + margin) - x) / margin
    if y > POOL_HALF_Y - margin:
        ay -= (y - (POOL_HALF_Y - margin)) / margin
    elif y < -POOL_HALF_Y + margin:
        ay += ((-POOL_HALF_Y + margin) - y) / margin
    if ax == 0.0 and ay == 0.0:
        return dx, dy
    vx, vy = dx + 1.5 * ax, dy + 1.5 * ay
    n = math.hypot(vx, vy) or 1.0
    return vx / n, vy / n


def compute_control(x, y, z, yaw, roll, forward):
    """返回 (tail, wing_l, wing_r, wing_angle, mode, 诊断字典)"""
    guide.update(x, y)

    if guide.finished():
        tx, ty = max(x + 200.0, FINISH[0] + 60.0), FINISH[1]
        mode = 'finish'
    else:
        tx, ty, mode = guide.desired_point(x, y)

    dx, dy = tx - x, ty - y
    dist = math.hypot(dx, dy) or 1.0
    dx, dy = dx / dist, dy / dist
    dx, dy = avoid_walls(x, y, dx, dy)
    target_dir = math.atan2(dy, dx)

    tail, wl, wr = swim.step(yaw, target_dir, mode)

    # 极端高度保护（沿用原逻辑）
    if z > 1000.0:
        wl *= 0.5
        wr *= 0.5
    elif z < 200.0:
        wl = min(WING_FORCE_LIMIT, wl * 1.2)
        wr = min(WING_FORCE_LIMIT, wr * 1.2)

    wl = _clamp(wl, -WING_FORCE_LIMIT, WING_FORCE_LIMIT)
    wr = _clamp(wr, -WING_FORCE_LIMIT, WING_FORCE_LIMIT)
    wing_angle = depth.calculate(z, forward[0], forward[1], forward[2])

    info = dict(tx=tx, ty=ty, mode=mode,
                yaw_err=math.degrees(_norm_angle(target_dir - yaw)),
                speed=guide.speed)
    return tail, wl, wr, wing_angle, mode, info


def lcb(fish_info):
    global T0
    try:
        x = float(fish_info.pos.x)
        y = float(fish_info.pos.y)
        z = float(fish_info.pos.z)
        roll = float(fish_info.rot.x)
        pitch = float(fish_info.rot.y)
        yaw = math.atan2(fish_info.forward.y, fish_info.forward.x)
        fwd = (float(fish_info.forward.x), float(fish_info.forward.y),
               float(fish_info.forward.z))

        tail, wl, wr, wing_angle, mode, info = compute_control(x, y, z, yaw, roll, fwd)

        # 诊断（不影响控制）
        diag.update(x, y, yaw)
        dc = [rect_clear(x, y, c[0], c[1]) for c in OBSTACLES]

        # 先落日志：即使下面 publish 失败，本帧诊断也不会丢
        _write_row([
            0, depth.elapsed, time.time(), x, y, z,
            math.degrees(yaw), pitch, roll,
            fwd[0], fwd[1], fwd[2], info['speed'],
            mode, guide.idx, info['tx'], info['ty'],
            math.degrees(math.atan2(info['ty'] - y, info['tx'] - x)),
            info['yaw_err'],
            tail, wl, wr, wing_angle,
            dc[0], dc[1], dc[2], dc[3], diag.min_clear,
            diag.lap1, diag.lap3, diag.gate_pass,
            1 if diag.finished else 0])

        ctrl = mycue.FishCtrlInfo()
        ctrl.tail_target_angel = tail
        ctrl.wing_force_left = wl
        ctrl.wing_force_right = wr
        ctrl.wing_target_angel_left = wing_angle
        ctrl.wing_target_angel_right = wing_angle
        pbspulisher.publish(ctrl)
    except Exception:
        traceback.print_exc()
        try:
            ctrl = mycue.FishCtrlInfo()
            ctrl.tail_target_angel = 0.0
            ctrl.wing_force_left = FORCE_CRUISE
            ctrl.wing_force_right = FORCE_CRUISE
            ctrl.wing_target_angel_left = WING_ANGLE_BASE
            ctrl.wing_target_angel_right = WING_ANGLE_BASE
            pbspulisher.publish(ctrl)
        except Exception:
            pass


mycue.init('F05012589')
sub = mycue.subscriber(mycue.FishInfo, lcb)
pbspulisher = mycue.publisher(mycue.FishCtrlInfo)

print('[start] 障碍竞速策略已启动：绕障碍1一圈 -> 穿过障碍2 -> 绕障碍3两圈 -> 终点')
print('[start] 路径采样点 %d 个，绕柱半径 %.0fmm，推力 巡航%.0f/绕柱%.0f（限制50）'
      % (guide.n, ORBIT_R, FORCE_CRUISE, FORCE_ORBIT))

while True:
    time.sleep(1 / 100)
