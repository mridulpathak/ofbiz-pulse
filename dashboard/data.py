# dashboard/data.py
import pandas as pd

from dashboard.groups import group_for


def load_issues(conn):
    df = pd.read_sql_query("SELECT * FROM issues", conn, parse_dates=["created_date", "resolved_date"])
    return _drop_tz(df, ["created_date", "resolved_date"])


def load_comments(conn):
    df = pd.read_sql_query("SELECT * FROM comments", conn, parse_dates=["created_date"])
    return _drop_tz(df, ["created_date"])


def _drop_tz(df, columns):
    for column in columns:
        if isinstance(df[column].dtype, pd.DatetimeTZDtype):
            df[column] = df[column].dt.tz_localize(None)
    return df


def _union_size(row):
    sets = [value for value in row if isinstance(value, set)]
    if not sets:
        return 0
    return len(set.union(*sets))


def contributor_activity(issues_df, comments_df, roster, start_date, end_date, selected_groups, selected_contributors=None):
    reported_df = issues_df[issues_df["created_date"].between(start_date, end_date)]
    resolved_df = issues_df[
        issues_df["resolved_date"].notna() & issues_df["resolved_date"].between(start_date, end_date)
    ]
    commented_df = comments_df[comments_df["created_date"].between(start_date, end_date)]

    reported = reported_df.groupby("reporter_username").size().rename("issues_reported")
    resolved = resolved_df.groupby("resolved_by_username").size().rename("issues_resolved")
    commented = commented_df.groupby("author_username").size().rename("comments_made")

    reported_keys = reported_df.groupby("reporter_username")["key"].apply(set)
    resolved_keys = resolved_df.groupby("resolved_by_username")["key"].apply(set)
    commented_keys = commented_df.groupby("author_username")["issue_key"].apply(set)
    key_sets = pd.concat([reported_keys, resolved_keys, commented_keys], axis=1)
    worked_on = key_sets.apply(_union_size, axis=1)

    combined = pd.concat([reported, resolved, commented], axis=1).fillna(0).astype(int)
    combined.index.name = "username"
    combined = combined.reset_index()
    combined["issues_worked_on"] = combined["username"].map(worked_on).fillna(0).astype(int)
    combined["group"] = combined["username"].apply(lambda u: group_for(u, roster))
    combined = combined[combined["group"].isin(selected_groups)]
    if selected_contributors is not None:
        combined = combined[combined["username"].isin(selected_contributors)]
    combined["total_activity"] = combined["issues_reported"] + combined["issues_resolved"] + combined["comments_made"]
    return combined.sort_values("total_activity", ascending=False).reset_index(drop=True)


def issue_mix(issues_df, roster, start_date, end_date, selected_groups, selected_contributors):
    filtered = issues_df[issues_df["created_date"].between(start_date, end_date)].copy()
    filtered["group"] = filtered["reporter_username"].apply(lambda u: group_for(u, roster))
    filtered = filtered[filtered["group"].isin(selected_groups)]
    filtered = filtered[filtered["reporter_username"].isin(selected_contributors)]

    by_type = filtered["issue_type"].value_counts().rename_axis("issue_type").reset_index(name="count")
    by_priority = filtered["priority"].value_counts().rename_axis("priority").reset_index(name="count")
    return by_type, by_priority


def summary_counts(issues_df, comments_df, roster, start_date, end_date, selected_groups, selected_contributors):
    def in_selection(series):
        in_group = series.apply(lambda u: group_for(u, roster)).isin(selected_groups)
        in_contributors = series.isin(selected_contributors)
        return in_group & in_contributors

    reported = issues_df[
        issues_df["created_date"].between(start_date, end_date) & in_selection(issues_df["reporter_username"])
    ]
    resolved = issues_df[
        issues_df["resolved_date"].notna()
        & issues_df["resolved_date"].between(start_date, end_date)
        & in_selection(issues_df["resolved_by_username"])
    ]
    commented = comments_df[
        comments_df["created_date"].between(start_date, end_date) & in_selection(comments_df["author_username"])
    ]

    total_issues_reported = len(set(reported["key"]))
    total_issues_resolved = len(set(resolved["key"]))
    total_issues = len(set(reported["key"]) | set(resolved["key"]) | set(commented["issue_key"]))
    contributors = set(reported["reporter_username"]) | set(resolved["resolved_by_username"]) | set(commented["author_username"])
    contributors.discard(None)

    return {
        "total_issues": total_issues,
        "total_issues_reported": total_issues_reported,
        "total_issues_resolved": total_issues_resolved,
        "total_contributors": len(contributors),
        "total_comments": len(commented),
    }
