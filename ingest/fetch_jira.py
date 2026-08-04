import sys
from pathlib import Path

from ingest.db import get_connection, init_db, upsert_issue, upsert_comment
from ingest.jira_client import fetch_all_issues
from ingest.transform import issue_to_row, comments_for_issue

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "dashboard.db"


def run(db_path=DEFAULT_DB_PATH, session=None):
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = get_connection(db_path)
    init_db(conn)

    issue_count = 0
    comment_count = 0
    for raw_issue in fetch_all_issues(session=session):
        upsert_issue(conn, issue_to_row(raw_issue))
        for comment_row in comments_for_issue(raw_issue):
            upsert_comment(conn, comment_row)
            comment_count += 1
        issue_count += 1
        if issue_count % 100 == 0:
            print(f"...{issue_count} issues processed", file=sys.stderr)

    conn.close()
    return {"issue_count": issue_count, "comment_count": comment_count}


if __name__ == "__main__":
    result = run()
    print(f"Done: {result['issue_count']} issues, {result['comment_count']} comments", file=sys.stderr)
