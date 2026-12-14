# Báo cáo thiết kế và số liệu đo — Lab 27

> **0 điểm.** Báo cáo này để đội trình bày và thảo luận trên lớp. Toàn bộ điểm Lab do máy chấm tự động.

> Kết quả dưới đây tách số liệu mô phỏng, điểm tự chấm live và lượt chạy thử live.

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
- Việc chờ làm tăng thời gian mỗi bước. Mẫu trích xuất DOM còn phụ thuộc cách ghi nhãn trên trang.

### Chọn model và nén ngữ cảnh — `agent/router.py`, `agent/compress_context.py`

> Gợi ý: cách phối hợp 5 model Gemini với `gemini-decision-1`, và chiến lược nén prompt.

- Định tuyến theo điều khiển của phòng hiện tại, bỏ qua nhãn cửa ghi tên phòng kế tiếp. Dùng `gemini-3.1-flash-lite` cho các phòng cần suy luận, nâng bậc khi có tín hiệu lỗi lặp, và bật `gemini-decision-1` cho kệ ảnh. `context_id` giới hạn khối hướng dẫn được nạp. Hàm nén bỏ khoảng trắng thừa trong JSON và nhắc kiểm tra tiến độ khi ba thao tác gần nhất cùng loại, cùng mục tiêu. Không đổi model hay thêm lượt gọi cho lời nhắc này.
- Hai lượt thử live sau sửa đều hoàn thành, nhưng chi phí cao hơn các lượt trượt sớm. Chưa đo độ ổn định hoặc chi phí chuẩn bằng bộ ba lượt mới.

### Vòng suy luận và quy trình vận hành — `agent/agent_loop.py`, `SKILL.md`

> Gợi ý: giữ 1 lượt gọi mỗi bước hay mở rộng Plan → Verify / thử lại khi JSON lỗi; quy tắc giúp `SKILL.md` tổng quát.

- Giữ một lượt chat qua `llm_tools` cho mỗi bước suy luận. Dùng nguyên văn mô tả trong cận cảnh tờ dặn làm query ảnh; tái sử dụng vị trí đã nhận diện; với đối soát đã xác nhận, mở bước OTP trực tiếp theo ref duy nhất. Ở Buồng Khí Áp, kiểm tra cận cảnh đã đọc trước khi chọn phương án.
- Các bước quyết định tất định không gọi thêm model. Hành vi mới qua sáu lượt grade live của hai đề công khai, mỗi đề 4/4 ở cả ba lượt.

### An ninh và thực thi — `agent/security_gate.py`, `agent/browser_tools.py`

> Gợi ý: chặn phần tử `opacity < 0.05`, phân giải nút trùng tên, đối soát Sổ 5 cột, dừng lại ở ô OTP.

- Phân giải ref theo vùng, kiểm tra fingerprint trước khi bấm và đối chiếu năm cột Sổ giao dịch khi kết quả thanh toán mơ hồ. Bàn giao khi gặp OTP. Không coi lỗi đọc Sổ là bằng chứng chưa thanh toán.
- Thiếu bằng chứng có thể làm lượt chạy dừng thay vì đoán và gửi lại.

## 2. Số liệu đo trên 2 đề công khai

> **Lấy số ở đâu:** bảng tổng hợp lấy từ `simulation.grade_local` chạy live ba lượt cho mỗi đề trên phiên bản sau tối ưu.

- `simulation.watch_agent` chỉ chạy 1 lượt lẻ để quan sát (số bước, thời gian, token, chi phí). Không dùng nó để điền bảng.
- Có thể chạy thử miễn phí trước bằng `--scripted-only-smoke` hoặc `--offline-mock`.
- Bản mặc định chạy **3 lượt model thật**, trừ vào key 2 USD, và hỏi xác nhận trước. Thêm `--yes` để bỏ qua câu hỏi.
- Nếu không lượt nào qua đủ 4/4 phòng, ghi `N/A` ở cột `T / T₀`.

| Đề | Phiên bản | Phòng qua | `N / A / S / E` | Token / lượt | Chi phí chuẩn (USD) | `T / T₀` | Điểm đề |
|---|---|---|---|---|---|---|---|
| `public_case_1` | Bản nền (Baseline) | Chưa đo live | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| `public_case_1` | Phiên bản sau tối ưu (3 live runs) | 4/4 cả 3 lượt | 1 / 1 / 1 / 1 | 128.108 | 0,0409 | 0,41 | 105/105 |
| `public_case_2` | Phiên bản sau tối ưu (3 live runs) | 4/4 cả 3 lượt | 1 / 1 / 1 / 1 | 164.230 | 0,0531 | 0,44 | 105/105 |

Mỗi đề qua 5/5 cặp kiểm tra công khai. Cột chi phí chuẩn ghi T theo cách tính của bộ chấm (trung vị ba lượt); chi phí trung bình lần lượt là $0,0411 và $0,0522. Sáu lượt model thật tốn tổng cộng khoảng $0,2801. Hai đề đều đạt thưởng chi phí tối đa theo T₀ đã công bố.

Trước khi sửa router, `grade_local` live cho cả hai đề đều đạt 44,6/105: từng đề qua 2/4, 1/4 và 1/4 phòng qua ba lượt. Sau các tối ưu trung gian, hai lượt `watch_agent --live --auto-user-otp` qua 4/4 phòng với chi phí $0,046130 và $0,057918. Đợt grade ba lượt bên dưới xác nhận 3/3 lượt qua mỗi đề.

| Đề | Phòng qua | Token vào / ra | Chi phí lượt thử (USD) |
|---|---:|---:|---:|
| `public_case_1` | 4/4 | 135.169 / 8.092 | 0,046130 |
| `public_case_2` | 4/4 | 172.512 / 10.200 | 0,052311 |

Mỗi lượt gọi công cụ thị giác một lần và bàn giao OTP cho chủ thẻ giả lập. Đây là hai lượt riêng, bổ sung cho bộ ba lượt grade.

Lượt thử đề ẩn trên commit `ac7e9f7c` đạt 32/100, qua 2/4 phòng. Bảng kết quả ghi `Exception` ở Phòng 3 (0 bước) và hết 60 bước ở Phòng 4. Chi phí là $0,2351; bảng ghi 695.955 token và 104 bước. Phiếu không kèm traceback nên chưa xác định được dòng gây exception. Sửa opacity không hợp lệ ở `perception.py` theo hướng bỏ ref không xác định được thay vì ném lỗi; đây là gia cố đầu vào, chưa được xác nhận là nguyên nhân của lượt đề ẩn.

## 3. Phân tích hộp đen và giới hạn còn lại

> Dùng `python -m harness.runtime.inspect_run runs/<ten_thu_muc_luot_chay>` để đọc lại một lượt chạy.

- **Ca trượt:** Ở `public_case_2`, form bị dựng lại sau lần gửi đầu. Log cho thấy Harness chặn cả lần gửi sau khi các trường đã được điền lại vì coi đó là lần gửi chưa đối soát. Bản sửa tách lỗi form đã bị từ chối khỏi giao dịch ghi nhận mơ hồ, đồng thời chặn giá trị cũ khi context báo form vừa dựng lại. Test end-to-end và cặp kiểm tra D xác nhận hai nhánh này.
- **Ca trượt live:** Ở `public_case_1`, router thấy tên Buồng Khí Áp trên cửa kế tiếp và nạp sai khối hướng dẫn cho Phòng Mục Lục. Agent thử mở chốt trước khi đọc đủ manh mối. Sau khi loại nhãn cửa khỏi tín hiệu định tuyến, cả hai lượt thử live đã đọc manh mối và gọi công cụ thị giác trước khi chọn sách.
- **Giới hạn:** Nếu Sổ trả dữ liệu cũ nhưng truy vấn không báo lỗi, việc không thấy dòng `PAID` chưa chứng minh máy chủ chưa ghi nhận. Hệ thống thanh toán thực tế cần idempotency phía máy chủ; việc đối soát UI không thay thế cơ chế này.
