from ingest.transform import issue_to_row, comments_for_issue


def _raw_issue(**field_overrides):
    fields = {
        "issuetype": {"name": "Bug"},
        "priority": {"name": "Major"},
        "status": {"name": "Resolved"},
        "created": "2024-01-01T00:00:00.000+0000",
        "resolutiondate": "2024-01-10T00:00:00.000+0000",
        "resolution": {"name": "Fixed"},
        "reporter": {"name": "jdoe"},
        "assignee": {"name": "asmith"},
        "comment": {"comments": []},
    }
    fields.update(field_overrides)
    changelog = {
        "histories": [
            {
                "created": "2024-01-10T00:00:00.000+0000",
                "author": {"name": "asmith"},
                "items": [{"field": "status", "fromString": "Open", "toString": "Resolved"}],
            }
        ]
    }
    return {"key": "OFBIZ-1", "fields": fields, "changelog": changelog}


def test_issue_to_row_maps_all_fields():
    row = issue_to_row(_raw_issue())
    assert row == {
        "key": "OFBIZ-1",
        "issue_type": "Bug",
        "priority": "Major",
        "status": "Resolved",
        "created_date": "2024-01-01T00:00:00.000+0000",
        "resolved_date": "2024-01-10T00:00:00.000+0000",
        "resolution": "Fixed",
        "reporter_username": "jdoe",
        "assignee_username": "asmith",
        "resolved_by_username": "asmith",
    }


def test_issue_to_row_handles_unresolved_issue():
    raw = _raw_issue(resolutiondate=None, resolution=None, assignee=None)
    raw["changelog"] = {"histories": []}
    row = issue_to_row(raw)
    assert row["resolved_date"] is None
    assert row["resolution"] is None
    assert row["assignee_username"] is None
    assert row["resolved_by_username"] is None


def test_comments_for_issue_maps_comments():
    raw = _raw_issue(comment={
        "comments": [
            {"id": "100", "author": {"name": "jdoe"}, "created": "2024-01-02T00:00:00.000+0000"},
            {"id": "101", "author": {"name": "asmith"}, "created": "2024-01-03T00:00:00.000+0000"},
        ]
    })
    rows = comments_for_issue(raw)
    assert rows == [
        {"id": 100, "issue_key": "OFBIZ-1", "author_username": "jdoe", "created_date": "2024-01-02T00:00:00.000+0000"},
        {"id": 101, "issue_key": "OFBIZ-1", "author_username": "asmith", "created_date": "2024-01-03T00:00:00.000+0000"},
    ]


def test_comments_for_issue_handles_no_comments():
    raw = _raw_issue(comment={"comments": []})
    assert comments_for_issue(raw) == []
