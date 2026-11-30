"""本地确定性完成信号（可选，默认关闭，零新增依赖）。

目的：弥补 20 秒截屏可能漏掉瞬间完成动作（如 git commit、保存交付文件）的短板。
严守隐私边界：
- 默认 `signals.enabled = false`，仅当用户显式开启并配置白名单目录/仓库时生效；
- 只读查询，不修改任何仓库或文件；
- 只提取提交标题/短哈希与相对文件名，不读取文件内容；
- 返回前全部经过 `privacy.redact` 脱敏。
"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

import privacy
import timeutil

_SKIP_DIRS = {
    ".git", ".svn", ".hg", "node_modules", "__pycache__", ".venv", "venv",
    "dist", "build", ".idea", ".vscode", ".codegraph", "target", ".pytest_cache",
}
_SKIP_EXTS = {
    ".pyc", ".pyo", ".tmp", ".log", ".bak", ".swp", ".lock", ".db-journal",
    ".exe", ".dll", ".pyd", ".so", ".o", ".obj",
}


def _git_commits(repo_path: Path, ws: datetime, we: datetime, author: str,
                 limit: int, cfg) -> list[dict]:
    if not repo_path.is_dir():
        return []
    cmd = [
        "git", "-C", str(repo_path), "--no-pager", "log",
        "--since", ws.isoformat(),
        "--until", we.isoformat(),
        "--no-merges",
        f"--max-count={max(1, limit)}",
        "--pretty=format:%h\t%aI\t%s",
    ]
    if author:
        cmd.append(f"--author={author}")
    kwargs: dict = {
        "capture_output": True,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "timeout": 8,
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.run(cmd, **kwargs)
    except (OSError, subprocess.SubprocessError):
        return []
    if proc.returncode != 0 or not proc.stdout.strip():
        return []

    repo_name = repo_path.name
    out: list[dict] = []
    for line in proc.stdout.splitlines():
        parts = line.split("\t", 2)
        if len(parts) != 3:
            continue
        sha, iso_at, subject = parts[0].strip(), parts[1].strip(), parts[2].strip()
        if not subject:
            continue
        hm = iso_at[11:16] if len(iso_at) >= 16 else ""
        clean_subj = privacy.redact(subject, cfg)[:140]
        out.append({
            "kind": "git_commit",
            "repo": repo_name,
            "time": hm,
            "sha": sha[:10],
            "label": clean_subj,
            "deliverable": f"{repo_name} ({sha[:7]})",
        })
    return out


def _watched_files(root_dir: Path, ws_ts: float, we_ts: float, limit: int, cfg) -> list[dict]:
    if not root_dir.is_dir():
        return []
    found: list[tuple[float, Path]] = []
    max_scan = 4000
    scanned = 0
    for cur, dirs, files in os.walk(root_dir):
        dirs[:] = [d for d in dirs if d not in _SKIP_DIRS and not d.startswith(".")]
        for fn in files:
            scanned += 1
            if scanned > max_scan:
                break
            if fn.startswith(".") or fn.startswith("~$"):
                continue
            p = Path(cur) / fn
            if p.suffix.lower() in _SKIP_EXTS:
                continue
            try:
                mtime = p.stat().st_mtime
            except OSError:
                continue
            if ws_ts <= mtime <= we_ts:
                found.append((mtime, p))
        if scanned > max_scan:
            break

    found.sort(key=lambda pair: -pair[0])
    out: list[dict] = []
    base_name = root_dir.name
    for mtime, p in found[:limit]:
        try:
            rel = p.relative_to(root_dir).as_posix()
        except ValueError:
            rel = p.name
        hm = datetime.fromtimestamp(mtime, tz=timeutil.TZ).strftime("%H:%M")
        clean_rel = privacy.redact(rel, cfg)[:140]
        out.append({
            "kind": "file_changed",
            "dir": base_name,
            "time": hm,
            "label": clean_rel,
            "deliverable": f"{base_name}/{clean_rel}",
        })
    return out


def collect(day: str, cfg, window_start: datetime | None = None,
            window_end: datetime | None = None) -> list[dict]:
    """按配置收集当天的本地完成信号（Git 提交 + 白名单目录变更文件）。"""
    if not cfg.get("signals.enabled", False):
        return []
    if window_start is None or window_end is None:
        window_start, window_end = timeutil.day_window(day, cfg.cutoff_hour)

    max_items = max(1, min(100, int(cfg.get("signals.max_items", 25) or 25)))
    author = str(cfg.get("signals.git_author", "") or "").strip()
    git_repos = cfg.get("signals.git_repos", []) or []
    watch_dirs = cfg.get("signals.watch_dirs", []) or []

    results: list[dict] = []
    for raw in git_repos:
        if len(results) >= max_items:
            break
        s = str(raw or "").strip()
        if not s:
            continue
        results.extend(_git_commits(
            Path(os.path.expanduser(s)), window_start, window_end,
            author, max_items - len(results), cfg,
        ))

    ws_ts, we_ts = window_start.timestamp(), window_end.timestamp()
    for raw in watch_dirs:
        if len(results) >= max_items:
            break
        s = str(raw or "").strip()
        if not s:
            continue
        results.extend(_watched_files(
            Path(os.path.expanduser(s)), ws_ts, we_ts,
            max_items - len(results), cfg,
        ))

    return results[:max_items]


def prompt_section(items: list[dict]) -> list[str]:
    """格式化成注入 digest 的本地完成信号段（A 档直接证据）。"""
    if not items:
        return []
    lines = [
        "",
        "## 本地完成信号（只读扫描白名单仓库/目录得到的高置信度 A 档事实，可直接写入 completed）",
    ]
    for it in items:
        kind = it.get("kind")
        hm = it.get("time") or ""
        if kind == "git_commit":
            lines.append(f"- [Git 提交] {hm} {it.get('deliverable', '')}：{it.get('label', '')}")
        else:
            lines.append(f"- [文件保存] {hm} {it.get('deliverable', '')}")
    return lines
