"""终末地技能轴悬浮条（Windows）

- 悬浮条：始终置顶、半透明，显示当前技能和后续技能，越往后越透明
  宽高可自由拉伸：高度决定图标和文字大小，宽度决定一次显示几个技能
- 全局键盘监听（只监听按键，不读取游戏内存、不注入游戏）：
    1~4 短按 = 对应角色战技；长按 0.3 秒 = 终结技；E = 连携技
  按对当前该放的技能就前进一步
- 干员库：统一上传各干员的头像与技能图（支持双形态）
- 多个技能轴：可命名、新建、复制、切换，每个轴从干员库选 4 人组队
- 轻击 / 重击步骤：显示“轻击×N”，只作提示，按下后面技能的键时自动跳过
"""
import json
import os
import queue
import shutil
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, simpledialog, ttk

import i18n
import updater
from i18n import T
from version import VERSION

from PIL import Image, ImageDraw, ImageFont, ImageTk

import rotation as rot

BG = (17, 18, 21)            # 悬浮条底色（工业风深灰）
BG_HEX = "#%02x%02x%02x" % BG
ACCENT_RGB = (255, 209, 0)   # 信号黄：强调色
ACCENT = "#%02x%02x%02x" % ACCENT_RGB
LINE = "#30333a"             # 细分割线 / 面板描边
PANEL = "#1c1e23"            # 菜单面板底色
PANEL2 = "#262930"           # 按钮底色
TEXT = "#e8e8e8"
SUBTEXT = "#8d9099"
FORM2_COLOR = (150, 90, 220)  # 形态二角标颜色
TYPE_COLORS = {"battle": (70, 140, 230), "combo": (90, 190, 120), "ultimate": (230, 120, 60),
               "light": (110, 115, 130), "heavy": (200, 70, 70), "jump": (60, 160, 170)}
TB_BG = "#0d0e10"            # 工具栏底色
TB_BTN = "#1d1f24"           # 工具栏按钮底色
TB_FG = "#d8d8d8"
TB_DISABLED = "#4a4d55"
FONT = "Microsoft YaHei"
MIN_W, MIN_H = 160, 110      # 悬浮条最小尺寸
FRAME_MS = 16                # 动画帧间隔：60 帧
GRIP = 16                    # 右下角缩放把手大小

NOTE_COLOR = (245, 197, 66)  # 备注标签颜色
MARK = "#ff7a1a"             # 橙色小菱形提示（游戏里的红点/角标风格）
DIM = "#3a3d44"              # 未完成的进度格


UI_SCALE = 1.0  # 屏幕缩放倍数（Windows 设置里的 125%/150%/200%），启动时测出


def px(n):
    """按屏幕缩放换算像素，让高分屏上的图标和按钮跟文字一起变大。"""
    return int(round(n * UI_SCALE))


def data_dir():
    return os.path.join(rot.app_dir(), "data")


def abs_asset(rel):
    return os.path.join(data_dir(), rel) if rel else ""


def find_font(size):
    for name in ("msyh.ttc", "msyhbd.ttc", "simhei.ttf", "NotoSansCJK-Regular.ttc"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


THUMB_SHORT = {"Basic Attack": "ATK", "Final Strike": "Final", "Dive Attack": "Dive",
               "Battle Skill": "Skill", "Combo Skill": "Combo", "Ultimate": "Ult"}


class ImageCache:
    """加载图片、缩放。

    overlay=True（悬浮栏）：悬浮栏底色在 Windows 上是“透明色”，半透明的边缘像素如果和底色混合，
    会变成一圈黑边。所以这里把边缘按透明度一分为二：够不透明的保留原色，其余直接变成底色（透明），
    再按渐隐程度和底色混合。
    overlay=False（编辑窗口）：保留图片原本的透明通道，按钮/列表底色会透出来，没有黑底。
    """

    ALPHA_CUT = 100  # 透明度低于这个的边缘像素当作透明

    def __init__(self, overlay=False):
        self.overlay = overlay
        self._base = {}
        self._tk = {}

    def base(self, path, size, label, color):
        key = (path, size, label)
        if key in self._base:
            return self._base[key]
        img = None
        if path and os.path.exists(path):
            try:
                img = Image.open(path).convert("RGBA")
                w, h = img.size
                if w != h:  # 非正方形图裁成正方形：竖图取上方（头像的脸），横图取中间
                    side = min(w, h)
                    left = (w - side) // 2
                    img = img.crop((left, 0, left + side, side))
                img = img.resize((size, size), Image.LANCZOS)
            except Exception:
                img = None
        if img is None:  # 没有图片时生成占位图
            img = Image.new("RGBA", (size, size), color + (255,))
            d = ImageDraw.Draw(img)
            label = THUMB_SHORT.get(label, label)  # 英文名太长，占位图里用缩写
            fs = max(10, size // 5)
            while True:  # 字放不下就缩小字号
                font = find_font(fs)
                bbox = d.textbbox((0, 0), label, font=font)
                w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
                if w <= size * 0.9 or fs <= 8:
                    break
                fs -= 1
            d.text(((size - w) / 2, (size - h) / 2 - bbox[1]), label, fill="white", font=font)
        self._base[key] = img
        return img

    def get(self, path, size, label, color, fade=1.0):
        fade = round(fade * 20) / 20
        key = (path, size, label, fade)
        if key not in self._tk:
            img = self.base(path, size, label, color)
            if self.overlay:
                self._tk[key] = ImageTk.PhotoImage(self._flatten(img, fade))
            else:
                self._tk[key] = ImageTk.PhotoImage(img)
        return self._tk[key]

    def get_with_badge(self, path, size, label, color, av_path, av_size, av_label, fade=1.0):
        """技能图 + 左下角干员头像，先合成成一张再处理透明，
        这样头像透明的地方显示的是下面的技能图，而不是被挖成空洞。"""
        fade = round(fade * 20) / 20
        key = ("badge", path, size, label, av_path, av_size, av_label, fade)
        if key not in self._tk:
            img = self.base(path, size, label, color).copy()
            av = self.base(av_path, av_size, av_label, (90, 90, 100))
            img.alpha_composite(av, (0, size - av_size))
            self._tk[key] = ImageTk.PhotoImage(self._flatten(img, fade) if self.overlay else img)
        return self._tk[key]

    def _flatten(self, img, fade):
        alpha = img.getchannel("A")
        solid = alpha.point(lambda a: 255 if a >= self.ALPHA_CUT else 0)
        rgb = img.convert("RGB")
        bg = Image.new("RGB", img.size, BG)
        if fade < 1.0:
            rgb = Image.blend(bg, rgb, fade)
        # 不透明处如果恰好等于底色会被当成透明，挪开一点点
        near = (BG[0] + 1, BG[1] + 1, BG[2] + 1)
        rgb = Image.composite(rgb, bg, solid)
        r, g, b = rgb.split()
        exact = Image.eval(r, lambda v: 255 if v == BG[0] else 0)
        exact = Image.composite(exact, Image.new("L", img.size, 0), Image.eval(g, lambda v: 255 if v == BG[1] else 0))
        exact = Image.composite(exact, Image.new("L", img.size, 0), Image.eval(b, lambda v: 255 if v == BG[2] else 0))
        exact = Image.composite(exact, Image.new("L", img.size, 0), solid)
        rgb.paste(near, mask=exact)
        return rgb

    def is_round(self, path, size, label, color):
        """图片四角透明、中间不透明 = 圆形技能图标（带圆形底的技能图标），悬浮条就画圆形描边和圆形选择框。"""
        key = ("round", path, size)
        if key not in self._base:
            a = self.base(path, size, label, color).getchannel("A")
            k = max(1, size // 12)
            corners = [a.getpixel(p) for p in ((k, k), (size - 1 - k, k), (size - 1 - k, size - 1 - k))]
            from PIL import ImageStat
            mid = ImageStat.Stat(a.crop((size // 4, size // 4, size * 3 // 4, size * 3 // 4))).mean[0]
            self._base[key] = max(corners) < 60 and mid > 110
        return self._base[key]

    def clear(self):
        self._base.clear()
        self._tk.clear()


def blend_hex(rgb, fade):
    return "#%02x%02x%02x" % tuple(int(BG[i] + (rgb[i] - BG[i]) * fade) for i in range(3))


def hex_rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, t):
    """两种颜色（#rrggbb）按 t 混合。"""
    a, b = hex_rgb(a), hex_rgb(b)
    t = max(0.0, min(1.0, t))
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def chamfer(x0, y0, x1, y1, c, corners="tl br"):
    """切角矩形的多边形顶点（工业风面板）。"""
    pts = []
    pts += [x0, y0 + c, x0 + c, y0] if "tl" in corners else [x0, y0]
    pts += [x1 - c, y0, x1, y0 + c] if "tr" in corners else [x1, y0]
    pts += [x1, y1 - c, x1 - c, y1] if "br" in corners else [x1, y1]
    pts += [x0 + c, y1, x0, y1 - c] if "bl" in corners else [x0, y1]
    return pts


def apply_theme(root):
    """菜单、对话框统一成深色工业风：深灰面板、细描边、信号黄强调色。"""
    st = ttk.Style(root)
    try:
        st.theme_use("clam")
    except tk.TclError:
        pass
    f = (FONT, -px(13))
    st.configure(".", background=PANEL, foreground=TEXT, fieldbackground="#121317", bordercolor=LINE,
                 darkcolor=PANEL, lightcolor=PANEL, troughcolor="#121317", focuscolor=ACCENT,
                 selectbackground=ACCENT, selectforeground="#111111", insertcolor=TEXT, font=f)
    st.configure("TFrame", background=PANEL)
    st.configure("TLabel", background=PANEL, foreground=TEXT)
    st.configure("TLabelframe", background=PANEL, bordercolor="#2c2f36", relief="solid", borderwidth=1)
    st.configure("TLabelframe.Label", background=PANEL, foreground=ACCENT, font=(FONT, -px(13), "bold"))
    st.configure("TButton", background=PANEL2, foreground=TEXT, bordercolor=LINE, relief="flat",
                 padding=(px(10), px(4)), lightcolor=PANEL2, darkcolor=PANEL2)
    st.map("TButton",
           background=[("disabled", PANEL), ("pressed", "#e0b800"), ("active", ACCENT)],
           foreground=[("disabled", "#5a5d65"), ("pressed", "#111111"), ("active", "#111111")],
           bordercolor=[("active", ACCENT)], lightcolor=[("active", ACCENT)], darkcolor=[("active", ACCENT)])
    st.configure("Accent.TButton", background=ACCENT, foreground="#111111", lightcolor=ACCENT, darkcolor=ACCENT,
                 font=(FONT, -px(13), "bold"))
    st.map("Accent.TButton", background=[("pressed", "#c9a400"), ("active", "#ffe04d")],
           foreground=[("active", "#111111")])
    st.configure("TNotebook", background=PANEL, bordercolor=LINE, tabmargins=(0, 0, 0, 0))
    st.layout("Game.TNotebook.Tab", [])  # 原生页签隐藏，用 GameTabs 画
    st.configure("Game.TNotebook", background=PANEL, borderwidth=0, bordercolor=PANEL, lightcolor=PANEL,
                 darkcolor=PANEL)
    st.configure("Treeview.Heading", background="#14161a", foreground=ACCENT, bordercolor=LINE, relief="flat",
                 font=(FONT, -px(12), "bold"), lightcolor="#14161a", darkcolor="#14161a")
    st.map("Treeview.Heading", background=[("active", PANEL2)])
    st.configure("Value.TLabel", foreground=ACCENT, font=(FONT, -px(13), "bold"))
    st.configure("Key.TButton", background="#121317", foreground="#ffffff", font=(FONT, -px(13), "bold"),
                 bordercolor="#3a3d44", lightcolor="#121317", darkcolor="#121317", padding=(px(10), px(5)))
    st.map("Key.TButton", background=[("active", ACCENT)], foreground=[("active", "#111111")],
           bordercolor=[("active", ACCENT)])
    st.configure("TNotebook.Tab", background="#14161a", foreground=SUBTEXT, bordercolor=LINE,
                 padding=(px(18), px(6)), lightcolor="#14161a", font=(FONT, -px(14), "bold"))
    st.map("TNotebook.Tab", background=[("selected", ACCENT), ("active", PANEL2)],
           foreground=[("selected", "#111111"), ("active", TEXT)], lightcolor=[("selected", ACCENT)],
           bordercolor=[("selected", ACCENT)])
    for w in ("TEntry", "TCombobox", "TSpinbox"):
        st.configure(w, fieldbackground="#121317", foreground=TEXT, bordercolor=LINE, arrowcolor=ACCENT,
                     background=PANEL2, lightcolor="#121317", darkcolor="#121317")
        st.map(w, bordercolor=[("focus", ACCENT)], fieldbackground=[("readonly", "#121317")],
               foreground=[("readonly", TEXT)])
    st.configure("Treeview", background="#121317", fieldbackground="#121317", foreground=TEXT, bordercolor=LINE)
    st.map("Treeview", background=[("selected", ACCENT)], foreground=[("selected", "#111111")])
    st.configure("TCheckbutton", background=PANEL, foreground=TEXT, indicatorbackground="#121317",
                 indicatorforeground=ACCENT)
    st.map("TCheckbutton", background=[("active", PANEL)])
    st.configure("Horizontal.TScale", background=ACCENT, troughcolor="#121317", bordercolor=LINE,
                 lightcolor="#ffe04d", darkcolor="#c9a400")
    st.configure("TSeparator", background=LINE, lightcolor=LINE, darkcolor=LINE)
    st.configure("Vertical.TScrollbar", background=PANEL2, troughcolor="#121317", arrowcolor=ACCENT, bordercolor=LINE)
    st.configure("Horizontal.TScrollbar", background=PANEL2, troughcolor="#121317", arrowcolor=ACCENT, bordercolor=LINE)
    # 传统 tk 控件（头像/技能按钮、右键菜单、下拉列表）
    root.option_add("*Button.background", PANEL2)
    root.option_add("*Button.foreground", TEXT)
    root.option_add("*Button.activeBackground", ACCENT)
    root.option_add("*Button.activeForeground", "#111111")
    root.option_add("*Button.relief", "flat")
    root.option_add("*Button.borderWidth", 0)
    root.option_add("*Button.highlightThickness", 1)
    root.option_add("*Button.highlightBackground", LINE)
    root.option_add("*Button.cursor", "hand2")
    root.option_add("*Menu.background", PANEL)
    root.option_add("*Menu.foreground", TEXT)
    root.option_add("*Menu.activeBackground", ACCENT)
    root.option_add("*Menu.activeForeground", "#111111")
    root.option_add("*Menu.selectColor", ACCENT)
    root.option_add("*Menu.relief", "flat")
    root.option_add("*Menu.borderWidth", 1)
    root.option_add("*Menu.activeBorderWidth", 0)
    root.option_add("*Toplevel.background", PANEL)
    root.option_add("*TCombobox*Listbox.background", "#121317")
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
    root.option_add("*TCombobox*Listbox.selectForeground", "#111111")


_HOVER = {}


def _hover_step(btn):
    st = _HOVER.get(str(btn))
    if st is None:
        return
    d = st["target"] - st["t"]
    st["t"] += max(-0.2, min(0.2, d))
    try:
        if str(btn.cget("relief")) != "sunken":
            t = ease(st["t"])
            btn.config(bg=mix(PANEL2, "#3a3420", t), highlightbackground=mix(LINE, ACCENT, t))
    except tk.TclError:
        _HOVER.pop(str(btn), None)
        return
    if abs(st["target"] - st["t"]) > 0.01:
        st["job"] = btn.after(FRAME_MS, lambda: _hover_step(btn))
    else:
        st["job"] = None


def _hover_go(e, target):
    st = _HOVER.setdefault(str(e.widget), {"t": 0.0, "target": 0.0, "job": None})
    st["target"] = target
    if st["job"] is None:
        _hover_step(e.widget)


def install_hover_anim(root):
    """所有 tk.Button（头像、技能按钮）悬停时底色和描边渐变成黄色。"""
    root.bind_class("Button", "<Enter>", lambda e: _hover_go(e, 1.0), add="+")
    root.bind_class("Button", "<Leave>", lambda e: _hover_go(e, 0.0), add="+")


def fade_in(win, ms=160):
    """窗口打开时淡入 + 轻微上移。"""
    try:
        win.attributes("-alpha", 0.0)
    except tk.TclError:
        return
    t0 = time.monotonic()

    def step():
        try:
            p = ease((time.monotonic() - t0) * 1000 / ms)
            win.attributes("-alpha", p)
            if p < 1:
                win.after(FRAME_MS, step)
        except tk.TclError:
            pass
    win.after(FRAME_MS, step)


class GameHeader(tk.Canvas):
    """窗口顶部的标题栏（游戏菜单风格）：黄色「//」+ 标题 + 小号英文副标题，右侧黄色斜切块，
    底部一条刻度线。打开时斜块滑入、底线从左向右展开。"""

    def __init__(self, parent, title, sub=""):
        h = px(46)
        super().__init__(parent, height=h, bg=PANEL, highlightthickness=0)
        self.title, self.sub, self.h = title, sub, h
        self.t0 = time.monotonic()
        self.bind("<Configure>", lambda e: self.draw())
        self.after(FRAME_MS, self._anim)

    def _anim(self):
        try:
            self.draw()
            if time.monotonic() - self.t0 < 0.5:
                self.after(FRAME_MS, self._anim)
        except tk.TclError:
            pass

    def draw(self):
        c, h = self, self.h
        W = max(c.winfo_width(), 200)
        p = ease((time.monotonic() - self.t0) / 0.45)
        c.delete("all")
        big = (FONT, -px(18), "bold")
        c.create_text(px(8), h * 0.45, anchor="w", text="//", fill=ACCENT, font=big)
        c.create_text(px(34), h * 0.45, anchor="w", text=self.title, fill="#ffffff", font=big)
        if self.sub and i18n.LANG == "zh":  # 英文界面里标题本身就是英文，不再重复副标题
            tw = tkfont.Font(font=big).measure(self.title)
            c.create_text(px(34) + tw + px(14), h * 0.45 + px(4), anchor="w", text=self.sub, fill="#5a5d65",
                          font=("Consolas", -px(10)))
        k = h * 0.55  # 右侧斜切黄块，从右边滑进来
        off = (1 - p) * k * 4
        x1 = W + off
        c.create_polygon(x1 - k * 3.2, 0, x1, 0, x1, k * 0.8, x1 - k * 2.4, k * 0.8, fill="#3a3210", outline="")
        c.create_polygon(x1 - k * 1.6, 0, x1, 0, x1, k * 0.38, x1 - k * 1.22, k * 0.38, fill=ACCENT, outline="")
        for i in range(4):  # 斜块旁边一排小刻度
            x = x1 - k * 3.6 - i * px(7)
            c.create_line(x, k * 0.2, x - px(3), k * 0.6, fill="#4a4d55", width=2)
        y = h - 2  # 底线 + 刻度，从左向右展开
        c.create_line(0, y, W * p, y, fill=LINE, width=1)
        c.create_line(0, y, min(W * p, px(60)), y, fill=ACCENT, width=2)
        for x in range(px(80), int(W * p), px(24)):
            c.create_line(x, y - px(4), x, y, fill="#3a3d44")
        d = px(4)
        c.create_polygon(W * p - d, y, W * p, y - d, W * p + d, y, W * p, y + d, fill=MARK, outline="")


class GameTabs(tk.Canvas):
    """页签栏（游戏菜单风格）：文字页签用细竖线隔开，选中的页签是黄色斜切底，切换时黄块滑过去；悬停有黄色下划线。
    下面配一个隐藏了原生页签的 ttk.Notebook。"""

    def __init__(self, parent, nb, labels):
        h = px(38)
        super().__init__(parent, height=h, bg=PANEL, highlightthickness=0)
        self.nb, self.labels, self.h = nb, labels, h
        self.font = tkfont.Font(family=FONT, size=-px(15), weight="bold")
        self.cur = None   # 黄块当前位置 (x0, x1)
        self.hover = None
        self.hover_t = [0.0] * len(labels)
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Motion>", self._motion)
        self.bind("<Leave>", lambda e: self._set_hover(None))
        self.bind("<Button-1>", self._click)
        nb.bind("<<NotebookTabChanged>>", lambda e: self._go(), add="+")
        self._job = None
        self.config(cursor="hand2")

    def _slots(self):
        pad = px(14)
        x = px(10)
        out = []
        for t in self.labels:
            w = self.font.measure(t) + pad * 2 + px(16)
            out.append((x, x + w))
            x += w + px(6)
        return out

    def _set_hover(self, i):
        self.hover = i
        self._go()

    def _motion(self, e):
        i = next((k for k, (a, b) in enumerate(self._slots()) if a <= e.x <= b), None)
        if i != self.hover:
            self._set_hover(i)

    def _click(self, e):
        i = next((k for k, (a, b) in enumerate(self._slots()) if a <= e.x <= b), None)
        if i is not None:
            self.nb.select(i)

    def _go(self):
        if self._job is None:
            self._step()

    def _step(self):
        self._job = None
        try:
            sel = self.nb.index(self.nb.select())
        except tk.TclError:
            return
        a, b = self._slots()[sel]
        moving = False
        if self.cur is None:
            self.cur = (a, b)
        else:
            x0, x1 = self.cur
            nx0, nx1 = x0 + (a - x0) * 0.3, x1 + (b - x1) * 0.3
            if abs(nx0 - a) < 0.5 and abs(nx1 - b) < 0.5:
                nx0, nx1 = a, b
            else:
                moving = True
            self.cur = (nx0, nx1)
        for i in range(len(self.labels)):
            target = 1.0 if i == self.hover and i != sel else 0.0
            v = self.hover_t[i]
            if abs(v - target) > 0.01:
                self.hover_t[i] = v + max(-0.2, min(0.2, target - v))
                moving = True
            else:
                self.hover_t[i] = target
        self.draw()
        if moving:
            self._job = self.after(FRAME_MS, self._step)

    def draw(self):
        c, h = self, self.h
        c.delete("all")
        W = max(c.winfo_width(), 100)
        try:
            sel = self.nb.index(self.nb.select())
        except tk.TclError:
            sel = 0
        y0, y1 = px(4), h - px(6)
        sk = (y1 - y0) * 0.35
        c.create_line(0, h - 1, W, h - 1, fill=LINE)
        if self.cur:
            x0, x1 = self.cur
            c.create_polygon(x0 + sk, y0, x1 + sk, y0, x1, y1, x0, y1, fill=ACCENT, outline="")
            c.create_line(x0, h - 1, x1 + sk, h - 1, fill=ACCENT, width=2)
        for i, ((a, b), t) in enumerate(zip(self._slots(), self.labels)):
            inside = self.cur and self.cur[0] - 2 <= a and b <= self.cur[1] + 2
            fg = "#111111" if inside else mix(SUBTEXT, "#ffffff", ease(self.hover_t[i]))
            c.create_text((a + b) / 2 + sk / 2, (y0 + y1) / 2, text=t, fill=fg, font=self.font)
            hv = ease(self.hover_t[i])
            if hv > 0.01:
                c.create_line(a + sk, y1 + px(2), a + sk + (b - a) * hv, y1 + px(2), fill=ACCENT, width=2)
            if i < len(self.labels) - 1:
                c.create_line(b + px(3) + sk / 2, y0 + px(6), b + px(3) + sk / 2, y1 - px(6), fill="#3a3d44")
        # 右边小号状态字
        c.create_text(W - px(8), (y0 + y1) / 2, anchor="e", text=f"{sel + 1:02d}/{len(self.labels):02d}",
                      fill="#5a5d65", font=("Consolas", -px(11), "bold"))


class GameSlider(tk.Canvas):
    """滑条（游戏风格）：细轨道 + 分段刻度，已选部分黄色，菱形把手；拖动/点击都能调，悬停时把手放大。"""

    def __init__(self, parent, from_, to, variable, length, command=None):
        h = px(26)
        super().__init__(parent, width=length, height=h, bg=PANEL, highlightthickness=0, cursor="hand2")
        self.lo, self.hi, self.var, self.cmd, self.h = from_, to, variable, command, h
        self.hv = 0.0
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Button-1>", self._set)
        self.bind("<B1-Motion>", self._set)
        self.bind("<Enter>", lambda e: self._hover(1.0))
        self.bind("<Leave>", lambda e: self._hover(0.0))
        self._target = 0.0

    def _hover(self, t):
        self._target = t
        self._anim()

    def _anim(self):
        d = self._target - self.hv
        self.hv += max(-0.2, min(0.2, d))
        self.draw()
        if abs(self._target - self.hv) > 0.01:
            self.after(FRAME_MS, self._anim)

    def _set(self, e):
        m = px(10)
        W = self.winfo_width()
        t = max(0.0, min(1.0, (e.x - m) / max(1, W - 2 * m)))
        self.var.set(self.lo + (self.hi - self.lo) * t)
        self.draw()
        if self.cmd:
            self.cmd()

    def draw(self):
        c, h = self, self.h
        c.delete("all")
        W = max(c.winfo_width(), 50)
        m = px(10)
        t = (float(self.var.get()) - self.lo) / max(1e-6, self.hi - self.lo)
        t = max(0.0, min(1.0, t))
        y = h / 2
        x = m + (W - 2 * m) * t
        c.create_rectangle(m, y - px(2), W - m, y + px(2), fill="#2a2d33", outline="")
        c.create_rectangle(m, y - px(2), x, y + px(2), fill=ACCENT, outline="")
        for i in range(11):
            tx = m + (W - 2 * m) * i / 10
            c.create_line(tx, y + px(5), tx, y + px(8 if i % 5 == 0 else 6), fill=ACCENT if tx <= x else "#4a4d55")
        d = px(7) + px(2) * ease(self.hv)
        c.create_polygon(x - d, y, x, y - d, x + d, y, x, y + d, fill="#ffffff", outline=ACCENT, width=2)


def game_footer(parent):
    """窗口底部的装饰条：细线 + 刻度 + 小菱形（和游戏菜单底部的分隔线类似）。"""
    c = tk.Canvas(parent, height=px(10), bg=PANEL, highlightthickness=0)

    def draw(e=None):
        c.delete("all")
        W = c.winfo_width()
        y = px(5)
        c.create_line(0, y, W, y, fill=LINE)
        c.create_line(W - px(50), y, W, y, fill=ACCENT, width=2)
        for x in range(px(6), W - px(60), px(12)):
            c.create_line(x, y - (px(3) if (x // px(12)) % 4 == 0 else px(1)), x, y, fill="#3a3d44")
    c.bind("<Configure>", draw)
    return c


def game_section(parent, title):
    """区块小标题：黄色小斜块 + 文字 + 右边一条细线（代替默认的标签框标题）。"""
    f = tk.Canvas(parent, height=px(22), bg=PANEL, highlightthickness=0)

    def draw(e=None):
        f.delete("all")
        W = f.winfo_width()
        h = px(22)
        f.create_polygon(px(2) + px(4), px(5), px(2) + px(10), px(5), px(2) + px(6), h - px(5), px(2), h - px(5),
                         fill=ACCENT, outline="")
        ft = (FONT, -px(13), "bold")
        f.create_text(px(18), h / 2, anchor="w", text=title, fill=TEXT, font=ft)
        tw = tkfont.Font(font=ft).measure(title)
        f.create_line(px(26) + tw, h / 2, W - px(4), h / 2, fill=LINE)
        f.create_rectangle(W - px(8), h / 2 - px(2), W - px(4), h / 2 + px(2), fill="#5a5d65", outline="")
    f.bind("<Configure>", draw)
    return f


class Overlay:
    def __init__(self):
        self.cfg = rot.load_config()
        rot.save_config(self.cfg)  # 旧版配置自动转换成新格式
        self.root = tk.Tk()
        self.root.title(T("终末地技能轴"))
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=BG_HEX)
        global UI_SCALE
        try:
            UI_SCALE = max(1.0, self.root.winfo_fpixels("1i") / 96.0)
        except tk.TclError:
            UI_SCALE = 1.0
        apply_theme(self.root)
        self.set_app_icon()
        install_hover_anim(self.root)
        self.hover_t = {}       # 工具栏按钮悬停动画进度 0~1
        self.press = None       # (按钮, 时间)：点击闪光
        self.snap = 0.0         # 推进时当前技能框“咬合”动画的开始时间
        self.t0 = time.monotonic()
        self._pulse_n = 0
        self.alt_down = False
        self.fx = []            # 按对键 / 终结技特效
        self.miss = None        # (时间, 动作)：按错键
        self.cur_xy = None
        self.lane_y = [0, 0]
        self.images = ImageCache(overlay=True)
        self.fonts = {}
        self.events = queue.Queue()
        self.paused = True  # 启动后先等「开始技能轴」键
        self.admin = sys.platform == "win32" and is_admin()
        self.editor = None
        self.anim = None  # 推进动画：(开始时间, 起始步)
        self._resizing = False
        self._dragging = False
        self.buttons = []  # 工具栏按钮：(x0, y0, x1, y1, 动作名)
        self.locked = bool(self.cfg["settings"].get("locked", False))
        self.capture = None  # 按键绑定时接收下一次按键的回调
        self.last_key = None  # 最近收到的技能键（显示在状态栏，确认按键能被收到）
        self.keybind_win = None

        # 背景单独一层窗口放在悬浮条正下方：背景和图标/文字可以分别调透明度
        self.bgwin = tk.Toplevel(self.root)
        self.bgwin.overrideredirect(True)
        self.bgwin.attributes("-topmost", True)
        self.bgwin.configure(bg=BG_HEX)
        self.bgcanvas = tk.Canvas(self.bgwin, bg=BG_HEX, highlightthickness=0)
        self.bgcanvas.pack(fill="both", expand=True)
        self._bg_size = None
        self.bg_shown = True
        self.canvas = tk.Canvas(self.root, bg=BG_HEX, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        for w in (self.canvas, self.bgwin):
            w.bind("<ButtonPress-1>", self._drag_start)
            w.bind("<B1-Motion>", self._drag_move)
            w.bind("<ButtonRelease-1>", self._drag_end)
            w.bind("<Button-3>", self._show_menu)
            w.bind("<Control-MouseWheel>", self._wheel_zoom)
            w.bind("<Motion>", self._hover)
        self.canvas.bind("<Leave>", lambda e: self._set_hover(None))
        self.bgwin.bind("<ButtonRelease-1>", lambda e: self.root.lift(), add="+")
        self.root.bind("<Configure>", lambda e: self.sync_bg())
        self.hover = None

        self.menu = tk.Menu(self.root, tearoff=0)
        self.axis_menu = tk.Menu(self.menu, tearoff=0)
        self.axis_var = tk.IntVar()
        self.menu.add_cascade(label=T("切换技能轴"), menu=self.axis_menu)
        self.menu.add_command(label=T("编辑技能轴 / 干员库…"), command=self.open_editor)
        self.menu.add_command(label=T("按键绑定…"), command=self.open_keybinds)
        self.menu.add_command(label=T("外观（透明度）…"), command=self.open_appearance)
        self.menu.add_command(label=T("自动拉伸并居中"), command=self.fit_screen)
        self.menu.add_command(label=T("新手教程…"), command=self.open_tutorial)
        self.lang_menu = tk.Menu(self.menu, tearoff=0)
        self.lang_var = tk.StringVar(value=i18n.LANG)
        for code, name in LANGUAGES:
            self.lang_menu.add_radiobutton(label=name, value=code, variable=self.lang_var,
                                           command=lambda c=code: self.switch_language(c))
        self.menu.add_cascade(label="语言 / Language", menu=self.lang_menu)
        self.menu.add_command(label=T("检查更新…（当前 v{0}）", VERSION), command=lambda: self.check_updates(manual=True))
        self.menu.add_separator()
        self.ctl_index = self.menu.index("end") + 1
        self.menu.add_command(label=T("开始技能轴"), command=self.start)
        self.menu.add_command(label=T("重新开始"), command=self.restart)
        self.menu.add_command(label=T("暂停/继续"), command=self.toggle_pause)
        self.menu.add_command(label=T("后退一步"), command=self.back)
        self.menu.add_separator()
        if sys.platform == "win32" and not is_admin():
            self.menu.add_command(label=T("以管理员身份重启"), command=self.restart_admin)
        self.menu.add_command(label=T("退出"), command=self.quit)

        self.apply_config()
        self.root.after(200, self.no_activate)
        self.start_keyboard()
        self.redraw()
        self.root.after(FRAME_MS, self.tick)
        self.tutorial = None
        self.update_win = None
        updater.cleanup_old()
        if self.cfg["settings"].get("auto_update", True):
            self.root.after(2500, lambda: self.check_updates(manual=False))
        if not self.cfg["settings"].get("tutorial_done"):
            self.root.after(500, self.open_tutorial)  # 第一次打开：自动开始新手教程
        elif not self.rotation.steps:
            self.root.after(300, self.open_editor)

    def set_app_icon(self):
        """软件图标：编辑、按键等窗口的标题栏和任务栏都用它。"""
        here = os.path.dirname(os.path.abspath(__file__))
        try:
            if sys.platform == "win32" and os.path.exists(os.path.join(here, "app.ico")):
                self.root.iconbitmap(default=os.path.join(here, "app.ico"))
            elif os.path.exists(os.path.join(here, "app_icon.png")):
                self._icon = ImageTk.PhotoImage(Image.open(os.path.join(here, "app_icon.png")))
                self.root.iconphoto(True, self._icon)
        except Exception:
            pass

    # ---------- 配置 ----------
    @property
    def current_axis(self):
        return self.cfg["rotations"][self.cfg["current"]]

    def apply_config(self):
        s = self.cfg["settings"]
        self.rotation = rot.Rotation(self.current_axis["steps"], loop=s["loop"])
        self.interp = rot.KeyInterpreter(s["hold_seconds"])
        self.set_geometry(int(s["width"]), int(s["height"]), move=(int(s["x"]), int(s["y"])))
        self.apply_appearance()
        self.set_keybinds(s["keybinds"])
        self.build_axis_menu()

    def set_keybinds(self, kb):
        self.kb = kb
        self.scanmap = rot.scan_map(kb)  # 扫描码 -> 技能键
        self.controls = rot.control_map(kb)  # 扫描码 -> 开始/重新开始/暂停/后退
        for i, k in enumerate(rot.CONTROL_KEYS):
            name = kb.get(k, {}).get("name", "")
            self.menu.entryconfig(self.ctl_index + i,
                                  label=rot.CONTROL_NAMES[k] + (f"  ({name})" if name else ""))

    def key_name(self, k):
        return rot.key_label(self.kb.get(k, {}).get("name", ""))

    def apply_appearance(self):
        s = self.cfg["settings"]
        self.root.attributes("-alpha", max(0.1, min(1.0, float(s["opacity"]))))
        if sys.platform == "win32":
            try:  # 底色像素在上层透明，背景由下面那层窗口单独负责
                self.root.attributes("-transparentcolor", BG_HEX)
            except tk.TclError:
                pass
        bg = max(0.0, min(1.0, float(s.get("bg_opacity", 0.75))))
        if bg <= 0.01:
            if self.bg_shown:
                self.bgwin.withdraw()
                self.bg_shown = False
        else:
            self.bgwin.attributes("-alpha", bg)
            if not self.bg_shown:
                self.bgwin.deiconify()
                self.bg_shown = True
                self.root.after(50, self.no_activate)
            self.sync_bg(force=True)

    def sync_bg(self, force=False):
        """让背景窗口和悬浮条位置大小一致，并保持在悬浮条下面。"""
        if not self.bg_shown or not hasattr(self, "win_w"):
            return
        geo = f"{self.win_w}x{self.win_h}+{self.root.winfo_x()}+{self.root.winfo_y()}"
        if force or self.bgwin.geometry() != geo:
            self.bgwin.geometry(geo)
            self.root.lift()
        self.draw_bg()

    def draw_bg(self):
        """背景层：深灰底 + 细网格点 + 左侧斜纹黄条 + 右上角斜切黄块（参考游戏菜单的工业面板）。"""
        size = (self.win_w, self.win_h, self.locked, getattr(self, "tb_h", 0))
        if size == self._bg_size:
            return
        self._bg_size = size
        c = self.bgcanvas
        c.delete("all")
        W, H, tb = self.win_w, self.win_h, 0 if self.locked else self.tb_h
        step = max(18, self.size // 3 if hasattr(self, "size") else 24)
        for y in range(tb + step, H, step):  # 网格点
            for x in range(step, W, step):
                c.create_rectangle(x, y, x + 1, y + 1, fill="#2a2d33", outline="")
        c.create_line(0, tb, W, tb, fill="#2a2d33")
        c.create_line(0, H - 1, W, H - 1, fill="#2a2d33")
        k = max(14, (H - tb) // 6)  # 右上角黄色斜切块
        c.create_polygon(W - k * 3, tb, W, tb, W, tb + k, W - k * 2, tb + k, fill="#3a3210", outline="")
        c.create_polygon(W - k * 1.4, tb, W, tb, W, tb + k * 0.45, W - k * 0.95, tb + k * 0.45, fill=ACCENT,
                         outline="")
        sw = max(3, k // 4)  # 左侧斜纹条
        for y in range(tb + 2, H, sw * 2):
            c.create_polygon(0, y + sw, sw, y, sw, y + sw * 0.8, 0, y + sw * 1.8, fill="#4a4010", outline="")

    def no_activate(self):
        """Windows：点悬浮条时不抢游戏窗口的焦点（游戏不会因此收不到按键）。"""
        if sys.platform != "win32":
            return
        try:
            import ctypes
            user32 = ctypes.windll.user32
            GWL_EXSTYLE, WS_EX_NOACTIVATE, WS_EX_TOOLWINDOW = -20, 0x08000000, 0x00000080
            for w in (self.root, self.bgwin):
                hwnd = user32.GetParent(w.winfo_id()) or w.winfo_id()
                style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW)
        except Exception:
            pass

    def build_axis_menu(self):
        self.axis_menu.delete(0, "end")
        self.axis_var.set(self.cfg["current"])
        for i, r in enumerate(self.cfg["rotations"]):
            self.axis_menu.add_radiobutton(label=r["name"], value=i, variable=self.axis_var,
                                           command=lambda i=i: self.switch_axis(i))

    def switch_axis(self, i):
        self.cfg["current"] = i
        rot.save_config(self.cfg)
        self.rotation = rot.Rotation(self.current_axis["steps"], loop=self.cfg["settings"]["loop"])
        self.interp.clear()
        self.anim = None
        self.axis_var.set(i)
        self.set_geometry(self.win_w, self.win_h)
        self.redraw()

    def set_geometry(self, w, h, move=None):
        """按宽高排版：两行（上行战技/终结技/攻击提示，下行连携技），高度决定图标和字号，宽度决定能放几列。"""
        self.win_w, self.win_h = w, h = max(px(MIN_W), int(w)), max(px(MIN_H), int(h))
        self.fs_tb = max(px(11), min(px(18), h * 7 // 100))
        self.tb_h = int(self.fs_tb * 1.9)  # 顶部工具栏高度
        body = h - self.tb_h
        self.fs_status = max(px(10), min(px(26), body * 7 // 100))
        self.fs_key = max(px(9), min(px(30), body * 7 // 100))
        self.header = int(self.fs_status * 1.7)
        self.label_h = int(self.fs_key * 1.6)
        steps = self.current_axis["steps"]
        # 技能轴里有备注时，在按键提示下面再留一行显示备注
        self.fs_note = max(px(12), self.fs_key * 115 // 100)
        self.note_h = 0  # 备注标签压在图标上，不额外占高度
        # 有分组时，在上行上方留一行显示分组标签
        self.group_h = int(self.fs_note * 1.9) if any(st.get("gid") for st in steps) else 0
        self.lane_gap = max(4, body // 40)
        s = (body - self.header - self.group_h - 2 * (self.label_h + self.note_h) - self.lane_gap - 6) // 2
        self.size = max(16, s)
        self.pad = max(8, min(self.size // 4, 24))
        self.gap = max(6, self.size * 16 // 100)
        self.lane_y = [self.tb_h + self.header + self.group_h]
        self.lane_y.append(self.lane_y[0] + self.size + self.label_h + self.note_h + self.lane_gap)
        self.top = self.lane_y[0]
        self.count = max(1, (w - 2 * self.pad + self.gap) // (self.size + self.gap))
        pos = f"+{move[0]}+{move[1]}" if move else ""
        self.root.geometry(f"{w}x{h}{pos}")
        if move:
            self.root.update_idletasks()
        self.sync_bg()

    def font(self, px, bold=False):
        """按像素指定的字体（负数字号 = 像素），避免高 DPI 下文字被截断。"""
        key = (px, bold)
        if key not in self.fonts:
            self.fonts[key] = tkfont.Font(family=FONT, size=-px, weight="bold" if bold else "normal")
        return self.fonts[key]

    def fit_font(self, text, px, max_w, bold=False):
        """字号过大放不下时自动缩小。"""
        low = int(8 * UI_SCALE)
        while px > low and self.font(px, bold).measure(text) > max_w:
            px -= 1
        return self.font(px, bold)

    # ---------- 键盘 ----------
    def start_keyboard(self):
        try:
            import keyboard
        except ImportError:
            messagebox.showerror(T("缺少依赖"), T("请先运行：pip install keyboard"))
            return

        def on_event(e):
            self.events.put((e.event_type, e.scan_code, (e.name or "").lower(), time.monotonic()))

        keyboard.hook(on_event)

        try:  # 鼠标侧键 / 中键也可以绑定
            import mouse_hook
            mouse_hook.start(lambda et, sc, name: self.events.put((et, sc, name, time.monotonic())))
        except Exception:
            pass

    def tick(self):
        changed = False
        now = time.monotonic()
        while True:
            try:
                etype, scan, raw, t = self.events.get_nowait()
            except queue.Empty:
                break
            if self.capture is not None:  # 按键绑定窗口正在等待按键
                if etype == "down":
                    self.capture(scan, raw)
                continue
            name = self.scanmap.get(scan, "")  # 只认绑定的技能键
            if not name and scan in self.controls:
                if etype == "down" and self.editor is None:
                    {"start": self.start, "restart": self.restart, "pause": self.toggle_pause,
                     "back": self.back}[self.controls[scan]]()
                continue
            if "alt" in raw and not name:  # 记录 Alt 是否按着（Alt+数字键 = 终结技）
                self.alt_down = etype == "down"
                continue
            if self.paused or self.editor is not None:
                continue
            if name and etype == "down":
                self.last_key = (raw.upper() if len(raw) <= 3 else raw, time.monotonic())
                self.root.after(1600, self.redraw)
                changed = True
            act = self.interp.on_down(name, t, self.alt_down) if etype == "down" else self.interp.on_up(name, t)
            if act:
                changed |= self._apply(act)
        if not self.paused and self.editor is None:
            for act in self.interp.poll(now):
                changed |= self._apply(act)
        anim_ui = (self._step_hover() or (self.press and now - self.press[1] < 0.3) or now - self.snap < 0.3
                   or self.fx or (self.miss and now - self.miss[0] < 0.5) or self.hold_progress() is not None)
        if self.anim or changed or anim_ui:
            self.redraw()
        else:
            self.draw_frame()  # 空闲时只重画当前技能框的呼吸光
        # 按 60 帧排下一帧：扣掉这一帧自己花掉的时间
        spent = (time.monotonic() - now) * 1000
        self.root.after(max(1, int(FRAME_MS - spent)), self.tick)

    def _step_hover(self):
        moving = False
        for b in set(self.hover_t) | ({self.hover} if self.hover else set()):
            target = 1.0 if b == self.hover else 0.0
            v = self.hover_t.get(b, 0.0)
            if abs(v - target) > 0.01:
                self.hover_t[b] = v + max(-0.18, min(0.18, target - v))
                moving = True
            else:
                self.hover_t[b] = target
        return moving

    def _apply(self, act):
        before = self.rotation.index
        pos = getattr(self, "cur_xy", None)
        now = time.monotonic()
        if self.rotation.apply(act):
            n = len(self.rotation.steps)
            dist = (self.rotation.index - before) % n or n  # 可能连同攻击提示一起跳过多步
            cast = self.rotation.steps[(self.rotation.index - 1) % n]
            if pos:
                y = self.lane_y[rot.lane(cast)]
                self.fx.append({"kind": "ult" if cast["type"] == "ultimate" else "hit", "t0": now,
                                "x": pos[0], "y": y})
            self.anim = (now, before, dist)
            self.snap = now
            self.miss = None
            return True
        self.miss = (now, act)  # 按错了
        return True

    # ---------- 控制 ----------
    def back(self):
        self.rotation.back()
        self.anim = None
        self.redraw()

    def reset(self):
        self.rotation.reset()
        self.interp.clear()
        self.anim = None
        self.redraw()

    def start(self):
        """开始技能轴：从当前这一步继续（已经在运行时不变）。"""
        if self.paused:
            self.paused = False
            self.interp.clear()
            self.redraw()

    def restart(self):
        """重新开始：回到第一步并立刻开始。"""
        self.paused = False
        self.reset()

    def toggle_pause(self):
        self.paused = not self.paused
        self.interp.clear()
        self.redraw()

    def restart_admin(self):
        if relaunch_as_admin():
            self.quit()

    def quit(self):
        try:
            import keyboard
            keyboard.unhook_all()
        except Exception:
            pass
        self.root.destroy()

    # ---------- 绘制 ----------
    def fade_at(self, pos, n=None):
        """位置 0 是当前技能（不透明），越往后越淡；淡出程度在「外观」里调。n = 右边可见的列数。"""
        n = n or self.count
        if pos < 0:
            return max(0.0, 1 + pos)

        def f(i):
            if i <= 0:
                return 1.0
            if i > n - 1:
                return 0.0
            k = float(self.cfg["settings"].get("fade", 0.6))  # 淡出程度
            return 1 - k * (0.4 if n <= 2 else 0.4 + 0.55 * (i - 1) / (n - 2))
        i = int(pos)
        return max(0.0, f(i) + (f(i + 1) - f(i)) * (pos - i))

    def redraw(self):
        c = self.canvas
        c.delete("all")
        if self.bg_shown:
            self.draw_bg()
        s, gap, pad = self.size, self.gap, self.pad
        unit = s + gap
        r = self.rotation
        total = len(r.steps)
        axis = self.current_axis

        if sys.platform == "win32" and not self.admin and total and (self.paused or not self.last_key):
            status = T("未以管理员运行：游戏窗口里可能收不到按键，点上方「管理员重启」")
        elif self.paused and total:
            k = self.key_name("start")
            status = f"{axis['name']}   " + (T("按 {0} 开始", k) if k else T("点「开始」开始"))
        elif total and self.miss and time.monotonic() - self.miss[0] < 1.2:
            kind, slot = self.miss[1]
            got = rot.SKILL_NAMES[kind] + ("" if slot is None else T("（{0}号位）", slot + 1))
            status = T("{0}   第{1}轮   按错了：{2}", axis['name'], r.cycle, got)
        elif total and self.last_key and time.monotonic() - self.last_key[1] < 1.5:
            status = T("{0}   第{1}轮   收到：{2}", axis['name'], r.cycle, rot.key_label(self.last_key[0]))
        elif total:
            status = T("{0}   第{1}轮", axis['name'], r.cycle)
        else:
            status = T("{0}：点上方「编辑」开始排轴", axis['name'])
        self.draw_status(status, warn=status.startswith(T("未以管理员")))
        self.draw_toolbar()
        # 右下角缩放把手（锁定时隐藏）
        W, H = self.win_w, self.win_h
        if not self.locked:
            for k, col in ((5, ACCENT), (10, "#6b6f78"), (15, "#4a4d55")):
                c.create_line(W - k, H - 2, W - 2, H - k, fill=col, width=2)

        if not total:
            self.cur_xy = None
            return
        now = time.monotonic()
        p = 1.0
        if self.anim:
            p = ease(min(1.0, (now - self.anim[0]) / 0.25))
            if now - self.anim[0] >= 0.25:
                self.anim = None
        base, dist = (self.anim[1], self.anim[2]) if self.anim else (r.index, 0)
        center = (self.count - 1) // 2      # 当前技能所在的列（居中）
        right = self.count - center - 1     # 右边还能放几列
        shift = dist * p
        seq = []  # (相对 base 的偏移 j, 步骤)
        for j in range(-center - 1, dist + right + 2):
            k = base + j
            if k < 0:
                if not (r.loop and r.cycle > 1):
                    continue  # 第一轮开头之前没有“放完的技能”
                k %= total
            elif k >= total:
                if not r.loop:
                    continue
                k %= total
            seq.append((j, r.steps[k]))
        lanes = {j: rot.lane(st) for j, st in seq}
        cx = pad + center * unit

        def target(j0):
            """选择框落在 j0 起第一个真正的技能上（轻击/重击/跳跃攻击只是提示，跳过）。"""
            for j, st in seq:
                if j >= j0 and not rot.is_attack(st):
                    return j, st
            return next(((j, st) for j, st in seq if j == j0), (None, None))

        jt, cur = target(dist)
        jo, old = target(0)
        if cur is None:
            self.cur_xy = None
            return
        if old is None:
            jo, old = jt, cur
        x_from, x_to = cx + jo * unit, cx + (jt - dist) * unit
        y_from, y_to = self.lane_y[rot.lane(old)], self.lane_y[rot.lane(cur)]
        self.cur_xy = (x_from + (x_to - x_from) * p, y_from + (y_to - y_from) * p)
        self.cur_lane = rot.lane(cur)
        self.cur_round = self._step_round(cur)
        self.cur_j = jt

        def past(pos):  # 放完的技能：往左越远越淡
            if pos >= 0:
                return 1.0
            if pos >= -1:
                return 1 - 0.55 * -pos
            return max(0.0, 0.45 * (1 - (-pos - 1) / max(1, center)))

        items = []
        for j, step in seq:
            pos = j - shift
            if pos > right + 0.8 or pos < -center - 0.9:
                continue
            fade = past(pos) if j < dist else (self.fade_at(pos, right + 1) if pos >= 0 else 1.0)
            if fade <= 0.01:
                continue
            items.append((j, step, pos, fade))
        self.draw_groups(items, cx, unit)
        for j, step, pos, fade in items:
            self.draw_step(step, cx + pos * unit, self.lane_y[lanes[j]], fade, j == jt)
        self.draw_frame()
        self.draw_fx()

    def draw_status(self, status, warn=False):
        """状态栏（游戏风）：「//」+ 轴名信息，右边大号进度数字 07/12，中间一条分段进度条。"""
        c, pad, W = self.canvas, self.pad, self.win_w
        r = self.rotation
        total = len(r.steps)
        fs = self.fs_status
        y0 = self.tb_h + max(2, self.header // 8)
        mid = y0 + fs * 0.62
        right = W - pad - GRIP
        if total:  # 右侧大号数字：当前步 / 总步数
            big = self.font(int(fs * 1.3), True)
            small = self.font(max(8, int(fs * 0.7)), True)
            tot = f"/{total:02d}"
            c.create_text(right, mid + fs * 0.25, anchor="se", text=tot, fill=ACCENT, font=small)
            num = f"{r.index + 1:02d}"
            nx = right - small.measure(tot) - 2
            c.create_text(nx, mid + fs * 0.42, anchor="se", text=num, fill="#ffffff", font=big)
            right = nx - big.measure(num) - fs * 0.6
        col = "#ff6a3d" if warn else ACCENT
        slash = self.font(fs, True)
        c.create_text(pad, mid, anchor="w", text="//", fill=col, font=slash)
        tx = pad + slash.measure("//") + fs * 0.35
        f = self.fit_font(status, fs, max(20, right - tx))
        c.create_text(tx, mid, anchor="w", text=status, fill="#ff9b7a" if warn else "#e6e6e6", font=f)
        bx0 = tx + f.measure(status) + fs * 0.8
        if total and right - bx0 > 60:  # 分段进度条（参考游戏里的 RANK 进度格），末端一个菱形节点
            n = min(total, 40)
            done = (r.index * n) // total
            gapx = max(2, fs // 6)
            seg = (right - bx0 - fs * 0.8 - gapx * (n - 1)) / n
            h = max(2, fs // 5)
            if seg >= 2:
                for i in range(n):
                    x = bx0 + i * (seg + gapx)
                    c.create_rectangle(x, mid - h / 2, x + seg, mid + h / 2, outline="",
                                       fill="#ffffff" if i < done else (ACCENT if i == done else DIM))
                d = fs * 0.32
                ex = right - fs * 0.3
                c.create_polygon(ex - d, mid, ex, mid - d, ex + d, mid, ex, mid + d, outline="",
                                 fill="#ffffff" if done >= n - 1 else DIM)

    def draw_groups(self, items, cx, unit):
        """分组标签：在上行上方画一条带标签的括线，覆盖这一组的所有列。"""
        if not self.group_h or not items:
            return
        c, s, pad = self.canvas, self.size, self.pad
        y = self.lane_y[0] - self.group_h * 0.45
        steps = [st for _, st, _, _ in items]
        for a, b, label in rot.groups(steps):
            pos0, pos1 = items[a][2], items[b][2]
            fade = max(max(it[3] for it in items[a:b + 1]), 0.0)
            if fade <= 0.02:
                continue
            x0 = max(pad * 0.4, cx + pos0 * unit - 2)
            x1 = min(self.win_w - pad * 0.4, cx + pos1 * unit + s + 2)
            if x1 - x0 < 8:
                continue
            col = blend_hex(ACCENT_RGB, fade)
            t = max(3, self.group_h // 5)
            c.create_line(x0, y + t, x0, y, x1, y, x1, y + t, fill=col, width=max(1, s // 40))
            if label:  # 黄底斜切标签（游戏里选中的页签样式）
                f = self.fit_font(label, self.fs_note, max(10, x1 - x0 - 16), True)
                th = self.group_h * 0.62
                sk = th * 0.35
                tw = f.measure(label) + th
                ty1 = y + 1
                c.create_polygon(x0 + 4 + sk, ty1 - th, x0 + 4 + tw + sk, ty1 - th, x0 + 4 + tw, ty1, x0 + 4, ty1,
                                 fill=col, outline="")
                c.create_text(x0 + 4 + sk / 2 + tw / 2, ty1 - th / 2, text=label,
                              fill=blend_hex((17, 17, 17), 1) if fade > 0.5 else "#2a2a2a", font=f)

    def draw_step(self, step, x, top, fade, is_current):
        """一个技能：圆形图标外一圈细白环（游戏里的技能圆章），底下一块深色按键标签；当前技能的标签变成黄底。"""
        import math
        c, s, unit = self.canvas, self.size, self.size + self.gap
        white = blend_hex((255, 255, 255), fade)
        cut = max(3, s // 10)
        badge_px = max(9, s // 6)
        tcol = TYPE_COLORS.get(step["type"], (120, 120, 120))
        hint = rot.key_hint(step, self.kb)
        round_ = False
        if rot.is_attack(step):  # 轻击 / 重击提示
            name = rot.ATTACK_NAMES[step["type"]]
            path = abs_asset(self.cfg["attack_icons"].get(step["type"], ""))
            round_ = self.images.is_round(path, s, name, TYPE_COLORS[step["type"]])
            img = self.images.get(path, s, name, TYPE_COLORS[step["type"]], fade)
        else:
            m = rot.team_member(self.cfg, self.current_axis, step["slot"])
            dual2 = step.get("form") == 2 and m.get("dual")
            label = rot.SKILL_NAMES[step["type"]] + ("Ⅱ" if dual2 else "")
            path = abs_asset(rot.skill_image(m, step))
            round_ = self.images.is_round(path, s, label, TYPE_COLORS[step["type"]])
            img = self.images.get_with_badge(path, s, label, TYPE_COLORS[step["type"]],
                                             abs_asset(m.get("avatar", "")), s * 2 // 5, rot.op_label(m["name"])[:2], fade)
        cx, cy = x + s / 2, top + s / 2
        lw = max(1, s // 36)
        if is_current:  # 当前技能：底下一圈淡黄光晕，慢慢呼吸
            glow = 0.16 + 0.1 * math.sin((time.monotonic() - self.t0) * 2.6)
            if round_:
                g = s * 0.12
                c.create_oval(cx - s / 2 - g, cy - s / 2 - g, cx + s / 2 + g, cy + s / 2 + g,
                              fill=blend_hex(ACCENT_RGB, glow), outline="")
            else:
                c.create_polygon(chamfer(x - 6, top - 6, x + s + 6, top + s + 6, cut + 4),
                                 fill=blend_hex(ACCENT_RGB, glow), outline="")
        c.create_image(x, top, image=img, anchor="nw")
        if round_:  # 圆章底部一小段技能类型色弧
            o = lw + 1
            c.create_arc(x - o - lw * 2, top - o - lw * 2, x + s + o + lw * 2, top + s + o + lw * 2, start=240,
                         extent=60, style="arc", outline=blend_hex(tcol, fade), width=max(2, lw * 2))
        else:
            c.create_line(x + cut, top + s + 2, x + s + 2, top + s + 2, fill=blend_hex(tcol, fade),
                          width=max(2, s // 28))
        if rot.is_attack(step):
            cnt = f"×{step.get('count', 1)}"
            f = self.font(max(10, s * 30 // 100), True)
            c.create_text(x + s - 3, top + s - 1, anchor="se", text=cnt, fill="#000000", font=f)
            c.create_text(x + s - 4, top + s - 2, anchor="se", text=cnt, fill=white, font=f)
        elif dual2:  # 形态二角标
            f = self.font(badge_px, True)
            tw = f.measure("Ⅱ") + 8
            c.create_rectangle(x, top, x + tw, top + badge_px + 6, outline="", fill=blend_hex(FORM2_COLOR, fade))
            c.create_text(x + tw / 2, top + 3, anchor="n", text="Ⅱ", fill=white, font=f)
        # 按键标签：深色斜切小牌，当前技能是黄底黑字
        f = self.fit_font(hint, int(self.fs_key * 0.92), unit - 10, True)
        th = self.fs_key * 1.3
        tw = min(unit - 4, f.measure(hint) + self.fs_key * 1.1)
        ty = top + s + max(3, s // 20)
        tx0, tx1 = cx - tw / 2, cx + tw / 2
        sk = th * 0.3
        if is_current:
            fill, fg = ACCENT, "#111111"
        else:
            fill, fg = blend_hex((46, 48, 54), max(fade, 0.15)), white
        c.create_polygon(tx0 + sk, ty, tx1, ty, tx1 - sk, ty + th, tx0, ty + th, fill=fill, outline="")
        c.create_text(cx, ty + th / 2, text=hint, fill=fg, font=f)
        if step.get("note"):  # 备注标签：黄底黑字的粗体标签，背景再花也看得清
            note = step["note"]
            f = self.fit_font(note, self.fs_note, unit * 1.8, True)
            tw, th = f.measure(note) + self.fs_note, self.fs_note * 1.45
            ny = top - th * 0.25  # 压在图标上沿，不占额外高度
            nx0, nx1 = x + s / 2 - tw / 2, x + s / 2 + tw / 2
            c.create_polygon(chamfer(nx0, ny, nx1, ny + th, max(2, int(th // 4))),
                             fill=blend_hex(ACCENT_RGB, max(fade, 0.3)), outline="")
            c.create_text(x + s / 2, ny + th / 2, text=note, fill="#111111", font=f)

    def _step_round(self, step):
        s = self.size
        if rot.is_attack(step):
            return self.images.is_round(abs_asset(self.cfg["attack_icons"].get(step["type"], "")), s,
                                        rot.ATTACK_NAMES[step["type"]], TYPE_COLORS[step["type"]])
        m = rot.team_member(self.cfg, self.current_axis, step["slot"])
        dual2 = step.get("form") == 2 and m.get("dual")
        return self.images.is_round(abs_asset(rot.skill_image(m, step)), s,
                                    rot.SKILL_NAMES[step["type"]] + ("Ⅱ" if dual2 else ""), TYPE_COLORS[step["type"]])

    def hold_progress(self):
        """当前该放终结技、并且正按着对应的键时，返回蓄力进度 0~1。"""
        r = self.rotation
        if self.paused or not r.steps:
            return None
        i, n = r.index, len(r.steps)
        for _ in range(n):
            if not rot.is_attack(r.steps[i]):
                break
            i = (i + 1) % n
        st = r.steps[i]
        if st.get("type") != "ultimate":
            return None
        info = self.interp._down.get(rot.SLOT_KEYS[st["slot"]])
        if not info or info[1]:
            return None
        return min(1.0, (time.monotonic() - info[0]) / max(0.05, self.interp.hold_seconds))

    def draw_frame(self):
        """当前技能的黄色角框：推进时从外向内“咬合”，平时缓慢呼吸；按错时变红并抖动；长按终结技时有蓄力圈。"""
        c = self.canvas
        c.delete("frame")
        if not self.rotation.steps or not getattr(self, "cur_xy", None):
            return
        import math
        s = self.size
        x, top = self.cur_xy
        now = time.monotonic()
        snap = 1 - ease((now - self.snap) / 0.28)  # 1 -> 0
        grow = s * 0.14 * snap
        breathe = 0.5 + 0.5 * math.sin((now - self.t0) * 2.6)
        col = mix(ACCENT, "#fff3b0", 0.35 * breathe + 0.6 * snap)
        if self.paused:
            col = mix(ACCENT, "#5a4a00", 0.45 * breathe)
        miss = 0.0
        if self.miss and now - self.miss[0] < 0.45:
            miss = 1 - (now - self.miss[0]) / 0.45
            x += math.sin((now - self.miss[0]) * 60) * s * 0.07 * miss  # 抖动
            col = mix(col, "#ff4d3d", min(1.0, miss * 1.6))
        bw = max(2, s // 30)
        off = bw + 2 + grow
        x0, y0, x1, y1 = x - off, top - off, x + s + off, top + s + off
        L = max(6, s // 4)
        mx, my = x + s / 2, top + s / 2
        if getattr(self, "cur_round", False):
            # 圆形选择框：一圈黄环 + 外圈缓慢旋转的刻度弧（参考游戏地图外圈的刻度环）+ 四个方向的定位刻线
            rr = s / 2 + off + bw
            c.create_oval(mx - rr, my - rr, mx + rr, my + rr, outline=col, width=bw, tags="frame")
            ro = rr + bw * 2.5
            spin = ((now - self.t0) * 40) % 360
            for k in range(3):
                c.create_arc(mx - ro, my - ro, mx + ro, my + ro, start=spin + k * 120, extent=70, style="arc",
                             outline=mix(col, "#111111", 0.35), width=max(1, bw // 2 + 1), tags="frame")
            t = bw * 3
            for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
                c.create_line(mx + dx * (ro + bw), my + dy * (ro + bw), mx + dx * (ro + bw + t),
                              my + dy * (ro + bw + t), fill=col, width=bw, tags="frame")
            if snap > 0.02:
                rs = rr + s * 0.35 * snap
                c.create_oval(mx - rs, my - rs, mx + rs, my + rs, outline=mix("#111111", ACCENT, snap), width=bw,
                              tags="frame")
            mkx, mky = mx + ro * 0.72, my - ro * 0.72
        else:
            for (cx, cy, dx, dy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
                c.create_line(cx + dx * L, cy, cx, cy, cx, cy + dy * L, fill=col, width=bw, tags="frame",
                              capstyle="projecting", joinstyle="miter")
            c.create_line(x0 - bw * 2, top + s * 0.2, x0 - bw * 2, top + s * 0.8, fill=col, width=max(1, bw // 2),
                          tags="frame")
            if snap > 0.02:
                c.create_rectangle(x0, y0, x1, y1, outline=mix("#111111", ACCENT, snap), width=1, tags="frame")
            mkx, mky = x1 + bw, y0 - bw
        if not self.paused:  # 右上角橙色小菱形（游戏里的提示角标），轻轻跳动
            d = max(3, s // 14) * (1 + 0.15 * math.sin((now - self.t0) * 5))
            c.create_polygon(mkx - d, mky, mkx, mky - d, mkx + d, mky, mkx, mky + d, fill=MARK, outline="",
                             tags="frame")
        if miss > 0:  # 按错：红色叉
            k = s * 0.22
            cx, cy = x + s / 2, top + s / 2
            w = max(2, s // 14)
            red = mix("#111111", "#ff4d3d", miss)
            c.create_line(cx - k, cy - k, cx + k, cy + k, fill=red, width=w, tags="frame")
            c.create_line(cx - k, cy + k, cx + k, cy - k, fill=red, width=w, tags="frame")
        hp = self.hold_progress()
        if hp is not None:  # 终结技蓄力圈
            o = off + bw * 2
            c.create_arc(x - o, top - o, x + s + o, top + s + o, start=90, extent=-359.9 * hp,
                         style="arc", outline=mix(ACCENT, "#ffffff", hp), width=bw + 1, tags="frame")

    def draw_fx(self):
        """按对键 / 放出终结技的特效（在刚放出的技能位置展开）。"""
        import math
        c = self.canvas
        now = time.monotonic()
        keep = []
        for fx in self.fx:
            age = now - fx["t0"]
            dur = 0.75 if fx["kind"] == "ult" else 0.4
            if age >= dur:
                continue
            keep.append(fx)
            q = age / dur
            e = ease(q)
            x, y, s = fx["x"], fx["y"], self.size
            cx, cy = x + s / 2, y + s / 2
            if fx["kind"] == "hit":  # 按对：黄色菱形向外扩散 + 四片菱形碎片飞出 + 对勾
                for k, delay in ((0, 0.0), (1, 0.15)):
                    qq = max(0.0, (q - delay) / (1 - delay))
                    if qq <= 0:
                        continue
                    g = s * 0.5 + s * 0.3 * ease(qq)
                    c.create_polygon(cx - g, cy, cx, cy - g, cx + g, cy, cx, cy + g, fill="",
                                     outline=mix(ACCENT, "#111111", qq), width=max(1, int(s / 16 * (1 - qq)) + 1))
                d = max(2, s // 12) * (1 - q)
                for ang in (45, 135, 225, 315):
                    a = math.radians(ang)
                    rr = s * (0.5 + 0.55 * e)
                    px_, py_ = cx + math.cos(a) * rr, cy + math.sin(a) * rr
                    c.create_polygon(px_ - d, py_, px_, py_ - d, px_ + d, py_, px_, py_ + d,
                                     fill=mix("#ffffff", ACCENT, q), outline="")
                if q < 0.6:
                    w = max(2, s // 12)
                    col = mix("#ffffff", "#111111", q / 0.6)
                    c.create_line(cx - s * 0.18, cy, cx - s * 0.04, cy + s * 0.15, cx + s * 0.22, cy - s * 0.17,
                                  fill=col, width=w, capstyle="round", joinstyle="round")
            else:  # 终结技：黄色斜切光带横扫 + 金色光圈 + 「终结技」黄色页签滑入
                W = self.win_w
                bh = s * 0.55
                sk = bh * 0.8
                sweep = -W * 0.3 + W * 1.6 * e
                band = mix(ACCENT, "#111111", max(0.0, q * 1.3 - 0.2))
                for k2, wk in ((0, 0.22), (1, 0.08)):  # 两道斜切光条（游戏里的斜向黄色面板）
                    sx = sweep - k2 * s * 0.45
                    c.create_polygon(sx - s * wk + sk, cy - bh / 2, sx + sk, cy - bh / 2, sx, cy + bh / 2,
                                     sx - s * wk, cy + bh / 2, fill=band, outline="")
                c.create_line(0, cy + bh / 2 + 3, min(W, sweep), cy + bh / 2 + 3, fill=band, width=max(1, s // 26))
                for k in range(3):
                    qq = max(0.0, (q - k * 0.12) / (1 - k * 0.12))
                    if qq <= 0:
                        continue
                    rr = s * 0.5 + s * 1.0 * ease(qq)
                    c.create_oval(cx - rr, cy - rr, cx + rr, cy + rr,
                                  outline=mix("#ffe27a", "#111111", qq), width=max(1, int(s / 10 * (1 - qq)) + 1))
                for a in range(8):
                    ang = a * math.pi / 4 + 0.39
                    r0 = s * (0.55 + 0.5 * e)
                    r1 = r0 + s * 0.4 * (1 - q)
                    c.create_line(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0,
                                  cx + math.cos(ang) * r1, cy + math.sin(ang) * r1,
                                  fill=mix("#fff3b0", "#111111", q), width=max(1, s // 22))
                if q < 0.85:
                    f = self.font(max(10, s // 4), True)
                    txt = T("终结技")
                    th = f.metrics("linespace") * 1.2
                    tw = f.measure(txt) + th
                    slide = ease(min(1.0, q / 0.25))
                    tx = cx - tw / 2 - s * 0.6 * (1 - slide)
                    ty = y - th - s * 0.08
                    sk2 = th * 0.35
                    fill = mix(ACCENT, "#111111", max(0.0, (q - 0.55) / 0.3))
                    c.create_polygon(tx + sk2, ty, tx + tw + sk2, ty, tx + tw, ty + th, tx, ty + th, fill=fill,
                                     outline="")
                    c.create_text(tx + sk2 / 2 + tw / 2, ty + th / 2, text=txt, fill="#111111", font=f)
        self.fx = keep

    # ---------- 工具栏 ----------
    def toolbar_items(self):
        items = [("axis", T("切换轴 ▾")), ("fit", T("自动拉伸并居中")), ("edit", T("编辑")), ("keys", T("按键")), ("look", T("外观")), ("help", T("教程")), ("back", T("后退")), ("reset", T("重新开始")),
                 ("pause", T("开始") if self.paused else T("暂停"))]
        if sys.platform == "win32" and not is_admin():
            items.append(("admin", T("管理员重启")))
        items.append(("quit", T("退出")))
        return items

    def draw_toolbar(self):
        c = self.canvas
        W, tb = self.win_w, self.tb_h
        if not self.locked:  # 锁定时隐藏整条菜单，只留右上角的锁定键
            c.create_rectangle(0, 0, W, tb, fill=TB_BG, outline="")
            c.create_line(0, tb - 1, W, tb - 1, fill=LINE)
            c.create_polygon(0, 0, max(4, tb // 5), 0, max(4, tb // 5), tb - 1, 0, tb - 1, fill=ACCENT, outline="")
        lock_text = T("已锁定（点此解锁）") if self.locked else T("锁定")
        items = self.toolbar_items()
        # 字号放不下时自动缩小
        px = self.fs_tb
        while True:
            f = self.font(px)
            widths = [f.measure(t) + px for _, t in items]
            lock_w = f.measure(lock_text) + px
            if sum(widths) + lock_w + 4 * len(items) + 12 <= W or px <= 8:
                break
            px -= 1
        self.buttons = []
        lx = W - lock_w - 4  # 锁定键固定在最右边，总是能点到
        self._draw_button(lx, lock_w, "lock", lock_text, f, disabled=False, active=self.locked)
        if self.locked:
            return
        x = max(4, tb // 5) + 6
        for (act, text), bw in zip(items, widths):
            if x + bw > lx - 4:  # 太窄放不下的按钮先不显示（拉宽悬浮条即可）
                break
            self._draw_button(x, bw, act, text, f, disabled=self.locked)
            x += bw + 4

    def _draw_button(self, x, bw, act, text, f, disabled, active=False):
        """游戏页签风格：平时只有文字和细竖分隔线；悬停时黄色斜切底从左向右铺开、文字变黑；点击白色闪光。"""
        c, tb = self.canvas, self.tb_h
        y0, y1 = 3, tb - 4
        sk = max(3, (y1 - y0) // 3)
        h = 0.0 if disabled else ease(self.hover_t.get(act, 0.0))
        flash = 0.0
        if self.press and self.press[0] == act:
            flash = 1 - ease((time.monotonic() - self.press[1]) / 0.3)
        if active:
            h = 1.0
        if h > 0.01 or flash > 0.01:
            xr = x + (bw + sk) * h if h > 0.01 else x + bw
            fill = mix(ACCENT, "#ffffff", flash * 0.8) if h > 0.01 else mix(TB_BG, "#ffffff", flash * 0.6)
            c.create_polygon(x + sk, y0, min(x + bw, xr), y0, min(x + bw, xr) - sk, y1, x, y1, fill=fill, outline="")
        fg = mix(TB_DISABLED if disabled else TB_FG, "#111111", 1.0 if h > 0.5 else 0.0)
        c.create_text(x + bw / 2, (y0 + y1) / 2, text=text, fill=fg, font=f)
        if not active:  # 右侧细分隔线
            c.create_line(x + bw + 2, y0 + (y1 - y0) * 0.3, x + bw + 2, y1 - (y1 - y0) * 0.3, fill="#3a3d44")
        self.buttons.append((x, y0, x + bw, y1, act))

    def _button_at(self, e):
        for x0, y0, x1, y1, act in self.buttons:
            if x0 <= e.x <= x1 and y0 <= e.y <= y1:
                return act
        return None

    def _set_hover(self, act):
        if act != self.hover:
            self.hover = act  # 动画在 tick 里推进

    def _click(self, act, e):
        self.press = (act, time.monotonic())
        if act == "lock":
            self.toggle_lock()
            return
        if self.locked:
            return
        if act == "axis":
            x0, _, _, y1, _ = next(b for b in self.buttons if b[4] == "axis")
            self.axis_menu.tk_popup(self.root.winfo_rootx() + int(x0), self.root.winfo_rooty() + int(y1))
        else:
            {"edit": self.open_editor, "back": self.back, "reset": self.restart, "pause": self.toggle_pause,
             "admin": self.restart_admin, "quit": self.quit, "keys": self.open_keybinds,
             "look": self.open_appearance, "fit": self.fit_screen,
             "help": self.open_tutorial}[act]()

    def toggle_lock(self):
        """锁定后只有锁定键可以点，拖动、缩放、其他按钮、右键菜单都不响应（技能按键照常检测）。"""
        self.locked = not self.locked
        self.cfg["settings"]["locked"] = self.locked
        rot.save_config(self.cfg)
        self.draw_bg()
        self.redraw()

    # ---------- 拖动 / 缩放 ----------
    def _in_grip(self, e):
        return e.x >= self.win_w - GRIP and e.y >= self.win_h - GRIP

    def _hover(self, e):
        act = self._button_at(e)
        self._set_hover(act if (act == "lock" or not self.locked) else None)
        if act == "lock" or (act and not self.locked):
            cursor = "hand2"
        elif self.locked:
            cursor = "arrow"
        else:
            cursor = "size_nw_se" if self._in_grip(e) else "fleur"
        self.canvas.config(cursor=cursor)

    def _drag_start(self, e):
        self._dragging = False
        act = self._button_at(e)
        if act:
            self._click(act, e)
            return
        if self.locked:
            return
        self._dragging = True
        self._resizing = self._in_grip(e)
        self._x0, self._y0 = e.x_root, e.y_root
        self._wx, self._wy = self.root.winfo_x(), self.root.winfo_y()
        self._w0, self._h0 = self.win_w, self.win_h

    def _drag_move(self, e):
        if not self._dragging:
            return
        dx, dy = e.x_root - self._x0, e.y_root - self._y0
        if self._resizing:  # 宽、高各自自由拉伸
            self.set_geometry(self._w0 + dx, self._h0 + dy)
            self.redraw()
        else:
            self.root.geometry(f"+{self._wx + dx}+{self._wy + dy}")
            if self.bg_shown:
                self.bgwin.geometry(f"+{self._wx + dx}+{self._wy + dy}")

    def _drag_end(self, e):
        if not self._dragging:
            return
        self._dragging = False
        if self._resizing:
            self.images.clear()
            self.redraw()
        self.save_layout()

    def _wheel_zoom(self, e):
        if self.locked:
            return
        k = 1.1 if e.delta > 0 else 1 / 1.1
        self.set_geometry(self.win_w * k, self.win_h * k)
        self.redraw()
        self.save_layout()

    def monitor_area(self):
        """悬浮条所在显示器的可用区域 (左, 上, 右, 下)，不含任务栏。"""
        if sys.platform == "win32":
            try:
                import ctypes
                from ctypes import wintypes

                class MONITORINFO(ctypes.Structure):
                    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
                user32 = ctypes.windll.user32
                user32.MonitorFromWindow.restype = wintypes.HMONITOR
                user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
                hwnd = user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
                mon = user32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
                info = MONITORINFO()
                info.cbSize = ctypes.sizeof(MONITORINFO)
                if user32.GetMonitorInfoW(mon, ctypes.byref(info)):
                    r = info.rcWork
                    return r.left, r.top, r.right, r.bottom
            except Exception:
                pass
        return 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight()

    def fit_screen(self):
        """宽度拉到整个桌面（当前显示器），水平居中；高度和上下位置不变。"""
        left, top, right, bottom = self.monitor_area()
        y = min(max(self.root.winfo_y(), top), max(top, bottom - self.win_h))
        self.set_geometry(right - left, self.win_h, move=(left, y))
        self.images.clear()
        self.redraw()
        self.save_layout()

    def save_layout(self):
        s = self.cfg["settings"]
        s["x"], s["y"] = self.root.winfo_x(), self.root.winfo_y()
        s["width"], s["height"] = self.win_w, self.win_h
        rot.save_config(self.cfg)

    def _show_menu(self, e):
        if self.locked:
            return
        self.menu.tk_popup(e.x_root, e.y_root)

    # ---------- 编辑器 ----------
    def open_editor(self):
        if self.editor is None:
            self.editor = Editor(self)
        else:
            self.editor.win.lift()

    # ---------- 自动更新 ----------
    def check_updates(self, manual=False):
        """后台线程查 GitHub 上的最新版本；有新版本就弹出更新窗口。manual=True 时没有更新也提示一下。"""
        if self.update_win is not None:
            try:
                self.update_win.win.lift()
                return
            except tk.TclError:
                self.update_win = None
        result = {}

        def work():
            try:
                result["info"] = updater.check_latest()
            except Exception as e:
                result["error"] = e

        th = threading.Thread(target=work, daemon=True)
        th.start()

        def wait():
            if th.is_alive():
                self.root.after(100, wait)
                return
            info = result.get("info")
            if "error" in result:
                if manual:
                    messagebox.showwarning(T("检查更新"), T("连接 GitHub 失败，请稍后再试。\n\n{0}", result['error']),
                                           parent=self.root)
                return
            if info is None:
                if manual:
                    messagebox.showinfo(T("检查更新"), T("还没有配置更新地址。"), parent=self.root)
                return
            newer = updater.is_newer(info["version"])
            skipped = info["version"] == self.cfg["settings"].get("skip_version")
            if newer and (manual or not skipped) and info.get("url"):
                self.update_win = UpdateDialog(self, info)
            elif manual:
                messagebox.showinfo(T("检查更新"), T("已经是最新版本（v{0}）。", VERSION), parent=self.root)
        wait()

    def switch_language(self, code):
        """切换界面语言：保存设置，重启后生效。"""
        if code == self.cfg["settings"].get("lang"):
            return
        self.cfg["settings"]["lang"] = code
        rot.save_config(self.cfg)
        if messagebox.askyesno("语言 / Language", "重启后生效，现在重启吗？\nRestart now to apply the new language?",
                               parent=self.root):
            self.restart_after_update()

    def skip_version(self, version):
        self.cfg["settings"]["skip_version"] = version
        rot.save_config(self.cfg)

    def restart_after_update(self):
        import subprocess
        try:
            subprocess.Popen(updater.restart_command(), cwd=os.path.dirname(os.path.abspath(__file__)))
        except Exception as e:
            messagebox.showinfo(T("更新完成"), T("更新完成，请手动重新打开程序。\n({0})", e), parent=self.root)
        self.quit()

    def open_tutorial(self):
        if self.tutorial is not None:
            self.tutorial.win.lift()
            return
        self.tutorial = Tutorial(self)

    def tutorial_closed(self, finished):
        self.tutorial = None
        self.cfg["settings"]["tutorial_done"] = True
        rot.save_config(self.cfg)

    def editor_closed(self, saved_cfg):
        self.editor = None
        self.interp.clear()
        if saved_cfg is not None:
            saved_cfg["settings"] = self.cfg["settings"]  # 位置大小、按键以悬浮条当前为准
            self.cfg = saved_cfg
            rot.save_config(self.cfg)
            self.images.clear()
            self.apply_config()
        self.redraw()

    def save_operators(self, operators, attack_icons):
        """只保存干员库（干员、攻击图标），不动技能轴的编辑内容。"""
        self.cfg["operators"] = json.loads(json.dumps(operators))
        self.cfg["attack_icons"] = dict(attack_icons)
        ids = {o["id"] for o in operators}
        for r in self.cfg["rotations"]:
            r["team"] = [t if t in ids else None for t in r["team"]]
        rot.save_config(self.cfg)
        self.images.clear()
        self.redraw()

    # ---------- 外观 ----------
    def open_appearance(self):
        if getattr(self, "look_win", None) is not None and self.look_win.winfo_exists():
            self.look_win.lift()
            return
        s = self.cfg["settings"]
        keys = ("bg_opacity", "opacity", "fade")
        old = {k: s.get(k) for k in keys}
        win = self.look_win = tk.Toplevel(self.root)
        fade_in(win)
        win.title(T("外观"))
        win.attributes("-topmost", True)
        win.resizable(False, False)
        GameHeader(win, T("外观"), "APPEARANCE  //  OPACITY . FADE").pack(fill="x")
        f = ttk.Frame(win, padding=12)
        f.pack(fill="both", expand=True)
        rows = [("bg_opacity", T("背景透明度"), 0, T("0 = 背景完全透明，只剩图标和文字")),
                ("opacity", T("图标和文字透明度"), 10, T("100 = 完全不透明，最清楚")),
                ("fade", T("后面技能淡出程度"), 0, T("0 = 后面的技能和当前一样清楚"))]
        vars_, lbls = {}, {}

        def live(*_):
            for k, *_x in rows:
                s[k] = round(vars_[k].get()) / 100
                lbls[k].config(text=f"{round(vars_[k].get())}%")
            self.images.clear()
            self.apply_appearance()
            self.redraw()

        for r, (k, label, lo, tip) in enumerate(rows):
            vars_[k] = tk.DoubleVar(value=round(float(s.get(k, 1.0)) * 100))
            ttk.Label(f, text=label).grid(row=2 * r, column=0, sticky="w", pady=(6, 0))
            GameSlider(f, lo, 100, vars_[k], px(240), command=live).grid(
                row=2 * r, column=1, padx=8, pady=(6, 0))
            lbls[k] = ttk.Label(f, width=5, style="Value.TLabel")
            lbls[k].grid(row=2 * r, column=2, pady=(6, 0))
            ttk.Label(f, text=tip, foreground=SUBTEXT).grid(row=2 * r + 1, column=1, columnspan=2, sticky="w", padx=8)

        def done(save):
            if save:
                rot.save_config(self.cfg)
            else:
                s.update(old)
                self.images.clear()
                self.apply_appearance()
                self.redraw()
            self.look_win = None
            win.destroy()

        game_footer(f).grid(row=9, column=0, columnspan=3, sticky="ew", pady=(12, 0))
        b = ttk.Frame(f)
        b.grid(row=10, column=0, columnspan=3, sticky="e", pady=(6, 0))
        ttk.Button(b, text=T("保存"), style="Accent.TButton", command=lambda: done(True)).pack(side="right")
        ttk.Button(b, text=T("取消"), command=lambda: done(False)).pack(side="right", padx=6)
        win.protocol("WM_DELETE_WINDOW", lambda: done(False))
        live()

    # ---------- 按键绑定 ----------
    def open_keybinds(self):
        if self.keybind_win is None:
            self.keybind_win = KeyBindDialog(self)
        else:
            self.keybind_win.win.lift()

    def keybinds_closed(self, kb):
        self.keybind_win = None
        self.capture = None
        self.interp.clear()
        if kb is not None:
            self.cfg["settings"]["keybinds"] = kb
            rot.save_config(self.cfg)
            self.set_keybinds(kb)
        self.redraw()

    def run(self):
        self.root.mainloop()


class KeyBindDialog:
    """按键绑定：4 个位置的战技键（长按同一个键 = 终结技）、连携技键，以及开始/重新开始/暂停/后退键。"""

    def __init__(self, overlay):
        self.ov = overlay
        self.kb = json.loads(json.dumps(overlay.kb))
        self.win = tk.Toplevel(overlay.root)
        fade_in(self.win)
        self.win.title(T("按键绑定"))
        self.win.attributes("-topmost", True)
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.cancel)
        self.waiting = None
        self.build()

    def build(self):
        for w in self.win.winfo_children():
            w.destroy()
        GameHeader(self.win, T("按键绑定"), "KEY BINDING  //  SKILL . COMBO . CONTROL").pack(fill="x")
        f = ttk.Frame(self.win, padding=12)
        f.pack(fill="both", expand=True)
        rows = [(T("{0} 号位  战技 / 终结技", i + 1), ("slot", i)) for i in range(4)] + [(T("连携技（所有干员）"), ("combo", None))]
        rows += [(rot.CONTROL_NAMES[k], (k, None)) for k in rot.CONTROL_KEYS]
        for r, (label, key) in enumerate(rows, 1):
            if key[0] == "slot" and key[1] == 0:
                game_section(f, T("技能键")).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 4))
            if key[0] == "start":
                game_section(f, T("控制键")).grid(row=2 * r - 1, column=0, columnspan=2, sticky="ew", pady=(8, 2))
            r = 2 * r
            ttk.Label(f, text=label).grid(row=r, column=0, sticky="w", pady=3)
            cur = self.get(key)
            text = T("请按键…（Esc 取消）") if self.waiting == key else rot.key_label(cur["name"])
            ttk.Button(f, text=text, width=20, style="Accent.TButton" if self.waiting == key else "Key.TButton",
                       command=lambda k=key: self.wait_for(k)).grid(row=r, column=1, padx=(12, 0), pady=2)
        self.msg = ttk.Label(f, text="", foreground="#ff7a5c")
        self.msg.grid(row=40, column=0, columnspan=2, sticky="w", pady=(6, 0))
        game_footer(f).grid(row=41, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        b = ttk.Frame(f)
        b.grid(row=42, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        ttk.Button(b, text=T("恢复默认"), command=self.defaults).pack(side="left")
        ttk.Button(b, text=T("保存"), style="Accent.TButton", command=self.save).pack(side="right")
        ttk.Button(b, text=T("取消"), command=self.cancel).pack(side="right", padx=6)

    def wait_for(self, key):
        self.waiting = key
        self.ov.capture = self.on_key
        self.build()

    def on_key(self, scan, name):
        self.ov.capture = None
        key, self.waiting = self.waiting, None
        if name == "esc" or key is None:
            self.build()
            return
        name = name or str(scan)
        entry = {"scan": int(scan), "name": name.upper() if len(name) <= 3 else name.capitalize()}
        others = [self.get(k) for k in self.all_keys() if k != key]
        self.build()
        if any(k and k["scan"] == entry["scan"] for k in others):
            self.msg.config(text=T("“{0}”已经绑定给别的功能了，换一个键。", rot.key_label(entry['name'])))
            return
        if key[0] == "slot":
            self.kb["slots"][key[1]] = entry
        else:
            self.kb[key[0]] = entry
        self.build()

    def all_keys(self):
        return [("slot", i) for i in range(4)] + [("combo", None)] + [(k, None) for k in rot.CONTROL_KEYS]

    def get(self, key):
        return self.kb["slots"][key[1]] if key[0] == "slot" else self.kb.get(key[0], {"scan": -1, "name": ""})

    def defaults(self):
        self.kb = json.loads(json.dumps(rot.DEFAULT_KEYBINDS))
        self.build()

    def save(self):
        self.win.destroy()
        self.ov.keybinds_closed(self.kb)

    def cancel(self):
        self.win.destroy()
        self.ov.keybinds_closed(None)


class Editor:
    """编辑窗口：「技能轴」页排轴，「干员库」页管理干员头像与技能图。"""

    def __init__(self, overlay):
        self.THUMB = px(40)
        self.CELL = px(78)   # 排轴面板里每个技能格的宽度
        self.ICON = px(56)   # 排轴面板里技能图标大小
        self.ov = overlay
        self.cfg = json.loads(json.dumps(overlay.cfg))  # 编辑副本，保存时才生效
        self.kb = self.cfg["settings"]["keybinds"]
        self.axis_i = self.cfg["current"]
        self.op_i = 0
        self.sel = None          # 排轴面板里选中的步骤
        self.sel2 = None         # Shift+点击 选中的范围另一端（用于分组）
        self.drag = None         # 拖动中的步骤信息
        self.atk_count = None
        self.thumbs = ImageCache()
        self.win = tk.Toplevel(overlay.root)
        fade_in(self.win)
        self.win.title(T("终末地排轴工具"))
        self.win.attributes("-topmost", True)
        self.win.protocol("WM_DELETE_WINDOW", self.cancel)

        GameHeader(self.win, T("终末地排轴工具"), "ROTATION EDITOR  //  TEAM . SKILLS . TIMELINE").pack(fill="x")
        outer = ttk.Frame(self.win, padding=(8, 2, 8, 8))
        outer.pack(fill="both", expand=True)
        self.nb = ttk.Notebook(outer, style="Game.TNotebook")
        self.tabs = GameTabs(outer, self.nb, [T("技能轴"), T("干员库")])
        self.tabs.pack(fill="x", pady=(0, 6))
        self.nb.pack(fill="both", expand=True)
        self.axis_tab = ttk.Frame(self.nb, padding=8)
        self.op_tab = ttk.Frame(self.nb, padding=8)
        self.nb.add(self.axis_tab, text=T("技能轴"))
        self.nb.add(self.op_tab, text=T("干员库"))
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self.build_current_tab(), add="+")
        game_footer(outer).pack(fill="x", pady=(6, 0))
        bottom = ttk.Frame(outer)
        bottom.pack(fill="x", pady=(4, 0))
        self.save_btn = ttk.Button(bottom, text=T("保存并使用当前技能轴"), style="Accent.TButton", command=self.save)
        self.save_btn.pack(side="right")
        ttk.Button(bottom, text=T("取消"), command=self.cancel).pack(side="right", padx=6)
        if not self.cfg["operators"]:
            self.nb.select(self.op_tab)
        self.build_current_tab()
        self.win.after(300, self._lock_size)

    def _lock_size(self):
        """窗口大小固定下来，之后切换干员、切换页面时窗口不会跟着内容忽大忽小（仍可手动拖动大小）。"""
        try:
            self.win.update_idletasks()
            w = max(self.win.winfo_width(), self.win.winfo_reqwidth())
            h = max(self.win.winfo_height(), self.win.winfo_reqheight())
            self.win.geometry(f"{w}x{h}")
        except tk.TclError:
            pass

    # ---------- 通用 ----------
    def _thumb(self, path, label, color, size=None):
        img = self.thumbs.get(path, size or self.THUMB, label, color)
        self._imgs.append(img)
        return img

    def _avatar(self, op, size):
        return self._thumb(abs_asset(op.get("avatar", "")) if op else "", (rot.op_label(op["name"])[:2] if op else T("空")),
                           (90, 90, 100), size)

    def _img_button(self, parent, rel, label, color, tip, cmd):
        img = self._thumb(abs_asset(rel), label, color)
        return tk.Button(parent, image=img, text=tip, compound="top", command=cmd, width=px(84 if i18n.LANG == "zh" else 128))

    def build_current_tab(self):
        if self.nb.index(self.nb.select()) == 0:
            self.build_axis_tab()
        else:
            self.build_op_tab()

    def _new_body(self, tab):
        """先在一个还没显示的新容器里把整页建好，再一次性换上去，避免整页闪烁。"""
        body = ttk.Frame(tab)
        self._latest_body = body
        keep_imgs = getattr(self, "_imgs", [])

        def swap():
            try:
                if not body.winfo_exists() or self._latest_body is not body:
                    return  # 已经有更新的一页了
                olds = [w for w in tab.winfo_children() if w is not body]
                for w in olds:
                    w.pack_forget()
                body.pack(fill="both", expand=True)
                tab.update_idletasks()
                for w in olds:
                    w.destroy()
            except tk.TclError:
                pass
            keep_imgs.clear()
        self.win.after(1, swap)
        return body

    @property
    def axis(self):
        return self.cfg["rotations"][self.axis_i]

    # ---------- 技能轴页 ----------
    def build_axis_tab(self):
        tab = self._new_body(self.axis_tab)
        self._imgs = []
        if self.atk_count is None:
            self.atk_count = tk.IntVar(value=1)

        # 选择 / 管理技能轴
        top = self.axis_top = ttk.Frame(tab)
        top.pack(fill="x")
        ttk.Label(top, text=T("技能轴：")).pack(side="left")
        names = [r["name"] for r in self.cfg["rotations"]]
        self.axis_box = ttk.Combobox(top, values=names, state="readonly", width=24)
        self.axis_box.current(self.axis_i)
        self.axis_box.bind("<<ComboboxSelected>>", lambda e: self.select_axis(self.axis_box.current()))
        self.axis_box.pack(side="left", padx=4)
        for text, cmd in ((T("新建"), self.new_axis), (T("复制"), self.copy_axis),
                          (T("重命名"), self.rename_axis), (T("删除"), self.delete_axis)):
            ttk.Button(top, text=text, command=cmd).pack(side="left", padx=2)

        # 队伍（左侧竖排）+ 每人的技能按钮（同一行）
        body = ttk.LabelFrame(tab, text=T("// 队伍与技能"), padding=8)
        body.pack(fill="x", pady=8)
        ttk.Label(body, text=T("点头像换干员；点技能加入技能轴（插在选中的技能后面，没选中就加到末尾）"),
                  foreground=SUBTEXT, wraplength=px(760)).grid(row=5, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.team_body = body
        self.team_cells = {}
        for i in range(4):
            self.fill_slot(i)
        atk = self.atk_frame = ttk.Frame(body)
        atk.grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Label(atk, text=T("攻击提示（不检测按键）  次数：")).pack(side="left")
        ttk.Spinbox(atk, from_=1, to=rot.MAX_ATTACK_COUNT, width=4, textvariable=self.atk_count).pack(side="left")
        for t in rot.ATTACK_TYPES:
            img = self._thumb(abs_asset(self.cfg["attack_icons"].get(t, "")), rot.ATTACK_NAMES[t], TYPE_COLORS[t], px(32))
            tk.Button(atk, image=img, text=T("添加{0}", rot.ATTACK_NAMES[t]), compound="left", width=px(130), anchor="w",
                      command=lambda t=t: self.add({"type": t, "count": self._atk_count()})).pack(side="left", padx=4)

        # 排轴面板：横向图标条，可拖动排序
        strip = ttk.LabelFrame(tab, text=T("// 技能轴"), padding=6)
        strip.pack(fill="both", expand=True)
        ttk.Label(strip, text=T("拖动图标调整顺序 · 双击图标添加/修改备注 · Shift+点击选一段后点「分组」 · 滚轮左右滚动 · Delete 删除选中"),
                  foreground=SUBTEXT, wraplength=px(760)).pack(anchor="w", pady=(0, 4))
        self.strip = tk.Canvas(strip, height=self.ICON + px(84), bg=BG_HEX, highlightthickness=0, width=px(900))
        self.strip.pack(fill="x", expand=True)
        sb = ttk.Scrollbar(strip, orient="horizontal", command=self.strip.xview)
        sb.pack(fill="x")
        self.strip.config(xscrollcommand=sb.set)
        self.strip.bind("<ButtonPress-1>", self._strip_press)
        self.strip.bind("<B1-Motion>", self._strip_motion)
        self.strip.bind("<ButtonRelease-1>", self._strip_release)
        self.strip.bind("<Double-Button-1>", lambda e: self.edit_note())
        self.strip.bind("<MouseWheel>", lambda e: self.strip.xview_scroll(-1 if e.delta > 0 else 1, "units"))
        self.strip.bind("<Shift-MouseWheel>", lambda e: self.strip.xview_scroll(-1 if e.delta > 0 else 1, "units"))
        self.strip.bind("<Button-4>", lambda e: self.strip.xview_scroll(-1, "units"))
        self.strip.bind("<Button-5>", lambda e: self.strip.xview_scroll(1, "units"))
        self.win.bind("<Delete>", lambda e: self.remove())
        btns = ttk.Frame(strip)
        btns.pack(fill="x", pady=(6, 0))
        for text, cmd in ((T("← 左移"), lambda: self.move(-1)), (T("右移 →"), lambda: self.move(1)),
                          (T("删除"), self.remove), (T("备注标签"), self.edit_note),
                          (T("改攻击次数"), self.set_attack_count), (T("分组 / 组标签"), self.group_selected),
                          (T("取消分组"), self.ungroup), (T("清空"), self.clear)):
            ttk.Button(btns, text=text, command=cmd).pack(side="left", padx=2)
        self.strip_info = ttk.Label(btns, text="")
        self.strip_info.pack(side="right")
        self.refresh_list()

    def fill_slot(self, i):
        """只重建第 i 号位这一行（换干员时不必整页重建，避免闪烁）。"""
        body = self.team_body
        for w in self.team_cells.pop(i, ()):
            w.destroy()
        op = rot.find_operator(self.cfg, self.axis["team"][i]) if self.axis["team"][i] else None
        cell = ttk.Frame(body)
        cell.grid(row=i, column=0, sticky="w", pady=3)
        ttk.Label(cell, text=T("{0}号位\n[{1}]", i + 1, rot.key_label(self.kb['slots'][i]['name'])), justify="center",
                  width=6).pack(side="left")
        tk.Button(cell, image=self._avatar(op, px(48)), text=(rot.op_label(op["name"]) if op else T("点我选干员")),
                  compound="top", width=px(84), command=lambda i=i: self.choose_member(i)).pack(side="left")
        sk = ttk.Frame(body)
        sk.grid(row=i, column=1, sticky="w", padx=(10, 0))
        self.team_cells[i] = (cell, sk)
        if not op:
            return
        forms = (1, 2) if op.get("dual") else (1,)
        for f in forms:
            for j, t in enumerate(rot.SKILL_TYPES):
                step = {"slot": i, "type": t}
                if f == 2:
                    step["form"] = 2
                img = self._thumb(abs_asset(rot.skill_image(op, step)), rot.SKILL_NAMES[t], TYPE_COLORS[t], px(32))
                tag = (T("形态二·") if f == 2 else (T("形态一·") if len(forms) > 1 else ""))
                tk.Button(sk, image=img, text=f"{tag}{rot.SKILL_NAMES[t]}\n[{rot.key_hint(step, self.kb)}]",
                          compound="left", justify="left", width=px(124 if i18n.LANG == "zh" else 168), anchor="w",
                          command=lambda s=step: self.add(s)).pack(side="left", padx=2)
            if f == 1 and len(forms) > 1:
                ttk.Separator(sk, orient="vertical").pack(side="left", fill="y", padx=6)

    def _atk_count(self):
        try:
            return max(1, min(rot.MAX_ATTACK_COUNT, int(self.atk_count.get())))
        except (tk.TclError, ValueError):
            return 1

    # ---- 排轴面板绘制与拖动 ----
    def _step_icon(self, step, size):
        if rot.is_attack(step):
            return self._thumb(abs_asset(self.cfg["attack_icons"].get(step["type"], "")),
                               rot.ATTACK_NAMES[step["type"]], TYPE_COLORS[step["type"]], size)
        m = rot.team_member(self.cfg, self.axis, step["slot"])
        return self._thumb(abs_asset(rot.skill_image(m, step)), rot.SKILL_NAMES[step["type"]],
                           TYPE_COLORS[step["type"]], size)

    def sel_range(self):
        if self.sel is None:
            return None
        b = self.sel if self.sel2 is None else self.sel2
        return min(self.sel, b), max(self.sel, b)

    def refresh_list(self, select=None):
        if select is not None:
            self.sel2 = None
        if self.sel2 is not None and self.sel2 >= len(self.axis["steps"]):
            self.sel2 = None
        if select is not None:
            self.sel = select if 0 <= select < len(self.axis["steps"]) else None
        elif self.sel is not None and self.sel >= len(self.axis["steps"]):
            self.sel = None
        self.draw_strip()
        if select is not None and self.sel is not None:
            self._scroll_to(self.sel)

    def draw_strip(self, drag_x=None):
        c = self.strip
        c.delete("all")
        self._strip_imgs = []
        steps = self.axis["steps"]
        cell, icon = self.CELL, self.ICON
        top = px(40)
        rng = self.sel_range()
        if rng and rng[0] != rng[1]:  # 选中的范围
            c.create_rectangle(rng[0] * cell + 2, top - px(6), (rng[1] + 1) * cell - 2, top + icon + px(36),
                               fill="#2a2614", outline=ACCENT, dash=(4, 3))
        for a, b, label in rot.groups(steps):  # 分组括线 + 标签
            x0, x1 = a * cell + px(4), (b + 1) * cell - px(4)
            gy = px(28)
            c.create_line(x0, gy + px(6), x0, gy, x1, gy, x1, gy + px(6), fill=ACCENT, width=2)
            if label:
                f_g = tkfont.Font(family=FONT, size=9, weight="bold")
                c.create_rectangle(x0 + px(4), gy - px(9), x0 + px(10) + f_g.measure(label), gy + px(3),
                                   fill=BG_HEX, outline="")
                c.create_text(x0 + px(7), gy - px(3), anchor="w", text=label, fill=ACCENT, font=f_g)
        av_size = px(22)
        insert_at = None
        if self.drag and self.drag.get("active") and drag_x is not None:
            insert_at = max(0, min(len(steps), int(round(drag_x / cell))))
        for i, step in enumerate(steps):
            x = i * cell + (cell - icon) / 2
            cx = i * cell + cell / 2
            if self.drag and self.drag.get("active") and i == self.drag["index"]:
                c.create_rectangle(x, top, x + icon, top + icon, outline="#555", dash=(3, 3))
                continue
            img = self._step_icon(step, icon)
            self._strip_imgs.append(img)
            c.create_text(cx, px(1), anchor="n", text=str(i + 1), fill="#888", font=(FONT, 8))
            c.create_image(x, top, image=img, anchor="nw")
            if not rot.is_attack(step):
                m = rot.team_member(self.cfg, self.axis, step["slot"])
                av = self._avatar(m if m.get("id") else None, av_size)
                self._strip_imgs.append(av)
                c.create_image(x, top + icon - av_size, image=av, anchor="nw")
                if step.get("form") == 2 and m.get("dual"):
                    c.create_text(x + px(3), top + px(2), anchor="nw", text="Ⅱ", fill="#c8a0ff",
                                  font=(FONT, 9, "bold"))
            f_key = tkfont.Font(family=FONT, size=9, weight="bold")
            c.create_text(cx, top + icon + px(2), anchor="n", text=rot.key_hint(step, self.kb),
                          fill="#ffffff", font=f_key)
            if step.get("note"):
                note = step["note"]
                f_note = tkfont.Font(family=FONT, size=9)
                while len(note) > 1 and f_note.measure(note) > cell - px(4):
                    note = note[:-2] + "…"
                c.create_text(cx, top + icon + px(19), anchor="n", text=note, fill="#f5c542", font=f_note)
            if i == self.sel:
                c.create_rectangle(x - px(3), top - px(3), x + icon + px(3), top + icon + px(3),
                                   outline=ACCENT, width=px(2))
        if insert_at is not None:
            lx = insert_at * cell
            c.create_line(lx, px(10), lx, top + icon + px(30), fill=ACCENT, width=px(3))
            step = steps[self.drag["index"]]
            img = self._step_icon(step, icon - px(10))
            self._strip_imgs.append(img)
            c.create_image(drag_x - (icon - px(10)) / 2, top + px(6), image=img, anchor="nw")
        width = max(len(steps) * cell + cell, int(c.winfo_width() or px(900)))
        c.config(scrollregion=(0, 0, width, self.ICON + px(82)))
        n = len(steps)
        if hasattr(self, "strip_info"):
            rng = self.sel_range()
            if rng and rng[0] != rng[1]:
                info = T("，已选第 {0}~{1} 步", rng[0] + 1, rng[1] + 1)
            else:
                info = T("，已选第 {0} 步", self.sel + 1) if self.sel is not None else ""
            self.strip_info.config(text=T("共 {0} 步", n) + info)

    def _scroll_to(self, i):
        c = self.strip
        total = max(1, len(self.axis["steps"]) * self.CELL + self.CELL)
        left, right = c.xview()
        x0, x1 = i * self.CELL / total, (i + 1) * self.CELL / total
        if x0 < left or x1 > right:
            c.xview_moveto(max(0.0, x0 - (right - left) / 2))

    def _strip_index(self, e):
        x = self.strip.canvasx(e.x)
        i = int(x // self.CELL)
        return i if 0 <= i < len(self.axis["steps"]) else None

    def _strip_press(self, e):
        i = self._strip_index(e)
        if e.state & 0x0001 and self.sel is not None and i is not None:  # Shift+点击：选一段
            self.sel2 = i
            self.drag = None
            self.draw_strip()
            return
        self.sel = i
        self.sel2 = None
        self.drag = {"index": i, "x0": e.x, "active": False} if i is not None else None
        self.draw_strip()

    def _strip_motion(self, e):
        if not self.drag:
            return
        if not self.drag["active"] and abs(e.x - self.drag["x0"]) < 6:
            return
        self.drag["active"] = True
        w = self.strip.winfo_width()
        if e.x < 30:  # 拖到边缘时自动滚动
            self.strip.xview_scroll(-1, "units")
        elif e.x > w - 30:
            self.strip.xview_scroll(1, "units")
        self.draw_strip(drag_x=self.strip.canvasx(e.x))

    def _strip_release(self, e):
        d, self.drag = self.drag, None
        if not d or not d["active"]:
            self.draw_strip()
            return
        steps = self.axis["steps"]
        insert_at = max(0, min(len(steps), int(round(self.strip.canvasx(e.x) / self.CELL))))
        i = d["index"]
        step = steps.pop(i)
        if insert_at > i:
            insert_at -= 1
        steps.insert(insert_at, step)
        self.refresh_list(insert_at)

    # ---- 队伍 / 干员选择 ----
    def choose_member(self, slot):
        """弹出带头像的干员选择菜单。"""
        top = tk.Toplevel(self.win)
        fade_in(top)
        top.title(T("选择 {0} 号位干员", slot + 1))
        top.attributes("-topmost", True)
        top.transient(self.win)
        GameHeader(top, T("选择 {0} 号位干员", slot + 1), "SELECT OPERATOR").pack(fill="x")
        frame = ttk.Frame(top, padding=8)
        frame.pack(fill="both", expand=True)
        ops = self.cfg["operators"]
        imgs = []

        def pick(op_id):
            self.axis["team"][slot] = op_id
            top.destroy()
            self.fill_slot(slot)   # 只换这一行
            self.refresh_list()    # 技能条上的头像/图标

        cols = 8
        items = [(None, T("空位"))] + [(o, rot.op_label(o["name"])) for o in ops]
        for k, (o, name) in enumerate(items):
            img = self.thumbs.get(abs_asset(o.get("avatar", "")) if o else "", px(56),
                                  name[:2], (90, 90, 100) if o else (60, 60, 60))
            imgs.append(img)
            b = tk.Button(frame, image=img, text=name, compound="top", width=px(84),
                          command=lambda o=o: pick(o["id"] if o else None))
            if o and o["id"] == self.axis["team"][slot]:
                b.config(relief="sunken", bg=ACCENT, fg="#111111")
            b.grid(row=k // cols, column=k % cols, padx=2, pady=2)
        if not ops:
            ttk.Label(frame, text=T("干员库还是空的，先到「干员库」页添加干员。")).grid(row=1, column=0, columnspan=cols)
        top._imgs = imgs

    def select_axis(self, i):
        self.axis_i = i
        self.sel = None
        self.build_axis_tab()

    def _ask_name(self, title, initial=""):
        name = simpledialog.askstring(title, T("技能轴名称："), initialvalue=initial, parent=self.win)
        return name.strip() if name and name.strip() else None

    def new_axis(self):
        name = self._ask_name(T("新建技能轴"))
        if name:
            new = rot.blank_rotation(name)
            new["team"] = list(self.axis["team"])  # 默认沿用当前队伍
            self.cfg["rotations"].append(new)
            self.select_axis(len(self.cfg["rotations"]) - 1)

    def copy_axis(self):
        name = self._ask_name(T("复制技能轴"), self.axis["name"] + T(" 副本"))
        if name:
            new = json.loads(json.dumps(self.axis))
            new["name"] = name
            self.cfg["rotations"].append(new)
            self.select_axis(len(self.cfg["rotations"]) - 1)

    def rename_axis(self):
        name = self._ask_name(T("重命名技能轴"), self.axis["name"])
        if name:
            self.axis["name"] = name
            self.build_axis_tab()

    def delete_axis(self):
        if len(self.cfg["rotations"]) == 1:
            messagebox.showinfo(T("删除"), T("至少要保留一个技能轴"), parent=self.win)
            return
        if messagebox.askyesno(T("删除"), T("确定删除技能轴「{0}」？", self.axis['name']), parent=self.win):
            del self.cfg["rotations"][self.axis_i]
            if self.cfg["current"] >= len(self.cfg["rotations"]):
                self.cfg["current"] = 0
            self.select_axis(max(0, self.axis_i - 1))

    # ---- 步骤编辑 ----
    def selected(self):
        return self.sel

    def add(self, step):
        i = self.selected()
        pos = len(self.axis["steps"]) if i is None else i + 1
        self.axis["steps"].insert(pos, dict(step))
        self.refresh_list(pos if i is not None else None)
        self._scroll_to(pos)

    def move(self, d):
        i = self.selected()
        r = self.axis["steps"]
        if i is None or not (0 <= i + d < len(r)):
            return
        r[i], r[i + d] = r[i + d], r[i]
        self.refresh_list(i + d)

    def remove(self):
        i = self.selected()
        if i is not None:
            del self.axis["steps"][i]
            self.refresh_list(min(i, len(self.axis["steps"]) - 1))

    def clear(self):
        if messagebox.askyesno(T("清空"), T("确定清空这个技能轴的所有步骤？"), parent=self.win):
            self.axis["steps"].clear()
            self.sel = None
            self.refresh_list()

    def edit_note(self):
        """给选中的步骤添加/修改备注标签（显示在悬浮栏上），留空则删除。"""
        i = self.selected()
        if i is None:
            messagebox.showinfo(T("备注标签"), T("先在技能轴里点选一个技能"), parent=self.win)
            return
        step = self.axis["steps"][i]
        text = simpledialog.askstring(T("备注标签"), T("备注（显示在悬浮栏上，留空删除）："),
                                      initialvalue=step.get("note", ""), parent=self.win)
        if text is None:
            return
        text = text.strip()[:40]
        if text:
            step["note"] = text
        else:
            step.pop("note", None)
        self.refresh_list(i)

    def _group_run(self, i):
        for a, b, label in rot.groups(self.axis["steps"]):
            if a <= i <= b:
                return a, b, label
        return None

    def group_selected(self):
        """把选中的一段连续技能分成一组并加标签；只选中一个已分组的技能时，修改这组的标签。"""
        rng = self.sel_range()
        if rng is None:
            messagebox.showinfo(T("分组"), T("先点选第一个技能，再按住 Shift 点最后一个技能，选中一段。"), parent=self.win)
            return
        steps = self.axis["steps"]
        a, b = rng
        run = self._group_run(a) if a == b else None
        if run:
            a, b, old = run
        else:
            old = ""
        label = simpledialog.askstring(T("分组标签"), T("第 {0}~{1} 步的组标签（显示在悬浮栏上）：", a + 1, b + 1),
                                       initialvalue=old, parent=self.win)
        if label is None:
            return
        gid = run and steps[a].get("gid") or (max([st.get("gid", 0) for st in steps] + [0]) + 1)
        for k in range(a, b + 1):
            steps[k]["gid"] = gid
            steps[k]["group"] = label.strip()[:20]
        self.draw_strip()

    def ungroup(self):
        rng = self.sel_range()
        if rng is None:
            return
        a, b = rng
        if a == b:
            run = self._group_run(a)
            if run:
                a, b = run[0], run[1]
        for k in range(a, b + 1):
            self.axis["steps"][k].pop("gid", None)
            self.axis["steps"][k].pop("group", None)
        self.draw_strip()

    def set_attack_count(self):
        """把选中的攻击步骤的次数改成“次数”框里的值。"""
        i = self.selected()
        if i is None or not rot.is_attack(self.axis["steps"][i]):
            messagebox.showinfo(T("改攻击次数"), T("先在技能轴里点选一个轻击/重击/跳跃攻击步骤，\n再在“次数”框里填好次数"),
                                parent=self.win)
            return
        self.axis["steps"][i]["count"] = self._atk_count()
        self.refresh_list(i)

    # ---------- 干员库页 ----------
    def build_op_tab(self):
        tab = self._new_body(self.op_tab)
        self._imgs = []
        ops = self.cfg["operators"]

        left = ttk.Frame(tab)
        left.pack(side="left", fill="y")
        ttk.Label(left, text=T("干员列表")).pack(anchor="w")
        style = ttk.Style(self.win)
        style.configure("Ops.Treeview", rowheight=px(40))
        lf = ttk.Frame(left)
        lf.pack(fill="y", expand=True)
        self.op_list = ttk.Treeview(lf, show="tree", selectmode="browse", height=10, style="Ops.Treeview")
        self.op_list.column("#0", width=px(200))
        self.op_list.pack(side="left", fill="y", expand=True)
        vsb = ttk.Scrollbar(lf, orient="vertical", command=self.op_list.yview)
        vsb.pack(side="left", fill="y")
        self.op_list.config(yscrollcommand=vsb.set)
        for k, o in enumerate(ops):
            self.op_list.insert("", "end", iid=str(k), image=self._avatar(o, px(34)),
                                text="  " + rot.op_label(o["name"]) + (T("（双形态）") if o.get("dual") else ""))
        if ops:
            self.op_i = min(self.op_i, len(ops) - 1)
            self.op_list.selection_set(str(self.op_i))
            self.op_list.see(str(self.op_i))
        self.op_list.bind("<<TreeviewSelect>>", self._op_selected)
        row = self.op_row = ttk.Frame(left)
        row.pack(fill="x", pady=4)
        ttk.Button(row, text=T("新增干员"), command=self.add_operator).pack(side="left")
        ttk.Button(row, text=T("删除"), command=self.delete_operator).pack(side="left", padx=4)
        self.fz_btn = ttk.Button(left, text=T("从 fz.wiki 导入干员图标"), command=self.import_fz)
        self.fz_btn.pack(fill="x", pady=(4, 0))
        self.fz_status = ttk.Label(left, text="", foreground=SUBTEXT)
        self.fz_status.pack(anchor="w")
        self.op_save_btn = ttk.Button(left, text=T("保存干员库"), style="Accent.TButton", command=self.save_operators)
        self.op_save_btn.pack(fill="x", pady=(6, 0))
        self.op_saved = ttk.Label(left, text="", foreground="#7bd88f")
        self.op_saved.pack(anchor="w")
        atk = ttk.LabelFrame(left, text=T("// 攻击图标（所有干员通用）"), padding=4)
        atk.pack(fill="x", pady=(8, 0))
        for k, t in enumerate(rot.ATTACK_TYPES):
            self._img_button(atk, self.cfg["attack_icons"].get(t, ""), rot.ATTACK_NAMES[t], TYPE_COLORS[t],
                             T("上传{0}", rot.ATTACK_NAMES[t]), lambda t=t: self.upload_attack(t)).grid(row=0, column=k, padx=2)

        self.op_right = ttk.LabelFrame(tab, text=T("// 干员资料"), padding=10)
        self.op_right.pack(side="left", fill="both", expand=True, padx=(10, 0))
        self.op_layout = None
        self.refresh_op_detail()

    def refresh_op_detail(self):
        """刷新右侧干员资料。版式（单/双形态）不变时只换图片和文字，不重建控件，避免闪烁。"""
        right, ops = self.op_right, self.cfg["operators"]
        if not ops:
            for w in right.winfo_children():
                w.destroy()
            self.op_layout = None
            ttk.Label(right, text=T("还没有干员，点左下「新增干员」或「从 fz.wiki 导入」开始。")).pack()
            return
        o = ops[self.op_i]
        forms = (1, 2) if o.get("dual") else (1,)
        if self.op_layout != forms:
            for w in right.winfo_children():
                w.destroy()
            self.op_layout = forms
            r0 = ttk.Frame(right)
            r0.grid(row=0, column=0, columnspan=3, sticky="w")
            ttk.Label(r0, text=T("名字：")).pack(side="left")
            self.op_name = tk.StringVar()
            e = ttk.Entry(r0, textvariable=self.op_name, width=16)
            e.pack(side="left")
            e.bind("<FocusOut>", lambda ev: self._apply_op_name())
            e.bind("<Return>", lambda ev: self._apply_op_name())
            self.op_dual = tk.BooleanVar()
            ttk.Checkbutton(r0, text=T("双形态（有两套技能组）"), variable=self.op_dual,
                            command=self._toggle_dual).pack(side="left", padx=12)
            self.op_btns = {}
            self.op_btns["avatar"] = self._img_button(right, "", "", (90, 90, 100), T("上传头像"),
                                                      lambda: self.upload("avatar", 1))
            self.op_btns["avatar"].grid(row=1, column=0, pady=8, sticky="w")
            for f in forms:
                ttk.Label(right, text=(T("形态一技能") if len(forms) > 1 else T("技能")) if f == 1 else T("形态二技能")
                          ).grid(row=2, column=f - 1, sticky="w")
                for j, t in enumerate(rot.SKILL_TYPES):
                    b = self._img_button(right, "", rot.SKILL_NAMES[t], TYPE_COLORS[t],
                                         T("上传{0}", rot.SKILL_NAMES[t]), lambda t=t, f=f: self.upload(t, f))
                    b.grid(row=3 + j, column=f - 1, padx=(0, 8), pady=2, sticky="w")
                    self.op_btns[(f, t)] = b
        self.op_name.set(o["name"])
        self.op_dual.set(bool(o.get("dual")))
        self.op_btns["avatar"].config(image=self._thumb(abs_asset(o.get("avatar", "")), rot.op_label(o["name"])[:2], (90, 90, 100)))
        for f in forms:
            skills = o["skills"] if f == 1 else o["skills2"]
            for t in rot.SKILL_TYPES:
                self.op_btns[(f, t)].config(
                    image=self._thumb(abs_asset(skills.get(t, "")), rot.SKILL_NAMES[t], TYPE_COLORS[t]))

    def refresh_op_row(self, k):
        """更新左侧列表里第 k 个干员的头像和名字。"""
        o = self.cfg["operators"][k]
        if self.op_list.exists(str(k)):
            self.op_list.item(str(k), image=self._avatar(o, px(34)),
                              text="  " + rot.op_label(o["name"]) + (T("（双形态）") if o.get("dual") else ""))

    def save_operators(self):
        """单独保存干员库，立即生效（技能轴的改动仍需点下方的保存）。"""
        self._apply_op_name(rebuild=False)
        self.ov.save_operators(self.cfg["operators"], self.cfg["attack_icons"])
        self.op_saved.config(text=T("已保存（{0}）", time.strftime('%H:%M:%S')))

    def _op_selected(self, e):
        sel = self.op_list.selection()
        if sel and int(sel[0]) != self.op_i:
            self._apply_op_name(rebuild=False)
            self.op_i = int(sel[0])
            self.refresh_op_detail()

    def _apply_op_name(self, rebuild=True):
        ops = self.cfg["operators"]
        if not ops or not hasattr(self, "op_name"):
            return
        try:
            name = self.op_name.get().strip()
        except tk.TclError:
            return
        if name and name != ops[self.op_i]["name"]:
            ops[self.op_i]["name"] = name
            self.refresh_op_row(self.op_i)

    def _toggle_dual(self):
        self._apply_op_name(rebuild=False)
        self.cfg["operators"][self.op_i]["dual"] = self.op_dual.get()
        self.refresh_op_row(self.op_i)
        self.refresh_op_detail()

    def add_operator(self):
        name = simpledialog.askstring(T("新增干员"), T("干员名字："), parent=self.win)
        if not name or not name.strip():
            return
        self._apply_op_name(rebuild=False)
        self.cfg["operators"].append(rot.blank_operator(rot.new_operator_id(self.cfg), name.strip()))
        self.op_i = len(self.cfg["operators"]) - 1
        self.build_op_tab()

    def delete_operator(self):
        ops = self.cfg["operators"]
        if not ops:
            return
        o = ops[self.op_i]
        used = [r["name"] for r in self.cfg["rotations"] if o["id"] in r["team"]]
        msg = T("确定删除干员「{0}」？", rot.op_label(o['name']))
        if used:
            msg += T("\n以下技能轴里的这个位置会变成空位：") + T("、").join(used)
        if not messagebox.askyesno(T("删除干员"), msg, parent=self.win):
            return
        for r in self.cfg["rotations"]:
            r["team"] = [None if t == o["id"] else t for t in r["team"]]
        del ops[self.op_i]
        self.op_i = max(0, self.op_i - 1)
        self.build_op_tab()

    # ---------- 从 fz.wiki 导入 ----------
    def import_fz(self):
        """下载 fz_operators.json 里列出的头像和技能图，合并进干员库（不覆盖你自己上传的图）。"""
        import fz_import
        try:
            data = fz_import.load_data()
        except Exception as e:
            messagebox.showerror(T("导入"), T("读取 fz_operators.json 失败：{0}", e), parent=self.win)
            return
        n = len(data["operators"])
        if not messagebox.askyesno(
                T("从 fz.wiki 导入"),
                T("将下载 {0} 名干员的头像和技能图标（来源：fz.wiki），并加入干员库。\n已有的同名干员只补空着的图片，你上传过的不会被覆盖。\n\n继续？", n),
                parent=self.win):
            return
        self._apply_op_name(rebuild=False)
        self.fz_btn.config(state="disabled")
        result = {}

        def progress(k, total):
            result["p"] = (k, total)

        def work():
            try:
                result["r"] = fz_import.download_all(data, data_dir(), progress)
            except Exception as e:
                result["r"] = ({}, [("*", str(e))])

        threading.Thread(target=work, daemon=True).start()

        def poll():
            try:
                _poll()
            except tk.TclError:  # 编辑窗口已关闭
                pass

        def _poll():
            if "r" not in result:
                k, total = result.get("p", (0, 0))
                self.fz_status.config(text=T("下载中 {0}/{1}…", k, total))
                self.win.after(200, poll)
                return
            files, failed = result["r"]
            replace_attack = False
            if fz_import.user_attack_icons(self.cfg, data):
                replace_attack = messagebox.askyesno(
                    T("从 fz.wiki 导入"), T("要把你上传的轻击 / 重击 / 跳跃攻击图标换成 wiki 的图标吗？\n（轻击 = 洛茜普通攻击，重击 = 小刻普通攻击，跳跃攻击 = 大潘终结技）"),
                    parent=self.win)
            added, filled = fz_import.merge(self.cfg, data, files, replace_attack)
            self.ov.save_operators(self.cfg["operators"], self.cfg["attack_icons"])
            self.thumbs.clear()
            self.build_op_tab()
            msg = T("新增干员 {0} 名，补全图片 {1} 名。干员库已保存。", len(added), len(filled))
            if failed:
                msg += T("\n有 {0} 张图片下载失败（网络问题），可以稍后再点一次导入补上。", len(failed))
            messagebox.showinfo(T("导入完成"), msg, parent=self.win)

        poll()

    def _pick_image(self):
        return filedialog.askopenfilename(parent=self.win, title=T("选择图片"),
                                          filetypes=[(T("图片"), "*.png *.jpg *.jpeg *.webp *.bmp *.gif")])

    def _copy_asset(self, path, name):
        os.makedirs(os.path.join(data_dir(), "assets"), exist_ok=True)
        rel = f"assets/{name}_{int(time.time() * 1000)}{os.path.splitext(path)[1].lower()}"
        shutil.copyfile(path, abs_asset(rel))
        return rel

    def upload_attack(self, kind):
        path = self._pick_image()
        if not path:
            return
        self._apply_op_name(rebuild=False)
        self.cfg["attack_icons"][kind] = self._copy_asset(path, f"attack_{kind}")
        self.thumbs.clear()
        self.build_op_tab()

    def upload(self, kind, form):
        path = self._pick_image()
        if not path:
            return
        self._apply_op_name(rebuild=False)
        o = self.cfg["operators"][self.op_i]
        rel = self._copy_asset(path, f"{o['id']}_{kind}{'2' if form == 2 else ''}")
        if kind == "avatar":
            o["avatar"] = rel
        else:
            o["skills" if form == 1 else "skills2"][kind] = rel
        self.refresh_op_row(self.op_i)
        self.refresh_op_detail()

    # ---------- 保存 ----------
    def save(self):
        if self.nb.index(self.nb.select()) == 1:
            self._apply_op_name(rebuild=False)
        self.cfg["current"] = self.axis_i
        self.win.destroy()
        self.ov.editor_closed(self.cfg)

    def cancel(self):
        self.win.destroy()
        self.ov.editor_closed(None)


def is_admin():
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


class UpdateDialog:
    """发现新版本时的弹窗：显示版本号和更新内容，可以立即更新 / 以后再说 / 跳过这个版本。
    更新时显示下载进度，完成后自动重启。"""

    def __init__(self, ov, info):
        self.ov, self.info = ov, info
        self.win = tk.Toplevel(ov.root)
        self.win.title(T("发现新版本"))
        self.win.attributes("-topmost", True)
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.later)
        fade_in(self.win)
        GameHeader(self.win, T("发现新版本"), "UPDATE AVAILABLE  //  CHANGELOG").pack(fill="x")
        f = ttk.Frame(self.win, padding=(14, 8, 14, 12))
        f.pack(fill="both", expand=True)
        row = ttk.Frame(f)
        row.pack(fill="x")
        ttk.Label(row, text=f"v{VERSION}", foreground=SUBTEXT, font=(FONT, -px(15), "bold")).pack(side="left")
        ttk.Label(row, text="  →  ", foreground=SUBTEXT, font=(FONT, -px(15), "bold")).pack(side="left")
        ttk.Label(row, text=f"v{info['version']}", foreground=ACCENT, font=(FONT, -px(20), "bold")).pack(side="left")
        if info.get("title") and info["title"].lstrip("vV") != info["version"]:
            ttk.Label(f, text=info["title"], font=(FONT, -px(14), "bold")).pack(anchor="w", pady=(4, 0))
        game_section(f, T("更新内容")).pack(fill="x", pady=(10, 4))
        box = tk.Text(f, width=56, height=12, wrap="word", bg="#121317", fg=TEXT, relief="flat", bd=0,
                      font=(FONT, -px(13)), padx=px(10), pady=px(8), highlightthickness=1,
                      highlightbackground=LINE, insertbackground=TEXT)
        box.insert("1.0", self._pretty(info.get("notes") or T("（这个版本没有写更新说明）")))
        box.config(state="disabled")
        box.pack(fill="both", expand=True)
        size = info.get("size") or 0
        ttk.Label(f, text=T("只会替换程序文件，你的技能轴、干员库和图片（data 文件夹）不会被改动。")
                          + (T("  更新包 {0:.1f} MB", size / 1024 / 1024) if size else ""),
                  foreground=SUBTEXT, wraplength=px(460), justify="left").pack(anchor="w", pady=(8, 0))
        self.bar = tk.Canvas(f, height=px(34), bg=PANEL, highlightthickness=0)
        self.bar.pack(fill="x", pady=(8, 0))
        self.progress = None
        self.status = ""
        game_footer(f).pack(fill="x", pady=(6, 0))
        b = ttk.Frame(f)
        b.pack(fill="x", pady=(6, 0))
        self.skip_btn = ttk.Button(b, text=T("跳过这个版本"), command=self.skip)
        self.skip_btn.pack(side="left")
        self.go_btn = ttk.Button(b, text=T("立即更新"), style="Accent.TButton", command=self.start)
        self.go_btn.pack(side="right")
        self.later_btn = ttk.Button(b, text=T("以后再说"), command=self.later)
        self.later_btn.pack(side="right", padx=6)
        self.busy = False
        self.draw_bar()

    @staticmethod
    def _pretty(md):
        """把 GitHub 的 Markdown 更新说明简单整理成纯文本。"""
        out = []
        for line in md.replace("\r", "").split("\n"):
            t = line.strip()
            if t.startswith("#"):
                t = "【" + t.lstrip("#").strip() + "】"
            elif t[:2] in ("- ", "* ", "+ "):
                t = "· " + t[2:]
            out.append(t.replace("**", "").replace("`", ""))
        return "\n".join(out).strip()

    def draw_bar(self):
        c = self.bar
        c.delete("all")
        W = max(c.winfo_width(), px(460))
        h = px(6)
        y = px(24)
        c.create_rectangle(0, y - h / 2, W, y + h / 2, fill="#2a2d33", outline="")
        if self.progress is not None:
            x = W * max(0.0, min(1.0, self.progress))
            c.create_rectangle(0, y - h / 2, x, y + h / 2, fill=ACCENT, outline="")
            d = px(6)
            c.create_polygon(x - d, y, x, y - d, x + d, y, x, y + d, fill="#ffffff", outline=ACCENT)
        if self.status:
            c.create_text(W, y - px(9), anchor="se", text=self.status, fill=ACCENT, font=(FONT, -px(11), "bold"))

    def later(self):
        if self.busy:
            return
        self.close()

    def skip(self):
        if self.busy:
            return
        self.ov.skip_version(self.info["version"])
        self.close()

    def close(self):
        self.ov.update_win = None
        try:
            self.win.destroy()
        except tk.TclError:
            pass

    def start(self):
        if self.busy:
            return
        self.busy = True
        for w in (self.go_btn, self.later_btn, self.skip_btn):
            w.config(state="disabled")
        self.progress, self.status = 0.0, T("正在下载…")
        self.draw_bar()
        state = {"done": 0, "total": self.info.get("size") or 0}

        def work():
            try:
                blob = updater.download(self.info["url"],
                                        progress=lambda d, t: state.update(done=d, total=t or state["total"]))
                state["status"] = T("正在安装…")
                state["n"] = updater.apply_update(blob)
            except Exception as e:
                state["error"] = e

        th = threading.Thread(target=work, daemon=True)
        th.start()

        def poll():
            try:
                if not self.win.winfo_exists():
                    return
            except tk.TclError:
                return
            if state["total"]:
                self.progress = state["done"] / state["total"]
            if state.get("status"):
                self.status = state["status"]
            if not th.is_alive():
                if "error" in state:
                    self.busy = False
                    self.status = T("更新失败")
                    self.progress = None
                    self.draw_bar()
                    for w in (self.go_btn, self.later_btn, self.skip_btn):
                        w.config(state="normal")
                    messagebox.showerror(T("更新失败"), T("{0}\n\n可以稍后再试，或者去 GitHub 页面手动下载：\n{1}", state['error'], self.info.get('page', '')), parent=self.win)
                    return
                self.progress, self.status = 1.0, T("更新完成，正在重启…")
                self.draw_bar()
                self.win.after(800, self.ov.restart_after_update)
                return
            self.status = self.status if state.get("status") else (
                T("正在下载… {0:.1f} MB", state['done'] / 1024 / 1024) if state["done"] else T("正在下载…"))
            self.draw_bar()
            self.win.after(FRAME_MS * 3, poll)
        poll()


class Highlight:
    """教程里的高亮框：一个透明的置顶窗口盖在目标上，画黄色描边 + 四角括线（括线一张一缩地呼吸），
    透明的地方鼠标可以直接点穿到下面的按钮。"""

    KEY = "#010203"  # 透明色

    def __init__(self, root):
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=self.KEY)
        if sys.platform == "win32":
            try:
                self.win.attributes("-transparentcolor", self.KEY)
            except tk.TclError:
                pass
        self.c = tk.Canvas(self.win, bg=self.KEY, highlightthickness=0)
        self.c.pack(fill="both", expand=True)
        self.win.withdraw()  # 第一次要高亮时才显示；之后不用时挪到屏幕外（不反复隐藏/显示，免得抢焦点）
        self.shown = False
        self.rect = None
        self.m = px(14)
        self.t0 = time.monotonic()
        root.after(100, self._no_activate)

    def _no_activate(self):
        if sys.platform != "win32":
            return
        try:
            import ctypes
            user32 = ctypes.windll.user32
            hwnd = user32.GetParent(self.win.winfo_id()) or self.win.winfo_id()
            style = user32.GetWindowLongW(hwnd, -20)
            user32.SetWindowLongW(hwnd, -20, style | 0x08000000 | 0x00000080)
        except Exception:
            pass

    def _move(self, x, y, w, h):
        """移动并改大小。Windows 上直接用 SetWindowPos（Tk 对无边框窗口同时改大小和位置时，位置有时不生效）。"""
        self.win.geometry(f"{w}x{h}")
        self.win.geometry(f"+{x}+{y}")
        if sys.platform == "win32" and self.shown:
            try:
                import ctypes
                user32 = ctypes.windll.user32
                hwnd = user32.GetParent(self.win.winfo_id()) or self.win.winfo_id()
                # HWND_TOPMOST=-1, SWP_NOACTIVATE=0x10
                user32.SetWindowPos(hwnd, -1, int(x), int(y), int(w), int(h), 0x10)
            except Exception:
                pass

    def show(self, rect):
        if rect is None:
            if self.rect is not None:
                self._move(-50, -50, 1, 1)
                self.c.delete("all")
            self.rect = None
            return
        import math
        m = self.m
        x0, y0, x1, y1 = (int(v) for v in rect)
        W, H = x1 - x0 + 2 * m, y1 - y0 + 2 * m
        if self.rect != rect:
            self._move(x0 - m, y0 - m, W, H)
            if not self.shown:
                self.win.deiconify()
                self.shown = True
                self.win.after(50, self._no_activate)
                self.win.after(60, lambda r=rect: self._resync(r))
            self.win.lift()  # 目标换了才提一下层，盖在排轴窗口上面
            self.t0 = time.monotonic()
        else:  # 实际位置和目标对不上（被系统挪了、目标窗口在拖动）：拉回来
            try:
                if (self.win.winfo_rootx(), self.win.winfo_rooty()) != (x0 - m, y0 - m):
                    self._move(x0 - m, y0 - m, W, H)
            except tk.TclError:
                pass
        self.rect = rect
        c = self.c
        c.delete("all")
        now = time.monotonic() - self.t0
        p = 0.5 + 0.5 * math.sin(now * 5)
        col = mix(ACCENT, "#fff6c0", p)
        bw = px(3)
        g = m - px(5) - px(4) * p  # 括线离目标的距离，一张一缩
        intro = 1 - ease(now / 0.35)  # 刚出现时从外向内收拢
        g += px(10) * intro
        g = max(bw, min(m - bw, g))
        # 细描边
        c.create_rectangle(m - px(4), m - px(4), W - m + px(4), H - m + px(4), outline=col, width=max(1, px(2)))
        # 四角括线
        L = max(px(14), min(W, H) // 5)
        for (cx, cy, dx, dy) in ((m - g, m - g, 1, 1), (W - m + g, m - g, -1, 1),
                                 (m - g, H - m + g, 1, -1), (W - m + g, H - m + g, -1, -1)):
            c.create_line(cx + dx * L, cy, cx, cy, cx, cy + dy * L, fill=ACCENT, width=bw, capstyle="projecting")
        d = px(5)  # 右上角橙色小菱形
        mx, my = W - m + g, m - g
        c.create_polygon(mx - d, my, mx, my - d, mx + d, my, mx, my + d, fill=MARK, outline="")

    def _resync(self, rect):
        """第一次显示后再按目标位置摆一次（刚显示出来时位置可能没对上）。"""
        if self.rect == rect:
            x0, y0, x1, y1 = (int(v) for v in rect)
            m = self.m
            self._move(x0 - m, y0 - m, x1 - x0 + 2 * m, y1 - y0 + 2 * m)

    def destroy(self):
        try:
            self.win.destroy()
        except tk.TclError:
            pass


class Tutorial:
    """互动式新手教程：一步一步讲，黄框框出要看/要点的位置；有些步骤要亲手操作一次，做到了自动打勾进入下一步。"""

    def __init__(self, ov):
        self.ov = ov
        self.i = 0
        self.steps = self._steps()
        self.win = tk.Toplevel(ov.root)
        self.win.title(T("新手教程"))
        self.win.attributes("-topmost", True)
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", lambda: self.close(False))
        fade_in(self.win)
        GameHeader(self.win, T("新手教程"), "TUTORIAL  //  STEP BY STEP").pack(fill="x")
        f = ttk.Frame(self.win, padding=(14, 6, 14, 10))
        f.pack(fill="both", expand=True)
        self.prog = tk.Canvas(f, height=px(14), bg=PANEL, highlightthickness=0, width=px(420))
        self.prog.pack(fill="x")
        self.title = ttk.Label(f, text="", font=(FONT, -px(17), "bold"), foreground="#ffffff")
        self.title.pack(anchor="w", pady=(8, 4))
        self.body = ttk.Label(f, text="", wraplength=px(420), justify="left", font=(FONT, -px(13)))
        self.body.pack(anchor="w", fill="x")
        self.task = tk.Canvas(f, height=px(30), bg=PANEL, highlightthickness=0, width=px(420))
        self.task.pack(fill="x", pady=(10, 0))
        game_footer(f).pack(fill="x", pady=(10, 0))
        b = ttk.Frame(f)
        b.pack(fill="x", pady=(6, 0))
        ttk.Button(b, text=T("跳过教程"), command=lambda: self.close(False)).pack(side="left")
        self.next_btn = ttk.Button(b, text=T("下一步"), style="Accent.TButton", command=self.next)
        self.next_btn.pack(side="right")
        self.prev_btn = ttk.Button(b, text=T("上一步"), command=self.prev)
        self.prev_btn.pack(side="right", padx=6)
        self.hl = Highlight(ov.root)
        self.done_at = None
        self.alive = True
        self.go(0)
        self.win.after(FRAME_MS, self.loop)

    # ---------- 目标位置 ----------
    def _w(self, w):
        try:
            if w is not None and w.winfo_exists() and w.winfo_ismapped():
                x, y = w.winfo_rootx(), w.winfo_rooty()
                return (x, y, x + w.winfo_width(), y + w.winfo_height())
        except tk.TclError:
            pass
        return None

    def _ed(self, name):
        e = self.ov.editor
        return self._w(getattr(e, name, None)) if e else None

    def _btn(self, act):
        ov = self.ov
        for x0, y0, x1, y1, a in ov.buttons:
            if a == act:
                rx, ry = ov.root.winfo_rootx(), ov.root.winfo_rooty()
                return (rx + x0, ry + y0, rx + x1, ry + y1)
        return None

    def _bar(self, body_only=False):
        ov = self.ov
        rx, ry = ov.root.winfo_rootx(), ov.root.winfo_rooty()
        top = ov.tb_h if body_only else 0
        return (rx, ry + top, rx + ov.win_w, ry + ov.win_h)

    def _toolbar(self):
        ov = self.ov
        rx, ry = ov.root.winfo_rootx(), ov.root.winfo_rooty()
        return (rx, ry, rx + ov.win_w, ry + ov.tb_h)

    def _unlock(self):
        if self.ov.locked:
            self.ov.toggle_lock()

    def _editor(self, tab=None):
        ov = self.ov
        if ov.editor is None:
            ov.open_editor()
        if tab is not None:
            try:
                ov.editor.nb.select(tab)
            except (tk.TclError, AttributeError):
                pass

    def _close_editor(self):
        if self.ov.editor is not None:
            self.ov.editor.cancel()

    def _start_pos(self):
        r = self.ov.rotation
        self._pos0 = (r.cycle, r.index)

    def _advanced(self):
        r = self.ov.rotation
        return not self.ov.paused and r.steps and (r.cycle, r.index) != getattr(self, "_pos0", None)

    def _steps(self):
        ov = self.ov
        k = lambda name: ov.key_name(name) or T("未设置")
        slots = lambda: "/".join(rot.key_label(s["name"]) for s in ov.kb["slots"])
        return [
            dict(title=T("欢迎使用终末地排轴工具"),
                 text=T("这是一个悬浮在游戏上方的技能轴提示条：你事先排好一套技能顺序，"
                      "打游戏时它会告诉你下一个该放什么，你按对了键就自动跳到下一个。\n\n"
                      "程序只监听键盘和鼠标按键，不读取、不修改游戏。\n\n"
                      "接下来大约 3 分钟，带你从添加干员到实际用起来走一遍。可以随时点「跳过教程」，"
                      "之后在右键菜单或工具栏「教程」里重新打开。"),
                 target=lambda: self._bar()),
            dict(title=T("悬浮条和工具栏"),
                 text=T("黄框里就是悬浮条。最上面一排是工具栏：\n"
                      "· 按住悬浮条空白处拖动可以移动位置\n"
                      "· 拖右下角的斜线可以改大小（高度决定图标大小，宽度决定能看到几个技能）\n"
                      "· 按住 Ctrl 滚动鼠标滚轮可以整体缩放\n"
                      "· 「自动拉伸并居中」：一键铺满当前屏幕宽度并居中\n"
                      "· 右键悬浮条也能打开同样的菜单"),
                 target=self._toolbar, enter=self._unlock),
            dict(title=T("第一步：打开排轴工具"),
                 text=T("所有的排轴都在「排轴工具」窗口里完成。"),
                 task=T("点一下工具栏上的「编辑」"), wait=lambda: ov.editor is not None,
                 target=lambda: self._btn("edit"), enter=self._unlock, auto=lambda: ov.open_editor()),
            dict(title=T("干员库：先准备干员"),
                 text=T("排轴前要先有干员。切到「干员库」页：\n"
                      "· 「新增干员」：添加一个干员，名字自己填\n"
                      "· 「删除」：删掉左边列表里选中的干员\n"
                      "· 左边列表里点一个干员，就能在右边改他的资料"),
                 target=lambda: self._ed("op_row"), enter=lambda: self._editor(1)),
            dict(title=T("干员资料：头像和技能图"),
                 text=T("右边是选中干员的资料：\n"
                      "· 点头像格可以上传头像图片\n"
                      "· 战技、连携技、终结技各点一下上传对应的技能图标\n"
                      "· 勾上「双形态」可以再给第二种形态配一套技能（同样的按键）\n"
                      "图片支持 png / jpg，透明背景也可以。"),
                 target=lambda: self._ed("op_right"), enter=lambda: self._editor(1)),
            dict(title=T("记得保存干员库"),
                 text=T("改完干员资料后点「保存干员库」，干员库就单独保存好了，"
                      "不用等排完轴再保存，以后所有技能轴都能用这些干员。"),
                 target=lambda: self._ed("op_save_btn"), enter=lambda: self._editor(1)),
            dict(title=T("组队：选 4 个干员"),
                 text=T("回到「技能轴」页。左边 4 行是队伍的 1~4 号位，顺序要和游戏里的队伍顺序一致。\n· 点某一行的头像，从弹出的列表里选干员\n· 按键规则：战技 = 点按该号位的键（{0}）；终结技 = 长按同一个键，或 Alt+该键；连携技 = {1}（所有干员一样）", slots(), rot.key_label(ov.kb['combo']['name'])),
                 target=lambda: self._ed("team_body"), enter=lambda: self._editor(0)),
            dict(title=T("把技能加进技能轴"),
                 text=T("每行头像右边是这个干员的战技、连携技、终结技图标。点一下，这个技能就加到下面的技能轴里：\n"
                      "· 技能轴里选中了某个技能时，新技能插在它后面\n"
                      "· 没选中时加到最后\n"
                      "按游戏里的出手顺序依次点就行。"),
                 target=lambda: self._ed("team_body"), enter=lambda: self._editor(0)),
            dict(title=T("攻击提示（轻击 / 重击 / 跳跃攻击）"),
                 text=T("这一排可以往技能轴里插入「攻击提示」，比如“先普攻 3 下再放战技”。\n"
                      "先在「次数」里填好次数，再点要加的攻击。\n"
                      "攻击提示只是提醒，不检测按键：你按下后面那个技能的键时，会自动跳过它。"),
                 target=lambda: self._ed("atk_frame"), enter=lambda: self._editor(0)),
            dict(title=T("技能轴：调整顺序、备注、分组"),
                 text=T("下面这条就是排好的技能轴，从左往右依次释放：\n"
                      "· 拖动图标调整顺序；滚轮左右滚动\n"
                      "· 双击一个技能可以加「备注」，比如“等破防”，会以黄色标签显示在悬浮条上\n"
                      "· 点第一个技能，再按住 Shift 点最后一个，选中一段后点「分组 / 组标签」，悬浮条上会用括线把这一段框起来\n"
                      "· 选中后按 Delete 删除"),
                 target=lambda: self._ed("strip"), enter=lambda: self._editor(0)),
            dict(title=T("多套技能轴"),
                 text=T("可以排好几套轴（比如不同队伍、不同 Boss）。这一排可以新建、复制、改名、删除。\n"
                      "打游戏时在悬浮条的「切换轴」里切换。"),
                 target=lambda: self._ed("axis_top"), enter=lambda: self._editor(0)),
            dict(title=T("保存并使用"),
                 text=T("排好后点「保存并使用当前技能轴」，窗口会关闭，悬浮条马上换成这套轴。\n"
                      "点「取消」则放弃这次所有改动。"),
                 task=T("点「保存并使用当前技能轴」（直接点下一步也会帮你保存）"), wait=lambda: ov.editor is None,
                 target=lambda: self._ed("save_btn"), enter=lambda: self._editor(None),
                 auto=lambda: ov.editor and ov.editor.save()),
            dict(title=T("按键绑定"),
                 text=T("工具栏「按键」里可以改所有按键：\n· 4 个号位的技能键、连携技键（可以绑鼠标侧键、中键）\n· 开始 {0}、重新开始 {1}、暂停 {2}、后退一步 {3}\n点按钮后按下想要的键即可，Esc 取消。", k('start'), k('restart'), k('pause'), k('back')),
                 target=lambda: self._btn("keys"), enter=self._unlock),
            dict(title=T("外观"),
                 text=T("工具栏「外观」里有三个滑条：\n"
                      "· 背景透明度：0 = 只剩图标和文字\n"
                      "· 图标和文字透明度\n"
                      "· 后面技能的淡出程度\n"
                      "拖动时悬浮条会实时变化。"),
                 target=lambda: self._btn("look"), enter=self._unlock),
            dict(title=T("怎么看悬浮条"),
                 text=T("· 黄框框住的是现在该放的技能，它总在中间；放完的技能往左滑走并淡出\n"
                      "· 上面一行是战技 / 终结技 / 攻击提示，下面一行是连携技\n"
                      "· 技能下面的小牌子是要按的键；当前技能的牌子是黄色\n"
                      "· 按对了：黄色菱形扩散；放出终结技：黄色光条扫过；按错了：框变红并抖动，状态栏显示“按错了”\n"
                      "· 长按终结技时，框外会有一圈蓄力进度"),
                 target=lambda: self._bar(True), enter=self._unlock),
            dict(title=T("试一试：开始技能轴"),
                 text=T("程序打开时是暂停的。按 {0} 开始；{1} 回到第一个技能重新开始；{2} 暂停 / 继续；{3} 后退一步。\n\n这些键在游戏里也能用，不用切出游戏。", k('start'), k('restart'), k('pause'), k('back')),
                 task=T("现在按 {0}，再按一下黄框技能对应的键", k('start')), wait=self._advanced,
                 target=lambda: self._bar(True), enter=lambda: (self._unlock(), ov.editor and ov.editor.save(), self._start_pos())),
            dict(title=T("锁定悬浮条"),
                 text=T("调整好位置后点右上角「锁定」：工具栏会隐藏，悬浮条不能再被拖动或误点，"
                      "但技能按键和开始 / 暂停等键照常有效。再点一次就解锁。"),
                 target=lambda: self._btn("lock"), enter=self._unlock),
            dict(title=T("完成！"),
                 text=T("最后一点：如果游戏是以管理员身份运行的，本程序也要以管理员运行才能收到按键"
                      "（程序默认会自动请求管理员权限；没有的话状态栏会提示，点「管理员重启」即可）。\n\n"
                      "想再看一遍教程：右键悬浮条 →「新手教程」，或工具栏「教程」。祝你排轴顺利！"),
                 target=lambda: self._bar()),
        ]

    # ---------- 流程 ----------
    def go(self, i):
        self.i = max(0, min(len(self.steps) - 1, i))
        st = self.steps[self.i]
        self.done_at = None
        if st.get("enter"):
            try:
                st["enter"]()
            except Exception:
                pass
        self.title.config(text=st["title"])
        self.body.config(text=st["text"])
        self.prev_btn.config(state="normal" if self.i else "disabled")
        self.next_btn.config(text=T("完成") if self.i == len(self.steps) - 1 else T("下一步"))
        self.draw_progress()
        self.win.after(120, self.place)
        self.win.after(350, self._raise)  # 刚打开的排轴窗口别把教程盖住

    def _raise(self):
        try:
            self.win.lift()
        except tk.TclError:
            pass

    def next(self):
        if self.i >= len(self.steps) - 1:
            self.close(True)
            return
        st = self.steps[self.i]
        if st.get("auto") and st.get("wait") and not st["wait"]():
            st["auto"]()  # 没亲手操作就点下一步：帮你做这一步
        self.go(self.i + 1)

    def prev(self):
        self.go(self.i - 1)

    def close(self, finished):
        if not self.alive:
            return
        self.alive = False
        self.hl.destroy()
        try:
            self.win.destroy()
        except tk.TclError:
            pass
        self.ov.tutorial_closed(finished)

    def draw_progress(self):
        c = self.prog
        c.delete("all")
        W = max(c.winfo_width(), px(420))
        n = len(self.steps)
        g = px(3)
        w = (W - px(70) - g * (n - 1)) / n
        h = px(4)
        for i in range(n):
            x = i * (w + g)
            c.create_rectangle(x, px(5), x + w, px(5) + h, outline="",
                               fill="#ffffff" if i < self.i else (ACCENT if i == self.i else DIM))
        c.create_text(W, px(7), anchor="e", text=f"{self.i + 1:02d} / {n:02d}", fill=ACCENT,
                      font=("Consolas", -px(11), "bold"))

    def draw_task(self):
        c = self.task
        c.delete("all")
        st = self.steps[self.i]
        if not st.get("task"):
            c.config(height=1)
            return
        c.config(height=px(30))
        done = bool(st["wait"]())
        W = max(c.winfo_width(), px(420))
        h = px(28)
        sk = px(8)
        fill = "#1f3a26" if done else "#3a3210"
        edge = "#7bd88f" if done else ACCENT
        c.create_polygon(sk, 1, W - 1, 1, W - 1 - sk, h, 1, h, fill=fill, outline=edge)
        mark = T("✓ 完成") if done else T("试试看")
        f = (FONT, -px(12), "bold")
        c.create_text(sk + px(8), h / 2, anchor="w", text=mark, fill=edge, font=f)
        c.create_text(sk + px(70), h / 2, anchor="w", text=st["task"], fill="#ffffff", font=(FONT, -px(13)))

    def place(self):
        """教程窗口放在高亮目标的下方（放不下就放上方），不挡住目标。"""
        if not self.alive:
            return
        st = self.steps[self.i]
        try:
            rect = st["target"]()
        except Exception:
            rect = None
        try:
            self.win.update_idletasks()
            ww, wh = self.win.winfo_reqwidth(), self.win.winfo_reqheight()
            sw, sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
            if rect:
                x = int(min(max(0, rect[0]), sw - ww))
                y = int(rect[3] + px(16))
                if y + wh > sh - px(40):
                    y = int(rect[1] - wh - px(40))
                if y < 0:  # 上下都放不下：放到目标右边或左边
                    y = max(0, (sh - wh) // 2)
                    x = int(rect[2] + px(16)) if rect[2] + px(16) + ww <= sw else max(0, int(rect[0] - ww - px(16)))
            else:
                x, y = (sw - ww) // 2, (sh - wh) // 2
            self.win.geometry(f"+{x}+{y}")
        except tk.TclError:
            pass

    def loop(self):
        if not self.alive:
            return
        try:
            if not self.win.winfo_exists():
                return
        except tk.TclError:
            return
        st = self.steps[self.i]
        try:
            rect = st["target"]()
        except Exception:
            rect = None
        self.hl.show(rect)
        self.draw_task()
        if st.get("wait") and st["wait"]():  # 亲手做到了：停一下让你看到打勾，再自动下一步
            if self.done_at is None:
                self.done_at = time.monotonic()
            elif time.monotonic() - self.done_at > 1.0:
                self.go(self.i + 1)
        self.win.after(FRAME_MS, self.loop)


def relaunch_as_admin():
    """以管理员身份重新启动自己（游戏以管理员运行时才收得到按键）。成功返回 True。"""
    import ctypes
    script = os.path.abspath(__file__)
    args = f'"{script}"' if not getattr(sys, "frozen", False) else ""
    exe = sys.executable
    if not getattr(sys, "frozen", False) and exe.lower().endswith("python.exe"):
        exe = exe[:-len("python.exe")] + "pythonw.exe"
    return ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, args, None, 1) > 32


LANGUAGES = [("zh", "简体中文"), ("en", "English")]


def choose_language():
    """第一次启动：选择界面语言（之后可以在右键菜单「语言 / Language」里改）。返回 "zh" / "en"。"""
    root = tk.Tk()
    root.title("语言 / Language")
    global UI_SCALE
    try:
        UI_SCALE = max(1.0, root.winfo_fpixels("1i") / 96.0)
    except tk.TclError:
        UI_SCALE = 1.0
    root.configure(bg=PANEL)
    apply_theme(root)
    install_hover_anim(root)
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        if sys.platform == "win32" and os.path.exists(os.path.join(here, "app.ico")):
            root.iconbitmap(default=os.path.join(here, "app.ico"))
    except Exception:
        pass
    root.resizable(False, False)
    root.attributes("-topmost", True)
    fade_in(root)
    GameHeader(root, "语言 / Language", "SELECT LANGUAGE").pack(fill="x")
    f = ttk.Frame(root, padding=(px(20), px(12), px(20), px(16)))
    f.pack(fill="both", expand=True)
    ttk.Label(f, text="请选择界面语言\nPlease choose a language", justify="center",
              font=(FONT, -px(15))).pack(pady=(0, px(12)))
    picked = {"lang": "zh"}

    def pick(code):
        picked["lang"] = code
        root.destroy()

    for code, name in LANGUAGES:
        ttk.Button(f, text=name, style="Key.TButton", width=22, command=lambda c=code: pick(c)).pack(fill="x", pady=3)
    ttk.Label(f, text="之后可以在右键菜单「语言 / Language」里修改\nYou can change it later in the right-click menu",
              foreground=SUBTEXT, justify="center", font=(FONT, -px(11))).pack(pady=(px(12), 0))
    game_footer(f).pack(fill="x", pady=(px(8), 0))
    root.update_idletasks()
    w, h = root.winfo_reqwidth(), root.winfo_reqheight()
    root.geometry(f"+{(root.winfo_screenwidth() - w) // 2}+{(root.winfo_screenheight() - h) // 3}")
    root.protocol("WM_DELETE_WINDOW", lambda: pick("zh"))
    root.mainloop()
    return picked["lang"]


def precise_timer():
    """Windows 默认计时器精度约 15.6 毫秒，调成 1 毫秒，动画才能稳定 60 帧。"""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.winmm.timeBeginPeriod(1)
        except Exception:
            pass


def main():
    precise_timer()
    if "--reset" in sys.argv:  # Reset.bat：回到第一次启动的状态后直接退出（只清这几个标记，干员/技能轴/图片/按键都保留）
        cfg = rot.load_config()
        cfg["settings"].update(lang="", tutorial_done=False, skip_version="")
        rot.save_config(cfg)
        print("OK")
        return  # 只重置，不打开软件
    # 游戏以管理员身份运行时，普通权限的程序在游戏窗口里收不到按键（Windows 的权限隔离），
    # 所以默认自动申请管理员权限；拒绝了也照常启动（只是游戏里可能收不到按键）。
    if sys.platform == "win32" and "--no-admin" not in sys.argv and not is_admin():
        if relaunch_as_admin():
            return
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    cfg = rot.load_config()
    lang = cfg["settings"].get("lang")
    if lang not in ("zh", "en"):  # 第一次启动：先选语言
        lang = choose_language()
        cfg["settings"]["lang"] = lang
        if lang == "en":
            for r in cfg["rotations"]:
                if r.get("name") == "默认轴" and not r.get("steps"):
                    r["name"] = "Default rotation"
        rot.save_config(cfg)
    i18n.set_lang(lang)
    Overlay().run()


if __name__ == "__main__":
    main()
