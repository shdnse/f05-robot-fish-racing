# -*- coding: utf-8 -*-
"""_turnfit.py —— 绕柱段「转向权限」诊断。

目的：判定 ω≈107°/s 到底卡在哪一层。
  - 若 |corr| 远小于其夹取上限(TAIL_LIMIT*0.8=64) ⇒ 卡在**命令层**（增益不足）；
  - 若 |corr| 顶到 64 ⇒ 卡在**内部保护**（可放开）；
  - 若 |tail_cmd| 顶到 ±80 ⇒ 卡在**尾舵物理限**（真墙）；
  - 若 roll 峰很大 ⇒ 差动/耦合在偷走转向。

对每个 run 取 orbit 模式帧，按 绕1 / 绕3 分开：
  采样数 · ω(p50) · speed(p50) · r=v/ω · mean(tail_cmd)=corr · sd(tail_cmd)
  · |yaw_err| p50/p90 · |roll| p50/p90/max · |tail_cmd| p50/p90/sat80%

用法：python _turnfit.py [局数=14] [可选:minutes_back 过滤]
输出：auto/_turnfit.txt 并打印
"""
import os, glob, csv, math, io, sys, statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, 'Scripts', 'project1', 'runs')
OUT = os.path.join(HERE, 'auto', '_turnfit.txt')

TAIL_LIMIT = 80.0
CORR_CAP = TAIL_LIMIT * 0.8   # 64

def pct(v, q):
    if not v:
        return float('nan')
    s = sorted(v)
    k = (len(s) - 1) * q / 100.0
    lo = int(math.floor(k)); hi = int(math.ceil(k))
    if lo == hi:
        return s[lo]
    return s[lo] + (s[hi] - s[lo]) * (k - lo)

def analyze(path):
    rows = []
    with open(path, newline='', encoding='utf-8', errors='replace') as fh:
        for r in csv.DictReader(fh):
            rows.append(r)
    if len(rows) < 50:
        return None
    T = float(rows[-1]['t_run'])
    for r in rows:
        try:
            if float(r.get('at_finish', 0) or 0) >= 0.5:
                T = float(r['t_run']); break
        except Exception:
            pass
    # 只取未完成前（at_finish<0.5）的 orbit 帧，按 lap1/lap3 区分
    def collect(tagcol):
        v, sp, err, roll, tail, corr, omg = [], [], [], [], [], [], []
        prev_yaw = None; prev_t = None
        for r in rows:
            try:
                if r['mode'] != 'orbit':
                    prev_yaw = None; prev_t = None; continue
                if float(r.get('at_finish', 0) or 0) >= 0.5:
                    continue
            except Exception:
                continue
            # 用 d_obs 判断绕的是哪个柱：绕1 x<-500 区域半径；用 lap 列更稳
            lap = float(r.get(tagcol, 0) or 0)
            if lap <= 0.05:
                continue
            t = float(r['t_run']); yaw = float(r['yaw_deg'])
            s = float(r['speed']); e = abs(float(r['yaw_err_deg']))
            rl = abs(float(r['roll_deg'])); tc = float(r['tail_cmd'])
            if prev_yaw is not None and 0 < t - prev_t < 0.1:
                d = (yaw - prev_yaw + 180.0) % 360.0 - 180.0
                omg.append(abs(d) / (t - prev_t))
            prev_yaw, prev_t = yaw, t
            v.append(yaw); sp.append(s); err.append(e); roll.append(rl); tail.append(tc)
        if len(sp) < 10:
            return None
        w = pct(omg, 50) if omg else float('nan')
        sp50 = pct(sp, 50)
        r_meas = (sp50 / (w * math.pi / 180.0)) if w and w > 1 else float('nan')
        sat = sum(1 for x in tail if abs(x) >= TAIL_LIMIT - 0.5) / len(tail) * 100.0
        corr_est = sum(tail) / len(tail)
        return dict(
            n=len(sp), omg=w, sp=sp50, r=r_meas, corr=corr_est,
            sd=st.pstdev(tail) if len(tail) > 1 else 0.0,
            err50=pct(err, 50), err90=pct(err, 90),
            roll50=pct(roll, 50), roll90=pct(roll, 90), rollmax=max(roll),
            tail50=pct([abs(x) for x in tail], 50),
            tail90=pct([abs(x) for x in tail], 90), sat=sat)
    return dict(T=T, lap1=collect('lap1'), lap3=collect('lap3'))

def fmt(tag, a):
    if not a:
        return '  %-4s  (数据不足)' % tag
    return ('  %-4s n=%-4d ω%6.1f  v%5.0f  r%5.0f  corr%+6.1f(sd%4.1f)  '
            '|err| %4.1f/%4.1f  |roll| %4.1f/%4.1f/%4.1f  |tail| %4.1f/%4.1f sat%4.1f%%'
            % (tag, a['n'], a['omg'], a['sp'], a['r'], a['corr'], a['sd'],
               a['err50'], a['err90'], a['roll50'], a['roll90'], a['rollmax'],
               a['tail50'], a['tail90'], a['sat']))

def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 14
    files = sorted(glob.glob(os.path.join(RUNS, 'fish_run_log_*.csv')))[-n:]
    o = []
    w = o.append
    w('===== 绕柱转向权限诊断 (最近 %d 局) =====' % len(files))
    w('  夹取: |corr|<=%.0f  |tail|<=%.0f' % (CORR_CAP, TAIL_LIMIT))
    recs = []
    for f in files:
        a = analyze(f)
        if not a:
            continue
        recs.append(a)
        w(os.path.basename(f)[-20:])
        w(fmt('绕1', a['lap1']))
        w(fmt('绕3', a['lap3']))
    # 汇总
    for tag, key in [('绕1', 'lap1'), ('绕3', 'lap3')]:
        xs = [r[key] for r in recs if r[key]]
        if xs:
            w('  --- %s 汇总: ω p50 %.1f  corr p50 %+.1f  |tail| p50 %.1f  sat p50 %.1f%% ---'
              % (tag, pct([x['omg'] for x in xs], 50), pct([x['corr'] for x in xs], 50),
                 pct([x['tail90'] for x in xs], 50), pct([x['sat'] for x in xs], 50)))
    txt = '\n'.join(o)
    try:
        io.open(OUT, 'w', encoding='utf-8').write(txt + '\n')
    except Exception:
        pass
    print(txt)

if __name__ == '__main__':
    main()
