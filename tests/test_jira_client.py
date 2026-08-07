import pytest
import requests

from ingest.jira_client import fetch_all_issues


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


class FakeSession:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append(dict(params))
        status_code, payload = self._responses.pop(0)
        return FakeResponse(status_code, payload)


def _issue(key):
    return {"key": key, "fields": {}, "changelog": {"histories": []}}


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr("ingest.jira_client.time.sleep", lambda seconds: None)


def test_fetch_all_issues_paginates_until_total_reached():
    session = FakeSession([
        (200, {"total": 3, "issues": [_issue("OFBIZ-1"), _issue("OFBIZ-2")]}),
        (200, {"total": 3, "issues": [_issue("OFBIZ-3")]}),
    ])
    keys = [issue["key"] for issue in fetch_all_issues(page_size=2, session=session)]
    assert keys == ["OFBIZ-1", "OFBIZ-2", "OFBIZ-3"]
    assert session.calls[0]["startAt"] == 0
    assert session.calls[1]["startAt"] == 2


def test_fetch_all_issues_stops_on_empty_page():
    session = FakeSession([
        (200, {"total": 100, "issues": []}),
    ])
    keys = list(fetch_all_issues(page_size=2, session=session))
    assert keys == []


def test_fetch_all_issues_retries_on_server_error_then_succeeds():
    session = FakeSession([
        (500, {}),
        (200, {"total": 1, "issues": [_issue("OFBIZ-1")]}),
    ])
    keys = [issue["key"] for issue in fetch_all_issues(page_size=2, session=session)]
    assert keys == ["OFBIZ-1"]


def test_fetch_all_issues_raises_after_max_retries():
    session = FakeSession([(500, {}), (500, {}), (500, {})])
    with pytest.raises(RuntimeError):
        list(fetch_all_issues(page_size=2, session=session))


def test_search_jql_includes_updated_since_when_provided():
    session = FakeSession([(200, {"total": 1, "issues": [_issue("OFBIZ-1")]})])
    list(fetch_all_issues(page_size=2, session=session, updated_since="2026/08/01 00:00"))
    assert session.calls[0]["jql"] == 'project = OFBIZ AND updated >= "2026/08/01 00:00" ORDER BY key ASC'


def test_search_jql_omits_updated_since_when_not_provided():
    session = FakeSession([(200, {"total": 1, "issues": [_issue("OFBIZ-1")]})])
    list(fetch_all_issues(page_size=2, session=session))
    assert session.calls[0]["jql"] == "project = OFBIZ ORDER BY key ASC"
