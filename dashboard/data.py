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


def contributor_activity(issues_df, comments_df, roster, start_date, end_date, selected_groups):
    reported = issues_df[
        issues_df["created_date"].between(start_date, end_date)
    ].groupby("reporter_username").size().rename("issues_reported")

    resolved = issues_df[
        issues_df["resolved_date"].notna() & issues_df["resolved_date"].between(start_date, end_date)
    ].groupby("resolved_by_username").size().rename("issues_resolved")

    commented = comments_df[
        comments_df["created_date"].between(start_date, end_date)
    ].groupby("author_username").size().rename("comments_made")

    combined = pd.concat([reported, resolved, commented], axis=1).fillna(0).astype(int)
    combined.index.name = "username"
    combined = combined.reset_index()
    combined["group"] = combined["username"].apply(lambda u: group_for(u, roster))
    combined = combined[combined["group"].isin(selected_groups)]
    combined["total_activity"] = combined["issues_reported"] + combined["issues_resolved"] + combined["comments_made"]
    return combined.sort_values("total_activity", ascending=False).reset_index(drop=True)


def issue_mix(issues_df, roster, start_date, end_date, selected_groups):
    filtered = issues_df[issues_df["created_date"].between(start_date, end_date)].copy()
    filtered["group"] = filtered["reporter_username"].apply(lambda u: group_for(u, roster))
    filtered = filtered[filtered["group"].isin(selected_groups)]

    by_type = filtered["issue_type"].value_counts().rename_axis("issue_type").reset_index(name="count")
    by_priority = filtered["priority"].value_counts().rename_axis("priority").reset_index(name="count")
    return by_type, by_priority


def summary_counts(issues_df, comments_df, roster, start_date, end_date, selected_groups):
    def in_group(series):
        return series.apply(lambda u: group_for(u, roster)).isin(selected_groups)

    reported = issues_df[
        issues_df["created_date"].between(start_date, end_date) & in_group(issues_df["reporter_username"])
    ]
    resolved = issues_df[
        issues_df["resolved_date"].notna()
        & issues_df["resolved_date"].between(start_date, end_date)
        & in_group(issues_df["resolved_by_username"])
    ]
    commented = comments_df[
        comments_df["created_date"].between(start_date, end_date) & in_group(comments_df["author_username"])
    ]

    total_issues = len(set(reported["key"]) | set(resolved["key"]) | set(commented["issue_key"]))
    contributors = set(reported["reporter_username"]) | set(resolved["resolved_by_username"]) | set(commented["author_username"])
    contributors.discard(None)

    return {
        "total_issues": total_issues,
        "total_contributors": len(contributors),
        "total_comments": len(commented),
    }
