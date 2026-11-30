"""GUI ?????? src/gui.py ?????????????"""
from __future__ import annotations

from gui.theme import *  # noqa: F401, F403
from gui.theme import _TIME_HEAD  # noqa: F401
from gui.widgets import Card, FlatButton, ScrollFrame, StatCard  # noqa: F401


class ReportsPage(tk.Frame):
    def __init__(self, parent, app: "App"):
        super().__init__(parent, bg=BG)
        self.app = app
        self._rows: dict[str, dict] = {}
        self._sig = None
        self.selected = None

        self.columnconfigure(0, minsize=px(292), weight=0)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        # 左：日期列表 + 跨日检索 + 周报入口
        left = tk.Frame(self, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        left.grid(row=0, column=0, sticky="nsew", padx=(px(22), 0), pady=px(2))
        head = tk.Frame(left, bg=CARD)
        head.pack(fill="x", padx=px(14), pady=(px(12), px(6)))
        tk.Label(head, text=t("Report archive"), bg=CARD, fg=TEXT, font=(FONT, 11, "bold")).pack(side="left")
        self.count_lbl = tk.Label(head, text=t("0 reports"), bg=CARD, fg=SUBTLE, font=(FONT, 8))
        self.count_lbl.pack(side="left", padx=(px(8), 0))
        FlatButton(head, t("Weekly"), self._open_weekly, "ghost", padx=6, pady=2, font_size=8).pack(side="right")

        search_row = tk.Frame(left, bg=CARD)
        search_row.pack(fill="x", padx=px(12), pady=(0, px(6)))
        self.search_var = tk.StringVar()
        self.search_entry = tk.Entry(search_row, textvariable=self.search_var, bg="#f8fafc", fg=TEXT,
                                     relief="flat", highlightthickness=1, highlightbackground=LINE,
                                     highlightcolor=ACCENT, font=(FONT, 9))
        self.search_entry.pack(side="left", fill="x", expand=True, ipady=px(3))
        self.search_entry.bind("<Return>", lambda e: self._run_search())
        FlatButton(search_row, t("Search"), self._run_search, "soft", padx=8, pady=2, font_size=8).pack(side="left", padx=(px(4), 0))
        self._search_active = False

        self.list_sf = ScrollFrame(left, CARD)
        self.list_sf.pack(fill="both", expand=True, padx=px(6), pady=(0, px(8)))

        # 右：详情
        right = tk.Frame(self, bg=BG)
        right.grid(row=0, column=1, sticky="nsew", padx=(px(14), px(22)), pady=px(2))
        right.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)
        self.right = right

        top = Card(right, pad=16)
        top.grid(row=0, column=0, sticky="ew")
        head2 = tk.Frame(top.body, bg=CARD)
        head2.pack(fill="x")
        self.date_lbl = tk.Label(head2, text="", bg=CARD, fg=TEXT, font=(FONT, 15, "bold"))
        self.date_lbl.pack(side="left")
        self.wd_lbl = tk.Label(head2, text="", bg=CARD, fg=MUTED, font=(FONT, 9))
        self.wd_lbl.pack(side="left", padx=(px(8), 0), pady=(px(4), 0))

        btns = tk.Frame(head2, bg=CARD)
        btns.pack(side="right")
        self.btn_md = FlatButton(btns, t("Copy Markdown"), self._copy_md, "soft", padx=10, pady=5, font_size=9)
        self.btn_md.pack(side="right", padx=(px(6), 0))
        FlatButton(btns, t("Full dashboard"), self._open_board, "ghost", padx=10, pady=5, font_size=9).pack(side="right", padx=(px(6), 0))
        self.btn_regen = FlatButton(btns, t("Regenerate"), self._regen, "ghost", padx=10, pady=5, font_size=9)
        self.btn_regen.pack(side="right")

        self.badge_box = tk.Frame(top.body, bg=CARD)
        self.badge_box.pack(fill="x", pady=(px(6), 0))

        # 与徽章同挤一行时，pack 会把排在最后的关键动作压成 1x1，审核入口就此点不到
        # （2026-11-06 实测：卡片 554 宽、行内容需要 677 宽，第三个按钮被裁掉）。
        # 单独一行后两行各自都放得下，窗口再窄也只裁徽章，不裁动作。
        self.ops_row = tk.Frame(top.body, bg=CARD)
        self.ops_row.pack(fill="x", pady=(px(4), 0))

        self.done_ops_row = tk.Frame(top.body, bg=CARD)
        self.done_ops_row.pack(fill="x", pady=(px(4), 0))
        self._show_process = False

        self.headline = tk.Label(top.body, text="", bg=CARD, fg=BODY, font=(FONT, 11),
                                 wraplength=px(600), justify="left", anchor="w")
        self.headline.pack(fill="x", pady=(px(8), px(10)))
        top.body.bind("<Configure>", lambda e: self.headline.configure(
            wraplength=max(px(240), e.width - px(8))))

        self.chips = tk.Frame(top.body, bg=CARD)
        self.chips.pack(fill="x")

        self.strip = tk.Canvas(top.body, bg=CARD, height=px(44), highlightthickness=0, bd=0)
        self.strip.pack(fill="x", pady=(px(10), 0))
        self.strip.bind("<Configure>", lambda e: self._draw_strip())
        self._segs: list[dict] = []

        body_card = Card(right, pad=0)
        body_card.grid(row=1, column=0, sticky="nsew", pady=(px(12), 0))
        holder = tk.Frame(body_card.body, bg=CARD)
        holder.pack(fill="both", expand=True)
        self.text = tk.Text(holder, bg=CARD, fg=BODY, bd=0, highlightthickness=0,
                            wrap="word", font=(FONT, 10), padx=px(20), pady=px(16),
                            spacing1=px(1), spacing3=px(3), cursor="arrow",
                            width=1, height=6)
        vs = ttk.Scrollbar(holder, orient="vertical", command=self.text.yview)

        def _scroll_yn(first, last):
            """内容放得下就收起滚动条。"""
            try:
                fits = float(first) <= 0.0 and float(last) >= 1.0
                if fits and vs.winfo_ismapped():
                    vs.pack_forget()
                elif not fits and not vs.winfo_ismapped():
                    vs.pack(side="right", fill="y")
            except Exception:
                pass
            vs.set(first, last)

        self.text.configure(yscrollcommand=_scroll_yn)
        self.text.pack(side="left", fill="both", expand=True)
        self.text.configure(state="disabled")
        self._init_tags()

        self.show_placeholder()

    def _init_tags(self):
        t = self.text
        t.tag_configure("h2", font=(FONT, 10, "bold"), foreground=TEXT, spacing1=px(14), spacing3=px(6))
        t.tag_configure("p", font=(FONT, 10), foreground=BODY, spacing3=px(5), lmargin1=0, lmargin2=0)
        t.tag_configure("bullet", font=(FONT, 10), foreground=BODY, lmargin1=px(4), lmargin2=px(18), spacing3=px(4))
        t.tag_configure("bold", font=(FONT, 10, "bold"), foreground=TEXT)
        t.tag_configure("code", font=(MONO, 9), background="#f1f3f7", foreground="#334155")
        t.tag_configure("muted", font=(FONT, 9), foreground=SUBTLE)
        t.tag_configure("quote", font=(FONT, 9), foreground=MUTED, lmargin1=px(10), lmargin2=px(10))
        t.tag_configure("chip", font=(FONT, 9, "underline"), foreground=ACCENT)
        t.tag_configure("warn", font=(FONT, 9), foreground=WARN_C)
        t.tag_configure("ok", font=(FONT, 9), foreground=OK_C)
        # 行为时间轴：时间列用等宽，色点按行为类型上色
        t.tag_configure("time", font=(MONO, 9), foreground=SUBTLE)
        t.tag_configure("dur", font=(FONT, 8), foreground=SUBTLE)
        t.tag_configure("behlabel", font=(FONT, 10, "bold"), foreground=TEXT)
        t.tag_configure("behdetail", font=(FONT, 9), foreground=MUTED,
                        lmargin1=px(116), lmargin2=px(116), spacing3=px(8))
        # 条目下的从属说明（证据/影响/原因/代价/处理/依据/下次）：缩进比正文深一档，
        # 但不能借用 behdetail 的 116px（那是给行为时间轴对齐用的），否则贴到中间去了。
        t.tag_configure("sub", font=(FONT, 9), foreground=MUTED,
                        lmargin1=px(22), lmargin2=px(22), spacing3=px(2))
        t.tag_configure("sublabel", font=(FONT, 9), foreground=SUBTLE)
        # 以时间开头的段落（"**09:12–10:06** 补上幂等判断…"）：时间占固定宽度，
        # 折行后对齐到冒号后面而不是退回左边界。日报的「过程」全是这个形状。
        t.tag_configure("tl", font=(FONT, 10), foreground=BODY,
                        lmargin1=0, lmargin2=px(92), spacing3=px(6))
        t.tag_configure("tlhead", font=(MONO, 9, "bold"), foreground=TEXT,
                        lmargin1=0, lmargin2=px(92))
        for key, meta in behavior_mod.VERBS.items():
            t.tag_configure(f"vb_{key}", foreground=meta["color"])

    # -------------------------------------------------- 列表
    def set_index(self, reports: list[dict]):
        if self._search_active:
            return
        sig = tuple((r["day"], r["status"], r["headline"]) for r in reports)
        if sig == self._sig:
            return
        self._sig = sig
        for w in self.list_sf.body.winfo_children():
            w.destroy()
        self._rows.clear()
        self.count_lbl.configure(text=t("{n} reports", n=len(reports)))
        if not reports:
            tk.Label(self.list_sf.body, text=t("No reports yet\nThe first one is generated tonight at 21:00"),
                     bg=CARD, fg=SUBTLE, font=(FONT, 9), justify="left").pack(anchor="w", padx=px(12), pady=px(14))
            return
        for r in reports:
            self._add_row(r)
        if self.selected and self.selected in self._rows:
            self._paint(self.selected)
        elif reports:
            self.select(reports[0]["day"], notify=False)

    def _add_row(self, r: dict):
        day = r["day"]
        holder = tk.Frame(self.list_sf.body, bg=CARD)
        holder.pack(fill="x", padx=px(4), pady=px(1))
        bar = tk.Frame(holder, bg=CARD, width=px(3))
        bar.pack(side="left", fill="y")
        box = tk.Frame(holder, bg=CARD)
        box.pack(side="left", fill="x", expand=True, padx=(px(10), px(8)), pady=px(8))
        line1 = tk.Frame(box, bg=CARD)
        line1.pack(fill="x")
        d1 = tk.Label(line1, text=short_date(day), bg=CARD, fg=TEXT, font=(FONT, 9, "bold"))
        d1.pack(side="left")
        d2 = tk.Label(line1, text=weekday_short(r.get("day", "") or day), bg=CARD, fg=SUBTLE, font=(FONT, 8))
        d2.pack(side="left", padx=(px(5), 0))
        d3 = tk.Label(line1, text=fmt_dur(r.get("active_minutes", 0)) if r.get("active_minutes") else "",
                      bg=CARD, fg=SUBTLE, font=(FONT, 8))
        d3.pack(side="right")
        head_text = (r.get("headline") or t("(untitled)")).strip()
        d4 = tk.Label(box, text=head_text, bg=CARD, fg=MUTED,
                      font=(FONT, 8), anchor="w", justify="left", wraplength=px(200))
        d4.pack(fill="x", pady=(px(3), 0))
        # 列表宽度随窗口变，wraplength 不能写死，否则文字会被卡片右边缘切掉
        memo = {"w": 0}

        def _rewrap(e, lbl=d4, st=memo):
            if e.width and e.width != st["w"]:      # 只按宽度变化触发，避免 configure 回环
                st["w"] = e.width
                lbl.configure(wraplength=max(px(80), e.width))

        d4.bind("<Configure>", _rewrap)

        widgets = [holder, box, line1, d1, d2, d3, d4]
        for w in widgets:
            w.bind("<Button-1>", lambda e, d=day: self.select(d))
        self._rows[day] = {"bar": bar, "widgets": widgets}

    def _paint(self, day: str):
        for d, row in self._rows.items():
            sel = d == day
            bg = "#eff6ff" if sel else CARD
            for w in row["widgets"]:
                w.configure(bg=bg)
            row["bar"].configure(bg=ACCENT if sel else CARD)

    def select(self, day: str, notify: bool = True):
        self.selected = day
        self._paint(day)
        self.render(day)

    # -------------------------------------------------- 详情
    def show_placeholder(self, msg: str | None = None, day: str = ""):
        # 默认值只能在这里取：写成 `msg=t("…")` 就在 import 时固化了语言
        self.date_lbl.configure(text=pretty_date(day) if day else t("No reports yet"))
        self.wd_lbl.configure(text=weekday_short(day) if day else "")
        self.headline.configure(text=msg or t("Pick a report on the left,"
                                              "\nor hit \"Generate report now\" to turn today's data into text."))
        for w in self.badge_box.winfo_children():
            w.destroy()
        self._clear_day_ops()
        for w in self.chips.winfo_children():
            w.destroy()
        self._segs = []
        self._draw_strip()
        self._write_plain("")

    def _badge(self, text: str, color: str, bg: str):
        lbl = tk.Label(self.badge_box, text=text, bg=bg, fg=color, font=(FONT, 8),
                       padx=px(8), pady=px(2))
        lbl.pack(side="left", padx=(0, px(5)))
        return lbl

    def _chip(self, text: str):
        lbl = tk.Label(self.chips, text=text, bg="#f4f6fa", fg="#475569", font=(FONT, 8),
                       padx=px(9), pady=px(3))
        lbl.pack(side="left", padx=(0, px(6)))
        return lbl

    def render(self, day: str):
        d = status.load_report(day)
        review = status.pending_review(day)
        if not d:
            # 审核模式：内容已经准备好，只是还没得到"可以外发"的确认。
            # 这种情况要单独展示，不能和"这天没出报"混为一谈。
            if review and not review.get("error"):
                self._render_review(day, review)
                return
            # 分清两种"没有"：这天压根没出过报，vs 出过但 JSON 没了
            if (paths.REPORTS / f"{day}.md").exists():
                msg = t("The JSON for this report is gone; only the Markdown is left.\nHit \"Regenerate\" to rebuild it from that day's data.")
            else:
                msg = (t("No report for this day yet.\nIt is generated at 21:00, or hit \"Regenerate\" now."))
            self.show_placeholder(msg, day=day)
            return
        rep = d.get("report") or {}
        self.date_lbl.configure(text=pretty_date(day))
        self.wd_lbl.configure(text=weekday_long(day))
        self.headline.configure(text=rep.get("headline") or t("(the model gave no title)"))

        for w in self.badge_box.winfo_children():
            w.destroy()
        st = d.get("status", "")
        if st == "ok":
            self._badge(t("Model"), OK_C, "#ecfdf5")
        elif st == "degraded":
            self._badge(t("Degraded timeline"), WARN_C, "#fffbeb")
        elif st == "empty":
            self._badge(t("No data that day"), MUTED, "#f1f3f7")
        if review:
            self._badge(t("Newer content is waiting for review"), WARN_C, "#fffbeb")
        conf = rep.get("confidence")
        if conf:
            self._badge(t("confidence {c}", c=conf), MUTED, "#f1f3f7")
        rev = d.get("revision", 1)
        if rev and rev > 1:
            self._badge(t("revision {n}", n=rev), MUTED, "#f1f3f7")
        self._day_ops(day, bool(review))

        for w in self.chips.winfo_children():
            w.destroy()
        stats = d.get("stats") or {}
        cov = d.get("coverage") or {}
        self._chip(t("covers {start}-{end}", start=cov.get("start", "?"), end=cov.get("until", "?")))
        self._chip(t("active {dur}", dur=fmt_dur(stats.get("active_minutes", 0))))
        self._chip(t("{n} blocks", n=stats.get("block_count", 0)))
        self._chip(t("{n} screenshots", n=stats.get("shot_count", 0)))
        if d.get("generated_at"):
            self._chip(t("generated {t}", t=d["generated_at"][11:16]))

        beh = rep.get("behaviors") or []
        self._segs = (behavior_mod.timeline_segments(beh) if beh
                      else segments_from_blocks(d.get("blocks") or []))
        self._draw_strip()
        self._write_report(d)
        self.text.yview_moveto(0)

    def _clear_day_ops(self) -> None:
        """按钮行独立于徽章行，两处渲染（日报/审核/占位）都要各自清一遍。"""
        for w in self.ops_row.winfo_children():
            w.destroy()
        for w in self.done_ops_row.winfo_children():
            w.destroy()

    def _day_ops(self, day: str, has_review: bool = False):
        """与"这一天"相关的补充/危险操作，靠右放，避免顶部按钮继续变长。"""
        self._clear_day_ops()
        ops = tk.Frame(self.ops_row, bg=CARD)
        ops.pack(side="right")
        FlatButton(ops, t("Add entry"), lambda: self._add_manual(day), "ghost",
                   padx=8, pady=2, font_size=8).pack(side="right", padx=(px(6), 0))
        FlatButton(ops, t("Forget day"), lambda: self._forget(day), "ghost",
                   padx=8, pady=2, font_size=8).pack(side="right")
        if has_review:
            FlatButton(ops, t("Review queued content"),
                       lambda: self._render_review(day, status.pending_review(day)),
                       "primary", padx=8, pady=2, font_size=8).pack(side="right", padx=(px(6), 0))

        # 独立一行放「完成清单」快捷操作（F-01 / F-03 / F-05），不挤占 ops_row
        dops = tk.Frame(self.done_ops_row, bg=CARD)
        dops.pack(side="left")
        FlatButton(dops, t("Copy Done List"), self._copy_done_brief, "soft",
                   padx=8, pady=2, font_size=8).pack(side="left", padx=(0, px(6)))
        FlatButton(dops, t("+ Completed"), lambda: self._add_completed(day), "ghost",
                   padx=8, pady=2, font_size=8).pack(side="left", padx=(0, px(6)))
        FlatButton(dops, t("- Hide item"), lambda: self._hide_completed(day), "ghost",
                   padx=8, pady=2, font_size=8).pack(side="left", padx=(0, px(6)))
        proc_lbl = t("Hide process") if self._show_process else t("Show process")
        FlatButton(dops, proc_lbl, self._toggle_process, "ghost",
                   padx=8, pady=2, font_size=8).pack(side="left")

    def _render_review(self, day: str, info: dict):
        """展示"将要发送给模型的原文"，确认才外发。"""
        self.date_lbl.configure(text=pretty_date(day))
        self.wd_lbl.configure(text=weekday_short(day))
        self.headline.configure(text=t("No report yet: model input is waiting for your review, and nothing is sent before you confirm."))

        for w in self.badge_box.winfo_children():
            w.destroy()
        self._clear_day_ops()
        self._badge(t("Pending review"), WARN_C, "#fffbeb")
        if info.get("model"):
            self._badge(str(info["model"]), MUTED, "#f1f3f7")
        ops = tk.Frame(self.ops_row, bg=CARD)
        ops.pack(side="right")
        FlatButton(ops, t("Discard"), lambda: self._discard_review(day), "ghost",
                   padx=8, pady=2, font_size=8).pack(side="right", padx=(px(6), 0))
        FlatButton(ops, t("Approve & send"), lambda: self.app.approve_review(day), "primary",
                   padx=10, pady=2, font_size=8).pack(side="right")

        for w in self.chips.winfo_children():
            w.destroy()
        if info.get("coverage"):
            self._chip(t("covers {c}", c=info["coverage"]))
        if info.get("chars"):
            self._chip(t("{n} chars to send", n=info["chars"]))
        if info.get("generated_at"):
            self._chip(t("generated {t}", t=info["generated_at"][11:16]))

        self._segs = []
        self._draw_strip()

        payload = ""
        try:
            data = json.loads(Path(info["path"]).read_text(encoding="utf-8"))
            payload = str((data or {}).get("payload") or "")
        except (OSError, ValueError, TypeError):
            payload = ""

        self._enable()
        self.text.insert("end", t("Below is the exact text that will be sent to the model (already redacted by the privacy rules). Send only if it looks right; nothing leaves this machine until you confirm.\n\n"), ("p", "warn"))
        if payload:
            self.text.insert("end", payload[:6000], ("p",))
            if len(payload) > 6000:
                self.text.insert("end", t("\n…(preview truncated; see the preview file for the full text)"), ("muted",))
        else:
            self.text.insert("end", t("The preview file cannot be read. Discard it and regenerate."), ("muted",))
        self._disable()
        self.text.yview_moveto(0)

    def _write_behaviors(self, items: list[dict]):
        for it in items:
            verb = it.get("verb") or "admin"
            self.text.insert("end", f"{it.get('start', '')}–{it.get('end', '')}", ("time",))
            self.text.insert("end", t("  {n} min  ", n=it.get("minutes", 0)), ("dur",))
            self.text.insert("end", "● ", (f"vb_{verb}",))
            self.text.insert("end", it.get("label") or "", ("behlabel",))
            if it.get("confidence") == "low":
                self.text.insert("end", "  ?", ("behdetail",))
            self.text.insert("end", "\n", ("behlabel",))
            if it.get("detail"):
                self.text.insert("end", it["detail"], ("behdetail",))
                self.text.insert("end", "\n", ("behdetail",))

    def _draw_strip(self):
        c = self.strip
        c.delete("all")
        w = c.winfo_width()
        if w <= 1:
            return
        top, h = px(6), px(20)
        c.create_rectangle(0, top, w, top + h, fill="#eef2f7", outline="")
        for seg in self._segs:
            x0 = seg["s"] / 1440 * w
            x1 = max(x0 + px(2), seg["e"] / 1440 * w)
            c.create_rectangle(x0, top, min(w, x1), top + h, fill=seg["color"], outline="")
        for hh in range(0, 25, 6):
            x = hh / 24 * w
            anchor = "nw" if hh == 0 else ("ne" if hh == 24 else "n")
            c.create_text(x, top + h + px(6), text=f"{hh:02d}", fill=SUBTLE, font=(FONT, 7), anchor=anchor)

    # -------------------------------------------------- 文本渲染
    def _enable(self):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")

    def _disable(self):
        self.text.configure(state="disabled")

    def _write_plain(self, msg: str):
        self._enable()
        if msg:
            self.text.insert("end", msg, ("p", "muted"))
        self._disable()

    def _write_md(self, md: str, base: str = "p"):
        """极简 markdown：段落 / 列表 / 粗体 / 行内代码。"""
        if not md:
            return
        for raw in (md or "").splitlines():
            line = raw.rstrip()
            if not line.strip():
                self.text.insert("end", "\n", (base,))
                continue
            if line.startswith(("- ", "* ")):
                self.text.insert("end", "•  ", ("bullet",))
                self._write_inline(line[2:], "bullet")
                self.text.insert("end", "\n", ("bullet",))
            elif line.startswith("#"):
                self.text.insert("end", line.lstrip("#").strip() + "\n", ("h2",))
            else:
                head = _TIME_HEAD.match(line) if base == "p" else None
                if head:
                    self.text.insert("end", head.group(1) + "  ", ("tlhead",))
                    self._write_inline(head.group(2).strip(), "tl")
                    self.text.insert("end", "\n", ("tl",))
                else:
                    self._write_inline(line, base)
                    self.text.insert("end", "\n", (base,))

    def _write_inline(self, text: str, base: str):
        pattern = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))")
        for part in pattern.split(text):
            if not part:
                continue
            if part.startswith("**") and part.endswith("**") and len(part) > 4:
                self.text.insert("end", part[2:-2], (base, "bold"))
            elif part.startswith("`") and part.endswith("`") and len(part) > 2:
                self.text.insert("end", part[1:-1], (base, "code"))
            elif part.startswith("[") and "](" in part:
                label = part[1:part.index("]")]
                self.text.insert("end", label, (base, "chip"))
            else:
                self.text.insert("end", part, (base,))

    def _section(self, title: str, first: bool = False):
        self.text.insert("end", ("\n" if not first else "") + title + "\n", ("h2",))

    def _write_sub(self, label: str, text: str):
        """条目下的一行从属说明：灰标签 + 缩进正文，折行仍对齐。"""
        if not text:
            return
        self.text.insert("end", f"{label}　", ("sub", "sublabel"))
        self._write_inline(text, "sub")
        self.text.insert("end", "\n", ("sub",))

    def _write_report(self, d: dict):
        rep = d.get("report") or {}
        self._enable()
        first = True

        if d.get("status") == "degraded":
            self.text.insert("end", t("This is a degraded report: the model was not configured or the call failed, so only local stats and the timeline are included.\n"),
                             ("p", "warn"))
            first = False
        elif d.get("status") == "empty":
            self.text.insert("end", t("Too little activity that day to write a narrative. The stats and gaps below are all there is.\n"),
                             ("p", "muted"))
            first = False

        try:
            import render as render_mod

            rv = render_mod.reading_view(d)
        except Exception:
            rv = {"completed": [], "cards": [], "todos": [], "tasks": [], "metrics": []}

        # 默认视图聚焦「今日已完成 → 未完待续 → 人工补录」，弱化过程进度；
        # 点击「显示过程」时再展开主线、时间分配、叙事与明细。
        completed = rv.get("completed") or []
        self._section(t("Completed today"), first)
        first = False
        if completed:
            for c in completed:
                proj = f"[{c['project']}] " if c.get("project") else ""
                self.text.insert("end", f"☑  {proj}", ("bullet", "ok"))
                self._write_inline(c.get("what", ""), "bullet")
                self.text.insert("end", "\n", ("bullet",))
                if c.get("deliverable"):
                    self._write_sub(t("Deliverable"), c["deliverable"])
                if self._show_process and c.get("evidence"):
                    self._write_sub(t("Evidence"), c["evidence"])
        else:
            self.text.insert("end", t("No completed items recorded yet. Use \"+ Completed\" to add one.\n"),
                             ("p", "muted"))

        todos = rv.get("todos") or []
        tomorrow_extra = rv.get("tomorrow_extra") or []
        if todos or tomorrow_extra:
            self._section(t("Carry-over"), first)
            first = False
            kind_label = {"waiting": t("Waiting on others"), "blocked": t("Blockers"), "todo": t("To do")}
            for item in todos:
                self.text.insert("end", t("[{kind}] ", kind=kind_label.get(item.get("kind"), t("To do"))), ("bullet", "muted"))
                self._write_inline(item.get("item", ""), "bullet")
                self.text.insert("end", "\n", ("bullet",))
                self._write_sub(t("Why"), item.get("why", ""))
            for it in tomorrow_extra:
                self.text.insert("end", "☐  ", ("bullet", "muted"))
                self._write_inline(it.get("item", ""), "bullet")
                self.text.insert("end", "\n", ("bullet",))
                self._write_sub(t("Why"), it.get("why", ""))

        offline = rep.get("offline") or []
        if offline:
            self._section(t("Manual entries"), first)
            first = False
            for o in offline:
                if not isinstance(o, dict):
                    continue
                self.text.insert("end", f"{o.get('start', '')}–{o.get('end', '')}  ", ("time",))
                self.text.insert("end", o.get("label") or "", ("behlabel",))
                self.text.insert("end", "\n", ("behlabel",))
                if o.get("note"):
                    self.text.insert("end", str(o["note"]), ("sub",))
                    self.text.insert("end", "\n", ("sub",))

        if not self._show_process:
            self.text.insert("end", "\n" + t("(Process timeline, time split and raw details are hidden. Click \"Show process\" above to expand.)\n"),
                             ("p", "muted"))
            self._disable()
            return

        tasks = rv.get("tasks") or []
        if tasks:
            self._section(t("Main threads"), first)
            first = False
            tnotes = rv.get("task_notes") or {}
            for task in tasks:
                self.text.insert("end", f"{task.get('start', '')}–{task.get('end', '')}  ", ("time",))
                self._write_inline(task.get("label", ""), "behlabel")
                self.text.insert("end", t("　{n} min\n", n=task.get("minutes", 0)), ("behlabel", "muted"))
                self._write_sub(t("Result"), task.get("outcome", ""))
            if tnotes.get("merged"):
                self.text.insert("end", t("({n} short switches merged into their main threads; "
  "per-segment detail is in the timeline below)\n", n=tnotes["merged"]), ("p", "muted"))

        cats = (d.get("stats") or {}).get("by_category") or {}
        if cats:
            self._section(t("Time split"), first)
            first = False
            parts = [t("{cat} {n:.0f} min", cat=cat_label(k), n=float(v)) for k, v in cats.items()]
            rhythm = (d.get("stats") or {}).get("rhythm") or {}
            if rhythm.get("longest_focus_min"):
                parts.append(t("Longest focus {m} min ({at})",
  m=rhythm["longest_focus_min"], at=rhythm.get("longest_focus_at", "")))
            self.text.insert("end", "　·　".join(parts) + "\n", ("p", "muted"))

        fr = rep.get("friction") or []
        if fr:
            self._section(t("Blockers & cost"), first)
            first = False
            for it in fr:
                self.text.insert("end", "•  ", ("bullet",))
                self._write_inline(it.get("what", ""), "bullet")
                self.text.insert("end", "\n", ("bullet",))
                for label, key in ((t("Cause"), "cause"), (t("Cost"), "cost"), (t("Handling"), "fix")):
                    self._write_sub(label, it.get(key, ""))

        ins = rep.get("insight") or []
        if ins:
            self._section(t("Insights"), first)
            first = False
            for it in ins:
                self.text.insert("end", "•  ", ("bullet",))
                self._write_inline(it.get("observation", ""), "bullet")
                self.text.insert("end", "\n", ("bullet",))
                for label, key in ((t("Basis"), "evidence"), (t("Next time"), "action")):
                    self._write_sub(label, it.get(key, ""))

        for key, title in (("in_progress", t("In progress")),
                           ("blockers", t("Where it got stuck")),
                           ("decisions", t("Decisions made"))):
            items = rep.get(key) or []
            if not items:
                continue
            if key == "blockers" and fr:
                continue                    # 新的 friction 已经覆盖了
            self._section(title, first)
            first = False
            for it in items:
                text = it if isinstance(it, str) else (it.get("what") or it.get("text") or it.get("title") or json.dumps(it, ensure_ascii=False))
                self.text.insert("end", "•  ", ("bullet",))
                self._write_inline(str(text), "bullet")
                self.text.insert("end", "\n", ("bullet",))

        if rep.get("opening_md") or rep.get("summary_md"):
            self._section(t("What happened"), first)
            first = False
            if rep.get("opening_md"):
                self._write_md(rep["opening_md"])
                self.text.insert("end", "\n", ("p",))
            if rep.get("summary_md"):
                self._write_md(rep["summary_md"])

        beh = rep.get("behaviors") or []
        if beh:
            self._section(t("Activity timeline (segment by segment)"), first)
            first = False
            self._write_behaviors(beh)

        tl = rep.get("timeline") or []
        if tl:
            self._section(t("Timeline"), first)
            first = False
            for it in tl:
                if not isinstance(it, dict):
                    continue
                start = str(it.get("start", ""))[11:16] or str(it.get("start", ""))
                end = str(it.get("end", ""))[11:16] or str(it.get("end", ""))
                self.text.insert("end", f"{start}–{end}  ", ("bullet", "muted"))
                self._write_inline(f"{it.get('title', '')}", "bullet")
                self.text.insert("end", f"　{cat_label(it.get('category', ''))}\n", ("bullet", "muted"))

        refs = d.get("refs") or []
        if refs:
            self._section(t("Related documents"), first)
            first = False
            for r in refs:
                label = r.get("label") or r.get("uri") or ""
                clickable = r.get("clickable", True) and r.get("uri")
                tag = f"ref:{r.get('ref_id', label)}"
                self.text.insert("end", "↗  ", ("p", "muted"))
                if clickable:
                    self.text.insert("end", label, ("p", "chip", tag))
                    self.text.tag_bind(tag, "<Button-1>", lambda e, u=r["uri"]: self._open(u))
                    self.text.tag_bind(tag, "<Enter>",
                                       lambda e: self.text.configure(cursor="hand2"))
                    self.text.tag_bind(tag, "<Leave>",
                                       lambda e: self.text.configure(cursor="arrow"))
                else:
                    self.text.insert("end", label, ("p", "muted"))
                if r.get("kind"):
                    self.text.insert("end", f"　{r['kind']}", ("p", "muted"))
                if r.get("why"):
                    self.text.insert("end", f"　·　{r['why']}", ("p", "muted"))
                self.text.insert("end", "\n", ("p",))

        gaps = (rv.get("gaps") or {}).get("inside") or []
        if gaps:
            self._section(t("Recording gaps"), first)
            first = False
            for g in gaps:
                self.text.insert("end", t("•  {start} - {end}　{min} minutes with no record "
  "(likely away, in a meeting, or on a break)\n",
  start=g.get("start", ""), end=g.get("end", ""), min=g.get("minutes", "")),
                                 ("bullet", "muted"))

        meta = d.get("meta") or {}
        if meta.get("model") or meta.get("calls"):
            self._section(t("Generation details"), first)
            parts = [t("model {m}", m=meta.get("model", "?")), t("{n} calls", n=meta.get("calls", 0))]
            if meta.get("prompt_tokens"):
                parts.append(t("{n} input tokens", n=meta["prompt_tokens"]))
            if meta.get("completion_tokens"):
                parts.append(t("{n} output tokens", n=meta["completion_tokens"]))
            if meta.get("elapsed_ms"):
                parts.append(t("{s:.1f} s", s=meta["elapsed_ms"] / 1000))
            if meta.get("issues"):
                parts.append(t("{n} validation notes", n=len(meta["issues"])))
            self.text.insert("end", "　·　".join(parts) + "\n", ("p", "muted"))

        self._disable()

    def _open(self, uri: str):
        if not open_uri(uri):
            self.app.toast(t("Cannot open: {uri}", uri=uri), "warn")

    # -------------------------------------------------- 动作
    def _open_board(self):
        if self.selected:
            self.app.open_board(self.selected)

    def _regen(self):
        if self.selected:
            self.app.generate(self.selected, force=True)

    def _copy_md(self):
        if not self.selected:
            return
        p = paths.report_md(self.selected)
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            self.app.toast(t("This report has no Markdown file"), "warn")
            return
        self.clipboard_clear()
        self.clipboard_append(text)
        self.app.toast(t("Copied the full Markdown for {day} ({n} chars)", day=self.selected, n=len(text)))

    def _copy_done_brief(self):
        if not self.selected:
            return
        d = status.load_report(self.selected)
        if not d:
            self.app.toast(t("No report data for {day}", day=self.selected), "warn")
            return
        import render as render_mod

        brief = render_mod.done_brief_md(d)
        self.clipboard_clear()
        self.clipboard_append(brief)
        self.app.toast(t("Copied the Done List for {day} ({n} chars)", day=self.selected, n=len(brief)))

    def _toggle_process(self):
        self._show_process = not self._show_process
        if self.selected:
            self.render(self.selected)

    def _add_completed(self, day: str):
        """无需起止时间，直接补充一条今天已完成的事（F-03）。"""
        from tkinter import simpledialog

        text = simpledialog.askstring(
            t("Add completed item"),
            t("What did you finish on {day}?\n(Optional: append \" | deliverable\" for the output)", day=day),
            parent=self)
        if not text or not text.strip():
            return
        what, _, deliverable = text.partition("|")
        import manual as manual_mod

        try:
            manual_mod.add_completed(day, what.strip(), deliverable.strip())
            manual_mod.rerender_day(day)
        except ValueError as exc:
            self.app.toast(str(exc), "warn")
            return
        self.app.toast(t("Added to Completed today."))
        self.app.refresh_reports()
        self.render(day)

    def _hide_completed(self, day: str):
        """删除人工补充项或隐藏模型误判的完成项（F-03）。"""
        from tkinter import simpledialog

        d = status.load_report(day)
        if not d:
            return
        import render as render_mod

        done = render_mod.completed_items(d)
        if not done:
            self.app.toast(t("No completed items to hide"), "warn")
            return
        listing = "\n".join(f"{i + 1}. {c['what']}" for i, c in enumerate(done))
        choice = simpledialog.askstring(
            t("Hide completed item"),
            t("Enter the number of the item to remove/hide:\n\n{items}", items=listing),
            parent=self)
        if not choice or not choice.strip():
            return
        try:
            idx = int(choice.strip()) - 1
            if not 0 <= idx < len(done):
                raise ValueError
        except ValueError:
            self.app.toast(t("Invalid item number"), "warn")
            return
        import manual as manual_mod

        manual_mod.remove_completed(day, done[idx]["what"])
        manual_mod.rerender_day(day)
        self.app.toast(t("Removed from Completed today."))
        self.app.refresh_reports()
        self.render(day)

    def _run_search(self):
        """跨日检索（F-07）：接入 search.py，命中后点击直达对应日期。"""
        query = (self.search_var.get() or "").strip()
        if not query:
            self._search_active = False
            self._sig = None
            self.app.refresh_reports()
            return
        self._search_active = True

        def work():
            import search as search_mod

            cfg = cfgmod.load()
            return search_mod.search(query, days=90, cfg=cfg, limit=80, kinds=("report", "title"))

        def done(kind, payload):
            if kind != "ok":
                self.app.toast(str(payload), "warn")
                return
            res = payload or {}
            hits = res.get("hits") or []
            for w in self.list_sf.body.winfo_children():
                w.destroy()
            self._rows.clear()
            self.count_lbl.configure(text=t("{n} hits", n=len(hits)))
            if not hits:
                tk.Label(self.list_sf.body, text=t("No matches in the last 90 days.\nClear the search box to return."),
                         bg=CARD, fg=SUBTLE, font=(FONT, 9), justify="left").pack(anchor="w", padx=px(12), pady=px(14))
                return
            by_day: dict[str, str] = {}
            for h in hits:
                by_day.setdefault(h["day"], f"[{h.get('app') or h.get('kind')}] {h.get('snippet', '')}")
            for day, snip in by_day.items():
                self._add_row({"day": day, "headline": snip, "active_minutes": 0})
            first_day = next(iter(by_day))
            self.select(first_day, notify=False)

        self.app.run_bg(work, done)

    def _open_weekly(self):
        """本周完成汇总弹窗（F-06）：一键查看与复制周报完成清单。"""
        anchor = self.selected or None

        def work():
            import weekly as weekly_mod

            cfg = cfgmod.load()
            start, end = weekly_mod.week_range(anchor, cfg)
            data = weekly_mod.collect(start, end, cfg)
            return data, weekly_mod.brief_md(data)

        def done(kind, payload):
            if kind != "ok":
                self.app.toast(str(payload), "warn")
                return
            data, brief = payload
            win = tk.Toplevel(self)
            win.title(t("Weekly completed summary ({start} – {end})", start=data["start"], end=data["end"]))
            win.geometry(f"{px(640)}x{px(480)}")
            win.configure(bg=BG)
            bar = tk.Frame(win, bg=BG)
            bar.pack(fill="x", padx=px(16), pady=(px(12), px(6)))
            tk.Label(bar, text=t("{start} – {end} · {n} completed",
                                 start=data["start"], end=data["end"], n=len(data.get("completed") or [])),
                     bg=BG, fg=TEXT, font=(FONT, 11, "bold")).pack(side="left")

            def _copy_wk():
                win.clipboard_clear()
                win.clipboard_append(brief)
                self.app.toast(t("Copied weekly completed list ({n} chars)", n=len(brief)))

            def _save_wk():
                import weekly as weekly_mod

                res = weekly_mod.weekly(start=data["start"], end=data["end"])
                self.app.toast(t("Saved weekly summary: {p}", p=res["path"]))

            FlatButton(bar, t("Copy Weekly List"), _copy_wk, "primary", padx=10, pady=4, font_size=9).pack(side="right", padx=(px(6), 0))
            FlatButton(bar, t("Save Markdown"), _save_wk, "ghost", padx=10, pady=4, font_size=9).pack(side="right")

            txt = tk.Text(win, bg=CARD, fg=BODY, bd=0, highlightthickness=1, highlightbackground=LINE,
                          wrap="word", font=(FONT, 10), padx=px(14), pady=px(12))
            txt.pack(fill="both", expand=True, padx=px(16), pady=(0, px(14)))
            txt.insert("1.0", brief)
            txt.configure(state="disabled")

        self.app.run_bg(work, done)

    # -------------------------------------------------- 补录 / 遗忘 / 审核
    def _add_manual(self, day: str):
        """补一条屏幕看不到的活动：会议、外出、思考。"""
        from tkinter import simpledialog

        text = simpledialog.askstring(
            t("Add offline activity"),
            t("Add an activity for {day} that the screen could not see.\n"
  "Format: start-end name\nExample: 10:00-11:00 client meeting", day=day),
            parent=self)
        if not text:
            return
        m = re.match(r"\s*(\d{1,2}:\d{2})\s*[-–—~至]\s*(\d{1,2}:\d{2})\s+(.+)$", text)
        if not m:
            self.app.toast(t("Wrong format. Try something like 10:00-11:00 client meeting"), "warn")
            return
        import manual as manual_mod

        try:
            manual_mod.add_offline(day, m.group(1), m.group(2), m.group(3))
        except ValueError as exc:
            self.app.toast(str(exc), "warn")
            return
        self.app.toast(t("Added. Hit \"Regenerate\" to fold it into the report."))

    def _forget(self, day: str):
        ok = messagebox.askyesno(
            t("Forget this day"),
            t("This permanently deletes screenshots, events, OCR, reports, share copies and "
  "weekly summaries for {day}. It cannot be undone.\n\n"
  "Anything already sent to the model service cannot be recalled. Continue?", day=day),
            icon="warning", default="no", parent=self)
        if not ok:
            return
        self.app.forget_day(day)

    def _discard_review(self, day: str):
        import report as report_mod

        report_mod.discard_review(day)
        self.app.toast(t("Pending content discarded. Nothing was sent."))
        self.app.refresh(force=True)
        self.render(day)


# ---------------------------------------------------------------- 设置
