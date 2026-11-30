"""人工修订与线下活动补录。

数据落在 `data/<day>/manual.json`，与自动产物完全分离：
- 重跑、重生成、retention 清理都不会动它；
- 每次生成日报时重新套用一遍——"用户修订永远赢"。

结构（只增字段，缺项按空处理）：
{
  "offline": [            # 线下活动：屏幕看不到的工作（会议、外出、思考）
    {"start": "10:00", "end": "11:00", "label": "线下会议", "note": "…"}
  ],
  "completed": [          # 人工补充/确认的已完成事项（无需起止时间）
    {"what": "敲定接口评审方案", "deliverable": "评审结论", "project": ""}
  ],
  "hidden_completed": [   # 隐藏/删除的模型误判完成项（按 what 精确匹配）
    "…"
  ],
  "behavior_overrides": [ # 行为段改标：改模型给的 verb/label
    {"seg_id": "seg-03", "verb": "meeting", "label": "评审日报方案", "note": "…"}
  ],
  "notes": ""             # 给当天日报的一句话备注
}
"""
from __future__ import annotations

from i18n import t

import json

import paths
import render


def path(day: str):
    return paths.day_dir(day) / "manual.json"


def empty() -> dict:
    return {
        "offline": [],
        "completed": [],
        "hidden_completed": [],
        "behavior_overrides": [],
        "notes": "",
    }


def load(day: str) -> dict:
    p = path(day)
    if not p.exists():
        return empty()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return empty()
    if not isinstance(data, dict):
        return empty()
    data.setdefault("offline", [])
    data.setdefault("completed", [])
    data.setdefault("hidden_completed", [])
    data.setdefault("behavior_overrides", [])
    data.setdefault("notes", "")
    data["offline"] = [o for o in data["offline"] if isinstance(o, dict) and o.get("label")]
    data["completed"] = [c for c in data["completed"] if isinstance(c, dict) and str(c.get("what") or "").strip()]
    data["hidden_completed"] = [str(x).strip() for x in (data.get("hidden_completed") or []) if str(x or "").strip()]
    data["behavior_overrides"] = [o for o in data["behavior_overrides"]
                                  if isinstance(o, dict) and o.get("seg_id")]
    data["notes"] = str(data["notes"] or "")[:1000]
    return data


def save(day: str, data: dict) -> None:
    p = path(day)
    p.parent.mkdir(parents=True, exist_ok=True)
    render.write_text_atomic(p, json.dumps(data, ensure_ascii=False, indent=2))


def _norm_hm(v) -> str:
    """'9:5' -> '09:05'；小时/分钟越界返回空串（不能让 25:00 混进时间轴）。"""
    s = str(v or "").strip()
    hh, _, mm = s.partition(":")
    try:
        h, m = int(hh), int(mm)
    except ValueError:
        return ""
    if not 0 <= h <= 23 or not 0 <= m <= 59 or not mm.strip():
        return ""
    return f"{h:02d}:{m:02d}"


def add_offline(day: str, start: str, end: str, label: str, note: str = "") -> dict:
    """补录一条线下活动（时间只支持当天 HH:MM，跨午夜请拆成两条）。

    同一时段同一名称视为重复补录：只更新备注，不叠加两条一样的记录。
    """
    data = load(day)
    s, e = _norm_hm(start), _norm_hm(end)
    if not s or not e:
        raise ValueError(t("Time must be HH:MM (00:00–23:59); got {start} – {end}",
                           start=start, end=end))
    if e <= s:
        raise ValueError(t("End time must be later than start time "
                           "(split spans across midnight into two entries)"))
    name = str(label or "").strip()
    if not name:
        raise ValueError(t("label cannot be empty"))
    clean = {
        "start": s, "end": e,
        "label": name[:60],
        "note": str(note or "").strip()[:200],
    }
    for old in data["offline"]:
        if (old.get("start"), old.get("end"), old.get("label")) == (s, e, clean["label"]):
            if clean["note"]:
                old["note"] = clean["note"]
            save(day, data)
            return data
    data["offline"].append(clean)
    save(day, data)
    return data


def set_override(day: str, seg_id: str, verb: str = "", label: str = "", note: str = "") -> dict:
    """改某一段行为的标签；verb 留空表示沿用模型结果。"""
    data = load(day)
    seg_id = str(seg_id or "").strip()
    if not seg_id:
        raise ValueError(t("seg_id cannot be empty"))
    if not (verb or label or note):
        raise ValueError(t("Fill in at least one of verb / label / note"))
    data["behavior_overrides"] = [o for o in data["behavior_overrides"] if o.get("seg_id") != seg_id]
    data["behavior_overrides"].append({
        "seg_id": seg_id,
        "verb": str(verb or "").strip(),
        "label": str(label or "").strip()[:28],
        "note": str(note or "").strip()[:160],
    })
    save(day, data)
    return data


def set_notes(day: str, notes: str) -> dict:
    data = load(day)
    data["notes"] = str(notes or "").strip()[:1000]
    save(day, data)
    return data


def add_completed(day: str, what: str, deliverable: str = "", project: str = "") -> dict:
    """补充一条今天已完成的事（无需填起止时间）。重复 what 时更新产出与项目标签。"""
    text = str(what or "").strip()
    if not text:
        raise ValueError(t("Completed item cannot be empty"))
    data = load(day)
    clean = {
        "what": text[:200],
        "deliverable": str(deliverable or "").strip()[:200],
        "project": str(project or "").strip()[:40],
    }
    # 如果之前隐藏过同一条，重新添加时解除隐藏
    data["hidden_completed"] = [x for x in data["hidden_completed"] if x != clean["what"]]
    for old in data["completed"]:
        if old.get("what") == clean["what"]:
            if clean["deliverable"]:
                old["deliverable"] = clean["deliverable"]
            if clean["project"]:
                old["project"] = clean["project"]
            save(day, data)
            return data
    data["completed"].append(clean)
    save(day, data)
    return data


def remove_completed(day: str, what: str) -> dict:
    """删除一条人工补充的完成项；若它是模型生成的完成项，则加入隐藏名单。"""
    text = str(what or "").strip()
    if not text:
        raise ValueError(t("Completed item cannot be empty"))
    data = load(day)
    before = len(data["completed"])
    data["completed"] = [c for c in data["completed"] if c.get("what") != text]
    if len(data["completed"]) == before and text not in data["hidden_completed"]:
        data["hidden_completed"].append(text)
    save(day, data)
    return data


def hide_completed(day: str, what: str) -> dict:
    """隐藏模型误判的完成项（重跑日报时继续生效）。"""
    text = str(what or "").strip()
    if not text:
        raise ValueError(t("Completed item cannot be empty"))
    data = load(day)
    if text not in data["hidden_completed"]:
        data["hidden_completed"].append(text)
    save(day, data)
    return data


def apply_overrides(report_data: dict, mdata: dict) -> None:
    """把 manual.json 套用到日报数据上（report 在模型校验之后调用）。"""
    if not isinstance(report_data, dict):
        return
    behaviors = report_data.get("behaviors") or []
    for ov in mdata.get("behavior_overrides") or []:
        for it in behaviors:
            if it.get("seg_id") != ov.get("seg_id"):
                continue
            if ov.get("verb"):
                it["verb"] = str(ov["verb"]).strip()
            if ov.get("label"):
                it["label"] = str(ov["label"]).strip()[:28]
            if ov.get("note"):
                it["detail"] = str(ov["note"]).strip()[:160]
            it["source"] = "manual"
            it["confidence"] = "high"

    # 人工补充与隐藏的完成项：用户修订永远赢
    hidden = {str(x).strip() for x in (mdata.get("hidden_completed") or []) if str(x or "").strip()}
    completed = [
        c for c in (report_data.get("completed") or [])
        if isinstance(c, dict) and str(c.get("what") or "").strip()
        and str(c.get("what") or "").strip() not in hidden
    ]
    seen_what = {str(c.get("what") or "").strip() for c in completed}
    for mc in mdata.get("completed") or []:
        if not isinstance(mc, dict):
            continue
        what = str(mc.get("what") or "").strip()
        if not what or what in hidden:
            continue
        entry = {
            "what": what[:200],
            "deliverable": str(mc.get("deliverable") or "").strip()[:200],
            "evidence": t("Added manually"),
            "block_ids": [],
            "source": "manual",
        }
        if mc.get("project"):
            entry["project"] = str(mc["project"]).strip()[:40]
        if what in seen_what:
            for existing in completed:
                if str(existing.get("what") or "").strip() == what:
                    if entry["deliverable"]:
                        existing["deliverable"] = entry["deliverable"]
                    if entry.get("project"):
                        existing["project"] = entry["project"]
                    existing["source"] = "manual"
                    break
        else:
            completed.insert(0, entry)
            seen_what.add(what)
    report_data["completed"] = completed

    if hidden and isinstance(report_data.get("highlights"), list):
        report_data["highlights"] = [
            h for h in report_data["highlights"]
            if not (isinstance(h, dict) and str(h.get("what") or "").strip() in hidden)
        ]

    offline = [o for o in (mdata.get("offline") or []) if o.get("label")]
    report_data["offline"] = offline
    # 不往 summary_md 里拼文字：模板有独立的「人工补录」小节，
    # 拼进正文会在页面、Markdown、界面里各重复一遍。
    notes = str(mdata.get("notes") or "").strip()
    if notes:
        prev = str(report_data.get("notes_for_human") or "").strip()
        report_data["notes_for_human"] = (prev + ("\n" if prev else "")
                                          + t("Manual note: {notes}", notes=notes))[:500]


def rerender_day(day: str, cfg=None) -> bool:
    """将最新 manual.json 立即套用到已落盘的日报 JSON，并重渲染 MD 与 HTML（不调模型）。"""
    p = paths.report_json(day)
    if not p.exists():
        return False
    try:
        payload = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    if not isinstance(payload, dict) or not isinstance(payload.get("report"), dict):
        return False
    if cfg is None:
        import config as cfgmod

        cfg = cfgmod.load()
    apply_overrides(payload["report"], load(day))
    render.write_text_atomic(p, json.dumps(payload, ensure_ascii=False, indent=2))
    render.write_markdown(payload)
    render.render_day(payload)
    render.render_index(cfg)
    return True
