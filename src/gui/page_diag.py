"""GUI ?????? src/gui.py ?????????????"""
from __future__ import annotations

from gui.theme import *  # noqa: F401, F403
from gui.theme import _TIME_HEAD  # noqa: F401
from gui.widgets import Card, FlatButton, ScrollFrame, StatCard  # noqa: F401


class DiagPage(tk.Frame):
    def __init__(self, parent, app: "App"):
        super().__init__(parent, bg=BG)
        self.app = app
        wrap = tk.Frame(self, bg=BG)
        wrap.pack(fill="both", expand=True, padx=px(22), pady=(px(2), px(22)))

        bar = tk.Frame(wrap, bg=BG)
        bar.pack(fill="x")
        FlatButton(bar, t("Run checks"), self.run_doctor, "primary").pack(side="left")
        FlatButton(bar, t("OCR test"), self.run_ocr, "ghost").pack(side="left", padx=(px(8), 0))
        FlatButton(bar, t("Open log folder"), lambda: open_uri(str(paths.LOGS)), "ghost").pack(side="left", padx=(px(8), 0))
        FlatButton(bar, t("Open data folder"), lambda: open_uri(str(paths.ROOT)), "ghost").pack(side="left", padx=(px(8), 0))
        FlatButton(bar, t("Cleanup preview"), self.run_clean, "ghost").pack(side="left", padx=(px(8), 0))
        self.summary = tk.Label(bar, text="", bg=BG, fg=MUTED, font=(FONT, 9))
        self.summary.pack(side="right")

        card = Card(wrap, pad=0)
        card.pack(fill="both", expand=True, pady=(px(12), 0))
        self.sf = ScrollFrame(card.body, CARD)
        self.sf.pack(fill="both", expand=True, padx=px(14), pady=px(12))
        self.hint = None
        self._set_hint(t("Hit \"Run checks\" to inspect the environment"))

    def _set_hint(self, text: str):
        self.hint = tk.Label(self.sf.body, text=text, bg=CARD, fg=SUBTLE, font=(FONT, 9),
                             justify="left", anchor="w", wraplength=px(700))
        self.hint.pack(anchor="w")

    def run_doctor(self):
        self._clear()
        self._set_hint(t("Running checks…"))
        self.app.run_bg(lambda: doctor.run(cfgmod.load(reload=True)), self._show)

    def _clear(self):
        for w in self.sf.body.winfo_children():
            w.destroy()
        self.hint = None

    def _show(self, kind: str, payload):
        self._clear()
        if kind != "ok":
            tk.Label(self.sf.body, text=t("Checks failed: {p}", p=payload), bg=CARD, fg=BAD_C, font=(FONT, 9)).pack(anchor="w")
            return
        rows = payload
        s = doctor.summary(rows)
        self.summary.configure(text=t("{ok} ok / {warn} warnings / {fail} failed",
  ok=s["ok"], warn=s["warn"], fail=s["fail"]))
        for level, name, detail in rows:
            color = OK_C if level == doctor.OK else (WARN_C if level == doctor.WARN else BAD_C)
            row = tk.Frame(self.sf.body, bg=CARD)
            row.pack(fill="x", pady=px(3))
            dot = tk.Canvas(row, width=px(8), height=px(8), bg=CARD, highlightthickness=0)
            dot.create_oval(0, 0, px(8), px(8), fill=color, outline="")
            dot.pack(side="left", padx=(0, px(10)))
            tk.Label(row, text=name, bg=CARD, fg=TEXT, font=(FONT, 9, "bold"), width=10,
                     anchor="w").pack(side="left")
            tk.Label(row, text=detail, bg=CARD, fg=MUTED, font=(FONT, 9),
                     anchor="w", justify="left", wraplength=px(560)).pack(side="left", fill="x", expand=True)

    def run_ocr(self):
        self._clear()
        self._set_hint(t("Capturing and running OCR (the first run loads the model, 5-15 s)…"))

        def work():
            import ocr

            return ocr.recognize_screen(cfgmod.load(reload=True))

        self.app.run_bg(work, self._show_ocr)

    def _show_ocr(self, kind: str, payload):
        self._clear()
        if kind != "ok":
            tk.Label(self.sf.body, text=t("OCR failed: {p}", p=payload), bg=CARD, fg=BAD_C, font=(FONT, 9)).pack(anchor="w")
            return
        res = payload
        head = t("engine {engine} · status {status} · {ms} ms · {chars} chars", engine=res.get("engine") or "—", status=res.get("status"), ms=res.get("ms"), chars=len(res.get("text") or ""))
        tk.Label(self.sf.body, text=head, bg=CARD, fg=TEXT, font=(FONT, 9, "bold")).pack(anchor="w")
        if res.get("error"):
            tk.Label(self.sf.body, text=res["error"], bg=CARD, fg=BAD_C, font=(FONT, 8)).pack(anchor="w", pady=(px(4), 0))
        body = tk.Text(self.sf.body, height=14, bg="#fbfcfe", fg=BODY, bd=1, relief="flat",
                       font=(MONO, 9), wrap="word", highlightbackground=LINE, highlightthickness=1)
        body.pack(fill="both", expand=True, pady=(px(8), 0))
        body.insert("1.0", (res.get("text") or t("(no text recognized)"))[:3000])
        body.configure(state="disabled")

    def run_clean(self):
        self._clear()
        self._set_hint(t("Measuring reclaimable data (nothing is deleted)…"))

        def work():
            import retention

            return retention.clean(cfgmod.load(reload=True), self.app.log, dry_run=True)

        def done(kind, payload):
            self._clear()
            if kind != "ok":
                tk.Label(self.sf.body, text=t("Cleanup preview failed: {p}", p=payload), bg=CARD, fg=BAD_C, font=(FONT, 9)).pack(anchor="w")
                return
            s = payload or {}
            if s.get("status") == "busy":
                self._set_hint(s.get("reason", t("A report job is already running; try the preview again shortly")), WARN_C)
                return
            lines = [
                t("{n} screenshots can be deleted", n=s.get("removed_shots", 0)),
                t("{mb:.0f} MB can be freed", mb=s.get("freed_mb", 0)),
                t("{n} expired day folders", n=len(s.get("removed_days") or []))
                + (f"（{', '.join(s.get('removed_days') or [])[:120]}）" if s.get("removed_days") else ""),
                t("{b} OCR excerpts in {r} reports can be cleared",
  b=s.get("excerpt_blocks", 0), r=len(s.get("excerpt_reports") or [])),
                "",
                t("Preview only; no files are deleted. Automatic cleanup runs in the capture process after clean_hour (04:00 by default)."),
                t("Only OCR excerpts in the local report appendix are cleared; narrative, titles, external references and Obsidian copies are untouched."),
                *(s.get("errors") or []),
            ]
            for line in lines:
                tk.Label(self.sf.body, text=line, bg=CARD, fg=BODY, font=(FONT, 9),
                         justify="left", anchor="w").pack(anchor="w", pady=px(1))

        self.app.run_bg(work, done)


# ---------------------------------------------------------------- 主窗口
