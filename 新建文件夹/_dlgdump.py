# -*- coding: utf-8 -*-
"""_dlgdump.py —— 完整 dump 指定类名窗口的子控件树（含 Text/Class/Rect）。"""
import ctypes
import ctypes.wintypes as wt
import sys

u = ctypes.windll.user32
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
WM_GETTEXT = 0x000D
WM_GETTEXTLENGTH = 0x000E


def text_of(h):
    n = u.SendMessageW(h, WM_GETTEXTLENGTH, 0, 0)
    if n <= 0:
        n = 512
    b = ctypes.create_unicode_buffer(n + 2)
    u.SendMessageW(h, WM_GETTEXT, n + 1, ctypes.byref(b))
    return b.value


def cls_of(h):
    c = ctypes.create_unicode_buffer(256)
    u.GetClassNameW(h, c, 256)
    return c.value


def rect_of(h):
    r = wt.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    return (r.left, r.top, r.right, r.bottom)


def dump(h, depth=0, limit=6):
    out = []
    def cb(c, l):
        cl = cls_of(c)
        out.append((c, cl, text_of(c), rect_of(c), u.IsWindowVisible(c), u.IsWindowEnabled(c)))
        return True
    u.EnumChildWindows(h, CB(cb), 0)
    return out


def main():
    want = sys.argv[1] if len(sys.argv) > 1 else '请选择文件'
    tops = []
    def cb(h, l):
        if u.IsWindowVisible(h):
            t = text_of(h)
            if want.lower() in t.lower():
                tops.append((h, t, cls_of(h), rect_of(h)))
        return True
    u.EnumWindows(CB(cb), 0)
    print('匹配顶层窗口 %d 个' % len(tops))
    for h, t, c, r in tops:
        print('\n=== hwnd=%d cls=%s rect=%s title=%r ===' % (h, c, r, t))
        for ch, cl, ct, cr, vis, en in dump(h):
            if cl in ('Edit', 'Button') or ct.strip():
                print('  hwnd=%-10d cls=%-20s vis=%d en=%d rect=%-26s text=%r'
                      % (ch, cl, vis, en, cr, ct))


main()
