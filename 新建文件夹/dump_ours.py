# -*- coding: utf-8 -*-
"""打印我方日志(fish_run_log.csv 格式)在指定时间窗内的关键量。"""
import csv, sys, math, io

COLS = ['frame','t_run','wall','x','y','z','yaw_deg','pitch_deg','roll_deg',
        'fwd_x','fwd_y','fwd_z','speed','mode','idx','tgt_x','tgt_y',
        'des_dir','yaw_err','tail','wing_l','wing_r','wing_angle',
        'd1','dgu','dgl','d3','body_clear','clr_min','lap1','lap3','gate','fin']

def main():
    path = sys.argv[1]
    t0 = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
    t1 = float(sys.argv[3]) if len(sys.argv) > 3 else 1e9
    step = float(sys.argv[4]) if len(sys.argv) > 4 else 0.25
    rows = list(csv.reader(io.open(path, encoding='utf-8-sig', errors='replace')))
    hdr = rows[0]
    # 兼容：t_run 列名
    ti = hdr.index('t_run') if 't_run' in hdr else hdr.index('elapsed_s')
    data = rows[1:]
    print("== %s  rows=%d" % (path, len(data)))
    print("   t      x       y      r1     r3    ang3   yaw  yawerr  tail  wl   wr   wang   z   clr  mode   idx")
    last = -1e9
    for r in data:
        if len(r) < 30: continue
        try:
            t = float(r[ti])
        except ValueError:
            continue
        if t < t0:
            continue
        if t > t1:
            break
        if t - last < step - 1e-9:
            continue
        last = t
        x = float(r[hdr.index('x')]); y = float(r[hdr.index('y')]); z = float(r[hdr.index('z')])
        r1 = math.hypot(x + 750.0, y); r3 = math.hypot(x - 750.0, y)
        ang3 = math.degrees(math.atan2(y, x - 750.0))
        print("%6.2f %8.1f %7.1f %6.1f %6.1f %6.1f %6.1f %6.1f %6.1f %5.0f %5.0f %6.1f %6.1f %6.1f %-6s %4s  tgt(%7.1f,%6.1f) des%6.1f"
              % (t, x, y, r1, r3, ang3,
                 float(r[hdr.index('yaw_deg')]), float(r[hdr.index('yaw_err_deg')]),
                 float(r[hdr.index('tail_cmd')]),
                 float(r[hdr.index('wing_l')]), float(r[hdr.index('wing_r')]),
                 float(r[hdr.index('wing_angle')]),
                 z, float(r[hdr.index('body_clear')]),
                 r[hdr.index('mode')], r[hdr.index('path_idx')],
                 float(r[hdr.index('tgt_x')]), float(r[hdr.index('tgt_y')]),
                 float(r[hdr.index('des_dir_deg')])))

if __name__ == '__main__':
    main()
