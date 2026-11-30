"""GUI ?????? src/gui.py ?????????????"""
from __future__ import annotations

from gui.theme import *  # noqa: F401, F403
from gui.theme import _TIME_HEAD  # noqa: F401
from gui.widgets import Card, FlatButton, ScrollFrame, StatCard  # noqa: F401


class SettingsPage(tk.Frame):
    def __init__(self, parent, app: "App"):
        super().__init__(parent, bg=BG)
        self.app = app
        sf = ScrollFrame(self, BG)
        sf.pack(fill="both", expand=True)
        self.wrap = tk.Frame(sf.body, bg=BG)
        self.wrap.pack(fill="x", padx=px(22), pady=(px(2), px(20)))

        self.vars: dict[str, tk.Variable] = {}
        self._build_language()
        self._build_llm()
        self._build_capture()
        self._build_ocr()
        self._build_report()
        self._build_privacy()
        self._build_startup()

        # 底部保存条
        bar = tk.Frame(self, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        bar.pack(side="bottom", fill="x")
        inner = tk.Frame(bar, bg=CARD)
        inner.pack(fill="x", padx=px(22), pady=px(10))
        FlatButton(inner, t("Save settings"), self._save, "primary", padx=18).pack(side="left")
        FlatButton(inner, t("Open config file"), lambda: open_uri(str(paths.CONFIG_PATH)), "ghost").pack(side="left", padx=(px(8), 0))
        FlatButton(inner, t("Reload"), self.reload_form, "ghost").pack(side="left", padx=(px(8), 0))
        self.save_hint = tk.Label(inner, text=t("Saving restarts the capture process once so the change takes effect"),
                                  bg=CARD, fg=SUBTLE, font=(FONT, 8))
        self.save_hint.pack(side="left", padx=(px(14), 0))

        self.reload_form()

    # -------------------------------------------------- 表单构件
    def _card(self, title, sub=""):
        c = Card(self.wrap, title, sub)
        c.pack(fill="x", pady=(0, px(12)))
        grid = tk.Frame(c.body, bg=CARD)
        grid.pack(fill="x")
        grid.columnconfigure(1, weight=1)
        return c, grid

    @staticmethod
    def _row(grid, r: int, label: str, ctrl, hint: str = ""):
        box = tk.Frame(grid, bg=CARD)
        box.grid(row=r, column=0, sticky="nw", pady=px(7), padx=(0, px(20)))
        tk.Label(box, text=label, bg=CARD, fg=TEXT, font=(FONT, 10)).pack(anchor="w")
        if hint:
            tk.Label(box, text=hint, bg=CARD, fg=SUBTLE, font=(FONT, 8),
                     wraplength=px(210), justify="left").pack(anchor="w", pady=(px(2), 0))
        ctrl.grid(row=r, column=1, sticky="w", pady=px(7))

    def _entry(self, parent, key: str, width=34, show=""):
        var = tk.StringVar()
        self.vars[key] = var
        e = tk.Entry(parent, textvariable=var, bg="#fbfcfe", fg=TEXT, bd=0,
                     highlightthickness=1, highlightbackground=LINE, highlightcolor=ACCENT,
                     insertbackground=TEXT, font=(FONT, 9), width=width, show=show)
        e.configure(relief="flat")
        return e

    def _spin(self, parent, key: str, lo: int, hi: int, width=8, step=1):
        var = tk.StringVar()
        self.vars[key] = var
        s = tk.Spinbox(parent, from_=lo, to=hi, increment=step, textvariable=var, width=width,
                       bg="#fbfcfe", fg=TEXT, bd=0, highlightthickness=1,
                       highlightbackground=LINE, highlightcolor=ACCENT, font=(FONT, 9),
                       buttonbackground="#eef2f7", relief="flat")
        return s

    def _check(self, parent, key: str, text: str):
        var = tk.BooleanVar()
        self.vars[key] = var
        return tk.Checkbutton(parent, text=text, variable=var, bg=CARD, fg=BODY,
                              activebackground=CARD, activeforeground=TEXT, selectcolor=CARD,
                              bd=0, highlightthickness=0, font=(FONT, 9), anchor="w",
                              cursor="hand2")

    def _combo(self, parent, key: str, values: list[str], width=22):
        var = tk.StringVar()
        self.vars[key] = var
        c = ttk.Combobox(parent, textvariable=var, values=values, state="readonly",
                         width=width, font=(FONT, 9))
        return c

    def _text(self, parent, key: str, height=3):
        box = tk.Frame(parent, bg="#fbfcfe", highlightbackground=LINE, highlightthickness=1)
        t = tk.Text(box, height=height, bg="#fbfcfe", fg=TEXT, bd=0, highlightthickness=0,
                    font=(FONT, 9), wrap="word", padx=px(6), pady=px(4), insertbackground=TEXT)
        t.pack(fill="both", expand=True)
        self.vars[key] = t
        return box

    # -------------------------------------------------- 各分组
    def _build_language(self):
        card, g = self._card(t("Language"),
                             t("Applies to the window and to the report headings"))
        self.lang_var = tk.StringVar()
        combo = ttk.Combobox(g, textvariable=self.lang_var, values=i18n.display_values(),
                             state="readonly", width=24, font=(FONT, 9))
        self._row(g, 0, t("Display language"), combo,
                  t("The window reloads when you save. A language without a translation "
                    "falls back to English"))
        self._lang_shown = self.lang_var.get()

    def _build_llm(self):
        card, g = self._card(t("Language model"), t("Any service with an OpenAI-compatible API works"))
        r = 0
        self._row(g, r, t("Endpoint"), self._entry(g, "llm.base_url"), t("e.g. https://api.deepseek.com/v1")); r += 1
        self._row(g, r, t("Model"), self._entry(g, "llm.model", width=24), t("e.g. deepseek-chat / qwen-plus")); r += 1
        key_box = tk.Frame(g, bg=CARD)
        self.key_entry = self._entry(key_box, "llm.key", width=38, show="•")
        self.key_entry.pack(side="left", ipady=px(4))
        self.key_toggle = FlatButton(key_box, t("Show"), self._toggle_key, "soft", padx=10, pady=4, font_size=8)
        self.key_toggle.pack(side="left", padx=(px(6), 0))
        FlatButton(key_box, t("Test connection"), self._test_llm, "ghost", padx=10, pady=4, font_size=8).pack(side="left", padx=(px(6), 0))
        self._row(g, r, "API Key", key_box, t("Leave blank to use the WID_LLM_API_KEY env var")); r += 1
        box = tk.Frame(card.body, bg=CARD)
        box.pack(fill="x", pady=(px(6), 0))
        self.llm_hint = tk.Label(box, text="", bg=CARD, fg=SUBTLE, font=(FONT, 8), justify="left")
        self.llm_hint.pack(anchor="w")

    def _toggle_key(self):
        hidden = str(self.key_entry.cget("show")) == "•"
        self.key_entry.configure(show="" if hidden else "•")
        self.key_toggle.set_text(t("Hide") if hidden else t("Show"))

    def _build_capture(self):
        card, g = self._card(t("Capture"), t("Saving restarts the capture process automatically"))
        r = 0
        self._row(g, r, t("Sample interval (s)"), self._spin(g, "capture.interval_sec", 5, 300),
                  t("Smaller means finer detail, at the cost of power and disk")); r += 1
        self._row(g, r, t("Pause after N minutes idle"), self._spin(g, "capture.idle_pause_sec_min", 1, 120),
                  t("Stops capturing when there is no input, so idle time is not recorded")); r += 1
        self._row(g, r, t("Min gap for the same window (s)"), self._spin(g, "capture.min_save_gap_sec", 10, 600)); r += 1
        self._row(g, r, t("JPEG quality"), self._spin(g, "capture.jpeg_quality", 30, 95),
                  t("Around 62 balances legibility and file size")); r += 1
        self._row(g, r, t("Keep screenshots"), self._check(g, "privacy.store_screenshots", t("Keep (turning this off records titles only; reports get coarser)"))); r += 1

    def _build_ocr(self):
        card, g = self._card(t("OCR"), t("OCR runs entirely on this machine; screenshots never leave it"))
        r = 0
        self._row(g, r, t("Engine"), self._combo(g, "ocr.engine",
                                            ["auto", "rapidocr", "umi_http", "umi_cli", "none"]),
                  t("auto prefers Umi, otherwise the bundled RapidOCR; none disables OCR")); r += 1
        self._row(g, r, t("Max OCR calls per day"), self._spin(g, "ocr.max_per_day", 0, 5000, width=8),
                  t("Caps model input size and processing time")); r += 1
        self._row(g, r, t("OCR the active window only"), self._check(g, "ocr.crop_active_window",
                                                      t("Recommended: full-screen captures blur small text"))); r += 1

    def _build_report(self):
        card, g = self._card(t("Reports & retention"))
        r = 0
        self._row(g, r, t("Report hour"), self._spin(g, "report.trigger_hour", 0, 23),
                  t("21:00 by default; a final version follows at 04:05")); r += 1
        self._row(g, r, t("Empty-day threshold (minutes)"), self._spin(g, "report.min_active_minutes", 0, 600)); r += 1
        self._row(g, r, t("Open the dashboard after generating"), self._check(g, "report.open_browser", t("Open the dashboard when the final report is ready"))); r += 1
        self._row(g, r, t("Review before sending"), self._check(g, "report.review_mode", t("Prepare content for review; send only after you confirm")),
                  t("When on, the scheduled run only prepares content; nothing is sent until you hit \"Approve & send\" on the Reports page")); r += 1
        self._row(g, r, t("Keep screenshots for (days)"), self._spin(g, "retention.shots_days", 1, 365),
                  t("Expired screenshots are deleted; reports are kept forever")); r += 1
        self._row(g, r, t("Keep events & OCR for (days)"), self._spin(g, "retention.events_days", 1, 365)); r += 1
        self._row(g, r, t("Keep report OCR excerpts for (days)"), self._entry(g, "retention.report_excerpt_days", width=8),
              t("Blank follows the event retention; 0 keeps none. Only appendix excerpts are removed, never the narrative")); r += 1
        self._row(g, r, t("Total data cap (GB)"), self._spin(g, "retention.max_total_gb", 1, 500),
                  t("Above the cap, the oldest screenshots go first")); r += 1

    def _build_privacy(self):
        card, g = self._card(t("Privacy"), t("Pause/block leaves only an anonymous state; regex redaction cannot catch everything"))
        r = 0
        self._row(g, r, t("Capture scope"), self._combo(g, "privacy.capture_scope", ["active_window", "all_screens"]),
                  t("Active window by default; all screens also captures background windows and other monitors")); r += 1
        self._row(g, r, t("Allow sending to the model"), self._check(g, "privacy.allow_llm", t("Allow sending redacted titles and OCR excerpts")),
                  t("When off, only a local timeline is built; even the connection test sends nothing")); r += 1
        self._row(g, r, t("Apps never recorded"), self._text(g, "privacy.blocked_apps", 3),
                  t("One process name per line, e.g. 1Password.exe; case-insensitive")); r += 1
        self._row(g, r, t("Apps recorded as time only"), self._text(g, "privacy.skip_ocr_apps", 3),
                  t("No title, no screenshot, no OCR; also filtered when older days are regenerated")); r += 1
        self._row(g, r, t("Blocked title patterns"), self._text(g, "privacy.blocked_title_patterns", 2),
                  t("One regex per line; an invalid one rejects the save instead of being ignored")); r += 1
        self._row(g, r, t("Keep the query string in shared reports"),
                  self._check(g, "share.keep_query",
                              t("Off by default: query strings often carry session ids and search terms")),
                  t("Local reports always keep it, minus sensitive values")); r += 1

    def _build_startup(self):
        card, g = self._card(t("Startup"), "")
        r = 0
        box = tk.Frame(g, bg=CARD)
        self.start_var = tk.BooleanVar()
        cb = tk.Checkbutton(box, text=t("Start recording automatically at logon"), variable=self.start_var,
                            bg=CARD, fg=BODY, activebackground=CARD, selectcolor=CARD,
                            bd=0, highlightthickness=0, font=(FONT, 9), cursor="hand2",
                            command=self._toggle_autostart)
        cb.pack(side="left")
        self._row(g, r, t("Start with Windows"), box, t("No admin needed; registers a per-user scheduled task or a Run entry")); r += 1
        dir_lbl = tk.Label(g, text=str(paths.ROOT), bg=CARD, fg=MUTED, font=(FONT, 9), cursor="hand2")
        dir_lbl.bind("<Button-1>", lambda e: open_uri(str(paths.ROOT)))
        self._row(g, r, t("Data folder"), dir_lbl, t("Click to open the folder"))

    # -------------------------------------------------- 读写
    def reload_form(self):
        cfg = cfgmod.load(reload=True)
        lang_code = i18n.normalize(cfg.get("ui.language", i18n.DEFAULT_LOCALE))
        try:
            self.lang_var.set(f"{i18n.native_name(lang_code)} ({lang_code})")
        except Exception:
            pass
        getters = {
            "llm.base_url": lambda: str(cfg.get("llm.base_url", "")),
            "llm.model": lambda: str(cfg.get("llm.model", "")),
            "llm.key": lambda: cfg.api_key(),
            "capture.interval_sec": lambda: str(int(cfg.get("capture.interval_sec", 20))),
            "capture.idle_pause_sec_min": lambda: str(int(float(cfg.get("capture.idle_pause_sec", 300)) // 60)),
            "capture.min_save_gap_sec": lambda: str(int(cfg.get("capture.min_save_gap_sec", 90))),
            "capture.jpeg_quality": lambda: str(int(cfg.get("capture.jpeg_quality", 62))),
            "privacy.store_screenshots": lambda: bool(cfg.get("privacy.store_screenshots", True)),
            "privacy.capture_scope": lambda: str(cfg.get("privacy.capture_scope", "active_window")),
            "privacy.allow_llm": lambda: bool(cfg.get("privacy.allow_llm", True)),
            "ocr.engine": lambda: str(cfg.get("ocr.engine", "auto")),
            "ocr.max_per_day": lambda: str(int(cfg.get("ocr.max_per_day", 1200))),
            "ocr.crop_active_window": lambda: bool(cfg.get("ocr.crop_active_window", True)),
            "report.trigger_hour": lambda: str(int(cfg.get("report.trigger_hour", 21))),
            "report.min_active_minutes": lambda: str(int(cfg.get("report.min_active_minutes", 20))),
            "report.open_browser": lambda: bool(cfg.get("report.open_browser", True)),
            "report.review_mode": lambda: bool(cfg.get("report.review_mode", False)),
            "share.keep_query": lambda: bool(cfg.get("share.keep_query", False)),
            "retention.shots_days": lambda: str(int(cfg.get("retention.shots_days", 7))),
            "retention.events_days": lambda: str(int(cfg.get("retention.events_days", 30))),
            "retention.report_excerpt_days": lambda: ("" if cfg.get("retention.report_excerpt_days") is None
                                                       else str(cfg.get("retention.report_excerpt_days"))),
            "retention.max_total_gb": lambda: str(int(cfg.get("retention.max_total_gb", 20))),
            "privacy.blocked_apps": lambda: "\n".join(cfg.get("privacy.blocked_apps") or []),
            "privacy.skip_ocr_apps": lambda: "\n".join(cfg.get("privacy.skip_ocr_apps") or []),
            "privacy.blocked_title_patterns": lambda: "\n".join(cfg.get("privacy.blocked_title_patterns") or []),
        }
        for key, getter in getters.items():
            var = self.vars.get(key)
            value = getter()
            try:
                if isinstance(var, tk.Text):
                    var.delete("1.0", "end")
                    var.insert("1.0", value)
                else:
                    var.set(value)
            except Exception:
                pass
        try:
            self.start_var.set(bool(autostart.status().get("installed")))
        except Exception:
            self.start_var.set(False)
        self.llm_hint.configure(
            text=(cfg.error or (t("Sending is disabled, including the connection test") if not cfg.get("privacy.allow_llm", True) else
                  t("Current: {model} @ {url}　", model=cfg.get("llm.model", ""),
  url=cfg.get("llm.base_url", ""))
                  + (t("Key configured") if cfg.has_api_key() else t("No key yet; reports will be degraded")))),
            fg=BAD_C if cfg.error else SUBTLE)
        if cfg.error:
            self.save_hint.configure(text=t("Invalid config: open the file and fix it. The placeholder defaults will not overwrite it."), fg=BAD_C)

    def _num(self, key: str, lo: int, hi: int, label: str) -> int:
        raw = str(self.vars[key].get()).strip()
        try:
            value = int(float(raw))
        except Exception:
            raise ValueError(t("{label} must be a number; it is currently \"{raw}\"", label=label, raw=raw))
        if value < lo or value > hi:
            raise ValueError(t("{label} should be between {lo} and {hi}", label=label, lo=lo, hi=hi))
        return value

    def _lines(self, key: str) -> list[str]:
        var = self.vars[key]
        text = var.get("1.0", "end") if isinstance(var, tk.Text) else str(var.get())
        return [line.strip() for line in text.splitlines() if line.strip()]

    def _save(self):
        lang_before = i18n.current()
        lang_after = i18n.code_of_display(str(self.lang_var.get()))
        try:
            updates = {
                "llm.base_url": str(self.vars["llm.base_url"].get()).strip(),
                "llm.model": str(self.vars["llm.model"].get()).strip(),
                "capture.interval_sec": self._num("capture.interval_sec", 5, 300, t("Interval")),
                "capture.idle_pause_sec": self._num("capture.idle_pause_sec_min", 1, 120, t("Idle pause")) * 60,
                "capture.min_save_gap_sec": self._num("capture.min_save_gap_sec", 10, 600, t("Min gap")),
                "capture.jpeg_quality": self._num("capture.jpeg_quality", 30, 95, t("JPEG quality")),
                "privacy.store_screenshots": bool(self.vars["privacy.store_screenshots"].get()),
                "privacy.capture_scope": str(self.vars["privacy.capture_scope"].get()),
                "privacy.allow_llm": bool(self.vars["privacy.allow_llm"].get()),
                "ocr.engine": str(self.vars["ocr.engine"].get()),
                "ocr.max_per_day": self._num("ocr.max_per_day", 0, 5000, t("Daily OCR cap")),
                "ocr.crop_active_window": bool(self.vars["ocr.crop_active_window"].get()),
                "report.trigger_hour": self._num("report.trigger_hour", 0, 23, t("Report hour")),
                "report.min_active_minutes": self._num("report.min_active_minutes", 0, 600, t("Empty-day threshold")),
                "report.open_browser": bool(self.vars["report.open_browser"].get()),
                "report.review_mode": bool(self.vars["report.review_mode"].get()),
                "share.keep_query": bool(self.vars["share.keep_query"].get()),
                "retention.shots_days": self._num("retention.shots_days", 1, 365, t("Keep screenshots for (days)")),
                "retention.events_days": self._num("retention.events_days", 1, 365, t("Event retention")),
                "retention.max_total_gb": self._num("retention.max_total_gb", 1, 500, t("Total cap")),
                "privacy.blocked_apps": self._lines("privacy.blocked_apps"),
                "privacy.skip_ocr_apps": self._lines("privacy.skip_ocr_apps"),
                "privacy.blocked_title_patterns": self._lines("privacy.blocked_title_patterns"),
                "ui.language": lang_after,
            }
            if not updates["llm.base_url"] or not updates["llm.model"]:
                raise ValueError(t("Endpoint and model are required"))
            excerpt_days = str(self.vars["retention.report_excerpt_days"].get()).strip()
            if excerpt_days and (not excerpt_days.isdecimal() or int(excerpt_days) > 36500):
                raise ValueError(t("Report excerpt days must be an integer 0-36500; leave blank to follow event retention"))
            updates["retention.report_excerpt_days"] = int(excerpt_days) if excerpt_days else None
        except ValueError as exc:
            self.app.toast(str(exc), "warn")
            return

        try:
            cfgmod.save_values(updates)
            cfgmod.save_api_key(str(self.vars["llm.key"].get()))
        except (OSError, ValueError, privacy.PrivacyError) as exc:
            self.save_hint.configure(text=t("Save did not complete: {e}", e=exc), fg=BAD_C)
            self.app.toast(t("Save did not complete. Check the config and file permissions; capture was not restarted."), "warn")
            return
        self.save_hint.configure(text=t("Saved · restarting capture to apply the new settings…"), fg=OK_C)
        self.app.toast(t("Settings saved"))

        hb = status.heartbeat()
        if hb["alive"]:
            self.app.run_bg(control.restart, self._after_restart)
        else:
            self.save_hint.configure(text=t("Saved · capture is not running; the change applies on its next start"), fg=SUBTLE)
        self.reload_form()
        if lang_after != lang_before:
            # 语言变了：整窗重建一次，否则只有新控件是英文、旧的还是中文
            self.app.relaunch()

    def _after_restart(self, kind: str, payload):
        if kind == "ok":
            ok, msg = payload
            self.save_hint.configure(text=t("Saved · {msg}", msg=msg), fg=OK_C if ok else WARN_C)
        else:
            self.save_hint.configure(text=t("Saved, but the capture process failed to restart: {p}", p=payload), fg=WARN_C)

    def _toggle_autostart(self):
        want = bool(self.start_var.get())
        try:
            if want:
                msg = autostart.install(cfgmod.load(reload=True))
            else:
                msg = autostart.uninstall()
            self.app.toast(msg)
            self.start_var.set(bool(autostart.status().get("installed")))
            self.app.invalidate_autostart()
        except Exception as exc:
            self.app.toast(t("Autostart setting failed: {e}", e=exc), "warn")
            self.start_var.set(not want)

    def _test_llm(self):
        import llm

        saved_cfg = cfgmod.load(reload=True)
        if saved_cfg.error:
            self.app.toast(saved_cfg.error, "warn")
            return
        if not saved_cfg.get("privacy.allow_llm", True) or not self.vars["privacy.allow_llm"].get():
            self.app.toast(t("Sending to the model is disabled. Allow it and save the settings first if you want to test."), "warn")
            return
        base = str(self.vars["llm.base_url"].get()).strip()
        model = str(self.vars["llm.model"].get()).strip()
        key = str(self.vars["llm.key"].get()).strip()
        if not base or not model:
            self.app.toast(t("Fill in the endpoint and model first"), "warn")
            return
        if (base.rstrip("/") != str(saved_cfg.get("llm.base_url", "")).rstrip("/")
                or model != saved_cfg.get("llm.model")):
            self.app.toast(t("Endpoint or model changed; save the settings before testing"), "warn")
            return
        if not key:
            self.app.toast(t("Enter an API key first"), "warn")
            return
        self.llm_hint.configure(text=t("Connecting…"), fg=MUTED)

        def work():
            client = llm.LLMClient(saved_cfg, self.app.log)
            client.api_key = key
            client.timeout = 25
            client.max_retries = 1
            client.chat_json(t("You are a connectivity test assistant."), t("Output only JSON: {\"ok\": true}"), max_tokens=20)
            return model

        def done(kind, payload):
            if kind == "ok":
                self.llm_hint.configure(text=t("Connection OK · {p}", p=payload), fg=OK_C)
                self.app.toast(t("Model connection OK"))
            else:
                self.llm_hint.configure(text=t("Connection failed · {p}", p=payload), fg=BAD_C)
                self.app.toast(t("Model connection failed - see the red text below"), "warn")

        self.app.run_bg(work, done)


# ---------------------------------------------------------------- 诊断
