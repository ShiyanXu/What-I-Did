"""图形界面（tkinter，标准库，零新增依赖）。

设计取向：
- 只负责"看 + 管"，采集与出报仍由后台进程完成，关掉窗口不影响记录。
- 所有慢操作（出报、自检、OCR 测试、启停进程）都丢到后台线程，主线程只碰控件。
- 状态每 3 秒轮询一次，与 CLI 共用 status / control / doctor 三个模块，结论永远一致。
"""
from __future__ import annotations
from i18n import t, tn
import i18n

import ctypes
import json
import os
import queue
import re
import threading
import traceback
from pathlib import Path
from tkinter import font as tkfont
from tkinter import messagebox
from tkinter import ttk
import tkinter as tk
from urllib.parse import unquote
from urllib.request import url2pathname

import autostart
import behavior as behavior_mod
import config as cfgmod
import control
import doctor
import paths
import privacy
import status
import timeutil

VERSION = "1.5.0"
TITLE = t("What-IDid · Work Log")

# 托盘菜单命令号（任意唯一整数即可）
CMD_SHOW = 11
CMD_COLLECT = 12
CMD_REPORT = 13
CMD_DIAG = 14
CMD_QUIT = 99

# ---------------------------------------------------------------- 配色
BG = "#f5f6f8"
CARD = "#ffffff"
LINE = "#e5e8ef"
TEXT = "#111827"
BODY = "#1f2937"
MUTED = "#6b7280"
SUBTLE = "#9aa3b2"
ACCENT = "#2563eb"
ACCENT_DARK = "#1d4ed8"
OK_C = "#059669"
WARN_C = "#d97706"
BAD_C = "#dc2626"
SIDEBAR = "#0f172a"
SIDEBAR_SEL = "#1e293b"

CAT_COLOR = {          # 与 src/render.py 的 CAT_COLOR 保持一致
    "dev": "#2563eb", "doc": "#0d9488", "meet": "#d97706",
    "comm": "#7c3aed", "web": "#64748b", "other": "#94a3b8",
}
CAT_LABEL = {"dev": "Dev", "doc": "Docs", "meet": "Meetings", "comm": "Comms", "web": "Browsing", "other": "Other"}


def cat_label(key: str) -> str:
    """分类的显示名。

    这里存的是**英文源**，翻译在调用时现算。不能像以前那样写成 `t("Dev")`：
    模块级常量在 import 时求值，而切换语言是进程内重建窗口（`gui.main()` 的 while
    循环），模块不会重新导入，那些常量就永远停在首次导入的语言上。
    """
    return t(CAT_LABEL.get(key, key))


# 行为动词（与 src/behavior.py 的 VERBS 同源，这里只做展示用）
VERB_LABEL = {k: v["label"] for k, v in behavior_mod.VERBS.items()}
VERB_COLOR = {k: v["color"] for k, v in behavior_mod.VERBS.items()}


def verb_label(key: str) -> str:
    """动词显示名，理由同 `cat_label()`：英文源 + 调用时翻译。"""
    return t(VERB_LABEL.get(key, key))

S = 1.0                 # DPI 缩放系数，App 创建后设置
FONT = "Microsoft YaHei UI"
MONO = "Consolas"

# 「**09:12–10:06** 其余内容」——日报「过程」里每一段的固定开头
_TIME_HEAD = re.compile(r"^\*\*(\d{1,2}:\d{2}\s*[–\-~]\s*\d{1,2}:\d{2})\*\*\s*(.*)$")


def px(n: float) -> int:
    return max(1, int(round(n * S)))


def fmt_dur(minutes: float) -> str:
    m = int(round(minutes or 0))
    if m <= 0:
        return t("0 min")
    if m < 60:
        return t("{n} min", n=m)
    return t("{h} h {m} min", h=m // 60, m=m % 60) if m % 60 else t("{h} h", h=m // 60)


def short_date(day: str) -> str:
    return day[5:].replace("-", "/") if len(day) == 10 else day


def pretty_date(day: str) -> str:
    try:
        d = timeutil.parse_day(day)
    except Exception:
        return day
    return t("{m}/{d}", m=d.month, d=d.day)


#: 英文是源，其它语言在 catalog 里各有一条（周一 / 周一…）
_WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_WEEKDAYS_LONG = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def weekday_short(day: str) -> str:
    try:
        return t(_WEEKDAYS[timeutil.parse_day(day).weekday()])
    except Exception:
        return ""


def weekday_long(day: str) -> str:
    """详情页标题用全名：旧日报里存的是生成时的语言，这里按日期重算。"""
    try:
        return t(_WEEKDAYS_LONG[timeutil.parse_day(day).weekday()])
    except Exception:
        return ""


def next_run_label(iso: str) -> str:
    """把 ISO 时间说成「Today 21:00 / Tomorrow 21:00」之类的相对时间。"""
    if not iso:
        return ""
    try:
        dt = timeutil.parse(iso)
    except Exception:
        return ""
    today = timeutil.now().date()
    delta = (dt.date() - today).days
    if delta == 0:
        prefix = t("Today")
    elif delta == 1:
        prefix = t("Tomorrow")
    else:
        prefix = t("{m}/{d}", m=dt.month, d=dt.day)
    return f"{prefix} {dt:%H:%M}"


def open_uri(uri: str) -> bool:
    """file:// 交给系统默认程序（.md 会用 Obsidian/编辑器打开），其余交给 shell 协议处理。"""
    if not uri:
        return False
    try:
        if uri.startswith("file://"):
            local = url2pathname(unquote(uri[7:]))
            if os.path.exists(local):
                os.startfile(local)          # noqa: S606
                return True
            return False
        os.startfile(uri)                    # noqa: S606  obsidian:// / https:// / ms-...
        return True
    except Exception:
        return False


def segments_from_blocks(blocks: list[dict]) -> list[dict]:
    """把报告里的活动块折算成 0–1440 分钟区间的色带段。"""
    segs = []
    for b in blocks or []:
        try:
            s = str(b["start"])[11:16]
            e = str(b["end"])[11:16]
            sm = int(s[:2]) * 60 + int(s[3:5])
            em = int(e[:2]) * 60 + int(e[3:5])
        except Exception:
            continue
        if em <= sm:
            em = min(1440, sm + 1)
        segs.append({
            "s": sm, "e": em,
            "color": CAT_COLOR.get(b.get("category", "other"), CAT_COLOR["other"]),
            "tip": f"{s}–{e}  {cat_label(b.get('category', ''))}  {b.get('title', '')}",
        })
    return segs


def shade(ratio: float) -> str:
    """0 → 浅灰蓝，1 → 主色。用于两周活跃度柱状图。"""
    ratio = max(0.0, min(1.0, ratio))
    if ratio <= 0:
        return "#e6eaf2"
    a = (37, 99, 235)
    b = (191, 219, 254)
    rgb = tuple(int(b[i] + (a[i] - b[i]) * ratio) for i in range(3))
    return "#%02x%02x%02x" % rgb


# ---------------------------------------------------------------- 基础控件


def set_scale(scale: float, font: str | None = None, mono: str | None = None) -> None:
    """?? DPI ??????????????????? gui ????"""
    import sys
    global S, FONT, MONO
    S = scale
    if font:
        FONT = font
    if mono:
        MONO = mono
    for mod_name in (
        "gui", "gui.theme", "gui.widgets", "gui.page_dash",
        "gui.page_reports", "gui.page_settings", "gui.page_diag", "gui.app",
    ):
        mod = sys.modules.get(mod_name)
        if mod is not None:
            setattr(mod, "S", S)
            setattr(mod, "FONT", FONT)
            setattr(mod, "MONO", MONO)
