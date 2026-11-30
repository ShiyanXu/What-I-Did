"""GUI ?????? src/gui.py ?????????????"""
from __future__ import annotations

from gui.theme import *  # noqa: F401, F403
from gui.theme import _TIME_HEAD  # noqa: F401
from gui.widgets import Card, FlatButton, ScrollFrame, StatCard  # noqa: F401


class DashPage(tk.Frame):
    def __init__(self, parent, app: "App"):
        super().__init__(parent, bg=BG)
        self.app = app
        sf = ScrollFrame(self, BG)
        sf.pack(fill="both", expand=True)
        wrap = tk.Frame(sf.body, bg=BG)
        wrap.pack(fill="x", padx=px(22), pady=(px(2), px(24)))

        # 提醒区放最上面：没配 Key、采集没跑、没自启，一进来就该看见
        self.notices = tk.Frame(wrap, bg=BG)
        self.notices.pack(fill="x")

        # 四个数字卡
        stats = tk.Frame(wrap, bg=BG)
        stats.pack(fill="x")
        for i in range(4):
            stats.columnconfigure(i, weight=1, uniform="stat")
        stats.rowconfigure(0, weight=1)
        self.c_state = StatCard(stats, t("Capture status"), t("Checking"), t("Reading heartbeat"))
        self.c_active = StatCard(stats, t("Active today"), "—", t("Visible after the 21:00 report"))
        self.c_data = StatCard(stats, t("Captured today"), "—", "—")
        self.c_disk = StatCard(stats, t("Free disk"), "—")
        for i, c in enumerate((self.c_state, self.c_active, self.c_data, self.c_disk)):
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else px(10), 0))

        # 控制条
        self.ctrl = Card(wrap, t("Capture control"), t("Closing this window does not stop recording"))
        self.ctrl.pack(fill="x", pady=(px(12), 0))
        bar = tk.Frame(self.ctrl.body, bg=CARD)
        bar.pack(fill="x")
        self.btn_start = FlatButton(bar, t("Start capture"), lambda: self.app.start_daemon(), "primary")
        self.btn_stop = FlatButton(bar, t("Stop capture"), lambda: self.app.stop_daemon(), "ghost")
        self.btn_pause = FlatButton(bar, t("Pause 30 min"), lambda: self.app.pause(30), "soft")
        self.btn_resume = FlatButton(bar, t("Resume capture"), lambda: self.app.resume(), "soft")
        for b in (self.btn_start, self.btn_stop, self.btn_pause, self.btn_resume):
            b.pack(side="left", padx=(0, px(8)))
        FlatButton(bar, t("Open full dashboard"), lambda: self.app.open_board(), "ghost").pack(side="right")
        self.btn_gen = FlatButton(bar, t("Generate report now"), lambda: self.app.generate(), "primary")
        self.btn_gen.pack(side="right", padx=(0, px(8)))

        self.ctrl_hint = tk.Label(self.ctrl.body, text="", bg=CARD, fg=SUBTLE, font=(FONT, 8), justify="left")
        self.ctrl_hint.pack(anchor="w", pady=(px(10), 0))

        # 今日行为时间轴
        self.tl = Card(wrap, t("Today's activity timeline"), t("The strip is colored by activity; hover a segment to see what it was."))
        self.tl.pack(fill="x", pady=(px(12), 0))
        self.tl_now = tk.Label(self.tl.body, text="", bg=CARD, fg=MUTED, font=(FONT, 9), anchor="w")
        self.tl_now.pack(fill="x", pady=(0, px(6)))
        self.strip = tk.Canvas(self.tl.body, bg=CARD, height=px(56), highlightthickness=0, bd=0)
        self.strip.pack(fill="x")
        self.strip.bind("<Configure>", lambda e: self._draw_strip())
        self.strip.bind("<Motion>", self._hover_strip)
        self._segs: list[dict] = []
        self._beh_sig = None
        self._empty_hint = t("No activity blocks yet today. The report runs at 21:00, after which the full timeline appears here.")
        self.legend = tk.Frame(self.tl.body, bg=CARD)
        self.legend.pack(fill="x", pady=(px(8), 0))
        self.blist = tk.Frame(self.tl.body, bg=CARD)
        self.blist.pack(fill="x", pady=(px(4), 0))

        # 最近两周
        self.wk = Card(wrap, t("Last 14 days"), t("Click a bar to open that day's report"))
        self.wk.pack(fill="x", pady=(px(12), 0))
        self.week = tk.Canvas(self.wk.body, bg=CARD, height=px(96), highlightthickness=0, bd=0)
        self.week.pack(fill="x")
        self.week.bind("<Configure>", lambda e: self._draw_week())
        self.week.bind("<Button-1>", self._click_week)
        self._week_days: list[dict] = []

        self._week_sig = None

    # -------------------------------------------------- 时间线
    def _draw_strip(self):
        c = self.strip
        c.delete("all")
        w = c.winfo_width()
        if w <= 1:
            return
        top = px(6)
        h = px(26)
        c.create_rectangle(0, top, w, top + h, fill="#eef2f7", outline="")
        for seg in self._segs:
            x0 = seg["s"] / 1440 * w
            x1 = max(x0 + px(2), seg["e"] / 1440 * w)
            c.create_rectangle(x0, top, min(w, x1), top + h,
                               fill=seg["color"], outline="", tags=("seg",))
        for hh in range(0, 25, 3):
            x = hh / 24 * w
            c.create_line(x, top + h + px(2), x, top + h + px(5), fill="#cbd3e0")
            anchor = "nw" if hh == 0 else ("ne" if hh == 24 else "n")
            c.create_text(x, top + h + px(8), text=f"{hh:02d}", fill=SUBTLE, font=(FONT, 7), anchor=anchor)

    def _hover_strip(self, event):
        if not self._segs:
            self.tl_now.configure(text=self._empty_hint, fg=SUBTLE)
            return
        w = self.strip.winfo_width() or 1
        minute = event.x / w * 1440
        for seg in self._segs:
            if seg["s"] <= minute <= seg["e"]:
                self.tl_now.configure(text=seg["tip"], fg=TEXT)
                return
        self.tl_now.configure(text="", fg=MUTED)

    def set_behaviors(self, segs: list[dict], items: list[dict], empty_hint: str = "",
                      source: str = ""):
        """色带 + 行为清单。签名没变就不重建，避免 3 秒轮询把界面刷得闪。"""
        self._segs = segs
        if empty_hint:
            self._empty_hint = empty_hint
        sig = tuple((it.get("start"), it.get("end"), it.get("label")) for it in items)
        if sig == self._beh_sig:
            self._draw_strip()
            return
        self._beh_sig = sig
        self._draw_strip()

        if not items:
            self.tl_now.configure(text=self._empty_hint, fg=SUBTLE)
        else:
            total = sum(int(it.get("minutes") or 0) for it in items)
            tail = t("· Activity labels come from the model") if source == "model" else t("· Activity labels come from local rules; the model's reading replaces them after the report")
            self.tl_now.configure(
                text=t("{n} segments · covering {dur}　{tail}",
  n=len(items), dur=fmt_dur(total), tail=tail), fg=SUBTLE)

        for w in self.legend.winfo_children():
            w.destroy()
        seen: list[str] = []
        for it in items:
            v = it.get("verb") or "admin"
            if v not in seen:
                seen.append(v)
        for v in seen[:8]:
            box = tk.Frame(self.legend, bg=CARD)
            box.pack(side="left", padx=(0, px(12)))
            dot = tk.Canvas(box, width=px(8), height=px(8), bg=CARD, highlightthickness=0)
            dot.create_rectangle(0, 0, px(8), px(8), fill=VERB_COLOR.get(v, "#94a3b8"), outline="")
            dot.pack(side="left", padx=(0, px(5)))
            tk.Label(box, text=verb_label(v), bg=CARD, fg=MUTED,
                     font=(FONT, 8)).pack(side="left")

        for w in self.blist.winfo_children():
            w.destroy()
        shown = items[:12]
        for it in shown:
            row = tk.Frame(self.blist, bg=CARD)
            row.pack(fill="x", pady=px(2))
            tk.Label(row, text=f"{it.get('start', '')}–{it.get('end', '')}", bg=CARD, fg=SUBTLE,
                     font=(MONO, 8), width=12, anchor="w").pack(side="left")
            tk.Label(row, text=t("{n} min", n=it.get("minutes", 0)), bg=CARD, fg=SUBTLE,
                     font=(FONT, 8), width=5, anchor="w").pack(side="left")
            dot = tk.Canvas(row, width=px(7), height=px(7), bg=CARD, highlightthickness=0)
            dot.create_oval(0, 0, px(7), px(7),
                            fill=VERB_COLOR.get(it.get("verb") or "admin", "#94a3b8"), outline="")
            dot.pack(side="left", padx=(0, px(7)))
            tk.Label(row, text=it.get("label") or "", bg=CARD, fg=TEXT,
                     font=(FONT, 9, "bold"), anchor="w").pack(side="left")
            detail = it.get("detail") or ""
            if detail:
                lbl = tk.Label(row, text="　" + detail, bg=CARD, fg=MUTED, font=(FONT, 8), anchor="w")
                lbl.pack(side="left", fill="x", expand=True)
        if len(items) > len(shown):
            tk.Label(self.blist, text=t("…{n} more segments; open the Reports page after the report to see them all",
  n=len(items) - len(shown)),
                     bg=CARD, fg=SUBTLE, font=(FONT, 8)).pack(anchor="w", pady=(px(4), 0))

    def set_timeline(self, segs: list[dict], empty_hint: str = ""):
        self.set_behaviors(segs, [], empty_hint)

    # -------------------------------------------------- 两周
    def set_weeks(self, days: list[dict]):
        self._week_days = days
        self._draw_week()

    def _draw_week(self):
        c = self.week
        c.delete("all")
        w = c.winfo_width()
        if w <= 1 or not self._week_days:
            return
        n = len(self._week_days)
        gap = px(6)
        col = (w - gap * (n - 1)) / n
        base = px(56)
        top_pad = px(12)
        peak = max([d.get("minutes", 0) for d in self._week_days] + [60])
        for i, d in enumerate(self._week_days):
            x0 = i * (col + gap)
            ratio = (d.get("minutes", 0) / peak) if peak else 0
            h = max(px(3), int(base * ratio))
            c.create_rectangle(x0, top_pad + base - h, x0 + col, top_pad + base,
                               fill=shade(ratio), outline="", tags=(f"d{i}",))
            if d.get("minutes", 0) > 0:
                c.create_text(x0 + col / 2, top_pad + base - h - px(6), text=fmt_dur(d["minutes"]),
                              fill=SUBTLE, font=(FONT, 7), anchor="s")
            c.create_text(x0 + col / 2, top_pad + base + px(8), text=short_date(d["day"]),
                          fill=MUTED if d.get("minutes") else SUBTLE, font=(FONT, 7), anchor="n")
            if d.get("is_today"):
                c.create_line(x0, top_pad + base + px(2), x0 + col, top_pad + base + px(2),
                              fill=ACCENT, width=px(2))

    def _click_week(self, event):
        if not self._week_days:
            return
        w = self.week.winfo_width() or 1
        n = len(self._week_days)
        gap = px(6)
        col = (w - gap * (n - 1)) / n
        idx = int(event.x / (col + gap))
        if 0 <= idx < n:
            self.app.open_report(self._week_days[idx]["day"])

    # -------------------------------------------------- 刷新
    def refresh(self, snap: dict):
        hb = snap["heartbeat"]
        pause = snap["paused"]
        if snap.get("privacy_error"):
            self.c_state.set_value(t("Content processing stopped"), snap["privacy_error"], BAD_C)
        elif pause:
            until = pause.get("until") or ""
            tail = t(", resumes at {t}", t=timeutil.parse(until).strftime("%H:%M")) if until else t("(resume manually)")
            self.c_state.set_value(t("Paused"), t("paused at {at}{tail}", at=(pause.get("paused_at") or "")[11:16], tail=tail), WARN_C)
        elif hb["alive"]:
            app_name = (hb["raw"].get("app") or "").replace(".exe", "")
            self.c_state.set_value(t("Running"), t("{age}s since last heartbeat · {app}", age=hb["age"], app=app_name or "idle"), OK_C)
        else:
            self.c_state.set_value(t("Not running"), t("Not recording now. Hit \"Start capture\"."), BAD_C)

        tr = snap["today_report"]
        if tr["exists"]:
            self.c_active.set_value(fmt_dur(tr["active_minutes"]),
                                 t("{n} blocks · today's report is ready", n=tr["block_count"]))
        else:
            self.c_active.set_value("—", t("Runs at 21:00 automatically; the button on the right works too"))

        self.c_data.set_value(t("{n} shots", n=snap["shots"]),
                           t("{a:,} events · {b:.0f} MB", a=snap["events"], b=snap["day_size_mb"]))

        disk = snap["disk_free_gb"]
        self.c_disk.set_value(f"{disk:.0f} GB" if disk is not None else "—",
                           t("drive {drive} · data in {name}", drive=paths.ROOT.drive, name=paths.ROOT.name),
                           BAD_C if (disk is not None and disk < 5) else TEXT)

        # 按钮可用性
        self.btn_start.set_enabled(not hb["alive"])
        self.btn_stop.set_enabled(hb["alive"])
        self.btn_pause.set_enabled(hb["alive"] and not pause)
        self.btn_resume.set_enabled(bool(pause))

        pending = hb["raw"].get("pending_ocr") or 0
        self.ctrl_hint.configure(
            text=(t("Data folder {root}    ·    sample interval {sec}s"
  "    ·    OCR queue {q}    ·    OCR today: {ok} ok / {fail} failed",
  root=paths.ROOT, sec=snap["interval_sec"], q=pending,
  ok=hb["raw"].get("ocr_ok", 0), fail=hb["raw"].get("ocr_failed", 0))))

        self._render_notices(snap)
        self._refresh_timeline(snap)
        self._refresh_weeks(snap)

    def _refresh_timeline(self, snap: dict):
        day = snap["workday"]
        nxt = next_run_label((snap.get("report") or {}).get("next_at", ""))
        if nxt:
            self.tl.sub_lbl.configure(text=t("Strip colored by activity · next auto report {nxt}", nxt=nxt))
        d = status.load_report(day) or {}
        rep = d.get("report") or {}
        beh = rep.get("behaviors") or []
        if beh:
            segs = behavior_mod.timeline_segments(beh)
            src = "model" if d.get("status") == "ok" else "local"
            self.set_behaviors(segs, beh, source=src)
            return
        live = status.live_behaviors(day, cfgmod.load())
        if live:
            self.set_behaviors(behavior_mod.timeline_segments(live), live, source="local")
        else:
            self.set_behaviors([], [], t("No activity blocks yet. Once capture starts this shows a live timeline; after the 21:00 report it becomes the model's reading of each segment."))

    def _refresh_weeks(self, snap: dict):
        today = snap["workday"]
        days = []
        base = timeutil.parse_day(today)
        from datetime import timedelta

        report_map = {r["day"]: r for r in snap["reports"]}
        for i in range(13, -1, -1):
            d = (base - timedelta(days=i)).strftime("%Y-%m-%d")
            item = report_map.get(d)
            days.append({"day": d, "minutes": (item or {}).get("active_minutes", 0), "is_today": d == today})
        sig = tuple((d["day"], d["minutes"]) for d in days)
        if sig != self._week_sig:
            self._week_sig = sig
            self.set_weeks(days)

    def _render_notices(self, snap: dict):
        items = []
        if snap.get("privacy_error"):
            items.append((BAD_C, t("Invalid configuration: capture and sending are stopped"), snap["privacy_error"],
                          t("Open config"), lambda: open_uri(str(paths.CONFIG_PATH))))
        elif not snap.get("allow_llm", True):
            items.append((MUTED, t("Local-only mode"), t("Model requests are disabled; reports use the local timeline"),
                          t("Settings"), lambda: self.app.show("settings")))
        sched = snap.get("report") or {}
        review = snap.get("review") or {}
        if review and not review.get("error"):
            items.append((WARN_C, t("Content is waiting for your approval"),
                          t("Target {model}, about {chars} chars; the model is not called until you confirm",
  model=review.get("model") or "model", chars=review.get("chars", 0)),
                          t("Review"),
                          lambda d=review.get("day"): (self.app.open_report(d) if d
                                                       else self.app.show("reports"))))
        if sched.get("overdue"):
            day = sched.get("overdue_day") or ""
            why = sched.get("overdue_why") or t("Scheduled run did not finish")
            items.append((BAD_C, t("No report for {day} yet", day=day[5:]),
                          t("Current status is \"{why}\"; use the button on the right to catch up", why=why), t("Generate now"),
                          lambda d=day: self.app.generate(d or None, force=True)))
        if not snap["has_key"] and snap.get("allow_llm", True) and not snap.get("privacy_error"):
            items.append((WARN_C, t("No model API key configured"), t("Reports fall back to a timeline and lose details like which file you were editing"),
                          t("Settings"), lambda: self.app.show("settings")))
        if not snap["heartbeat"]["alive"] and not snap["paused"]:
            items.append((BAD_C, t("Capture is not running"), t("Current work is not being recorded"),
                          t("Start capture"), lambda: self.app.start_daemon()))
        if not self.app.autostart_installed():
            items.append((MUTED, t("Autostart is not registered"), t("Recording will not resume automatically after a reboot"),
                          t("Register now"), lambda: self.app.enable_autostart()))
        elif not self.app.report_task_installed():
            items.append((MUTED, t("Report schedule is not registered"),
                          t("If capture stops or the machine is off at 21:00, the report is not filled in automatically"),
                          t("Register now"), lambda: self.app.enable_autostart()))
        if snap["today_report"]["exists"] and snap["today_report"]["status"] == "degraded":
            items.append((MUTED, t("Today's report is degraded"), t("Cause: the model is missing or the call failed, so the page is timeline-only"),
                          t("View"), lambda: self.app.show("reports")))
        sig = tuple((t, a) for _, t, _, a, _ in items)
        if sig == getattr(self, "_notice_sig", None):
            return
        self._notice_sig = sig
        for w in self.notices.winfo_children():
            w.destroy()
        for color, title, desc, action, cmd in items:
            row = tk.Frame(self.notices, bg=CARD, highlightbackground=LINE, highlightthickness=1)
            row.pack(fill="x", pady=(0, px(10)))
            inner = tk.Frame(row, bg=CARD)
            inner.pack(fill="x", padx=px(14), pady=px(10))
            dot = tk.Canvas(inner, width=px(8), height=px(8), bg=CARD, highlightthickness=0)
            dot.create_oval(0, 0, px(8), px(8), fill=color, outline="")
            dot.pack(side="left", padx=(0, px(10)))
            tk.Label(inner, text=title, bg=CARD, fg=TEXT, font=(FONT, 10, "bold")).pack(side="left")
            tk.Label(inner, text=desc, bg=CARD, fg=MUTED, font=(FONT, 9)).pack(side="left", padx=(px(10), 0))
            FlatButton(inner, action, cmd, "soft", padx=10, pady=4, font_size=9).pack(side="right")


# ---------------------------------------------------------------- 日报
