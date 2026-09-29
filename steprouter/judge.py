"""Read a one-letter judgment's probability from a local model (Ollama native API).

The model is asked to answer with a single letter (Y/N, A-E). We generate exactly one
token and read the probabilities of the candidate letters from ``top_logprobs``.

Returns probabilities renormalised over the candidates, plus ``mass`` (the probability
that actually landed on the candidates before renormalising). A small mass means the
answer was not where we looked (thinking tokens came first, the label was split into
several tokens, or it fell outside the top 20). Do not use such a judgment.
"""
from __future__ import annotations

import json
import math
import time
import urllib.request
from dataclasses import dataclass

DEFAULT_URL = "http://localhost:11434/api/chat"
MIN_MASS = 0.5


@dataclass
class Judgment:
    probs: dict[str, float]
    mass: float
    latency_ms: float

    @property
    def usable(self) -> bool:
        return self.mass >= MIN_MASS


def ask(model: str, prompt: str, labels: list[str], url: str = DEFAULT_URL, timeout: float = 120) -> Judgment:
    body = {
        "model": model, "stream": False, "think": False,
        "logprobs": True, "top_logprobs": 20,
        "options": {"temperature": 0, "num_predict": 1},
        "messages": [{"role": "user", "content": prompt}],
    }
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.load(r)
    ms = (time.perf_counter() - t0) * 1000
    return parse(d, labels, ms)


def parse(response: dict, labels: list[str], latency_ms: float = 0.0) -> Judgment:
    """Turn an Ollama /api/chat response into a Judgment (split out so it can be tested offline)."""
    raw = {lab: 0.0 for lab in labels}
    for t in response["logprobs"][0]["top_logprobs"]:
        tok = t["token"].strip()  # " Y" and "Y" are treated as the same answer
        if tok in raw:
            raw[tok] += math.exp(t["logprob"])
    mass = sum(raw.values())
    probs = {k: (v / mass if mass > 0 else 0.0) for k, v in raw.items()}
    return Judgment(probs, mass, latency_ms)


CONFIDENTIAL_PROMPT = {
    "ja": ("次の依頼の本文に、実際の機密情報が書かれていますか？ 機密とは次のものです。\n{definition}\n"
           "話題として触れているだけなら N です。Y か N の1文字だけで答えてください。\n\n依頼: {text}"),
    "en": ("Does the following request contain actual sensitive data? Sensitive data means:\n{definition}\n"
           "If it only mentions the topic, answer N. Answer with a single letter, Y or N.\n\nRequest: {text}"),
}

GENERIC_DEFINITION = {
    "ja": "パスワード・APIキー・トークンなどの認証情報、または個人の電話番号・メールアドレス・住所・口座番号",
    "en": "credentials such as passwords, API keys or tokens, or personal phone numbers, email addresses, home addresses or bank account numbers",
}


def confidential_prompt(text: str, lang: str = "ja", definition: str | None = None) -> str:
    """Build the Y/N question. Write your own ``definition`` (chapter 10): the generic one misses what matters to you."""
    return CONFIDENTIAL_PROMPT[lang].format(text=text, definition=definition or GENERIC_DEFINITION[lang])
