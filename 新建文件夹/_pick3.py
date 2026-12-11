# -*- coding: utf-8 -*-
"""_pick3.py —— 完整流程：打开"选择python文件"对话框 -> 写入脚本路径 -> 点打开 -> 判定结果。

用法: python _pick3.py "C:\\...\\test-codex2.py"
"""
import ctypes
import ctypes.wintypes as wt
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import winctl  # noqa

u = ctypes.windll.user32
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
WM_GETTEXT = 0x000D
WM_GETTEXTLENGTH = 0x000E
WM_SETTEXT = 0x000C
WM_CLOSE = 0x0010
BM_CLICK = 0x00F5
DLG_TITLE = '请选择文件'
BTN_SEL = (995, 745)          # "选择python文件"（客户区口径，winctl 会自动加外框原点）


def text_of(h):
    n = u.SendMessageW(h, WM_GETTEXTLENGTH, 0, 0)
    if n <= 0:
        n = 1024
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


def kids(h):
    out = []
    def cb(c, l):
        out.append((c, cls_of(c), text_of(c), rect_of(c), u.IsWindowVisible(c)))
        return True
    u.EnumChildWindows(h, CB(cb), 0)
    return out


def toplevel(title_part):
    out = []
    def cb(h, l):
        if u.IsWindowVisible(h) and title_part.lower() in text_of(h).lower():
            out.append(h)
        return True
    u.EnumWindows(CB(cb), 0)
    return out


def is_file_dlg(h):
    return any(cl == 'Edit' and (rr[2] - rr[0]) > 150 for ch, cl, ct, rr, v in kids(h))


def close_errors():
    n = 0
    for h in toplevel(DLG_TITLE):
        if not is_file_dlg(h):
            for ch, cl, ct, rr, v in kids(h):
                if cl == 'Button':
                    u.SendMessageW(ch, BM_CLICK, 0, 0)
                    break
            else:
                u.PostMessageW(h, WM_CLOSE, 0, 0)
            n += 1
    if n:
        time.sleep(1.0)
    return n


def main():
    path = sys.argv[1].replace('/', '\\')
    print('目标:', path, '  存在:', os.path.exists(path))
    close_errors()

    # 0) 先回菜单页：若停在"仿真结束"结果页，点右上角"退出仿真"
    if not toplevel(DLG_TITLE):
        winctl.click('Fish427', 1858, 66)
        time.sleep(2.5)

    # 打开对话框
    if not toplevel(DLG_TITLE):
        winctl.click('Fish427', BTN_SEL[0], BTN_SEL[1])
        for _ in range(25):
            time.sleep(0.4)
            if toplevel(DLG_TITLE):
                break
    dlgs = [h for h in toplevel(DLG_TITLE) if is_file_dlg(h)]
    if not dlgs:
        print('!! 文件对话框未出现'); return 1
    dlg = dlgs[0]
    print('文件对话框 hwnd=%d rect=%s' % (dlg, rect_of(dlg)))

    ks = kids(dlg)
    # 打印地址栏文本，了解当前目录
    for ch, cl, ct, rr, v in ks:
        if cl == 'ToolbarWindow32' and '地址' in ct:
            print('  地址栏: %r' % ct)

    edits = [(ch, rr) for ch, cl, ct, rr, v in ks if cl == 'Edit' and (rr[2] - rr[0]) > 150]
    edits.sort(key=lambda k: k[1][1])
    edit = edits[-1][0]
    u.SendMessageW(edit, WM_SETTEXT, 0, ctypes.byref(ctypes.create_unicode_buffer(path)))
    time.sleep(0.4)
    print('回读: %r' % text_of(edit))

    # 点打开
    ob = None
    for ch, cl, ct, rr, v in ks:
        if cl == 'Button' and ct.startswith('打开'):
            ob = ch
            break
    u.SendMessageW(ob, BM_CLICK, 0, 0)
    print('已点「打开」')
    time.sleep(3.5)

    errs = [h for h in toplevel(DLG_TITLE) if not is_file_dlg(h)]
    dlgs2 = [h for h in toplevel(DLG_TITLE) if is_file_dlg(h)]
    print('结果: 文件对话框剩 %d 个, 错误框 %d 个' % (len(dlgs2), len(errs)))
    if errs:
        from PIL import ImageGrab
        r = rect_of(errs[0])
        u.ShowWindow(errs[0], 9); u.SetForegroundWindow(errs[0])
        time.sleep(0.5)
        ImageGrab.grab(bbox=r).save('_err_after.png')
        print('  错误框截图 -> _err_after.png')
    return 0


sys.exit(main())
