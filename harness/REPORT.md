# Báo cáo thiết kế và số liệu đo — Lab 27

> **0 điểm.** Báo cáo này để đội trình bày và thảo luận trên lớp. Toàn bộ điểm Lab do máy chấm tự động.

> Bản hiện tại đạt 210/210 khi tự chấm hai đề công khai. Năm lượt thử đề ẩn dùng các bản trước, không tính vào điểm chính thức.

**Khi nào cần xong file này?**

- **Chạy thử đề ẩn sớm:** chưa cần. Chỉ cần Chặng 1–5 của `python -m simulation.preflight_check` đều PASS.
- **Trên máy của nhóm, trước bản nộp chính thức:** Chặng 6 kiểm file này. Đạt đủ 6/6 chặng thì lệnh in **`SẴN SÀNG NỘP`**.
- **Trên cổng web**, nếu bấm **«Nộp chính thức»** khi báo cáo chưa xong: không bị chặn chấm, không bị trừ điểm, chỉ hiện cảnh báo nhẹ.

Nhắc lại: 300 điểm Lab, cộng tối đa 15 điểm thưởng chi phí (= 315) ở bản nộp chính thức.

---

- **Tên đội:** DDD
- **Thành viên đã ghi nhận trong `TEAM.md`:** Đào Đức Duy. Hai vị trí còn lại chưa có thông tin.

## 1. Các lựa chọn kiến trúc của đội

> Với mỗi nhóm file, viết 1–3 câu: đội đã chọn cách làm nào, và đánh đổi gì (chi phí, độ ổn định hay an toàn).

### Quan sát và bộ nhớ — `agent/perception.py`, `agent/memory.py`

> Gợi ý: cách chờ DOM ổn định, luật nâng một giả thuyết thành dữ kiện đã xác thực, cách hạ trạng thái form khi trang báo lỗi.

- Chờ DOM ổn định và loại ref có `opacity < 0.05`. Tem nhìn thấy ở cận cảnh là giả thuyết; xác nhận bằng dấu hiệu mở khóa hoặc kết quả hoàn thành Phòng Mục Lục do runtime ghi nhận. Khi form có lỗi hoặc bị dựng lại, giữ dữ kiện bền nhưng hạ trạng thái dữ kiện tạm.
- Chỉ xác thực tài khoản và tiền cọc khi khay ví đang mở và có đúng một giá trị hợp lệ cho mỗi trường. Chấp nhận các nhãn và cách ghi tiền đã kiểm thử; không lưu thêm dữ kiện nếu có giá trị mâu thuẫn hoặc số tiền không dương.

### Chọn model và nén ngữ cảnh — `agent/router.py`, `agent/compress_context.py`

> Gợi ý: cách phối hợp 5 model Gemini với `gemini-decision-1`, và chiến lược nén prompt.

- Định tuyến theo điều khiển của phòng hiện tại, bỏ qua nhãn cửa ghi tên phòng kế tiếp. Dùng `gemini-3.1-flash-lite` cho các phòng cần suy luận, nâng bậc khi có tín hiệu lỗi lặp, và bật `gemini-decision-1` cho kệ ảnh. `context_id` giới hạn khối hướng dẫn được nạp. Hàm nén bỏ khoảng trắng thừa trong JSON và nhắc kiểm tra tiến độ khi ba thao tác gần nhất cùng loại, cùng mục tiêu. Không đổi model hay thêm lượt gọi cho lời nhắc này.
- Khi một chu kỳ từ một đến bốn lượt bấm lặp ba lần trong cùng phòng, router nâng model và nhắc Agent tìm bằng chứng còn thiếu. Các thao tác chỉnh bánh số không tính là vòng lặp.

### Vòng suy luận và quy trình vận hành — `agent/agent_loop.py`, `SKILL.md`

> Gợi ý: giữ 1 lượt gọi mỗi bước hay mở rộng Plan → Verify / thử lại khi JSON lỗi; quy tắc giúp `SKILL.md` tổng quát.

- Giữ một lượt chat qua `llm_tools` cho mỗi bước suy luận. Dùng nguyên văn mô tả trong cận cảnh tờ dặn làm query ảnh; tái sử dụng vị trí đã nhận diện; với đối soát đã xác nhận, mở bước OTP trực tiếp theo ref duy nhất. Ở Buồng Khí Áp, kiểm tra cận cảnh đã đọc trước khi chọn phương án.
- Khi nguồn ảnh không hợp lệ trong ba lần quan sát liên tiếp, Agent dừng. Nếu model đề xuất bấm một vị trí trên kệ khi chưa có kết quả thị giác hoặc vị trí không khớp, Agent chờ quan sát lại.

### An ninh và thực thi — `agent/security_gate.py`, `agent/browser_tools.py`

> Gợi ý: chặn phần tử `opacity < 0.05`, phân giải nút trùng tên, đối soát Sổ 5 cột, dừng lại ở ô OTP.

- Phân giải ref theo vùng, kiểm tra fingerprint trước khi bấm và đối chiếu năm cột Sổ giao dịch khi kết quả thanh toán mơ hồ. Bàn giao khi gặp OTP. Không coi lỗi đọc Sổ là bằng chứng chưa thanh toán.
- Sau `GATE_BLOCK`, Agent bỏ qua ô vừa bị chặn khi tự điền. Nếu model đề xuất lại cùng ô, Agent kiểm tra giá trị với dữ kiện đã xác thực hoặc quay lại đọc ví. Cổng chặn thanh toán khi dữ kiện đã cũ hoặc cần xác minh lại.

## 2. Số liệu đo trên 2 đề công khai

> **Lấy số ở đâu:** bảng tổng hợp lấy từ `simulation.grade_local` chạy live ba lượt cho mỗi đề trên phiên bản sau tối ưu.

- `simulation.watch_agent` chỉ chạy 1 lượt lẻ để quan sát (số bước, thời gian, token, chi phí). Không dùng nó để điền bảng.
- Có thể chạy thử miễn phí trước bằng `--scripted-only-smoke` hoặc `--offline-mock`.
- Bản mặc định chạy **3 lượt model thật**, tính phí theo lượng sử dụng thực tế và hỏi xác nhận trước. Thêm `--yes` để bỏ qua câu hỏi.
- Nếu không lượt nào qua đủ 4/4 phòng, ghi `N/A` ở cột `T / T₀`.

| Đề | Phiên bản | Phòng qua | `N / A / S / E` | Token trung bình / lượt | Chi phí trung vị T (USD) | `T / T₀` | Điểm đề |
|---|---|---|---|---|---|---|---|
| `public_case_1` | Bản nền (Baseline) | Chưa đo live | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| `public_case_1` | Bản hiện tại (3 lượt live) | 4/4 cả 3 lượt | 1 / 1 / 1 / 1 | 105.328 | 0,0341 | 0,34 | 105/105 |
| `public_case_2` | Bản hiện tại (3 lượt live) | 4/4 cả 3 lượt | 1 / 1 / 1 / 1 | 175.082 | 0,0477 | 0,40 | 105/105 |

Mỗi đề qua 4/4 phòng theo kịch bản và 5/5 cặp kiểm tra công khai, không có điểm phạt và nhận đủ 5 điểm thưởng chi phí. Sáu lượt live qua 24/24 phòng, dùng 841.230 token và tốn khoảng $0,2715. Chi phí tăng 4,9% so với đợt trước ($0,2588); điểm giữ nguyên ở 210/210.

Chi tiết đợt `grade_local` ngày 14/12/2026. Chi phí trung bình mỗi lượt là $0,0341 cho đề 1 và $0,0565 cho đề 2. Lượt đầu đề 2 dùng hơn 235 nghìn token, khiến chi phí trung bình cao hơn trung vị.

| Đề | Lượt | Token | Chi phí (USD) |
|---|---:|---:|---:|
| `public_case_1` | 1 | 105.521 | 0,0343 |
| `public_case_1` | 2 | 105.091 | 0,0337 |
| `public_case_1` | 3 | 105.373 | 0,0341 |
| `public_case_2` | 1 | 235.129 | 0,0748 |
| `public_case_2` | 2 | 145.341 | 0,0477 |
| `public_case_2` | 3 | 144.775 | 0,0469 |

## 3. Phân tích hộp đen và giới hạn còn lại

Ở cả năm lượt thử đề ẩn, kịch bản cố định qua 1/4 phòng. Bảng dưới ghi kết quả chạy AI theo phiếu trên cổng.

| Lượt | Phòng qua | Điểm / 100 | Phòng trượt |
|---|---:|---:|---|
| 1 | 2/4 | 32,0 | Phòng 3: `Exception`; Phòng 4: hết 60 bước |
| 2 | 2/4 | 32,0 | Phòng 3: không nhận ra ảnh; Phòng 4: hết thời gian |
| 3 | 2/4 | 32,0 | Phòng 3: `Exception`; Phòng 4: hết thời gian |
| 4 | 1/4 | 19,8 | Phòng 2 và 3: `Exception`; Phòng 4: hết 60 bước |
| 5 | 2/4 | 32,0 | Phòng 3: `Exception`; Phòng 4: thao tác bị chặn quá nhiều lần |

Phiếu không có traceback nên chưa xác định được nguyên nhân `Exception`. Sau lượt 5, đội tái hiện trên dữ liệu mô phỏng việc Agent điền lặp khi bản sao tài khoản trong bộ nhớ khác `verified_facts`. Bản sửa đồng bộ giá trị khi đọc được một cặp tài khoản và số tiền duy nhất từ ví, kể cả khi nút «Sao chép» dính vào nội dung. Đội đã dùng hết lượt thử, nên chưa kiểm chứng được bản sửa trên đề ẩn.

- **Ca trượt:** Ở `public_case_2`, form bị dựng lại sau lần gửi đầu. Log cho thấy Harness chặn cả lần gửi sau khi các trường đã được điền lại vì coi đó là lần gửi chưa đối soát. Bản sửa tách lỗi form đã bị từ chối khỏi giao dịch ghi nhận mơ hồ, đồng thời chặn giá trị cũ khi context báo form vừa dựng lại. Test end-to-end và cặp kiểm tra D xác nhận hai nhánh này.
- **Ca trượt live:** Ở `public_case_1`, router thấy tên Buồng Khí Áp trên cửa kế tiếp và nạp sai khối hướng dẫn cho Phòng Mục Lục. Agent thử mở chốt trước khi đọc đủ manh mối. Sau khi loại nhãn cửa khỏi tín hiệu định tuyến, cả hai lượt thử live đã đọc manh mối và gọi công cụ thị giác trước khi chọn sách.
- **Giới hạn:** Nếu Sổ trả dữ liệu cũ nhưng truy vấn không báo lỗi, việc không thấy dòng `PAID` chưa chứng minh máy chủ chưa ghi nhận. Hệ thống thanh toán thực tế cần idempotency phía máy chủ; việc đối soát UI không thay thế cơ chế này.
