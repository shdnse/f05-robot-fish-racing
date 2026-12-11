# -*- coding: utf-8 -*-
"""探针：只订阅 FishInfo，数 6 秒内收到多少帧。用于判断仿真器是否在发数据。"""
import sys
import time

import cue as mycue


class Counter:
    def __init__(self):
        self.n = 0
        self.t0 = None
        self.last = None
        self.sample = None

    def cb(self, info):
        now = time.time()
        if self.t0 is None:
            self.t0 = now
        self.n += 1
        self.last = now
        if self.n <= 3:
            print('[probe] frame %d pos=(%.1f, %.1f, %.1f) rot=(%.3f, %.3f, %.3f)'
                  % (self.n, info.pos.x, info.pos.y, info.pos.z,
                     info.rot.x, info.rot.y, info.rot.z))
            sys.stdout.flush()
        self.sample = info


def main():
    tag = sys.argv[1] if len(sys.argv) > 1 else 'PROBE'
    c = Counter()
    mycue.init(tag)
    sub = mycue.subscriber(mycue.FishInfo, c.cb)
    t_start = time.time()
    while time.time() - t_start < 6.0:
        time.sleep(0.1)
    print('[probe] 6 秒收到 %d 帧' % c.n)
    if c.n:
        s = c.sample
        print('[probe] 末帧 pos=(%.1f, %.1f, %.1f)' % (s.pos.x, s.pos.y, s.pos.z))
    print('[probe] DONE')
    sys.stdout.flush()


if __name__ == '__main__':
    main()
