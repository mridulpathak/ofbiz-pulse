import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS issues (
    key TEXT PRIMARY KEY,
    issue_type TEXT,
    priority TEXT,
    status TEXT,
    created_date TEXT,
    resolved_date TEXT,
    resolution TEXT,
    reporter_username TEXT,
    assignee_username TEXT,
    resolved_by_username TEXT
);

CREATE TABLE IF NOT EXISTS comments (
    id INTEGER PRIMARY KEY,
    issue_key TEXT REFERENCES issues(key),
    author_username TEXT,
    created_date TEXT
);

CREATE TABLE IF NOT EXISTS sync_state (
    source TEXT PRIMARY KEY,
    last_synced_at TEXT
);
"""

_ISSUE_UPSERT = """
INSERT INTO issues (
    key, issue_type, priority, status, created_date, resolved_date,
    resolution, reporter_username, assignee_username, resolved_by_username
) VALUES (
    :key, :issue_type, :priority, :status, :created_date, :resolved_date,
    :resolution, :reporter_username, :assignee_username, :resolved_by_username
)
ON CONFLICT(key) DO UPDATE SET
    issue_type = excluded.issue_type,
    priority = excluded.priority,
    status = excluded.status,
    created_date = excluded.created_date,
    resolved_date = excluded.resolved_date,
    resolution = excluded.resolution,
    reporter_username = excluded.reporter_username,
    assignee_username = excluded.assignee_username,
    resolved_by_username = excluded.resolved_by_username
"""

_COMMENT_UPSERT = """
INSERT INTO comments (id, issue_key, author_username, created_date)
VALUES (:id, :issue_key, :author_username, :created_date)
ON CONFLICT(id) DO UPDATE SET
    issue_key = excluded.issue_key,
    author_username = excluded.author_username,
    created_date = excluded.created_date
"""


def get_connection(db_path):
    return sqlite3.connect(str(Path(db_path)))


def init_db(conn):
    conn.executescript(SCHEMA)
    conn.commit()


def upsert_issue(conn, issue):
    conn.execute(_ISSUE_UPSERT, issue)
    conn.commit()


def upsert_comment(conn, comment):
    conn.execute(_COMMENT_UPSERT, comment)
    conn.commit()


def get_last_synced_at(conn, source):
    row = conn.execute(
        "SELECT last_synced_at FROM sync_state WHERE source = ?", (source,)
    ).fetchone()
    return row[0] if row else None


def set_last_synced_at(conn, source, timestamp):
    conn.execute(
        """
        INSERT INTO sync_state (source, last_synced_at)
        VALUES (:source, :timestamp)
        ON CONFLICT(source) DO UPDATE SET last_synced_at = excluded.last_synced_at
        """,
        {"source": source, "timestamp": timestamp},
    )
    conn.commit()
