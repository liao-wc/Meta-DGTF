# -*- coding: utf-8 -*-
"""High-level Douyin creator-center publisher over the logged-in Edge UI.

This codifies the flow that was proven in practice:
goto upload -> choose file via native dialog -> fill title/desc ->
select AI declaration -> click publish (stops at SMS verification).
"""
from __future__ import annotations

import time
from pathlib import Path

from dgtf_engine.sa import local_vision, win32_ops

UPLOAD_URL = "https://creator.douyin.com/creator-micro/content/upload"
HOME_URL = "https://creator.douyin.com/creator-micro/home?enter_from=dou_web"


def _window() -> dict:
    for w in win32_ops.list_windows(200):
        title = str(w.get("title") or "")
        if "创作者中心" in title and w.get("class") == "Chrome_WidgetWin_1":
            return w
    raise RuntimeError("creator_edge_window_not_found")


def _capture(tag="publisher") -> dict:
    w = _window()
    cap = win32_ops.capture_window(w["hwnd"],
                                    "dgtf_memory/self/practice/%s.png" % tag)
    if not cap.get("ok"):
        raise RuntimeError("capture_failed")
    ocr = local_vision.ocr_boxes(cap["path"])
    return {"ok": True, "hwnd": w["hwnd"], "rect": cap["rect"],
            "path": cap["path"], "text": ocr.get("text") or "",
            "items": ocr.get("items") or []}


def _activate():
    import pygetwindow as gw
    w = _window()
    for g in gw.getAllWindows():
        if g._hWnd == w["hwnd"]:
            try:
                g.activate()
            except Exception:
                pass
            break
    win32_ops._focus(w["hwnd"])
    time.sleep(0.4)
    return w["hwnd"]


def ensure_open(url: str = "https://creator.douyin.com/creator-micro/content/manage?enter_from=publish_page") -> dict:
    """Ensure the creator-center Edge window exists; open it if closed."""
    import subprocess
    try:
        w = _window()
        _activate()
        return {"ok": True, "action": "already_open", "title": w.get("title")}
    except Exception:
        pass
    edge = Path(r"C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe")
    if not edge.is_file():
        edge = Path(r"C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe")
    if not edge.is_file():
        return {"ok": False, "error": "edge_not_found"}
    try:
        subprocess.Popen([str(edge), str(url)], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}
    import time as _t
    for _ in range(20):
        _t.sleep(1)
        try:
            w = _window()
            _activate()
            return {"ok": True, "action": "opened", "title": w.get("title")}
        except Exception:
            continue
    return {"ok": False, "error": "window_not_found_after_open"}


def state(tag="publisher_state") -> dict:
    try:
        c = _capture(tag)
        b = c["text"]
        pink = 0
        try:
            from PIL import Image
            import numpy as np
            arr = np.array(Image.open(c["path"]).convert("RGB"))
            r_, g_, b_ = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
            mask = (r_ > 220) & (g_ > 110) & (g_ < 210) & (b_ > 130) & (b_ < 220)
            pink = int(mask.sum())
        except Exception:
            pink = 0
        sms = (any(k in b for k in ("短信验证码", "获取验证码", "本人操作",
                                    "请输入验证码")) or pink >= 500)
        return {"ok": True, "rect": c["rect"], "text": b[-4000:],
                "sms": bool(sms), "pink_px": pink,
                "manage": "content/manage" in b,
                "upload_page": "content/upload" in b,
                "post_page": "content/post/video" in b,
                "reviewing": "审核中" in b}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def goto(url: str) -> dict:
    import pyautogui, pyperclip
    _activate()
    pyautogui.hotkey("ctrl", "l")
    time.sleep(0.3)
    pyperclip.copy(str(url))
    pyautogui.hotkey("ctrl", "v")
    pyautogui.press("enter")
    time.sleep(5)
    return state("publisher_goto")


def _click(text: str, tag="publisher_click", all_items=False) -> bool:
    import pyautogui
    c = _capture(tag)
    hits = [x for x in c["items"] if str(x.get("text") or "").strip() == text]
    if not hits:
        return False
    x, y = hits[0]["center"]
    pyautogui.click(int(c["rect"][0] + x), int(c["rect"][1] + y))
    return True


def open_upload() -> dict:
    return goto(UPLOAD_URL)


def _pick_file(video: str) -> bool:
    import pyautogui
    _activate()
    c = _capture("publisher_pick")
    hit = next((x for x in c["items"] if "点击上传" in str(x.get("text") or "")), None)
    if not hit:
        return False
    pyautogui.click(int(c["rect"][0] + hit["center"][0]),
                    int(c["rect"][1] + hit["center"][1]))
    time.sleep(2)
    for w in win32_ops.list_windows(250):
        if w.get("class") == "#32770" or "打开" in str(w.get("title") or ""):
            kids = win32_ops.child_windows(w["hwnd"])
            edit = next((k for k in kids if k.get("class") == "Edit"), None)
            btn = next((k for k in kids if k.get("class") == "Button"
                        and "打开" in str(k.get("title") or "")), None)
            if edit and btn:
                win32_ops.send_text_message(edit["hwnd"], str(video))
                win32_ops.USER32.SendMessageW(btn["hwnd"], win32_ops.BM_CLICK, 0, 0)
                time.sleep(8)
                return True
    return False


def fill_form(title: str, desc: str) -> bool:
    import pyautogui, pyperclip
    _activate()
    c = _capture("publisher_form")
    ti = next((x for x in c["items"] if "填写作品标题" in str(x.get("text") or "")), None)
    di = next((x for x in c["items"] if "添加作品简介" in str(x.get("text") or "")), None)
    if not ti or not di:
        return False
    for hit, text in ((ti, title), (di, desc)):
        pyautogui.click(int(c["rect"][0] + hit["center"][0]),
                        int(c["rect"][1] + hit["center"][1]))
        time.sleep(0.2)
        pyautogui.hotkey("ctrl", "a")
        pyperclip.copy(str(text))
        pyautogui.hotkey("ctrl", "v")
        time.sleep(0.3)
    return True


def set_ai_declaration() -> bool:
    import pyautogui
    _activate()
    pyautogui.moveTo(900, 600)
    pyautogui.scroll(-400)
    time.sleep(0.8)
    if not _click("请选择自主声明", "publisher_declare_open"):
        return False
    time.sleep(1)
    if not _click("内容由AI生成", "publisher_declare_ai"):
        return False
    time.sleep(0.4)
    _click("确定", "publisher_declare_ok")
    time.sleep(0.8)
    return True


def click_publish() -> dict:
    import pyautogui
    _activate()
    pyautogui.moveTo(900, 650)
    pyautogui.scroll(-500)
    time.sleep(0.8)
    if not _click("发布", "publisher_publish_click"):
        return {"ok": False, "error": "publish_button_not_found"}
    time.sleep(5)
    return state("publisher_after_publish")


def prepare(video: str, title: str, desc: str) -> dict:
    p = Path(str(video))
    if not p.is_file():
        return {"ok": False, "error": "video_not_found"}
    if not open_upload().get("ok"):
        return {"ok": False, "error": "open_upload_failed"}
    if not _pick_file(str(p)):
        return {"ok": False, "error": "file_dialog_failed"}
    if not fill_form(title, desc):
        return {"ok": False, "error": "form_fill_failed"}
    if not set_ai_declaration():
        return {"ok": False, "error": "ai_declaration_failed"}
    return {"ok": True, "video": str(p), "title": title,
            "note": "ready_to_publish", "state": state("publisher_ready")}


__all__ = ["UPLOAD_URL", "HOME_URL", "state", "goto", "open_upload",
           "fill_form", "set_ai_declaration", "click_publish", "prepare"]
