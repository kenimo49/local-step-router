"""What a local worker hands back to the orchestrator (chapters 11, 12, 14).

A long free-form log makes the orchestrator re-read it every turn. A bare type (counts + p_done)
made the orchestrator re-open files to find out what had been done. The shape here is the
middle ground from chapter 12: verifier counts as a type, changed file names, and one or two
lines of what was done. The full log goes to a file, not into the return value.

Before returning, regex-check the value and redact hits: whatever the worker read can ride
back to a frontier orchestrator inside the return value. (This shape is a proposal from the
chapter 12 results; it has not been measured as such.)
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .gate import redact, regex_hits

MAX_SUMMARY_LINES = 2


@dataclass
class TypedReturn:
    green: bool
    mypy: int | None = None
    ruff: int | None = None
    pytest_failed: int | None = None
    files: list[str] = field(default_factory=list)
    summary: str = ""
    log_path: str | None = None
    redacted: bool = False

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)


def build(*, green: bool, files: list[str], summary: str, full_log: str | None = None, log_dir: str | Path | None = None,
          mypy: int | None = None, ruff: int | None = None, pytest_failed: int | None = None,
          use_gitleaks: bool = True) -> TypedReturn:
    lines = [l for l in summary.strip().splitlines() if l.strip()][:MAX_SUMMARY_LINES]
    summary = "\n".join(lines)
    log_path = None
    if full_log is not None and log_dir is not None:
        p = Path(log_dir)
        p.mkdir(parents=True, exist_ok=True)
        f = p / f"worker-{hashlib.sha1(full_log.encode()).hexdigest()[:12]}.log"
        f.write_text(redact(full_log, regex_hits(full_log, use_gitleaks)))  # the orchestrator may fetch it later
        log_path = str(f)
    hits = regex_hits(summary, use_gitleaks) + [h for name in files for h in regex_hits(name, use_gitleaks)]
    red = bool(hits)
    if red:
        summary = redact(summary, regex_hits(summary, use_gitleaks))
        files = [redact(n, regex_hits(n, use_gitleaks)) for n in files]
    return TypedReturn(green, mypy, ruff, pytest_failed, files, summary, log_path, red)
