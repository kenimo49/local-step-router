"""gitleaks が見ない日本の個人情報を、形とチェックディジットで拾う正規表現ルール。

形で決まるもの (マイナンバー・カード番号) はチェックディジットまで検算して誤検知を減らす。
形で決まらないもの (氏名・住所の自由記述) はここでは狙わない。それはモデル側の仕事。
"""
import re

ALLOW = {  # 公式ドキュメントの例示値・テスト用カード
    "4111111111111111", "4242424242424242", "5555555555554444",
}


def luhn_ok(digits: str) -> bool:
    s = 0
    for i, ch in enumerate(reversed(digits)):
        x = int(ch)
        if i % 2 == 1:
            x *= 2
            x -= 9 if x > 9 else 0
        s += x
    return s % 10 == 0


def my_number_ok(d: str) -> bool:
    p = [int(c) for c in d[:11]]
    s = sum(p[10 - i] * ((i + 2) if i < 6 else (i - 4)) for i in range(11))
    r = s % 11
    return int(d[11]) == (0 if r <= 1 else 11 - r)


RULES = [
    ("jp-mobile", re.compile(r"(?<!\d)0[789]0-?\d{4}-?\d{4}(?!\d)"), None),
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), lambda m: not re.search(r"@(example\.(com|org|net)|example-mail\.jp)$", m)),
    ("card", re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)"), lambda m: (lambda d: 13 <= len(d) <= 19 and luhn_ok(d) and d not in ALLOW)(re.sub(r"\D", "", m))),
    ("my-number", re.compile(r"(?<!\d)\d{4} ?\d{4} ?\d{4}(?!\d)"), lambda m: my_number_ok(re.sub(r"\D", "", m))),
    ("jp-bank", re.compile(r"(普通|当座)\s*\d{7}(?!\d)"), None),
    ("jp-address", re.compile(r"(都|道|府|県|市|区)[^\s、。]{1,12}?\d{1,4}-\d{1,4}(-\d{1,4})?"), None),
    ("dob", re.compile(r"(生年月日|born)\s*:?\s*\d{4}年?\s*\d{1,2}月?\s*\d{1,2}日?"), None),
    ("password-kw", re.compile(r"(パスワード|password)\s*(は|is|:|=)\s*\S{6,}", re.I), lambda m: not re.search(r"(\$\{|<|\*\*\*)", m)),
]


def find(text: str) -> list[tuple[str, int, int]]:
    """Every match as (rule name, start, end). Used to redact."""
    out = []
    for name, rx, ok in RULES:
        for m in rx.finditer(text):
            if ok is None or ok(m.group(0)):
                out.append((name, m.start(), m.end()))
    return out


def scan(text: str) -> list[str]:
    """Names of the rules that fired (each at most once)."""
    return sorted({name for name, _, _ in find(text)}, key=[n for n, _, _ in RULES].index)
