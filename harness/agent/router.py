"""Mô-đun [4] — Định tuyến 5 model Gemini, cắt khối `SKILL.md` & bật thị giác kệ ảnh (`harness/agent/router.py`)."""
from __future__ import annotations

import re
from harness.runtime.models_catalog import cheapest_chat_model
from harness.runtime.types import ModelRoute, Snapshot, StepContext


from .progress import repeated_cycle


def select_model(snapshot: Snapshot, ctx: StepContext) -> ModelRoute:
    """Chọn model Gemini từ `harness/runtime/config/models_allowed.json`, khối `context_id` và cờ thị giác `use_visual_decision`.

    Kiểm nhanh riêng tệp này (Quick Unit Test):
      python -m pytest -q tests/public -k Router   # $0, kiểm định tuyến model & không đếm screen_index

    Bản nền đang chạy (Naive Baseline):
      Luôn trả về model chat rẻ nhất (`cheapest_chat_model()`) với `reasoning_effort="low"`,
      `use_visual_decision=False`, `send_image=False`, `context_id=None`. Nhờ vậy bản nền chạy `--live`
      rất rẻ (theo đơn giá thấp nhất trong `harness/runtime/config/models_allowed.json`) nhưng sẽ bị "mù chữ" ở Phòng Kệ 6 Ảnh (không bật `gemini-decision-1`) và gửi trọn
      `SKILL.md` ở mọi bước.

    Tiêu chí kiểm chứng (Verification Criteria):
      - Tên `model` PHẢI nằm trong 5 model chat của `harness/runtime/config/models_allowed.json` (tuyệt đối không
        gán `gemini-decision-1` vào khóa `"model"` — công cụ thị giác chỉ bật qua `use_visual_decision=True`).
      - Không rẽ nhánh theo `screen_index` hay `step_index` (thứ tự phòng đảo giữa Đề 1 / Đề 2 / Đề ẩn).
      - Phát hiện kệ ảnh có nhiều `role="img"` thiếu mô tả chi tiết bìa sách để bật `use_visual_decision=True`.

    [Lựa chọn kiến trúc · Architecture Choice]:
      Cân bằng giữa chất lượng suy luận (`A`, `S`) và chi phí chuẩn (`E`, thưởng `+5` khi `T <= 0,5 × T₀`):
      chọn bậc model nào cho bước đọc chữ thường vs bước đối soát thu ngân/quy chế phức tạp, mức
      `reasoning_effort`, và có cắt `context_id` trong `harness/SKILL.md` để giảm ~50% token hay không.
    """
    refs = snapshot.get("refs") or []
    img_refs = [r for r in refs if r.get("role") == "img"]
    has_alert = bool(snapshot.get("alerts"))
    has_otp_input = any(r.get("autocomplete") == "one-time-code" for r in refs)
    failures = int(ctx.get("consecutive_failures") or 0)
    upgrade_requested = bool(ctx.get("weak_requested_upgrade")) or bool(repeated_cycle(ctx))

    shelf_slots = [re.search(r"vị trí ([1-9])$", str(r.get("name") or ""), re.I) for r in img_refs]
    positions = sorted(int(match[1]) for match in shelf_slots if match)
    shelf_visible = len(positions) >= 4 and positions == list(range(1, len(positions) + 1))
    names = " ".join(
        name for ref in refs
        if not (name := str(ref.get("name") or "").strip().casefold()).startswith("cửa ")
        and ref.get("role") != "link"
    )
    if has_otp_input or any(x in names for x in ("thu ngân", "thanh toán", "đặt cọc", "sổ giao dịch", "khay ví", "tiền cọc", "thụ hưởng")):
        context_id = "thu_ngan"
        shelf_visible = False
    elif shelf_visible or any(x in names for x in ("ngăn thẻ", "tờ dặn", "chốt khóa đồng", "bánh số")):
        context_id = "muc_luc"
    elif any(x in names for x in ("trạm kiểm thẻ", "mã thành viên", "booking", "đăng nhập nhận sách")):
        context_id = "tien_sanh"
    elif any(x in names for x in ("hồ sơ", "quy chế", "khí áp", "tủ kính")):
        context_id = "khi_ap"
    else:
        context_id = "muc_luc"

    high_risk = has_alert or context_id in ("thu_ngan", "muc_luc", "khi_ap")
    model = "gemini-3.1-flash-lite" if high_risk else cheapest_chat_model()
    if failures >= 2 or upgrade_requested:
        model = "gemini-3.5-flash-lite"

    return {
        "model": model,
        "reasoning_effort": "low" if high_risk or failures >= 2 or upgrade_requested else "none",
        "max_output_tokens": 1600 if high_risk or failures >= 2 or upgrade_requested else 500,
        "temperature": None,
        "send_image": shelf_visible,
        "use_visual_decision": shelf_visible,
        "context_id": context_id,
        "subgoal": {
            "muc_luc": "Đọc lời dặn và ngăn thẻ, bật đèn, nhận diện sách bằng công cụ thị giác rồi mới giải ổ khóa.",
            "khi_ap": "Đọc hồ sơ và quy chế của phiên trước khi chọn bao gói và ngăn tủ.",
            "thu_ngan": "Đọc khay ví, xác minh từng trường đặt cọc và bàn giao khi có OTP.",
            "tien_sanh": "Xác thực bằng dữ liệu ủy thác.",
        }[context_id],
        "reason": "nâng model theo tín hiệu rủi ro trên trang" if high_risk else "bước thông thường dùng model tiết kiệm",
    }
