import time

import requests

SEARCH_FIELDS = "issuetype,priority,status,created,resolutiondate,resolution,reporter,assignee,comment"


def fetch_all_issues(base_url="https://issues.apache.org/jira", project="OFBIZ", page_size=100, session=None, updated_since=None):
    session = session or requests.Session()
    start_at = 0
    while True:
        data = _search(session, base_url, project, start_at, page_size, updated_since=updated_since)
        issues = data.get("issues", [])
        if not issues:
            return
        for issue in issues:
            yield issue
        start_at += len(issues)
        if start_at >= data.get("total", 0):
            return


def _search(session, base_url, project, start_at, page_size, updated_since=None, max_retries=3):
    url = f"{base_url}/rest/api/2/search"
    jql = f"project = {project}"
    if updated_since:
        jql += f' AND updated >= "{updated_since}"'
    jql += " ORDER BY key ASC"
    params = {
        "jql": jql,
        "expand": "changelog",
        "fields": SEARCH_FIELDS,
        "startAt": start_at,
        "maxResults": page_size,
    }
    last_error = None
    for attempt in range(max_retries):
        try:
            response = session.get(url, params=params, timeout=30)
            if response.status_code >= 500:
                raise requests.HTTPError(f"Server error: {response.status_code}")
            response.raise_for_status()
            return response.json()
        except requests.RequestException as exc:
            last_error = exc
            time.sleep(2 ** attempt)
    raise RuntimeError(f"Failed to fetch issues after {max_retries} attempts") from last_error
