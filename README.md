# OFBiz Pulse — Jira Activity (MVP)

Local-only dashboard tracking Apache OFBiz Jira activity, filterable by contributor group.
The tool is generic and open-source — group names and members are entirely up to you.

## Setup

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt

## Set up your roster

    cp groups.example.yaml groups.yaml

Edit `groups.yaml` to map Jira usernames/emails to group names (see the file for the format).
`groups.yaml` is gitignored — your real roster never gets committed.

## Fetch Jira data

    python -m ingest.fetch_jira

This pulls all issues from the OFBIZ Jira project and writes them to `data/dashboard.db`. Safe to re-run any time (full re-pull, upserts by issue key).

## Run the dashboard

    streamlit run dashboard/app.py
