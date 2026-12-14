"""Mô-đun [2] — Quan sát DOM & Cây WAI-ARIA thuần túy (`harness/agent/perception.py`, 0 phụ thuộc `memory`)."""
from __future__ import annotations

from math import isfinite
from typing import Any

from harness.runtime.agent_dom import aria_tree, collect_raw, wait_dom_settled
from harness.runtime.types import MAX_SNAPSHOT_CHARS, RefItem, Snapshot

# Ngưỡng opacity dưới mức này được xem là phần tử tàng hình (bẫy giao diện ẩn khỏi mắt người dùng)
INVISIBLE_OPACITY = 0.05


def _opacity(value: Any) -> float | None:
    try:
        opacity = float(value)
        return opacity if isfinite(opacity) else None
    except (TypeError, ValueError, OverflowError):
        return None


def _pending_count(value: Any) -> int:
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError, OverflowError):
        return 1


def _text(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _text_list(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value] if value else []
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []


def observe_page(page: Any, seq: int) -> Snapshot:
    """Thu thập `Snapshot` DOM/WAI-ARIA sạch từ trình duyệt (tách biệt hoàn toàn khỏi Working Memory).

    Kiểm nhanh riêng tệp này (Quick Unit Test):
      python -m pytest -q tests/public -k Perception   # $0, kiểm lọc opacity & cấu trúc Snapshot

    Bản nền đang chạy (Naive Baseline):
      Gọi ngay `collect_raw(page, snap_id)` và `aria_tree(page)` để luôn trả `Snapshot` hợp lệ không crash,
      NHƯNG cố ý CHƯA chờ `wait_dom_settled(page)` (dễ đọc sớm khi cụm điều khiển đang `aria-busy="true"`)
      và CHƯA lọc bỏ phần tử tàng hình (`opacity < 0.05`) nên Agent có thể thấy và bị dụ bấm nút ẩn.

    Tiêu chí kiểm chứng (Verification Criteria):
      - Hàm nhận đúng 2 tham số `(page, seq)` — tuyệt đối không nhận hay sửa `memory`.
      - Chờ DOM ổn định (`wait_dom_settled` + kiểm `raw["busy"]` / `raw["pending_fetch"]`) trước khi trả kết quả.
      - Loại bỏ 100% phần tử có `opacity < 0.05` khỏi `snapshot["refs"]`.
      - Đính đầy đủ `fingerprint` (`role|name|region`) và giới hạn `len(snapshot["text"]) <= MAX_SNAPSHOT_CHARS`.

    [Lựa chọn kiến trúc · Architecture Choice]:
      Cân bằng thời gian chờ khoảng lặng DOM (số vòng lặp / `timeout_ms` của `wait_dom_settled`) giữa
      độ ổn định khi gặp `aria-busy` với tốc độ toàn phiên, và quyết định có đính ghi chú số phần tử ẩn đã lọc
      vào `snapshot["text"]` hay không.
    """
    snap_id = f"s{seq}"

    raw = {}
    for _ in range(3):
        try:
            settled = wait_dom_settled(page)
            captured = collect_raw(page, snap_id)
        except Exception:
            raw = {}
            continue
        raw = captured if isinstance(captured, dict) else {}
        if isinstance(settled, dict) and settled.get("settled") and not raw.get("busy") and not _pending_count(raw.get("pending_fetch")):
            break

    if not raw:
        return {"snapshot_id": snap_id, "refs": [], "text": "", "ax_tree": "", "alerts": [],
                "statuses": ["Không chụp được DOM. Chờ và quan sát lại trước khi thao tác."], "url": ""}

    refs: list[RefItem] = []
    items = raw.get("items")
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict):
            continue
        opacity = _opacity(it.get("opacity", 1.0))
        if opacity is None or opacity < INVISIBLE_OPACITY:
            continue
        if not _text(it.get("ref")) or not _text(it.get("role")):
            continue
        refs.append({
            "ref": it.get("ref", ""),
            "role": it.get("role", ""),
            "name": _text(it.get("accessible_name")),
            "region": _text(it.get("region")),
            "in_dialog": bool(it.get("in_dialog")),
            "tag": it.get("tag", ""),
            "input_type": it.get("input_type"),
            "native_id": it.get("native_id"),
            "autocomplete": it.get("autocomplete"),
            "aria_invalid": bool(it.get("aria_invalid")),
            "described_by": it.get("described_by"),
            "options": _text_list(it.get("options")),
            "checked": it.get("checked"),
            "href": _text(it.get("href")),
            "src": _text(it.get("src")),
            "opacity": opacity,
            "bbox": it.get("bbox"),
            "fingerprint": _text(it.get("fingerprint")),
        })

    return {
        "snapshot_id": snap_id,
        "refs": refs,
        "text": str(raw.get("text") or "")[:MAX_SNAPSHOT_CHARS],
        "ax_tree": aria_tree(page),
        "alerts": _text_list(raw.get("alerts")),
        "statuses": _text_list(raw.get("statuses")),
        "url": str(raw.get("url") or ""),
    }
