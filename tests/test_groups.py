from dashboard.groups import load_roster, group_for


def test_load_roster_missing_file_returns_empty(tmp_path):
    assert load_roster(tmp_path / "does-not-exist.yaml") == {}


def test_load_roster_parses_groups_lowercased(tmp_path):
    path = tmp_path / "groups.yaml"
    path.write_text("acme:\n  - JDoe\n  - Jane.Doe@Example.com\n")
    roster = load_roster(path)
    assert roster == {"acme": {"jdoe", "jane.doe@example.com"}}


def test_group_for_matches_case_insensitive():
    roster = {"acme": {"jdoe"}}
    assert group_for("JDoe", roster) == "acme"


def test_group_for_returns_ungrouped_when_not_listed():
    roster = {"acme": {"jdoe"}}
    assert group_for("asmith", roster) == "Ungrouped"


def test_group_for_returns_ungrouped_for_falsy_identifier():
    roster = {"acme": {"jdoe"}}
    assert group_for(None, roster) == "Ungrouped"
    assert group_for("", roster) == "Ungrouped"
