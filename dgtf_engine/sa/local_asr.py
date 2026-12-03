# -*- coding: utf-8 -*-
"""本地 SenseVoice ASR（与 DSH speech-to-text-sensevoice 配置同款）。

- providerId: sensevoice-local
- model: ~/.dsh/speech-to-text/sensevoice/models/sensevoice-onnx/model.int8.onnx
- tokens: 同目录 tokens.txt
- threads=2, use_itn=True, 16k mono；优先本地，失败再由 App 回退官方 ASR。
"""
from __future__ import annotations

import os
import threading
import wave
from pathlib import Path

_MODEL_LOCK = threading.Lock()
_RECOGNIZER = None
_RECOG_ERROR = ""
_MODEL_DIR = Path(os.getenv(
    "DGTF_ASR_MODEL_DIR",
    str(Path.home() / ".dsh" / "speech-to-text" / "sensevoice" /
        "models" / "sensevoice-onnx")))


def status() -> dict:
    model = _MODEL_DIR / "model.int8.onnx"
    tokens = _MODEL_DIR / "tokens.txt"
    return {
        "provider": "sensevoice-local",
        "model_dir": str(_MODEL_DIR),
        "model": str(model),
        "tokens": str(tokens),
        "ready": bool(model.is_file() and tokens.is_file()),
        "loaded": _RECOGNIZER is not None,
        "error": _RECOG_ERROR,
        "threads": int(os.getenv("DGTF_ASR_THREADS", "2") or 2),
        "use_itn": str(os.getenv("DGTF_ASR_ITN", "1")).lower() not in (
            "0", "false", "off", "no"),
    }


def _recognizer():
    global _RECOGNIZER, _RECOG_ERROR
    with _MODEL_LOCK:
        if _RECOGNIZER is not None:
            return _RECOGNIZER
        model = _MODEL_DIR / "model.int8.onnx"
        tokens = _MODEL_DIR / "tokens.txt"
        if not (model.is_file() and tokens.is_file()):
            _RECOG_ERROR = "sensevoice model missing"
            return None
        try:
            import sherpa_onnx
            _RECOGNIZER = sherpa_onnx.OfflineRecognizer.from_sense_voice(
                model=str(model), tokens=str(tokens),
                num_threads=int(os.getenv("DGTF_ASR_THREADS", "2") or 2),
                use_itn=str(os.getenv("DGTF_ASR_ITN", "1")).lower() not in (
                    "0", "false", "off", "no"),
                language=os.getenv("DGTF_ASR_LANGUAGE", "auto") or "auto",
                debug=False, provider="cpu")
        except Exception as exc:  # noqa: BLE001
            _RECOG_ERROR = "%s: %s" % (type(exc).__name__, str(exc)[:300])
            _RECOGNIZER = None
        return _RECOGNIZER


def _pcm16_mono(path: str):
    with wave.open(str(path), "rb") as w:
        ch = int(w.getnchannels() or 1)
        sw = int(w.getsampwidth() or 2)
        sr = int(w.getframerate() or 16000)
        raw = w.readframes(w.getnframes())
    if sw != 2:
        raise ValueError("only 16-bit wav")
    import numpy as np
    a = np.frombuffer(raw, dtype="<i2").astype("float32")
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    a = a / 32768.0
    if sr != 16000 and len(a):
        n = int(round(len(a) * 16000.0 / sr))
        if n > 0:
            xp = np.linspace(0.0, len(a) - 1.0, num=len(a))
            x = np.linspace(0.0, len(a) - 1.0, num=n)
            a = np.interp(x, xp, a).astype("float32")
            sr = 16000
    return a, sr


def transcribe_file(path: str) -> dict:
    rec = _recognizer()
    if rec is None:
        return {"ok": False, "provider": "sensevoice-local",
                "error": _RECOG_ERROR or "model unavailable"}
    try:
        samples, sr = _pcm16_mono(path)
        if len(samples) < 1600:
            return {"ok": True, "provider": "sensevoice-local", "text": "",
                    "chunks": 0}
        stream = rec.create_stream()
        stream.accept_waveform(sr, samples)
        rec.decode_stream(stream)
        text = str(getattr(stream.result, "text", "") or "").strip()
        return {"ok": True, "provider": "sensevoice-local",
                "text": text, "chunks": 1}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "provider": "sensevoice-local",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])}


__all__ = ["status", "transcribe_file"]
