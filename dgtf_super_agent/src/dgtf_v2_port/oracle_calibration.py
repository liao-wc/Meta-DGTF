# -*- coding: utf-8 -*-
"""在线来源可靠性校准：oracle 自己从反馈中学习各来源权重。"""
from __future__ import annotations
import math


class SourceCalibrator:
    def __init__(self, sources, prior=0.65, alpha=1.0):
        self.sources = list(sources)
        self.correct = {s: 0 for s in self.sources}
        self.total = {s: 0 for s in self.sources}
        self.prior = float(prior)
        self.alpha = float(alpha)

    def accuracy(self, src):
        c = self.correct.get(src, 0)
        n = self.total.get(src, 0)
        return (c + self.alpha * self.prior) / (n + self.alpha)

    def weights(self):
        out = {}
        for s in self.sources:
            p = min(0.95, max(0.05, self.accuracy(s)))
            out[s] = round(math.log(p / (1 - p)), 3)
        return out

    def observe(self, src, predicted, truth):
        if src not in self.total:
            return
        self.total[src] += 1
        self.correct[src] += int(predicted == truth)

    def fuse(self, hints):
        return self.fuse_conf(hints)["need"]

    def fuse_conf(self, hints, min_trust=0.5):
        votes = {}
        w = self.weights()
        for src, need in hints.items():
            if self.total.get(src, 0) > 0 and self.accuracy(src) < min_trust:
                continue
            votes[need] = votes.get(need, 0.0) + w.get(src, 1.0)
        if not votes:
            return {"need": "integration", "confidence": 0.0, "votes": {}}
        need = max(votes, key=votes.get)
        total = sum(abs(v) for v in votes.values()) or 1.0
        return {"need": need, "confidence": round(abs(votes[need]) / total, 3),
                "votes": votes}

    def snapshot(self):
        return {"weights": self.weights(),
                "accuracy": {s: round(self.accuracy(s), 3) for s in self.sources},
                "n": dict(self.total),
                "correct": dict(self.correct), "total": dict(self.total)}

    def load_snapshot(self, state):
        st = state or {}
        for s in self.sources:
            self.correct[s] = int((st.get("correct") or {}).get(s) or 0)
            self.total[s] = int((st.get("total") or {}).get(s) or 0)
        return self
