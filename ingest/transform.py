from ingest.changelog import extract_resolved_by


def issue_to_row(raw_issue):
    fields = raw_issue["fields"]
    return {
        "key": raw_issue["key"],
        "issue_type": _named(fields.get("issuetype")),
        "priority": _named(fields.get("priority")),
        "status": _named(fields.get("status")),
        "created_date": fields.get("created"),
        "resolved_date": fields.get("resolutiondate"),
        "resolution": _named(fields.get("resolution")),
        "reporter_username": _username(fields.get("reporter")),
        "assignee_username": _username(fields.get("assignee")),
        "resolved_by_username": extract_resolved_by(raw_issue.get("changelog")),
    }


def comments_for_issue(raw_issue):
    comment_block = raw_issue["fields"].get("comment") or {}
    return [
        {
            "id": int(comment["id"]),
            "issue_key": raw_issue["key"],
            "author_username": _username(comment.get("author")),
            "created_date": comment.get("created"),
        }
        for comment in comment_block.get("comments", [])
    ]


def _named(field):
    return field.get("name") if field else None


def _username(user):
    if not user:
        return None
    return user.get("name") or user.get("key") or user.get("accountId")
