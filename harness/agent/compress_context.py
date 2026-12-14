"""Mô-đun [5] — Nén & tổ chức ngữ cảnh gửi cho LLM ở mỗi bước (`harness/agent/compress_context.py`)."""
from __future__ import annotations

import json
import re
from typing import Any, Mapping

from harness.runtime.types import Snapshot, StepContext


def compress_context(
    snapshot: Snapshot,
    route: Mapping[str, Any],
    ctx: StepContext,
    default_prompt: str,
) -> str:
    """Rút gọn khoảng trắng trong JSON tiến trình và refs, giữ nguyên mọi trường và thứ tự."""
    prefix, room_marker, room = default_prompt.partition("\n<room_context>\n")
    if not room_marker:
        return default_prompt

    def compact_row(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

    def compact_array(items: list[Any]) -> str:
        return "[\n" + ",\n".join(map(compact_row, items)) + "\n]" if items else "[]"

    progress = re.search(r"(?m)^<progress_log>\n(.*?)\n</progress_log>$", prefix, re.DOTALL)
    if progress:
        try:
            value = json.loads(progress[1])
        except (ValueError, RecursionError):
            value = None
        if isinstance(value, dict):
            history = value.get("tried_actions_log")
            if isinstance(history, list) and len(history) >= 3:
                recent = history[-3:]
                if all(isinstance(row, dict) for row in recent):
                    keys = {(str(row.get("room")), str(row.get("action_type")), str(row.get("fingerprint"))) for row in recent}
                    action_type = recent[-1].get("action_type")
                    if len(keys) == 1 and action_type in ("click_ref", "fill_ref", "select_ref", "check_ref"):
                        room += ("\nBa thao tác thực thi gần nhất cùng loại và cùng mục tiêu. "
                                 "Kiểm tra thay đổi trên trang và phản hồi trước khi lặp lại; "
                                 "nếu chưa tiến triển, đọc lại bằng chứng hoặc chọn bước khác có căn cứ.")
            fields = [
                compact_row(key) + ":" + (compact_array(item) if key == "tried_actions_log" and isinstance(item, list) else compact_row(item))
                for key, item in value.items()
            ]
            packed = "{\n" + ",\n".join(fields) + "\n}"
            if len(packed) < len(progress[1]):
                prefix = prefix[:progress.start(1)] + packed + prefix[progress.end(1):]

    before, marker, after = room.rpartition("\ninteractive_refs:\n")
    if marker:
        payload, closing, tail = after.partition("\n</current_snapshot>")
        if closing:
            try:
                refs = json.loads(payload)
            except (ValueError, RecursionError):
                refs = None
            if isinstance(refs, list) and all(isinstance(ref, dict) for ref in refs):
                packed = compact_array(refs)
                if len(packed) < len(payload):
                    room = before + marker + packed + closing + tail

    prompt = prefix + room_marker + room
    return prompt if len(prompt) <= 60_000 else default_prompt
