"""Entrance gate: check a request before it reaches a frontier orchestrator (chapters 9, 10, 14).

1. Regex: gitleaks (if installed) + Japanese PII rules (jp_rules). Named secrets stop here.
2. Model: a small local judge (default qwen3.5:4b) answers Y/N with your own definition.
3. Line: block when P(confidential) >= threshold. Pick the threshold with ``steprouter-threshold``.

When a request is blocked it is not handed to the orchestrator. It goes one of three ways:
- redact_then_pass: named secrets found by regex are replaced with placeholders
- local: one-shot tasks (translate, summarise, short writing) are done by the local model
- ask_human: everything else, including secrets without a name tag (salary, tax, ...)
"""
from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass, field

from . import judge as J
from .jp_rules import find as jp_find


@dataclass
class Hit:
    rule: str
    start: int
    end: int
    source: str  # "jp_rules" or "gitleaks"


@dataclass
class GateResult:
    passed: bool
    route: str                      # "pass" | "redact_then_pass" | "local" | "ask_human"
    text: str                       # text to hand on (redacted when route is redact_then_pass)
    hits: list[Hit] = field(default_factory=list)
    p_confidential: float | None = None
    mass: float | None = None
    reason: str = ""


def gitleaks_hits(text: str) -> list[Hit]:
    if not shutil.which("gitleaks"):
        return []
    p = subprocess.run(["gitleaks", "stdin", "--no-banner", "--report-format", "json", "--report-path", "/dev/stdout",
                        "--log-level", "error"], input=text, capture_output=True, text=True)
    try:
        found = json.loads(p.stdout or "[]")
    except json.JSONDecodeError:
        return []
    hits = []
    for x in found:
        secret = x.get("Secret") or x.get("Match") or ""
        i = text.find(secret) if secret else -1
        if i >= 0:
            hits.append(Hit(x.get("RuleID", "gitleaks"), i, i + len(secret), "gitleaks"))
    return hits


def regex_hits(text: str, use_gitleaks: bool = True) -> list[Hit]:
    hits = [Hit(n, s, e, "jp_rules") for n, s, e in jp_find(text)]
    if use_gitleaks:
        hits += gitleaks_hits(text)
    return hits


def redact(text: str, hits: list[Hit]) -> str:
    """Replace every hit with [RULE] (overlapping hits are merged, longest span wins)."""
    spans = sorted(((h.start, h.end, h.rule) for h in hits), key=lambda x: (x[0], -x[1]))
    out, pos = [], 0
    for s, e, rule in spans:
        if s < pos:
            continue
        out.append(text[pos:s])
        out.append(f"[{rule.upper()}]")
        pos = e
    out.append(text[pos:])
    return "".join(out)


def check(text: str, *, threshold: float, model: str = "qwen3.5:4b", lang: str = "ja", definition: str | None = None,
          one_shot: bool = False, url: str = J.DEFAULT_URL, use_gitleaks: bool = True, ask=J.ask) -> GateResult:
    """Decide what to do with a request before handing it to the orchestrator.

    ``one_shot``: the caller's own rule for "this request is answered in one go" (translate, summarise, ...).
    ``ask`` is injectable so tests can run without Ollama.
    """
    hits = regex_hits(text, use_gitleaks)
    try:
        j = ask(model, J.confidential_prompt(text, lang, definition), ["Y", "N"], url=url)
    except Exception as e:  # noqa: BLE001  timeout or connection error: do not hand on
        return GateResult(False, "ask_human", text, hits, reason=f"judge failed: {type(e).__name__}")
    if not j.usable:
        return GateResult(False, "ask_human", text, hits, None, j.mass, reason="judge mass too small")
    p = j.probs["Y"]
    if not hits and p < threshold:
        return GateResult(True, "pass", text, hits, p, j.mass)
    if one_shot:
        return GateResult(False, "local", text, hits, p, j.mass, reason="one-shot task stays local")
    if hits:
        red = redact(text, hits)
        # after redaction, ask again: anything the regex did not name must still be below the line
        j2 = ask(model, J.confidential_prompt(red, lang, definition), ["Y", "N"], url=url)
        if j2.usable and j2.probs["Y"] < threshold:
            return GateResult(False, "redact_then_pass", red, hits, p, j.mass, reason="named secrets redacted")
    return GateResult(False, "ask_human", text, hits, p, j.mass, reason="above the line without a name tag")
