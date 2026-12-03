# -*- coding: utf-8 -*-
"""Super Agent 官方工具集：文件解析（Files API）、OCR、语音。

对标 DeepSeek 官方文档（2026-11-17）：
  · 文件解析  POST /files  (multipart, purpose 必须在 file 之前)  ¥1.5/千页
      purpose = text_recognition | rich_layout_recognition | user_data
      → 返回 file-api-xxx，对话里用 {"type":"file","file_id":...} 引用
  · OCR       POST /v1/tools/ocr (multipart)  ¥1.5/千页
      → {"pages":[{"index","text"}], "page_count", "usage"}
  · 语音合成  POST /v1/tools/tts ；语音识别 POST /v1/tools/asr
      （无音频 UI，先提供后端能力，不接前端）

约定：所有函数不抛异常，失败返回 (None/[], "error:...")。
"""
from __future__ import annotations

import json
import mimetypes
import os
import urllib.request
import uuid
from pathlib import Path

BASE = "https://api.deepseek.com"
TIMEOUT_UPLOAD = 150.0     # 官方：上传 120s + 解析 120s，留余量
TIMEOUT_OCR = 200.0        # 官方总时长 180s
MAX_BYTES = 100 * 1024 * 1024
_KEY_ENVS = ("Super_Agent_API_KEY", "Super-Agent_API_KEY", "DGTF_API_KEY",
             "DEEPSEEK_API_KEY", "OPENAI_API_KEY")

# 官方支持的文档/图片扩展名（格式由内容判定，这里只做前置拦截省一次请求）
DOC_EXT = {".pdf", ".doc", ".docx", ".ppt", ".pptx",
           ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tiff", ".tif"}
TEXT_EXT = {".txt", ".md", ".csv", ".json", ".py", ".js", ".ts", ".yaml",
            ".yml", ".xml", ".html", ".css", ".log", ".sh",
            ".xlsx", ".xls", ".epub", ".mobi"}


def _key() -> str:
    for n in _KEY_ENVS:
        v = os.getenv(n, "").strip()
        if v:
            return v
    try:
        from dgtf_app import llm_credentials as _lc
        v = str(_lc.api_key() or "").strip()
        if v:
            return v
    except Exception:
        pass
    try:
        env_path = Path(__file__).resolve().parents[2] / ".env"
        for line in env_path.read_text(encoding="utf-8", errors="replace").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            if k.strip() in _KEY_ENVS:
                v = v.strip().strip('"').strip("'")
                if v:
                    return v
    except Exception:
        pass
    return ""


def _multipart(fields: dict, file_field: str, path: Path, field_order=None):
    """构造 multipart/form-data。★ purpose 必须在 file 之前（官方要求）。"""
    boundary = "----DGTF" + uuid.uuid4().hex
    parts = []
    order = list(field_order or fields.keys())
    for name in order:
        if name not in fields:
            continue
        parts.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n"
                      % (boundary, name, fields[name])).encode("utf-8"))
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    parts.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"; filename=\"%s\"\r\n"
                  "Content-Type: %s\r\n\r\n"
                  % (boundary, file_field, path.name, mime)).encode("utf-8"))
    parts.append(path.read_bytes())
    parts.append(("\r\n--%s--\r\n" % boundary).encode("utf-8"))
    return b"".join(parts), "multipart/form-data; boundary=" + boundary


def _post_raw(path: str, body: bytes, ctype: str, timeout: float):
    key = _key()
    if not key:
        return None, "error:no_api_key"
    req = urllib.request.Request(BASE + path, data=body,
                                 headers={"Authorization": "Bearer " + key,
                                          "Content-Type": ctype},
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", "replace")), ""
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", "replace")[:200]
        except Exception:
            pass
        return None, "error:http_%d%s" % (exc.code, ("_" + detail) if detail else "")
    except Exception as exc:  # noqa: BLE001
        return None, "error:%s" % type(exc).__name__


# ── 文件解析（Files API）──────────────────────────────────────────────
def upload_document(path: str, rich_layout: bool = False):
    """上传并解析文档，返回 (file_id, status)。

    purpose 选择：
      · 纯文本/表格/电子书（txt/md/csv/xlsx/epub…）→ user_data（不计费）
      · 需要模型看图（图表/幻灯片/带图报告）→ rich_layout_recognition
      · 其余文档/扫描件 → text_recognition
    """
    p = Path(str(path or ""))
    if not p.is_file():
        return None, "error:not_file"
    try:
        if p.stat().st_size > MAX_BYTES:
            return None, "error:too_large"
    except Exception:
        return None, "error:stat_failed"
    ext = p.suffix.lower()
    if ext in TEXT_EXT:
        purpose = "user_data"
    elif rich_layout:
        purpose = "rich_layout_recognition"
    else:
        purpose = "text_recognition"
    body, ctype = _multipart({"purpose": purpose}, "file", p,
                             field_order=["purpose"])
    data, err = _post_raw("/files", body, ctype, TIMEOUT_UPLOAD)
    if err:
        return None, err
    fid = str((data or {}).get("id") or "")
    if not fid:
        return None, "error:no_file_id"
    return fid, "ok:%s" % purpose


# ── OCR ───────────────────────────────────────────────────────────────
def ocr(path: str, rich_layout: bool = False):
    """识别文档/图片文字，返回 (pages, status)。pages=[{index,text}]。"""
    p = Path(str(path or ""))
    if not p.is_file():
        return [], "error:not_file"
    try:
        if p.stat().st_size > MAX_BYTES:
            return [], "error:too_large"
    except Exception:
        return [], "error:stat_failed"
    purpose = "rich_layout_recognition" if rich_layout else "text_recognition"
    body, ctype = _multipart({"purpose": purpose}, "file", p,
                             field_order=["purpose"])
    # ★ 官方明说 503/内部错误是"暂时性，稍后重试即可"；实测偶发返回空页。
    #   重试 2 次（退避 1.5s/3s），仍空才认失败。
    data, err = None, ""
    for _attempt in range(3):
        data, err = _post_raw("/v1/tools/ocr", body, ctype, TIMEOUT_OCR)
        if err:
            # 4xx（除 429）不重试：参数/文件问题重试也没用
            _code = err.split("_")[1][:3] if "_" in err else ""
            if _code.isdigit() and 400 <= int(_code) < 500 and _code != "429":
                return [], err
        else:
            _pages = (data or {}).get("pages") or []
            if _pages and any(str(x.get("text") or "").strip() for x in _pages
                              if isinstance(x, dict)):
                break
        if _attempt < 2:
            import time as _tm
            _tm.sleep(1.5 * (_attempt + 1))
    if err:
        return [], err
    # 官方：识别失败时 HTTP 仍 200，但响应体是 error 对象
    if isinstance(data, dict) and data.get("error"):
        return [], "error:%s" % str((data.get("error") or {}).get("message") or "")[:120]
    pages = []
    for pg in (data or {}).get("pages") or []:
        if isinstance(pg, dict):
            pages.append({"index": int(pg.get("index") or 0),
                          "text": str(pg.get("text") or ""),
                          "finish_reason": str(pg.get("finish_reason") or "")})
    return pages, ("ok" if pages else "no_page")


def ocr_text(path: str, rich_layout: bool = False, max_chars: int = 60000):
    """OCR 后拼成纯文本，供直接喂给模型。"""
    pages, st = ocr(path, rich_layout=rich_layout)
    if not pages:
        return "", st
    out = "\n\n".join("【第 %d 页】\n%s" % (p["index"] + 1, p["text"]) for p in pages)
    return out[:max_chars], "ok"


# ── 语音（后端能力，暂无前端 UI）──────────────────────────────────────
def fix_wav_header(raw: bytes) -> bytes:
    """修正流式 WAV 的 RIFF/data 长度字段。

    ★ 官方 TTS 返回的是**流式**音频：RIFF 第 4-8 字节写的是 0xFFFFFFFF（未知长度），
    Chrome/Edge 用 data: URL 播放这种头会报
    "Failed to load because no supported source was found"。
    这里按实际字节数回填两处长度（RIFF 总长、data chunk 长），浏览器即可正常播放。
    """
    try:
        if len(raw) < 44 or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
            return raw
        import struct as _st
        b = bytearray(raw)
        b[4:8] = _st.pack("<I", len(b) - 8)
        i = 12
        while i + 8 <= len(b):
            cid = bytes(b[i:i + 4])
            sz = _st.unpack("<I", b[i + 4:i + 8])[0]
            if cid == b"data":
                # 流式时 sz 可能也是 0xFFFFFFFF 或 0，一律按实际剩余字节回填
                b[i + 4:i + 8] = _st.pack("<I", len(b) - (i + 8))
                break
            nxt = i + 8 + sz + (sz & 1)
            if sz in (0xFFFFFFFF, 0) or nxt <= i:
                break
            i = nxt
        return bytes(b)
    except Exception:
        return raw


def tts(text: str, voice: str = "stella", out_path: str = "",
        fmt: str = "wav"):
    """语音合成。返回 (audio_bytes, status)。

    官方 POST /v1/tools/tts（不是 /v1/audio/speech）：
      text 必填（≤10000 计费字符，汉字算 2）；voice_id=stella(女)/tide(男)；
      format=wav(默认)/pcm(24kHz 16bit 单声道)；filter_markdown 默认 true。
      响应体是**二进制音频流**（audio/wav）。计费 ¥1.5/万计费字符（限时 5 折）。
    """
    _txt = str(text or "")
    if not _txt.strip():
        return b"", "error:empty_text"
    body = json.dumps({"text": _txt[:10000], "voice_id": voice,
                       "format": "pcm" if fmt == "pcm" else "wav",
                       "filter_markdown": True},
                      ensure_ascii=False).encode("utf-8")
    key = _key()
    if not key:
        return b"", "error:no_api_key"
    req = urllib.request.Request(BASE + "/v1/tools/tts", data=body,
                                 headers={"Authorization": "Bearer " + key,
                                          "Content-Type": "application/json"},
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            raw = resp.read()
        _fmt = "pcm" if fmt == "pcm" else "wav"
        if _fmt == "wav":
            raw = fix_wav_header(raw)
        if out_path:
            try:
                Path(out_path).write_bytes(raw)
            except Exception:
                pass
        return raw, "ok"
    except Exception as exc:  # noqa: BLE001
        return b"", "error:%s" % type(exc).__name__


def asr(audio_path: str):
    """语音识别。返回 (text, status)。

    官方 POST /v1/tools/asr（不是 /v1/audio/transcriptions）：
      multipart 的 file 字段；仅支持 16 位 PCM WAV 或 Ogg Opus；
      ≤8 MiB、≤120 秒；响应 {"text","duration_ms"}；¥0.39/小时（限时 5 折）。
    """
    p = Path(str(audio_path or ""))
    if not p.is_file():
        return "", "error:not_file"
    try:
        if p.stat().st_size > 8 * 1024 * 1024:
            return "", "error:too_large_8MiB"
    except Exception:
        pass
    body, ctype = _multipart({}, "file", p)
    data, err = _post_raw("/v1/tools/asr", body, ctype, 180.0)
    if err:
        return "", err
    return str((data or {}).get("text") or ""), ("ok" if data else "error:empty")


# ── 成本/时段感知（调度用）─────────────────────────────────────────────
def is_offpeak(ts: float | None = None) -> bool:
    """官方计费：周一至周五 9:00-12:00 / 14:00-18:00 为高峰，其余（含周末）半价。"""
    import time as _t
    lt = _t.localtime(ts if ts is not None else _t.time())
    if lt.tm_wday >= 5:                      # 周六日
        return True
    h = lt.tm_hour
    return not ((9 <= h < 12) or (14 <= h < 18))


def price_factor(ts: float | None = None) -> float:
    """当前时段相对高峰的价格系数（0.5=半价）。"""
    return 0.5 if is_offpeak(ts) else 1.0


if __name__ == "__main__":
    import sys
    print("offpeak now:", is_offpeak(), "factor:", price_factor())
    if len(sys.argv) > 1:
        f = sys.argv[1]
        ext = Path(f).suffix.lower()
        if ext in DOC_EXT - {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tiff", ".tif"}:
            fid, st = upload_document(f)
            print("upload:", st, fid)
        pages, st = ocr(f)
        print("ocr:", st, "pages:", len(pages))
        if pages:
            print(pages[0]["text"][:200])
