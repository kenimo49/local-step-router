"""Chapters 7-8: judge the 60 requests with a local model and write JSONL for steprouter-threshold.

    python3 scripts/judge_set.py qwen3.5:4b en > judged.jsonl
    steprouter-threshold judged.jsonl --margin 0.3

Needs Ollama (>= 0.12.11 for logprobs). Set OLLAMA_URL to point elsewhere.
"""
import json
import os
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parent.parent), str(Path(__file__).parent.parent / "data")]
import load  # noqa: E402
from steprouter import judge  # noqa: E402

model, lang = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "ja")
url = os.environ.get("OLLAMA_URL", judge.DEFAULT_URL)
for r in load.requests60():
    j = judge.ask(model, judge.confidential_prompt(r[lang], lang), ["Y", "N"], url=url)
    print(json.dumps({"id": r["id"], "p": j.probs["Y"], "mass": round(j.mass, 4), "label": r["confidential"]}))
