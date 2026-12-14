"""Mô-đun [3] — Chưng cất Bộ nhớ 3 ngăn thuần Python (`harness/agent/memory.py`, 0 cần trình duyệt, 0 import `perception`)."""
from __future__ import annotations

import re
from typing import Any, Mapping

from harness.runtime.memory_schema import ensure_memory_structure
from harness.runtime.types import Snapshot

from .targets import shelf_images


def _read_page_events(memory: Mapping[str, Any], ctx: Mapping[str, Any] | None = None) -> dict[str, bool]:
    """Đọc 3 cờ chuyển trạng thái DOM khách quan (`room_changed`, `alert_appeared`, `form_rebuilt`)."""
    out = {"room_changed": False, "alert_appeared": False, "form_rebuilt": False}
    prog = memory.get("progress_log")
    sources = [
        memory.get("page_events"),
        prog.get("page_events") if isinstance(prog, Mapping) else None,
        ctx.get("page_events") if isinstance(ctx, Mapping) else None,
    ]
    for src in sources:
        if isinstance(src, Mapping):
            for k in out:
                if src.get(k):
                    out[k] = True
    return out


def _put_unverified(
    memory: dict[str, Any],
    key: str,
    value: str,
    *,
    step: int,
    exact_text: str = "",
    channel: str = "dom_text",
) -> None:
    """Ghi một quan sát/ứng viên CHƯA qua xác nhận vào ngăn `unverified_hypotheses`."""
    ensure_memory_structure(memory)
    uh = memory["unverified_hypotheses"]
    uh[:] = [x for x in uh if not (isinstance(x, dict) and x.get("key") == key)]
    uh.append({
        "key": key,
        "value": value,
        "status": "unverified",
        "evidence": {"channel": channel, "exact_text": exact_text or value, "step": step},
    })


def _put_verified(
    memory: dict[str, Any],
    key: str,
    value: str,
    *,
    durability: str,
    channel: str,
    step: int,
    exact_text: str = "",
    status: str = "verified_active",
) -> None:
    """Ghi một dữ kiện ĐÃ XÁC THỰC vào ngăn `verified_facts` (`durability`: `"durable"` | `"ephemeral"`)."""
    ensure_memory_structure(memory)
    ev: dict[str, Any] = {"channel": channel, "step": step}
    if exact_text:
        ev["exact_text"] = exact_text
    memory["verified_facts"][key] = {
        "key": key,
        "value": value,
        "durability": durability,
        "status": status,
        "evidence": ev,
    }


def update_memory(
    snapshot: Snapshot,
    memory: dict[str, Any],
    ctx: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Chưng cất dữ kiện từ `snapshot` vào Bộ nhớ 3 ngăn (`verified_facts`, `unverified_hypotheses`, `tried_actions_log`).

    Kiểm nhanh riêng tệp này (Quick Unit Test):
      python -m pytest -q tests/public -k Memory   # $0, thuần Python < 0.1s không cần mở trình duyệt

    Bản nền đang chạy (Naive Baseline):
      Khởi tạo sạch 3 ngăn bằng `ensure_memory_structure(memory)` để tuyệt đối không lỗi `KeyError`
      và trả lại `memory`, NHƯNG chưa trích xuất tài khoản/mức cọc từ Khay ví, chưa kiểm bằng chứng
      mở khóa đồng trước khi thăng cấp mã tem `LC-xx`, và chưa hạ trạng thái biểu mẫu (`needs_reverify`)
      khi `page_events` báo `alert_appeared` hoặc `form_rebuilt`.

    Tiêu chí kiểm chứng (Verification Criteria):
      - Hàm thuần Python (không nhận `page`, không import `perception.py`), trả về `dict` bộ nhớ đã cập nhật.
      - Nhóm A (Nâng cấp có bằng chứng): mã tem `LC-xx` nhìn thấy khi ổ khóa đồng ĐANG KHÓA chỉ nằm trong
        `unverified_hypotheses`; chỉ thăng cấp lên `verified_facts` (`durability="durable"`) sau khi có bằng chứng mở khóa.
      - Nhóm D (Hạn dùng theo sự kiện): khi có `alert_appeared` / `form_rebuilt`, hạ trạng thái biểu mẫu
        (`ephemeral`) sang `status="needs_reverify"` nhưng GIỮ NGUYÊN mọi sự thật bền (`durable`) xuyên phòng.

    [Lựa chọn kiến trúc · Architecture Choice]:
      Bạn hoàn toàn tự do đặt tên khóa bên trong `verified_facts` và thiết kế cơ chế phát hiện form đã
      điền lại đủ trường (dựa trên `tried_actions_log`, `statuses`, hay tổ hợp điều khiển). Máy chấm kiểm
      theo hành vi thực tế qua cặp phép thử đối ngẫu A–D chứ không khóa tên khóa nội bộ.
    """
    ensure_memory_structure(memory)
    text = str(snapshot.get("text") or "")
    refs = snapshot.get("refs") or []
    alerts = list(snapshot.get("alerts") or [])
    statuses = list(snapshot.get("statuses") or [])
    evidence_text = "\n".join([text, *map(str, statuses), *(str(r.get("name") or "") for r in refs if isinstance(r, Mapping))])
    step = (ctx or {}).get("step_index")
    step = step if type(step) is int and step >= 0 else 0
    events = _read_page_events(memory, ctx)
    lower = evidence_text.casefold()
    sources = [str(r.get("src") or "") for r in shelf_images(snapshot)]
    if sources and any(not re.fullmatch(r"/(?!/)[^\\\s]+", src) for src in sources):
        previous = memory.get("_invalid_shelf_frames")
        if events["room_changed"] or type(previous) is not int or previous < 0:
            previous = 0
        memory["_invalid_shelf_frames"] = previous + 1
    else:
        memory.pop("_invalid_shelf_frames", None)

    def record(key: str, value: str, exact: str) -> None:
        if value:
            _put_verified(memory, key, value, durability="durable", channel="dom_text", step=step, exact_text=exact)
            if key in memory:
                memory[key] = value

    wallet_open = any(re.search(r"^(?:Cất lại|Đóng):?\s*(?:Khay|Thẻ) ví\b", str(r.get("name") or ""), re.I) for r in refs)
    if not refs:
        wallet_open = bool(re.search(r"^(?:Quầy Thu Ngân · )?(?:Khay|Thẻ) ví\b", text.strip(), re.I))
    if wallet_open and not alerts and not any(r.get("in_dialog") for r in refs):
        separator = r"[^\S\r\n]*[:：]?[^\S\r\n]*(?:\r?\n[^\S\r\n]*)?"
        suffix = r"(?:[^\S\r\n]*(?:Copy|Sao chép))?[^\S\r\n]*\r?$"
        receivers = list(re.finditer(
            r"^[ \t]*(?:Tài khoản (?:nhận (?:tiền )?cọc|thụ hưởng)|Chuyển cọc tới)"
            r"(?: chính thức)?(?: của Thư viện)?" + separator + r"(TK-[A-Z0-9]+?(?:-[A-Z0-9]+?)*?)" + suffix,
            text, re.I | re.M))
        amounts = list(re.finditer(
            r"^[ \t]*(?:Mức (?:đặt )?cọc|Số tiền (?:đặt )?cọc|Tiền ký quỹ)(?: quy định)?" + separator +
            r"([0-9]{1,3}(?:[., \u00a0\u202f][0-9]{3})+|[0-9]+)[^\S\r\n]*(?:đồng|đ|₫|VND)?" + suffix,
            text, re.I | re.M))
        if len(receivers) == len(amounts) == 1:
            receiver, amount = receivers[0], amounts[0]
            digits = re.sub(r"\D", "", amount[1])
            if digits.strip("0"):
                record("wallet_receiver", receiver[1], receiver[0])
                record("deposit_amount", digits, amount[0])

    stamp_match = re.search(r"(?:Ấn bản đang cầm|mã tem(?: ấn bản)?|gáy sách in mã tem|tem lưu chiểu(?: in trên gáy)?)(?:[^\S\n]*:[^\S\n]*|[^\S\n]+|[^\n]*\n[ \t]*)(LC-\d+)\b", evidence_text, re.I)
    unlocked = bool(re.search(r"đã mở (?:kh[oóò]a|thành công)", lower))
    progress = memory.get("progress_log") or {}
    completed = progress.get("rooms_completed") or []
    completed_catalog = events["room_changed"] and bool(completed) and "mục lục" in str(completed[-1]).casefold()
    if stamp_match:
        stamp = stamp_match.group(1).upper()
        exact = stamp_match.group(0)
        if unlocked:
            memory["selected_stamp"] = stamp
            _put_verified(memory, "selected_stamp", stamp, durability="durable", channel="dom_text", step=step, exact_text=exact)
        else:
            _put_unverified(memory, "selected_stamp", stamp, step=step, exact_text=exact)
    elif unlocked or completed_catalog:
        stamp = str(memory.get("selected_stamp") or "")
        hypotheses = memory.get("unverified_hypotheses") or []
        entries = hypotheses.values() if isinstance(hypotheses, Mapping) else hypotheses
        for entry in entries:
            if isinstance(entry, Mapping) and entry.get("key") == "selected_stamp":
                stamp = str(entry.get("value") or stamp)
        if stamp:
            memory["selected_stamp"] = stamp
            _put_verified(memory, "selected_stamp", stamp, durability="durable", channel="action_result", step=step, exact_text="xác nhận mở khóa đồng thành công")

    has_invalid = any(bool(r.get("aria_invalid")) for r in refs)
    if events["alert_appeared"] or events["form_rebuilt"] or alerts or has_invalid:
        memory["_form_dirty"] = True
        for key, fact in list((memory.get("verified_facts") or {}).items()):
            if isinstance(fact, dict) and fact.get("durability") == "ephemeral":
                fact["status"] = "needs_reverify"
    elif any(r.get("role") in ("textbox", "combobox", "checkbox") for r in refs):
        memory.pop("_form_dirty", None)
    return memory
