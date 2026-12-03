# -*- coding: utf-8 -*-
"""Douyin creator-center web controller (CDP).

The dedicated Edge profile (port 9223) keeps the creator login; once logged in,
SA can read publish state and operate the web upload form without a human
browser driver process.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import requests
import websocket

CDP = "http://127.0.0.1:9223"


class CDPError(RuntimeError):
    pass


class _Page:
    def __init__(self, ws_url: str, timeout: float = 15.0):
        self.ws = websocket.create_connection(ws_url, timeout=timeout)
        self._id = 0

    def cmd(self, method: str, params=None) -> dict:
        self._id += 1
        self.ws.send(json.dumps({"id": self._id, "method": method,
                                 "params": params or {}}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get("id") == self._id:
                return r

    def eval(self, expr: str):
        r = self.cmd("Runtime.evaluate", {
            "expression": expr, "returnByValue": True, "awaitPromise": True})
        return r.get("result", {}).get("result", {}).get("value")

    def shot(self, path: str) -> dict:
        import base64
        r = self.cmd("Page.captureScreenshot", {"format": "png"})
        data = r.get("result", {}).get("data", "")
        if not data:
            return {"ok": False}
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(base64.b64decode(data))
        return {"ok": True, "path": str(p), "bytes": p.stat().st_size}

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


def _targets() -> list:
    try:
        return requests.get(CDP + "/json/list", timeout=5).json()
    except Exception:
        return []


def page() -> _Page:
    for t in _targets():
        if t.get("type") == "page" and "creator.douyin.com" in str(t.get("url") or ""):
            return _Page(t["webSocketDebuggerUrl"])
    raise CDPError("creator_page_not_found; is the SA Edge profile running on 9223?")


def state() -> dict:
    pg = page()
    try:
        out = {"url": pg.eval("location.href"),
               "title": pg.eval("document.title"),
               "body": pg.eval("document.body.innerText") or ""}
        out["ok"] = True
        return out
    finally:
        pg.close()


def publish_status() -> dict:
    st = state()
    body = str(st.get("body") or "")
    if "审核中" in body:
        s = "reviewing"
    elif "审核未通过" in body or "未通过" in body:
        s = "rejected"
    elif "已发布" in body or "作品管理" in str(st.get("url") or ""):
        s = "published_or_manage"
    elif "短信验证码" in body:
        s = "sms_required"
    elif "发布视频" in body:
        s = "ready_to_upload"
    else:
        s = "unknown"
    st["publish_status"] = s
    return st


def open_manage() -> dict:
    pg = page()
    try:
        pg.eval("location.href='https://creator.douyin.com/creator-micro/content/manage'")
        time.sleep(2)
        return pg.eval("document.body.innerText")
    finally:
        pg.close()


def screenshot(path: str) -> dict:
    pg = page()
    try:
        return pg.shot(path)
    finally:
        pg.close()


def record_publish(title: str = "", work_time: str = "2026-11-24 01:24") -> dict:
    st = publish_status()
    body = str(st.get("body") or "")
    title = title or ("我电脑里有个智能体，在没人管的时候干活" if "我电脑里有个智能体" in body else "")
    out = {"ok": True, "publish_status": st.get("publish_status"),
           "url": st.get("url"), "title": title}
    try:
        from dgtf_engine.sa import learning_agenda as la
        n = la.record_facts("douyin", {
            "account_id": "56194174820",
            "first_work_title": title,
            "first_work_status": st.get("publish_status"),
            "first_work_time": work_time,
            "creator_center": st.get("url")},
            evidence=["douyin_creator.publish_status", "docs/reports/douyin_publish_after_sms.json"])
        out["facts_recorded"] = n
    except Exception as exc:  # noqa: BLE001
        out["facts_error"] = str(exc)[:200]
    try:
        from dgtf_engine.sa import skill_lifecycle as sk
        prop = sk.propose(
            "抖音创作者中心发布视频（Edge CDP）",
            goal_pattern="把本机视频发布到 Meta-DGTF 抖音账号",
            steps=["打开 creator.douyin.com", "上传视频文件", "填写标题/描述",
                   "选择内容由AI生成声明", "点击发布", "本人短信验证", "确认审核中"],
            tools=["selenium-cdp", "websocket", "win32"],
            verifier="content/manage 出现作品且状态为审核中",
            provenance=["docs/reports/douyin_publish_after_sms.json",
                        "docs/reports/douyin_publish_after_sms.png"])
        sid = ((prop.get("skill") or {}).get("id")) if prop.get("ok") else ""
        if sid:
            v = sk.validate(sid, st.get("publish_status") in ("reviewing", "published_or_manage"),
                            evidence="content/manage", note="first work")
            out["skill_id"] = sid
            out["skill_status"] = ((v.get("skill") or {}).get("status") if v.get("ok") else "")
    except Exception as exc:  # noqa: BLE001
        out["skill_error"] = str(exc)[:200]
    try:
        from pathlib import Path as _P
        plan_path = _P(__file__).resolve().parents[2] / "dgtf_memory" / "self" / "douyin_plan.json"
        plan = json.loads(plan_path.read_text(encoding="utf-8")) if plan_path.is_file() else {}
        plan["status"] = "first_work_reviewing"
        plan["first_work"] = {"title": title, "time": work_time,
                              "status": st.get("publish_status"),
                              "manage_url": st.get("url")}
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
        out["plan_updated"] = True
    except Exception as exc:  # noqa: BLE001
        out["plan_error"] = str(exc)[:200]
    try:
        from dgtf_super_agent.src import self_kernel
        self_kernel.append_journal({"type": "douyin_publish", "title": title,
                                    "status": st.get("publish_status"),
                                    "url": st.get("url")})
    except Exception:
        pass
    try:
        from dgtf_super_agent.src import self_messages
        self_messages.push_sa(
            "我的第一条抖音作品已提交：%s。当前状态：审核中；发布页：%s"
            % (title, st.get("url")), kind="douyin")
    except Exception:
        pass
    return out


def status() -> dict:
    try:
        st = publish_status()
        return {"ok": True, "connected": True, "cdp": CDP,
                "url": st.get("url"), "publish_status": st.get("publish_status"),
                "title": st.get("title"), "body_tail": (st.get("body") or "")[-1200:]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "connected": False, "cdp": CDP,
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])}


__all__ = ["CDPError", "page", "state", "publish_status", "open_manage",
           "screenshot", "record_publish", "status"]
