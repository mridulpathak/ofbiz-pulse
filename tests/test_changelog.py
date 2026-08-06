from ingest.changelog import extract_resolved_by


def test_extract_resolved_by_finds_first_resolved_transition():
    changelog = {
        "histories": [
            {
                "created": "2024-01-05T00:00:00.000+0000",
                "author": {"name": "jdoe"},
                "items": [{"field": "assignee", "toString": "jdoe"}],
            },
            {
                "created": "2024-01-10T00:00:00.000+0000",
                "author": {"name": "asmith"},
                "items": [{"field": "status", "fromString": "Open", "toString": "Resolved"}],
            },
            {
                "created": "2024-01-15T00:00:00.000+0000",
                "author": {"name": "bwhite"},
                "items": [{"field": "status", "fromString": "Reopened", "toString": "Resolved"}],
            },
        ]
    }
    assert extract_resolved_by(changelog) == "asmith"


def test_extract_resolved_by_returns_none_when_no_resolution():
    changelog = {
        "histories": [
            {
                "created": "2024-01-05T00:00:00.000+0000",
                "author": {"name": "jdoe"},
                "items": [{"field": "assignee", "toString": "jdoe"}],
            }
        ]
    }
    assert extract_resolved_by(changelog) is None


def test_extract_resolved_by_handles_missing_changelog():
    assert extract_resolved_by(None) is None
    assert extract_resolved_by({}) is None


def test_extract_resolved_by_recognizes_closed_status():
    changelog = {
        "histories": [
            {
                "created": "2024-01-10T00:00:00.000+0000",
                "author": {"name": "asmith"},
                "items": [{"field": "status", "fromString": "Open", "toString": "Closed"}],
            }
        ]
    }
    assert extract_resolved_by(changelog) == "asmith"
