import sqlite3

import pytest

from ingest.db import get_connection, init_db, upsert_issue, upsert_comment, get_last_synced_at, set_last_synced_at


@pytest.fixture
def conn(tmp_path):
    db_path = tmp_path / "test.db"
    connection = get_connection(db_path)
    init_db(connection)
    yield connection
    connection.close()


def _issue(**overrides):
    base = {
        "key": "OFBIZ-1",
        "issue_type": "Bug",
        "priority": "Major",
        "status": "Open",
        "created_date": "2024-01-01T00:00:00.000+0000",
        "resolved_date": None,
        "resolution": None,
        "reporter_username": "jdoe",
        "assignee_username": "jdoe",
        "resolved_by_username": None,
    }
    base.update(overrides)
    return base


def test_upsert_issue_inserts_new(conn):
    upsert_issue(conn, _issue())
    row = conn.execute("SELECT key, issue_type, reporter_username FROM issues WHERE key = ?", ("OFBIZ-1",)).fetchone()
    assert row == ("OFBIZ-1", "Bug", "jdoe")


def test_upsert_issue_updates_existing(conn):
    upsert_issue(conn, _issue())
    upsert_issue(conn, _issue(status="Resolved", resolution="Fixed", resolved_by_username="asmith"))
    rows = conn.execute("SELECT key FROM issues").fetchall()
    assert len(rows) == 1
    row = conn.execute("SELECT status, resolution, resolved_by_username FROM issues WHERE key = ?", ("OFBIZ-1",)).fetchone()
    assert row == ("Resolved", "Fixed", "asmith")


def test_upsert_comment_inserts_and_updates(conn):
    upsert_issue(conn, _issue())
    upsert_comment(conn, {"id": 1, "issue_key": "OFBIZ-1", "author_username": "jdoe", "created_date": "2024-01-02T00:00:00.000+0000"})
    upsert_comment(conn, {"id": 1, "issue_key": "OFBIZ-1", "author_username": "asmith", "created_date": "2024-01-02T00:00:00.000+0000"})
    rows = conn.execute("SELECT id, author_username FROM comments").fetchall()
    assert rows == [(1, "asmith")]


def test_get_last_synced_at_returns_none_when_absent(conn):
    assert get_last_synced_at(conn, "jira") is None


def test_set_and_get_last_synced_at_roundtrip(conn):
    set_last_synced_at(conn, "jira", "2026/08/07 14:30")
    assert get_last_synced_at(conn, "jira") == "2026/08/07 14:30"


def test_set_last_synced_at_updates_existing_value(conn):
    set_last_synced_at(conn, "jira", "2026/08/07 14:30")
    set_last_synced_at(conn, "jira", "2026/08/07 15:00")
    assert get_last_synced_at(conn, "jira") == "2026/08/07 15:00"


def test_sync_state_is_keyed_per_source(conn):
    set_last_synced_at(conn, "jira", "2026/08/07 14:30")
    set_last_synced_at(conn, "github", "2026/08/07 16:00")
    assert get_last_synced_at(conn, "jira") == "2026/08/07 14:30"
    assert get_last_synced_at(conn, "github") == "2026/08/07 16:00"
