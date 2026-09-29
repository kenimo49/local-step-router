"""Draw the line from your own labelled examples (chapter 8 worksheet).

Input: JSONL, one judged example per line: {"p": 0.031, "label": true}
(``p`` = the judge's P(confidential), ``label`` = whether it really is confidential.)

Line = (lowest p among the confidential examples) x margin. margin 0.3 is the starting point.
The report shows AUROC (ordering), the line, and 5-fold cross-validated misses / false alarms.

    steprouter-threshold judged.jsonl --margin 0.3
"""
from __future__ import annotations

import argparse
import json
import random
import sys


def auroc(ps: list[float], labels: list[bool]) -> float:
    pos = [p for p, y in zip(ps, labels) if y]
    neg = [p for p, y in zip(ps, labels) if not y]
    if not pos or not neg:
        return float("nan")
    win = sum((a > b) + 0.5 * (a == b) for a in pos for b in neg)
    return win / (len(pos) * len(neg))


def line(ps: list[float], labels: list[bool], margin: float = 0.3) -> float:
    pos = [p for p, y in zip(ps, labels) if y]
    if not pos:
        raise ValueError("no confidential examples: cannot draw a line")
    return min(pos) * margin


def folds(labels: list[bool], k: int = 5, seed: int = 0) -> list[list[int]]:
    rng = random.Random(seed)
    pos = [i for i, y in enumerate(labels) if y]
    neg = [i for i, y in enumerate(labels) if not y]
    rng.shuffle(pos)
    rng.shuffle(neg)
    out: list[list[int]] = [[] for _ in range(k)]
    for j, i in enumerate(pos + neg):
        out[j % k].append(i)
    return out


def cross_validate(ps: list[float], labels: list[bool], margin: float = 0.3, k: int = 5) -> dict:
    miss = fp = 0
    for test in folds(labels, k):
        tr = [i for i in range(len(ps)) if i not in test]
        th = line([ps[i] for i in tr], [labels[i] for i in tr], margin)
        for i in test:
            blocked = ps[i] >= th
            miss += labels[i] and not blocked
            fp += (not labels[i]) and blocked
    return {"miss": miss, "false_alarm": fp, "positives": sum(labels), "negatives": len(labels) - sum(labels)}


def report(ps: list[float], labels: list[bool], margin: float = 0.3) -> dict:
    m = sum(labels)
    return {
        "n": len(ps), "positives": m, "auroc": round(auroc(ps, labels), 4),
        "line": line(ps, labels, margin), "margin": margin,
        "cv": cross_validate(ps, labels, margin),
        # chance that a new confidential example lands below the lowest one you have (margin 1.0)
        "new_below_min": round(1 / (m + 1), 4),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("jsonl")
    ap.add_argument("--margin", type=float, default=0.3)
    a = ap.parse_args(argv)
    rows = [json.loads(l) for l in open(a.jsonl) if l.strip()]
    ps = [float(r["p"]) for r in rows]
    labels = [bool(r["label"]) for r in rows]
    r = report(ps, labels, a.margin)
    json.dump(r, sys.stdout, ensure_ascii=False, indent=2)
    print()
    if r["auroc"] < 0.95:
        print("warning: AUROC < 0.95. Change the model or the question before drawing a line (chapter 8).", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
