# -*- coding: utf-8 -*-
"""_pick2.py —— 可靠设置仿真器"请选择文件"对话框的文件名并点打开。

关键修正（2026-10-03）：
  实测该对话框是**原生 #32770**，文件名框是 ComboBoxEx32 内的 Edit(723094)。
  `GetWindowTextLengthW` 对 combo 内嵌 Edit 返回 0 ⇒ 旧脚本误判"注入失败"，
  其实 WM_GETTEXT 一直能读回文本、文本也真的进去了。
  失败真正原因：文件名框里是**正斜杠的绝对路径**而当前目录是 Scripts\\project1。

用法: python _pick2.py "C:\\path\\to\\script.py"
"""
import ctypes
import ctypes.wintypes as wt
import sys
import time

u = ctypes.windll.user32
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
WM_GETTEXT = 0x000D
WM_GETTEXTLENGTH = 0x000E
WM_SETTEXT = 0x000C
WM_CLOSE = 0x0010
BM_CLICK = 0x00F5
DLG_TITLE = '请选择文件'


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


def top_windows(title_part):
    out = []
    def cb(h, l):
        if u.IsWindowVisible(h) and title_part.lower() in text_of(h).lower():
            out.append((h, text_of(h), cls_of(h), rect_of(h)))
        return True
    u.EnumWindows(CB(cb), 0)
    return out


def main():
    want = sys.argv[1]
    want = want.replace('/', '\\')          # 一律用反斜杠
    print('目标(反斜杠):', want)

    # 1) 清掉残留的"错误"小对话框（只有按钮、没有文件名 Edit 的 #32770）
    for h, t, c, r in top_windows(DLG_TITLE):
        ks = kids(h)
        has_fileedit = any(cl == 'Edit' and (rr[2] - rr[0]) > 200
                           for ch, cl, ct, rr, v in ks)
        if not has_fileedit:
            clicked = False
            for ch, cl, ct, rr, v in ks:
                if cl == 'Button' and (ct.startswith('确定') or ct.startswith('取消')):
                    u.SendMessageW(ch, BM_CLICK, 0, 0)
                    clicked = True
                    break
            if not clicked:
                u.PostMessageW(h, WM_CLOSE, 0, 0)
            print('  关闭错误框 hwnd=%d' % h)
    time.sleep(0.8)

    dlg = None
    for h, t, c, r in top_windows(DLG_TITLE):
        ks = kids(h)
        if any(cl == 'Edit' and (rr[2] - rr[0]) > 200 for ch, cl, ct, rr, v in ks):
            dlg = h
            break
    if not dlg:
        print('!! 未找到文件对话框'); return 1
    print('文件对话框 hwnd=%d' % dlg)
    ks = kids(dlg)

    # 2) 文件名 Edit = 宽度>200 且 top 最大（最靠下）的那个
    edits = [(ch, rr) for ch, cl, ct, rr, v in ks if cl == 'Edit' and (rr[2] - rr[0]) > 200]
    if not edits:
        print('!! 未找到文件名 Edit'); return 1
    edits.sort(key=lambda k: k[1][1])
    edit = edits[-1][0]
    print('文件名 Edit hwnd=%d' % edit)

    # 3) WM_SETTEXT 写入反斜杠绝对路径
    buf = ctypes.create_unicode_buffer(want)
    u.SendMessageW(edit, WM_SETTEXT, 0, ctypes.byref(buf))
    time.sleep(0.4)
    got = text_of(edit)
    print('回读: %r' % got)
    if got.strip().lower() != want.lower():
        print('!! 回读不一致'); return 2

    # 4) 点「打开」
    ob = None
    for ch, cl, ct, rr, v in ks:
        if cl == 'Button' and ct.startswith('打开'):
            ob = ch
            break
    if not ob:
        print('!! 未找到打开按钮'); return 3
    u.SendMessageW(ob, BM_CLICK, 0, 0)
    print('已点「打开」')
    time.sleep(3.0)

    # 5) 验证
    rest = top_windows(DLG_TITLE)
    print('剩余同名对话框: %d %s' % (len(rest), [(h, r) for h, t, c, r in rest]))
    return 0


sys.exit(main())
