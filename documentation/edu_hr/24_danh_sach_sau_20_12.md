# Danh sách việc sau 20/12/2026 (kết quả rà soát đồng bộ và chức năng, 16/12/2026)

> Viết cho: Thiện (chủ dự án) và người tiếp tục phát triển `edu_hr`. Mã đã đóng băng ở commit `32eda561`; `odoo_education` đã nâng cấp lên `edu_hr 19.0.2.20.0` ngày 16/12/2026 (xem `STATUS.md`). Tài liệu này **chỉ ghi nhận**, chưa có mục nào được làm. Mọi mục dưới đây cần Thiện duyệt đúng đợt trước khi sửa mã (CLAUDE.md mục 2.1) và, nếu đổi mã, cần một lần nâng cấp riêng theo ba điều kiện của mục 2.3.

## 1. Nguyên nhân gốc (tóm tắt)

Có **hai nguồn dữ liệu cho cùng một câu hỏi "ai là Trưởng/Phó"**:

| Nguồn | Trường/bảng | Màn hình đọc |
|---|---|---|
| Cũ | `hr.employee.position_id` (chức vụ trên hồ sơ) | Sơ đồ tổ chức, thống kê VTVL (nhóm QL), "Tất cả nhân sự" (cột Chức vụ quản lý, Mã VTVL quản lý) |
| Mới (từ 2.16–2.20) | `edu.hr.role.assignment` (Vai trò nhân sự), từ đó sinh `edu.hr.scope.grant` và Bổ nhiệm chỉ đọc | Ma trận phân quyền, Vai trò nhân sự, quyền KPI/NCKH, Quyền phạm vi |

Không có migration nào chuyển chức vụ cũ thành vai (`migrations/` chỉ có `19.0.2.15.0`, và nó chỉ điền chức danh Trưởng/Phó cho loại đơn vị); đồng bộ hằng đêm (`role_assignment.py:414`) chỉ gỡ chức vụ khi vai hết hạn, không bao giờ tạo vai; từ P3 `position_id` bị chặn ghi trực tiếp (`hr_employee.py:367`). Vì vậy chức vụ cũ nằm yên, sơ đồ vẫn hiện, ma trận không tick.

Đã tái hiện trên DB demo (giao dịch có rollback): gán chức vụ "Trưởng bộ môn" cho một giảng viên thì sơ đồ xếp nhóm `head`, thống kê VTVL tính 1 lượt QL, Ma trận không có chip, số vai/quyền/bổ nhiệm sinh ra vẫn 0. **Chưa xác minh:** chức vụ cũ trên `odoo_education` đến từ đâu (nhập Excel hay sửa tay thời 2.14.0) và có bao nhiêu người: chạy `scripts\audit_dong_bo.sql` (A1, B4), chỉ đọc.

## 2. Mười bốn phát hiện

| # | Mức | Phát hiện | Bằng chứng |
|---|---|---|---|
| 1 | Nghiêm trọng | Chức vụ cũ không có vai nên không có quyền phạm vi, bổ nhiệm hay chip ở ma trận | Tái hiện ở mục 1; không có backfill trong `migrations/` |
| 2 | Nghiêm trọng | Hai nguồn trả lời cùng câu hỏi nên các màn mâu thuẫn nhau | Bảng ở mục 1 |
| 3 | Nghiêm trọng | Hướng dẫn nhập Excel nói sai: bảo gõ tên chức vụ vào cột Chức vụ, trong khi mã bỏ qua cột này | `import_wizard.py:528`; **đã sửa tài liệu 16/12/2026** (doc 04, doc 20) |
| 4 | Vừa | Điều kiện lọc khi đếm người khác nhau giữa dashboard, tab VTVL/bậc, Kiểm tra tỷ lệ bậc, Ma trận, Sơ đồ tổ chức | `dashboard.py:174`, `vtvl_stats.py`, `grade_quota._edu_counts`, `role_matrix.py:193` |
| 5 | Vừa | Hai khái niệm cùng gọi "VTVL": "Mã VTVL quản lý" (mã QL của chức vụ) so với "Vị trí việc làm (VTVL)" của hồ sơ (chỉ nhận CM/HT) | `hr_employee.py:77`, `hr_version.py:39,92` |
| 6 | Vừa | Ba bảng ánh xạ chức vụ → vai/nhóm: mã QL (`HEAD_VTVL`/`DEPUTY_VTVL`), `permission_hint`, `unit_type.head/deputy_position_id` | `organization_chart.py:15`, `scope_auto.py:73`, `role_assignment.py` (`_position_for`) |
| 7 | Vừa | "Chức vụ" lưu ở 7 nơi: `position_id`, `position_title` (hồ sơ, bổ nhiệm, kiêm nhiệm), vai trò, quyền phạm vi, bổ nhiệm, kiêm nhiệm | các model tương ứng |
| 8 | Vừa | Nhiều cửa vào cho cùng việc quản quyền: "Sơ đồ tổ chức" xuất hiện 2 lần (chung một action); 4 menu Ma trận, Vai trò nhân sự, Quyền truy cập hồ sơ, Bảng quyền theo vai; quyền phạm vi vẫn cấp tay song song với vai | `menus.xml`, `scope_grant_views.xml:72-84` |
| 9 | Vừa | Bổ nhiệm nhập tay trông như cấp quyền nhưng không bao giờ cấp (chủ ý, chặn leo thang đặc quyền) | `process.py:196-207` |
| 10 | Nhỏ | Mã chết: nhánh "chưa có thì rỗng" của `_vtvl_info` (điều kiện `'vtvl_id' not in fields` luôn sai) | `role_matrix.py:171-181` |
| 11 | Nhỏ | Ma trận không lọc `staff_code` nên hiện cả hồ sơ không có mã (ví dụ hồ sơ của Admin), trong khi dashboard loại | `role_matrix.py:193-200` |
| 12 | Nhỏ | Quyền xem không đồng nhất: Kiểm tra tỷ lệ bậc mở cho nhóm Phụ trách, thống kê VTVL chỉ Admin kiêm Phụ trách | `menus.xml`, `vtvl_stats._require_admin` |
| 13 | Nhỏ | Danh mục Chức vụ cho thêm chức vụ ngoài 23 mục mà không có vai tương ứng | `catalog.py` |
| 14 | Nhỏ | 7 model không có test nhắc tên (mixin, service, danh mục nhỏ, dòng wizard). Không thấy model, menu hay màn nào mồ côi hoàn toàn | quét tên model trong `tests/` |

**Điều kiện lọc từng nơi đếm (phát hiện 4):**

| Nơi | Cần có mã | Trạng thái | Kiêm nhiệm | Công ty |
|---|---|---|---|---|
| Dashboard chính | có | đang hoạt động (gồm tạm nghỉ) | đếm riêng | 1 công ty |
| Tab VTVL/bậc | có | đang công tác, tạm nghỉ | có (nhóm QL) | không lọc |
| Kiểm tra tỷ lệ bậc | có | đang công tác, tạm nghỉ | không | không lọc |
| Ma trận | **không** | hồ sơ chưa lưu trữ | hiện chip riêng | các công ty đang chọn |
| Sơ đồ tổ chức | theo phiên bản hiện hành | theo ngày | có | 1 công ty |

## 3. Ba phương án

| | Tối thiểu | Vừa | Đầy đủ |
|---|---|---|---|
| Nội dung | Sửa doc 04, 20 (đã làm); chạy `audit_dong_bo.sql`; tick Vai trò nhân sự từng người ở Ma trận (có xem trước và số quyết định) | Thêm wizard "Tạo vai từ chức vụ cũ" (xem trước, số QĐ, xác nhận) và đổi nhãn "VTVL" | Các màn đọc từ vai, gộp 3 bảng ánh xạ, thống nhất điều kiện lọc, ẩn menu thừa |
| Công sức | khoảng 0,5 ngày (chưa kể thời gian tick) | 1,5–2 ngày | 4–5 ngày |
| Sửa mã và `-u` | không | có, một vòng sửa mã và một lần nâng cấp | có, hồi quy lớn |
| Rủi ro | rất thấp | vừa (đụng đường tạo vai: trùng, quyền, bổ nhiệm) | cao (đụng 6–7 màn) |
| Kịp 20/12 | có | chỉ khi mở lại việc đóng băng mã | không |

**Đã chọn cho đợt nộp 20/12:** phương án tối thiểu. Hai phương án còn lại làm sau 20/12.

## 4. Việc sau 20/12 (đề xuất thứ tự)

1. **Wizard "Tạo vai từ chức vụ cũ"** (phương án vừa): chỉ Admin kiêm Phụ trách; danh sách lấy theo truy vấn A1, loại người đã nghỉ việc; vai dự kiến từ `scope.auto._role_for(chức vụ, đơn vị chính)`; dòng không xác định được vai hoặc chức vụ không khớp loại đơn vị thì hiện lý do và không cho chọn; dòng có hai Trưởng cùng đơn vị (truy vấn B1) bị chặn; số quyết định (chung hoặc từng dòng) và ngày hiệu lực bắt buộc; mỗi vai đi qua `create` hiện có nên được kiểm trùng, sinh quyền phạm vi và Bổ nhiệm chỉ đọc, ghi nhật ký. Cần test (đỏ trước) và một lần nâng cấp riêng.
2. **Đổi nhãn** "Mã VTVL quản lý" thành "Mã QL của chức vụ" (`hr_employee.py:77`), kèm giải thích khác nghĩa với "Vị trí việc làm (VTVL)" của hồ sơ.
3. **Ẩn menu "Quyền truy cập hồ sơ"** khỏi người dùng thường (chỉ giữ cho xử lý ngoại lệ); mô tả rõ vai trò từng menu trong nhóm Ma trận, Vai trò nhân sự, Bảng quyền theo vai; xem xét bỏ menu "Sơ đồ tổ chức" trùng tên.
4. **Gộp 3 bảng ánh xạ** chức vụ → vai/nhóm về một nguồn (đề xuất: ánh xạ loại đơn vị → chức danh Trưởng/Phó của `unit_type`), có test chứng minh cả ba nơi dùng chung.
5. **Thống nhất điều kiện lọc đếm** (có mã, đang công tác/tạm nghỉ, công ty, kiêm nhiệm) vào một hàm dùng chung cho dashboard, tab VTVL/bậc, Kiểm tra tỷ lệ bậc và Ma trận; ghi rõ trong tài liệu.
6. **Dọn nhánh mã chết** `role_matrix.py:171-181` (`_vtvl_info`).
7. **Lọc `staff_code` ở ma trận** (hoặc ghi rõ nhãn "hồ sơ chưa có mã") để khớp dashboard.
8. Sau khi có vai cho mọi người: cho Sơ đồ tổ chức, thống kê VTVL và "Tất cả nhân sự" đọc chức vụ quản lý từ Vai trò nhân sự thay vì `position_id`; khi đó mới cân nhắc bỏ dần `position_title` (cần xem dữ liệu, không xóa bảng đã có dữ liệu).

**Không đề xuất xóa** bảng hoặc trường nào: `position_id`, `position_title`, `scope.grant`, `appointment` có thể đã có dữ liệu trên hệ thống thật, và xóa buộc phải đổi cấu trúc bảng.

## 5. Việc kèm theo (không cần sửa mã)

- Chạy `scripts\audit_dong_bo.sql` trên `odoo_education` (chỉ đọc; xem hướng dẫn ở đầu tệp) để biết số người cần tạo vai và nguồn gốc chức vụ cũ.
- `CLAUDE.md` mục 3 vẫn ghi `odoo_education` ở `19.0.2.14.0` và "CHƯA nâng cấp": cần cập nhật khi Thiện cho phép (chưa sửa trong lượt này).
- `doc 20` dòng 157 còn nói quyền phạm vi cấp ở menu "Quyền truy cập hồ sơ"; sau đợt rà soát nên chuyển thành "Ma trận phân quyền" (chưa sửa).
