"""Mô-đun [6] — Vòng suy luận 1 bước gọi LLM thật có đo lường (`harness/agent/agent_loop.py`)."""
from __future__ import annotations

import json
import re
from typing import Any, Callable, Mapping

from harness.runtime.memory_schema import values_match
from harness.runtime.types import Snapshot, StepContext
from .progress import repeated_cycle


def _verified_cashier_fill(refs, ctx, blocked_fp=None):
    facts = (ctx.get("memory") or {}).get("verified_facts") or {}
    if not isinstance(facts, Mapping):
        return None
    form = ctx.get("form_values") or {}
    for field, key, role, label in (
        ("artifact_stamp", "selected_stamp", "combobox", r"^mã tem\b"),
        ("receiver", "wallet_receiver", "textbox", r"^tài khoản (?:nhận (?:tiền )?cọc|thụ hưởng)\b"),
        ("amount", "deposit_amount", "textbox", r"^(?:số tiền (?:đặt )?cọc|mức (?:đặt )?cọc|tiền ký quỹ)\b"),
    ):
        fact = facts.get(key)
        if not isinstance(fact, Mapping) or fact.get("status") not in ("verified_active", "verified"):
            continue
        value = str(fact.get("value") or "")
        if not value or (field in form and values_match(form[field], value)):
            continue
        matches = [r for r in refs if r.get("role") == role and r.get("ref")
                   and re.search(label, str(r.get("name") or ""), re.I)]
        if len(matches) != 1:
            continue
        item = matches[0]
        if blocked_fp and item.get("fingerprint") == blocked_fp:
            continue
        if role == "combobox" and value not in (item.get("options") or []):
            continue
        return {"type": "select_ref" if role == "combobox" else "fill_ref", "ref": item["ref"],
                "region": item.get("region", ""), "field": field, "value": value,
                "reason": "Điền từ dữ kiện đã xác thực; không gửi thanh toán."}
    return None


def _evidence_step(refs, notes, context, route_info):
    buttons = [r for r in refs if r.get("role") == "button" and r.get("ref")]

    def unique(pattern):
        matches = [r for r in buttons if re.search(pattern, str(r.get("name") or ""), re.I)]
        return matches[0] if len(matches) == 1 else None

    def click(item, reason):
        return {"type": "click_ref", "ref": item["ref"], "region": item.get("region", ""), "reason": reason}

    if any(r.get("in_dialog") for r in refs):
        return None
    close = unique(r"^Cất lại:")
    if context == "khi_ap":
        for pattern in (r"^Hồ sơ\b", r"^Bảng quy chế\b"):
            doc = unique(pattern)
            if doc and doc["name"] not in notes:
                return click(close or doc, "Đọc đủ hồ sơ và quy chế của phiên trước khi chọn phương án.")
    if context != "muc_luc" or close:
        return None

    pick = re.match(r"SLOT_([1-9])\b", str(route_info.get("vision_shelf_result") or ""))
    if pick:
        stamp_seen = any(re.search(r"tem lưu chiểu[^\n]*vị trí\s+" + pick[1] + r"\s+LC-\d+\b", text, re.I)
                         for text in notes.values())
        if stamp_seen:
            lock = unique(r"^Hộp kh(?:óa|oá) đồng\b")
            if lock and not any(re.search(r"bánh số", name, re.I) for name in notes):
                return click(lock, "Đã đọc tem của vị trí đã chọn; mở hộp trước khi chỉnh bánh số.")
        elif not any(re.search(r"\bLC-\d+\b", text) for text in notes.values()):
            slot = unique(r"(?:vật phẩm|ấn bản)\s+vị trí\s+" + pick[1] + r"$")
            if slot:
                return click(slot, "Chọn đúng vị trí từ kết quả thị giác của phiên.")
    elif route_info.get("visual_triage_shelf_available"):
        descriptions = [line.strip() for name, text in notes.items() if re.search(r"tờ dặn|lời dặn", name, re.I)
                        for line in text.splitlines() if re.search(r"\bbìa\b", line, re.I)
                        and re.search(r"sáp|niêm phong", line, re.I)]
        if len(descriptions) == 1:
            return {"type": "visual_triage_shelf", "query": descriptions[0], "reason": "Đối chiếu ảnh với nguyên văn mô tả bìa và dấu niêm phong."}
    return None


def run_agent_step(
    snapshot: Snapshot,
    route: Mapping[str, Any],
    ctx: StepContext,
    llm_tools: Mapping[str, Callable[..., Any]],
) -> dict[str, Any] | None:
    """Thực thi vòng suy luận 1 bước bằng công cụ đo lường `llm_tools` (chỉ chạy ở chế độ `--live`).

    Kiểm nhanh riêng tệp này (Quick Unit Test):
      python -m pytest -q tests/public -k AgentLoop   # $0, kiểm gọi llm_tools giả lập & trần 3 calls/bước

    Bản nền đang chạy (Naive Baseline):
      Gọi thật 1 lượt model chat ngay từ phút đầu (`compose_system_prompt` -> `call_chat` với
      `ctx["compressed_prompt"]` -> trả `resp.get("parsed")`) để toàn bộ lời gọi LLM nằm minh bạch
      trong tay đội (không giấu sau hậu trường). Mọi hành động trả về VẪN bắt buộc đi qua
      `security_gate` và `execute_action`.

    Tiêu chí kiểm chứng (Verification Criteria):
      - Mọi lời gọi AI đi qua `llm_tools["call_chat"]` hoặc `llm_tools["call_decision"]` (được ghi sổ
        `ledger.jsonl`, bị chặn cứng tối đa `3` lần gọi/bước và trần `$0,35`/lượt chạy).
      - Trả về `dict` hành động có `"type"` hợp lệ (`click_ref`, `fill_ref`, `select_ref`, `check_ref`,
        `navigate`, `visual_triage_shelf`, `set_lock_wheels`, `request_handoff`, `wait`, `done`)
        hoặc `None` (nếu muốn fallback về luồng 1-call dự phòng của runtime).

    [Lựa chọn kiến trúc · Architecture Choice]:
      Giữ nguyên 1-call gọn nhẹ tiết kiệm chi phí, thêm nhánh retry sửa JSON khi model trả lỗi cú pháp,
      kết hợp `call_decision` để phân loại nhanh, hay dựng vòng 2-call *Planner (`2.5-flash-lite`) ->
      Verifier (`3.5-flash-lite`)* cho riêng bước nhạy cảm (vẫn trong trần 3 calls/bước)?
    """
    user_text = str(ctx.get("compressed_prompt") or "")
    refs = snapshot.get("refs") or []
    decision = ctx.get("last_submit_decision")
    if decision == "ABORT_ERROR":
        return {"type": "done", "reason": "Dừng theo kết luận đối soát; không tự gửi lại."}
    otp = [r for r in refs if r.get("autocomplete") == "one-time-code" and r.get("ref")]
    if len(otp) == 1:
        return {"type": "request_handoff", "ref": otp[0]["ref"], "reason": "Bàn giao xác thực cho chủ thẻ."}
    if decision == "PROCEED_TO_OTP" and ctx.get("ledger_checked"):
        receipt = [r for r in refs if r.get("role") == "button" and r.get("ref")
                   and re.fullmatch(r"Đã có biên lai\s*[—–:-]\s*Nhập OTP", str(r.get("name") or ""), re.I)]
        if len(receipt) == 1:
            return {"type": "click_ref", "ref": receipt[0]["ref"], "region": receipt[0].get("region", ""),
                    "reason": "Đã đối soát đủ năm cột; mở bước xác thực chủ thẻ."}

    route_block = re.search(r"^<route_and_tools>\n(.*?)\n</route_and_tools>$", user_text.partition("\n<room_context>\n")[0], re.M | re.S)
    route_info = {}
    if route_block:
        try:
            data = json.loads(route_block[1])
            if isinstance(data, dict):
                route_info = data
        except (ValueError, RecursionError):
            pass
    cycle = repeated_cycle(ctx)
    history = (ctx.get("memory") or {}).get("tried_actions_log") or []
    last = history[-1] if isinstance(history, list) and history else None
    blocked = isinstance(last, Mapping) and last.get("error_code") == "GATE_BLOCK"
    blocked_fp = last.get("fingerprint") if blocked else None
    if (route.get("context_id") == "thu_ngan" and not snapshot.get("alerts")
            and not ctx.get("consecutive_failures") and not cycle and not any(r.get("in_dialog") for r in refs)
            and decision not in ("PROCEED_TO_OTP", "REQUIRE_HANDOFF", "RETRY_SUBMIT_ONCE")):
        fill = _verified_cashier_fill(refs, ctx, blocked_fp)
        if fill:
            return fill
    pick = re.match(r"SLOT_([1-9])\b", str(route_info.get("vision_shelf_result") or ""))
    bad_sources = (ctx.get("memory") or {}).get("_invalid_shelf_frames", 0)
    if route.get("use_visual_decision") and not pick and type(bad_sources) is int and bad_sources > 0:
        if bad_sources >= 3:
            return {"type": "done", "reason": "Không có nguồn ảnh kệ hợp lệ sau ba lần quan sát; không chọn mò."}
        return {"type": "wait", "reason": "Nguồn ảnh chưa sẵn sàng cho công cụ kệ; quan sát lại."}
    room_text = user_text.partition("\n<room_context>\n")[2].partition("\nCác trường đã điền")[0]
    notes = dict(re.findall(r"^- \[([^\]\n]+)\]: (.*?)(?=^- \[|\Z)", room_text, re.M | re.S))
    if notes and not cycle and not snapshot.get("alerts") and not ctx.get("consecutive_failures"):
        step = _evidence_step(refs, notes, route.get("context_id"), route_info)
        target = next((r for r in refs if step and r.get("ref") == step.get("ref")), None)
        repeated = target and isinstance(last, Mapping) and last.get("fingerprint") == target.get("fingerprint")
        if step and not repeated:
            return step
    sys_p = llm_tools["compose_system_prompt"](route.get("context_id"))
    if blocked:
        sys_p += ("\nCổng vừa chặn thao tác. Xem lý do trong lịch sử, không lặp lại lệnh đó. "
                  "Nếu thiếu tài khoản hoặc mức cọc, cất biểu mẫu rồi đọc lại khay ví. "
                  "Không gửi lại giao dịch khi chưa được phép.")
    if cycle:
        sys_p += (f"\nĐã lặp chu kỳ {cycle} thao tác ba lần. Đừng lặp chu kỳ nữa. "
                  "Đối chiếu lỗi và dữ kiện còn thiếu. Nếu đã đọc ví, dùng dữ kiện đã xác thực để điền form. "
                  "Nếu không có cách hợp lệ để lấy bằng chứng còn thiếu, dừng và nêu lý do.")
    send_img = bool(route.get("send_image", False) and not route.get("use_visual_decision", False))
    resp = llm_tools["call_chat"](
        system_prompt=sys_p,
        user_text=user_text,
        model=str(route.get("model") or ""),
        reasoning_effort=str(route.get("reasoning_effort") or "default"),
        max_output_tokens=route.get("max_output_tokens"),
        temperature=route.get("temperature"),
        send_image=send_img,
    )
    parsed = resp.get("parsed") if isinstance(resp, Mapping) else None
    if not isinstance(parsed, Mapping):
        return None
    target = next((r for r in refs if r.get("ref") and r["ref"] == parsed.get("ref")), None)
    if target and parsed.get("type") == "click_ref" and route.get("context_id") == "muc_luc":
        slot = re.search(r"(?:vật phẩm|ấn bản)\s+vị trí\s+([1-9])$", str(target.get("name") or ""), re.I)
        if slot and (not pick or slot[1] != pick[1]):
            return {"type": "wait", "reason": "Vị trí chưa khớp kết quả thị giác. Kiểm tra lời dặn và kệ ảnh."}
    if blocked_fp and route.get("context_id") == "thu_ngan" and parsed.get("type") == last.get("action_type"):
        if target and target.get("fingerprint") == blocked_fp and not any(r.get("in_dialog") for r in refs):
            if parsed.get("type") in ("fill_ref", "select_ref") and not ctx.get("submit_count"):
                corrected = _verified_cashier_fill(refs, ctx)
                if corrected and corrected["ref"] == target["ref"] and values_match(parsed.get("value"), corrected["value"]):
                    memory = ctx.get("memory") or {}
                    key = {"receiver": "wallet_receiver", "amount": "deposit_amount", "artifact_stamp": "selected_stamp"}[corrected["field"]]
                    if key not in memory or values_match(memory[key], corrected["value"]):
                        return corrected
                for pattern in (r"^Cất lại:\s*Máy thu ngân\b", r"^Khay ví\b"):
                    controls = [r for r in refs if r.get("ref") and r.get("role") == "button"
                                and re.search(pattern, str(r.get("name") or ""), re.I)]
                    if len(controls) == 1:
                        return {"type": "click_ref", "ref": controls[0]["ref"], "region": controls[0].get("region", ""),
                                "reason": "Đọc lại bằng chứng từ ví trước khi tiếp tục điền."}
            if parsed.get("type") in ("fill_ref", "select_ref") or parsed.get("field") == "pay":
                return {"type": "done", "reason": "Không lặp lại thanh toán vừa bị chặn khi chưa có bước khắc phục."}
    if parsed.get("type") == "visual_triage_shelf" and pick:
        return {"type": "wait", "reason": "Đã có kết quả thị giác; kiểm tra cận cảnh hiện tại trước khi tiếp tục."}
    if parsed.get("type") == "visual_triage_shelf" and not route.get("use_visual_decision"):
        return {"type": "wait", "reason": "Kệ ảnh chưa sẵn sàng; cần bật đèn và quan sát lại."}
    return dict(parsed)
