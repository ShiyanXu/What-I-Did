"""GUI ?????? src/gui.py ?????????????"""
from __future__ import annotations

from gui.theme import *  # noqa: F401, F403
from gui.theme import _TIME_HEAD  # noqa: F401


class FlatButton(tk.Label):
    """用 Label 自绘按钮：tk.Button 在 Windows 上的内边距和高度不可控。"""

    STYLES = {
        "primary": ("#2563eb", "#ffffff", "#1d4ed8", ""),
        "ghost": ("#ffffff", "#374151", "#f3f5f9", "#dfe3ea"),
        "soft": ("#eef2f7", "#334155", "#e2e8f0", ""),
        "danger": ("#ffffff", "#b91c1c", "#fef2f2", "#fecaca"),
        "sidebar": (SIDEBAR_SEL, "#e5e7eb", "#243044", ""),
    }

    def __init__(self, parent, text, command=None, kind="ghost", padx=14, pady=7,
                 font_size=10, bold=False, bg=None):
        self._bg, fg, self._hover, border = self.STYLES[kind]
        if bg:
            self._bg = self._hover = bg
        super().__init__(parent, text=text, bg=self._bg, fg=fg,
                         font=(FONT, font_size, "bold" if bold else "normal"),
                         padx=px(padx), pady=px(pady), cursor="hand2", bd=0)
        if border:
            self.configure(highlightbackground=border, highlightthickness=1, highlightcolor=border)
        self._cmd = command
        self._enabled = True
        self._fg = fg
        self.bind("<Button-1>", self._click)
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)

    def _click(self, _=None):
        if self._enabled and self._cmd:
            self._cmd()

    def _enter(self, _=None):
        if self._enabled:
            self.configure(bg=self._hover)

    def _leave(self, _=None):
        if self._enabled:
            self.configure(bg=self._bg)

    def set_enabled(self, flag: bool):
        self._enabled = bool(flag)
        self.configure(cursor="hand2" if flag else "arrow",
                       fg=self._fg if flag else SUBTLE,
                       bg=self._bg if flag else "#f1f3f7")

    def set_text(self, text: str):
        self.configure(text=text)


class Card(tk.Frame):
    def __init__(self, parent, title=None, sub=None, pad=16, bg=CARD):
        super().__init__(parent, bg=bg, highlightbackground=LINE, highlightthickness=1)
        self.bg = bg
        self.body = tk.Frame(self, bg=bg)
        self.body.pack(fill="both", expand=True, padx=px(pad), pady=px(pad))
        if title:
            head = tk.Frame(self.body, bg=bg)
            head.pack(fill="x", pady=(0, px(10)))
            tk.Label(head, text=title, bg=bg, fg=TEXT, font=(FONT, 11, "bold")).pack(side="left")
            if sub:
                self.sub_lbl = tk.Label(head, text=sub, bg=bg, fg=SUBTLE, font=(FONT, 8))
                self.sub_lbl.pack(side="left", padx=(px(8), 0))


class ScrollFrame(tk.Frame):
    """Canvas + 内嵌 Frame：内容超过高度才滚动。"""

    def __init__(self, parent, bg=BG):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0, width=1)
        self.vs = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.body = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.canvas.configure(yscrollcommand=self.vs.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.body.bind("<Configure>", self._on_body)
        self.canvas.bind("<Configure>", self._on_canvas)
        self.canvas.bind("<Enter>", self._bind_wheel)
        self.canvas.bind("<Leave>", self._unbind_wheel)
        self.body.bind("<Enter>", self._bind_wheel)
        self.body.bind("<Leave>", self._unbind_wheel)

    def _on_body(self, _=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self._sync_bar()

    def _on_canvas(self, event):
        self.canvas.itemconfigure(self._win, width=event.width)
        self._sync_bar()

    def _sync_bar(self):
        """内容放得下就把滚动条收起来，免得多一条空条。"""
        try:
            need = self.body.winfo_reqheight() > self.canvas.winfo_height() + 2
            if need and not self.vs.winfo_ismapped():
                self.vs.pack(side="right", fill="y")
            elif not need and self.vs.winfo_ismapped():
                self.vs.pack_forget()
        except Exception:
            pass

    def _bind_wheel(self, _=None):
        self.canvas.bind_all("<MouseWheel>", self._wheel)

    def _unbind_wheel(self, _=None):
        try:
            self.canvas.unbind_all("<MouseWheel>")
        except Exception:
            pass

    def _wheel(self, event):
        if self.canvas.winfo_height() >= self.body.winfo_reqheight():
            return
        self.canvas.yview_scroll(int(-event.delta / 120), "units")


class StatCard(Card):
    def __init__(self, parent, title, value="—", sub="", color=TEXT):
        super().__init__(parent, pad=14)
        self.value_lbl = tk.Label(self.body, text=value, bg=CARD, fg=color, font=(FONT, 19, "bold"))
        self.value_lbl.pack(anchor="w")
        tk.Label(self.body, text=title, bg=CARD, fg=MUTED, font=(FONT, 9)).pack(anchor="w", pady=(px(1), 0))
        self.sub_lbl = tk.Label(self.body, text=sub, bg=CARD, fg=SUBTLE, font=(FONT, 8),
                                wraplength=px(200), justify="left")
        self.sub_lbl.pack(anchor="w", pady=(px(7), 0))

    def set_value(self, value: str, sub: str = "", color: str = TEXT):
        self.value_lbl.configure(text=value, fg=color)
        self.sub_lbl.configure(text=sub)


# ---------------------------------------------------------------- 概览
