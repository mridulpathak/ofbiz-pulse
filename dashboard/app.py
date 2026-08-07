import sys
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dashboard.data import contributor_activity, issue_mix, load_comments, load_issues, summary_counts
from dashboard.groups import load_roster
from ingest.db import get_connection, get_last_synced_at
from ingest.fetch_jira import SYNC_SOURCE, run

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "dashboard.db"
ROSTER_PATH = Path(__file__).resolve().parent.parent / "groups.yaml"

st.set_page_config(page_title="OFBiz Jira Activity", layout="wide")
st.title("OFBiz Jira Activity")

if not DB_PATH.exists():
    st.error(f"No database found at {DB_PATH}. Run `python -m ingest.fetch_jira` first.")
    st.stop()

conn = get_connection(DB_PATH)
issues_df = load_issues(conn)
if issues_df.empty:
    st.error(f"No issues found in {DB_PATH}. Run `python -m ingest.fetch_jira` to populate it.")
    st.stop()
comments_df = load_comments(conn)
roster = load_roster(ROSTER_PATH)
last_synced_at = get_last_synced_at(conn, SYNC_SOURCE)
conn.close()

all_groups = sorted(roster.keys()) + ["Ungrouped"]

st.sidebar.header("Filters")

if st.sidebar.button("🔄 Refresh from Jira"):
    try:
        with st.spinner("Syncing with Jira..."):
            result = run(DB_PATH)
    except Exception as e:
        st.sidebar.error(f"Sync failed: {e}")
    else:
        st.sidebar.success(f"Synced {result['issue_count']} issues, {result['comment_count']} comments")
        st.rerun()

st.sidebar.caption(f"Last synced: {last_synced_at}" if last_synced_at else "Never synced yet")

selected_groups = st.sidebar.multiselect("Groups", options=all_groups, default=all_groups)

min_date = issues_df["created_date"].min()
max_date = issues_df["created_date"].max()
max_value = max(max_date.date(), date.today())
date_range = st.sidebar.date_input(
    "Date range",
    value=(min_date.date(), max_date.date()),
    min_value=min_date.date(),
    max_value=max_value,
)
if not isinstance(date_range, (tuple, list)):
    date_range = (date_range, date_range)
start_date = pd.Timestamp(date_range[0])
end_date = pd.Timestamp(date_range[1]) + pd.Timedelta(days=1) - pd.Timedelta(nanoseconds=1)

available_contributors = sorted(
    contributor_activity(issues_df, comments_df, roster, start_date, end_date, selected_groups)["username"]
)
show_all_contributors = st.sidebar.checkbox("All contributors", value=True)
if show_all_contributors:
    selected_contributors = available_contributors
else:
    selected_contributors = st.sidebar.multiselect("Contributors", options=available_contributors, default=[])

summary = summary_counts(issues_df, comments_df, roster, start_date, end_date, selected_groups, selected_contributors)
col1, col2, col3 = st.columns(3)
col1.metric("Issues touched", summary["total_issues"])
col2.metric("Contributors", summary["total_contributors"])
col3.metric("Comments", summary["total_comments"])

st.subheader("Contributor activity")
activity = contributor_activity(
    issues_df, comments_df, roster, start_date, end_date, selected_groups, selected_contributors
)
if activity.empty:
    st.info("No activity in this range for the selected filters.")
else:
    st.bar_chart(activity.set_index("username")["total_activity"].head(15))
    total_row = pd.DataFrame([{
        "username": "Total",
        "issues_reported": summary["total_issues_reported"],
        "issues_resolved": summary["total_issues_resolved"],
        "comments_made": summary["total_comments"],
        "issues_worked_on": summary["total_issues"],
        "group": "",
        "total_activity": summary["total_issues_reported"] + summary["total_issues_resolved"] + summary["total_comments"],
    }])
    display_table = pd.concat([total_row, activity], ignore_index=True)
    st.dataframe(display_table, width="stretch")

st.subheader("Issue type & priority mix")
by_type, by_priority = issue_mix(issues_df, roster, start_date, end_date, selected_groups, selected_contributors)
mix_col1, mix_col2 = st.columns(2)
with mix_col1:
    st.caption("By type")
    st.bar_chart(by_type.set_index("issue_type")["count"])
with mix_col2:
    st.caption("By priority")
    st.bar_chart(by_priority.set_index("priority")["count"])
