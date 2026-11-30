"""GUI ?????? src/gui.py ?????????????"""
from __future__ import annotations

from gui.theme import *  # noqa: F401, F403
from gui.theme import _TIME_HEAD  # noqa: F401
from gui.widgets import Card, FlatButton, ScrollFrame, StatCard  # noqa: F401


from gui.page_dash import DashPage
from gui.page_diag import DiagPage
from gui.page_reports import ReportsPage
from gui.page_settings import SettingsPage


def nav_items() -> list[tuple[str, str, str]]:
    """左侧导航项（key, 显示名, 图标）。

    同样是「英文源 + 调用时翻译」：写成模块级列表的话，切语言后菜单会停在旧语言，
    这正是 v1.2 里报出来的那个 bug（内容页已经是中文，左侧仍是 Overview/Reports）。
    """
    return [("dash", t("Overview"), "dash"), ("reports", t("Reports"), "report"),
            ("settings", t("Settings"), "gear"), ("diag", t("Diagnostics"), "pulse")]


class App(tk.Tk):
    def __init__(self, shot_path: str | None = None, shot_page: str | None = None,
                 shot_day: str | None = None):
        super().__init__()
        self.withdraw()
        self.shot_path = shot_path
        self.shot_page = shot_page
        self.shot_day = shot_day
        self.cfg = cfgmod.load()
        self.log = None
        try:
            import logging_setup

            self.log = logging_setup.setup("gui", console=False)
        except Exception:
            pass
        self._q: queue.Queue = queue.Queue()
        self._busy = 0
        self._autostart_cache: tuple[float, bool] | None = None
        self._lock_handle = None
        self.snap: dict = {}
        self.current = ""
        self._diag_ran = False
        self.tray = None                 # 系统托盘（装不上就退化成「关窗口=退出」）
        self._tray_hint = False
        self._autostarted = False
        self.relaunch_requested = False   # 改语言后要求整窗重建

        self._setup_window()
        self._setup_style()
        self._build_shell()
        self._build_pages()
        self.show("dash")

        self.bind("<F5>", lambda e: self.refresh(force=True))
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(60, self._reveal)
        self.after(120, self._drain)
        self.after(400, lambda: self.refresh(force=True))
        self.after(3000, self._auto_tick)

    # -------------------------------------------------- 初始化
    def _setup_window(self):
        font_name = FONT
        try:
            self.tk.call("tk", "scaling", self.winfo_fpixels("1i") / 72.0)
        except Exception:
            pass
        scale = max(1.0, self.winfo_fpixels("1i") / 96.0)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        # 高 DPI 下窗口会按比例放大，先夹到屏幕尺寸内，避免超出屏幕看不见底部
        scale = max(0.85, min(scale, sw * 0.94 / 1080.0, sh * 0.90 / 740.0))

        families = set(tkfont.families(self))
        for name in ("Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI"):
            if name in families:
                font_name = name
                break
        mono_name = "Cascadia Mono" if "Cascadia Mono" in families else ("Consolas" if "Consolas" in families else "Courier New")
        set_scale(scale, font_name, mono_name)

        w, h = px(1080), px(740)
        x = max(0, (sw - w) // 2)
        y = max(0, (sh - h) // 2 - px(20))
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.minsize(min(px(940), int(sw * 0.8)), min(px(620), int(sh * 0.8)))
        self.title(t(TITLE))
        self.configure(bg=BG)
        icon = paths.BUNDLE / "assets" / "app.ico"
        try:
            if icon.exists():
                self.iconbitmap(str(icon))
        except Exception:
            pass

    def _setup_style(self):
        st = ttk.Style(self)
        try:
            st.theme_use("clam")
        except Exception:
            pass
        st.configure("TCombobox", fieldbackground="#fbfcfe", background=CARD,
                     bordercolor=LINE, lightcolor=LINE, darkcolor=LINE,
                     arrowcolor=MUTED, padding=px(5), relief="flat")
        st.map("TCombobox", fieldbackground=[("readonly", "#fbfcfe")],
               bordercolor=[("focus", ACCENT)], arrowcolor=[("active", TEXT)])
        st.configure("Vertical.TScrollbar", background="#d7dbe4", troughcolor=BG,
                     bordercolor=BG, arrowcolor=MUTED, arrowsize=px(10), width=px(9))
        st.map("Vertical.TScrollbar", background=[("active", "#c3c9d6")])

    def _build_shell(self):
        shell = tk.Frame(self, bg=BG)
        shell.pack(fill="both", expand=True)

        # 侧栏
        side = tk.Frame(shell, bg=SIDEBAR, width=px(198))
        side.pack(side="left", fill="y")
        side.pack_propagate(False)

        brand = tk.Frame(side, bg=SIDEBAR)
        brand.pack(fill="x", padx=px(18), pady=(px(22), px(26)))
        logo = tk.Canvas(brand, width=px(30), height=px(30), bg=SIDEBAR, highlightthickness=0)
        logo.create_rectangle(px(1), px(1), px(29), px(29), fill="#2563eb", outline="")
        for i, hh in enumerate((8, 15, 21)):
            logo.create_line(px(7), px(hh), px(23), px(hh), fill="#ffffff", width=px(2))
        logo.create_line(px(7), px(8), px(7), px(21), fill="#93c5fd", width=px(2))
        logo.pack(side="left")
        box = tk.Frame(brand, bg=SIDEBAR)
        box.pack(side="left", padx=(px(10), 0))
        tk.Label(box, text="What-IDid", bg=SIDEBAR, fg="#f8fafc",
                 font=(FONT, 12, "bold")).pack(anchor="w")
        tk.Label(box, text=t("Automatic work log"), bg=SIDEBAR, fg="#7c8698", font=(FONT, 8)).pack(anchor="w")

        self.nav_items = {}
        for key, label, icon in nav_items():
            item = tk.Frame(side, bg=SIDEBAR, cursor="hand2")
            item.pack(fill="x", padx=px(10), pady=px(2))
            bar = tk.Frame(item, bg=SIDEBAR, width=px(3))
            bar.pack(side="left", fill="y")
            ico = self._nav_icon(item, icon, "#94a3b8")
            ico.pack(side="left", padx=(px(12), px(10)), pady=px(9))
            lbl = tk.Label(item, text=label, bg=SIDEBAR, fg="#cbd5e1", font=(FONT, 10), anchor="w")
            lbl.pack(side="left", fill="x", expand=True, pady=px(9))
            for w in (item, ico, lbl):
                w.bind("<Button-1>", lambda e, k=key: self.show(k))
                w.bind("<Enter>", lambda e, i=item, l=lbl: self._hover_nav(i, l, True))
                w.bind("<Leave>", lambda e, i=item, l=lbl: self._hover_nav(i, l, False))
            self.nav_items[key] = {"frame": item, "bar": bar, "icon": ico, "label": lbl}

        foot = tk.Frame(side, bg=SIDEBAR)
        foot.pack(side="bottom", fill="x", padx=px(18), pady=px(16))
        tk.Label(foot, text=f"v{VERSION}", bg=SIDEBAR, fg="#5b6779", font=(FONT, 8)).pack(anchor="w")
        dirlbl = tk.Label(foot, text=str(paths.ROOT), bg=SIDEBAR, fg="#78849a", font=(FONT, 7),
                          wraplength=px(160), justify="left", cursor="hand2", anchor="w")
        dirlbl.pack(anchor="w", pady=(px(2), 0))
        dirlbl.bind("<Button-1>", lambda e: open_uri(str(paths.ROOT)))

        # 主区
        main = tk.Frame(shell, bg=BG)
        main.pack(side="left", fill="both", expand=True)

        header = tk.Frame(main, bg=BG)
        header.pack(fill="x", padx=px(22), pady=(px(18), px(8)))
        tbox = tk.Frame(header, bg=BG)
        tbox.pack(side="left")
        self.title_lbl = tk.Label(tbox, text="", bg=BG, fg=TEXT, font=(FONT, 16, "bold"))
        self.title_lbl.pack(anchor="w")
        self.sub_lbl = tk.Label(tbox, text="", bg=BG, fg=MUTED, font=(FONT, 9))
        self.sub_lbl.pack(anchor="w", pady=(px(2), 0))

        pill = tk.Frame(header, bg=BG)
        pill.pack(side="right")
        self.pill = tk.Frame(pill, bg="#ffffff", highlightbackground=LINE, highlightthickness=1)
        self.pill.pack(side="right")
        self.pill_dot = tk.Canvas(self.pill, width=px(9), height=px(9), bg="#ffffff", highlightthickness=0)
        self.pill_dot.pack(side="left", padx=(px(10), px(6)), pady=px(7))
        self.pill_lbl = tk.Label(self.pill, text=t("Checking"), bg="#ffffff", fg=MUTED, font=(FONT, 8))
        self.pill_lbl.pack(side="left", padx=(0, px(10)))
        FlatButton(pill, t("Refresh"), lambda: self.refresh(force=True), "ghost", padx=10, pady=5, font_size=9).pack(side="right", padx=(0, px(8)))

        self.container = tk.Frame(main, bg=BG)
        self.container.pack(fill="both", expand=True)
        self.container.rowconfigure(0, weight=1)
        self.container.columnconfigure(0, weight=1)

        # 轻提示
        self._toast_lbl = tk.Label(self, text="", bg="#111827", fg="#f8fafc", font=(FONT, 9),
                                   padx=px(16), pady=px(9))
        self._toast_job = None

    def _nav_icon(self, parent, kind: str, color: str):
        c = tk.Canvas(parent, width=px(16), height=px(16), bg=SIDEBAR, highlightthickness=0)
        k = px
        if kind == "dash":
            for dx in (0, 8):
                for dy in (0, 8):
                    c.create_rectangle(k(1) + k(dx), k(1) + k(dy), k(6) + k(dx), k(6) + k(dy),
                                       outline=color, width=1)
        elif kind == "report":
            c.create_rectangle(k(2), k(1), k(14), k(15), outline=color, width=1)
            for i, yy in enumerate((5, 8, 11)):
                c.create_line(k(5), k(yy), k(11 - i), k(yy), fill=color, width=1)
        elif kind == "gear":
            c.create_oval(k(4.5), k(4.5), k(11.5), k(11.5), outline=color, width=1)
            c.create_oval(k(7), k(7), k(9), k(9), outline=color, width=1)
            c.create_line(k(8), k(1), k(8), k(3), fill=color)
            c.create_line(k(8), k(13), k(8), k(15), fill=color)
            c.create_line(k(1), k(8), k(3), k(8), fill=color)
            c.create_line(k(13), k(8), k(15), k(8), fill=color)
        else:
            c.create_line(k(1), k(8), k(4), k(8), k(6), k(3), k(9), k(13), k(11), k(8), k(15), k(8),
                          fill=color, width=1)
        return c

    def _hover_nav(self, item, label, entering: bool):
        key = next((k for k, v in self.nav_items.items() if v["frame"] is item), None)
        if key and key == self.current:
            return
        bg = SIDEBAR_SEL if entering else SIDEBAR
        item.configure(bg=bg)
        label.configure(bg=bg)

    def _build_pages(self):
        self.pages = {
            "dash": DashPage(self.container, self),
            "reports": ReportsPage(self.container, self),
            "settings": SettingsPage(self.container, self),
            "diag": DiagPage(self.container, self),
        }
        for p in self.pages.values():
            p.grid(row=0, column=0, sticky="nsew")
            p.grid_remove()
        self.current = ""

    # -------------------------------------------------- 导航
    def show(self, key: str):
        if key not in self.pages:
            return
        for k, frame in self.pages.items():
            frame.grid() if k == key else frame.grid_remove()
        self.current = key
        for k, item in self.nav_items.items():
            sel = k == key
            bg = SIDEBAR_SEL if sel else SIDEBAR
            item["frame"].configure(bg=bg)
            item["label"].configure(bg=bg, fg="#f1f5f9" if sel else "#cbd5e1")
            item["bar"].configure(bg=ACCENT if sel else bg)
            item["icon"].configure(bg=bg)
        titles = {
            "dash": (t("Overview"), t("Today at a glance")),
            "reports": (t("Reports"), t("Daily records, outcomes and traceable evidence")),
            "settings": (t("Settings"), t("Capture, OCR, model and privacy")),
            "diag": (t("Diagnostics"), t("Start here when something looks wrong")),
        }
        head, sub = titles.get(key, ("", ""))
        self.title_lbl.configure(text=head)
        self.sub_lbl.configure(text=sub)
        if key == "reports":
            self.refresh_reports()
        if key == "settings":
            self.pages["settings"].reload_form()
        if key == "diag" and not self._diag_ran:
            self._diag_ran = True
            self.after(120, self.pages["diag"].run_doctor)

    # -------------------------------------------------- 刷新
    def _auto_tick(self):
        try:
            self.refresh()
        except Exception:
            traceback.print_exc()
        # 收起到托盘后不用 3 秒一刷，省电也省 IO
        hidden = self.state() == "withdrawn"
        self.after(15000 if hidden else 3000, self._auto_tick)

    def refresh(self, force: bool = False):
        prev = self.snap.get("today_report", {}).get("exists") if self.snap else None
        self.snap = status.snapshot(cfgmod.load())
        self._update_pill()
        self.pages["dash"].refresh(self.snap)
        self._update_tray_tip()
        if prev is False and self.snap["today_report"]["exists"]:
            self.toast(t("Today's report is ready - switch to \"Reports\""), "ok")
        if self.current == "reports":
            self.refresh_reports()

    def refresh_reports(self):
        snap = self.snap or status.snapshot(cfgmod.load())
        self.pages["reports"].set_index(snap["reports"])

    def _update_pill(self):
        if not self.snap:
            return
        hb = self.snap["heartbeat"]
        pause = self.snap["paused"]
        if self._busy:
            text, color = t("Working…"), ACCENT
        elif self.snap.get("privacy_error"):
            text, color = t("Config error · content processing stopped"), BAD_C
        elif pause:
            text, color = t("Paused"), WARN_C
        elif hb["alive"]:
            text, color = t("Recording · {age}s", age=hb["age"]), OK_C
        else:
            text, color = t("Not running"), BAD_C
        self.pill_lbl.configure(text=text, fg=color if self._busy or hb["alive"] or pause else MUTED)
        self.pill_dot.delete("all")
        self.pill_dot.create_oval(0, 0, px(9), px(9), fill=color, outline="")

    def autostart_state(self) -> dict:
        import time

        now = time.time()
        if self._autostart_cache and now - self._autostart_cache[0] < 60:
            return self._autostart_cache[1]
        try:
            st = autostart.status()
        except Exception:
            st = {}
        self._autostart_cache = (now, st or {})
        return self._autostart_cache[1]

    def autostart_installed(self) -> bool:
        return bool(self.autostart_state().get("installed"))

    def report_task_installed(self) -> bool:
        return bool(self.autostart_state().get("report_task"))

    def invalidate_autostart(self):
        self._autostart_cache = None
        self.refresh(force=True)

    # -------------------------------------------------- 后台任务
    def run_bg(self, fn, done=None):
        self._busy += 1
        self._update_pill()

        def worker():
            try:
                res = ("ok", fn())
            except Exception as exc:
                traceback.print_exc()
                res = ("err", f"{type(exc).__name__}: {exc}")
            self._q.put((done, res))

        threading.Thread(target=worker, daemon=True).start()

    def _drain(self):
        try:
            while True:
                done, (kind, payload) = self._q.get_nowait()
                self._busy = max(0, self._busy - 1)
                if callable(done):
                    try:
                        done(kind, payload)
                    except Exception:
                        traceback.print_exc()
                self._update_pill()
        except queue.Empty:
            pass
        if self.tray is not None:
            try:
                self.tray.poll()          # 托盘线程收到的事件在这里回到主线程
            except Exception:
                traceback.print_exc()
        self.after(120, self._drain)

    def toast(self, text: str, level: str = "info"):
        color = {"info": "#111827", "warn": "#92400e", "ok": "#065f46"}.get(level, "#111827")
        self._toast_lbl.configure(text=text, bg=color)
        self._toast_lbl.place(relx=0.5, rely=1.0, anchor="s", y=-px(22))
        self._toast_lbl.lift()
        if self._toast_job:
            self.after_cancel(self._toast_job)
        self._toast_job = self.after(4200, self._toast_lbl.place_forget)

    # -------------------------------------------------- 动作
    def start_daemon(self):
        def work():
            import time

            ok, msg = control.start()
            if ok:
                time.sleep(2.2)          # 让守护进程先落一次心跳
            return ok, msg

        def done(kind, payload):
            if kind != "ok":
                self.toast(t("Start failed: {p}", p=payload), "warn")
                return
            ok, msg = payload
            self.toast(msg, "ok" if ok else "info")
            self.refresh(force=True)

        self.run_bg(work, done)

    def stop_daemon(self):
        def done(kind, payload):
            if kind != "ok":
                self.toast(t("Stop failed: {p}", p=payload), "warn")
                return
            ok, msg = payload
            self.toast(msg, "ok" if ok else "warn")
            self.refresh(force=True)

        self.run_bg(control.stop, done)

    def pause(self, minutes: int):
        ok, msg = control.pause(minutes)
        self.toast(msg, "ok" if ok else "warn")
        self.refresh(force=True)

    def resume(self):
        ok, msg = control.resume()
        self.toast(msg)
        self.refresh(force=True)

    def enable_autostart(self):
        try:
            msg = autostart.install(cfgmod.load(reload=True))
        except Exception as exc:
            self.toast(t("Registration failed: {e}", e=exc), "warn")
            return
        self.toast(msg, "ok")
        self.invalidate_autostart()

    def generate(self, day: str | None = None, force: bool = True):
        day = day or (self.snap.get("workday") if self.snap else None) or \
            timeutil.workday_of(timeutil.now(), cfgmod.load().cutoff_hour)
        self.toast(t("Generating the report for {day}…", day=day))

        def work():
            import report as report_mod

            cfg = cfgmod.load(reload=True)
            log = self.log
            if log is None:
                import logging_setup

                log = logging_setup.setup("gui", console=False)
            return report_mod.generate(day, cfg, log, reason="gui", force=force, open_browser=False)

        def done(kind, payload):
            if kind != "ok":
                self.toast(t("Generation failed: {p}", p=payload), "warn")
                return
            res = payload or {}
            st = res.get("status")
            if st == "ok":
                self.toast(t("Report for {day} is ready", day=day))
            elif st == "degraded":
                self.toast(res.get("degraded_reason") or t("Local timeline version generated"), "warn")
            elif st == "nodata":
                self.toast(t("{day} has no usable records yet; let it run for a while", day=day))
            elif st == "busy":
                self.toast(t("Another report is being generated; give it a few seconds"))
            elif st == "empty":
                self.toast(t("{day} had too little activity; treated as an empty day", day=day))
            elif st == "skipped":
                self.toast(t("A newer version exists; no rerun needed"))
            elif st == "awaiting_review":
                self.toast(t("Content prepared for review; nothing is sent until you confirm on the Reports page"), "info")
            else:
                self.toast(t("Finished: {st}", st=res.get("status") or res.get("reason") or t("Unknown state")), "warn")
            self.refresh(force=True)
            self.refresh_reports()
            if st in ("ok", "degraded", "empty", "awaiting_review"):
                self.show("reports")
                self.pages["reports"].select(day)
            if st in ("ok", "degraded") and self.tray.installed():
                try:
                    cfg = cfgmod.load()
                    if cfg.get("ui.notify_on_report", True):
                        import render as render_mod

                        rep_doc = status.load_report(day) or {}
                        n_done = len(render_mod.completed_items(rep_doc, cfg=cfg))
                        self.tray.notify(
                            t("Daily report ready ({day})", day=day),
                            tn(n_done,
                               "{n} item completed today. Click to review or add.",
                               "{n} items completed today. Click to review or add."),
                        )
                except Exception:
                    pass

        self.run_bg(work, done)

    def approve_review(self, day: str):
        """按用户确认过的内容真正外发：发送的必须就是刚才预览的那一份。"""
        self.toast(t("Generating the report for {day} from the confirmed content…", day=day))

        def work():
            import report as report_mod

            cfg = cfgmod.load(reload=True)
            log = self.log
            if log is None:
                import logging_setup

                log = logging_setup.setup("gui", console=False)
            return report_mod.generate(day, cfg, log, reason="review", force=True,
                                       open_browser=False, approved=True)

        def done(kind, payload):
            if kind != "ok":
                self.toast(t("Send failed: {p}", p=payload), "warn")
                return
            res = payload or {}
            st = res.get("status")
            if st == "ok":
                self.toast(t("Report for {day} is ready", day=day))
            elif st == "degraded":
                self.toast(res.get("degraded_reason") or t("Local timeline version generated"), "warn")
            elif st == "awaiting_review":
                self.toast(t("Still in review mode; please confirm again"), "warn")
            else:
                self.toast(t("Finished: {st}", st=st or t("Unknown state")), "warn")
            self.refresh(force=True)
            self.refresh_reports()
            self.pages["reports"].select(day)

        self.run_bg(work, done)

    def forget_day(self, day: str):
        """整日遗忘：删原始与派生数据。调用方必须已经做过二次确认。"""
        def work():
            import forget as forget_mod
            import logging_setup

            cfg = cfgmod.load(reload=True)
            log = logging_setup.setup("gui", console=False)
            return forget_mod.forget_day(day, cfg, log)

        def done(kind, payload):
            if kind != "ok":
                self.toast(t("Delete failed: {p}", p=payload), "warn")
                return
            res = payload or {}
            removed = len(res.get("derived") or [])
            self.toast(t("Forgot {day} ({n} items deleted); content already sent cannot be recalled",
  day=day, n=removed), "ok")
            self.refresh(force=True)
            self.refresh_reports()
            self.pages["reports"].show_placeholder(t("Records for {day} deleted", day=day), day=day)

        self.run_bg(work, done)

    def open_board(self, day: str | None = None):
        day = day or (self.snap.get("workday") if self.snap else None)
        target = paths.web_day(day) if day else None
        if not (target and target.exists()):
            target = paths.WEB / "index.html"
        if not target.exists():
            self.toast(t("No dashboard yet. Hit \"Generate report now\" first."), "warn")
            return
        open_uri(str(target))

    def open_report(self, day: str):
        self.show("reports")
        page = self.pages["reports"]
        page.select(day)
        if day not in page._rows:
            self.toast(t("No report for {day} yet", day=day))

    # -------------------------------------------------- 生命周期
    def _reveal(self):
        self.deiconify()
        self.lift()
        try:
            self.focus_force()
        except Exception:
            pass
        if self.shot_path:
            if self.shot_page:
                self.show(self.shot_page)
            if self.shot_day:
                self.pages["reports"].select(self.shot_day)
            self.after(900, lambda: self._shot_when_idle(self.shot_path))
            return
        self._setup_tray()
        self.after(900, self._maybe_start_capture)

    # -------------------------------------------------- 托盘
    def _setup_tray(self):
        if self.tray is not None:
            return
        try:
            import tray as traymod

            icon = traymod.Tray(
                self,
                paths.BUNDLE / "assets" / "app.ico",
                tip=t("What-IDid · Work Log"),
                on_command=self._tray_command,
                on_activate=self._restore_window,
            )
            if icon.install():
                self.tray = icon
                icon.set_menu(self._tray_menu())
                self._update_tray_tip()
            else:
                self.log and self.log.warning(t("Tray icon failed to install: %s"), icon.last_error)
        except Exception:
            traceback.print_exc()

    def _tray_menu(self):
        snap = self.snap or {}
        running = bool(snap.get("running"))
        paused = bool(snap.get("paused"))
        if running:
            collect = t("Pause capture for 30 minutes")
        elif paused:
            collect = t("Resume capture")
        else:
            collect = t("Start capture")
        return [
            (t("Open main window"), CMD_SHOW, True),
            ("-", 0, False),
            (collect, CMD_COLLECT, True),
            (t("Generate today's report now"), CMD_REPORT, bool(snap.get("has_key"))),
            (t("Diagnostics & cleanup"), CMD_DIAG, True),
            ("-", 0, False),
            (t("Quit (stops capture)"), CMD_QUIT, True),
        ]

    def _tray_command(self, cmd: int):
        if cmd == CMD_SHOW:
            self._restore_window()
        elif cmd == CMD_COLLECT:
            self._toggle_collect()
        elif cmd == CMD_REPORT:
            self.generate(None, force=True)
        elif cmd == CMD_DIAG:
            self._restore_window()
            self.show("diag")
        elif cmd == CMD_QUIT:
            self._quit()

    def _toggle_collect(self):
        snap = self.snap or {}
        if snap.get("running"):
            ok, msg = control.pause(30)
        elif snap.get("paused"):
            ok, msg = control.resume()
        else:
            self._restore_window()
            self.start_daemon()
            return
        self.toast(msg, "ok" if ok else "warn")
        self.refresh(force=True)

    def _update_tray_tip(self):
        if self.tray is None:
            return
        snap = self.snap or {}
        if not snap:
            return
        self.tray.set_menu(self._tray_menu())
        if snap.get("running"):
            tip = t("What-IDid · Recording")
        elif snap.get("paused"):
            tip = t("What-IDid · Paused")
        else:
            tip = t("What-IDid · Capture stopped")
        self.tray.set_tip(tip)

    def _restore_window(self):
        try:
            self.deiconify()
            self.state("normal")
            self.lift()
            self.focus_force()
        except Exception:
            pass
        try:
            self.refresh(force=True)
        except Exception:
            pass

    def _maybe_start_capture(self):
        """带着 Key 打开界面时顺手把采集拉起来——否则「关掉窗口继续记录」是句空话。"""
        if self._autostarted:
            return
        self._autostarted = True
        snap = self.snap or {}
        if not snap or snap.get("running") or snap.get("paused"):
            return
        if not snap.get("has_key"):
            return
        ok, _msg = control.start()
        if ok:
            self.toast(t("Capture started in the background; closing the window keeps it running"))
            self.refresh(force=True)

    def _shot_when_idle(self, path: str, tries: int = 60):
        """等后台任务都收尾再截图，否则抓到的是「处理中…」。"""
        if self._busy and tries > 0:
            self.after(250, lambda: self._shot_when_idle(path, tries - 1))
            return
        self.after(400, lambda: self._self_shot(path))

    def _self_shot(self, path: str):
        """开发自检用：显式导出本窗口的屏幕像素；只应对隔离的合成数据使用。

        必须先把窗口置顶再抓：否则用户正在用的窗口会盖在上面，抓到的是别人的界面。
        """
        try:
            self.attributes("-topmost", True)
            self.lift()
            self.update_idletasks()
            self.update()
            self.after(180, lambda: self._grab_self(path))
        except Exception:
            traceback.print_exc()
            self.destroy()

    def _grab_self(self, path: str):
        try:
            self.update_idletasks()
            self.update()
            from PIL import ImageGrab
            import capture
            import winapi

            cfg = cfgmod.load()
            fg = winapi.foreground_info()
            reason = privacy.capture_reason(cfg, fg, 0, winapi.is_locked(), force=True)
            if (reason or privacy.should_skip_ocr(fg.get("app", ""), cfg)
                    or fg.get("pid") != os.getpid()):
                raise privacy.PrivacyError(t("The privacy policy or the foreground window does not allow exporting a screenshot"))
            self.pages["settings"].key_entry.configure(show="•")
            self.update_idletasks()

            x, y = self.winfo_rootx(), self.winfo_rooty()
            w, h = self.winfo_width(), self.winfo_height()
            im = ImageGrab.grab(bbox=(x, y, x + w, y + h))
            latest = cfgmod.load()
            if (privacy.capture_reason(latest, fg, 0, winapi.is_locked(), force=True)
                    or not capture.same_foreground(fg, winapi.foreground_info())
                    or cfg.get("privacy", {}) != latest.get("privacy", {})):
                raise privacy.PrivacyError(t("The window or privacy policy changed during capture; no image was exported"))
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            im.save(path)
            print(f"[shot] {path} {im.size}")
        except Exception:
            traceback.print_exc()
        finally:
            self.destroy()

    def _on_close(self):
        """点 × 只是收起界面，采集与托盘图标都留着。"""
        if self.tray is not None:
            self.withdraw()
            if not self._tray_hint:
                self._tray_hint = True
                self.tray.notify(t("What-IDid is still recording in the background"),
                                 t("Right-click the tray icon to reopen or quit (look under ^ in the taskbar)"))
            return
        self._quit()

    def _quit(self):
        snap = self.snap or {}
        running = bool(snap.get("running"))
        if running:
            hidden = self.state() == "withdrawn"
            if hidden:
                self.deiconify()
            ok = messagebox.askyesno(
                t("Quit What-IDid"),
                t("Quitting stops capture. Everything recorded so far is kept, and it carries on next time.\n\nIf you only want to hide the window and keep recording, choose \"No\"."),
                parent=self)
            if not ok:
                if hidden:
                    self.withdraw()
                return
        try:
            control.stop()
        except Exception:
            pass
        if self.tray is not None:
            try:
                self.tray.remove()
            except Exception:
                pass
            self.tray = None
        self._release_lock()
        self.destroy()

    def relaunch(self):
        """换语言后整窗重建。

        不另起进程：新进程会和本进程抢 gui.lock，结果是新窗口一闪就退、
        旧窗口也跟着关掉。改由 main() 的循环重建一次，数据与托盘都留在进程内。
        """
        self.relaunch_requested = True
        if self.tray is not None:
            try:
                self.tray.remove()
            except Exception:
                pass
            self.tray = None
        self._release_lock()
        self.destroy()

    def _release_lock(self):
        if not self._lock_handle:
            return
        try:
            import msvcrt

            self._lock_handle.seek(0)
            msvcrt.locking(self._lock_handle.fileno(), msvcrt.LK_UNLCK, 1)
        except Exception:
            pass
        self._lock_handle = None


def _single_instance():
    """已有窗口就把它提到前台并退出，避免双击多次开一堆。"""
    try:
        paths.ensure_dirs()
        handle = open(paths.STATE / "gui.lock", "a+")
    except OSError:
        return open(os.devnull, "w")
    try:
        import msvcrt

        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        return handle
    except OSError:
        pass
    except Exception:
        return handle

    try:
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, TITLE)
        if hwnd:
            user32.ShowWindow(hwnd, 9)          # SW_RESTORE
            user32.SetForegroundWindow(hwnd)
    except Exception:
        pass
    return None


def _apply_locale() -> str:
    """按配置切界面语言。

    窗口标题也要跟着变，而且它参与 `FindWindowW` 的单实例查找，所以必须在这里
    一起改，不能只改控件文案。
    """
    global TITLE
    try:
        code = cfgmod.load(reload=True).get("ui.language", i18n.DEFAULT_LOCALE)
    except Exception:
        code = i18n.DEFAULT_LOCALE
    i18n.set_locale(code)
    TITLE = t("What-IDid · Work Log")
    return i18n.current()


def main(shot_path: str | None = None, shot_page: str | None = None,
         shot_day: str | None = None) -> int:
    import sys

    if sys.stdout is None:                      # 窗口化 exe 里 stdout 是 None
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")

    try:
        import winapi

        winapi.set_dpi_aware()
    except Exception:
        pass

    # 界面文案的语言：默认英文，配置里 ui.language 可以是 zh-CN / auto
    _apply_locale()
    while True:
        handle = _single_instance()
        if handle is None:
            print(t("Already running; switched to the foreground"))
            return 0

        app = App(shot_path=shot_path, shot_page=shot_page, shot_day=shot_day)
        app._lock_handle = handle
        try:
            app.mainloop()
        finally:
            try:
                if app.tray is not None:
                    app.tray.remove()
            except Exception:
                pass
            try:
                if app._lock_handle:
                    app._lock_handle.close()
            except Exception:
                pass
        if not app.relaunch_requested:
            return 0
        _apply_locale()          # 语言变了：重新读配置，再开一轮窗口


if __name__ == "__main__":
    raise SystemExit(main())
