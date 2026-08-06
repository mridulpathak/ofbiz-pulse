import pandas as pd

from dashboard.data import contributor_activity, issue_mix, load_comments, load_issues, summary_counts
from ingest.db import get_connection, init_db, upsert_issue, upsert_comment

ROSTER = {"acme": {"jdoe"}}


def _issues_df():
    return pd.DataFrame([
        {
            "key": "OFBIZ-1", "issue_type": "Bug", "priority": "Major", "status": "Resolved",
            "created_date": pd.Timestamp("2024-01-05"), "resolved_date": pd.Timestamp("2024-01-10"),
            "resolution": "Fixed", "reporter_username": "jdoe", "assignee_username": "jdoe",
            "resolved_by_username": "jdoe",
        },
        {
            "key": "OFBIZ-2", "issue_type": "Improvement", "priority": "Minor", "status": "Open",
            "created_date": pd.Timestamp("2024-01-20"), "resolved_date": pd.NaT,
            "resolution": None, "reporter_username": "asmith", "assignee_username": None,
            "resolved_by_username": None,
        },
    ])


def _comments_df():
    return pd.DataFrame([
        {"id": 1, "issue_key": "OFBIZ-1", "author_username": "jdoe", "created_date": pd.Timestamp("2024-01-06")},
        {"id": 2, "issue_key": "OFBIZ-2", "author_username": "asmith", "created_date": pd.Timestamp("2024-01-21")},
    ])


def test_contributor_activity_counts_per_person_in_range():
    result = contributor_activity(
        _issues_df(), _comments_df(), ROSTER,
        start_date=pd.Timestamp("2024-01-01"), end_date=pd.Timestamp("2024-01-31"),
        selected_groups=["acme", "Ungrouped"],
    )
    jdoe_row = result[result["username"] == "jdoe"].iloc[0]
    assert jdoe_row["issues_reported"] == 1
    assert jdoe_row["issues_resolved"] == 1
    assert jdoe_row["comments_made"] == 1
    assert jdoe_row["group"] == "acme"


def test_contributor_activity_filters_by_selected_groups():
    result = contributor_activity(
        _issues_df(), _comments_df(), ROSTER,
        start_date=pd.Timestamp("2024-01-01"), end_date=pd.Timestamp("2024-01-31"),
        selected_groups=["acme"],
    )
    assert list(result["username"]) == ["jdoe"]


def test_contributor_activity_default_selected_contributors_is_unrestricted():
    result = contributor_activity(
        _issues_df(), _comments_df(), ROSTER,
        start_date=pd.Timestamp("2024-01-01"), end_date=pd.Timestamp("2024-01-31"),
        selected_groups=["acme", "Ungrouped"],
    )
    assert sorted(result["username"]) == ["asmith", "jdoe"]


def test_contributor_activity_filters_by_selected_contributors():
    result = contributor_activity(
        _issues_df(), _comments_df(), ROSTER,
        start_date=pd.Timestamp("2024-01-01"), end_date=pd.Timestamp("2024-01-31"),
        selected_groups=["acme", "Ungrouped"], selected_contributors=["jdoe"],
    )
    assert list(result["username"]) == ["jdoe"]


def test_contributor_activity_worked_on_dedupes_same_issue_across_activity_types():
    result = contributor_activity(
        _issues_df(), _comments_df(), ROSTER,
        start_date=pd.Timestamp("2024-01-01"), end_date=pd.Timestamp("2024-01-31"),
        selected_groups=["acme", "Ungrouped"],
    )
    jdoe_row = result[result["username"] == "jdoe"].iloc[0]
    asmith_row = result[result["username"] == "asmith"].iloc[0]
    # jdoe reported, resolved, AND commented on OFBIZ-1 only -> 1 distinct issue, not 3
    assert jdoe_row["issues_worked_on"] == 1
    # asmith reported and commented on OFBIZ-2 only -> 1 distinct issue, not 2
    assert asmith_row["issues_worked_on"] == 1


def test_contributor_activity_worked_on_counts_multiple_distinct_issues():
    issues_df = pd.DataFrame([
        {
            "key": "OFBIZ-1", "issue_type": "Bug", "priority": "Major", "status": "Resolved",
            "created_date": pd.Timestamp("2024-01-05"), "resolved_date": pd.Timestamp("2024-01-10"),
            "resolution": "Fixed", "reporter_username": "jdoe", "assignee_username": "jdoe",
            "resolved_by_username": "jdoe",
        },
        {
            "key": "OFBIZ-2", "issue_type": "Improvement", "priority": "Minor", "status": "Open",
            "created_date": pd.Timestamp("2024-01-20"), "resolved_date": pd.NaT,
            "resolution": None, "reporter_username": "asmith", "assignee_username": None,
            "resolved_by_username": None,
        },
    ])
    comments_df = pd.DataFrame([
        {"id": 1, "issue_key": "OFBIZ-1", "author_username": "jdoe", "created_date": pd.Timestamp("2024-01-06")},
        {"id": 2, "issue_key": "OFBIZ-2", "author_username": "jdoe", "created_date": pd.Timestamp("2024-01-21")},
    ])
    result = contributor_activity(
        issues_df, comments_df, ROSTER,
        start_date=pd.Timestamp("2024-01-01"), end_date=pd.Timestamp("2024-01-31"),
        selected_groups=["acme", "Ungrouped"],
    )
    jdoe_row = result[result["username"] == "jdoe"].iloc[0]
    # jdoe: reported+resolved OFBIZ-1, commented on OFBIZ-1 AND OFBIZ-2 -> 2 distinct issues
    assert jdoe_row["issues_worked_on"] == 2


def test_issue_mix_counts_by_type_and_priority_filtered_by_created_date():
    by_type, by_priority = issue_mix(
        _issues_df(), ROSTER,
        start_date=pd.Timestamp("2024-01-01"), end_date=pd.Timestamp("2024-01-10"),
        selected_groups=["acme"], selected_contributors=["jdoe", "asmith"],
    )
    assert by_type.set_index("issue_type")["count"].to_dict() == {"Bug": 1}
    assert by_priority.set_index("priority")["count"].to_dict() == {"Major": 1}


def test_issue_mix_filters_by_selected_contributors():
    by_type, by_priority = issue_mix(
        _issues_df(), ROSTER,
        start_date=pd.Timestamp("2024-01-01"), end_date=pd.Timestamp("2024-01-31"),
        selected_groups=["acme", "Ungrouped"], selected_contributors=["asmith"],
    )
    assert by_type.set_index("issue_type")["count"].to_dict() == {"Improvement": 1}


def test_summary_counts_unions_reported_resolved_and_commented_issues():
    summary = summary_counts(
        _issues_df(), _comments_df(), ROSTER,
        start_date=pd.Timestamp("2024-01-01"), end_date=pd.Timestamp("2024-01-31"),
        selected_groups=["acme", "Ungrouped"], selected_contributors=["jdoe", "asmith"],
    )
    assert summary == {
        "total_issues": 2,
        "total_issues_reported": 2,
        "total_issues_resolved": 1,
        "total_contributors": 2,
        "total_comments": 2,
    }


def test_summary_counts_filters_by_selected_contributors():
    summary = summary_counts(
        _issues_df(), _comments_df(), ROSTER,
        start_date=pd.Timestamp("2024-01-01"), end_date=pd.Timestamp("2024-01-31"),
        selected_groups=["acme", "Ungrouped"], selected_contributors=["jdoe"],
    )
    assert summary == {
        "total_issues": 1,
        "total_issues_reported": 1,
        "total_issues_resolved": 1,
        "total_contributors": 1,
        "total_comments": 1,
    }


def test_load_issues_and_comments_normalize_tz_aware_timestamps(tmp_path):
    db_path = tmp_path / "test.db"
    conn = get_connection(db_path)
    init_db(conn)
    upsert_issue(conn, {
        "key": "OFBIZ-1", "issue_type": "Bug", "priority": "Major", "status": "Open",
        "created_date": "2024-01-05T10:00:00.000+0000", "resolved_date": None,
        "resolution": None, "reporter_username": "jdoe", "assignee_username": None,
        "resolved_by_username": None,
    })
    upsert_comment(conn, {"id": 1, "issue_key": "OFBIZ-1", "author_username": "jdoe", "created_date": "2024-01-06T10:00:00.000+0000"})

    issues_df = load_issues(conn)
    comments_df = load_comments(conn)
    conn.close()

    assert issues_df["created_date"].dt.tz is None
    assert issues_df.loc[0, "created_date"] == pd.Timestamp("2024-01-05 10:00:00")
    assert comments_df["created_date"].dt.tz is None
    assert comments_df.loc[0, "created_date"] == pd.Timestamp("2024-01-06 10:00:00")


def test_summary_counts_total_issues_dedupes_across_different_contributors():
    issues_df = pd.DataFrame([
        {
            "key": "OFBIZ-1", "issue_type": "Bug", "priority": "Major", "status": "Open",
            "created_date": pd.Timestamp("2024-01-05"), "resolved_date": pd.NaT,
            "resolution": None, "reporter_username": "jdoe", "assignee_username": None,
            "resolved_by_username": None,
        },
    ])
    comments_df = pd.DataFrame([
        {"id": 1, "issue_key": "OFBIZ-1", "author_username": "asmith", "created_date": pd.Timestamp("2024-01-06")},
    ])
    summary = summary_counts(
        issues_df, comments_df, ROSTER,
        start_date=pd.Timestamp("2024-01-01"), end_date=pd.Timestamp("2024-01-31"),
        selected_groups=["acme", "Ungrouped"], selected_contributors=["jdoe", "asmith"],
    )
    # jdoe reported OFBIZ-1, asmith commented on OFBIZ-1 -- the same single issue touched by
    # two different people. total_issues must be 1 (distinct issue), not 2 (a naive
    # per-contributor sum would give 2, which is exactly the bug this test guards against).
    assert summary["total_issues"] == 1

    result = contributor_activity(
        issues_df, comments_df, ROSTER,
        start_date=pd.Timestamp("2024-01-01"), end_date=pd.Timestamp("2024-01-31"),
        selected_groups=["acme", "Ungrouped"], selected_contributors=["jdoe", "asmith"],
    )
    # Each person's own issues_worked_on is 1, but summing across contributors (2) would
    # overcount the totals-row distinct value (1) -- this is exactly the invariant the
    # totals row in dashboard/app.py's Total row relies on.
    assert result["issues_worked_on"].sum() == 2


def test_contributor_activity_empty_selected_contributors_shows_nobody():
    result = contributor_activity(
        _issues_df(), _comments_df(), ROSTER,
        start_date=pd.Timestamp("2024-01-01"), end_date=pd.Timestamp("2024-01-31"),
        selected_groups=["acme", "Ungrouped"], selected_contributors=[],
    )
    assert result.empty
