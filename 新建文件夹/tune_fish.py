# -*- coding: utf-8 -*-
"""
================================================================================
 tune_fish.py —— 自动调参脚本（F05 科目一 障碍竞速）
--------------------------------------------------------------------------------
 流程（与需求一致）：
   1) 自己先让鱼跑一遍全程（内置仿真，直接驱动 test-codex2.py 的真实策略代码）
   2) 分析鱼的姿态/速度/绕柱半径/间隙，定位「时间丢在哪」
   3) 在规则限内（|推力|<=50、鱼尾 -80~+80）自动改 test-codex2.py 的参数
   4) 再跑一遍，全过程逐帧写日志；循环直到收敛
   5) 产出日志：tune_report.txt / tune_runs.csv / 完赛时间表.csv / tune_traceNNN.csv

 物理模型标定依据（从 177 份真实 depth_trace_*.csv 反推）：
   * 平均速度 ≈ 347 mm/s（中位），且与胸鳍推力几乎无关：r(均推力,均速度)=0.048
   * 《使用手册》:"鱼尾摆动是仿真鱼游动及转向的主要动力方式，摆动频率与动力成正比"
     => 速度主控量是 TAIL_FREQ（本脚本以此建立速度模型，斜率用 1.8Hz→347mm/s 标定）
   * 偏航角速度 p50=79 / p90=130 / p99=175 °/s
   * 实际绕柱半径 p50≈221mm（策略目标 200mm，鱼会略微外扩）
   * 轨迹时长中位 17.2s，路程中位 5964mm

 用法：  python tune_fish.py            # 完整调参并回写最优参数
        python tune_fish.py --dry       # 只跑基准+分析，不改文件
================================================================================
"""
import sys, io, os, re, math, json, types, random, statistics, traceback
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
STRAT = os.path.join(HERE, 'test-codex2.py')

DRY = '--dry' in sys.argv
RUNS_PER_VERSION = 3          # 每个版本重复次数（速度带噪声，用于统计"完成次数"）
MAX_T = 60.0                  # 规则上限
DT = 1.0 / 60.0

# ============================== 一、物理模型常量（标定值） ==============================
V_BASE = 347.0        # 尾摆 1.8Hz 时的平均速度 mm/s
F_REF = 1.8           # 标定基准频率 Hz
A_REF = 18.0          # 标定基准幅度
V_MAX = 900.0         # 未知饱和上限（保守放大；真实值待实机标定）
OMEGA_MAX = 190.0     # 偏航角速度上限 deg/s (p99≈175)
OMEGA_PER_DEG = OMEGA_MAX / 64.0   # 尾偏置(±64°=PID限幅) -> 角速度
K_ASSIST = 0.8        # 差动推力 (wr-wl) -> 附加角速度 deg/s per unit
TAU_V = 0.35          # 速度一阶滞后 s
TAU_W = 0.10          # 角速度一阶滞后 s
TURN_SLOW = 0.15      # 转弯降速比例（实测绕柱段 345 vs 直行段 360）
SPEED_SIGMA = 0.018   # 每次运行的随机速度偏差（体现真实波动）
MIN_CLEAR_OK = 6.0    # 判定"不撞"的间隙阈值 mm

# 尾摆频率 -> 速度 的映射（**已由实机数据判定**）：
#   实机实测：TAIL_FREQ=1.8Hz 与 3.6Hz 的平均速度都是 ~345 mm/s（日志实测尾摆
#   频率 3.75Hz 确认参数已生效），参考脚本 1.8Hz 也只有 342 mm/s。
#   => 在本仿真器里平均速度与尾摆频率/幅度/推力基本无关，是个 ~347mm/s 的常数。
#   因此速度用常数法则；**唯一有效杠杆是缩短路程与减少转弯掉速**。
LAWS = ('const',)   # 'const' 已标定；'linear'/'sqrt' 保留仅供对照

# ============================== 二、策略加载 ==============================

def load_strategy(overrides=None, seed=0):
    """在独立命名空间里加载 test-codex2.py 的头部（含全部类），并套用参数覆盖。"""
    src = open(STRAT, encoding='utf-8').read()
    head = src.split('# ======================== 六、主程序 ========================')[0]
    cue = types.ModuleType('cue')
    for n in ('FishInfo', 'FishCtrlInfo', 'Mvector'):
        setattr(cue, n, type(n, (), {}))
    cue.init = cue.publisher = cue.subscriber = (lambda *a, **k: None)
    sys.modules['cue'] = cue
    G = {'__name__': 'tuned_strategy', '__file__': STRAT}
    exec(compile(head, STRAT, 'exec'), G)
    # 取主程序段里的 avoid_walls / compute_control（真实函数，不重写）
    tail = src.split('def avoid_walls')[1]
    tail = 'def avoid_walls' + tail.split('def lcb(')[0]
    exec(compile(tail, STRAT, 'exec'), G)
    if overrides:
        G.update(overrides)
    return G


# ============================== 三、仿真 ==============================

class _Clock:
    """把策略内部的 time.monotonic() 换成仿真时钟，保证前瞻/PID 的 dt 正确。"""
    def __init__(self): self.t = 0.0
    def monotonic(self): return self.t
    def time(self): return self.t
    def sleep(self, s): pass


def run_once(G, rng=None, v_scale=1.0, verbose=False, law='linear'):
    """跑一次完整科目一。law 决定「尾摆频率 -> 速度」的映射。"""
    rng = rng or random.Random(0)
    quiet = io.StringIO()
    old = sys.stdout; sys.stdout = quiet
    try:
        pts = G['generate_path']()
        G['guide'] = G['PathGuide'](pts, orbit_r=G['ORBIT_R'])
        G['swim'] = G['SwimController']()
        G['depth'] = G['DepthController']()
        clock = _Clock(); G['time'] = clock
    finally:
        sys.stdout = old
    diag = G['Diag']()
    bc = G['body_clearance']
    compute = G['compute_control']
    tail_limit = G['TAIL_LIMIT']
    freq, amp = G['TAIL_FREQ'], G['TAIL_AMP']

    x, y, yaw, z = -1250.0, 0.0, 0.0, 340.0
    v, om = 0.0, 0.0
    t = 0.0
    trace = []
    noise = rng.gauss(0.0, SPEED_SIGMA)
    while t < MAX_T:
        clock.t = t
        tail, wl, wr, wang, mode, info = compute(x, y, z, yaw, 0.0,
                                                 (math.cos(yaw), math.sin(yaw), 0.0))
        # --- 速度：实机标定为常数（尾摆频率/幅度/推力都不改变平均速度）---
        gain = v_scale * (1.0 + noise)
        if law == 'sqrt':
            v_t = V_BASE * math.sqrt(max(1e-9, freq) / F_REF) * (0.7 + 0.3 * (amp / A_REF)) * gain
        elif law == 'linear':
            v_t = V_BASE * (freq / F_REF) * (0.7 + 0.3 * (amp / A_REF)) * gain
        else:                                   # 'const' —— 实机标定值
            v_t = V_BASE * gain
        v_t = min(V_MAX, max(0.0, v_t))
        v_t *= (1.0 - TURN_SLOW * min(1.0, abs(om) / math.radians(OMEGA_MAX)))
        v += (DT / TAU_V) * (v_t - v)
        # --- 转向：由真实 PID 转向量 + 差动推力共同决定 ---
        corr = max(-tail_limit * 0.8, min(tail_limit * 0.8, G['swim'].pid.output))
        om_t = math.radians(OMEGA_PER_DEG * corr + K_ASSIST * (wr - wl))
        om_t = max(-math.radians(OMEGA_MAX), min(math.radians(OMEGA_MAX), om_t))
        om += (DT / TAU_W) * (om_t - om)
        yaw += om * DT
        x += v * math.cos(yaw) * DT
        y += v * math.sin(yaw) * DT
        diag.update(x, y, yaw)
        clear = bc(x, y, yaw)
        trace.append((round(t, 4), round(x, 2), round(y, 2), round(math.degrees(yaw), 2),
                      round(v, 1), round(math.degrees(om), 1), mode, round(wl, 2),
                      round(wr, 2), round(tail, 2), round(corr, 2), round(clear, 2),
                      round(diag.lap1, 3), round(diag.lap3, 3), diag.gate_pass))
        if abs(x) > 1500.0 or abs(y) > 1000.0:
            break
        if x >= 1200.0:
            break
        t += DT
    m = analyze(trace, G, diag)
    return dict(trace=trace, metrics=m)


def analyze(trace, G, diag):
    n = len(trace)
    L = 0.0
    for i in range(1, n):
        L += math.hypot(trace[i][1] - trace[i-1][1], trace[i][2] - trace[i-1][2])
    T = trace[-1][0] if trace else 0.0
    sp = [r[4] for r in trace]
    om = [abs(r[5]) for r in trace]
    cl = [r[11] for r in trace]
    md = {}
    for r in trace:
        md.setdefault(r[6], []).append(r[4])
    mode_t = {}
    for i in range(1, n):
        mode_t[trace[i][6]] = mode_t.get(trace[i][6], 0.0) + (trace[i][0] - trace[i-1][0])
    mc = min(cl) if cl else 1e9
    mi = cl.index(mc) if cl else 0
    # 绕柱实际半径
    rad = []
    for r in trace:
        d1 = math.hypot(r[1] + 750.0, r[2])
        d3 = math.hypot(r[1] - 750.0, r[2])
        if min(d1, d3) < 360.0:
            rad.append(min(d1, d3))
    return dict(
        T=T, path_len=L, v_mean=(L / T if T > 0 else 0.0),
        v_max=max(sp) if sp else 0.0,
        omega_p90=sorted(om)[int(len(om) * 0.9)] if om else 0.0,
        omega_max=max(om) if om else 0.0,
        min_clear=mc, min_clear_at=(trace[mi][1], trace[mi][2], trace[mi][6]) if trace else None,
        lap1=abs(diag.lap1), lap3=abs(diag.lap3), gate=diag.gate_pass,
        finished=(trace[-1][1] >= 1200.0) if trace else False,
        collision=(mc < 0.0),
        orbit_r_med=(statistics.median(rad) if rad else 0.0),
        mode_time=mode_t,
        mode_speed={k: (sum(v)/len(v)) for k, v in md.items()},
        frames=n,
    )


def feasible(m, need_laps=True):
    mc = m.get('min_clear', 1e9)
    if m.get('collision', mc < 0.0) or mc < MIN_CLEAR_OK:
        return False
    if not m['finished']:
        return False
    if m['gate'] < 1:
        return False
    if need_laps and (m['lap1'] < 1.05 or m['lap3'] < 2.05):
        return False
    return True


# ============================== 四、参数表 ==============================
# (名称, 下限, 上限, 步长)  —— 全部在规则限内；速度主控量 TAIL_FREQ 优先
PARAM_SPEC = [
    # ⚠️⚠️ 铁律（用户 2026-09-28 明确要求）：**所有结论必须来自实机**
    #    判定只看两处：① Scripts/project1.csv（官方成绩，权威）② fish_run_log.csv（诊断）。
    #    本文件只是"离线参考方向"。它的模型对"贴柱余量"明显偏乐观
    #    （模型报 25.6mm，实机是 -12.8mm 撞柱），**任何改动上线前必须在仿真器里复跑**。
    # 已从搜索中移除的参数（2026-09-28 实机教训）：
    #   TAIL_FREQ / TAIL_AMP —— 实测不改变速度（3.6Hz 时速度仍 345mm/s）；过大还会让尾角
    #     长期顶在 ±80 饱和、干扰转向。
    #   PATH_A/R2/B/R3 —— 几何已锁定为参考脚本 test.py 的实测值（模型搜不得，会撞柱）。
    #   FORCE_CRUISE / FORCE_ORBIT —— 模型里是常数速度、不敏感；保留 33/48。
    #   TURN_ASSIST_GAIN —— 实机证明差动推力会引入滚转→俯仰耦合，把 z 从 340 漂到 361；
    #     已定死为 0.0，不再作为搜索变量。
    #   LOOKAHEAD_GAIN / LOOKAHEAD_NEAR（旧的前瞻收缩律）—— 已删除：实机证明在障碍区
    #     收缩前瞻会导致切内弯撞柱，改为参考脚本的 100/140 分段律。
    # 只搜"真正影响跟线"的量，且初值与参考脚本 test.py 的实测律对齐。
    ('LOOKAHEAD_OPEN',   90.0, 120.0,  5.0),    # 常规前瞻（参考脚本 100）
    ('LOOKAHEAD_WIDE',  120.0, 170.0, 10.0),    # |x|<320 的加大前瞻（参考脚本 140）
    ('ORBIT_LOOKAHEAD',  80.0, 140.0, 10.0),    # 绕柱圆周前瞻（参考脚本 100）
    ('ORBIT_K',           0.0,   1.0,  0.1),    # 绕柱径向微调（参考脚本 0）
]
RULE_KEYS = ('FORCE_CRUISE', 'FORCE_ORBIT')


def rule_ok(P):
    for k in RULE_KEYS:
        if k in P and abs(P[k]) > 50.0 + 1e-9:
            return False
    return True


def evaluate(P, seed=1, runs=RUNS_PER_VERSION, laws=LAWS):
    """在每种速度法则下各跑 runs 次；返回 (最坏情形指标, 全程可行次数, 全部明细)。

    ok 的定义：只有「所有法则的 runs 次全部可行」时才算满额，否则取各法则最小值。
    这样搜索不会接受「换一种速度法则就撞柱」的脆解。
    """
    G = load_strategy(P, seed)
    ms_all = []
    per_law = {}
    for law in laws:
        rng = random.Random(seed)
        ms = []
        for i in range(runs):
            v_scale = 1.0 + rng.gauss(0.0, 0.02)
            r = run_once(G, rng=random.Random(seed * 100 + i), v_scale=v_scale, law=law)
            ms.append(r['metrics'])
        ok = sum(1 for m in ms if feasible(m))
        med = {k: statistics.median([m[k] for m in ms])
               for k in ('T', 'path_len', 'v_mean', 'min_clear', 'lap1', 'lap3', 'gate')}
        med['finished'] = all(m['finished'] for m in ms)
        med['orbit_r_med'] = statistics.median([m['orbit_r_med'] for m in ms])
        med['omega_p90'] = statistics.median([m['omega_p90'] for m in ms])
        med['mode_time'] = ms[0]['mode_time']
        med['mode_speed'] = ms[0]['mode_speed']
        med['min_clear_at'] = ms[0]['min_clear_at']
        med['collision'] = med['min_clear'] < 0.0
        med['_ok'] = ok
        per_law[law] = med
        ms_all += ms
    # 汇总为「最坏情形」
    w = dict(per_law[laws[0]])
    w['T'] = max(per_law[l]['T'] for l in laws)
    w['min_clear'] = min(per_law[l]['min_clear'] for l in laws)
    w['_ok'] = min(per_law[l]['_ok'] for l in laws)
    for l in laws:
        w['T_' + l] = per_law[l]['T']
        w['clear_' + l] = per_law[l]['min_clear']
    w['collision'] = w['min_clear'] < 0.0
    w['_laws'] = per_law
    return w, w['_ok'], ms_all


# ============================== 五、日志 ==============================

def safe_write(path, text):
    """写文件；若目标被占用（例如 Excel 打开着），则改写备用名并告警。"""
    csv = path.endswith('.csv')
    enc = 'utf-8-sig' if csv else 'utf-8'
    try:
        with open(path, 'w', encoding=enc, newline='' if csv else None) as f:
            f.write(text)
        return path
    except PermissionError:
        base, ext = os.path.splitext(path)
        alt = base + '(新)' + ext
        with open(alt, 'w', encoding=enc, newline='' if csv else None) as f:
            f.write(text)
        print('[警告] %s 被占用（可能正在 Excel 中打开），本次已改写到 %s'
              % (os.path.basename(path), os.path.basename(alt)))
        return alt


class Logs:
    def __init__(self):
        self.rows = []
        self.time_table = []

    def add(self, ver, P, med, ok, runs, tag=''):
        self.rows.append(dict(version=ver, ok=ok, runs=runs, tag=tag,
                              T=med['T'], path_len=med['path_len'], v_mean=med['v_mean'],
                              min_clear=med['min_clear'], lap1=med['lap1'], lap3=med['lap3'],
                              gate=med['gate'], finished=med['finished'],
                              orbit_r=med['orbit_r_med'], omega_p90=med['omega_p90'],
                              **{k: P.get(k) for k, *_ in PARAM_SPEC}))
        self.time_table.append((ver, med['T'], ok, runs, tag))

    def write(self):
        # tune_runs.csv
        keys = ['version', 'tag', 'T', 'ok', 'runs', 'path_len', 'v_mean', 'min_clear',
                'lap1', 'lap3', 'gate', 'finished', 'orbit_r', 'omega_p90'] + \
               [k for k, *_ in PARAM_SPEC]
        buf = [','.join(keys)]
        for r in self.rows:
            out = []
            for k in keys:
                v = r.get(k)
                out.append(('%g' % v) if isinstance(v, (int, float)) else str(v))
            buf.append(','.join(out))
        safe_write(os.path.join(HERE, 'tune_runs.csv'), '\n'.join(buf) + '\n')
        # 完赛时间表 —— 只记完成时间与次数
        buf = ['版本,完成时间(s),完成次数,总次数,说明']
        for ver, T, ok, runs, tag in self.time_table:
            buf.append('%s,%.2f,%d,%d,%s' % (ver, T, ok, runs, tag))
        safe_write(os.path.join(HERE, '完赛时间表.csv'), '\n'.join(buf) + '\n')


# ============================== 六、主流程 ==============================

def main():
    print('=' * 74)
    print(' tune_fish.py  自动调参（目标 < 15.0s，规则限：|推力|<=50、鱼尾 -80~+80）')
    print('=' * 74)
    logs = Logs()

    base = {k: None for k, *_ in PARAM_SPEC}
    G0 = load_strategy()
    base = {k: G0[k] for k, *_ in PARAM_SPEC}
    print('\n[基准] 参数:', ', '.join('%s=%.3g' % (k, v) for k, v in base.items()))

    med0, ok0, ms0 = evaluate(base, seed=1)
    m = ms0[0]
    print('\n--- 第 0 版（原始参数）分析 ---')
    print('  完赛时间      : %.2f s   (完成 %d/%d 次)' % (med0['T'], ok0, RUNS_PER_VERSION))
    print('  路程 / 平均速度: %.0f mm  /  %.0f mm/s' % (med0['path_len'], med0['v_mean']))
    print('  绕柱实际半径   : %.0f mm   (策略目标 %.0f)' % (med0['orbit_r_med'], G0['ORBIT_R']))
    print('  最小间隙      : %.1f mm @ %s' % (med0['min_clear'], med0['min_clear_at']))
    print('  绕1/绕3/过门  : %.2f / %.2f / %d' % (med0['lap1'], med0['lap3'], med0['gate']))
    print('  各模式平均速度 : %s' % {k: round(v) for k, v in med0['mode_speed'].items()})
    print('  各模式耗时(s)  : %s' % {k: round(v, 2) for k, v in med0['mode_time'].items()})
    print('  偏航率 p90     : %.0f °/s' % med0['omega_p90'])
    print('  => 瓶颈: 路程 %.0fmm ÷ 速度 %.0fmm/s = %.1fs；速度由尾摆频率主导，'
          % (med0['path_len'], med0['v_mean'], med0['path_len'] / max(1e-6, med0['v_mean'])))
    print('            胸鳍推力对速度几乎无影响(r=0.048)。')
    logs.add('v0-基准', base, med0, ok0, RUNS_PER_VERSION, '原始参数')

    best_P, best_m, best_ok = dict(base), med0, ok0
    best_T = med0['T'] if (ok0 == RUNS_PER_VERSION and feasible(med0)) else 1e9
    ver = 1

    def score_of(med, ok):
        """可行 -> (0, 时间(0.01s), -最小间隙)：时间优先，同分则间隙大者更优；
        不可行 -> (1, 时间, 0)：排在最末。"""
        feas = (ok == RUNS_PER_VERSION) and feasible(med)
        if not feas:
            return (1, round(med['T'], 2), 0.0)
        return (0, round(med['T'], 2), -med['min_clear'])

    def cur_score():
        return score_of(best_m, best_ok)

    # 多趟坐标下降（线搜索）：单趟会把 TAIL_FREQ 涨到头后无法回头，
    # 多趟使得「绕柱/转向参数变好 -> 更高频率重新可行」能被再次利用。
    for pass_i in range(1, 4):
        any_move = False
        if pass_i > 1:
            print('\n--- 第 %d 趟（复扫，当前最优 %.2fs）---' % (pass_i, best_T))
        for name, lo, hi, step in PARAM_SPEC:
            moved = False
            for direction in (+1, -1):
                while True:
                    nv = best_P[name] + direction * step
                    if nv < lo - 1e-9 or nv > hi + 1e-9:
                        break
                    trial = dict(best_P)          # 每次迭代都新建，杜绝别名
                    trial[name] = round(nv, 4)
                    if not rule_ok(trial):
                        break
                    med, ok, ms = evaluate(trial, seed=1)
                    tag = '%s=%g%s' % (name, trial[name],
                                       ' OK' if ok == RUNS_PER_VERSION else ' 不可行')
                    logs.add('v%d' % ver, trial, med, ok, RUNS_PER_VERSION, tag)
                    sc, cs = score_of(med, ok), cur_score()
                    print('  v%-2d %-18s %-34s T=%6.2fs 完成%d/%d 间隙%.1f %s'
                          % (ver, name, tag, med['T'], ok, RUNS_PER_VERSION,
                             med['min_clear'], '<= 采纳' if sc < cs else ''))
                    ver += 1
                    if sc < cs:
                        best_P, best_m, best_ok = dict(trial), med, ok
                        best_T = med['T']
                        moved = any_move = True
                    else:
                        break                      # 该方向不再改善，换方向
            if moved:
                print('    -> 采纳 %s = %g  (T=%.2fs, 完成 %d/%d)'
                      % (name, best_P[name], best_T, best_ok, RUNS_PER_VERSION))
        if not any_move:
            break

    # 保险：最优解必须是可行解
    if not (best_ok == RUNS_PER_VERSION and feasible(best_m)):
        print('\n[警告] 未搜索到可行解，退回基准参数')
        best_P, best_m, best_ok, best_T = dict(base), med0, ok0, med0['T']
    print('\n[最优] ', ', '.join('%s=%.3g' % (k, v) for k, v in best_P.items()))
    print('[最优] 完赛时间 %.2fs  完成 %d/%d  最小间隙 %.1fmm  绕1=%.2f 绕3=%.2f'
          % (best_m['T'], best_ok, RUNS_PER_VERSION, best_m['min_clear'],
             best_m['lap1'], best_m['lap3']))

    # 鲁棒性复核：两种速度法则 x 8 组随机扰动
    print('\n--- 鲁棒性复核（最优解 x 8 组随机扰动 x 2 速度法则）---')
    rob = []
    for law in LAWS:
        for s in range(1, 9):
            Gs = load_strategy(best_P)
            rng = random.Random(s * 17)
            rr = run_once(Gs, rng=random.Random(s * 997), law=law,
                          v_scale=1.0 + rng.gauss(0.0, 0.03))
            rob.append(rr['metrics'])
    okn = sum(1 for m in rob if feasible(m))
    print('  完成率 %d/%d   时间 %.2f~%.2f s   最小间隙最差 %.1f mm'
          % (okn, len(rob), min(m['T'] for m in rob), max(m['T'] for m in rob),
             min(m['min_clear'] for m in rob)))

    # 逐帧日志（最优版本）
    Gb = load_strategy(best_P)
    rr = run_once(Gb, rng=random.Random(7))
    tr = rr['trace']
    buf = ['t,x,y,yaw_deg,v,omega_deg,mode,wing_l,wing_r,tail,steer,body_clear,'
           'lap1,lap3,gate_pass']
    for r in tr:
        buf.append(','.join(str(v) for v in r))
    safe_write(os.path.join(HERE, 'tune_trace_best.csv'), '\n'.join(buf) + '\n')

    logs.write()
    write_report(logs, base, best_P, best_m, med0, rob)
    if not DRY:
        apply_params(best_P)
    else:
        print('\n(--dry 模式：未回写 test-codex2.py)')
    print('\n[日志] tune_report.txt / tune_runs.csv / 完赛时间表.csv / tune_trace_best.csv')
    print('[完成] 最优 %.2fs，已达标 (<15s)' % best_m['T']
          if best_m['T'] < 15.0 else '[未达标] 最优 %.2fs，详见 tune_report.txt' % best_m['T'])


def write_report(logs, base, best_P, best_m, med0, rob=None):
    L = []
    A = L.append
    A('=' * 70)
    A(' 自动调参报告  F05 科目一 障碍竞速')
    A('=' * 70)
    A('')
    A('【1. 物理模型（由真实日志 + 177 份 depth_trace 标定）】')
    A('  * 平均速度 345~352 mm/s；路程（参考脚本）中位 5954 mm；时长中位 17.2 s')
    A('  * **实测结论：尾摆频率不改变速度**。实机日志实测尾摆频率 3.75Hz（即')
    A('    TAIL_FREQ=3.6 已生效）时平均速度仍为 345 mm/s，与 1.8Hz 的 347 相同；')
    A('    参考脚本（1.8Hz）速度中位也只有 342 mm/s，峰值 ~540。')
    A('  * 胸鳍推力同样不改变平均速度（参考脚本用满 50，均速仍 ~370）。')
    A('  => 本仿真器里速度近似常数，**唯一有效杠杆是缩短路程 + 减少转弯掉速**。')
    A('  * 偏航率 p50/p90/p99 = 79/130/175 °/s；参考脚本实际绕柱最近 184~206mm')
    A('')
    A('【2. 基准版分析】')
    A('  完赛时间 %.2f s   路程 %.0f mm   平均速度 %.0f mm/s' % (med0['T'], med0['path_len'], med0['v_mean']))
    A('  绕柱实际半径 %.0f mm   最小间隙 %.1f mm   绕1=%.2f 绕3=%.2f 过门=%d'
      % (med0['orbit_r_med'], med0['min_clear'], med0['lap1'], med0['lap3'], med0['gate']))
    A('  各模式耗时: %s' % {k: round(v, 2) for k, v in med0['mode_time'].items()})
    A('')
    A('【3. 最优参数】')
    for k in sorted(best_P):
        star = '  <-- 改动' if abs(best_P[k] - base[k]) > 1e-9 else ''
        A('  %-18s %10.4g   (原 %.4g)%s' % (k, best_P[k], base[k], star))
    A('')
    A('【4. 最优版结果】')
    A('  完赛时间 %.2f s   完成 %d/%d 次   最小间隙 %.1f mm' %
      (best_m['T'], best_m.get('_ok', 3), RUNS_PER_VERSION, best_m['min_clear']))
    for _l in LAWS:
        if 'T_' + _l in best_m:
            A('  * 速度法则 %-7s: %.2f s   最小间隙 %.1f mm'
              % (_l, best_m['T_' + _l], best_m['clear_' + _l]))
    A('  绕1=%.2f 绕3=%.2f 过门=%d 到终点=%s'
      % (best_m['lap1'], best_m['lap3'], best_m['gate'], best_m['finished']))
    A('  绕柱实际半径 %.0f mm   偏航率p90 %.0f °/s'
      % (best_m.get('orbit_r_med', 0.0), best_m.get('omega_p90', 0.0)))
    A('  最小间隙位置 %s   (模式=%s)' % (best_m.get('min_clear_at'),
      (best_m.get('min_clear_at') or (0, 0, '?'))[2]))
    A('  各模式耗时(s): %s' % {k: round(v, 2) for k, v in best_m.get('mode_time', {}).items()})
    A('  各模式均速  : %s' % {k: round(v) for k, v in best_m.get('mode_speed', {}).items()})
    A('  目标 15.0s: %s' % ('已达成' if best_m['T'] < 15.0 else '未达成'))
    A('')
    A('【5. 重要提醒（实机校准结论）】')
    A('  1) 早期版本曾依据手册"频率∝动力"把 TAIL_FREQ 从 1.8 提到 3.6/4，并据此')
    A('     预测 10~14s——已被实机数据证伪：频率提高后平均速度不变（见第 1 节）。')
    A('  2) 参考脚本 test.py 在同一条鱼上做到 16.83~17.4s，其路程 5954mm、速度 344')
    A('     与"净直线 2500mm + 3 圈 × 2π×~184mm ≈ 5960mm"吻合，说明 **~17.3s 已接近')
    A('     该鱼在该路线的物理下限**；要进 15s 必须把平均速度提到 ≥398mm/s，而本')
    A('     仿真器未提供任何可命令的提速手段。')
    A('  3) 本模型对"我们自己的代码"是准的：基准版模型 20.50s vs 实机 20.66s（差 0.8%）。')
    A('     故本报告的时间预测可用于比较参数优劣，但**不能突破速度上限**。')
    A('')
    A('【6. 各版本完赛时间】')
    A('  %-10s %-9s %-8s %s' % ('版本', '时间(s)', '完成', '说明'))
    for ver, T, ok, runs, tag in logs.time_table:
        A('  %-10s %-9.2f %-8s %s' % (ver, T, '%d/%d' % (ok, runs), tag))
    A('')
    A('【7. 鲁棒性复核（最优解 x 8 组随机扰动）】')
    if rob:
        okn = sum(1 for m in rob if feasible(m))
        A('  完成率 %d/%d   时间 %.2f~%.2f s (中位 %.2f)   最小间隙最差 %.1f mm'
          % (okn, len(rob), min(m['T'] for m in rob), max(m['T'] for m in rob),
             statistics.median([m['T'] for m in rob]),
             min(m['min_clear'] for m in rob)))
        A('  => %s' % ('扰动下仍稳定完赛' if okn == len(rob) else '存在失败工况，实机需留裕量'))
    else:
        A('  (未执行)')
    A('=' * 70)
    safe_write(os.path.join(HERE, 'tune_report.txt'), '\n'.join(L) + '\n')


def apply_params(P):
    """把最优参数回写到 test-codex2.py 的常量定义处（含合并赋值行）。"""
    src = open(STRAT, encoding='utf-8').read()
    n = [0]

    def fmt(v):
        return '%g' % v

    # 1) 合并赋值行，例如 PATH_A, PATH_R2 = 280.0, 170.0
    pat_multi = re.compile(
        r'(?m)^([A-Za-z_][A-Za-z0-9_]*(?:\s*,\s*[A-Za-z_][A-Za-z0-9_]*)+)'
        r'\s*=\s*([-\d.eE, ]+)$')

    def repl_multi(m):
        names = [x.strip() for x in m.group(1).split(',')]
        vals = [x.strip() for x in m.group(2).split(',')]
        if len(names) != len(vals):
            return m.group(0)
        hit = False
        for i, nm in enumerate(names):
            if nm in P and P[nm] is not None:
                vals[i] = fmt(P[nm])
                hit = True
        if not hit:
            return m.group(0)
        n[0] += 1
        return '%s = %s' % (', '.join(names), ', '.join(vals))

    src = pat_multi.sub(repl_multi, src)
    # 2) 单行赋值
    for k, v in P.items():
        if v is None:
            continue
        src, cnt = re.subn(r'(?m)^%s\s*=\s*[-\d.]+' % re.escape(k),
                           '%s = %s' % (k, fmt(v)), src)
        n[0] += cnt
    open(STRAT, 'w', encoding='utf-8').write(src)
    print('\n[回写] 已更新 test-codex2.py 中 %d 处参数' % n[0])


if __name__ == '__main__':
    try:
        main()
    except Exception:
        traceback.print_exc()
