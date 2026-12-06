"""Cloudflare two-account failover (owner's final directive, 7 Dec 2026) - no real request is made."""
import base64
import json
import os

os.environ["MOCK"] = "1"
import main as M          # noqa: E402
import prodreport as PR   # noqa: E402


class R:
    def __init__(self, code, body):
        self.status_code, self.ok, self._b = code, code == 200, body
        self.text = json.dumps(body)

    def json(self):
        return self._b


IMG = {"result": {"image": base64.b64encode(b"png").decode()}}


def _setup(monkeypatch, tmp_path, replies):
    monkeypatch.setenv("CF_ACCOUNT_ID", "acct1")
    monkeypatch.setenv("CF_API_TOKEN", "tok1")
    monkeypatch.setenv("CF_ACCOUNT_ID_2", "acct2")
    monkeypatch.setenv("CF_API_TOKEN_2", "tok2")
    monkeypatch.setattr(PR, "LEDGER", str(tmp_path / "cf.json"))
    monkeypatch.setattr(M, "CF_ACTIVE", 0)
    monkeypatch.setattr(M, "CF_QUOTA_OUT", False)
    calls = []

    def post(url, headers=None, **kw):
        acct = "1" if "/acct1/" in url else "2"
        calls.append(acct)
        return replies[acct].pop(0)
    monkeypatch.setattr(M.requests, "post", post)
    monkeypatch.setattr(M.extras, "note", lambda *a, **k: None)
    return calls


def test_daily_limit_moves_to_account_2(monkeypatch, tmp_path):
    calls = _setup(monkeypatch, tmp_path, {"1": [R(400, {"errors": [{"code": 4006, "message": "daily free allocation"}]})],
                                           "2": [R(200, IMG)]})
    assert M.cf_request("@cf/black-forest-labs/flux-1-schnell", "a quiet river at night") == b"png"
    assert calls == ["1", "2"] and M.CF_ACTIVE == 1
    led = json.load(open(tmp_path / "cf.json"))
    day = next(iter(led.values()))
    assert day["errors"]["quota"] == 1 and day["accounts"] == {"1": 1, "2": 1}
    assert "tok1" not in json.dumps(led) and "quiet river" not in json.dumps(led)    # no key, no prompt


def test_rate_limit_waits_once_then_retries_same_account(monkeypatch, tmp_path):
    calls = _setup(monkeypatch, tmp_path, {"1": [R(429, {"errors": "Too Many Requests"}), R(200, IMG)], "2": []})
    assert M.cf_request("@cf/black-forest-labs/flux-1-schnell", "x") == b"png"
    assert calls == ["1", "1"]


def test_refused_key_moves_to_account_2(monkeypatch, tmp_path):
    calls = _setup(monkeypatch, tmp_path, {"1": [R(401, {"errors": "Authentication error 10000"})], "2": [R(200, IMG)]})
    assert M.cf_request("@cf/black-forest-labs/flux-1-schnell", "x") == b"png"
    assert calls == ["1", "2"]


def test_both_used_up_then_agnes_and_it_is_counted(monkeypatch, tmp_path):
    q = {"errors": [{"code": 4006, "message": "daily free allocation"}]}
    _setup(monkeypatch, tmp_path, {"1": [R(400, q)], "2": [R(400, q)]})
    monkeypatch.setattr(M.extras, "agnes_ok", lambda: True)
    monkeypatch.setattr(M.extras, "agnes_image", lambda prompt, crop_16x9=True: b"agnes")
    assert M.cf_request("@cf/black-forest-labs/flux-1-schnell", "x") == b"agnes"
    day = next(iter(json.load(open(tmp_path / "cf.json")).values()))
    assert day["accounts"].get("agnes") == 1 and M.CF_QUOTA_OUT


def test_server_errors_are_bounded(monkeypatch, tmp_path):
    calls = _setup(monkeypatch, tmp_path, {"1": [R(503, {"e": 1})] * 5, "2": [R(503, {"e": 1})] * 5})
    try:
        M.cf_request("@cf/black-forest-labs/flux-1-schnell", "x")
        raise AssertionError("should give up")
    except RuntimeError:
        pass
    assert len(calls) <= 3                         # one try + at most 2 short waits - never an endless loop
