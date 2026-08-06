RESOLVED_STATUSES = {"Resolved", "Closed"}


def extract_resolved_by(changelog):
    """Return the username of whoever performed the first transition into a
    Resolved/Closed status, per the issue's changelog. Returns None if the
    issue has never been resolved/closed."""
    histories = (changelog or {}).get("histories", [])
    for history in sorted(histories, key=lambda h: h.get("created", "")):
        for item in history.get("items", []):
            if item.get("field") == "status" and item.get("toString") in RESOLVED_STATUSES:
                author = history.get("author") or {}
                return author.get("name") or author.get("key") or author.get("accountId")
    return None
