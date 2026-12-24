import pytest
import requests
from label_trust import fink


class Reply:
    def __init__(self, body, status=200, text=None):
        self.body, self.status_code, self.text = body, status, text

    def json(self):
        if self.text is not None:
            raise requests.JSONDecodeError("not JSON", self.text, 0)
        return self.body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


def fake(monkeypatch, replies):
    calls = []

    def _post(url, json=None, timeout=None):
        calls.append((url, json, timeout))
        reply = replies[min(len(calls), len(replies)) - 1]
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(fink.requests, "post", _post)
    monkeypatch.setattr(fink.time, "sleep", lambda s: None)
    return calls


def test_second_call_uses_saved_copy(monkeypatch, tmp_path):
    calls = fake(monkeypatch, [Reply([{"a": 1}])])
    assert fink.post("tags", {"tag": "in_tns"}, tmp_path) == [{"a": 1}]
    assert fink.post("tags", {"tag": "in_tns"}, tmp_path) == [{"a": 1}]
    assert len(calls) == 1
    assert calls[0][0] == "https://api.lsst.fink-portal.org/api/v1/tags"
    assert calls[0][2] == 60


def test_different_requests_are_saved_separately(monkeypatch, tmp_path):
    fake(monkeypatch, [Reply([1]), Reply([2])])
    assert fink.post("tags", {"n": 1}, tmp_path) == [1]
    assert fink.post("tags", {"n": 2}, tmp_path) == [2]


def test_timeout_is_retried(monkeypatch, tmp_path):
    calls = fake(monkeypatch, [requests.Timeout(), requests.Timeout(), Reply([])])
    assert fink.post("tags", {}, tmp_path) == []
    assert len(calls) == 3


def test_error_message_stops_and_saves_nothing(monkeypatch, tmp_path):
    fake(monkeypatch, [Reply({"status": "error", "text": "too many"})])
    with pytest.raises(fink.FinkError, match="too many"):
        fink.post("tags", {}, tmp_path)
    assert list(tmp_path.rglob("*.json")) == []


def test_gives_up_after_three_tries(monkeypatch, tmp_path):
    calls = fake(monkeypatch, [requests.Timeout()])
    with pytest.raises(fink.FinkError):
        fink.post("tags", {}, tmp_path)
    assert len(calls) == 3


def test_refusal_is_reported_and_not_retried(monkeypatch, tmp_path):
    # Fink really answers like this: status 400, single quotes, not JSON.
    text = "{'status': 'error', 'text': 'You cannot return more than 100 objects'}"
    calls = fake(monkeypatch, [Reply(None, status=400, text=text)])
    with pytest.raises(fink.FinkError, match="more than 100 objects"):
        fink.post("conesearch", {}, tmp_path)
    assert len(calls) == 1


def test_server_trouble_is_retried(monkeypatch, tmp_path):
    calls = fake(monkeypatch, [Reply(None, status=502, text="<html>Bad Gateway"), Reply([1])])
    assert fink.post("tags", {}, tmp_path) == [1]
    assert len(calls) == 2
