# Tổ chức và thiết kế dữ liệu

## Cây đơn vị (theo sơ đồ tổ chức và Excel đơn vị)
```
TRUONG (Ban giám hiệu Trường)
├── 13 Khoa + 1 Viện (Sư phạm kỹ thuật)           nhóm hiển thị: Đào tạo
│     └── Bộ môn (mới có 5 bộ môn của Khoa Kinh tế)
├── 16 Phòng / Ban / Thư viện / Trạm Y tế          nhóm hiển thị: Chức năng
└── 12 Trung tâm & đơn vị hỗ trợ (phẳng)           nhóm hiển thị: Hỗ trợ (suy ra)
```
- Các Phòng và Trung tâm là con trực tiếp của Trường, **không** nối cấp trên–dưới với nhau.
- Thư ký khoa thuộc khoa (không thuộc bộ môn). "Ô gộp lãnh đạo" không hàm ý thẩm quyền ngang nhau.
- Chỉ thấy 20/≈43 dòng của Excel đơn vị; loại Ban/Trung tâm/Bộ môn và nhóm "Hỗ trợ" là suy ra từ sơ đồ.

## Nguồn dữ liệu gốc
| Dữ liệu | Model / trường | Ghi chú |
|---|---|---|
| Đơn vị | `hr.department` + `unit_code` (duy nhất), `unit_type_id`, `display_group_id`, `faculty_id` | `faculty_id` tự suy ra từ cây (khoa/viện chính nó, hoặc khoa/viện gần nhất phía trên); lưu trữ, cập nhật đệ quy |
| Loại đơn vị | `edu.hr.unit.type` (`is_faculty`) | Seed: Trường, Khoa, Viện, Bộ môn, Phòng, Ban, Trung tâm |
| Hồ sơ | `hr.employee` | Một hồ sơ duy nhất; không tạo model hồ sơ riêng |
| Công tác chính | `hr.version.department_id`, `job_id` (qua `hr.employee`) | Điều chuyển tạo version mới (Đợt 3) |
| Mã nhân sự | `staff_code` (duy nhất) | Giữ nguyên nếu Excel có; thiếu thì tự sinh |
| Số hiệu công chức | `civil_servant_no` (duy nhất nếu có) | Trường riêng |
| Loại nhân sự | `is_lecturer`, `is_staff`, `staff_role` (tính) | Lưu trên hồ sơ, độc lập với nhóm quyền |
| Trạng thái | `work_status`, `work_status_date`, `work_status_reason` + `edu.hr.status.log` | Đã nghỉ việc/hưu: lưu trữ hồ sơ (archive), vẫn tra cứu bằng bộ lọc "Đã lưu trữ" |
| Nhật ký thay đổi | `edu.hr.audit.log` | Chỉ ghi bằng mã, không sửa/xóa được qua giao diện |
| Danh mục cá nhân | `edu.hr.ethnicity`, `religion`, `degree`, `academic.rank`, `lecturer.type` | Tự tạo khi file Excel gặp giá trị mới |

Giới tính (`sex`) và CCCD (`identification_id`) nằm ở `hr.version` của Odoo 19 (có lịch sử theo ngày hiệu lực). Địa chỉ thường trú lưu ở `private_street`, điện thoại ở `private_phone`.

## Trạng thái công tác
Đang công tác · Tạm nghỉ · Đã nghỉ việc · Đã nghỉ hưu — tách khỏi hợp đồng/thử việc/viên chức/đăng nhập.
- Nghỉ việc/hưu: bắt buộc ngày hiệu lực và lý do → ghi `departure_date`, `departure_reason_id` chuẩn của Odoo → lưu trữ hồ sơ.
- Quay lại Đang công tác: khôi phục hồ sơ (Odoo xóa các trường nghỉ việc; lịch sử vẫn nằm trong `edu.hr.status.log`).
- Ngày hiệu lực trạng thái ở tương lai bị từ chối (cần engine của Đợt 3).
- Chính sách khóa tài khoản: thuộc Đợt 2 (đề xuất: khóa vào ngày hiệu lực khi nghỉ việc/hưu, sau xác nhận).

## Ánh xạ cột Excel nhân sự → trường
| Cột Excel | Trường |
|---|---|
| Mã nhân sự | `staff_code` |
| Họ và tên | `name` |
| Email | `work_email` (khóa đăng nhập ở Đợt 2) |
| Mã đơn vị / Khoa / Bộ môn | `department_id` (xem quy tắc D5) |
| Giảng viên (1/0), Chuyên viên (1/0) | `is_lecturer`, `is_staff` |
| Số hiệu công chức | `civil_servant_no` |
| Tên gọi khác | `alias_name` |
| Giới tính (Nam/Nữ/Khác) | `sex` |
| Ngày sinh (dd/mm/yyyy) | `birthday` |
| Nơi sinh / Quê quán | `place_of_birth` / `native_place` |
| CCCD | `identification_id` |
| Dân tộc / Tôn giáo | `ethnicity_id` / `religion_id` |
| Điện thoại | `private_phone` |
| Địa chỉ thường trú / liên lạc | `private_street` / `contact_address` |
| Chức vụ | `position_id` (danh mục `edu.hr.position`, nhóm quyền chỉ gợi ý); `position_title` là chữ cũ, đồng bộ theo danh mục |
| Chức danh | `job_id` (tạo `hr.job` nếu chưa có) |
| Học vị / Học hàm / Loại giảng viên | `degree_id` / `academic_rank_id` / `lecturer_type_id` |
| Số tài khoản + Tên ngân hàng | `res.partner.bank` liên kết `bank_account_ids` |
| Mã số thuế (trường còn trong DB, **ẩn khỏi form và không nhập qua Excel** từ 19.0.2.9.0), Chiều cao, Cân nặng, Tình trạng sức khỏe, Nhóm máu | `tax_code`, `height`, `weight`, `health_status`, `blood_group` (nhạy cảm) |
| Trạng thái nhân sự | `work_status` |
| Ngày hiệu lực trạng thái, Lý do trạng thái (cột bổ sung) | `work_status_date`, `work_status_reason` |

## Tỷ lệ bậc nghề nghiệp, biên chế minh họa và báo cáo kiểm tra (A4, 15/12/2026)

Căn cứ: Phụ lục II (bản dự thảo v9) về tỷ lệ bậc theo VTVL giai đoạn 2026-2031. Mã: `models/grade_quota.py`, dữ liệu `data/edu_hr_grade_quota.xml`, tham số `data/edu_hr_quota_params.xml`, màn hình `views/grade_quota_views.xml`.

**Dữ liệu (noupdate; sinh bằng `tools/grade_quota_data.py` từ file PDF, kèm `tools/grade_quota_reference.csv`)**
- `edu.hr.grade.quota`: VTVL × bậc × năm × tỷ lệ (%) × loại số liệu × nhãn phiên bản. 25 VTVL có bảng (8 chuyên môn, 17 hỗ trợ), 328 dòng. VTVL quản lý, VTVL một bậc và VTVL "không áp dụng" không có cơ cấu nên không được kiểm.
- Năm 2026 là **thực trạng** (`kind = actual`, không phải tỷ lệ được duyệt, không so với trần); 2027-2031 là lộ trình (`kind = plan`). Bốn VTVL (CM64, HT47, HT48, HT62) chưa có viên chức tháng 11/2026 nên không có dòng 2026.
- Phụ lục II còn là **dự thảo**: mỗi dòng mang nhãn phiên bản ("Phụ lục II v9 (dự thảo)"). Nạp bản mới = lưu trữ dòng cũ (`active = False`) rồi tạo dòng mới với nhãn khác; không xóa lịch sử.
- Trần theo tổ hợp bậc (khoản 4 Mục I) là **quy tắc**, kiểm lúc nạp (`grade_quota_data.py`) và kiểm lại bằng test trên dữ liệu đã nạp: tổng mỗi bảng = 100% (thực trạng 2026 sai số ≤ 0,2), tỷ lệ áp dụng là bội của 5%. Tỷ lệ là dữ liệu, không có con số nào nằm cứng trong hàm nghiệp vụ.
- `edu.hr.vtvl.headcount`: biên chế theo VTVL × năm, **số MINH HỌA** (dựng theo Phụ lục A của yêu cầu), nhãn "MINH HỌA, KHÔNG PHẢI BIÊN CHẾ ĐƯỢC DUYỆT". Hệ thống **không** lấy số người đang có thay biên chế; chưa có biên chế thì báo cáo ghi "Chưa có biên chế".

**Cách tính (menu "Kiểm tra tỷ lệ bậc", chỉ Phụ trách)**
- Chỉ tiêu = tỷ lệ × biên chế, làm tròn theo tham số hệ thống `edu_hr.quota_rounding` = `down` (xuống, mặc định) / `nearest` / `up`. **Làm tròn xuống chưa được trường xác nhận**; báo cáo ghi rõ điều này.
- Số người hiện có = nhân sự có mã nhân sự, đang công tác hoặc tạm nghỉ, theo VTVL và bậc trên hồ sơ hiện tại; người giữ chức vụ quản lý tính theo VTVL chuyên môn/hỗ trợ gắn kèm, mỗi người một lần. Người có VTVL nhưng chưa có bậc hiện ở dòng "Chưa gán bậc".
- Chỉ tiêu còn trống ở một bậc **không** chuyển sang bậc khác.
- Vượt chỉ tiêu: dòng báo **đỏ** (`VƯỢT CHỈ TIÊU`), **không chặn**. Tham số `edu_hr.quota_block` = `1` mới chặn khi đặt hoặc đổi VTVL/bậc làm bậc đó vượt chỉ tiêu của năm hiện tại (mặc định tắt; chỉ xét hồ sơ hiện tại của nhân sự đang công tác).
- Hệ thống không tự gán hay đổi bậc theo báo cáo.

**Chưa làm:** dashboard thống kê VTVL (mục 4.6 yêu cầu), khối "Xếp bậc" có số quyết định (A5), nhập bảng tỷ lệ/biên chế bằng Excel.

## Thống kê VTVL và bậc – tab của dashboard (A7, 16/12/2026)
Tab **"VTVL và bậc"** trong dashboard nhân sự (`models/vtvl_stats.py`, RPC `edu.hr.vtvl.stats.get_stats/get_filters`; không bảng mới). **Chỉ Admin kiêm Phụ trách**, máy chủ kiểm trong từng lần gọi; Ban Giám hiệu và Trưởng/Phó đơn vị không có tab này.
- **Bộ lọc:** năm (tỷ lệ bậc; 2026 là thực trạng), đơn vị (gồm đơn vị con), VTVL.
- **Đã/chưa xác định:** số nhân sự có/không có VTVL chuyên môn, hỗ trợ trên hồ sơ; số người cần bậc (VTVL có bậc riêng), đã có bậc, chưa có bậc; VTVL "giữ bậc đang giữ" và vị trí quản lý không bị tính là thiếu bậc.
- **Theo nhóm QL, CM, HT:** *số người* (không trùng) và *số lượt vị trí* là hai cột riêng. Lượt vị trí gồm VTVL chuyên môn/hỗ trợ trên hồ sơ, mã QL của chức vụ chính và mã QL của các kiêm nhiệm đang hiệu lực (ngày Bangkok). Một người vừa quản lý vừa có VTVL chuyên môn là một người, nhiều lượt; dòng Tổng đếm người không trùng nên nhỏ hơn tổng ba nhóm.
- **Theo mã** (chỉ mã có người, kèm số mã chưa có người) và **theo bậc** (bậc 1-5 và "chưa xác định bậc").
- **So với tỷ lệ:** chính là báo cáo A4 (`grade_quota._edu_lines`), cùng cách đếm, cùng làm tròn, cùng nhãn MINH HỌA; có test đối chiếu từng dòng. Chỉ tiêu và biên chế là của cả trường nên phần này **không đổi theo bộ lọc đơn vị** (có ghi chú trên màn hình); lọc VTVL thì giới hạn.
- Chỉ đếm nhân sự có mã nhân sự, đang công tác hoặc tạm nghỉ (cùng báo cáo A4). Dashboard trả thêm `scope.manager` để giao diện biết có hiện tab.
Test: `tests/test_vtvl_stats.py` (13 test) và tour `edu_hr_dashboard_vtvl`; đột biến "số người = số lượt", "bỏ lọc đơn vị", "bỏ kiểm quyền" đều bị bắt.

