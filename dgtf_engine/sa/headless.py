# -*- coding: utf-8 -*-
"""Headless subprocess guard for Windows.

All child processes launched by Super Agent code get CREATE_NO_WINDOW unless
they explicitly request a different console mode. This prevents cmd/PowerShell
windows from flashing while the autonomous loop runs.
"""
from __future__ import annotations

import os


def install() -> bool:
    if os.name != "nt":
        return False
    import subprocess
    if getattr(subprocess, "_DGTF_HEADLESS_GUARD", False):
        return True
    orig = subprocess.Popen

    class HeadlessPopen(orig):
        def __init__(self, *args, **kwargs):
            flags = int(kwargs.get("creationflags") or 0)
            detached = bool(flags & 0x00000008)
            if not detached:
                flags |= 0x08000000  # CREATE_NO_WINDOW
            kwargs["creationflags"] = flags
            super().__init__(*args, **kwargs)

    subprocess.Popen = HeadlessPopen
    subprocess._DGTF_HEADLESS_GUARD = True
    return True
