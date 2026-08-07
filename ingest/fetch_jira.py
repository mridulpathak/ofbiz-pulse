import sys
from datetime import datetime, timedelta
from pathlib import Path

from ingest.db import get_connection, get_last_synced_at, init_db, set_last_synced_at, upsert_comment, upsert_issue
from ingest.jira_client import fetch_all_issues
from ingest.transform import comments_for_issue, issue_to_row

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "dashboard.db"
SYNC_SOURCE = "jira"
SYNC_BUFFER = timedelta(minutes=5)
JQL_TIMESTAMP_FORMAT = "%Y/%m/%d %H:%M"


def run(db_path=DEFAULT_DB_PATH, session=None, force_full=False, now=None):
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = get_connection(db_path)
    init_db(conn)

    now = now or datetime.now()
    run_started_at = (now - SYNC_BUFFER).strftime(JQL_TIMESTAMP_FORMAT)
    updated_since = None if force_full else get_last_synced_at(conn, SYNC_SOURCE)

    issue_count = 0
    comment_count = 0
    for raw_issue in fetch_all_issues(session=session, updated_since=updated_since):
        upsert_issue(conn, issue_to_row(raw_issue))
        for comment_row in comments_for_issue(raw_issue):
            upsert_comment(conn, comment_row)
            comment_count += 1
        issue_count += 1
        if issue_count % 100 == 0:
            print(f"...{issue_count} issues processed", file=sys.stderr)

    set_last_synced_at(conn, SYNC_SOURCE, run_started_at)
    conn.close()
    return {"issue_count": issue_count, "comment_count": comment_count}


if __name__ == "__main__":
    force_full = "--full" in sys.argv
    result = run(force_full=force_full)
    print(f"Done: {result['issue_count']} issues, {result['comment_count']} comments", file=sys.stderr)
