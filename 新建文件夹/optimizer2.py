# -*- coding: utf-8 -*-
"""optimizer2.py —— 真机自主调参循环 v7（稳定性优先 · 永不停机版）

v7 相对 v6 的两处改动（2026-09-29 下午，起因：v6 接受了"零撞柱"配置，
但那份配置 6 局的最差间隙只有 0.8mm —— 是走运，不是稳）：

1. **评分加"安全裕量"项**：
       score = 中位 + 0.60×(最差−中位) + 2.0×撞柱次数 + 0.60×max(0, 12mm − 最差间隙)
   并把中位数**绝对上限**定在 16.10s（用户底线"成绩保持 16 秒内"）。
   v6 只把"间隙 < −2mm"当撞柱 ⇒ 0.8mm 和 20mm 得分一样 ⇒ 搜索会一直在刀刃上挑配置。

2. **候选清单换成"围绕当前参照"的邻域**：过门对齐簇 / 过渡几何簇 / 绕柱留白簇。

v6 相对 v5 的差别（2026-09-29 改，起因：用户抱怨"有时撞墙、有时完美"，要稳）：

评分从「最优单局 + 0.5×中位数」换成 **稳定性优先复合评分**：

        score = 中位数 + 0.60 × (最差单局 − 中位数) + 2.0 × 撞柱次数

v5 的坑：1.0 的权重压在"最优单局"上 ⇒ 搜索偏爱"偶尔飞快、常常刮墙"的配置。
实测证据（夜间 optimizer_log2.txt）：
  · rnd927  6 局间隙 11.7/12.0/0.6/14.6/13.5/15.0（**全为正**）、用时 15.46~16.51，
    score 23.375 → **被拒**；
  · rnd890  3 局刮墙（-3.3/-3.1/-10.4），score 23.218 → **被接受**。
结论：优化器当时压根没在追稳定性。v6 以中位数为基准，对"最差单局"和"撞柱次数"
双重加罚，并加**硬护栏**：撞柱次数多于参照配置 → 无条件拒绝，快多少都不要。

其余机制：
1. **`--forever` 永不退出**：固定候选清单跑完 → 随机局部搜索（围绕当前最好配置
   扰动 1~2 个参数），一直跑下去，符合"不许停"的要求。
2. **回归用 autorun2.py**：瞬时间隙取 `body_clear`（v5 起已修，别再用 `clr_min`）；
   失败局自动重试一次；卡死局 26s 早退。
3. **崩溃后仍可还原**：每接受一个候选就写 `auto/best_params.json`，
   `python restore_best.py` 一键还原。
4. 每轮写心跳 `auto/hb.txt`，便于外部监控是否还活着。
5. 每个候选都会把**参数增量**打进日志，便于事后做"参数→稳定性"归因。

用法：
    python optimizer2.py [每候选局数] [--forever]
"""
import atexit
import io
import json
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STRAT = os.path.join(HERE, 'test-codex2.py')
AUTO = os.path.join(HERE, 'auto')
LOGF = os.path.join(AUTO, 'optimizer_log2.txt')
HB = os.path.join(AUTO, 'hb.txt')
BASE_BAK = os.path.join(AUTO, 'test-codex2.optimizer2_base.bak')
BESTF = os.path.join(AUTO, 'best_params.json')
PY = sys.executable

RUNS_DEFAULT = 6
TIMEOUT = 45
GAP = 0.10          # 稳定性评分至少要改善这么多
MED_GUARD = 0.50    # 中位数护栏（相对参照）
TAIL_W = 0.60       # "最差单局超出中位"的权重（越大越逼迫收敛尾部）
HIT_CLR = -2.0      # 单局最小间隙 < 此值 = 刮/撞柱一次
COLL_PEN = 2.0      # 每次撞柱的罚分（秒）——稳定性硬指标
# ---- v7 新增：安全裕量 + 时间上限 ----
SAFE_GAP = 12.0     # 目标"最差一局"的间隙（mm）。见 score_of 里的说明。
MARGIN_W = 0.60     # 最差间隙每比 SAFE_GAP 少 1mm 记的罚分（秒当量）
MED_CAP = 16.10     # 中位数**绝对**上限：超过就拒（守住用户"成绩保持 16 秒内"的底线）

TRACKED = ['ORBIT_R_GUIDE', 'ORBIT_R_GUIDE_1', 'TAIL_AMP', 'FORCE_ORBIT',
           'FORCE_CRUISE', 'GATE_FORCE_SCALE', 'TAIL_FREQ', 'ORBIT_LOOKAHEAD',
           'LOOKAHEAD_GATE', 'LOOKAHEAD_OPEN', 'LOOKAHEAD_WIDE', 'LOOKAHEAD_WIDE_X',
           'PATH_A', 'PATH_R2', 'PATH_B', 'PATH_R3',
           'CIRCLE_GUIDE_1', 'CIRCLE_GUIDE_3', 'YAW_KP',
           'ORBIT_BLEND_IN', 'ORBIT_BLEND_OUT']


def _restore(_signum=None, _frame=None):
    try:
        if os.path.exists(BASE_BAK):
            shutil.copy2(BASE_BAK, STRAT)
            sys.stderr.write('[optimizer2] 已还原 %s\n' % os.path.basename(STRAT))
    finally:
        os._exit(1)


for _s in (signal.SIGTERM, signal.SIGINT):
    try:
        signal.signal(_s, _restore)
    except (ValueError, OSError):
        pass

# ---------------------------------------------------------------- 固定候选清单
# ★ 2026-09-29 19:0x 结构改动（M 授权，见 test-codex2.py 常量区注释）：
#   过门后过渡几何 PATH_B/PATH_R3 由 (310,155) 改为 **(170,480)**。
#   依据：M 自测 16 局擦碰全部落在"出缝隙→绕右柱"入口（orbit 54 帧 / gate 3 / path 1），
#   逐帧对照证明是"起转太晚→爬升来不及"；旧 R3=155 要求 347/155=128°/s 的初始
#   转向角速度（贴近鱼的能力上限），新 R3=480 只需 41°/s。
#   ⇒ 旧候选清单里所有 B=320/330/340、R3=145/155/165 的条目已作废并替换；
#     PATH_B/PATH_R3 也已从 SPACE 随机空间移除（成对约束，随机组合会废局）。
# ★ v7 说明：候选一律写成**绝对值**，而下面的邻域是按"当前已被接受的参照配置"
#   来定的。参照配置（2026-09-29 14:1x，v6 连续接受链的终点 + 上面这处结构改动）：
#       PATH_A=290, PATH_R2=180, PATH_B=330, PATH_R3=155
#       LOOKAHEAD_GATE=170, ORBIT_R_GUIDE(_1)=185, ORBIT_LOOKAHEAD=105
#       LOOKAHEAD_OPEN=100, LOOKAHEAD_WIDE=140, LOOKAHEAD_WIDE_X=350
#       ORBIT_BLEND_IN=15, ORBIT_BLEND_OUT=10, FORCE_CRUISE=16, FORCE_ORBIT=20
#   它 6 局零撞柱（最优 15.56 / 中位 16.11 / 最差 16.43），但**最差间隙只有 0.8mm**。
#   ⇒ v7 的任务：在"零撞柱"基础上把**最差间隙**抬上去（这才是真的稳），
#     同时把中位数压进 16.0s。所以候选分三簇：过门对齐 / 过渡几何 / 绕柱留白。
CANDIDATES = [
    # ---- 簇 1：过门段对齐（撞柱 12/18 发生在这里；前瞻决定横向纠偏增益）----
    ('G175', {'LOOKAHEAD_GATE': 175.0}, '过门前瞻 170→175'),
    ('G165', {'LOOKAHEAD_GATE': 165.0}, '过门前瞻 170→165'),
    ('G160', {'LOOKAHEAD_GATE': 160.0}, '过门前瞻 170→160'),
    ('G180', {'LOOKAHEAD_GATE': 180.0}, '过门前瞻 170→180'),
    ('G150', {'LOOKAHEAD_GATE': 150.0}, '过门前瞻 170→150'),
    # ---- 簇 2：过门 × 新过渡几何 联调（单变量多半无效，得成对试）----
    ('G180_B170R480', {'LOOKAHEAD_GATE': 180.0, 'PATH_B': 170.0, 'PATH_R3': 480.0},
     '过门 180 + 新过渡(170,480)'),
    ('G175_B170R480', {'LOOKAHEAD_GATE': 175.0, 'PATH_B': 170.0, 'PATH_R3': 480.0},
     '过门 175 + 新过渡(170,480)'),
    ('G185_B170R480', {'LOOKAHEAD_GATE': 185.0, 'PATH_B': 170.0, 'PATH_R3': 480.0},
     '过门 185 + 新过渡(170,480)'),
    # ---- 簇 3：新过渡几何邻域（2026-09-29 结构改动：R3 155→480，起转要求
    #      角速度从 128°/s 降到 41°/s；这里只做小邻域微调）----
    ('B150R480', {'PATH_B': 150.0, 'PATH_R3': 480.0}, '过渡切点 170→150'),
    ('B190R480', {'PATH_B': 190.0, 'PATH_R3': 480.0}, '过渡切点 170→190'),
    ('B170R420', {'PATH_B': 170.0, 'PATH_R3': 420.0}, '过渡半径 480→420'),
    ('B170R560', {'PATH_B': 170.0, 'PATH_R3': 560.0}, '过渡半径 480→560'),
    ('B160R440', {'PATH_B': 160.0, 'PATH_R3': 440.0}, '过渡(160,440)'),
    ('A295', {'PATH_A': 295.0}, '第一过渡弧中心 290→295'),
    ('A285', {'PATH_A': 285.0}, '第一过渡弧中心 290→285'),
    ('R2_175', {'PATH_R2': 175.0}, '过渡弧半径 180→175'),
    ('R2_190', {'PATH_R2': 190.0}, '过渡弧半径 180→190'),
    # ---- 簇 4：绕柱留白（间隙的另一个来源；半径+ = 安全余量+）----
    ('ORB195', {'ORBIT_R_GUIDE': 195.0, 'ORBIT_R_GUIDE_1': 195.0}, '绕柱留白 +10mm'),
    ('ORB192', {'ORBIT_R_GUIDE': 192.0, 'ORBIT_R_GUIDE_1': 192.0}, '绕柱留白 +7mm'),
    ('ORB180', {'ORBIT_R_GUIDE': 180.0, 'ORBIT_R_GUIDE_1': 180.0}, '绕柱收到 180（换时间）'),
    ('ORBLA95', {'ORBIT_LOOKAHEAD': 95.0}, '绕柱圆周前瞻 105→95'),
    ('ORBLA115', {'ORBIT_LOOKAHEAD': 115.0}, '绕柱圆周前瞻 105→115'),
    ('BLI25', {'ORBIT_BLEND_IN': 25.0}, '入弯淡入 15→25'),
    ('BLO20', {'ORBIT_BLEND_OUT': 20.0}, '出弯淡出 10→20'),
    # ---- 簇 5：障碍区/常规前瞻与过门负载 ----
    ('LW170', {'LOOKAHEAD_WIDE': 170.0}, '障碍区前瞻 140→170'),
    ('LW120', {'LOOKAHEAD_WIDE': 120.0}, '障碍区前瞻 140→120'),
    ('WX300', {'LOOKAHEAD_WIDE_X': 300.0}, '宽阔区判定 x 350→300'),
    ('WX400', {'LOOKAHEAD_WIDE_X': 400.0}, '宽阔区判定 x 350→400'),
    ('LO110', {'LOOKAHEAD_OPEN': 110.0}, '常规前瞻 100→110'),
    ('GFS090', {'GATE_FORCE_SCALE': 0.90}, '过门推力 ×0.90（防掉速塌陷）'),
    ('YAW20', {'YAW_KP': 2.0}, '航向增益 2.2→2.0'),
]

# 随机局部搜索空间：name -> (lo, hi, 步长)
SPACE = {
    'TAIL_AMP': (19.0, 30.0, 1.0),
    'FORCE_ORBIT': (12.0, 30.0, 2.0),
    'FORCE_CRUISE': (10.0, 32.0, 2.0),
    'GATE_FORCE_SCALE': (0.55, 1.05, 0.10),
    'ORBIT_R_GUIDE': (168.0, 205.0, 2.5),
    'ORBIT_R_GUIDE_1': (168.0, 205.0, 2.5),
    'TAIL_FREQ': (2.30, 3.60, 0.15),
    'ORBIT_LOOKAHEAD': (80.0, 130.0, 5.0),
    'LOOKAHEAD_GATE': (85.0, 230.0, 5.0),
    'LOOKAHEAD_OPEN': (95.0, 185.0, 10.0),
    'LOOKAHEAD_WIDE': (120.0, 210.0, 10.0),
    'LOOKAHEAD_WIDE_X': (250.0, 430.0, 30.0),
    'YAW_KP': (1.70, 3.00, 0.15),
    'PATH_A': (265.0, 335.0, 10.0),
    'PATH_R2': (155.0, 225.0, 10.0),
    # ⚠️ 2026-09-29：PATH_B / PATH_R3 已从随机搜索空间**移除**（冻结）。
    #   它们是"过门后过渡几何"，B 与 R3 必须成对满足内公切线约束，随机组合会
    #   直接让 Dubins 无解（generate_path 返回空）而白白废掉一局。要动就在
    #   CANDIDATES 里显式列出成对的绝对值（已离线用 auto/_geo_grid.txt 校验过）。
    'ORBIT_BLEND_IN': (5.0, 30.0, 5.0),
    'ORBIT_BLEND_OUT': (5.0, 30.0, 5.0),
}


def sh(cmd, timeout=1800):
    return subprocess.run(cmd, cwd=HERE, capture_output=True, text=True,
                          timeout=timeout, shell=False)


# 策略文件里常量行的两种写法（行级匹配，注释单独捕获）
LINE_SINGLE = re.compile(r'^(\s*)([A-Z_][A-Z0-9_]*)\s*=\s*([^\s#]+)(.*)$')
LINE_TUPLE = re.compile(r'^(\s*)([A-Z_][A-Z0-9_]*(?:\s*,\s*[A-Z_][A-Z0-9_]*)+)'
                        r'\s*=\s*([^#\n]*?)\s*(#.*)?$')


def set_const(name, value):
    """改写常量，支持两种写法，且**元组里任意位置**的那一项都能改：

        NAME = v
        A, B, C = v1, v2, v3

    ⚠️ 2026-09-29 修的坑：旧版的正则只能替换元组里**第一项**
    （`^NAME\\s*,\\s*[^=\\n]*?=`），所以 `PATH_R2` / `PATH_R3`（它们不是元组首项）
    永远改不动 ⇒ `TRA_280_170_300_150` 这组优先级最高的"过门过渡几何"候选
    被静默跳过 20 多次，整晚没测到。返回改了几处。
    """
    lines = io.open(STRAT, encoding='utf-8').read().split('\n')
    val = repr(float(value))
    for i, ln in enumerate(lines):              # ① 单独赋值行
        m = LINE_SINGLE.match(ln)
        if m and m.group(2) == name:
            lines[i] = '%s%s = %s%s' % (m.group(1), name, val, m.group(4))
            io.open(STRAT, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
            return 1
    for i, ln in enumerate(lines):              # ② 元组赋值行（任意位置）
        m = LINE_TUPLE.match(ln)
        if not m:
            continue
        names = [x.strip() for x in m.group(2).split(',')]
        if name not in names:
            continue
        vals = [x.strip() for x in m.group(3).split(',')]
        if len(vals) != len(names):
            continue
        vals[names.index(name)] = val
        lines[i] = '%s%s = %s%s' % (m.group(1), m.group(2), ', '.join(vals),
                                    (' ' + m.group(4)) if m.group(4) else '')
        io.open(STRAT, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
        return 1
    return 0


def read_cfg():
    """读回策略文件里所有 TRACKED 常量的当前值（含元组赋值行里的任意位置）。"""
    d = {}
    for ln in io.open(STRAT, encoding='utf-8').read().split('\n'):
        m = LINE_TUPLE.match(ln)
        if m:
            names = [x.strip() for x in m.group(2).split(',')]
            vals = [x.strip() for x in m.group(3).split(',')]
            if len(names) == len(vals):
                for n, v in zip(names, vals):
                    if n in TRACKED:
                        try:
                            d[n] = float(v)
                        except ValueError:
                            pass
            continue
        m = LINE_SINGLE.match(ln)
        if m and m.group(2) in TRACKED:
            try:
                d[m.group(2)] = float(m.group(3))
            except ValueError:
                pass
    return d


def snapshot(cfg):
    io.open(BESTF, 'w', encoding='utf-8').write(
        json.dumps(cfg, indent=2, sort_keys=True))


def smoke():
    return sh([PY, 'smokecheck.py'], timeout=300).returncode == 0


def score_of(med, mx, n_hit, min_gap=float('nan')):
    """稳定性优先评分（越小越好）：

        中位数 + 0.60×(最差单局−中位) + 2.0×撞柱次数
               + 0.60×max(0, 目标间隙 − 最差间隙)

    前三项管"典型时间 / 时间右尾 / 硬撞柱"。**第 4 项是 v7 新增的安全裕量**，
    起因是 GATE170 那批"零撞柱"6 局的间隙是 0.8/7.1/21.9/4.7/11.5/8.6 ——
    最差只有 **0.8mm**。这不是"稳"，这是在刀刃上恰好没划到：
    换个初速扰动就变成 15 分之一的概率撞门，正是用户说的"忽好忽坏"。

    把"最差一局离 12mm 还差多少"折成秒计入 ⇒ 搜索会主动去换更宽的余量，
    而不是反复在 0mm 附近擦过。缺数据(NaN)时不罚，避免解析失败被反向奖励。
    """
    s = med + TAIL_W * max(0.0, mx - med) + COLL_PEN * n_hit
    if min_gap == min_gap:                      # 不是 NaN 才算
        s += MARGIN_W * max(0.0, SAFE_GAP - min_gap)
    return s


def hits_of(clrs):
    """一局的最小间隙 < HIT_CLR 记一次撞柱（clrs 是每局的最小 body_clear）。"""
    return sum(1 for c in clrs if c < HIT_CLR)


def batch(tag, n):
    """跑 n 局真机，返回 (中位数, 最优单局, 明细列表, 每局最小间隙, 原始输出)。"""
    r = sh([PY, 'autorun2.py', str(n), str(TIMEOUT), tag], timeout=TIMEOUT * n * 2 + 600)
    txt = (r.stdout or '') + (r.stderr or '')
    p = os.path.join(AUTO, 'run_%s_console.log' % tag)
    if os.path.exists(p):
        txt = io.open(p, encoding='utf-8', errors='replace').read() or txt
    times = sorted(float(m.group(2))
                   for m in re.finditer(r'\[(\w+)\]\s+官方\s+([\d.]+)s', txt))
    clrs = [float(m.group(1)) for m in
            re.finditer(r'间隙\s+(-?[\d.]+)', txt)]
    if not times:
        return None, None, [], clrs, txt
    med = times[len(times) // 2] if len(times) % 2 else \
        0.5 * (times[len(times) // 2 - 1] + times[len(times) // 2])
    return med, times[0], times, clrs, txt


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    forever = '--forever' in sys.argv
    n_runs = next((int(a) for a in args if a.isdigit()), RUNS_DEFAULT)
    if not os.path.isdir(AUTO):
        os.makedirs(AUTO)
    if not os.path.exists(BASE_BAK):
        shutil.copy2(STRAT, BASE_BAK)
    atexit.register(lambda: (shutil.copy2(BASE_BAK, STRAT)
                             if os.path.exists(BASE_BAK) else None))
    log = io.open(LOGF, 'a', encoding='utf-8')

    def w(s):
        log.write(s + '\n')
        log.flush()
        io.open(HB, 'w', encoding='utf-8').write(
            '%s  %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), s))

    mode = '永续' if forever else '单轮'
    w('\n===== optimizer2 v7 启动 %s  [%s] 每候选 %d 局  '
      'score=med+0.6*(max-med)+2.0*hits+0.6*max(0,%.0f-最差间隙)  '
      '撞柱护栏+中位%.2f上限 ON ====='
      % (time.strftime('%Y-%m-%d %H:%M:%S'), mode, n_runs, SAFE_GAP, MED_CAP))

    # ---- 基线 ----
    print('[base] 测当前配置 ...', flush=True)
    med = mn = None
    for attempt in range(3):
        med, mn, times, clrs, txt = batch('b0' if attempt == 0 else 'b0r%d' % attempt, n_runs)
        if mn is not None:
            break
        w('[base] 第 %d 次无有效成绩，重试（可能仿真器卡在结果页）' % (attempt + 1))
        time.sleep(30)
    if mn is None:
        w('[base] 连续 3 次无有效成绩，退出（需人工确认仿真器状态）')
        return
    ref_mx = times[-1]
    ref_hit = hits_of(clrs)
    base_gap = min(clrs) if clrs else float('nan')
    ref_score = score_of(med, ref_mx, ref_hit, base_gap)
    ref_med = med
    best_min = mn
    w('[base] 最优 %.2f 中位 %.2f 最差 %.2f 撞柱 %d/%d  最差间隙 %.1f  score %.3f  %s'
      % (mn, med, ref_mx, ref_hit, len(times), base_gap, ref_score, times))
    w('       间隙 %s' % '  '.join('%.1f' % c for c in clrs))
    print('[base] 最优 %.2f 中位 %.2f 最差 %.2f 撞柱 %d'
          % (mn, med, ref_mx, ref_hit), flush=True)
    cur_cfg = read_cfg()
    snapshot(cur_cfg)
    shutil.copy2(STRAT, BASE_BAK)

    # ---- 固定候选 ----
    def try_candidate(label, params, why):
        nonlocal ref_score, ref_med, ref_hit, best_min
        shutil.copy2(STRAT, BASE_BAK)
        ok = True
        for k, v in params.items():
            if not set_const(k, v):
                w('[%s] 常量 %s 不存在（未重构？）→ 跳过' % (label, k))
                ok = False
                break
        if not ok:
            shutil.copy2(BASE_BAK, STRAT)
            return False
        if not smoke():
            w('[%s] 冒烟失败 → 回滚' % label)
            shutil.copy2(BASE_BAK, STRAT)
            return False
        print('[%s] %s（%s）' % (label, params, why), flush=True)
        med, mn, times, clrs, txt = batch(label.split('_')[0][:6] + str(int(time.time()) % 1000), n_runs)
        if mn is None:
            w('[%-11s] 无有效成绩 → 回滚' % label)
            shutil.copy2(BASE_BAK, STRAT)
            return False
        mx = times[-1]
        n_hit = hits_of(clrs)
        min_gap = min(clrs) if clrs else float('nan')
        score = score_of(med, mx, n_hit, min_gap)
        clr_s = '  '.join('%.1f' % c for c in clrs[:6])
        w('[%-11s] %s\n      最优 %-6.2f 中位 %-6.2f 最差 %-6.2f 撞柱 %d/%d  '
          '最差间隙 %-6.1f score %-7.3f  %s\n      间隙 %s'
          % (label, params, mn, med, mx, n_hit, len(times), min_gap, score,
             times, clr_s))
        if mn < best_min:
            best_min = mn
            w('   ★ 历史最好单局刷新 %.2fs' % mn)
        if n_hit > ref_hit:
            shutil.copy2(BASE_BAK, STRAT)
            w('   ✗ 稳定性护栏：撞柱 %d > 参照 %d → 拒绝（不论快慢）'
              % (n_hit, ref_hit))
            print('   ✗ 撞柱 %d/%d > 参照 %d' % (n_hit, len(times), ref_hit), flush=True)
            return False
        if med > MED_CAP:
            shutil.copy2(BASE_BAK, STRAT)
            w('   ✗ 时间护栏：中位 %.2f > 上限 %.2f → 拒绝（守住 16 秒底线）'
              % (med, MED_CAP))
            print('   ✗ 中位 %.2f > 上限 %.2f' % (med, MED_CAP), flush=True)
            return False
        if score < ref_score - GAP and med <= ref_med + MED_GUARD:
            old, old_hit = ref_score, ref_hit
            ref_score, ref_med, ref_hit = score, med, n_hit
            shutil.copy2(STRAT, BASE_BAK)
            cfg = read_cfg()
            snapshot(cfg)
            cur_cfg.update(cfg)
            w('   ↑ 接受（score %.3f→%.3f，撞柱 %d→%d，最差间隙 %.1f）%s'
              % (old, score, old_hit, n_hit, min_gap, cfg))
            print('   ↑ 最优 %.2f 中位 %.2f 最差 %.2f 撞柱 %d 间隙 %.1f'
                  % (mn, med, mx, n_hit, min_gap), flush=True)
            return True
        shutil.copy2(BASE_BAK, STRAT)
        w('   ↓ 拒绝（score %.3f vs 参照 %.3f；最差间隙 %.1f）'
          % (score, ref_score, min_gap))
        print('   ↓ 最优 %s 中位 %s 最差 %s 撞柱 %d 间隙 %.1f'
              % (mn, med, mx, n_hit, min_gap), flush=True)
        return False

    for label, params, why in CANDIDATES:
        try_candidate(label, params, why)

    # ---- 永续随机局部搜索 ----
    fails = 0
    rnd = random.Random(20260929)
    while forever:
        keys = rnd.sample(list(SPACE), 1 if rnd.random() < 0.6 else 2)
        params = {}
        for k in keys:
            lo, hi, step = SPACE[k]
            base = float(cur_cfg.get(k, (lo + hi) / 2))
            v = base + rnd.choice((-2, -1, 1, 2)) * step
            params[k] = round(min(hi, max(lo, v)), 4)
        label = 'rnd' + str(int(time.time()) % 1000)
        if try_candidate(label, params, '随机邻域 %s' % keys):
            fails = 0
        else:
            fails += 1
        if fails >= 5:
            w('   ⚠ 连续 %d 次无改善/无效，可能是仿真器卡住 → 等 60s 后继续' % fails)
            time.sleep(60)
            fails = 0

    w('===== 单轮结束：历史最好单局 %.2fs =====' % best_min)


if __name__ == '__main__':
    main()
