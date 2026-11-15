# CLAUDE.md – ERP Education (Odoo 19 + OpenEduCat) – Module Nhân sự `edu_hr`

Hướng dẫn cho Claude Code khi làm việc trong dự án này. Trả lời và viết tài liệu bằng **tiếng Việt**; giải thích từng bước, phù hợp **Windows + VS Code** (PowerShell/Git Bash). Mã nguồn, tên model/trường dùng tiếng Anh; nhãn giao diện dùng tiếng Việt.

## 1. Mục tiêu
Xây dựng module **Nhân sự hoàn chỉnh** cho trường đại học, chạy trên Odoo 19 Community + OpenEduCat, gồm hai khu vực:
- **Quản lý nhân sự**: người phụ trách xem/thêm/nhập Excel/cập nhật hồ sơ toàn trường; quản lý quá trình, điều chuyển, kiêm nhiệm.
- **Trang cá nhân**: giảng viên/chuyên viên xem hồ sơ, quá trình, bảng lương mẫu của mình; đổi mật khẩu.

Giao diện: backend OWL client action, tiếng Việt, tông xanh navy `#0B2A5B` / xanh dương `#1E6FD9`, menu trái, thanh tài khoản, tab (Hồ sơ – Quá trình – Bảng lương).

## 2. Quy tắc làm việc (BẮT BUỘC)
1. **Không tự ý triển khai.** Chỉ viết code/sửa file khi người dùng đã duyệt kế hoạch cho đúng đợt. Mặc định phân tích và lập kế hoạch trước.
2. **Khảo sát trước khi code**: đọc mã nguồn thực tế và dẫn đường dẫn file. Không đoán tên model/trường, không khẳng định chức năng đã có khi chưa kiểm tra. Điểm chưa xác minh phải ghi rõ "chưa xác minh".
3. **Không chạm DB đang dùng** (`odoo_education`). Mọi thử nghiệm trên **DB bản sao**; sao lưu trước khi cài/nâng cấp module. Không sửa `odoo.conf` đang chạy – dùng file conf thử nghiệm riêng.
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
| `custom_addons\` | `erp_claude_developer` (công cụ AI dev – chỉ dùng ở DB dev), `test_addon` (thử nghiệm, nên xóa) |
| `dev_addons\` | Nơi phát triển `edu_hr` (đang rỗng) |
| `documentation\` | Tài liệu thiết kế `edu_hr` (xem mục 8) |
| `tests\`, `backups\`, `patch_backups\` | Test rời, bản sao lưu DB/file (nhạy cảm, không commit) |
| `config\` | Rỗng; conf thật nằm ở `C:\Program Files\Odoo 19.0.20261102\server\odoo.conf` |

Môi trường chạy thực tế: Odoo cài ở `C:\Program Files\Odoo 19.0.20261102\server`, log `...\server\odoo.log`, PostgreSQL `localhost:5432`, DB `odoo_education`, cổng 8069. **OpenEduCat đang chạy từ bản copy trong `server\odoo\addons`**; bản `D:\ERP_EDUCATION\openeducat19` đã được đối chiếu hash và giống hệt (0 khác biệt) – khi đổi một bên phải đồng bộ bên kia. `addons_path` thật hiện gồm `server\odoo\addons` và `D:\ERP_EDUCATION\custom_addons` (chưa có `dev_addons`).

## 4. Kiến trúc & quyết định đã chốt
- **Hồ sơ gốc = `hr.employee`** (Odoo 19: `hr.employee` `_inherits hr.version`; `hr.version` giữ lịch sử theo `date_version`: `department_id`, `job_id`, `identification_id`, `sex`, `marital`, `wage`…). Không tạo model hồ sơ riêng.
- **Tách 3 khái niệm độc lập**: (1) loại nhân sự = 2 cờ `is_lecturer` / `is_staff` (≥1; "Cả hai" là nhãn tính), lưu trên hồ sơ kể cả khi chưa có tài khoản; (2) nhóm quyền của `res.users`; (3) trạng thái tài khoản. **Đổi nhóm quyền không đổi loại nhân sự và ngược lại; kiêm nhiệm và nút chuyển giao diện Giảng viên↔Chuyên viên không tự đổi quyền.** Chỉ cảnh báo khi role lệch quyền.
- **Trạng thái công tác**: Đang công tác / Tạm nghỉ / Đã nghỉ việc / Đã nghỉ hưu – tách khỏi hợp đồng, viên chức, đăng nhập. Nghỉ việc/hưu bắt buộc có **ngày hiệu lực và lý do**, đặt `departure_*` chuẩn của Odoo và lưu trữ (archive) hồ sơ; hồ sơ vẫn tra cứu được. Phân biệt **ngày ghi nhận** và **ngày hiệu lực**.
- **Đơn vị = `hr.department`** + mã đơn vị unique (không phân biệt hoa/thường, chuẩn hóa `strip().upper()`), loại đơn vị (danh mục mở rộng), nhóm hiển thị (Đào tạo/Chức năng/…), đơn vị cha. Khoa suy ra từ cây, không lưu hai giá trị. Gốc xác định bằng "không có cha", không bằng loại. Đơn vị công tác chính = **Bộ môn nếu có, không thì "Mã đơn vị"**; Thư ký khoa thuộc khoa. Ánh xạ `op.department` chỉ qua bảng ánh xạ, **không** đồng bộ tự động hai chiều.
- **Kiêm nhiệm** lưu riêng (`edu.hr.concurrent.post`); **công tác chính** nằm ở `hr.version`.
- **Điều chuyển**: Nháp → Đã xác nhận (chờ hiệu lực) → Đã áp dụng; có Hủy. Áp dụng bằng `employee.create_version({...,'date_version': ngày_hiệu_lực})` (chuẩn Odoo; `current_version_id` = version mới nhất có ngày ≤ hôm nay). Chạy lặp không tạo trùng; xử lý quyết định quá hạn; sửa/hủy quyết định đã áp dụng bằng quyết định điều chỉnh, không xóa lịch sử. Số quyết định là tùy chọn.
- **Quá trình công tác**: giai đoạn trước khi vào trường nhập tay; tại trường hiển thị từ `hr.version` + kiêm nhiệm + liên kết điều chuyển (không nhân đôi dữ liệu); chỉ tách giai đoạn khi thông tin công tác đổi.
- **Ngày hiệu lực** chỉ áp dụng: điều chuyển, kiêm nhiệm, đổi trạng thái. Sửa hồ sơ thường có hiệu lực ngay.
- **8 quá trình** (đúng trường đã thống nhất, mixin chỉ chứa phần thật sự chung): Diễn biến lương (từ ngày, mã ngạch, hệ số lương) · Lịch sử bản thân (từ năm, đến năm, nội dung) · Công tác · Đào tạo (năm nhập học, năm tốt nghiệp, trình độ) · Bồi dưỡng (thời gian, nội dung, nơi, chứng chỉ) · Bổ nhiệm (số QĐ, thời gian, chức vụ, hệ số phụ cấp chức vụ, ngày hưởng) · Khen thưởng và Kỷ luật (số QĐ, ngày, hình thức, lý do).
- **Bảng lương** chỉ là mẫu dùng chung, nhãn **MINH HỌA**, không gắn dữ liệu thật; chưa làm tính lương, chọn kỳ, in, công bố.
- **Audit log** (`edu.hr.audit.log`): ghi người sửa, thời điểm, nội dung trước/sau cho thay đổi hồ sơ; chỉ người phụ trách xem.
- Phụ thuộc: `edu_hr` chỉ phụ thuộc `hr`, `mail`, `auth_signup`. Tích hợp OpenEduCat tách thành **module cầu nối `edu_hr_openeducat`** (`openeducat_core`); liên kết faculty–employee chỉ qua **`op.faculty.emp_id`**.

## 5. Phân quyền (kiểm soát ở máy chủ, không chỉ ẩn menu)
- Nhóm mới: `group_edu_hr_manager` (Phụ trách nhân sự – cấp riêng, không mặc định cho chuyên viên), `group_edu_hr_lecturer`, `group_edu_hr_staff`. **Không** implied `base.group_system`.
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
- **Đợt 0** (xong): DB thử riêng `edu_hr_test*` tạo bằng chính odoo-bin (không sửa `odoo.conf`, `dev_addons` truyền qua `--addons-path`), git đã khởi tạo.
- **Đợt 1** (xong, 58 test đạt; chờ bạn nghiệm thu giao diện): danh mục đơn vị, hồ sơ, mã nhân sự, loại nhân sự, trạng thái, quyền, nhập Excel, audit log. *Không* tạo `res.users`, không gửi mail, không cron, giao diện là list/form/search chuẩn (chưa OWL).
- **Đợt 2**: liên kết/cấp tài khoản, trang cá nhân, đổi mật khẩu, bảng lương mẫu, module cầu nối OpenEduCat.
- **Đợt 3**: 8 quá trình, kiêm nhiệm, điều chuyển + engine hiệu lực, báo cáo, hồ sơ nghỉ việc/hưu.
- Nghiệm thu đầu tiên: nhập thử 5–10 hồ sơ trên DB thử nghiệm; nhập lại không trùng; đơn vị/loại/trạng thái đúng; quyền được kiểm chứng (phân biệt *search trả danh sách đã lọc* với *đọc trực tiếp bị từ chối*).

## 8. Tài liệu căn cứ và tiến độ
- Tiến độ thực tế (đã kiểm chứng): `STATUS.md` ở gốc dự án — **đọc trước khi làm tiếp, và cập nhật sau mỗi bước**.
- Tài liệu thiết kế: `documentation\edu_hr\` (`00_README` … `06_cau_hoi_mo`). Đây là căn cứ; mâu thuẫn thì hỏi người dùng rồi cập nhật tài liệu.
- Đợt 1 đã triển khai trong `dev_addons\edu_hr` (58 test đạt). Đợt 2–3 chưa làm.

### Lệnh thường dùng (PowerShell, thư mục `D:\ERP_EDUCATION`)
```powershell
.\scripts\run_edu_hr_tests.ps1                            # chạy test trên DB edu_hr_test
.\scripts\run_edu_hr_tests.ps1 -Database edu_hr_test_oe   # DB có OpenEduCat
.\scripts\start_edu_hr_test_server.ps1                    # mở http://localhost:8070 (nghiệm thu)
.\scripts\reset_edu_hr_test_db.ps1                        # dựng lại DB thử sạch (dừng server thử trước)
```
Các script chỉ chạy trên DB `edu_hr_test*`, server thử chỉ nghe `127.0.0.1`, không chạy tác vụ nền. File `.ps1` phải lưu **UTF-8 có BOM** (Windows PowerShell 5.1 hiểu sai tiếng Việt nếu không có BOM). Khi chạy Python của Odoo cần `PYTHONUTF8=1` hoặc `-X utf8`.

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
- `list_db=True`, `dbfilter` rỗng, `http_interface=0.0.0.0` ở conf thật – cần siết khi đưa vào dùng thật.
- Thư mục dự án chưa là git repo; `erp_claude_developer` có nhiều `.bak*` và chỉ nên cài ở DB dev (module có khả năng đọc/ghi mã nguồn).
