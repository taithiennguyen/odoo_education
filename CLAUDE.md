# CLAUDE.md – ERP Education (Odoo 19 + OpenEduCat) – Module Nhân sự `edu_hr`

Hướng dẫn cho Claude Code khi làm việc trong dự án này. Trả lời và viết tài liệu bằng **tiếng Việt**; giải thích từng bước, phù hợp **Windows + VS Code** (PowerShell/Git Bash). Mã nguồn, tên model/trường dùng tiếng Anh; nhãn giao diện dùng tiếng Việt.

## 1. Mục tiêu
Xây dựng module **Nhân sự hoàn chỉnh** cho trường đại học, chạy trên Odoo 19 Community + OpenEduCat, gồm hai khu vực:
- **Quản lý nhân sự**: người phụ trách xem/thêm/nhập Excel/cập nhật hồ sơ toàn trường; quản lý quá trình, điều chuyển, kiêm nhiệm.
- **Trang cá nhân**: giảng viên/chuyên viên xem hồ sơ, quá trình, bảng lương mẫu của mình; đổi mật khẩu.

Giao diện: backend OWL client action, tiếng Việt, menu trái, thanh tài khoản, tab (Hồ sơ – Quá trình – Bảng lương). **Hệ màu (Đợt U, phương án A, duyệt 06/12/2026; sửa sau nghiệm thu 06/12/2026 vì tím đậm diện tích lớn quá chói; thay tông navy `#0B2A5B`/`#1E6FD9` cũ):** nền trang trắng, chữ tối `#1a1a1a`; **không còn mảng tím đậm diện tích lớn nào**. **Quy tắc nút (sửa 06/12/2026, thay quy tắc "mỗi màn chỉ một nút cam"):** mọi nút hành động chính/xác nhận (Xem, Lọc, Tìm kiếm, Lưu, Tạo mới, Mở hồ sơ quản lý, Tải lên…) là cam đặc `#ff4f00`, chữ tối `#1a1a1a` 16px, rê chuột/nhấn cam sáng `#ff6a2b`/`#ff7a3d`; nút phụ (Hủy, Quay lại, Đóng, Trang trước/sau, chuyển vai Giảng viên/Chuyên viên): nền trắng, viền và chữ tím đậm `#451d3f`; mục đang chọn: viên tím chữ trắng; nút xóa/nguy hiểm giữ đỏ (không đổi sang cam); nút vô hiệu hóa: xám (`#ebebee`, chữ `#5f5a66`); vòng focus mọi nút: tím đậm 3px (cam không dùng vì chỉ 2,91:1 trên hồng đào). Biến nút của Odoo 19 là `--btn-*` (tiền tố rỗng), không phải `--bs-btn-*`. tím đậm `#451d3f` (rê chuột `#5a2a53`) chỉ dành cho nút phụ, mục/tab/chip đang chọn, viên mục menu đang mở và thanh biểu đồ; **thanh tiêu đề màu hồng đào**: thanh menu Odoo nền `#FFEDE6` (viền dưới `#F3CFC3` + bóng nhẹ, rê chuột `#FFDCCF`, chữ tím đậm); thanh tiêu đề khối trong trang (Quá trình công tác, các khối quá trình, Diễn biến lương…, tiêu đề khối dashboard) nền `#FFF4EF`, viền `#F3CFC3`, chữ tím đậm `#451d3f`, vạch cam `#ff4f00` dày 3px bên trái; dải đầu hồ sơ nền trắng viền dưới mảnh chữ tối, nút Giảng viên/Chuyên viên là nút phụ viền tím; nút điều hướng bên trái: mục đang chọn là viên tím chữ trắng, mục còn lại nền trắng chữ tím; trạng thái: xanh = hiệu lực, hổ phách = chờ, đỏ = hủy/kỷ luật, xám = đã thay thế/kết thúc. Mọi biến màu khai báo ở **một file** `dev_addons/edu_hr/static/src/css/edu_hr_theme.css`, bọc trong lớp `.eh` (gắn ở gốc các màn hình edu_hr); không dùng cam làm màu chữ nhỏ trên nền trắng. Thanh menu Odoo (nền `#FFEDE6`, mục đang mở là viên `#451d3f` chữ trắng; Odoo 19 chỉ đánh dấu mục đang mở bằng lớp `.show`/`aria-expanded`, mục lá không có lớp "đang chọn") nằm trong **một khối** `/* NAVBAR:BEGIN */ … /* NAVBAR:END */` cuối file đó, là một trong hai ngoại lệ ngoài lớp `.eh` (cùng khối BUTTONS). **Cách gỡ thanh menu:** xóa (hoặc đặt trong chú thích) khối này rồi khởi động lại dịch vụ – thanh menu trở về màu chuẩn Odoo, các màn hình edu_hr không đổi; bật lại bằng cách khôi phục khối. **Nút chính chuẩn của Odoo** (`.btn.btn-primary` trong list/form/wizard/dialog của MỌI module, MỌI người dùng giao diện quản trị; chỉ CSS, không sửa view XML, không `-u`; trang đăng nhập/giao diện web công khai nằm ngoài vì dùng bundle khác) đổi sang cam trong **một khối riêng** `/* BUTTONS:BEGIN */ … /* BUTTONS:END */` (ngay trước khối NAVBAR, cùng file); nút phụ, nút nguy hiểm, nút liên kết của Odoo không đổi, cỡ chữ Odoo giữ nguyên (16px chỉ trong màn hình edu_hr). **Cách gỡ nút:** xóa (hoặc đặt trong chú thích) khối BUTTONS rồi khởi động lại dịch vụ – nút chính của Odoo trở về màu chuẩn, các màn hình edu_hr vẫn cam nhờ cầu nối riêng trong lớp `.eh`; hai khối NAVBAR và BUTTONS gỡ độc lập. Tab Quá trình của Trang cá nhân gồm **8 khối riêng** (Quá trình công tác, Diễn biến lương, Lịch sử bản thân, Đào tạo, Bồi dưỡng, Bổ nhiệm, Khen thưởng, Kỷ luật), số bản ghi trên tiêu đề bằng số dòng; số quyết định, trạng thái và tệp nằm trong dòng của từng khối (kiêm nhiệm và điều chuyển đã xác nhận nằm trong khối Quá trình công tác). Trang đăng nhập Google nằm ngoài hệ màu này.

## 2. Quy tắc làm việc (BẮT BUỘC)
1. **Không tự ý triển khai.** Chỉ viết code/sửa file khi người dùng đã duyệt kế hoạch cho đúng đợt. Mặc định phân tích và lập kế hoạch trước.
2. **Khảo sát trước khi code**: đọc mã nguồn thực tế và dẫn đường dẫn file. Không đoán tên model/trường, không khẳng định chức năng đã có khi chưa kiểm tra. Điểm chưa xác minh phải ghi rõ "chưa xác minh".
3. **DB đang dùng (`odoo_education`) chỉ được nâng cấp module khi đủ cả ba điều kiện:**
   1. Trước mỗi lần nâng cấp phải sao lưu **cả database lẫn filestore** vào một thư mục sao lưu **mới**: `pg_dump` ra file dump (định dạng custom `-Fc`, để kiểm được bằng `pg_restore --list`) và sao chép **filestore** của `odoo_education` vào cùng thư mục. Kiểm tra file dump bằng `pg_restore --list` và đối chiếu số tệp, checksum của bản sao filestore. Chỉ nâng cấp khi cả hai kiểm tra thành công.
   2. Test tự động chỉ chạy trên **DB tạm do script tạo** (`run_edu_hr_tests.ps1`, `edu_hr_test*`), **không** chạy trên `odoo_education`.
   3. **Báo cho người dùng trước** khi nâng cấp và chỉ nâng cấp sau khi người dùng đồng ý; đồng ý cho một lần nâng cấp không áp dụng cho lần sau.

   Ngoài việc nâng cấp đã được đồng ý, không sửa dữ liệu `odoo_education`. Thử nghiệm khác (ví dụ diễn tập migration) dùng **DB bản sao**. Không sửa `odoo.conf` đang chạy – dùng file conf thử nghiệm riêng. `pg_dump` xác thực bằng cấu hình do người dùng tự thiết lập; không đọc, in hay ghi lại mật khẩu (quy tắc 6).
4. **Không gửi email thật** khi thử nghiệm (email mẫu là tên miền thật `@hcmute.edu.vn`); tắt mail và tác vụ tích hợp ngoài trên môi trường thử.
5. **Không sửa core Odoo và OpenEduCat.** Chỉ mở rộng bằng `_inherit` trong module riêng.
6. **Không đọc, in, hoặc ghi lại mật khẩu/khóa** (ví dụ `db_password`, `admin_passwd`, API key). Không đưa chúng vào tài liệu, log, commit hay tin nhắn.
7. Không xóa file nếu chưa được yêu cầu; không để file `.bak` trong thư mục module (dùng git).
8. Thay đổi hành vi so với tài liệu thống nhất → hỏi người dùng trước, rồi cập nhật tài liệu.
9. Báo cáo trung thực: test lỗi thì nói lỗi; bước nào bỏ qua thì nói rõ.

## 3. Cấu trúc dự án (đã kiểm tra)
| Đường dẫn | Nội dung |
|---|---|
| `odoo19\` | Source Odoo 19.0; module chuẩn ở `odoo19\odoo\addons` (có `hr`, `hr_*`; **không** có payroll/hr_contract Enterprise) |
| `openeducat19\` | 13 module OpenEduCat 19.0 (core, admission, timetable, attendance, classroom, exam, fees, library, parent, activity, facility, assignment, erp) |
| `custom_addons\` | `test_addon` (thử nghiệm, nên xóa). `erp_claude_developer` (công cụ AI dev, tạo nhầm) **đã gỡ cài đặt khỏi `odoo_education` và xóa mã ngày 04/12/2026** – xem `STATUS.md` |
| `dev_addons\` | Nơi phát triển: `edu_hr` (module nhân sự) và `edu_hr_openeducat` (cầu nối OpenEduCat) |
| `scripts\` | Chạy test (`run_edu_hr_tests.ps1`), dựng/xóa DB thử, server thử, sao lưu trước nâng cấp (`backup_odoo_education.ps1`) |
| `documentation\` | Tài liệu thiết kế `edu_hr` (xem mục 8) |
| `tests\`, `backups\`, `patch_backups\` | Test rời, bản sao lưu DB/file (nhạy cảm, không commit) |
| `config\` | Rỗng; conf thật nằm ở `C:\Program Files\Odoo 19.0.20261102\server\odoo.conf` |

Môi trường chạy thực tế: Odoo cài ở `C:\Program Files\Odoo 19.0.20261102\server`, log `...\server\odoo.log`, PostgreSQL `localhost:5432`, DB `odoo_education`, cổng 8069. **OpenEduCat đang chạy từ bản copy trong `server\odoo\addons`**; bản `D:\ERP_EDUCATION\openeducat19` đã được đối chiếu hash và giống hệt (0 khác biệt) – khi đổi một bên phải đồng bộ bên kia. `addons_path` thật hiện gồm `server\odoo\addons`, `D:\ERP_EDUCATION\custom_addons` và `D:\ERP_EDUCATION\dev_addons` (xác minh 03/12/2026 qua cấu hình Odoo nạp, không đọc `odoo.conf`). **Trên `odoo_education`, `edu_hr` đã cài bản `19.0.2.13.0`; `edu_hr_openeducat` chưa cài; `openeducat_core` đã cài** (xác minh lại 08/12/2026 bằng `SELECT` chỉ đọc trên `ir_module_module`: `edu_hr` installed `19.0.2.13.0`, `edu_hr_openeducat` uninstalled, `openeducat_core` installed `19.0.1.0`).

## 4. Kiến trúc & quyết định đã chốt
- **Hồ sơ gốc = `hr.employee`** (Odoo 19: `hr.employee` `_inherits hr.version`; `hr.version` giữ lịch sử theo `date_version`: `department_id`, `job_id`, `identification_id`, `sex`, `marital`, `wage`…). Không tạo model hồ sơ riêng.
- **Tách 3 khái niệm độc lập**: (1) loại nhân sự = 2 cờ `is_lecturer` / `is_staff` (≥1; "Cả hai" là nhãn tính), lưu trên hồ sơ kể cả khi chưa có tài khoản; (2) nhóm quyền của `res.users`; (3) trạng thái tài khoản. **Đổi nhóm quyền không đổi loại nhân sự và ngược lại; nút chuyển giao diện Giảng viên↔Chuyên viên không tự đổi quyền.** Chỉ cảnh báo khi role lệch quyền.
  **Ngoại lệ Q2 đã chốt 03/12/2026, đã triển khai ở Đợt E (`19.0.2.12.0`, mã `models/concurrent.py`):** khi một kiêm nhiệm kết thúc, hệ thống tự tắt cờ `is_staff` và gỡ nhóm Chuyên viên, **chỉ khi** cờ đó do chính kiêm nhiệm này bật (đánh dấu trên bản ghi kiêm nhiệm) và không còn kiêm nhiệm nào khác; có nhật ký. Kiêm nhiệm cũ không bao giờ bị tự tắt. Ngoài ngoại lệ này, đổi nhóm quyền và đổi loại nhân sự vẫn độc lập; **quyền theo phạm vi (`edu.hr.scope.grant`) TỰ ĐỘNG theo điều chuyển từ Đợt I4** (`models/scope_auto.py`, chủ dự án chốt 08/12/2026): khi quyết định "Lên chức vụ" được **áp dụng**, chức vụ đến có `permission_hint` thì tự cấp vai tại đơn vị đến từ ngày hiệu lực (`truong_don_vi`→head, `pho_don_vi`→deputy, `thu_ky`→Thư ký khoa chỉ ở Khoa, `ban_giam_hieu`→`rector` nếu tên chức vụ chuẩn hóa đúng "Hiệu trưởng", còn lại `vice_rector`; `khac` không cấp gì; Ban Giám hiệu còn tạo một việc cần làm cho từng Admin kiêm Phụ trách); điều chuyển đổi đơn vị tự **kết thúc** (`date_to` = ngày hiệu lực − 1, không xóa) dòng quyền theo đơn vị mà đơn vị đến **khác** đơn vị được cấp (so đúng đơn vị, kể cả bộ môn con; quyền toàn trường không bị kết thúc); cấp vai tự động mới thì kết thúc các dòng tự động cũ (dòng cấp tay giữ nguyên, chỉ báo); quyết định điều chỉnh/"bị thay thế" kết thúc các dòng tự cấp của quyết định cũ; nghỉ việc/hưu lưu trữ mọi dòng quyền của tài khoản. Không đủ điều kiện hoặc lỗi: **không chặn** điều chuyển, có nhật ký, ghi chú trên hồ sơ và một việc cần làm cho mỗi Admin kiêm Phụ trách. **Kiêm nhiệm không tự cấp quyền**; sửa chức vụ/đơn vị trực tiếp trên hồ sơ (không qua điều chuyển) không đổi quyền, chỉ cảnh báo. Menu "Quyền truy cập hồ sơ" giữ để xem, kiểm tra, xử lý ngoại lệ. Chi tiết: `11_quyen_ho_so_theo_pham_vi.md`.
- **Trạng thái công tác**: Đang công tác / Tạm nghỉ / Đã nghỉ việc / Đã nghỉ hưu – tách khỏi hợp đồng, viên chức, đăng nhập. Nghỉ việc/hưu bắt buộc có **ngày hiệu lực và lý do**, đặt `departure_*` chuẩn của Odoo và lưu trữ (archive) hồ sơ; hồ sơ vẫn tra cứu được. Phân biệt **ngày ghi nhận** và **ngày hiệu lực**.
- **Đơn vị = `hr.department`** + mã đơn vị unique (không phân biệt hoa/thường, chuẩn hóa `strip().upper()`), loại đơn vị (danh mục mở rộng), nhóm hiển thị (Đào tạo/Chức năng/…), đơn vị cha. Khoa suy ra từ cây, không lưu hai giá trị. Gốc xác định bằng "không có cha", không bằng loại. Đơn vị công tác chính = **Bộ môn nếu có, không thì "Mã đơn vị"**; Thư ký khoa thuộc khoa. Ánh xạ `op.department` chỉ qua bảng ánh xạ, **không** đồng bộ tự động hai chiều.
- **Kiêm nhiệm** lưu riêng (`edu.hr.concurrent.post`); **công tác chính** nằm ở `hr.version`.
- **Điều chuyển**: Nháp → Đã xác nhận (chờ hiệu lực) → Đã áp dụng; có Hủy. Áp dụng bằng `employee.create_version({...,'date_version': ngày_hiệu_lực})` (chuẩn Odoo; `current_version_id` = version mới nhất có ngày ≤ hôm nay). Chạy lặp không tạo trùng; xử lý quyết định quá hạn; sửa/hủy quyết định đã áp dụng bằng quyết định điều chỉnh, không xóa lịch sử. Số quyết định là tùy chọn.
- **Quá trình công tác**: giai đoạn trước khi vào trường nhập tay; tại trường hiển thị từ `hr.version` + kiêm nhiệm + liên kết điều chuyển (không nhân đôi dữ liệu); chỉ tách giai đoạn khi thông tin công tác đổi.
- **Ngày hiệu lực** chỉ áp dụng: điều chuyển, kiêm nhiệm, đổi trạng thái. Sửa hồ sơ thường có hiệu lực ngay.
- **8 quá trình** (đúng trường đã thống nhất, mixin chỉ chứa phần thật sự chung): Diễn biến lương (từ ngày, mã ngạch, hệ số lương) · Lịch sử bản thân (từ ngày, đến ngày, cờ ngày ước lượng, nội dung) · Công tác · Đào tạo (ngày nhập học, ngày tốt nghiệp, cờ ngày ước lượng, trình độ) · Bồi dưỡng (thời gian, nội dung, nơi, chứng chỉ) · Bổ nhiệm (số QĐ bắt buộc, từ ngày/đến ngày, đơn vị, chức vụ, hệ số phụ cấp chức vụ, ngày hưởng) · Khen thưởng và Kỷ luật (số QĐ bắt buộc, ngày, hình thức, lý do). Bổ nhiệm/Khen thưởng/Kỷ luật/Điều chuyển/Kiêm nhiệm/Nghỉ việc có file đính kèm tùy chọn bằng `ir.attachment` gốc (≤10 MB; pdf/ảnh/doc/docx/xls/xlsx; kiểm MIME thật; chặn đuôi thực thi) – Đợt D, duyệt 04/12/2026.
- **Bảng lương** chỉ là mẫu dùng chung, nhãn **MINH HỌA**, không gắn dữ liệu thật; chưa làm tính lương, chọn kỳ, in, công bố.
- **Audit log** (`edu.hr.audit.log`): ghi người sửa, thời điểm, nội dung trước/sau cho thay đổi hồ sơ; chỉ người phụ trách xem.
- Phụ thuộc: `edu_hr` chỉ phụ thuộc `hr`, `mail`, `auth_signup`. Tích hợp OpenEduCat tách thành **module cầu nối `edu_hr_openeducat`** (`openeducat_core`); liên kết faculty–employee chỉ qua **`op.faculty.emp_id`**.

## 5. Phân quyền (kiểm soát ở máy chủ, không chỉ ẩn menu)
- Nhóm mới: `group_edu_hr_manager` (Phụ trách nhân sự – cấp riêng, không mặc định cho chuyên viên), `group_edu_hr_lecturer`, `group_edu_hr_staff`. **Không** implied `base.group_system`.
  **Định nghĩa "Phụ trách nhân sự" (chốt 08/12/2026, Đợt I3): quản trị hệ thống kiêm nhóm `group_edu_hr_manager`** (hàm duy nhất `res.users._edu_is_hr_admin()`); không có Phụ trách "thường". Quy tắc thủ tục: chỉ gán nhóm Phụ trách cho Admin (không có chặn kỹ thuật trên form người dùng chuẩn của Odoo). Dashboard toàn trường, sơ đồ tổ chức, quyết định nghỉ việc, xóa mềm đòi định nghĩa đầy đủ; nhập Excel, cấp tài khoản, tải tệp, báo cáo vẫn chỉ cần nhóm. Chi tiết: `03_phan_quyen.md`.
- **Không dùng `openeducat_core.group_op_back_office_admin`** làm quyền nhân sự: nhóm này implied `base.group_system`. Kiểm kê tài khoản đang giữ nhóm OpenEduCat Manager.
- `base.group_user` không có ACL trên `hr.employee`/`hr.version`, nhưng Odoo cho tìm và đọc **trường công khai** qua `hr.employee.public` (override `search_fetch`/`fetch`); trường riêng bị AccessError. Vì vậy **mọi trường mới thêm vào `hr.employee` phải có `groups="hr.group_hr_user"`** (thiếu thì người dùng thường đọc tên cũng lỗi – đã gặp). Hàm nội bộ đọc trường edu_hr bằng `sudo()`. Luôn kiểm thử, không giả định rule "chỉ xem bản thân" giới hạn được mọi quyền sẵn có.
- Trang cá nhân xác định nhân sự từ `env.user` ở server, **không tin `employee_id` từ client**; nếu cần sudo thì chỉ cho đúng bản ghi và **danh sách trường whitelist**.
- Chặn người dùng tự ghi `work_email`, `private_*`, ngân hàng, `barcode`, `pin` qua `res.users` (`HR_WRITABLE_FIELDS` trong `odoo19\odoo\addons\hr\models\res_users.py`).
- Người phụ trách chỉ gán/gỡ nhóm nhân sự trong **whitelist** qua phương thức server; **không** được gán `base.group_system`, `base.group_erp_manager`, nhóm OpenEduCat Manager, hay `group_edu_hr_manager` (chỉ quản trị hệ thống).
- Kiểm tra cả ORM/RPC, `export_data`, tải đính kèm (`/web/content`), `hr.employee.public`. Dữ liệu nhạy cảm (ngân hàng, giấy tờ, lương, kỷ luật, sức khỏe/chiều cao/cân nặng/MST) chỉ bản thân + người phụ trách.
- Không dùng `op.faculty.user_id`/`login` (là *salesperson* của partner) để xác định người đăng nhập.

## 6. Nhập Excel & tài khoản
Luồng: **Nhập đơn vị → tải Excel nhân sự → xem trước & kiểm tra → xác nhận lưu hồ sơ → (Đợt 2) chọn người cấp tài khoản → gửi lời mời.**
- Khóa đối chiếu chính: **mã nhân sự**; email kiểm tra bổ sung. Mã và email trỏ hai người khác nhau → báo **xung đột**, không tự gộp.
- Xem trước phân loại: Tạo mới / Cập nhật (hiện giá trị cũ→mới) / Không thay đổi / Lỗi / Xung đột; bước xem trước **không ghi** vào bảng nghiệp vụ.
- Ô trống khi cập nhật = **giữ dữ liệu cũ**; muốn xóa phải chỉ định rõ (ký hiệu đề xuất `[XOA]`, chờ xác nhận).
- Nhập lại không tạo trùng, **không tạo/đặt lại mật khẩu**, không tự đổi login. Không tự liên kết user có sẵn chỉ vì trùng email.
- Mã nhân sự đọc dạng **văn bản** (giữ số 0 đầu như `0760`); ngày sinh `dd/mm/yyyy` phân tích tường minh; chuẩn hóa email lowercase.
- Excel nhân sự có 3 cột đơn vị (Mã đơn vị/Khoa/Bộ môn): lưu đơn vị cụ thể nhất, báo lỗi nếu Khoa/Mã đơn vị không khớp cây.
- Người **Tạm nghỉ/Đã nghỉ việc** không được cấp tài khoản mời. Ngày hiệu lực trạng thái ở Đợt 1 chỉ nhận ≤ hôm nay.
- Nhập bổ sung trên Odoo (form) và Excel dùng **chung một bộ kiểm tra**.
- Cấp tài khoản (Đợt 2): login = email công việc; mật khẩu ngẫu nhiên; mời đặt mật khẩu qua `res.users.action_reset_password` (`auth_signup`); đổi email đăng nhập là hành động riêng, có kiểm tra và ghi log. SMTP trên bản cài thực tế có dấu hiệu lỗi kết nối – cần xác minh trước.

## 7. Lộ trình theo đợt (chỉ làm đúng đợt được duyệt)
- **Đợt 0–4 đã triển khai** (số test và trạng thái từng hạng mục: xem `STATUS.md`): Đợt 0 DB thử `edu_hr_test*`; Đợt 1 danh mục đơn vị, hồ sơ, mã/loại nhân sự, trạng thái, quyền, nhập Excel, audit log; Đợt 2 cấp tài khoản, Trang cá nhân OWL, bảng lương mẫu; Đợt 3 8 quá trình, kiêm nhiệm, điều chuyển, nghỉ việc/hưu; Đợt 4 báo cáo PDF và cầu nối OpenEduCat. Sau đó thêm đăng nhập Google, quyền theo phạm vi, sơ đồ tổ chức (chưa nghiệm thu đầy đủ, xem `09_ton_dog_dot2_dot3.md`).
- **Kế hoạch hoàn thiện (duyệt 03/12/2026, đối chiếu `thiet_ke_module_nhan_su.docx`)**: chỉ làm đúng đợt được duyệt. **A** chốt nền (commit mốc, hồi quy, kiểm tra sao lưu); **B** danh mục Chức vụ, ràng buộc cây đơn vị, CCCD duy nhất, ẩn MST; **C** xóa mềm tách khỏi nghỉ việc, trạng thái tài khoản Active/Inactive/Disable, nhật ký `hr.version`; **D** quá trình theo ngày đầy đủ, số quyết định bắt buộc, file đính kèm; **E** điều chuyển/kiêm nhiệm đủ trường (gồm ngoại lệ Q2 ở §4); **F** phân quyền theo phạm vi đầy đủ (Thư ký khoa, Trưởng/phó, Ban Giám hiệu chỉ đọc + nhập quyết định), chia **F1** (ma trận quyền, RPC quá trình, bảo vệ, cảnh báo) và **F2** (file tải lên/xuống theo phạm vi), mỗi phần xin đồng ý nâng cấp riêng (duyệt 05/12/2026); **G** dashboard thống kê; **H** vận hành (Google đầu-cuối, Excel 4 sheet, i18n, SMTP). Mỗi đợt B–E có diễn tập migration trên DB bản sao (khôi phục đúng một lần rồi xóa; filestore chỉ khôi phục vào thư mục mang tên DB thử, không bao giờ vào thư mục của `odoo_education`).
- Nghiệm thu đầu tiên: nhập thử 5–10 hồ sơ trên DB thử nghiệm; nhập lại không trùng; đơn vị/loại/trạng thái đúng; quyền được kiểm chứng (phân biệt *search trả danh sách đã lọc* với *đọc trực tiếp bị từ chối*).

## 8. Tài liệu căn cứ và tiến độ
- Tiến độ thực tế (đã kiểm chứng): `STATUS.md` ở gốc dự án — **đọc trước khi làm tiếp, và cập nhật sau mỗi bước**.
- Tài liệu thiết kế: `documentation\edu_hr\` (`00_README` … `12_so_do_to_chuc`, và `thiet_ke_module_nhan_su.docx` với DFD/ERD/RD ngày 02/12/2026). Đây là căn cứ; mâu thuẫn thì hỏi người dùng rồi cập nhật tài liệu.
- Mã đã triển khai trong `dev_addons\edu_hr` và `dev_addons\edu_hr_openeducat`; số test và trạng thái hiện hành chỉ lấy từ `STATUS.md`.

### Lệnh thường dùng (PowerShell, thư mục `D:\ERP_EDUCATION`)
```powershell
.\scripts\run_edu_hr_tests.ps1 -Bridge                    # test edu_hr + cầu nối trên DB sạch tạm (tự xóa)
.\scripts\run_edu_hr_tests.ps1                            # chỉ edu_hr
.\scripts\start_edu_hr_test_server.ps1                    # mở http://localhost:8070 (nghiệm thu)
.\scripts\reset_edu_hr_test_db.ps1                        # dựng lại DB thử sạch (dừng server thử trước)
.\scripts\backup_odoo_education.ps1 -DryRun               # kiểm tra điều kiện sao lưu, KHÔNG sao lưu
.\scripts\backup_odoo_education.ps1 -RequireStopped -VerifyAttachments   # sao lưu thật trước nâng cấp (§2.3)
```
Các script test/DB thử chỉ chạy trên DB `edu_hr_test*`, server thử chỉ nghe `127.0.0.1`, không chạy tác vụ nền. Ngoại lệ duy nhất: `backup_odoo_education.ps1` chỉ **đọc** `odoo_education` (dump, `SELECT`) để sao lưu; chạy khi không có phiên đăng nhập nào khác. Nó dùng `--no-password` với `pgpass.conf` của người dùng; `pgpass` khớp theo chữ (host `localhost`, DB `odoo_education`; không khớp `127.0.0.1` hay DB `postgres`). Script xóa DB thử `scripts\drop_edu_hr_test_db.py` chỉ nhận tên bắt đầu `edu_hr_test`. File `.ps1` phải lưu **UTF-8 có BOM** (Windows PowerShell 5.1 hiểu sai tiếng Việt nếu không có BOM). Khi chạy Python của Odoo cần `PYTHONUTF8=1` hoặc `-X utf8`.

Câu hỏi còn mở: nội dung Sơ yếu lý lịch (chờ ảnh ghi chú); Excel đơn vị đầy đủ từ dòng 21 và file `.xlsx` nhân sự gốc; Tạm nghỉ có bắt buộc ngày/lý do; trường riêng của Chuyên viên; quy tắc sinh mã (đề xuất tiếp nối 4 chữ số); ai xem dữ liệu sức khỏe/MST.

## 9. Quy ước mã nguồn Odoo 19
- Module: `__manifest__.py` đủ `name`, `version` (`19.0.x.y.z`), `author`, `license` (LGPL-3), `depends`, `data`, `assets`. File lưu **UTF-8**; không để `.bak`.
- Cấu trúc: `models/`, `views/`, `security/` (`ir.model.access.csv`, groups, `ir.rule`), `data/`, `wizard/`, `static/src/{js,xml,scss}`, `i18n/vi.po`, `tests/`.
- Odoo 19: dùng `models.Constraint` cho ràng buộc SQL, `group_ids` (không `groups_id`) và `res.groups.privilege` khi khai báo nhóm; tham chiếu cách làm trong `odoo19\odoo\addons\hr\`.
- Mỗi model mới: ACL + `ir.rule` + test phân quyền. Trường nhạy cảm khai báo `groups=`.
- Kiểm thử: `TransactionCase`/`HttpCase`, ví dụ `odoo-bin -d <db_thử_nghiệm> -i edu_hr --test-enable --test-tags /edu_hr --stop-after-init` (dùng Python và đường dẫn của bản Odoo đã cài).
- Mọi chuỗi giao diện tiếng Việt; dùng `_()` cho văn bản dịch.
- Commit chỉ khi người dùng yêu cầu; không commit `backups\`, `*.dump`, `*.zip`, `odoo.conf*`, file chứa bí mật.

## 10. Việc cần lưu ý về hạ tầng (đã phát hiện)
- Mật khẩu DB nằm plaintext trong `backups\odoo.conf.backup` (không nhắc lại giá trị) – khuyến nghị đổi mật khẩu và đưa bản sao lưu ra ngoài thư mục dự án.
- Cấu hình thật (xác minh 03/12/2026): đã `list_db=False`, `dbfilter=^odoo_education$`; **còn `http_interface=0.0.0.0`** – cần siết khi đưa vào dùng thật. Vì `list_db=False`, mọi hàm quản lý DB của Odoo (kể cả xóa DB thử) bị chặn nếu script không bật `list_db` trong tiến trình của nó.
- Mỗi thư mục sao lưu cũ trong `D:\ERP_EDUCATION_BACKUPS\odoo_education\` chứa một bản sao `odoo.conf` (có mật khẩu DB). Không mở và không xử lý theo yêu cầu của người dùng; script sao lưu mới **không** sao chép tệp này.
- Thư mục dự án đã là git repo (`master`; làm việc trên nhánh `hoan-thien-edu-hr`). `.gitignore` đã loại `backups/`, `*.dump`, `*.zip`, `odoo.conf*`, `*.conf`, `.env*`, `*.log`, `*.bak*`, `__pycache__/`.