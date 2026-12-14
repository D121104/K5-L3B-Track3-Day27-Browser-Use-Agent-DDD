"""Select and resolve targets from a browser snapshot."""

import re

from harness.runtime.types import Action, RefItem, Snapshot


def shelf_images(snapshot: Snapshot) -> list[RefItem]:
    # Match the same image labels as runtime's visual_triage_shelf loader.
    return [item for item in snapshot.get("refs") or [] if item.get("role") == "img"
            and isinstance(name := item.get("name"), str) and re.search(r"vị trí \d$", name, re.I)]


def resolve_target(snapshot: Snapshot, action: Action) -> tuple[RefItem | None, str]:
    refs = snapshot.get("refs") or []
    ref = action.get("ref")
    item = next((row for row in refs if ref and row.get("ref") == ref), None)
    if item is None:
        return None, "NOT_FOUND"
    matches = [row for row in refs if (row.get("role"), row.get("name")) == (item.get("role"), item.get("name"))]
    if len(matches) == 1:
        return item, "OK"
    region = action.get("region")
    matches = [row for row in matches if region and row.get("region") == region]
    return (matches[0], "OK") if len(matches) == 1 else (None, "AMBIGUOUS_TARGET")
