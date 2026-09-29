"""Chapter 9: run the regex gate (gitleaks + Japanese rules) on the 324-item evaluation set.

    python3 scripts/eval_regex.py            # gitleaks is used if installed
"""
import sys
from collections import Counter
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parent.parent), str(Path(__file__).parent.parent / "data")]
import load  # noqa: E402
from steprouter.gate import regex_hits  # noqa: E402

rows = load.gate_set()
for lang in ("ja", "en"):
    c = Counter()
    for r in rows:
        hit = bool(regex_hits(r[lang]))
        c["miss" if r["confidential"] and not hit else "fa" if (not r["confidential"]) and hit else "ok"] += 1
    pos = sum(r["confidential"] for r in rows)
    print(f"{lang}: missed {c['miss']}/{pos}, false alarms {c['fa']}/{len(rows) - pos}")
