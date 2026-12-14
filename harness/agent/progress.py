from collections.abc import Mapping

from harness.runtime.types import StepContext


def repeated_cycle(ctx: StepContext) -> int:
    memory = ctx.get("memory") or {}
    events = ctx.get("page_events") or memory.get("page_events") or {}
    if any(events.get(k) for k in ("room_changed", "form_rebuilt", "alert_appeared")):
        return 0
    history = memory.get("tried_actions_log") or []
    if not isinstance(history, list):
        return 0
    recent = [tuple(row.get(key) for key in ("room", "action_type", "fingerprint"))
              if isinstance(row, Mapping) else (None, None, None) for row in history[-12:]]
    for size in range(1, 5):
        window = recent[-3 * size:]
        if len(window) != size * 3 or window != window[:size] * 3:
            continue
        if not isinstance(window[0][0], str) or any(room != window[0][0] for room, _, _ in window):
            continue
        if all(kind == "click_ref" and isinstance(fp, str) and fp and "bánh số" not in fp.casefold() for _, kind, fp in window):
            return size
    return 0
