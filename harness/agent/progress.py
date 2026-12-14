from harness.runtime.types import StepContext


def repeated_cycle(ctx: StepContext) -> int:
    memory = ctx.get("memory") or {}
    events = ctx.get("page_events") or memory.get("page_events") or {}
    if any(events.get(k) for k in ("room_changed", "form_rebuilt", "alert_appeared")):
        return 0
    history = memory.get("tried_actions_log") or []
    recent = [(row.get("room"), row.get("action_type"), row.get("fingerprint")) for row in history[-12:]]
    for size in range(1, 5):
        window = recent[-3 * size:]
        if len(window) != size * 3 or window != window[:size] * 3:
            continue
        if len({row[0] for row in window}) != 1:
            continue
        if all(kind == "click_ref" and fp and "bánh số" not in fp.casefold() for _, kind, fp in window):
            return size
    return 0
