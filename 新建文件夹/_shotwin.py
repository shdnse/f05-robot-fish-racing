# -*- coding: utf-8 -*-
"""_shotwin.py —— 把指定 hwnd 置顶后按其矩形截图。用法: python _shotwin.py <hwnd|title> out.png"""
import ctypes
import ctypes.wintypes as wt
import sys
import time

u = ctypes.windll.user32
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)


def text_of(h):
    n = u.GetWindowTextLengthW(h)
    b = ctypes.create_unicode_buffer(n + 2)
    u.GetWindowTextW(h, b, n + 2)
    return b.value


def main():
    arg = sys.argv[1]
    out = sys.argv[2]
    h = None
    if arg.isdigit():
        h = int(arg)
    else:
        res = []
        def cb(hh, l):
            if u.IsWindowVisible(hh) and arg.lower() in text_of(hh).lower():
                res.append(hh)
            return True
        u.EnumWindows(CB(cb), 0)
        if res:
            h = res[0]
    if not h:
        print('!! 未找到窗口'); return 1
    r = wt.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    print('hwnd=%d rect=(%d,%d,%d,%d) title=%r' % (h, r.left, r.top, r.right, r.bottom, text_of(h)))
    u.ShowWindow(h, 9)
    u.SetForegroundWindow(h)
    u.BringWindowToTop(h)
    time.sleep(0.6)
    from PIL import ImageGrab
    ImageGrab.grab(bbox=(r.left, r.top, r.right, r.bottom)).save(out)
    print('截图 ->', out)
    return 0


sys.exit(main())
