# -*- coding: utf-8 -*-
"""_probe.py —— 列出可见窗口 + 截图，用于观测仿真器菜单/对话框状态。"""
import ctypes
import ctypes.wintypes as wt
import sys
import time

u = ctypes.windll.user32
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)


def wins():
    out = []
    def cb(h, l):
        if not u.IsWindowVisible(h):
            return True
        n = u.GetWindowTextLengthW(h)
        b = ctypes.create_unicode_buffer(n + 1)
        u.GetWindowTextW(h, b, n + 1)
        c = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(h, c, 256)
        r = wt.RECT()
        u.GetWindowRect(h, ctypes.byref(r))
        out.append((h, b.value, c.value, (r.left, r.top, r.right, r.bottom)))
        return True
    u.EnumWindows(CB(cb), 0)
    return out


def kids(h):
    out = []
    def cb(c, l):
        cl = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(c, cl, 256)
        n = u.GetWindowTextLengthW(c)
        b = ctypes.create_unicode_buffer(n + 1)
        u.GetWindowTextW(c, b, n + 1)
        r = wt.RECT()
        u.GetWindowRect(c, ctypes.byref(r))
        out.append((c, cl.value, b.value, (r.left, r.top, r.right, r.bottom)))
        return True
    u.EnumChildWindows(h, CB(cb), 0)
    return out


def main():
    shot = sys.argv[1] if len(sys.argv) > 1 else '_probe.png'
    ws = wins()
    print('=== 可见窗口 %d 个 ===' % len(ws))
    for h, t, c, r in ws:
        if t.strip() or 'Unreal' in c:
            print('  hwnd=%-10d cls=%-22s rect=%-28s title=%r' % (h, c, r, t))
    sims = [w for w in ws if w[2] == 'UnrealWindow']
    for h, t, c, r in sims:
        print('--- 仿真器子控件 (%d) ---' % h)
        for ch, cl, ct, cr in kids(h):
            if cl in ('Edit', 'Button', 'ComboBoxEx32', 'Static') or ct:
                print('   hwnd=%-10d cls=%-18s rect=%-28s text=%r' % (ch, cl, cr, ct))
    try:
        from PIL import ImageGrab
        ImageGrab.grab(all_screens=True).save(shot)
        print('截图 ->', shot)
    except Exception as e:
        print('截图失败:', e)


main()
