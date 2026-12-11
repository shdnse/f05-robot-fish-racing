# -*- coding: utf-8 -*-
"""_sel3.py —— 按位置定位"文件名"输入框 + SendInput 真实键盘输入（比 WM_CHAR 可靠）。

用法: python _sel3.py <脚本绝对路径> [shot.png]
"""
import ctypes
import ctypes.wintypes as wt
import os
import sys
import time

import winctl

u = ctypes.windll.user32
DLG = '请选择文件'
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
WM_CLOSE = 0x0010
WM_SETTEXT = 0x000C
VK_RETURN = 13


def wins():
    out = []
    def cb(h, l):
        if not u.IsWindowVisible(h):
            return True
        n = u.GetWindowTextLengthW(h)
        if n:
            b = ctypes.create_unicode_buffer(n + 1)
            u.GetWindowTextW(h, b, n + 1)
            out.append((h, b.value))
        return True
    u.EnumWindows(CB(cb), 0)
    return out


def kids(h):
    out = []
    def cb(c, l):
        cl = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(c, cl, 256)
        r = wt.RECT()
        u.GetWindowRect(c, ctypes.byref(r))
        out.append((c, cl.value, r.left, r.top, r.right, r.bottom))
        return True
    u.EnumChildWindows(h, CB(cb), 0)
    return out


def rect_of(h):
    r = wt.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def close_dialogs():
    for h, t in wins():
        if t.strip() == DLG:
            u.PostMessageW(h, WM_CLOSE, 0, 0)
    time.sleep(1.2)


def click_screen(x, y):
    u.SetCursorPos(int(x), int(y))
    time.sleep(0.2)
    u.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.08)
    u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(0.4)


def main():
    path = sys.argv[1]
    shot = sys.argv[2] if len(sys.argv) > 2 else '_sel3.png'
    print('目标:', path)
    close_dialogs()

    sim = [h for h, t in wins() if t.strip() == 'Fish427']
    if not sim:
        print('!! 无仿真器'); return 1
    l, t, r, b = rect_of(sim[0])
    click_screen(l + 995, t + 745)          # 选择python文件
    time.sleep(3.0)

    dlg = [h for h, t in wins() if t.strip() == DLG]
    if not dlg:
        print('!! 无对话框'); return 1
    dlg.sort(key=lambda h: (rect_of(h)[2] - rect_of(h)[0]) * (rect_of(h)[3] - rect_of(h)[1]))
    big = dlg[-1]
    for h in dlg[:-1]:
        u.PostMessageW(h, WM_CLOSE, 0, 0)
    time.sleep(0.5)

    # 文件名输入框 = 位置最靠下的 Edit（地址栏在顶部）
    edits = [k for k in kids(big) if k[1] == 'Edit' and (k[4] - k[2]) > 200]
    if not edits:
        print('!! 找不到 Edit'); return 1
    edits.sort(key=lambda k: k[3])
    ex = edits[-1]                          # top 最大 = 最靠下
    print('候选 Edit 数=%d  选中 hwnd=%d rect=%s' % (len(edits), ex[0], ex[2:]))
    cx, cy = (ex[2] + ex[4]) // 2, (ex[3] + ex[5]) // 2

    winctl.focus(big)
    time.sleep(0.4)
    click_screen(cx, cy)                    # 点到文件名框里
    time.sleep(0.4)
    # Ctrl+A 清空
    u.keybd_event(0x11, 0, 0, 0); u.keybd_event(0x41, 0, 0, 0)
    u.keybd_event(0x41, 0, 2, 0); u.keybd_event(0x11, 0, 2, 0)
    time.sleep(0.2)
    winctl.send_text(path)
    time.sleep(0.8)

    from PIL import ImageGrab
    ImageGrab.grab(all_screens=True).save(shot)
    print('截图 ->', shot)

    winctl.press_vk(VK_RETURN)
    time.sleep(3.0)

    rest = [h for h, t in wins() if t.strip() == DLG]
    print('提交后对话框数:', len(rest), [rect_of(h) for h in rest])
    return 0


sys.exit(main())
