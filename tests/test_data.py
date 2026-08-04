import pandas as pd

from dashboard.data import contributor_activity, issue_mix, summary_counts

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


def test_issue_mix_counts_by_type_and_priority_filtered_by_created_date():
    by_type, by_priority = issue_mix(
        _issues_df(), ROSTER,
        start_date=pd.Timestamp("2024-01-01"), end_date=pd.Timestamp("2024-01-10"),
        selected_groups=["acme"],
    )
    assert by_type.set_index("issue_type")["count"].to_dict() == {"Bug": 1}
    assert by_priority.set_index("priority")["count"].to_dict() == {"Major": 1}


def test_summary_counts_unions_reported_resolved_and_commented_issues():
    summary = summary_counts(
        _issues_df(), _comments_df(), ROSTER,
        start_date=pd.Timestamp("2024-01-01"), end_date=pd.Timestamp("2024-01-31"),
        selected_groups=["acme", "Ungrouped"],
    )
    assert summary == {"total_issues": 2, "total_contributors": 2, "total_comments": 2}
