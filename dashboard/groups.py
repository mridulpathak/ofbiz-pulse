from pathlib import Path

import yaml


def load_roster(path):
    path = Path(path)
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text()) or {}
    return {
        group: {str(member).lower() for member in members}
        for group, members in data.items()
    }


def group_for(identifier, roster):
    if not identifier:
        return "Ungrouped"
    identifier = identifier.lower()
    for group, members in roster.items():
        if identifier in members:
            return group
    return "Ungrouped"
