from datetime import datetime

from ingest.db import get_connection, get_last_synced_at, init_db, set_last_synced_at
from ingest.fetch_jira import run

import pytest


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
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append(dict(params))
        return FakeResponse(*self._responses.pop(0))


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr("ingest.jira_client.time.sleep", lambda seconds: None)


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


def test_run_uses_full_jql_when_no_prior_sync(tmp_path):
    db_path = tmp_path / "test.db"
    session = FakeSession([(200, {"total": 1, "issues": [_raw_issue("OFBIZ-1")]})])
    run(db_path, session=session)
    assert session.calls[0]["jql"] == "project = OFBIZ ORDER BY key ASC"


def test_run_uses_incremental_jql_when_prior_sync_exists(tmp_path):
    db_path = tmp_path / "test.db"
    conn = get_connection(db_path)
    init_db(conn)
    set_last_synced_at(conn, "jira", "2026/08/01 00:00")
    conn.close()

    session = FakeSession([(200, {"total": 1, "issues": [_raw_issue("OFBIZ-1")]})])
    run(db_path, session=session)
    assert session.calls[0]["jql"] == 'project = OFBIZ AND updated >= "2026/08/01 00:00" ORDER BY key ASC'


def test_run_force_full_ignores_prior_sync(tmp_path):
    db_path = tmp_path / "test.db"
    conn = get_connection(db_path)
    init_db(conn)
    set_last_synced_at(conn, "jira", "2026/08/01 00:00")
    conn.close()

    session = FakeSession([(200, {"total": 1, "issues": [_raw_issue("OFBIZ-1")]})])
    run(db_path, session=session, force_full=True)
    assert session.calls[0]["jql"] == "project = OFBIZ ORDER BY key ASC"


def test_run_writes_watermark_using_run_started_time_minus_buffer(tmp_path):
    db_path = tmp_path / "test.db"
    session = FakeSession([(200, {"total": 1, "issues": [_raw_issue("OFBIZ-1")]})])
    fixed_now = datetime(2026, 8, 7, 14, 35)

    run(db_path, session=session, now=fixed_now)

    conn = get_connection(db_path)
    assert get_last_synced_at(conn, "jira") == "2026/08/07 14:30"
    conn.close()


def test_run_does_not_advance_watermark_on_failure(tmp_path):
    db_path = tmp_path / "test.db"
    failing_session = FakeSession([(500, {}), (500, {}), (500, {})])

    with pytest.raises(RuntimeError):
        run(db_path, session=failing_session)

    conn = get_connection(db_path)
    assert get_last_synced_at(conn, "jira") is None
    conn.close()


def test_run_does_not_advance_watermark_after_partial_success_then_failure(tmp_path):
    db_path = tmp_path / "test.db"
    session = FakeSession([
        (200, {"total": 2, "issues": [_raw_issue("OFBIZ-1")]}),
        (500, {}), (500, {}), (500, {}),
    ])

    with pytest.raises(RuntimeError):
        run(db_path, session=session)

    conn = get_connection(db_path)
    # OFBIZ-1 from the first (successful) page was committed -- upserts are idempotent,
    # so this is harmless -- but the watermark must NOT have advanced, since the run as a
    # whole failed on page 2. The next run must still treat this as needing that data.
    assert conn.execute("SELECT COUNT(*) FROM issues").fetchone()[0] == 1
    assert get_last_synced_at(conn, "jira") is None
    conn.close()


def test_run_force_full_still_writes_fresh_watermark_on_success(tmp_path):
    db_path = tmp_path / "test.db"
    conn = get_connection(db_path)
    init_db(conn)
    set_last_synced_at(conn, "jira", "2026/08/01 00:00")
    conn.close()

    session = FakeSession([(200, {"total": 1, "issues": [_raw_issue("OFBIZ-1")]})])
    fixed_now = datetime(2026, 8, 7, 14, 35)

    run(db_path, session=session, force_full=True, now=fixed_now)

    conn = get_connection(db_path)
    # force_full ignores the OLD watermark for the JQL, but a successful run must still
    # write a fresh one -- this must not be silently skipped by a `if not force_full:` guard.
    assert get_last_synced_at(conn, "jira") == "2026/08/07 14:30"
    conn.close()
