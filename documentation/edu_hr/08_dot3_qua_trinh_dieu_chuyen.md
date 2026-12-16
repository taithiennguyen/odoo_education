# Đợt 3 – 8 quá trình, kiêm nhiệm, điều chuyển

> **Cập nhật 16/12/2026:** sau đợt này đã thêm quá trình thứ 9 **Xếp bậc** (`edu.hr.grade.decision`, A5; số quyết định bắt buộc, chỉ ghi nhận quyết định, chỉ bản thân và Phụ trách thấy). Tài liệu này mô tả **8 quá trình của đợt 3**; Tab Quá trình hiện có 9 khối.

## Phạm vi đã làm
| Hạng mục | Model / file |
|---|---|
| 8 nhóm quá trình | `models/process.py`: `edu.hr.salary.history`, `edu.hr.personal.history`, `edu.hr.work.history`, `edu.hr.training`, `edu.hr.refresher`, `edu.hr.appointment`, `edu.hr.reward`, `edu.hr.discipline` (+ mixin `edu.hr.process.mixin`) |
| Kiêm nhiệm | `models/concurrent.py`: `edu.hr.concurrent.post` |
| Điều chuyển + engine ngày hiệu lực | `models/transfer.py`: `edu.hr.transfer` + cron `_cron_apply_due_transfers` (`data/edu_hr_cron.xml`) |
| Tổng hợp quá trình công tác | `models/work_timeline.py`: `edu.hr.work.timeline` (`get_work_timeline`) |
| Trang cá nhân hiển thị quá trình thật | `models/personal_view.py` (`_edu_processes`), `static/src/xml/personal_page.xml` (tab Quá trình) |
| Màn hình quản lý | `views/process_views.xml` (menu **Nhân sự trường → Quá trình công tác**) |

## 8 quá trình (đúng danh sách WF02)
| Quá trình | Trường |
|---|---|
| Diễn biến lương | Từ ngày, mã ngạch, hệ số lương |
| Lịch sử bản thân | Từ ngày, đến ngày, cờ ngày ước lượng, nội dung (từ 19.0.2.11.0; trước đó là năm) |
| Công tác (trước khi vào trường) | Từ ngày, đến ngày, nội dung công tác |
| Đào tạo | Ngày nhập học, ngày tốt nghiệp, cờ ngày ước lượng, trình độ (từ 19.0.2.11.0; trước đó là năm) |
| Bồi dưỡng | Từ ngày, đến ngày, nội dung, nơi, chứng chỉ |
| Bổ nhiệm | Số QĐ, ngày, chức vụ, hệ số phụ cấp, ngày hưởng |
| Khen thưởng | Số QĐ, ngày, hình thức, lý do |
| Kỷ luật | Số QĐ, ngày, hình thức, lý do |

Mixin chỉ chứa: `employee_id`, `staff_code` (related, stored), `company_id`, `note`. Không ép `date_from/date_to` cho mọi model (Đào tạo dùng `date_start/date_end`). Từ Đợt D (19.0.2.11.0) Bổ nhiệm/Khen thưởng/Kỷ luật bắt buộc số quyết định và có tệp đính kèm tùy chọn (`ir.attachment`); xem `13_ke_hoach_hoan_thien.md`.

## Quá trình công tác – không nhân đôi dữ liệu
`edu.hr.work.timeline.get_work_timeline()` trả ba loại dòng.
- `prior` — trước khi vào trường, **nhập tay** (`edu.hr.work.history`)
- `main` — tại trường, **dựng từ `hr.version`** (không nhập lại)
- `concurrent` — kiêm nhiệm (`edu.hr.concurrent.post`)

## Điều chuyển
- Trạng thái: **Nháp → Đã xác nhận → Đã áp dụng**; có **Đã hủy** và **Đã bị thay thế**.
- Áp dụng bằng `employee.create_version({date_version, department_id, job_id})`. `current_version_id` của Odoo chỉ đổi khi tới ngày hiệu lực → **công tác hiện tại không đổi sớm** (đã kiểm thử với ngày 2099).
- Nếu version cùng ngày đã tồn tại, `create_version` trả lại version đó (chạy lặp an toàn); code ghi bổ sung đơn vị/chức danh nếu còn thiếu.
- Cron hằng ngày `_cron_apply_due_transfers` xử lý cả quyết định **quá hạn** (hệ thống tắt nhiều ngày). Idempotent.
- Sửa/hủy quyết định đã áp dụng: **không xóa** — nút "Điều chỉnh" tạo quyết định mới (`reverts_id`), bản gốc đánh dấu "Đã bị thay thế".
  *(Ghi chú 04/12/2026: trước Đợt E mã chưa tự đánh dấu "Đã bị thay thế"; Đợt E làm việc này khi quyết định điều chỉnh được áp dụng. Chi tiết loại điều chuyển, kiêm nhiệm và Q2: `13_ke_hoach_hoan_thien.md`, mục Đợt E.)*
- Ràng buộc: một quyết định / một ngày hiệu lực / một nhân sự; đơn vị đến ≠ đơn vị hiện tại.

## Kiêm nhiệm
- Ràng buộc: đơn vị kiêm nhiệm không được trùng đúng đơn vị công tác chính; không chồng lấn thời gian trên cùng đơn vị.
- Trạng thái tính tự động: Đang hiệu lực / Đã kết thúc.

## Nghỉ việc và nghỉ hưu theo ngày hiệu lực

Từ bản `19.0.2.7.0`, Admin kiêm Phụ trách nhân sự mở **Nhân sự trường → Quá trình công tác → Nghỉ việc và nghỉ hưu**. Có thể mở danh sách quyết định của một người từ mục **Trạng thái công tác** trên hồ sơ.

1. Tạo quyết định nháp, chọn hồ sơ, trạng thái, ngày hiệu lực và nhập lý do.
2. Bấm **Xác nhận quyết định**. Ngày hôm nay hoặc ngày đã qua được áp dụng ngay. Quyết định trong tương lai ở trạng thái **Chờ hiệu lực** và có thể hủy trước khi được áp dụng.
3. Từ ngày hiệu lực theo giờ Bangkok, lịch chạy tự động xử lý quyết định còn chờ. Nếu Odoo tắt vào thời điểm hiệu lực, lịch kiểm tra định kỳ sẽ lấy cả quyết định đã quá hạn sau khi Odoo chạy lại.
4. Kết quả gồm hồ sơ được lưu trữ, lịch sử trạng thái có ngày hiệu lực và người xác nhận, tài khoản liên kết được khóa và quyết định ghi thời điểm áp dụng. Admin có thể tra cứu hồ sơ với bộ lọc **Đã lưu trữ**.

Từ bản `19.0.2.7.2`, Admin cũng có thể mở hồ sơ, chọn **Đã nghỉ việc** hoặc **Đã nghỉ hưu**, nhập ngày hiệu lực và lý do rồi bấm **Lưu**. Odoo tạo quyết định ngay tại **Nghỉ việc và nghỉ hưu**. Nếu là ngày tương lai, quyết định ở trạng thái **Chờ hiệu lực**, trạng thái hiện tại của hồ sơ giữ nguyên đến ngày áp dụng.

Lượt nâng cấp đưa các mốc nghỉ việc và nghỉ hưu có ngày hiệu lực và lý do từ lịch sử cũ vào cùng danh sách. Dòng lịch sử hiển thị ở trạng thái **Đã áp dụng** và có thể xem người ghi nhận. Tài khoản và hồ sơ của những dòng lịch sử giữ nguyên trạng thái hiện có khi đối chiếu.

Tài khoản quản trị và tài khoản còn liên kết với hồ sơ đang hoạt động khác yêu cầu Admin xử lý liên kết trước khi xác nhận hoặc áp dụng quyết định. Khi một quyết định chưa áp dụng được, Admin có thể kiểm tra và bấm **Áp dụng quyết định** để xem lỗi cụ thể. Với hồ sơ đã nghỉ việc hoặc nghỉ hưu, việc đưa hồ sơ trở lại làm việc và mở lại tài khoản là hai thao tác do Admin thực hiện.

## Tạm nghỉ và quay lại làm việc

Trên hồ sơ nhân sự, chọn **Trạng thái công tác → Tạm nghỉ** và lưu. Hồ sơ vẫn hoạt động, người đó tiếp tục đăng nhập và truy cập theo quyền hiện có. Khi họ đi làm lại, chọn **Đang công tác** và lưu. Hai lần đổi trạng thái có hiệu lực ngay khi lưu.

Mã nguồn nằm tại [models/departure.py](../../dev_addons/edu_hr/models/departure.py). Các ca ORM nằm tại [tests/test_departure.py](../../dev_addons/edu_hr/tests/test_departure.py).

## Phân quyền
- Cả 10 model mới: ACL chỉ cho `group_edu_hr_manager`; `base.group_user` bị AccessError khi đọc trực tiếp (đã kiểm thử).
- Trang cá nhân vẫn trả quá trình của chính mình qua dịch vụ `get_personal_page` (sudo có kiểm soát, whitelist trường).

## Đã sửa trong lúc làm
1. `ValidationError(...)`/`UserError(...)` với nhiều tham số vị trí → `TypeError: UserError.__init__() takes 2 positional arguments`. Nay dùng chuỗi nối `%`.
2. `ir.actions.client` **không có** `group_ids` (chỉ `ir.actions.act_window`/`ir.actions.server` có) → quyền vào trang do menu quyết định.
3. `views/process_views.xml` khai báo trước `views/menus.xml` → `External ID not found: edu_hr.menu_edu_hr_root`; đã đổi thứ tự trong manifest.
4. `Registry.new(..., update_module=True)` không tạo bảng cho model mới; phải nâng cấp bằng `odoo-bin -u edu_hr`.

## Quá trình thứ 9: Xếp bậc (A5, 16/12/2026)
`edu.hr.grade.decision` (`models/process.py`), menu **Quá trình công tác → Xếp bậc**. Trường: nhân sự, **hiệu lực từ ngày** (bắt buộc), ngày quyết định, **VTVL** (chuyên môn/hỗ trợ; VTVL quản lý bị từ chối), **bậc** (phải thuộc các bậc của VTVL), **số quyết định (bắt buộc**, như Bổ nhiệm/Khen thưởng/Kỷ luật), ghi chú. Mỗi bộ (nhân sự, VTVL, bậc, ngày hiệu lực) chỉ một dòng.
- **Chỉ ghi nhận quyết định.** Không tự đổi VTVL/bậc trên hồ sơ (`hr.version`) và đổi bậc trên hồ sơ cũng không tự tạo quyết định: tránh hai nguồn ghi đè nhau. Bậc đang hiệu lực vẫn là bậc trên hồ sơ (có nhật ký thay đổi).
- **Ai thấy:** bản thân (khối thứ 9 của tab Quá trình ở Trang cá nhân, chỉ đọc, hiện "VTVL – Bậc N – QĐ số …") và Phụ trách nhân sự (CRUD qua ACL). Vai theo phạm vi (Hiệu trưởng, Trưởng/Phó, Thư ký khoa) **không** thấy, như Diễn biến lương; ô "Xếp bậc" trong bảng quyền theo vai là "Không" cho mọi cột trừ Phụ trách.
- **Chưa có** tệp đính kèm (khác kế hoạch ban đầu ở doc 21; thêm được bằng cách đưa model vào `FILE_MODELS`), chưa nhập bằng Excel.
Test: `tests/test_grade_decision.py` (9 test), tour Trang cá nhân (9 khối), bảng quyền theo vai.

