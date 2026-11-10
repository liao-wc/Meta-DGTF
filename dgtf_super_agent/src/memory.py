# -*- coding: utf-8 -*-
"""Agent Memory 骨架：JSONL 持久化，对应 V2 memory / EML 的位置。"""
from __future__ import annotations

import json
from pathlib import Path

from .contracts import AgentStep, StepResult


class JsonlMemory:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def remember(self, step: AgentStep, result: StepResult) -> None:
        row = {"step_id": step.step_id, "phase": step.phase.value,
               "summary": result.summary, "evidence": result.evidence,
               "errors": result.errors, "carry": result.carry}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def recall(self, query: str, limit: int = 8) -> list[dict]:
        if not self.path.is_file():
            return []
        q = str(query or "").lower()
        rows = []
        for ln in self.path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                row = json.loads(ln)
            except Exception:
                continue
            if not q or q in json.dumps(row, ensure_ascii=False).lower():
                rows.append(row)
        return rows[-max(1, int(limit)):]

    def snapshot(self) -> list[dict]:
        return self.recall("", 1000000)


class NullMemory:
    def remember(self, step: AgentStep, result: StepResult) -> None:
        return None

    def recall(self, query: str, limit: int = 8) -> list[dict]:
        return []

    def snapshot(self) -> list[dict]:
        return []
