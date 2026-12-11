# -*- coding: utf-8 -*-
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
        orbit  绕柱段：纯圆周追踪（目标点落在 r=ORBIT_R 的理想圆上，前视 100mm）；
        gate   过门段：把目标点钉在 y=0 直线上，杜绝漂移撞柱；
        path   其余段：纯追踪，前瞻照参考脚本 test.py：|x|<320 取 140mm，否则 100mm。
   3) 控制：鱼尾 = 正弦摆动 + 航向 PID；绕柱时段提高推力。
        差动推力辅助默认关闭（实机证明它会引入滚转→俯仰耦合、把 z 漂到 361）。
   4) 深度：胸鳍角恒 -90°（纯前进），实机验证 z 全程锁在 340。
   5) 日志：每帧记录全部状态到 fish_run_log.csv（含碰撞间隙/绕圈进度），
        并在 runs/fish_run_log_<时间戳>.csv 存一份**不会被下次开跑覆盖**的档案，
        跑完自动写 fish_run_summary.txt，便于复盘定位问题。

 ------------------------------------------------------------
 【2026-09-28 实机裁决】官方成绩表 Scripts/project1.csv（权威）：
    参考脚本 test.py            ：16.83 ~ 17.4 s（257 次，最好 16.83）
    本脚本（记为 test-code）    ：改前 10 次最好 19.31s / 中位 22.95s
 两者路径完全同构（同 6 节点 + 'LRLLRR'），差距全部来自引导律：
    · 前瞻：原在 |x|<520 收缩到 75mm ⇒ 障碍1 切内弯，鱼体贴柱
      （body_clear 变负）、掉速到 85mm/s 磨蹭 ~1.5s；参考脚本用 100/140mm。
    · 绕柱：原用径向增益 6 的向量场 ⇒ 实机极限环 238~277mm；
      参考脚本纯圆周追踪 ⇒ 稳在 ~220mm。
    · 差动推力：原用于辅助转向 ⇒ 滚转耦合会让 z 漂移；已关闭。
 第一轮实机复跑验证（2026-09-28 23:49 起）：
    ✓ 障碍1：起跑步进弯 1.33s（原 2.03s）、绕圈 5.68s（原 7.47s）、
      半径中位 220mm（= 参考脚本）、无碰撞、z 稳在 339.3（漂移 0.7mm）
    ✗ 过门：以 y≈-32 进场，140mm 前瞻纠偏太弱 ⇒ 一路贴着下方门柱，
      最后卡死在门柱上（速度归零、yaw 卡 -86°、pitch 19°）⇒ 已改为短前瞻 80mm。
 ⇒ 每次改动都必须实机复跑验证（读 Scripts/project1.csv 与 runs/ 档案），
   不许用离线模型下结论。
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

# 运动整定（2026-09-29 对齐参考脚本 test.py 的实机最优值）
# 依据：参考脚本 258 次有效、最好 16.83s，其参数为 forward_force=16、
#   绕柱 boost 后≈26、tail_frequency=1.25、tail_amplitude=18.5、max_tail_angle=80。
#   实测平均速度与推力/尾摆频率无关（都是 ~348mm/s），但**低推力的姿态扰动显著更小**：
#   参考脚本全程 pitch 只有 ±0.7°、z 漂 <2mm；我们用 33/40 时绕圈会把 pitch 拱到 ±13°，
#   进而 z 螺旋爬升（340→1028）→ 触发"z>1000 推力减半"→ 游动断断续续。
#   ⇒ 推力/尾频一律降到参考脚本档位。
# ★★ 2026-10-02 大改（M 授权"大胆去做"）：推满到规则上限 50/50。
#   代价那栏的"推力大会 z 漂"是**旧控制器**（PID 传真实 dt、尾角逐帧尖刺）时代的结论；
#   控制器修好后 50/50 实测 z 全程 339~340、零漂移（见 TAIL_PHASE_DT / ORBIT_R_GUIDE 说明）。
#   实测（配对样本）：35/45 → 中位 15.20；50/50 → 中位 14.91（同尾摆）。
FORCE_CRUISE = 50.0             # 巡航推力（<=50，规则上限）
FORCE_ORBIT = 50.0              # 绕柱推力（<=50，规则上限）
# ★ 过门段推力系数（2026-09-29 实测新增，1.0 = 与巡航相同）
#   实测证据：过门段一旦机体偏航被顶到 20~35°，尾角被转向需求占满（饱和到 +80）⇒
#   前向推力塌陷 ⇒ 速度从 420mm/s 崩到 44~141mm/s、在门口爬行 1~3s，然后擦上
#   下门柱（body_clear −14.4mm）。干净局（过门 |yaw| ≤ 11°）速度全程 ≥278mm/s。
#   机理：鱼的偏航率 ω ∝ 尾偏/速度 ⇒ 进门速度越低，纠偏所需的尾偏越小、越不容易饱和。
#   ⇒ 给过门段一个可调的推力系数：适当降一点速度换取"不塌陷、不爬行"。
GATE_FORCE_SCALE = 1.0
# ★ 尾摆频率（2026-09-29 实测重估）
#   参考脚本 test.py 里写的是 `tail_frequency = 1.25`，但它**把 dt 写死成 0.05**
#   （调用处没传 dt，用了默认值），所以每个回调相位前进 2π*1.25*0.05 = 0.3927 rad。
#   它的实际回调率 ≈ 59Hz（与我们相同），于是**真实尾摆频率 ≈ 0.3927*59/2π = 3.7Hz**；
#   从它 trace 里 tail_angle 的向上过零数反算 = 2.6~2.75Hz，|斜率| p50≈285°/s
#   （18.5° 幅度、2.7Hz 正弦的理论最大斜率 314°/s，吻合）。
#   我们之前照着"1.25"写，还老老实实乘真实 dt ⇒ 只有 1.25Hz，尾摆比参考脚本慢一倍多。
#   尾摆是仿真鱼"游动与转向的主要动力方式"，频率直接决定横向摆动力 ⇒ 入弯转不动。
TAIL_FREQ = 2.55               # 尾摆频率 Hz（对齐参考脚本的**实际**尾摆频率）
# ★ 2026-10-02 单变量扫描（低方差条件下，见 TAIL_PHASE_DT）：2.2→中位 15.18、
#   2.55→14.91、2.7→15.04、3.6→16.23 ⇒ **2.55 是甜点**，别再扫这个维度。
TAIL_AMP = 26.0                 # 尾摆幅度（度）
# ★ 2026-10-02 单变量扫描（固定相位后）：16→16.01、24→15.06、26→14.91、
#   27→15.56、28→15.13（且多局擦柱）、30→16.81（z 漂 851）、36→18.31（z 飙 1463）
#   ⇒ **26 是稳定甜点，且是尖峰**（±1° 就退化）。幅度直接决定航速
#   （巡速：16°→341、24°→380、26°→385、28°→385）；再大就开始失控。
# 2026-09-29 19:1x 实验记录：YAW_KD 双向单变量扫描（结论：0.95 已是甜点，KD 不是杠杆）
#   KD=0.95（原值，18 局）：中位 15.35s、<16s 67%、擦柱 8/18
#   KD=1.50（18 局）：中位 16.33s、<16s 28%、擦柱 15/18、最差 22.0s（灾难局）
#   KD=0.50（7 局后中止，证据已足）：15.35/15.78/16.03/15.91/15.51/15.53/15.95
#                                   ⇒ 中位 15.78s，仅 1/7 进 15.5
#   ⇒ 两个方向都更差，0.95 保留。**别再在这个维度浪费跑次**；
#      过门擦碰的真因是对齐距离不够（见 PATH_A 说明），不在控制器阻尼。
YAW_KP, YAW_KI, YAW_KD = 2.2, 0.01, 0.95

# ★ 2026-10-02 新增：**绕柱段航向环总增益倍率**（只作用于 mode=='orbit'）。
#   动机（本轮实测）：绕圈段占全程 68%（10.34s / 15.18s），而
#       绕圈单圈时间 = 2π/ω，半径不可作为杠杆（R165 实验证明收半径后 v 同比例降）。
#   实测 ω 与 tail 的关系：稳态 corr(尾偏) ≈ kp*err，err_ss≈14° ⇒ corr≈32；
#     同一速度下 ω 分布 p50=114 / p90=157 / p99=184 °/s ⇒ **权限有余、增益不足**。
#   ⇒ 只把 orbit 段的 PID 输出整体放大 ORBIT_YAW_GAIN 倍（P/I/D 同比 ⇒ 闭环阻尼比不变），
#     过门段（mode=='gate'，历史上最脆弱）**完全不动**，避免重蹈 PATH_A 的覆辙。
ORBIT_YAW_GAIN = 1.0
# ⚠️ 2026-10-02 实验：1.6（绕柱半径 199→190）**无增益**，已回滚 1.0。
#   结论：绕圈单圈时间 = 2π/ω，而稳态 ω≈108~120°/s 是**植物学硬墙**
#   （半径减小则 v 同比例下降，ω 守恒）⇒ 增益不是杠杆。

# ★ 2026-10-02 新增：**起步转向软启动**（只作用于开局最初 START_SOFT_S 秒）。
#   动机（本轮实测）：路径第一段是「起点 (−1250,0) 到柱心 (−750,0) 距离 500、
#   r=200 的上切线段」，航向 23.58°=asin(200/500)。鱼开局 yaw=0 ⇒ 初始误差 23.6°
#   ⇒ PID 输出 corr≈52° 一直在顶尾舵（实测前 0.6s tail 均值 +32、峰值 +70）
#   ⇒ 尾偏吃掉推进 ⇒ 到 400mm/s 要 1.03s（前 170mm 平均只有 199mm/s），
#   而该段直线距离 458mm 只值 0.41s ⇒ 起步白丢约 0.2~0.3s。
#   ⇒ 开局把航向环输出线性地压小（鱼先直着加速），再逐步交还转向权限。
#   START_SOFT_S=0 表示关闭（默认）。
START_SOFT_S = 0.0
START_SOFT_FLOOR = 0.2         # 软启动期起始增益比例
# ★ 2026-10-02 新增：**尾摆相位步长固定化**（0 = 用真实 dt，>0 = 用该固定值）。
#   动机：本轮 37 局同配置实测 —— 回调率稳定 60Hz、但成绩散布 14.86~16.98（极差 2.1s），
#   而参数改动能带来的差异只有 ~0.1s ⇒ 方差盖过了参数。
#   根因推断：尾摆相位 `phase += 2π*f*dt` 用**真实 dt**；每帧 dt 抖动 ±0.5ms，
#   900 帧累积相位漂移可达 ~0.4s（2.55Hz 下≈1 个整周期）⇒ 每局尾摆波形都不同 ⇒ 轨迹发散。
#   改成按帧固定步长（1/60）后相位只由帧序号决定 ⇒ 波形可复现。
#   ⚠️ 若实测无效则置 0 回滚。
TAIL_PHASE_DT = 0.0166667

# ★ PID 的 dt 固定 0.05（2026-09-29 实测，对齐参考脚本 test.py 的写法）
#   参考脚本调用是 `yaw_pid.calculate(err, dt=0.05)` —— **把 dt 写死 0.05**，
#   而它的真实回调率 ~59Hz。于是它的微分项每帧增量 = kd/dt*Δerr = 0.95/0.05*Δerr。
#   我们原来老实地传真实 dt(≈0.017) ⇒ 每帧增量 ≈ 3× 参考 ⇒ 尾角逐帧尖刺。
#   实测铁证（直道段 tail_cmd 斜率统计）：
#       我方 |斜率| p50≈1200°/s  p90≈2900~3200°/s
#       参考 |斜率| p50≈ 285°/s  p90≈ 550~ 700°/s
#   尖刺 = 尾角被高频噪声支配，真正用于转向的低频摆尾分量被削弱。
#   ⇒ PID 一律用固定 dt=0.05；尾摆相位仍乘真实 dt（频率是物理量）。
#   ⚠️ 改这个常量时必须与调用处同批提交，且**不要与其它编辑并行写入同一文件**：
#      2026-09-29 曾因两次编辑并行写同一文件丢了本定义 ⇒ NameError ⇒ 整局空跑。
YAW_PID_DT = 0.05

WING_ANGLE_BASE = -90.0         # 胸鳍基准角（纯前进：z 不变、pitch 不变）
WING_ANGLE_MIN, WING_ANGLE_MAX = -106.0, -72.0

# 泳层策略（2026-09-29 实机复跑后改判）：
#   旧判断「鳍角严格 -90 就零漂移」只在**直线**段成立；一旦持续绕圈，鱼体的
#   俯仰/滚转会累积，前向推力出现垂直分量 ⇒ z 单向爬升（实测 340→1028），
#   z>1000 触发推力减半 ⇒ 游动"断断续续"，同时鱼体倾斜会碰柱。
#   参考脚本 test.py（258 次、最好 16.83s、零碰撞）用的是 DepthController 闭环：
#       correction = kp*(340-z) - kv*vz - pitch_gain*pitch_deg
#   其中 -pitch_gain*pitch_deg 就是俯仰镇定项 ⇒ 全程 pitch ±0.7°、z 漂 <2mm。
#   ⇒ 改回闭环，参数与参考脚本一致。
#   'fixed' = 鳍角恒 -90（直线可用，绕圈会漂，勿用）；
#   'pid'   = DepthController 闭环（参考脚本实测可用）。
DEPTH_MODE = 'pid'

TURN_ASSIST_MAX = 8.0          # 差动推力辅助转向上限
TURN_ASSIST_GAIN = 0.0          # ⚠️ 实机教训：差动推力会引入滚转→俯仰耦合，
                                #   直接把 z 从 340 漂到 361（左右鳍推力不对称）。
                                #   参考脚本 roll_gain=0、几乎不用差动，z 全程 340±1。
                                #   ⇒ 默认关闭；若要重新启用，下面 step() 里有
                                #   「泳层正常 + 航向误差>8°」双闸门保护。

# ★ 入弯减载（2026-09-29 新增，直击"直道快、弯道慢"）
#   物理依据：机械鱼的偏航角速度 ω ≈ F_横 /(m·v)，横推力 F_横 有上限
#   ⇒ 速度越高越转不动。实机证据：我们直道 378mm/s（比参考 345 还快），
#   绕障碍1 只有 77~81°/s（参考 86.5）、绕障碍3 只有 63°/s（参考 90.7），
#   而绕3 的失败链是「入弯慢→航向差 40°+→鱼头扫进柱子→磨柱 2.5s」。
#   又因绕柱单圈时间 = 2π·m·v/F_横，降速反而**缩短**单圈时间
#   ⇒ 入弯减载是双赢：弯更顺、圈更快。死区内不减载，直道不受影响。
TURN_SLOWDOWN = 0.0             # ⚠️ 已关闭：实机证明它会"饿死推力"——卡在柱子上时
                                #   航向误差 50°+ ⇒ 推力被砍到 40%（wl 从 26 掉到 10），
                                #   鱼越卡越慢、越慢越转不动，正反馈锁死。
                                #   机制代码保留，待绕柱不再卡死后可再评估。
TURN_SLOWDOWN_ERR = 45.0        # 减载目标误差（度）
TURN_SLOWDOWN_DEAD = 12.0       # 死区：误差小于它不减载（避免直道抖振）

# 航迹几何（过渡圆节点，(-a, +r2) 与 (+b, +r3)，两圆公切线正好 y=0）
# ⚠️ 2026-09-28 实机定论：PATH_A/PATH_R2 这组**锁定为参考脚本 test.py 的实测几何**
#   test.py 用 (-300,200,r200) 跑了 200+ 次，零碰撞、成绩 16.8~17.4s。
#   我们曾把 PATH_A 收到 200（过渡弧中心往柱子挪 80mm），实机立刻撞上障碍1
#   （body_clear 变 -12.8、path_idx 冻结在 48）。⇒ 不要用模型去调左边这组，
#   模型对"贴柱余量"的估计偏乐观（模型报 25.6mm，实机是负的）。
# ★★ 2026-09-29 第二次实验（M 授权）：把「进柱前的对齐直线」加长 —— **实机否决，已回滚**
#
#   【问题定位】上一改动消掉了 orbit 段擦碰后，剩余擦碰 100% 落在过门走廊。
#   _gate_cause.py 把窗口切开（门柱占 x∈[-100,100]）后给出**因果方向**：
#     擦碰局在 W_before=x∈[-300,-100)（即擦碰**之前**）的 |yaw| 峰中位 17.9°，
#     干净局 11.2°；到 x=-100（进柱瞬间）时 11.3° vs 5.9°（1.92×）。
#     ⇒ 擦碰的"因"在进柱前就已显形，不是撞了才抬起来的。这段诊断仍然有效、可复用。
#   逐帧对照（_yawseq.py）：
#     干净局 G48016：入口 yaw≈-17°，在 x≈-270 过零、y 最深 -19.9（x≈-234），
#                    到 x=-60 已回到中线 ⇒ 过柱时 yaw ±8°、间隙 40-48mm。
#     擦碰局 G48013：同样一套动作**整体迟到约 200mm** ⇒ 到 x=-56 还是 yaw=-21.8°、
#                    y=-21，贴着下门柱刮了 0.3s，出柱后抬到 +18° 补偿，尾巴扫进下柱。
#   ⇒ 假设：摆正姿态要 210~300mm 行程，门柱前只给 190mm ⇒ 距离不够。
#
#   【假设的结构解】过门直线段 = 过渡圆A(圆心(-PATH_A,PATH_R2),r=R2) 与过渡圆B
#   (圆心(PATH_B,PATH_R3),r=R3) 的公切线 y=0，切点 x=-PATH_A / +PATH_B
#   ⇒ 对齐距离 = PATH_A-100，只由 PATH_A 决定 ⇒ 试把 PATH_A 290→365。
#   离线几何（_ascan.py/_nomclr.py）也确实放行：365 的标称余量 33.6mm 与基线同级。
#
#   【实机结果：否决】PATH_A=365 跑 10 局有效：
#       中位 15.90s（基线 15.35）、<16s 60%（基线 67%）、擦柱 3/10（基线 8/18）
#       ⚠️ 过门最小间隙**中位 0.3mm**，只有 1/10 ≥12mm（基线干净局是 19~27mm）
#   【根因：这个杠杆和"出口下降角"是耦合的，拉不动】
#   逐帧 + 离线路径几何都指向同一处（见下）：
#       PATH_A   x=-500处路径航向   过门直线起点x
#        290         -28.9°            -306
#        320         -31.9°            -337
#        365         -38.3°            -381
#   ⇒ PATH_A 越大，障碍1 出口那段**下降直线越陡**（-28.9°→-38.3°，单调、无甜点）；
#     鱼照着陡下降线俯冲（A3651 实测下降段 yaw -34~-40°），冲过中线到 y≈-37
#     （基线 G48016 同一位置 y≈+4），于是带着大横偏进柱 ⇒ 间隙全塌成零点几毫米。
#   ⇒ **"加长对齐距离"买到的是更陡的俯冲，净亏**。方向作废，不要再试大 PATH_A；
#     小 PATH_A（<290）也早被证伪（旧教训：收到 200 → 实机立刻撞障碍1）。
#   ⇒ 结论：PATH_A=290 已是这条链上的局部最优。要再动门区，得换思路（见 memory 待办）。
PATH_A, PATH_R2 = 290.0, 180.0
#
# ★★ 2026-09-29 结构改动（M 授权）：把「出缝隙 → 绕右柱」的过渡弧整个改缓。
#
#   【实机证据】M 自测 16 局的负帧分布（_crash_loc.py）：orbit 54 / gate 3 / path 1，
#   全部集中在 障碍3 入口 x≈670-800、y≈160-200、yaw≈48-61°（不是过门缝本身）。
#   逐帧对照（_segcmp.py）：
#     干净局 183212：过门后 dy(鱼y-路径y) 最深 -75mm，但在 x=634 处补回到 +1，
#                    入绕柱段 y=164、r3=201，全程间隙 ≥19.8mm。
#     擦碰局 183922：同一段 dy 停在 -66mm 不动，入绕柱段 y=138、r3=172（比概称 200
#                    少 28mm），随后切到 r=165 把尾部扫进柱顶左角 (650,100)，间隙 -15.0mm。
#   ⇒ 根因不是过门，是「鱼没能及时起转、来不及爬升」，只能靠一段 50-60° 的
#     英雄式追赶爬升去补，补上就过、补不上就擦柱 ⇒ 这就是几十年不变的 ~50% 撞柱率。
#
#   【几何量化】过门后第一段转弯的"要求航向角速度" ≈ v / R3（弧长 R3·β，走完耗时
#   R3·β/v，转过的角度正是 β）：
#       旧 R3=155 ⇒ 347/155 = 128°/s  ← 已到鱼的 p90~p99 偏航能力上限，必然滞后
#       新 R3=480 ⇒ 347/480 =  41°/s  ← 鱼可以轻松跟上，起转不再靠"硬掰"
#   同时把过渡圆切点从 x=310 提前到 x=170（爬升更早开始），爬升直线倾角 β 从
#   30.1° 降到 25.0°，整段平均爬升角从 26.9° 降到 19.9°。
#   标称几何余量**不变**（仍 33.6mm，最小点还在障碍1 附近 ⇒ 没有产生新的贴柱点），
#   门柱安全距离也从 210mm 变 70mm+半径很大 ⇒ 路径在 x≥170 已离开门柱。
#   参考：自动扫描见 auto/_geo_grid.txt，离线筛选见 auto/_offeval.txt。
PATH_B, PATH_R3 = 170.0, 480.0
PATH_CIRCLES1, PATH_CIRCLES3 = 1, 2      # 绕障碍1/障碍3 的整圈数

# ⚠️ 2026-10-01（第二次修正，前两次诊断均已推翻，勿再重犯）：
# 现象：绕障碍1「多绕」——`lap1` 中位 1.44（合规只需 1.00），13 局全在 1.42~1.46。
#
# ❌ 已推翻的归因①「起点反向抬升」：`_prehead.py` 证明路径起点本就是 23.6° 直线。
# ❌ 已推翻的归因②「路径只覆盖 298°、缺 61.7°」：
#    错在把「采样区间首末点的**原始**方位角之差」当成了扫掠角。
#    绕1 采样区间会跨过 ±180° 折返（螺旋），必须做**环绕展开**才能得到扫掠量。
#    权威复算（展开后）：
#      路径绕1 采样区间 idx 55..240 共 186 点，展开扫掠 = **421.72° = 1.1714 圈**
#      Dubins `total` 扫掠 = 412.50° = 1.1458 圈   （两者差是采样端点舍入）
#      ⇒ **路径已经比合规的 1.00 圈多绕 0.171 圈，路径不缺角。**
#
# ✅ 现行结论：路径绕 1.171 圈，鱼实测绕 1.44 圈 ⇒
#    鱼**比路径多绕 0.269 圈 = 337mm**。这 337mm 发生在 idx>240
#    （`_find_orbits` 的 i1=240 是轨道引导的硬边界）之后 —— 也就是
#    **脱离圆周引导后，鱼的惯性把它又多甩出去了一段**（实测 r 从 200 单调外扩
#    到 202→206→210→215→219→222→226→230→234mm，同时航向 −28.9° 已经开始爬升）。
#    ⇒ 真正的杠杆不是"让路径多绕"，而是 **"让鱼在 idx≈240 时干脆地断开绕圈"**。
# ❌ `ORBIT1_EXTRA_DEG` 机制已删除：它减小 total（出口点往回拖），
#    方向恰好相反 —— 会让路径**少绕**（-62° 时 total 降到 350.5°=0.974 圈）。

# 引导参数
# ⚠️ 2026-09-28 实机定论（对照参考脚本 test.py 的真实轨迹 + 官方成绩表）：
#   参考脚本 test.py 与我们的路径完全同构（同样的 6 节点 + 'LRLLRR'），它跑 16.95~17.4s，
#   我们只跑到 22.31s。逐段比对实机日志后定位到两处引导律错误：
#   ① 前瞻：参考脚本在障碍区用 140mm、其它地方 100mm；我们原来在 |x|<520 把前瞻
#      收缩到 75mm ⇒ 实机在障碍1 切内弯（r 掉到 182、鱼体贴柱 body_clear=-5.4、
#      掉速到 85mm/s 磨蹭约 1.5s）。同一段参考脚本 r 稳在 206、从不掉速。
#   ② 绕柱：参考脚本是「纯圆周追踪」（目标点放在 r=200 的理想圆上、前视 100mm），
#      我们却用「切向 + 径向增益 6 的向量场」⇒ 实机变成 238~277mm 的极限环。
#   ⇒ 一律照参考脚本的前瞻律与圆周追踪律。
LOOKAHEAD_OPEN = 170.0          # 常规前瞻（参考脚本取 100）
LOOKAHEAD_WIDE = 210.0          # |x| < LOOKAHEAD_WIDE_X 时加大前瞻（障2/过渡区）
LOOKAHEAD_WIDE_X = 350.0
# 过门段前瞻：**当前值 180，不是 140**（下面这行注释 2026-09-29 停机时同步修正——
# 早先抄参考脚本的 140，后来由 optimizer2 v7 的候选扫描（G150/G160/G165/G175/G180）
# 实测选到 180：过门段 y 纠偏更柔和，鱼的偏航摆动幅度更小）。
LOOKAHEAD_GATE = 110
# ★ 2026-10-02 新增：过门目标线的横向偏置（mm）。
#   诊断（72 局实机 + 20 局 lg110 批）：所有慢局都是「门区擦碰下门柱」——
#   鱼出障碍1 绕圈后带着惯性下沉，进走廊时在 y≈-35，纯追踪以 ~197mm 长度常数
#   慢慢收敛到 y=0，过柱窗口(x∈[-100,100])还停在 y≈-20~-24、yaw≈+9~16°，
#   240mm 长鱼体在 yaw 16° 时横向半展 63mm ⇒ 下缘 -20-63=-83 < -75 ⇒ 刮柱。
#   擦柱 → 姿态受扰 → 俯仰/滚转失稳（z 漂到 243~1300）→ 螺旋卡死（T 17~21s）。
#   偏置把"目标线"抬到 +Y_BIAS ⇒ 鱼收敛到更高处，过柱时留出上侧余量。
#   （失败恒在下柱，上侧余量本来闲置 ⇒ 抬升是净收益。）
GATE_Y_BIAS = 25
# ★ 2026-10-03 新增：「过门目标锁定入场 y」。
#   动机：上面的 GATE_Y_BIAS=25 是在「失败恒在下柱」时代定的；绕柱提速后入场 y 整体下移
#   （实测走廊入口 y 散布 3.5~43.6mm、中位 ~14），固定目标 25 让**多数局都要爬升** ⇒
#   横向过冲到 y≈35 ⇒ 尾尖横扫 +47 ⇒ 现在失败翻到了**上柱**（换边）。
#   锁定的做法：进走廊第一帧把目标 y 锁成当时的 y（夹在 ±CLAMP），此后直飞 ⇒ 偏航≈0
#   ⇒ 尾扫由 ~47 降到 ~25，且不再有"爬升过冲"。GATE_Y_LATCH=0 则退回固定 GATE_Y_BIAS。
GATE_Y_LATCH = 1
# ★ 2026-10-05 定案（三轮实机）：CLAMP 30 -> 20，**只削高侧，不动低侧**。
#   证据（155 局逐帧档案，Oct3/4/5 + cl20 + cl820 + cl1014）：
#   · y_latch（日志 tgt_y = 进走廊首帧锁定的目标 y）是**结果不是旋钮**：
#     它记录的是绕1 出口相位。强行改它 = 人为制造爬升 = 激励横向振荡。
#   · 但 **高侧 30 是"顶死"值**（真实入口更高被截断）⇒ 削到 20 是"减小错误"：
#     单向 30->20（md5 09484ac7，cl20 19 局）：>14.6 只 1 例（5.3%，与基线持平），
#     且过门|yaw|峰值 25~30° -> 4.2~6.0°（姿态显著变稳）✅ 净收益。
#   · 低侧**不能抬**：双向 [8,20] -> 11%（cl820 36 局）、[10,14] -> 22.5%（cl1014 40 局），
#     失败局 y_latch 全被夹在新的钳位边界上，y_hi 冲到 50 / y_lo 冲到 -16.6 ⇒ 换边擦柱。
#     **"平移必换边"第四次应验。**
GATE_Y_LATCH_CLAMP = 20.0
CORRIDOR_XMIN, CORRIDOR_XMAX = -420.0, 400.0   # 过门直道识别范围
# ⚠️ 2026-09-29 实机定论：ORBIT_K 是一处**严重错误**，已彻底删除（置 0）。
#   当鱼偏到理想圆外侧（实机 r 漂到 246~283）时 e=r-R 达 50~88mm，
#   K*e = 30~53mm，把"引导点"从理想圆上沿径向**拽向柱心**——
#   在 t=2.47 的实测帧里，引导点被从 (-582,100) 拽到 (-601,75)，
#   恰好落在鱼的正下方，引导方向从 -39° 变成 -88.9°（切线是 -36.6°），
#   航向误差被顶到 -67°，鱼被迫向内猛切 → 半径过冲 → 掉速磨蹭。
#   参考脚本 test.py 的圆周引导**没有径向伺服**，半径靠差动推力调速。
ORBIT_K = 0.0                   # 绕柱径向回中增益（0=关闭；>0 会破坏引导方向）
ORBIT_LOOKAHEAD = 80         # 绕柱圆周前瞻弧长（参考脚本取 100）
# 绕柱段进/出时与「路径纯追踪方向」做 smoothstep 淡入淡出的点数（step=8mm ⇒ 18 点≈144mm）。
# ⚠️ 2026-09-29 实机教训：不加淡入淡出、一进绕柱段就硬切圆周追踪，鱼在障碍3 入口会切到
#   理想圆内侧（r 220→175），随后顶在柱子上卡死 20 多秒（速度 9mm/s）。参考脚本
#   test.py 正是用 circle_guide_weight 的 smoothstep 淡入淡出避开了这个坑。
ORBIT_BLEND_PTS = 18

# ★ 绕柱"引导圆"半径 R —— 整套引导里最关键的一个数（2026-09-29 两轮实机定论）
#
#   【几何】目标点 = 引导圆(R) 上与"鱼-圆心连线"夹角 ±acos((r²+R²-L²)/(2rR)) 的点。
#   把"目标方向 − 切线方向"写成 r 的函数，有一次过零点，即引导的平衡半径
#   r* = sqrt(R² − L²)（L=ORBIT_LOOKAHEAD=100）。r>r* 目标偏内、r<r* 偏外。
#
#   【实测标定：引导圆 R → 实际绕柱半径 r】——注意 r 比 r* 系统性地大约 +40mm，
#   因为鱼在绕柱时存在 ~9° 侧滑、且航向相对引导方向还有 10~14° 滞后，
#   两项叠加正好抵消引导的内偏，于是稳态停在 r ≈ R + 10，而不是停到 r*：
#       R = 195  ->  r ≈ 205 / 216      (b1 批，旧控制器)
#       R = 200  ->  r ≈ 227 / 214 / 182 (fix1 批，旧控制器)
#       R = 225  ->  r ≈ 242 / 233 / 239 (f5 批，旧控制器)
#       R = 240  ->  r ≈ 254 / 258 / 256 (f6 批，控制器已修好)
#   参考脚本的稳态半径就是 205（见 depth_trace_1790477786864 等 4 份，r 中位 208）。
#
#   【历史误判】"R=200 卡死、必须 ≥240" 的结论是在**控制器有 bug** 时得出的：
#   当时 PID 传真实 dt 使 D 项放大 3 倍、尾角逐帧尖刺到 ±80，鱼根本转不动，
#   只能靠把引导圆放大来"少转一点"。f6 修好 PID 后绕柱线速从 306 升到 376，
#   角速 64→82°/s，R=240 已经"过于保守"。
#   ⇒ 收回到 R = 200（预测实测 r ≈ 205~215，与参考一致）。
ORBIT_R_GUIDE = 174.0
# ★★ 2026-10-02 定位（低方差条件下重扫，取代下面那条旧标定）：
#   180 → 实际绕柱 r≈198、中位 14.91；174 → r≈192、中位 14.87（15 局全 ≤14.93）；
#   170 → r≈192 但**鱼变慢**（巡速 368~371、中位 15.25，还出现一局 18.38）。
#   ⇒ 174 是拐点（再收就掉速）。注意这与 10-02 早先"R165 崩溃"不矛盾：
#     当时是**高方差条件**下测的，那批的 3/4 崩局里 r3 已到 176~179；174 时 r3≈195 仍安全。
# ⚠️ 2026-10-02 实验 R165（180->165）：**实机否决**。半径确实收到 r≈187，
#   但 3/4 局在 r≈180 撞柱磨蹭（间隙 -14mm、慢帧 23%、orbit 段 14~16s）。
#   即便唯一干净那局（间隙 +13mm）orbit 也只用 10.27s ≈ 基线 10.34s
#   ⇒ **收半径对时间中性**：稳态 ω≈108°/s 基本恒定，r 减小则 v 同比例下降
#   （v=373/r=199 → v=356/r=188，ω 都是 ~1.88 rad/s）。
#   ⇒ 绕圈时间 = 2π/ω，半径不是杠杆；唯一杠杆是**提高 ω**。已回滚 180。

# ---- 逐绕柱段的引导参数（2026-09-29 新增：把结构开关变成可扫描的常量）----
# 之所以要"每个绕柱段一份"：实测障碍1 r1≈219、障碍3 r3≈203（同一条 200mm 航线圆），
# 差别只在于**障碍3 挂了圆周引导、障碍1 是纯路径追踪**。给障碍1 也挂上、并把引导圆
# 收到相近水平，预期 r1→205、绕1 省约 0.3s。参考脚本只在右柱用圆周引导，这是我们
# 独有的可以试的空间。
ORBIT_R_GUIDE_1 = 174.0         # 障碍1 的引导圆半径（仅 CIRCLE_GUIDE_1=1 时生效）
CIRCLE_GUIDE_1 = 1.0              # 障碍1 是否挂圆周引导（0=纯路径追踪, 1=圆周引导）
CIRCLE_GUIDE_3 = 1.0              # 障碍3 是否挂圆周引导（0=纯路径追踪, 1=圆周引导）
# 绕柱段进/出的 smoothstep 淡入淡出窗口（单位：采样点；step=8mm ⇒ 1 点 = 8mm）
# 原值 15.0/10.0 与 10.0/10.0 照搬参考脚本。进入绕柱段就硬切圆周追踪会让鱼切到
# 理想圆内侧（实测 r 220→175 后顶柱卡死 20s），必须淡入淡出。
# ⚠️ 2026-10-01 实验①：IN 5→2 / OUT 20→34 —— **实机已否决，已回滚**
# 目标：压掉"绕障碍1 过量绕圈"（策略计圈 lap1 中位 1.44，达标只需 1.00）。
# 假设：浪费全在绕柱段的入口(Q1)/出口(Q4)过渡（半径 stdev 11.6/19.0mm vs 稳态 4.4~6.9mm），
#       缩短淡入 + 加长淡出即可收敛。
# 实机结果（4 局，随即判定退化并回滚）：
#   15.93 / 16.53 / 18.20 / 15.81  中位 ≈16.17s  （基线 15.26s）
#   擦柱恶化：18.20 那局负间隙 -14.9mm、负 57 帧、z 漂到 286~449
#   ★ lap1 仍是 1.44~1.45 ⇒ **淡出窗口对"过量绕圈"完全无效**
# 结论：`ORBIT_BLEND_IN/OUT` 不是过量绕圈的杠杆。此维度作废，不要再扫。
ORBIT_BLEND_IN = 5.0           # 进入绕柱段后多少点开始淡入圆周引导
ORBIT_BLEND_OUT = 20.0          # 离开绕柱段前多少点开始淡出

# ---- ★ 2026-10-01 新增：绕障碍1「按实测累计角主动出弯」----
# 机理（本日第三次修正，前两次归因均已推翻，见上文注释）：
#   路径绕1 段 idx55..240 的扫掠 = 1.171 圈；但 13 局实机复算显示
#   **鱼总是在 idx≈191~192、位置 x≈-945、r1≈200 (柱顶正上方) 时就已达成
#   合规的 1.00 圈**；此后圆周引导仍把它按在 r=200 圆上直到 idx=240
#   （再按 0.171 圈 = 213mm），放手后惯性又外扩（r1 冲到 315~320mm），
#   合计多绕 0.269 圈 ≈ 337mm ≈ 1.5~1.9s。
#   而「调几何让路径少绕」已被证明死路：ARR(入场切点) 恒为 113.58°，
#   DEP(出场切点) 只会随 PATH_A 增大而更小 ⇒ total 的下限约 1.13 圈
#   （PATH_A=200，且 200 会被实机否决：撞障碍1）。ORBIT_BLEND_IN/OUT 也已实测无效。
#
# ⇒ 对策：**不改几何**，而是在绕1 段里按「实测累计方位角」判断——
#   一旦鱼真正绕够 360°，立刻停止圆周引导（改走路径纯追踪）。
#   放手点的连续性有保证：idx≈192 处路径 head=74.8°、圆周切向=164.8-90=74.8°
#   ⇒ 两者**完全相等**，放手不会造成航向突变。
#
# 取值：360 表示"刚够一圈就放手"；留 5~15° 余量可防判罚系统的口径差
#       （策略 lap1 口径与本机制都用方位角增量，理论一致，但保守起见可给余量）。
# ❌ 2026-10-01 实机已否决（exit360 批，12 局）——**机制默认关闭（=0）**
# 实机结果：中位 15.68s（同配置对照批 base1500 中位 15.28s）、最差 17.45s。
# 机制**确实生效**（铁证：日志 path_idx 在 t=4.416 从 189 跳到 216，
#   而 base1500 批全程无 >10 的跳跃），但**结果有害**：
#   * `lap1` 仍是 1.44~1.45 ⇒ **绕1 圈数一点没降**；
#   * 分段 `path` 从 3.47s → 3.62s ⇒ **出弯反而变慢 0.15s**。
# 原因：放手后走"路径橡皮筋纯追踪"，其 100mm 前瞻在 r=200 圆上等效半径偏大
#   ⇒ 鱼走的是**更长的轨迹**（弦看着更直，实际绕得更多）。
# ⇒ 结论：**"关引导换纯追踪"不是绕1 过量绕圈的杠杆**。此维度作废，不要再扫。
ORBIT1_EXIT_DEG = 0.0          # 绕1 段：实测累计扫掠达到该角度后停止圆周引导（0=关闭）
# 触发后把路径索引推进到 `i1 - ORBIT1_EXIT_SKIP`（而不是直接跳到 i1）。
# 为什么不是 0（即跳到 i1）：跳到 i1 时前瞻目标落在 (–639,167)，方向 21.9°，
#   而触发时的圆周弦向约 51.9° ⇒ **跳变 30°，太猛**，会造成甩头。
# 离线扫描（触发点 (–947,44)，前瞻 100/140mm）：
#   skip→idx216: 路径向 48.1°（差 −2.9°）★ 最优
#   skip→idx208: 57.0°（差 +6°）   skip→idx224: 39.0°（差 −12°）
#   skip→idx240: 21.9°（差 −29.7°）✗
# ⇒ 取 24（= i1 240 − 216），切换跳变 <3°，近乎连续。
ORBIT1_EXIT_SKIP = 24.0        # 触发后路径索引推进到 i1 − 该值（单位：采样点，1 点=8mm）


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
                   ( -750.0,         0.0,  ORBIT_R, PATH_CIRCLES1),   # 障碍1
                   (-PATH_A,      PATH_R2, PATH_R2, 0),               # 过渡弧
                   ( PATH_B,      PATH_R3, PATH_R3, 0),               # 过渡弧
                   (  750.0,         0.0,  ORBIT_R, PATH_CIRCLES3),   # 障碍3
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

    def __init__(self, path_points, orbit_r=ORBIT_R, orbit_r_guide=ORBIT_R_GUIDE):
        self.pts = [(float(p[0]), float(p[1])) for p in path_points]
        self.n = len(self.pts)
        self.idx = 0
        self.orbit_r = orbit_r              # 航线上的理想圆半径（用于识别绕柱段）
        self.orbit_r_guide = orbit_r_guide  # 引导用的圆半径（可更小 => 实际半径更贴柱）
        self.prev = None
        self.speed = 0.0
        self.mode = 'path'
        self._orb1_swept = 0.0      # ★ 绕1 段实测累计扫掠角（弧度）
        self._orb1_prev_az = None   # ★ 上一帧方位角（用于增量累计）
        self.orbits = self._find_orbits()
        self.corridor = self._find_corridor()
        self.gate_y_latch = None    # ★ 过门目标锁（进走廊首帧锁成当时 y；见 GATE_Y_LATCH）
        print("[path] samples=%d orbits=%s corridor=%s"
              % (self.n, [(o['i0'], o['i1']) for o in self.orbits], self.corridor))

    # ---------- 区间识别 ----------
    def _find_orbits(self):
        """找出落在 ORBIT_R 圆上的连续采样区间，即真正的绕柱段。

        阈值/点数门槛照参考脚本 test.py（<1.0mm、连续 >=100 点）。
        圆周引导挂不挂由 CIRCLE_GUIDE_1 / CIRCLE_GUIDE_3 决定（2026-09-29 起可扫描）。
        参考脚本只在右柱（障碍3）用圆周引导，左柱（障碍1）是纯路径追踪 + 加力，
        实机稳在 r≈219、零碰撞；但实测障碍3 用引导后 r3≈203 更贴柱、绕柱更快，
        所以障碍1 也值得挂上试（由真机调参器判定）。
        """
        found = []
        for center in (OBS_1, OBS_3):
            on = [abs(math.hypot(x - center[0], y - center[1]) - self.orbit_r) < 1.0
                  for (x, y) in self.pts]
            i = 0
            while i < self.n:
                if not on[i]:
                    i += 1
                    continue
                j = i
                while j + 1 < self.n and on[j + 1]:
                    j += 1
                if j - i >= 100:                      # 至少 800mm 弧长
                    found.append(dict(center=center, sign=ORBIT_DIR, i0=i, i1=j,
                                      circle_guide=bool(CIRCLE_GUIDE_1
                                                        if center is OBS_1
                                                        else CIRCLE_GUIDE_3)))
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
        # ★ 2026-10-01：跟踪「绕1 段的实测累计扫掠角」。
        #   口径必须与策略计圈器 Diagnostic.update() **完全一致**，否则会
        #   比裁判更早判定"已合规"⇒ 绕不足一圈（危险）。
        #   计圈器口径（line ~914）：`hypot(x-OBS_1) < 330.0` 才累计方位角增量。
        #   ⚠️ 曾用 `abs(r1-200) < 120`（即 80~320mm），比 330 更严 ⇒ swept 偏小
        #      ⇒ 触发偏早。已改为 330，与裁判同一把尺。
        if ORBIT1_EXIT_DEG:
            r1 = math.hypot(x - OBS_1[0], y - OBS_1[1])
            if r1 < 330.0:
                az = math.atan2(y - OBS_1[1], x - OBS_1[0])
                if self._orb1_prev_az is not None:
                    da = az - self._orb1_prev_az
                    while da > math.pi:
                        da -= 2 * math.pi
                    while da < -math.pi:
                        da += 2 * math.pi
                    self._orb1_swept += da
                self._orb1_prev_az = az
            else:
                self._orb1_prev_az = None
            for orb in self.orbits:
                if orb['center'] is OBS_1:
                    orb['swept_deg'] = math.degrees(self._orb1_swept)
        return best_d

    # ---------- 目标点 ----------
    def _target_ahead(self, x, y):
        """参考脚本 test.py 的「橡皮筋」前瞻（2026-09-29 移植，替代旧的"按弧长前推"）。

        在 idx 之后逐点扫描，取**直线距离**不超过 L 的点里最远的那个；
        一旦某点距离超过 L 立刻停止扫描。L 按候选点自身的 x 取：
            |x| < 320 -> 140（障碍区视野）   否则 -> 100（巡航视野）

        与旧写法的关键差别：鱼一旦偏离航线，远处所有点都会 > L，
        扫描在第 1~2 个点就 break ⇒ 目标被拉回鱼**附近**，
        引导方向天然带"回中"分量。旧写法不管鱼偏多远都取 L 弧长之后的点，
        方向几乎等于切向、没有回中，鱼就一路外漂/切内弯
        （实机：障碍1 绕柱半径从 196 单调漂到 283，航向误差被顶到 -70°）。
        """
        best = None
        best_d = -1.0
        hi = min(self.n, self.idx + 120)
        for i in range(self.idx, hi):
            px, py = self.pts[i]
            d = math.hypot(px - x, py - y)
            L = LOOKAHEAD_WIDE if abs(px) < LOOKAHEAD_WIDE_X else LOOKAHEAD_OPEN
            if d > L:
                break
            if d > best_d:
                best_d, best = d, i
        if best is None:
            return self.pts[min(self.idx, self.n - 1)]
        return self.pts[best]

    def in_orbit3(self, x, y):
        """返回 (是否在障碍3 绕柱段, 到柱心的半径)。供半径调速用。"""
        for orb in self.orbits:
            if orb['center'] is OBS_3 and orb['i0'] <= self.idx <= orb['i1']:
                return True, math.hypot(x - OBS_3[0], y - OBS_3[1])
        return False, 0.0

    def desired_point(self, x, y):
        # 1) 绕柱：「连续圆周引导」——
        #    目标点 = 理想圆(半径 R) 与「以鱼为心、弦长 ORBIT_LOOKAHEAD 的圆」
        #    的交点，取绕行方向那一侧；进/出绕柱段时与「路径追踪方向」做 smoothstep
        #    淡入淡出（窗口由 ORBIT_BLEND_IN / ORBIT_BLEND_OUT 控制）。
        #    R 按绕的哪个柱分别取（障碍1 = ORBIT_R_GUIDE_1，障碍3 = ORBIT_R_GUIDE）；
        #    某个柱没挂引导时走纯路径追踪（d 就是纯追踪方向）。
        for orb in self.orbits:
            if orb['i0'] <= self.idx <= orb['i1']:
                # ★ 2026-10-01：绕1 段「实测累计角主动出弯」。
                #   一旦鱼真实绕过的方位角达到 ORBIT1_EXIT_DEG（默认 360°），
                #   说明**合规圈数已达成**，此时立刻把路径索引推进到绕1 段末端
                #   （orb['i1']），并令本段退出绕柱分支 ⇒ 后续走纯路径追踪。
                #
                #   为什么必须推进 idx（而不是只关掉圆周引导）：
                #   绕1 段剩下的 idx..i1 这些采样点**本身就在 r=200 圆上**，
                #   若只关引导，路径追踪仍会把鱼拉回圆周、继续绕（白改）。
                #   推进到 i1 后，前瞻目标直接落在**出弯切线**上，鱼才真正离开圆周。
                #
                #   连续性：触发点 (–947,44) 处圆周弦向 ≈51.9°，
                #   推进到 i1−24=216 后路径前瞻向 = 48.1° ⇒ **跳变仅 2.9°**，近乎连续。
                if (ORBIT1_EXIT_DEG and orb['center'] is OBS_1
                        and abs(orb.get('swept_deg', 0.0)) >= ORBIT1_EXIT_DEG):
                    target_idx = int(orb['i1'] - ORBIT1_EXIT_SKIP)
                    if self.idx < target_idx:
                        self.idx = target_idx
                        self.mode = 'path'
                        ax, ay = self._target_ahead(x, y)
                        return ax, ay, 'path'
                bx, by = self._target_ahead(x, y)
                d = math.atan2(by - y, bx - x)           # 路径追踪方向（基线）
                if orb.get('circle_guide'):
                    cx, cy = orb['center']
                    rx, ry = x - cx, y - cy
                    r = math.hypot(rx, ry)
                    R = ORBIT_R_GUIDE_1 if orb['center'] is OBS_1 else ORBIT_R_GUIDE
                    if r > 1e-3 and abs(r - R) < ORBIT_LOOKAHEAD < (r + R):
                        co = ((r * r + R * R - ORBIT_LOOKAHEAD * ORBIT_LOOKAHEAD)
                              / (2.0 * r * R))
                        ang = (math.atan2(ry, rx)
                               + orb['sign'] * math.acos(_clamp(co, -1.0, 1.0)))
                        gx = cx + R * math.cos(ang)
                        gy = cy + R * math.sin(ang)
                        d_c = math.atan2(gy - y, gx - x)
                        w_in = _clamp((self.idx - orb['i0'] - ORBIT_BLEND_IN) / 10.0,
                                      0.0, 1.0)
                        w_out = _clamp((orb['i1'] - self.idx - ORBIT_BLEND_OUT) / 10.0,
                                       0.0, 1.0)
                        w = (w_in * w_in * (3.0 - 2.0 * w_in)
                             * w_out * w_out * (3.0 - 2.0 * w_out))
                        d += w * _norm_angle(d_c - d)
                self.mode = 'orbit'
                self.gate_y_latch = None
                return x + 200.0 * math.cos(d), y + 200.0 * math.sin(d), 'orbit'
        # 2) 过门：
        #    ★ 2026-10-03「锁定入场 y」——实测走廊入口 y 散布 3.5~43.6mm，而固定目标
        #    GATE_Y_BIAS=25 会让**低入场局爬升 ~20mm** ⇒ 横向过冲到 y=35 ⇒ 尾尖(-135)
        #    横扫到 y≈+47 ⇒ 蹭上门柱下沿(y=75)。改为进走廊首帧把目标 y 锁成当时的 y
        #    （夹在 ±GATE_Y_LATCH_CLAMP），鱼基本直飞 ⇒ 偏航≈0 ⇒ 尾扫从 ~47 降到 ~25。
        if self.corridor and self.corridor[0] <= self.idx <= self.corridor[1]:
            self.mode = 'gate'
            if GATE_Y_LATCH:
                if self.gate_y_latch is None:
                    self.gate_y_latch = _clamp(y, -GATE_Y_LATCH_CLAMP,
                                               GATE_Y_LATCH_CLAMP)
                ty = self.gate_y_latch
            else:
                ty = GATE_Y_BIAS
            return x + LOOKAHEAD_GATE, ty, 'gate'
        # 3) 常规纯追踪
        ax, ay = self._target_ahead(x, y)
        self.mode = 'path'
        self.gate_y_latch = None
        return ax, ay, 'path'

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
        self.t_elapsed = 0.0

    def step(self, current_yaw, target_direction, mode, now=None, z=None):
        now = time.monotonic() if now is None else now
        if self.last_time is None:
            dt = 1.0 / 60.0
        else:
            dt = _clamp(now - self.last_time, 0.004, 0.1)
        self.last_time = now
        self.t_elapsed += dt

        err = _norm_angle(target_direction - current_yaw)
        err_deg = math.degrees(err)
        # PID 用固定 dt=YAW_PID_DT（对齐参考脚本）；尾摆相位下面仍用真实 dt。
        corr = self.pid.calculate(err_deg, YAW_PID_DT)
        if START_SOFT_S > 0.0 and self.t_elapsed < START_SOFT_S:
            k = _clamp(self.t_elapsed / START_SOFT_S, 0.0, 1.0)
            corr *= (START_SOFT_FLOOR + (1.0 - START_SOFT_FLOOR) * k)
        if mode == 'orbit' and ORBIT_YAW_GAIN != 1.0:
            corr *= ORBIT_YAW_GAIN
        corr = _clamp(corr, -TAIL_LIMIT * 0.8, TAIL_LIMIT * 0.8)
        tail = _clamp(TAIL_AMP * math.sin(self.phase) + corr,
                      -TAIL_LIMIT, TAIL_LIMIT)

        if mode == 'orbit':
            base = FORCE_ORBIT
        elif mode == 'gate':
            base = FORCE_CRUISE * GATE_FORCE_SCALE
        else:
            base = FORCE_CRUISE
        # 入弯减载：航向误差越大，推力越低（详见常量区 TURN_SLOWDOWN 说明）。
        # 死区内保持全推力，所以直道巡航不受影响；一旦入弯转不过来立刻卸力，
        # 速度降下来 ⇒ 同样的横推力能把鱼拽回设计圆上。
        err_abs = abs(err_deg)
        if err_abs > TURN_SLOWDOWN_DEAD:
            k = min(1.0, (err_abs - TURN_SLOWDOWN_DEAD)
                    / max(1.0, TURN_SLOWDOWN_ERR - TURN_SLOWDOWN_DEAD))
            base *= (1.0 - TURN_SLOWDOWN * k)
        # 差动推力辅助转向：需要右转(顺时针)时左鳍加力、右鳍减力。
        # 默认 TURN_ASSIST_GAIN=0（关闭，见常量区说明）；启用时加双闸门——
        # 泳层偏离 340 超过 30mm、或航向误差很小，都不再加差动。
        zz = TARGET_Z if z is None else z
        if (TURN_ASSIST_GAIN > 0.0 and mode in ('orbit', 'gate')
                and abs(zz - TARGET_Z) < 30.0 and abs(err_deg) > 8.0):
            assist = _clamp(-TURN_ASSIST_GAIN * err_deg,
                            -TURN_ASSIST_MAX, TURN_ASSIST_MAX)
        else:
            assist = 0.0
        wl = _clamp(base + assist, -WING_FORCE_LIMIT, WING_FORCE_LIMIT)
        wr = _clamp(base - assist, -WING_FORCE_LIMIT, WING_FORCE_LIMIT)

        pdt = TAIL_PHASE_DT if TAIL_PHASE_DT > 0.0 else dt
        self.phase = (self.phase + 2 * math.pi * TAIL_FREQ * pdt) % (2 * math.pi)
        self.last_tail, self.last_force = tail, base
        return tail, wl, wr


class DepthController:
    """以 z=340 为目标，输出两侧相同的胸鳍角（度）。-90° = 纯前进。"""

    def __init__(self, target_z=TARGET_Z, base_angle=WING_ANGLE_BASE,
                 kp=0.015, kv=0.03, pitch_gain=1.0,
                 max_correction=12.0, slew_rate=30.0):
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
        self.last_clear = 1e9      # 本帧的瞬时鱼体间隙（min_clear 是全程最小值）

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
        self.last_clear = c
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
# ⚠️ 每次开跑都会用 'w' 打开 LOG_CSV ⇒ 上一次的明细被冲掉。
# 实机复跑是唯一的验证手段，明细丢了就没法复盘，所以再存一份带时间戳的档案。
LOG_DIR = os.path.join(_HERE, 'runs')
LOG_STAMP = time.strftime('%Y%m%d_%H%M%S')
LOG_ARC = os.path.join(LOG_DIR, 'fish_run_log_%s.csv' % LOG_STAMP)
LOG_SUMMARY_ARC = os.path.join(LOG_DIR, 'fish_run_summary_%s.txt' % LOG_STAMP)
LOG_KEEP = 40                      # 档案最多保留多少个跑次

LOG_HEADER = (
    'frame,t_run,wall,x,y,z,yaw_deg,pitch_deg,roll_deg,'
    'fwd_x,fwd_y,fwd_z,speed,'
    'mode,path_idx,tgt_x,tgt_y,des_dir_deg,yaw_err_deg,'
    'tail_cmd,wing_l,wing_r,wing_angle,'
    'd_obs1,d_gateU,d_gateL,d_obs3,body_clear,clr_min,'
    'lap1,lap3,gate_pass,at_finish\n')

_log_file = None
_log_arc = None
_log_state = {'frame': 0, 'rows': 0, 'err': 0, 'last_write': -1.0}

# 计时：DEPTH_MODE='fixed' 时 depth.calculate() 不会被调用 ⇒ depth.elapsed 恒为 0，
# 日志的 t_run 列和摘要的"总用时"全成了 0。这里单独用墙钟记一个"从首帧起"的用时。
# （注意：官方成绩以 Scripts/project1.csv 为准，这里只是复盘用。）
_CLOCK = {'t0': None, 'last': 0.0}

# 单局自动化状态（默认关闭，不影响比赛用；批量回归时置环境变量 FISH_AUTO_EXIT=1）
#   仿真器在一局结束时就不再发 FishInfo ⇒ 靠"帧间隔"判断本局已结束并自动退出，
#   便于脚本端连续跑很多局做统计。退出时 atexit 照常写 fish_run_summary.txt。
_AUTO_EXIT = (os.environ.get('FISH_AUTO_EXIT') == '1')
_IDLE = {'last': None, 't0': None, 'n': 0, 'gap_limit': 2.5, 'hard_limit': 75.0,
         'passed': False, 'reset': False}


def _prune_archives():
    """档案只留最近 LOG_KEEP 次，防止 runs/ 无限膨胀。"""
    try:
        fs = sorted(f for f in os.listdir(LOG_DIR) if f.startswith('fish_run_log_'))
        for f in fs[:-LOG_KEEP]:
            try:
                os.remove(os.path.join(LOG_DIR, f))
            except Exception:
                pass
    except Exception:
        pass


def _open_log():
    global _log_file, _log_arc
    try:
        _log_file = open(LOG_CSV, 'w')
        _log_file.write(LOG_HEADER)
        _log_file.flush()
    except Exception as exc:                       # 日志失败也不能影响控制
        print('[log] 无法打开日志文件 %s : %s' % (LOG_CSV, exc))
        _log_file = None
    try:
        if not os.path.isdir(LOG_DIR):
            os.makedirs(LOG_DIR)
        _prune_archives()
        _log_arc = open(LOG_ARC, 'w')
        _log_arc.write(LOG_HEADER)
        _log_arc.flush()
    except Exception as exc:
        print('[log] 无法写入档案日志 %s : %s' % (LOG_ARC, exc))
        _log_arc = None
    print('[log] 每帧日志 -> %s' % LOG_CSV)
    print('[log] 本次档案 -> %s' % (LOG_ARC if _log_arc else '（失败）'))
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
    if _log_file is None and _log_arc is None:
        return
    line = ','.join(_fmt(v) for v in row) + '\n'
    for fh in (_log_file, _log_arc):
        if fh is None:
            continue
        try:
            fh.write(line)
            fh.flush()
        except Exception:
            # 只报前几次，避免刷屏；不静默吞掉（否则日志会"看起来在写、其实为空"）
            _log_state['err'] = _log_state.get('err', 0) + 1
            if _log_state['err'] <= 3:
                traceback.print_exc()
    if _log_state['err'] == 0:
        _log_state['rows'] = _log_state.get('rows', 0) + 1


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
        lines.append('总用时(本日志计时): %.2f s   ← 官方成绩请看 Scripts/project1.csv'
                     % _CLOCK['last'])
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
        txt = '\n'.join(lines) + '\n'
        open(LOG_SUMMARY, 'w').write(txt)
        if _log_arc is not None:
            try:
                open(LOG_SUMMARY_ARC, 'w').write(txt)
            except Exception:
                pass
        print('[log] 摘要已写入 %s' % LOG_SUMMARY)
        for ln in lines:
            print(ln)
    except Exception:
        traceback.print_exc()
    for fh in (_log_file, _log_arc):
        try:
            if fh is not None:
                fh.close()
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

    tail, wl, wr = swim.step(yaw, target_dir, mode, z=z)

    # 极端高度保护（沿用原逻辑）
    if z > 1000.0:
        wl *= 0.5
        wr *= 0.5
    elif z < 200.0:
        wl = min(WING_FORCE_LIMIT, wl * 1.2)
        wr = min(WING_FORCE_LIMIT, wr * 1.2)

    wl = _clamp(wl, -WING_FORCE_LIMIT, WING_FORCE_LIMIT)
    wr = _clamp(wr, -WING_FORCE_LIMIT, WING_FORCE_LIMIT)
    if DEPTH_MODE == 'fixed':
        # 鳍角恒定 -90°：推力完全朝前，z 与 pitch 保持不变（实机验证零漂移）
        wing_angle = WING_ANGLE_BASE
    else:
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
        now_wall = time.time()
        if _CLOCK['t0'] is None:
            _CLOCK['t0'] = now_wall
        if _IDLE['t0'] is None:
            _IDLE['t0'] = now_wall
        _IDLE['last'] = now_wall
        _IDLE['n'] += 1
        # 单局自动化：鱼跑到过 500 之后又被送回起点 ⇒ 仿真器已开新一局 ⇒ 本局结束
        if x >= 500.0:
            _IDLE['passed'] = True
        if _IDLE['passed'] and x <= -1200.0:
            _IDLE['reset'] = True
        el = now_wall - _CLOCK['t0']
        _CLOCK['last'] = el
        _write_row([
            0, el, now_wall, x, y, z,
            math.degrees(yaw), pitch, roll,
            fwd[0], fwd[1], fwd[2], info['speed'],
            mode, guide.idx, info['tx'], info['ty'],
            math.degrees(math.atan2(info['ty'] - y, info['tx'] - x)),
            info['yaw_err'],
            tail, wl, wr, wing_angle,
            dc[0], dc[1], dc[2], dc[3], diag.last_clear, diag.min_clear,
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
print('[start] 路径采样点 %d 个，绕柱半径 %.0fmm（引导圆 %.0fmm），推力 巡航%.0f/绕柱%.0f（限制50）'
      % (guide.n, ORBIT_R, ORBIT_R_GUIDE, FORCE_CRUISE, FORCE_ORBIT))
print('[start] 泳层模式 %s，前瞻 常规%.0f/障碍区%.0f'
      % (DEPTH_MODE, LOOKAHEAD_OPEN, LOOKAHEAD_WIDE))

# ---- 单局自动化：本局结束（仿真器把鱼送回起点 / 停止发帧）就自动退出 ----
while True:
    time.sleep(1 / 100)
    if not _AUTO_EXIT:
        continue
    if _IDLE['reset']:
        print('[auto] 检测到鱼被送回起点（新一局开始），本局结束，自动退出；本局 %d 帧'
              % _IDLE['n'])
        break
    if _IDLE['last'] is None:
        continue
    gap = time.time() - _IDLE['last']
    if gap > _IDLE['gap_limit']:
        print('[auto] 已 %.1fs 未收到 FishInfo（本局结束），自动退出；本局 %d 帧'
              % (gap, _IDLE['n']))
        break
    if time.time() - _IDLE['t0'] > _IDLE['hard_limit']:
        print('[auto] 超过 %.0fs 硬上限，自动退出' % _IDLE['hard_limit'])
        break
