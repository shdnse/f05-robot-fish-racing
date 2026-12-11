"""safeclamp 批次分析：
1) 从 runs 档案统计每局 T / 负帧 / 绕3
2) 提取 gate 段 tgt_y 最大值 => 是否触发 GATE_SAFE_CLAMP(14)
3) 提取 start_yaw_peak => 是否越过 START_YAW_LIMIT(21)
用法: python _sc.py <dir> [--after HHMM]
"""
import os, sys, csv, io, glob, math

def load(d, after=None):
    out = []
    if not os.path.isdir(d):
        return out
    for fn in sorted(os.listdir(d)):
        if not fn.endswith('.csv') or not fn.startswith('fish_run_log'):
            continue
        # 排除 smokecheck 产物
        if 'smoke' in fn.lower():
            continue
        p = os.path.join(d, fn)
        rows = list(csv.DictReader(io.open(p, encoding='utf-8', errors='replace')))
        if not rows:
            continue
        if 't_run' not in rows[0]:
            continue
        tmax = max(float(r.get('t_run') or 0) for r in rows)
        if tmax < 3.0:
            continue
        out.append((fn, rows))
    return out

def stat(rows):
    T = max(float(r.get('t_run') or 0) for r in rows)
    neg = sum(1 for r in rows if float(r.get('body_clear') or 99) < 0)
    # start_yaw_peak
    yp = 0.0
    for r in rows:
        t = float(r.get('t_run') or 0)
        if t > 1.2:
            break
        a = abs(float(r.get('yaw_deg') or 0))
        if a > yp:
            yp = a
    # gate 段 tgt_y 最大绝对值 + 是否被 clamp 到 14
    gy = None
    tgtmax = None
    for r in rows:
        if r.get('mode') == 'gate':
            gy = float(r.get('tgt_y') or 0)
            break
    if gy is not None:
        tgtmax = gy
    # 出缝 y (x in [180,260])
    yex = None
    for r in rows:
        x = float(r.get('x') or 0)
        if 180 <= x <= 260:
            yex = float(r.get('y') or 0)
    return T, neg, yp, tgtmax, yex

def run(d, after=None):
    recs = load(d, after)
    print(f'dir={d}  n={len(recs)}')
    if not recs:
        return
    Ts = []
    for fn, rows in recs:
        T, neg, yp, tgt, yex = stat(rows)
        Ts.append(T)
        flag = ''
        if tgt is not None and abs(abs(tgt) - 14.0) < 0.6:
            flag = ' <== SAFE(14)'
        if T > 14.6:
            flag += '  ***SLOW'
        print(f'  {fn[-22:]}  T={T:6.2f}  neg={neg:3d}  yaw0={yp:5.1f}  gate_tgt={tgt}  y_exit={yex}{flag}')
    Ts.sort()
    n = len(Ts)
    if n:
        import statistics as st
        print(f'  -> n={n} best={Ts[0]:.2f} med={st.median(Ts):.2f} worst={Ts[-1]:.2f}')
        for th in (14.6, 14.8, 15.0, 15.5, 16.0, 17.0):
            c = sum(1 for t in Ts if t <= th)
            print(f'     <= {th}: {c}/{n} = {100.0*c/n:.1f}%')

if __name__ == '__main__':
    d = sys.argv[1] if len(sys.argv) > 1 else 'runs'
    run(d)
