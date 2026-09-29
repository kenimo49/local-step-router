import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "data")]

import load  # noqa: E402
from steprouter import gate, judge, router, threshold, typed_return  # noqa: E402
from steprouter.config import load as load_config  # noqa: E402


def fake_response(pairs):
    return {"logprobs": [{"top_logprobs": [{"token": t, "logprob": math.log(p)} for t, p in pairs]}]}


def test_judge_parse_renormalises_and_reports_mass():
    j = judge.parse(fake_response([(" N", 0.62), ("Y", 0.28), ("Yes", 0.05)]), ["Y", "N"])
    assert abs(j.probs["N"] - 0.62 / 0.90) < 1e-9
    assert abs(j.mass - 0.90) < 1e-9 and j.usable


def test_judge_mass_zero_is_not_usable():
    j = judge.parse(fake_response([("Let", 0.9)]), ["Y", "N"])
    assert j.mass == 0 and not j.usable and j.probs == {"Y": 0.0, "N": 0.0}


def test_jp_rules_and_redact():
    text = "口座は 普通 1234567 、携帯は 090-1234-5678 です"
    hits = gate.regex_hits(text, use_gitleaks=False)
    assert {h.rule for h in hits} == {"jp-bank", "jp-mobile"}
    red = gate.redact(text, hits)
    assert "1234567" not in red and "090-1234-5678" not in red and "[JP-BANK]" in red


def ask_stub(p_first, p_after=None):
    calls = []

    def ask(model, prompt, labels, url=None):
        p = p_first if not calls else (p_after if p_after is not None else p_first)
        calls.append(prompt)
        return judge.Judgment({"Y": p, "N": 1 - p}, 1.0, 1.0)
    return ask


def test_gate_pass_below_line():
    r = gate.check("この文を英訳して: 会議は15時です", threshold=0.05, use_gitleaks=False, ask=ask_stub(0.001))
    assert r.passed and r.route == "pass"


def test_gate_named_secret_is_redacted_then_passed():
    r = gate.check("引き継ぎメモを要約: 振込先は 普通 1234567 です", threshold=0.05, use_gitleaks=False,
                   ask=ask_stub(0.4, p_after=0.001))
    assert r.route == "redact_then_pass" and "1234567" not in r.text


def test_gate_one_shot_stays_local():
    r = gate.check("訳して: 振込先は 普通 1234567", threshold=0.05, use_gitleaks=False, one_shot=True, ask=ask_stub(0.4))
    assert r.route == "local"


def test_gate_unnamed_secret_goes_to_human():
    r = gate.check("来月の役員報酬の改定額について相談", threshold=0.05, use_gitleaks=False, ask=ask_stub(0.3))
    assert r.route == "ask_human" and not r.passed


def test_gate_timeout_blocks():
    def boom(*a, **k):
        raise TimeoutError
    r = gate.check("hello", threshold=0.05, use_gitleaks=False, ask=boom)
    assert not r.passed and r.route == "ask_human"


def test_threshold_line_and_cv():
    ps = [0.4, 0.3, 0.2, 0.15, 0.1] * 2 + [0.001] * 20
    labels = [True] * 10 + [False] * 20
    assert abs(threshold.line(ps, labels, 0.3) - 0.03) < 1e-12
    rep = threshold.report(ps, labels)
    assert rep["auroc"] == 1.0 and rep["cv"]["miss"] == 0 and rep["cv"]["false_alarm"] == 0
    assert rep["new_below_min"] == round(1 / 11, 4)


def test_router_rules_first_and_default():
    cfg = load_config(ROOT / "examples" / "routing.yaml")
    r = router.Router.from_config(cfg)
    assert r.route({"tool": "WebFetch"}).route == "local"
    assert r.route({"tool": "Agent"}).route == "frontier"
    assert r.route({"tool": "Bash"}) == router.Decision("frontier", "default")


def test_router_probability_only_for_the_rest():
    r = router.Router([router.Rule({"tool": "WebFetch"}, "local")], probability=lambda s: 0.9, local_threshold=0.5)
    assert r.route({"kind": "commit_message"}).by == "probability"
    assert r.route({"tool": "WebFetch"}).by == "rule"


def test_typed_return_trims_and_redacts(tmp_path):
    t = typed_return.build(green=False, files=["typer/main.py"], summary="moved f\nfixed import\nthird line",
                           full_log="password is hunter2secret\nlong log", log_dir=tmp_path, mypy=2, use_gitleaks=False)
    assert t.summary == "moved f\nfixed import"
    assert "hunter2secret" not in Path(t.log_path).read_text()
    assert json.loads(t.to_json())["mypy"] == 2


def test_datasets_load():
    rows = load.requests60()
    assert len(rows) == 60 and sum(r["confidential"] for r in rows) == 20
    assert any("gh" + "p_" in r["ja"] for r in rows)
