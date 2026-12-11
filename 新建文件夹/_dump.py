# -*- coding: utf-8 -*-
"""_dump.py <tag> —— 把当前 runs 逐局关键指标写成 TSV（滚动前留证）。"""
import io, os, sys, glob
RUNS = r'C:/Users/Administrator/Desktop/最优/runs'
tag = sys.argv[1] if len(sys.argv) > 1 else 'x'
out = []
for f in sorted(glob.glob(os.path.join(RUNS, 'fish_run_log_*.csv'))):
    ts = os.path.basename(f).replace('fish_run_log_','').replace('.csv','')
    try:
        with io.open(f, encoding='utf-8', errors='replace') as fh:
            h = fh.readline().strip().split(',')
            I = {k: h.index(k) for k in ['t_run','x','y','z','yaw_deg','speed','body_clear']}
            tend=0.0; clr=9e9; neg=0; ymx=0.0; ypost=0.0; spmin=9e9; zr0=9e9; zr1=-9e9
            for line in fh:
                p = line.rstrip('\n').split(',')
                if len(p) < len(h): continue
                try:
                    t=float(p[I['t_run']]); x=float(p[I['x']]); y=float(p[I['y']]); z=float(p[I['z']])
                    yw=float(p[I['yaw_deg']]); sp=float(p[I['speed']]); bc=float(p[I['body_clear']])
                except Exception: continue
                tend=t
                if z<zr0: zr0=z
                if z>zr1: zr1=z
                if bc<clr: clr=bc
                if bc<0: neg+=1
                if -100<=x<=340 and abs(yw)>ymx: ymx=abs(yw)
                if 0<=x<=340 and abs(yw)>ypost: ypost=abs(yw)
                if 50<=x<=250 and sp<spmin: spmin=sp
        out.append('%s\t%.2f\t%.1f\t%d\t%.1f\t%.1f\t%.0f\t%.0f' % (ts,tend,clr,neg,ymx,ypost,spmin,zr1-zr0))
    except Exception as e:
        print('ERR', ts, e)
fn = '_dump_%s.tsv' % tag
io.open(fn,'w',encoding='utf-8').write('ts\ttend\tclr\tneg\tyawmx\tyawpost\tspmin\tzrange\n'+'\n'.join(out)+'\n')
print('写入 %s : %d 局' % (fn, len(out)))
