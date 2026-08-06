# tests/test_fetch_jira.py
from ingest.db import get_connection
from ingest.fetch_jira import run


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload

    def raise_for_status(self):
        pass


class FakeSession:
    def __init__(self, responses):
        self._responses = list(responses)

    def get(self, url, params=None, timeout=None):
        return FakeResponse(*self._responses.pop(0))


def _raw_issue(key, comments=None):
    return {
        "key": key,
        "fields": {
            "issuetype": {"name": "Bug"},
            "priority": {"name": "Major"},
            "status": {"name": "Open"},
            "created": "2024-01-01T00:00:00.000+0000",
            "resolutiondate": None,
            "resolution": None,
            "reporter": {"name": "jdoe"},
            "assignee": None,
            "comment": {"comments": comments or []},
        },
        "changelog": {"histories": []},
    }


def test_run_populates_db_from_paginated_api(tmp_path):
    db_path = tmp_path / "test.db"
    session = FakeSession([
        (200, {
            "total": 2,
            "issues": [
                _raw_issue("OFBIZ-1", comments=[{"id": "1", "author": {"name": "jdoe"}, "created": "2024-01-02T00:00:00.000+0000"}]),
                _raw_issue("OFBIZ-2"),
            ],
        }),
    ])

    result = run(db_path, session=session)

    assert result == {"issue_count": 2, "comment_count": 1}
    conn = get_connection(db_path)
    issue_keys = [row[0] for row in conn.execute("SELECT key FROM issues ORDER BY key").fetchall()]
    assert issue_keys == ["OFBIZ-1", "OFBIZ-2"]
    comment_rows = conn.execute("SELECT id, issue_key, author_username FROM comments").fetchall()
    assert comment_rows == [(1, "OFBIZ-1", "jdoe")]
    conn.close()


def test_run_is_safe_to_rerun(tmp_path):
    db_path = tmp_path / "test.db"
    session = FakeSession([(200, {"total": 1, "issues": [_raw_issue("OFBIZ-1")]})])
    run(db_path, session=session)

    session2 = FakeSession([(200, {"total": 1, "issues": [_raw_issue("OFBIZ-1")]})])
    result = run(db_path, session=session2)

    assert result == {"issue_count": 1, "comment_count": 0}
    conn = get_connection(db_path)
    assert conn.execute("SELECT COUNT(*) FROM issues").fetchone()[0] == 1
    conn.close()
