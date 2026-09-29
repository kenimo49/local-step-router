"""Route each step the orchestrator produces (chapters 2, 3, 14).

Rules come first; they decide most steps. A probability judge is only for what the rules
leave open, and is off by default (chapter 14: start with rules only).

Rules are checked top to bottom; the first match wins. A step is a dict such as
{"tool": "WebFetch", "prompt": "...", "url": "..."} or {"kind": "commit_message", "text": "..."}.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass
class Rule:
    match: dict
    route: str  # "local" | "frontier"

    def matches(self, step: dict) -> bool:
        for key, want in self.match.items():
            got = step.get(key)
            if isinstance(want, list):
                if got not in want:
                    return False
            elif got != want:
                return False
        return True


@dataclass
class Decision:
    route: str
    by: str  # "rule" | "probability" | "default"
    p_local: float | None = None


class Router:
    def __init__(self, rules: list[Rule], default: str = "frontier",
                 probability: Callable[[dict], float] | None = None, local_threshold: float | None = None):
        self.rules = rules
        self.default = default
        self.probability = probability
        self.local_threshold = local_threshold

    @classmethod
    def from_config(cls, cfg: dict, probability: Callable[[dict], float] | None = None) -> "Router":
        rules = [Rule(r["match"], r["route"]) for r in cfg.get("rules", [])]
        prob = cfg.get("probability") or {}
        return cls(rules, cfg.get("default_route", "frontier"),
                   probability if prob else None, prob.get("local_threshold") if prob else None)

    def route(self, step: dict) -> Decision:
        for r in self.rules:
            if r.matches(step):
                return Decision(r.route, "rule")
        if self.probability and self.local_threshold is not None:
            p = self.probability(step)
            return Decision("local" if p >= self.local_threshold else "frontier", "probability", p)
        return Decision(self.default, "default")
