# Kế hoạch hoàn thiện `edu_hr` theo đợt A–H

Lập ngày 03/12/2026 từ việc đối chiếu `thiet_ke_module_nhan_su.docx` (mục 2–9, 33 quyết định đã chốt) với mã `19.0.2.8.2`, `STATUS.md`, `09_ton_dog_dot2_dot3.md`. Người dùng đã duyệt. Tiến độ thực tế chỉ lấy từ `STATUS.md`.

Nhãn: **[Code]** đã đọc trong mã · **[TK]** tài liệu thiết kế · **[ND]** quyết định của người dùng · **[Call]** lựa chọn của người lập kế hoạch, có thể chỉnh.
Ảnh DFD/ERD (17 ảnh trong docx) chưa được xem; kế hoạch dựa trên phần chữ, bảng RD và bảng đối chiếu mục 9.

**Trạng thái:** Đợt A **đã xong** (03/12/2026, kết quả ở `STATUS.md`). Đợt B **đã viết mã, test đạt trên DB tạm và đã diễn tập migration** (03/12/2026; **đã nâng cấp `odoo_education` 2.8.2 → 2.9.0 lúc 17:17 ngày 03/12/2026** sau khi người dùng đồng ý và có sao lưu yên tĩnh `2026-12-03_171536`; kết quả ở `STATUS.md`). Đợt C **đã hoàn tất** (04/12/2026): mã và test đạt trên DB tạm, diễn tập migration trên bản sao ba lần (hai lần từ sao lưu 03/12, một lần từ sao lưu yên tĩnh `2026-12-04_135314`), **đã nâng cấp `odoo_education` 2.9.0 → 2.10.0** sau khi người dùng đồng ý; đã kiểm sau khởi động lại (HTTP 200, log không lỗi `edu_hr`, số liệu DB) và người dùng tự xác nhận trên giao diện; kết quả ở `STATUS.md`. Đợt D **đã hoàn tất** (04/12/2026): 274 test đạt, diễn tập migration 2 lần, **đã nâng cấp `odoo_education` 2.10.0 → 2.11.0** sau khi người dùng đồng ý (sao lưu yên tĩnh `2026-12-04_154058`; kết quả ở `STATUS.md`). Đợt E **đã hoàn tất** (đã nâng cấp `odoo_education` 2.12.0, 04/12/2026). Đợt F **đã hoàn tất** (F1 đã nâng cấp `odoo_education` 2.13.0, F2 đã nạp bằng khởi động lại); Đợt G **đã hoàn tất** (duyệt 05/12/2026, xem "Đợt G – Quyết định đã duyệt"; **đã nạp vào dịch vụ thật 06/12/2026 01:26 giờ Bangkok** theo `STATUS.md`, khớp `odoo.log` 18:26:41 UTC 05/12); Đợt H **đã bắt đầu**: H1, H2, H3, H4, H5a, H7 đã xong và **đã nạp vào dịch vụ thật** (giờ nạp từng mục: `STATUS.md`, đối chiếu giờ commit với giờ khởi động trong `odoo.log`; H5a nạp 08/12/2026 01:15), phần còn lại của Đợt H là các mục chưa làm trong mục "Đợt H" bên dưới (Excel 4 sheet, `vi.po`, SMTP, các tab Trang cá nhân B2-2..B2-5, nghiệm thu Dashboard BGH, việc cần `-u` như ẩn nút Xóa); Đợt I1 và I5 (08/12/2026) **mã xong, chưa nạp vào dịch vụ thật**; chỉ làm đúng đợt được duyệt.

## Bối cảnh

Thiết kế mục 9 đúng với mã ở phần lớn các dòng. Khoảng cách thật còn lại: thiếu danh mục **Chức vụ**; quá trình lưu năm thay vì ngày; không có file đính kèm; xóa mềm đang dùng chung `active` với nghỉ việc; điều chuyển/kiêm nhiệm thiếu loại "lên chức vụ", chức vụ FK và trạng thái chờ hiệu lực; Trưởng/phó chỉ sửa 7 trường chữ; chưa có vai **Thư ký khoa**; dashboard mới có 4 con số tổng; `tax_code` vẫn hiện ở form và import trái quyết định "ẩn".

Hệ thống đã chạy trên `odoo_education` (cổng `8069`, `edu_hr` `19.0.2.8.2`). Theo CLAUDE.md §2.3, mỗi đợt đi theo trình tự: viết mã và chạy test trên DB tạm của script → báo kết quả và **chờ người dùng đồng ý** → sao lưu mới (`pg_dump -Fc` + `pg_restore --list` + filestore có đối chiếu) → nâng cấp `odoo_education` → kiểm tra chỉ đọc.

## Quyết định đã chốt [ND]

| # | Điểm | Chốt |
|---|---|---|
| Q1 | Ban Giám hiệu | Chỉ đọc toàn trường + **nhập quyết định** (Bổ nhiệm/Khen thưởng/Kỷ luật kèm file). Không sửa hồ sơ cá nhân, không xóa, không phân quyền |
| Q2 | Hết kiêm nhiệm | Tự tắt cờ `is_staff` + gỡ nhóm Chuyên viên, **chỉ khi** cờ do chính kiêm nhiệm đó bật; có nhật ký. Đã ghi ở CLAUDE.md §4 (chưa triển khai, thuộc Đợt E) |
| Q3 | Năm → ngày | Đổi sang `Date`; dữ liệu cũ: từ = 01/01, đến = 31/12, kèm cờ **ngày ước lượng**; giữ cột năm cũ 1 phiên bản |
| Q4 | Trạng thái tài khoản | 3 mức lưu riêng: Active / Inactive (tạm khóa, Admin mở lại) / Disable (vô hiệu vĩnh viễn, tự đặt khi nghỉ việc/hưu) |
| Q5 | Nâng cấp `odoo_education` | Được phép nâng cấp trực tiếp với 3 điều kiện ở CLAUDE.md §2.3 (sao lưu DB + filestore có kiểm tra; test chỉ trên DB tạm; báo trước và chờ đồng ý, mỗi lần một lần đồng ý) |
| Q6 | Đợt A | Không khôi phục vào `edu_hr_test_copy`; thay bằng kiểm tra file sao lưu mới nhất |
| Q7 | Filestore | Mỗi lần sao lưu trước nâng cấp **phải kèm filestore** |
| Q8 | Diễn tập migration (đợt B–E) | Mỗi lần **chỉ khôi phục một lần** vào DB thử, xong **xóa DB đó**. Filestore chỉ khôi phục vào thư mục mang tên DB thử, không bao giờ vào thư mục của `odoo_education`. Thử lệnh xóa trên DB vừa tạo trước khi dùng thật (đã làm ở Đợt A) |
| Q9 | Xác thực `pg_dump` | Người dùng tự thiết lập `pgpass.conf`; script dùng `--no-password`, không đọc/in mật khẩu |
| Q10 | Bản sao cũ trong thư mục sao lưu | Không xử lý các bản sao lưu cũ và không mở `odoo.conf` trong chúng |

## Nguyên tắc chung cho mọi đợt

- Mỗi đợt tăng `version` trong `__manifest__.py` (19.0.2.9.0, 2.10.0…), có `migrations/<version>/{pre,post}-migrate.py` **idempotent**, chạy lặp không đổi kết quả.
- Trường mới trên `hr.employee`: bắt buộc `groups="hr.group_hr_user"` (CLAUDE.md §5). Model mới: ACL + `ir.rule` + test phân quyền.
- Thêm file test mới vào `tests/__init__.py`. Chạy `.\scripts\run_edu_hr_tests.ps1 -Bridge` (DB sạch tạm, tự xóa). **Mốc chuẩn hiện tại (sau Đợt C): 212 test, 0 lỗi** (xem `STATUS.md`; lỗi đã biết `test_link_rechecks_employee_and_email` đã sửa ở Đợt C).
- Trình tự nâng cấp `odoo_education` mỗi đợt: (1) test trên DB tạm → (2) báo kết quả, xin đồng ý → (3) chạy `scripts\backup_odoo_education.ps1 -RequireStopped -VerifyAttachments` khi không có phiên đăng nhập nào khác → (4) nâng cấp riêng `edu_hr` → (5) kiểm tra chỉ đọc → (6) cập nhật `STATUS.md`. Không chạy test tự động trên `odoo_education`.
- Diễn tập migration chỉ cho các đợt **đổi dữ liệu cũ** (B, C, D, E). Mỗi lần: khôi phục sao lưu **đúng một lần** thành DB `edu_hr_test_copy` (kèm bản sao filestore vào thư mục cùng tên DB nếu đợt đó đụng đính kèm), tắt mail và cron (`--max-cron-threads=0`, không SMTP), nâng cấp, so số liệu trước/sau, chạy migration 2 lần, rồi **xóa DB** bằng `scripts\drop_edu_hr_test_db.py edu_hr_test_copy` (chỉ xóa tên bắt đầu `edu_hr_test`; xóa cả filestore của DB đó). Muốn thử lại thì khôi phục lại từ đầu. Cần `pgpass.conf` có dòng cho DB thử (pgpass khớp theo chữ). Khả năng khôi phục thật (X-7) chưa được kiểm cho tới đợt B.
- Sau mỗi đợt cập nhật: `STATUS.md`, tài liệu trong `documentation/edu_hr/`, bảng mục 9 của docx (sau khi người dùng duyệt). Chỉ commit khi người dùng cho phép (đã cho phép commit theo mốc trên nhánh `hoan-thien-edu-hr`).

---

## Đợt A – Chốt nền (ĐÃ XONG 03/12/2026)

Không đổi chức năng. Kết quả thật xem `STATUS.md` mục "Đợt A": hồi quy 137 test (136 đạt, 1 lỗi đã biết), sửa script xóa DB thử và `--db-filter` khi chạy test, thêm `scripts\backup_odoo_education.ps1` (mới chạy `-DryRun`), kiểm tra sao lưu `2026-11-29_103500` ở mức danh mục, cập nhật CLAUDE.md. **Chưa** sao lưu thật, **chưa** nâng cấp, **chưa** khôi phục thử.

## Đợt B – Danh mục Chức vụ và ràng buộc dữ liệu nền (P1)

**Mục tiêu:** có `CHUC_VU` (kèm `nhom_quyen` gợi ý), ràng buộc cây đơn vị, CCCD duy nhất, ẩn MST.

- **File sửa/tạo:**
  - `models/catalog.py` hoặc `models/position.py` mới (`edu.hr.position`: `name` duy nhất theo `EduHrCatalogMixin`, `permission_hint` ∈ ban_giam_hieu/truong_don_vi/pho_don_vi/thu_ky/khac, mặc định khac — **đã đổi từ 4 sang 5 giá trị theo yêu cầu 03/12/2026**, tách `truong_pho` thành `truong_don_vi` và `pho_don_vi`); `models/__init__.py`, `security/ir.model.access.csv`, `views/catalog_views.xml`, `views/menus.xml`.
  - `models/hr_employee.py`: thêm `position_id`; `models/concurrent.py`, `models/process.py` (`EduHrAppointment`): thêm `position_id`. Giữ `position_title` chỉ đọc, đánh dấu cũ.
  - `models/hr_department.py`: `@api.constrains` — chỉ bộ môn có cha, cha phải là đơn vị `is_faculty`; phòng/trung tâm/BGH không có cha [TK mục 3].
  - `models/hr_employee.py`: ràng buộc CCCD duy nhất giữa các hồ sơ (CCCD nằm trên `hr.version.identification_id`, nên là `@api.constrains` Python, không phải SQL). Thay vòng lặp toàn bảng trong `_check_edu_work_email` (dòng 113–125) bằng một truy vấn `=ilike`.
  - Ẩn `tax_code`: `views/hr_employee_views.xml:52`, `wizard/import_utils.py:48`, `wizard/import_wizard.py:33`, `tools/generate_samples.py`; che giá trị CCCD/MST trong `edu.hr.audit.log` [Call].
  - `models/organization_chart.py:73-84` đang nhận Trưởng/Phó/Thư ký bằng regex trên chữ `position_title`; đổi sang dùng `position_id.permission_hint`, regex còn làm dự phòng.
- **Migration** (`migrations/19.0.2.9.0/post-migrate.py`): tạo `edu.hr.position` từ các giá trị `position_title` hiện có (chuẩn hóa `strip`, không phân biệt hoa/thường, **không tự suy** `permission_hint`; mặc định khac), gán `position_id` cho hồ sơ, kiêm nhiệm, bổ nhiệm. Ghi log danh sách: bộ môn sai cha, CCCD trùng, email trùng. **Không tự sửa** dữ liệu sai.
- **Test:** `test_position.py` mới (duy nhất không phân biệt hoa/thường, nhóm quyền chỉ gợi ý, không cấp quyền); `test_units.py` (cây khoa → bộ môn, từ chối bộ môn có cha không phải khoa); `test_employee.py` (CCCD trùng/rỗng); `test_import_staff.py` (cột MST bị bỏ qua, có cảnh báo); `test_security.py` (`tax_code` không còn trên form, vẫn không đọc được qua `hr.employee.public`); migration idempotent (chạy 2 lần).
- **Rủi ro:** dữ liệu cũ vi phạm ràng buộc mới (constraint Python chỉ chặn lúc ghi, không phá hàng cũ, nhưng chặn sửa hàng đó cho đến khi sửa dữ liệu). Chuẩn hóa `position_title` có thể gộp nhầm hai chức vụ khác nhau. File Excel mẫu cũ còn cột MST.

### Kết quả thực hiện Đợt B (03/12/2026, `edu_hr` 19.0.2.9.0)

- **Đã làm:** `edu.hr.position` (tên duy nhất không phân biệt hoa/thường; `permission_hint` mặc định `khac`, chỉ gợi ý; 5 giá trị `ban_giam_hieu`, `truong_don_vi`, `pho_don_vi`, `thu_ky`, `khac`; sơ đồ tổ chức nhận `truong_don_vi` và `pho_don_vi` **như nhau**, vẫn phân biệt trưởng/phó theo chữ của chức vụ như trước, không đổi quyền thật); `position_id` trên hồ sơ, kiêm nhiệm, bổ nhiệm, `position_title` giữ làm chữ cũ và **đồng bộ hai chiều** (có danh mục → chữ lấy theo danh mục; ghi chữ khớp danh mục → gán `position_id`, không khớp → bỏ liên kết, giữ chữ; nhờ vậy màn hình Trưởng/phó đang sửa `position_title` vẫn nhất quán); CCCD duy nhất trên `hr.version` (`models/hr_version.py`); email kiểm bằng một truy vấn `=ilike` có thoát `%`/`_`; ràng buộc cây đơn vị; ẩn MST khỏi form/import (cột MST trong file bị bỏ qua kèm cảnh báo; trường và dữ liệu cũ vẫn còn); che CCCD/MST trong nhật ký (`***` + 3 ký tự cuối); Excel nhập kiểm CCCD trùng ở bước xem trước (trùng trong file hoặc với hồ sơ khác → Lỗi); sơ đồ tổ chức dùng `permission_hint`, regex còn là dự phòng; bỏ cột MST khỏi `tools/generate_samples.py` và file Excel mẫu.
- **Quyết định đã được người dùng xác nhận 03/12/2026 (lệch chữ của kế hoạch; giữ như đã làm):** kế hoạch ghi "phòng/trung tâm/BGH không có cha", nhưng dữ liệu đơn vị mẫu, sơ đồ tổ chức và Excel đều đặt Khoa/Viện/Phòng/Trung tâm **dưới gốc "Trường"**; thiết kế (ERD) chỉ nói "chỉ bộ môn có cha và cha phải là khoa". Đã triển khai theo hướng **không phá dữ liệu thật**: chỉ **Bộ môn** bắt buộc có cha là khoa/viện (`is_faculty`); các loại khác được phép nằm dưới gốc Trường. Nếu muốn cấm hẳn cha cho phòng/trung tâm thì phải đổi cách nhập đơn vị và sơ đồ tổ chức.
- **Chưa làm / ngoài phạm vi Đợt B:** ràng buộc khi đổi cờ `is_faculty` của một loại đơn vị đang có bộ môn; chọn chức vụ trực tiếp trên màn hình Trưởng/phó (vẫn là ô chữ, xem Đợt F); gán `permission_hint` thật cho 12 chức vụ hiện có: người dùng **tự gán trong giao diện sau khi nâng cấp** theo bảng đã duyệt (Hiệu trưởng, Phó Hiệu trưởng → `ban_giam_hieu`; Trưởng khoa, Viện trưởng, Trưởng bộ môn, Trưởng phòng, Giám đốc trung tâm → `truong_don_vi`; Phó khoa, Viện phó, Phó bộ môn, Phó phòng, Phó giám đốc trung tâm → `pho_don_vi`). Migration không gán và không cần chuyển giá trị cũ vì 2.9.0 chưa từng được cài ở đâu. Bảng mục 9 của `thiet_ke_module_nhan_su.docx` vẫn ghi 4 giá trị (`truong_pho`): cập nhật khi người dùng duyệt sửa docx.

#### Thủ tục diễn tập migration đã dùng (dùng lại cho Đợt C–E)

1. `createdb -T template0 -E UTF8 edu_hr_test_copy` rồi `pg_restore --no-owner --no-acl` bản sao lưu mới nhất (`--no-password`, `-U odoo_education`, `localhost`).
2. Chép filestore của bản sao lưu vào `%LOCALAPPDATA%\OpenERP S.A.\Odoo\filestore\edu_hr_test_copy` (robocopy `/E`), đối chiếu số tệp và SHA-256 từng tệp.
3. `odoo-bin neutralize -d edu_hr_test_copy --db-filter=^edu_hr_test_copy$` (tắt cron, máy chủ mail giả), rồi chụp số liệu trước (`SELECT` đếm bảng + md5 cột chính, không in dữ liệu cá nhân).
4. `odoo-bin -u edu_hr -d edu_hr_test_copy --db-filter=^edu_hr_test_copy$ --max-cron-threads=0 --stop-after-init`; chụp số liệu sau.
5. Chạy migration lần 2: trên **bản sao** đặt `ir_module_module.latest_version` về phiên bản trước rồi `-u edu_hr` lại; chụp số liệu, phải **không khác** lần 1.
6. `scripts\drop_edu_hr_test_db.py edu_hr_test_copy`; kiểm tra DB và thư mục filestore của bản sao đã mất, filestore `odoo_education` giữ nguyên số tệp.

## Đợt C – Xóa mềm, trạng thái tài khoản, nhật ký (P1)

**Mục tiêu:** tách "xóa" khỏi "nghỉ việc"; tài khoản 3 trạng thái; nhật ký đủ. Kèm sửa lỗi đã biết `test_link_rechecks_employee_and_email` (xem `STATUS.md`: `Many2many.read` áp domain của `employee_ids` nên kiểm tra thành viên ở `grant_user_wizard.py:114-115` chặn trước `_can_grant()`; chốt cách sửa khi làm).

- **File sửa/tạo:**
  - `models/hr_employee.py`: thêm `deleted_at`, `deleted_by_id` (`groups=HR_GROUP`); `action_soft_delete`/`action_restore` (xóa: Admin và Trưởng/phó trong đơn vị mình; **không** BGH, không Thư ký; khôi phục: chỉ Admin). Xóa mềm vẫn đặt `active=False` nhưng nghỉ việc/hưu **không** đặt `deleted_*`. `staff_code` vẫn duy nhất kể cả hồ sơ đã xóa.
  - `models/scoped_profile.py` (`remove_profile`, dòng 297–323): đặt `deleted_*`, kiểm tra vai Thư ký.
  - `models/res_users.py`: trường `edu_hr_account_state` (active/inactive/disable) đồng bộ `res.users.active`; Disable chỉ do quyết định nghỉ hoặc Admin cố ý. `_get_session_token_fields` đã có `edu_hr_google_sub`; xem có cần thêm trường mới.
  - `models/departure.py:211-213` đặt Disable thay vì chỉ `active=False`; `wizard/grant_user_wizard.py` (cấp tài khoản = Active; sửa lỗi đã biết); `views/hr_employee_views.xml`.
  - Mới `models/hr_version.py`: ghi nhật ký thay đổi `hr.version` (`department_id`, `job_id`, `date_version`) vào `edu.hr.audit.log` (hạng mục B3-5).
- **Migration:** hồ sơ đang lưu trữ có `work_status` ∈ {active, on_leave} → coi là đã xóa mềm: `deleted_at = write_date`, `deleted_by_id = base.user_root` [Call: không biết người xóa thật; ghi rõ trong nhật ký]. Hồ sơ lưu trữ do nghỉ việc/hưu giữ nguyên. Tài khoản gắn hồ sơ: đang hoạt động → active; không hoạt động mà hồ sơ nghỉ việc/hưu → disable; còn lại → inactive.
- **Test:** `test_employee.py` (xóa/khôi phục, quyền theo vai), `test_scoped_profile.py` (Thư ký và BGH bị từ chối xóa; Trưởng/phó chỉ xóa trong đơn vị), `test_departure.py` (áp dụng nghỉ → Disable, người Tạm nghỉ vẫn Active), `test_grant_user.py` (gồm ca lỗi đã biết), `test_google_login.py` (Inactive/Disable không đăng nhập Google được), test nhật ký `hr.version`.
- **Rủi ro:** hai nghĩa của `active` dễ lẫn nếu migration phân loại sai. `res.users.active` đồng bộ hai chiều có thể gây vòng lặp ghi. Người dùng bị khóa khi phiên đang mở.

### Kết quả thực hiện Đợt C (04/12/2026, `edu_hr` 19.0.2.10.0)

- **Đã làm:**
  - **Sửa lỗi đã biết** `test_link_rechecks_employee_and_email`: bỏ domain khỏi trường `employee_ids` của wizard cấp tài khoản (domain bị `Many2many.read` áp lại nên chặn trước `_can_grant()`); domain vẫn ở view, máy chủ kiểm tra lại.
  - **Xóa mềm** (`hr.employee.deleted_at`, `deleted_by_id`, nhóm `hr.group_hr_user`, không ghi trực tiếp được): lưu trữ hồ sơ có mã mà **không** do nghỉ việc/hưu = xóa mềm. Chỉ **Admin** (nút trên form) hoặc **Trưởng/phó trong đơn vị mình** (qua `edu.hr.scoped.profile.remove_profile`, cổng ContextVar sau khi đã kiểm quyền) xóa được; chỉ **Admin** khôi phục. BGH bị từ chối (đã có test). Nghỉ việc/hưu không đặt `deleted_*`. `staff_code` vẫn duy nhất kể cả hồ sơ đã xóa.
  - **Trạng thái tài khoản** (`res.users.edu_hr_account_state`: Đang hoạt động / Tạm khóa / Vô hiệu hóa) đồng bộ hai chiều với `active` bằng **một** lần ghi, cổng chống vòng lặp bằng ContextVar. Chỉ Admin mở lại tài khoản đã khóa hoặc đặt trạng thái trực tiếp. Tài khoản portal/public nằm ngoài. Xóa mềm → Tạm khóa; quyết định nghỉ → Vô hiệu hóa; Tạm nghỉ vẫn Đang hoạt động.
  - **Chốt an toàn** (không bao giờ khóa): người đang thao tác, tài khoản quản trị (`_is_admin`/`_is_system`/OdooBot), người Phụ trách nhân sự đang hoạt động cuối cùng (tính cả lô). Khóa thủ công vào tài khoản được bảo vệ → báo lỗi, không đổi gì (kiểm tra cả lô trước khi ghi). Quyết định nghỉ: **vẫn áp dụng**, bỏ qua khóa, ghi `account_note` trên quyết định + dòng nhật ký + ghi chú chatter trên hồ sơ (không gửi email) + log máy chủ.
  - **Nhật ký `hr.version`** (`department_id`, `job_id`, `date_version`; tạo bản ghi công tác mới) vào `edu.hr.audit.log`, nguồn `hr_version`; không ghi trùng khi đổi qua `hr.employee`.
  - **Migration** `migrations/19.0.2.10.0/post-migrate.py` + `post_init_hook` (DB cài mới): idempotent; log từng tài khoản bị khóa kèm lý do, WARNING cho ca bị bỏ qua; nhật ký hồ sơ nguồn `migration`; hoàn tác từng tài khoản bằng `active=True`.
- **Quyết định đã được người dùng duyệt (04/12/2026):** phân loại theo số liệu thật (uid 11 và 12, hồ sơ nghỉ hưu/nghỉ việc nhưng tài khoản còn hoạt động → khóa Vô hiệu hóa; các tài khoản còn lại Đang hoạt động; OdooBot Tạm khóa; portal/public ngoài phạm vi); ca an toàn khi áp dụng quyết định nghỉ = áp dụng, bỏ qua khóa, ghi log rõ lý do và báo Phụ trách.
- **Lệch/diễn giải so với kế hoạch (cần người dùng biết):**
  1. **Giữ chặn cứng ở bước xác nhận** quyết định nghỉ với tài khoản admin/hệ thống (`departure._check_target`, có test cũ): "áp dụng + bỏ qua khóa" áp dụng cho các ca còn lại (Phụ trách cuối, tài khoản trở thành được bảo vệ sau khi xác nhận). Chưa nới theo chữ rộng vì đó là đổi hành vi đã có.
  2. **Xóa mềm → khóa tài khoản liên kết (Tạm khóa)**, khôi phục không tự mở lại: kế hoạch không nêu, là [Call].
  3. **Hành vi mới:** Phụ trách nhân sự không phải Admin **không còn lưu trữ được** hồ sơ có mã (trước đây làm được qua nút Lưu trữ). Test cũ `test_identification_counts_archived_employees` đã đổi sang lưu trữ bằng Admin.
  4. "Tài khoản đang đăng nhập" được hiểu là **người đang thao tác**; không phát hiện phiên đăng nhập khác (chưa xác minh cách làm được).
  5. Vai **Thư ký khoa** chưa tồn tại (Đợt F) nên chưa có test "Thư ký bị từ chối xóa".
  6. Migration xóa mềm chỉ xét hồ sơ **có mã nhân sự** (hồ sơ Odoo chuẩn không mã không bị gán).
  7. Lưu trữ tài khoản làm Odoo tự gỡ người đó khỏi kênh Discuss; hoàn tác bằng `active=True` không thêm lại.
- **Chưa làm / chưa xác minh:** chưa kiểm giao diện bằng trình duyệt (nút xóa mềm/khôi phục, ô trạng thái trên form người dùng, bộ lọc "Đã xóa mềm"); chưa kiểm đăng nhập Google thật với tài khoản Tạm khóa/Vô hiệu hóa (chỉ test tự động); trường hợp một tài khoản gắn nhiều hồ sơ chỉ được xử lý bảo thủ (bỏ qua nếu còn hồ sơ đang dùng khác), chưa có dữ liệu thật để thử.

## Đợt D – Quá trình, Quyết định và File đính kèm (P1)

**Mục tiêu:** 7 quá trình đúng RD: ngày đầy đủ, số quyết định bắt buộc, đính kèm.

- **File sửa:**
  - `models/process.py`: `EduHrPersonalHistory` (`year_from/year_to` → `date_from/date_to` + `date_approx`), `EduHrTraining` (`year_start/year_end` → `date_start/date_end` + `date_approx`); `EduHrAppointment` thêm `date_from`, `date_to`, `department_id`, `position_id`, ràng buộc duy nhất (nhân sự, đơn vị, chức vụ, từ ngày) bằng `models.Constraint`; `decision_no` **bắt buộc** cho Khen thưởng, Kỷ luật, Bổ nhiệm.
  - Đính kèm: dùng `ir.attachment` gốc của Odoo gắn theo `res_model/res_id` (không tạo model `FILE_DINH_KEM` riêng, đúng quyết định "đính kèm gắn từng bản ghi") cho Bổ nhiệm, Khen thưởng, Kỷ luật, Điều chuyển, Kiêm nhiệm, Nghỉ việc.
  - `views/process_views.xml` (317 dòng), `models/personal_view.py:235-289` (`_edu_processes`), `models/work_timeline.py`, `models/report_service.py`, `report/edu_hr_reports.xml`.
  - `edu.hr.salary.history`: **không đụng** (lương thuộc giai đoạn 2 theo TK).
- **Migration** (`pre-migrate` thêm cột, `post-migrate` điền): năm → ngày kèm `date_approx=True`; Bổ nhiệm: `date_from := date_enjoyed or date`, `department_id` lấy từ đơn vị chính của nhân sự tại ngày đó, nếu không xác định được thì để trống và ghi vào `note` [Call]. Cột năm cũ giữ lại 1 phiên bản. Bản ghi Khen thưởng/Kỷ luật cũ thiếu số quyết định: **không chặn**, chỉ bắt buộc khi tạo mới hoặc sửa [Call].
- **Test:** `test_processes.py` (ngày kết thúc ≥ ngày bắt đầu, số quyết định bắt buộc, duy nhất Bổ nhiệm, cờ ước lượng); migration (số bản ghi trước = sau, idempotent); **quyền xem/tải đính kèm**: người thường không tải được, Phụ trách tải được.
- **Rủi ro:** quyền `ir.attachment` đi theo bản ghi nên người dùng theo phạm vi sẽ không tải được file qua ORM; cần route tải riêng kiểm phạm vi ở máy chủ (làm ở Đợt F). Mất độ chính xác khi suy ngày từ năm. Báo cáo PDF và Trang cá nhân phải đổi theo cột mới.

### Kế hoạch chi tiết Đợt D đã duyệt (04/12/2026, `edu_hr` 19.0.2.11.0)

**Số liệu `odoo_education` (SELECT chỉ đọc 04/12/2026):** cả 8 bảng quá trình **0 dòng**; điều chuyển 1 (đã áp dụng, không số quyết định); nghỉ việc/hưu 2 (đã áp dụng); kiêm nhiệm 0; `ir_attachment` 1.457 dòng (1.164 trong filestore), trong đó 275 dòng gắn `hr.employee` đều là ảnh đại diện (`res_field=image_*`); **không** có đính kèm nào gắn model `edu.hr.*`. Vì dữ liệu thật rỗng, diễn tập migration phải chèn dữ liệu giả vào **DB bản sao** (năm hợp lệ, năm = 0, năm = 3000, bổ nhiệm thiếu ngày, file đính kèm giả).

**Quyết định của người dùng:**
1. Số quyết định **bắt buộc** (Bổ nhiệm, Khen thưởng, Kỷ luật; tạo mới hoặc sửa bản ghi). Bản ghi cũ thiếu số không chặn đọc/migration. File đính kèm **tùy chọn**.
2. **Không** hiện file đính kèm cho chính chủ trên Trang cá nhân trong Đợt D (route theo phạm vi và hiển thị cho chính chủ: Đợt F).
3. Giữ nguyên Diễn biến lương trên Trang cá nhân.
4. Giới hạn file: ≤ 10 MB; đuôi pdf/jpg/jpeg/png/gif/doc/docx/xls/xlsx; kiểm cả **MIME thật theo nội dung** và chặn đuôi thực thi (exe, js, html…), ở máy chủ.
5. Bỏ `pre-migrate` (ORM tự thêm cột; `post-migrate` đọc cột năm cũ bằng SQL); thêm màn hình cho 4 quá trình chưa có (Lịch sử bản thân, Đào tạo, Bồi dưỡng, Bổ nhiệm).

**Ràng buộc bắt buộc của mixin đính kèm:** chỉ gán lại `res_model/res_id` cho file do **chính người đang thao tác** vừa tạo và còn `res_id=0` (hoặc đã thuộc đúng bản ghi này); file thuộc bản ghi khác → báo lỗi, không gán. Gỡ file khỏi `attachment_ids` → **xóa hẳn** `ir.attachment` và ghi `edu.hr.audit.log`.

### Kết quả thực hiện Đợt D (04/12/2026, `edu_hr` 19.0.2.11.0) — HOÀN TẤT, đã nâng cấp `odoo_education`

- **Đã làm:** ngày đầy đủ + `date_approx` cho Lịch sử bản thân/Đào tạo; Bổ nhiệm có `date_from`, `date_to`, `department_id` và ràng buộc duy nhất (nhân sự, đơn vị, chức vụ, từ ngày; **NULL được coi là khác nhau trong SQL**, nên chỉ chặn trùng khi đủ bốn giá trị); kiểm ngày kết thúc ≥ bắt đầu cho 6 quá trình; số quyết định bắt buộc (`edu.hr.decision.mixin`; dòng cũ thiếu số chỉ buộc bổ sung khi sửa); mixin đính kèm `edu.hr.attachment.mixin` cho 6 model (Bổ nhiệm, Khen thưởng, Kỷ luật, Điều chuyển, Kiêm nhiệm, Nghỉ việc); kiểm tệp ở máy chủ qua `_inherit ir.attachment` (≤10 MB, đuôi cho phép, MIME thật theo nội dung, chặn đuôi thực thi ở mọi đoạn tên, từ chối url/tệp rỗng, áp dụng cả cho quản trị); màn hình mới cho Lịch sử bản thân, Đào tạo, Bồi dưỡng, Bổ nhiệm (list/form/action/menu); migration `19.0.2.11.0/post-migrate.py` (hàm dùng chung `models/process_migration.py`); `edu.hr.departure.write` cho phép bổ sung tệp ở mọi trạng thái (nội dung quyết định vẫn khóa sau Nháp).
- **Quy tắc gán tệp (theo yêu cầu 04/12/2026):** chỉ gán lại `res_model/res_id` cho tệp do chính người thao tác tạo, còn `res_id=0` (hoặc đã thuộc đúng bản ghi); tệp của người khác/bản ghi khác/model khác hoặc do tài khoản hệ thống tạo → `UserError`, không gán. Gỡ tệp → xóa hẳn `ir.attachment` + `edu.hr.audit.log` (nguồn `attachment`, chỉ tên tệp).
- **Lệch/điều chỉnh so với kế hoạch đã duyệt:** (1) tôi từng khẳng định "Odoo không tự xóa cột nên cột năm cũ còn nguyên"; **sai** — diễn tập lần 1 cho thấy Odoo xóa cột của trường không còn khai báo (migration chạy trước lúc xóa nên chuyển đổi vẫn đúng nhưng giá trị năm xấu mất). Đã sửa: 4 trường năm (`year_from/year_to/year_start/year_end`) **vẫn khai báo, chỉ đọc, không hiện trên màn hình** để giữ cột 1 phiên bản (đúng Q3); có test. Xóa hẳn ở một đợt sau. (2) Tìm kiếm `ir.attachment` theo `res_model` của người thường bị **từ chối hẳn** (AccessError) thay vì trả danh sách rỗng.
- **Test:** `run_edu_hr_tests.ps1 -Bridge` trên DB tạm tự xóa: **274 test, 0 thất bại, 0 lỗi** (mốc Đợt C: 212). Test viết trước: 57/64 đỏ đúng lý do (thiếu trường/mixin/migration). Hai dòng `ERROR ... bad query INSERT INTO "edu_hr_dept_map"` trong log là của test cầu nối OpenEduCat (ràng buộc 1–1), không thuộc Đợt D.
- **Diễn tập migration 2.10.0 → 2.11.0** từ sao lưu yên tĩnh `2026-12-04_142216` vào `edu_hr_test_copy` (lần 1 phát hiện lỗi cột năm ở trên và đã xóa; lần 2 là bản chính thức): xem `STATUS.md`.
- **Chưa kiểm / hạn chế:** chưa mở giao diện bằng trình duyệt (widget tải tệp `many2many_binary`, form mới, menu) — cần nghiệm thu thủ công; **chưa kiểm tệp `.doc`/`.xls` thật** (test chỉ kiểm pdf/png/docx/xlsx và từ chối giả mạo); `.docx/.xlsx` kiểm theo cấu trúc zip OOXML, không quét mã độc; chưa có route tải theo phạm vi (Đợt F); Trang cá nhân cố ý không hiện tệp (quyết định 04/12/2026).

## Đợt E – Điều chuyển và Kiêm nhiệm theo thiết kế (P1)

**Mục tiêu:** hai lệnh đủ trường và đủ trạng thái như RD; hết kiêm nhiệm xử lý vai trò theo Q2.

- **File sửa:**
  - `models/transfer.py`: thêm `transfer_type` (đơn vị/chức vụ), `position_to_id` (bắt buộc khi loại = chức vụ), `decision_no` bắt buộc. Khi áp dụng loại chức vụ: tạo bản ghi `edu.hr.appointment`, và nếu đổi đơn vị thì tạo thêm `hr.version` (như hiện nay). Liên kết `appointment_id` để chạy lặp không tạo trùng. Giữ 5 trạng thái hiện có (draft/confirmed/applied/cancelled/superseded) vì `superseded` cần cho quyết định điều chỉnh [Call: sửa RD từ 3 thành 5 trạng thái].
  - `models/concurrent.py`: `position_id`, `decision_no` bắt buộc, `state` lưu thật (pending/running/ended; hiện `_compute_state` bỏ qua ngày bắt đầu trong tương lai nên ngày sau vẫn hiện "Đang hiệu lực"), ràng buộc **chỉ giảng viên mới kiêm nhiệm chuyên viên** (chuyên viên không kiêm nhiệm giảng viên), cờ `staff_role_granted` (Q2).
  - Hàm dùng chung `_close(date)` để cron, nút Admin và `scoped_profile.remove_profile` (`ended_by_scope`) cùng gọi, và nó áp dụng Q2: tắt `is_staff` + gỡ `edu_hr.group_edu_hr_staff` nếu `staff_role_granted` và không còn kiêm nhiệm nào khác; ghi nhật ký.
  - `data/edu_hr_cron.xml`: cron mới cho kiêm nhiệm (bắt đầu/kết thúc theo ngày); chuẩn hóa múi giờ: `transfer.py` dùng `context_today` còn `departure.py`/`scope_grant.py` dùng Bangkok → thống nhất một hàm `_today()`.
  - `views/process_views.xml` (dòng 79–180), `models/work_timeline.py`, `models/scoped_profile.py` (`_active_posts`).
- **Migration:** kiêm nhiệm cũ → `staff_role_granted=False` (bảo thủ, **không bao giờ tự tắt** vai trò của dữ liệu cũ); `state` suy từ ngày; `transfer_type='unit'` cho lệnh cũ.
- **Test:** `test_transfer.py` (điều chuyển lên chức vụ ghi Bổ nhiệm đúng một lần; chạy cron 2 lần không trùng; đổi đơn vị mất quyền Trưởng/phó cũ ngay ngày hiệu lực), `test_concurrent.py` (chuyên viên không kiêm nhiệm giảng viên; kiêm nhiệm ngày sau hiện "chờ hiệu lực"; hết kiêm nhiệm tắt cờ/nhóm đúng điều kiện; người vốn là chuyên viên không bị tắt; hai kiêm nhiệm chồng nhau chỉ tắt khi cái cuối kết thúc), `test_scoped_profile.py`, `test_google_login.py` (gỡ nhóm không khóa nhầm tài khoản đang bắt buộc Google).
- **Rủi ro:** lỗi đã biết "`create_version` trả version cùng ngày" (STATUS #7). Gỡ nhóm làm người dùng mất menu ngay giữa phiên. `_edu_hr_requires_google` phụ thuộc nhóm nên đổi nhóm có thể đổi cách đăng nhập. Điều chuyển và kiêm nhiệm cùng ngày.

### Đợt E – Quyết định đã duyệt (04/12/2026, sau khảo sát mã và `SELECT` chỉ đọc)

Dữ liệu thật trước khi làm: điều chuyển 1 dòng (`applied`, nhân sự 0787, hiệu lực 30/11/2026, **không có số quyết định**), kiêm nhiệm 0, bổ nhiệm 0, đính kèm 0. 5 trạng thái điều chuyển **đã có sẵn trong mã từ Đợt 3** (draft/confirmed/applied/cancelled/superseded); không cần migration trạng thái, chỉ bảng RD (3 trạng thái) cần sửa cho khớp.

1. **Chiều "bật" của Q2:** khi kiêm nhiệm bắt đầu hiệu lực mà nhân sự chưa là chuyên viên, hệ thống bật `is_staff` (đánh dấu `staff_role_granted` trên kiêm nhiệm) và, nếu nhân sự có tài khoản chưa có nhóm Chuyên viên, **chỉ thêm đúng nhóm `group_edu_hr_staff`** (đánh dấu `staff_group_granted`); ghi nhật ký. Khi kết thúc chỉ thu hồi phần chính kiêm nhiệm đã cấp và **chỉ khi không còn kiêm nhiệm nào khác đang chạy**. Nếu kiêm nhiệm A đã cấp mà B đang chạy chồng, dấu cấp được chuyển cho B (nhật ký ghi rõ) để người cuối cùng kết thúc mới thu hồi. Tài khoản được bảo vệ (quản trị, Admin, Phụ trách nhân sự) **không bị đổi nhóm** theo cả hai chiều (cờ `is_staff` vẫn đổi; ghi nhật ký). Không tắt `is_staff` nếu làm hồ sơ không còn loại nào (ghi nhật ký). Kiêm nhiệm cũ không bao giờ bị tự thu hồi.
2. **Loại kiêm nhiệm:** theo RD, mọi kiêm nhiệm là kiêm nhiệm chuyên viên; bắt buộc nhân sự là giảng viên (kiểm khi tạo/đổi nhân sự; dòng cũ không bị quét lại). Không thêm trường "loại".
3. **Lên chức vụ:** (a) cho phép cùng đơn vị (đơn vị đến để trống); (b) cập nhật `position_id` của hồ sơ khi áp dụng (không ghi đè nếu đã có quyết định chức vụ hiệu lực muộn hơn đã áp dụng); (c) đóng bổ nhiệm mở cũ của đúng nhân sự và đơn vị nguồn (đến ngày hiệu lực − 1) chỉ khi có **đúng một** bản như vậy, nhiều hơn thì để nguyên và cảnh báo (nhật ký + ghi chú trên quyết định); (d) **không tự cấp quyền theo phạm vi**, chỉ hiện nhắc theo `permission_hint`. **[Đổi ở Đợt I4 (08/12/2026): từ nay (d) KHÔNG còn đúng; áp dụng "Lên chức vụ" tự cấp vai theo `permission_hint`, xem mục Đợt I4.]**
4. **Cron** điều chuyển và kiêm nhiệm: mỗi 5 phút, ngày tính theo Bangkok (một hàm `today` dùng chung).
5. **Số quyết định** (điều chuyển, kiêm nhiệm): bắt buộc khi người dùng tạo hoặc sửa; dòng cũ giữ nguyên. **Thao tác hệ thống không bị chặn** (cron áp dụng, tự đánh dấu `superseded`, đóng bổ nhiệm cũ), kể cả với dòng id 1 đang trống. Cổng bỏ qua là `ContextVar` gắn cursor (như `soft_delete_approved`), không dùng context ORM vì máy khách gửi lên được.
6. **Điều chuyển tới đơn vị đang kiêm nhiệm:** chặn ở bước Xác nhận (và kiểm lại khi áp dụng); chiều ngược lại, tạo kiêm nhiệm tại đơn vị đã có điều chuyển đang chờ cũng bị chặn.
7. **Quyền thao tác:** giữ nhóm Phụ trách nhân sự (không thu hẹp về Admin); sửa bảng RD của docx cho khớp.
- Lựa chọn nhỏ (của người lập kế hoạch, giữ như đã ghi): savepoint từng bản ghi khi cron áp dụng (lỗi ghi vào `apply_error`, không chặn cả lô); unique một phần `(employee_id, effective_date)` bỏ qua quyết định đã hủy/bị thay thế; áp dụng quyết định điều chỉnh tự đánh dấu bản gốc `superseded`.
- Phiên bản `19.0.2.12.0`. Migration không xóa cột/dòng, không thêm SQL `NOT NULL`/`CHECK` lên cột cũ, chỉ bỏ ràng buộc unique cũ.

### Kết quả thực hiện Đợt E (04/12/2026, `edu_hr` 19.0.2.12.0) — HOÀN TẤT, đã nâng cấp `odoo_education` 2.11.0 → 2.12.0 (chi tiết kiểm sau nâng cấp: `STATUS.md`)

- **Đã làm:** điều chuyển có loại (đơn vị / lên chức vụ), `position_to_id`, `appointment_id`, `closed_appointment_id`, `apply_error`, `apply_warning`, `permission_notice`; `department_to` không còn bắt buộc ở DB (bắt buộc theo loại bằng ràng buộc ORM); chặn ở bước Xác nhận khi điều chuyển tới đơn vị đang/sắp kiêm nhiệm (kiểm lại khi áp dụng) và chiều ngược lại; cron điều chuyển + cron đồng bộ kiêm nhiệm mỗi 5 phút theo ngày Bangkok (`dates.bangkok_today`, dùng chung với nghỉ việc và quyền phạm vi); savepoint từng bản ghi; unique một phần `(employee_id, effective_date)` bỏ qua `cancelled/superseded`; quyết định điều chỉnh tự đánh dấu bản gốc `superseded`; kiêm nhiệm có `state` lưu thật (pending/running/ended), `position_id` và số quyết định bắt buộc khi người dùng tạo/sửa, chỉ giảng viên được kiêm nhiệm chuyên viên; Q2 hai chiều (bật `is_staff` + chỉ nhóm Chuyên viên; thu hồi khi kết thúc), có nhật ký; cổng `system_operation(env)` (ContextVar gắn cursor) để cron/hệ thống không bị chặn bởi quy tắc số quyết định, kể cả dòng điều chuyển id 1 đang trống; màn hình tree/form/search mới cho điều chuyển và kiêm nhiệm; migration `19.0.2.12.0` (`pre`: bỏ unique cũ; `post`: `models/dot_e_migration.py`).
- **Lệch/bổ sung so với phần "Quyết định đã duyệt" (nêu rõ để người dùng xét):**
  1. Q2 dùng **hai dấu** `staff_role_granted` (bật `is_staff`) và `staff_group_granted` (thêm nhóm), vì hai việc độc lập (người đã có nhóm nhưng chưa có cờ, và ngược lại).
  2. Thêm cờ **`legacy_post`** (migration đặt TRUE cho mọi kiêm nhiệm có từ trước Đợt E; ORM luôn ghi FALSE cho bản mới; người dùng không ghi được). Kiêm nhiệm cũ **không giữ vai trò "còn sống"** cho kiêm nhiệm mới và **không nhận dấu cấp chuyển giao**. Lý do: nếu không, một kiêm nhiệm cũ đang chạy (dữ liệu cũ, không rõ nguồn cấp vai trò) sẽ khiến vai trò do kiêm nhiệm mới bật không bao giờ được thu hồi, hoặc dấu cấp bị chuyển sang dữ liệu cũ. Có test. (Phát hiện khi rà lại quy tắc chuyển giao dấu cấp, sau khi 330 test đã xanh.)
  3. Sửa lỗi thật phát hiện bằng test: khi áp dụng dòng điều chuyển cũ không có `department_from`, mã ghi `department_from` = đơn vị mới (trùng `department_to`) và vi phạm ràng buộc; nay lấy đơn vị trước khi mở version và không ghi nếu trùng.
  4. Không tắt `is_staff` nếu làm hồ sơ không còn loại nhân sự nào (ghi nhật ký). Tài khoản được bảo vệ (siêu người dùng, quản trị, Phụ trách nhân sự) không bị đổi nhóm; cờ `is_staff` vẫn đổi.
  5. Test cũ phải đổi theo luật mới (số quyết định, vị trí, giảng viên, `done`→`ended`): `test_transfer.py`, `test_concurrent.py`, `test_position.py`, `test_process_attachments.py`, `test_scoped_profile.py`.
- **Test:** `run_edu_hr_tests.ps1 -Bridge` (DB tạm tự xóa): **332 test, 0 thất bại, 0 lỗi** (mốc Đợt D: 274). Test viết trước mã: **51/56 test mới đỏ đúng lý do** (thiếu tính năng); 5 test còn lại đã xanh sẵn do hành vi đúng có từ trước (kể cả một test từng xanh sai lý do, đã sửa để kiểm AccessError thật). Log chỉ còn 2 dòng `ERROR ... edu_hr_dept_map` có từ trước (test cầu nối 1–1).
- **Diễn tập migration** (chỉ trên DB bản sao `edu_hr_test_copy`, `neutralize`, `--no-http --max-cron-threads=0`; đã **xóa bản sao**, filestore thử cũng đã xóa):
  - Sao lưu yên tĩnh mới nhất `2026-12-04_154058` thực ra ở bản **2.10.0** (sao lưu trước nâng cấp Đợt D), nên bản sao được **nâng 2.10.0 → 2.11.0 bằng mã commit `2ec4ed19`** (trích bằng `git archive`) trước, rồi mới diễn tập 2.11.0 → 2.12.0. Đây cũng là trạng thái thật của `odoo_education`.
  - Checksum dump khớp `SHA256SUMS`; `pg_restore` exit 0, đúng một lần; filestore 556/556 tệp, 0 khác SHA-256.
  - Dữ liệu giả **chỉ trên bản sao**: 8 kiêm nhiệm (kể cả dữ liệu xấu: chuyên viên thuần có kiêm nhiệm, trùng đơn vị chính, chồng nhau, thiếu số QĐ/chức vụ, tương lai, `ended_by_scope`, chờ hiệu lực của người có tài khoản) và 5 điều chuyển (đến hạn thiếu số + xung đột kiêm nhiệm, đến hạn sạch, tương lai, đã hủy, `applied` không version).
  - **Lần 1 và lần 2 đều exit 0, 0 ERROR/CRITICAL/Traceback.** Snapshot trước/sau (md5 cột chính của 12 bảng + nhóm người dùng + đính kèm): khác biệt **duy nhất** là `edu_hr` 2.11.0 → 2.12.0; lần 2 **giống hệt** lần 1, đếm "đặt loại 0; trạng thái 0; dấu cấp 0". Cảnh báo dữ liệu xấu giữ nguyên, không sửa: `transfer_no_decision=4`, `post_no_decision=4`, `post_no_position=4`, `post_not_lecturer=1`, `post_same_as_main=1`.
  - Vì cột `legacy_post` thêm sau hai lần diễn tập đầu, **diễn tập được làm lại 2 lần với mã cuối** (đặt lại phiên bản đã ghi chỉ trên bản sao): 0 ERROR, snapshot giống hệt, 8/8 kiêm nhiệm cũ `legacy_post = TRUE`, trạng thái và dấu cấp không đổi.
  - **Kiểm chức năng trên bản sao (`odoo-bin shell`, rollback, bản sao không đổi sau đó):** cron áp dụng: điều chuyển sạch **áp dụng đúng** (có version), điều chuyển xung đột kiêm nhiệm **ghi `apply_error` và giữ "Đã xác nhận"**, điều chuyển tương lai và dòng thật id 1 **không bị đụng**; kiêm nhiệm chờ hiệu lực của người có tài khoản: bật → `is_staff` + nhóm Chuyên viên + hai dấu, kết thúc → gỡ nhóm, tắt cờ, dấu về False, nhật ký ghi cả hai chiều; kiêm nhiệm cũ không bị cron đồng bộ đụng; lên chức vụ: tạo đúng 1 bổ nhiệm, `position_id` cập nhật, hiện nhắc quyền, chạy cron lần 2 không tạo trùng; điều chuyển tới đơn vị đang kiêm nhiệm bị chặn ở Xác nhận.
- **Chưa kiểm / hạn chế:** chưa mở giao diện bằng trình duyệt (form/tree/search mới, thanh trạng thái, nút Kết thúc, các khối cảnh báo) — cần nghiệm thu thủ công; chưa kiểm đăng nhập Google đầu-cuối; cron thật chưa chạy trên `odoo_education` (diễn tập dùng `--max-cron-threads=0`, gọi hàm cron bằng tay); chưa khôi phục riêng bản sao lưu `2026-12-04_154058` (đã chứng minh đọc được bằng `pg_restore --list`, SHA-256 và khôi phục thật vào bản sao); hai dòng `hr_version` rỗng `employee_id` (id 54, 55) chưa rõ nguyên nhân.
- **RD (`thiet_ke_module_nhan_su.docx`):** đã sửa đúng 2 chỗ trong `word/document.xml` (bảng LENH_DIEU_CHUYEN: 3 → 5 trạng thái; chú thích "Admin" = nhóm Phụ trách nhân sự). Các hình (DFD/ERD) là ảnh nên **chưa** cập nhật nếu có chứa 3 trạng thái cũ; chưa mở lại file bằng Word để xem định dạng.


## Đợt F – Phân quyền theo phạm vi đầy đủ: Trưởng/phó, Thư ký khoa, BGH (P1, rủi ro cao nhất)

**Mục tiêu:** đúng bảng quyền mục 2. Giữ mô hình đã có: RPC trên `edu.hr.scoped.profile` do máy chủ kiểm tra, **whitelist trường**, không cấp ACL rộng [Call, nhất quán với `scoped_profile.py` hiện tại].

- **File sửa/tạo:**
  - `models/scope_grant.py`: thêm vai **Thư ký khoa** (`secretary_faculty`, chỉ gắn với đơn vị loại khoa), cập nhật `UNIT_ROLES`/`ROLE_UNIT_TYPES`/`ROLE_SELECTION`, ràng buộc `_check_scope_grant`; `views/scope_grant_views.xml`; `organization_chart.py` và `static/src/js/organization_chart.js:45` (nhóm `secretary`).
  - `models/scoped_profile.py`: thêm các phương thức cho 7 quá trình (list/create/update/delete, whitelist theo từng model), đổi **Tạm nghỉ ↔ Đang công tác** [Call: nghỉ việc/hưu vẫn chỉ Admin qua quyết định], xóa mềm (Đợt C), BGH chỉ được ghi Bổ nhiệm/Khen thưởng/Kỷ luật (Q1). Mỗi thay đổi ghi `edu.hr.audit.log` với `source='scoped_profile'` (mẫu sẵn ở `remove_profile`).
  - Route tải đính kèm riêng `controllers/` kiểm phạm vi ở máy chủ (đã dự phòng ở Đợt D).
  - `static/src/js/scoped_profiles.js` (188 dòng) + `static/src/xml/scoped_profiles.xml`: thêm khu Quá trình (7 danh sách thêm/sửa/xóa).
- **Migration:** không đổi dữ liệu; Thư ký khoa là cấp quyền mới. Dòng "Thư ký khoa" trong Excel (STATUS dòng 29) vẫn cần người dùng sửa loại nhân sự.
- **Test:** mở rộng `test_scoped_profile.py` (ma trận 4 vai × thao tác: Thư ký không xóa; BGH không sửa hồ sơ cá nhân; ngoài đơn vị bị từ chối; trường ngoài whitelist bị từ chối; `grant_id` không phải của mình bị từ chối; nhật ký ghi đúng người). Test gọi trực tiếp ORM/RPC `hr.employee`, `export_data` và `/web/content` để chắc không có đường vòng.
- **Rủi ro:** đây là bề mặt bảo mật lớn nhất (nhiều `sudo()` trong RPC). Hiệu năng danh sách theo phạm vi. Quy tắc "kiêm nhiệm tại đơn vị B có cho Trưởng đơn vị B sửa hồ sơ không" hiện đã có (B3-6), giữ nguyên, xem câu hỏi mở.

### Đợt F – Quyết định đã duyệt (05/12/2026, sau khảo sát mã và `SELECT` chỉ đọc)

**Dữ liệu thật trước khi làm** (`SELECT` chỉ đọc 04/12/2026 19:33): quyền theo phạm vi 2 dòng (uid 8 `deputy_subject` tại đơn vị 109; uid 15 `rector` toàn trường); 55 hồ sơ (53 đang dùng); 5 hồ sơ đang dùng có mã nhưng **chưa có đơn vị chính** (id 2, 3, 4, 5 là tài khoản thử `TEST-HR-*`, id 56 mã `0003`); khen thưởng 1, đào tạo 1, điều chuyển 1, nghỉ việc 2, kiêm nhiệm 1 (id 2, nhân sự 57, đang chạy); đính kèm gắn `edu.hr.*` 0; `edu_hr.google_required = 0`; cron 30 (điều chuyển) có `nextcall` 05/12 00:26 giờ +07.

**Chia hai phần, mỗi phần có báo cáo và xin đồng ý nâng cấp riêng:**
- **F1 (19.0.2.13.0):** ma trận quyền 5 vai, vai Thư ký khoa, RPC quá trình theo phạm vi, whitelist trường, chặn tự sửa mình/người giữ vai, đổi Tạm nghỉ ↔ Đang công tác, cảnh báo nổi bật ở màn Điều chuyển và Quyền truy cập, test không lộ dữ liệu, migration chỉ rút ngắn `nextcall` cron 30.
- **F2:** tải lên/xuống file theo phạm vi, file của chính chủ, ghi log lượt tải file kỷ luật.
- **L7 (hiệu năng `_main_versions`)**: chỉ ghi vào `STATUS.md` "cần đo khi vượt 1.000 hồ sơ", chưa làm.

**Nguyên tắc cho mọi RPC/route của Đợt F:** kiểm vai, công ty, phạm vi và quyền thao tác **ở máy chủ trong từng lần gọi**; mặc định từ chối; không tin dữ liệu client gửi (không nhận `employee_id` cho bản ghi đã có, không nhận `res_model`/`res_id`/`state`/`company_id`/tệp đính kèm); không cấp ACL rộng, mọi thao tác đi qua `edu.hr.scoped.profile` bằng `sudo()` sau khi đã kiểm.

**15 quyết định đã duyệt:**

| # | Quyết định |
|---|---|
| 1 | Người chỉ thuộc đơn vị B qua **kiêm nhiệm** (đơn vị chính ở nơi khác): Trưởng/phó/Thư ký B chỉ thấy tóm tắt + Bổ nhiệm có đơn vị thuộc phạm vi của mình (chỉ đọc) + kiêm nhiệm tại B. Không đọc/sửa các quá trình khác, **không sửa hồ sơ**. Trưởng/phó vẫn kết thúc được kiêm nhiệm tại đơn vị mình. |
| 2 | Trưởng/phó/Thư ký **không** đọc, không nhập **Kỷ luật** và **Diễn biến lương**. Sáu quá trình còn lại (Lịch sử bản thân, Công tác trước khi vào trường, Đào tạo, Bồi dưỡng, Bổ nhiệm, Khen thưởng) thì có. |
| 3 | BGH đọc **Bổ nhiệm, Khen thưởng, Kỷ luật** của mọi người; không đọc các quá trình khác, CCCD, sức khỏe. |
| 4 | BGH tạo và **sửa bản ghi do chính tài khoản đó nhập**; không xóa (xóa chỉ Phụ trách). |
| 5 | Trưởng/phó/Thư ký sửa mọi bản ghi quá trình trong phạm vi; **xóa chỉ bản ghi do chính mình nhập**, có nhật ký. |
| 6 | Thư ký khoa: chỉ gắn với đơn vị loại **Khoa** (không Viện, không Bộ môn); nhiều Thư ký mỗi khoa được; không xóa hồ sơ, **không kết thúc kiêm nhiệm** (coi như xóa phân công); các quyền còn lại như Trưởng/phó. |
| 7 | Cấm **sửa/xóa/đổi trạng thái/nhập quá trình cho hồ sơ của chính mình** và của **người đang giữ vai phạm vi còn hiệu lực** (Trưởng/phó/Thư ký/BGH); việc đó do Phụ trách làm. Ngoại lệ có chủ đích: BGH **nhập quyết định** cho người giữ vai (vì BGH ra quyết định bổ nhiệm Trưởng/phó), trừ chính mình. Đọc thì không bị cấm. |
| 8 | Bỏ `position_title` khỏi whitelist của Trưởng/phó/Thư ký. Chức vụ chỉ đổi qua Bổ nhiệm hoặc Điều chuyển có số quyết định. |
| 9 | Tạm nghỉ ↔ Đang công tác do Trưởng/phó/Thư ký đặt: bắt buộc **ngày hiệu lực (≤ hôm nay, giờ Bangkok)** và **lý do**; ghi lịch sử trạng thái và nhật ký; không áp dụng cho chính mình hoặc người giữ vai; Đã nghỉ việc/hưu vẫn chỉ Admin qua quyết định. |
| 10 | Chính chủ tải file **Khen thưởng, Bổ nhiệm, Điều chuyển, Kiêm nhiệm và Kỷ luật** của mình (F2); file Nghỉ việc thì không (tài khoản đã Vô hiệu hóa). |
| 11 | Ghi **log mỗi lượt tải file Kỷ luật** (F2); các loại khác không ghi. |
| 12 | Người đã chuyển đơn vị vẫn giữ quyền cũ: **chỉ cảnh báo**, nhưng cảnh báo phải **nổi bật** ở màn Điều chuyển và màn Quyền truy cập. Không tự kết thúc quyền. **[Thay ở Đợt I4 (08/12/2026): điều chuyển nay TỰ kết thúc quyền ở đơn vị khác đơn vị đến; màn Điều chuyển báo trước.]** |
| 13 | Thư viện, Trạm Y tế, BGH (loại đơn vị) chưa có vai Trưởng/phó: ngoài Đợt F, Admin quản. |
| 14 | Hồ sơ đã nghỉ/xóa mềm hoặc chưa có đơn vị chính: giữ ẩn khỏi Trưởng/phó/Thư ký; Admin xử lý. |
| 15 | Diễn tập migration từ sao lưu yên tĩnh mới nhất; sao lưu mới chỉ khi nâng cấp thật. |

**Ma trận quyền (F1)** — "chính chủ" và người thường không có quyền nào trong `edu.hr.scoped.profile` (Trang cá nhân có luồng riêng, chỉ đọc):

| Thao tác | BGH (Hiệu trưởng/Phó) | Trưởng/phó đơn vị | Thư ký khoa |
|---|---|---|---|
| Xem tóm tắt hồ sơ | toàn trường | trong phạm vi | trong phạm vi |
| Sửa hồ sơ (whitelist) / thêm hồ sơ | không | có (nếu đơn vị chính trong phạm vi) | có (như Trưởng/phó) |
| Quá trình đọc | Bổ nhiệm, Khen thưởng, Kỷ luật | 6 quá trình (không Kỷ luật, không Lương) | như Trưởng/phó |
| Quá trình nhập | 3 loại trên | 6 quá trình | 6 quá trình |
| Quá trình sửa | chỉ bản ghi mình nhập | mọi bản ghi trong phạm vi | như Trưởng/phó |
| Quá trình xóa | không | chỉ bản ghi mình nhập | chỉ bản ghi mình nhập |
| Đổi Tạm nghỉ ↔ Đang công tác | không | có | có |
| Xóa mềm hồ sơ | không | có (đơn vị mình) | không |
| Kết thúc kiêm nhiệm tại đơn vị | không | có | không |
| Người chỉ có kiêm nhiệm tại đơn vị | — | tóm tắt + Bổ nhiệm tại đơn vị mình (đọc); kết thúc kiêm nhiệm | tóm tắt + Bổ nhiệm tại đơn vị mình (đọc) |

Whitelist trường quá trình (chặn mọi khóa khác): Lịch sử bản thân (từ/đến ngày, ngày ước lượng, nội dung); Công tác trước khi vào trường (từ/đến ngày, nội dung); Đào tạo (ngày nhập học/tốt nghiệp, ngày ước lượng, trình độ); Bồi dưỡng (từ/đến ngày, nội dung, nơi, chứng chỉ); Bổ nhiệm (ngày quyết định, từ/đến ngày, đơn vị, chức vụ, hệ số phụ cấp, ngày hưởng, số quyết định); Khen thưởng và Kỷ luật (ngày, hình thức, lý do, số quyết định); mọi loại thêm ghi chú. **Không** nhận: `employee_id` (bản ghi đã có), `company_id`, `state`, `attachment_ids` (F2), cột năm cũ, các trường hệ thống.

**Cảnh báo (K1, K3, L6)** — chỉ cảnh báo, không chặn:
- Màn Quyền truy cập: (a) tài khoản chưa liên kết hồ sơ đang công tác có email công việc trùng tên đăng nhập (sẽ không đăng nhập được khi bật Google bắt buộc); (b) đơn vị chính của người được cấp nằm ngoài đơn vị được cấp; (c) tài khoản đang có quyền HR rộng hoặc quản trị nên quyền phạm vi bị **tạm treo** (trạng thái hiệu lực mới `suspended`).
- Màn Điều chuyển: người được điều chuyển đang giữ vai phạm vi tại một đơn vị mà đơn vị đến nằm ngoài; điều chuyển **không** tự kết thúc quyền đó.

**Migration 2.13.0:** chỉ rút ngắn `nextcall` của cron "áp dụng điều chuyển" nếu đang xa hơn một chu kỳ (5 phút) so với hiện tại; không kéo dài; chạy lặp không đổi kết quả; không đổi dữ liệu, không xóa cột, không đổi ACL. Thêm giá trị `secretary_faculty` vào lựa chọn Vai trò (cột chuỗi, không đổi lược đồ).

### Điều chỉnh danh mục theo Phụ lục I (12/12/2026, `edu_hr` 19.0.2.14.0) — mã và test xong; triển khai bằng dựng lại DB sạch (chặng 3b), KHÔNG migration

Đổi tên 6 chức vụ (giữ xml_id): Phó Trưởng khoa, Phó Trưởng phòng, Phó Trưởng bộ môn, Phó Viện trưởng, Giám đốc Trung tâm, Phó Giám đốc Trung tâm; thêm 10 chức vụ (Trưởng/Phó Trưởng ban, Trưởng/Phó Trưởng trạm Y tế, Giám đốc/Phó Giám đốc Phân hiệu, Chánh/Phó Chánh văn phòng Đảng ủy, Tổng biên tập/Phó Tổng biên tập Tạp chí khoa học) → tổng 23; thêm loại đơn vị Phân hiệu và Tạp chí → tổng 12; thêm 6 vai (`head_/deputy_` × `campus`, `journal`, `clinic`) có phạm vi chỉ là chính đơn vị. "Hiệu trưởng" giữ nguyên tên. Vị trí việc làm và bậc nghề nghiệp (phần C của Phụ lục) **chưa làm**. Dữ liệu nền là `noupdate` nên `-u` không đổi tên bản ghi đã có: chỉ DB dựng mới nhận tên mới.

### Kết quả thực hiện Đợt F1 (05/12/2026, `edu_hr` 19.0.2.13.0) — mã và test xong, đã diễn tập migration; CHƯA nâng cấp `odoo_education`

Kết quả, số liệu diễn tập và hạn chế: xem `STATUS.md` (mục F1). Tóm tắt: 416 test, 0 lỗi (test viết trước, pha đỏ 147 lỗi đúng lý do); diễn tập 2.12.0 → 2.13.0 hai lần trên bản sao từ sao lưu `2026-12-04_182053`, snapshot chỉ khác phiên bản module; kiểm chức năng trên dữ liệu có hình dạng thật đạt; giao diện OWL chưa mở bằng trình duyệt.

**Điều chỉnh khi làm so với bản duyệt (nêu để bạn xét):** (1) Khả năng tính theo từng nhân sự: vai nào bao phủ nhân sự đó (toàn trường / đơn vị chính / chỉ kiêm nhiệm) mới tính khả năng; quyền Trưởng/phó và Thư ký đều tính cho Phó (không phân biệt trưởng với phó, như đã chốt). (2) Bổ nhiệm của Trưởng/phó/Thư ký **bắt buộc chọn đơn vị thuộc phạm vi** của họ; Hiệu trưởng chọn đơn vị bất kỳ. (3) `get_process_options` là RPC thêm để giao diện lấy danh sách đơn vị/chức vụ (chỉ id và tên). (4) Cảnh báo ở Quyền truy cập đặt cho cả tài khoản chưa liên kết hồ sơ (K1), quyền bị tạm treo (K3) và đơn vị chính ngoài đơn vị được cấp (L6); trạng thái "Tạm treo" là giá trị hiệu lực mới (trường không lưu).

### Kết quả thực hiện Đợt F2 (05/12/2026, mã `19.0.2.13.0`) — mã và test xong; chỉ cần khởi động lại dịch vụ (không `-u`)

Kết quả, bằng chứng không cần `-u` và hạn chế: xem `STATUS.md` (mục F2). Tóm tắt: 502 test, 0 lỗi (test viết trước, pha đỏ 76 test đúng lý do); `git diff --stat` 12 file (9 `.py`, 1 `.js`, 2 mẫu OWL), không đổi manifest, ACL/CSV, data, view, menu, migration; một `AbstractModel` mới không bảng; diễn tập thực tế không `-u` trên bản sao từ sao lưu `2026-12-05_134501` (25 kiểm tra HTTP đạt). Quyết định bổ sung đã duyệt: log tải file Kỷ luật fail-closed; trần 11 MB kiểm theo Content-Length trước khi đọc nội dung; tên tệp trong Content-Disposition làm sạch ký tự điều khiển và dấu nháy kép.

## Đợt G – Dashboard và Báo cáo thống kê (P2)

**Mục tiêu:** 4 báo cáo trên màn hình cho BGH và Admin: nhân sự theo đơn vị, biến động nhân sự, theo trạng thái làm việc, danh sách khen thưởng/kỷ luật.

- **File sửa/tạo:** `models/scoped_profile.py` (`school_dashboard`, hiện chỉ trả 4 con số), model/phương thức dashboard mới (`_read_group`), component OWL mới trong `static/src/js` và `static/src/xml`, `views/menus.xml`, nối vào `organization_chart` của Admin.
- **Migration:** không.
- **Test:** quyền (chỉ BGH và Admin), số liệu khớp dữ liệu mẫu cố định, không lộ dữ liệu nhạy cảm, hiệu năng với ≥1.000 hồ sơ.
- **Rủi ro:** định nghĩa "biến động nhân sự" chưa rõ (xem câu hỏi mở). Quy tắc "báo cáo không xuất file" xung đột với hai báo cáo PDF đã có.

### Đợt G – Quyết định đã duyệt (05/12/2026, sau khảo sát mã và `SELECT` chỉ đọc)

**Dữ liệu thật trước khi làm** (`SELECT` chỉ đọc, `edu_hr` 19.0.2.13.0, 1 công ty): 55 hồ sơ, 53 đang dùng (gồm 1 hồ sơ quản trị không mã và 4 hồ sơ `TEST-…`), 2 lưu trữ (1 nghỉ việc, 1 nghỉ hưu), 0 xóa mềm. Trạng thái: Đang công tác 51, Tạm nghỉ 1, Đã nghỉ việc 1, Đã nghỉ hưu 1. 5 hồ sơ đang dùng chưa có đơn vị chính. Chỉ 24/62 đơn vị có nhân sự (lớn nhất 5 người). Biến động: 2 quyết định nghỉ việc/hưu, 1 điều chuyển, 1 dòng Tạm nghỉ không có ngày hiệu lực. 54 hồ sơ có ngày công tác đầu tiên trong 11/2026 (ngày nhập dữ liệu, không phải ngày vào trường).

**Quyết định (1–9):**

1. **Ai xem:** Ban Giám hiệu và nhóm Phụ trách nhân sự (kể cả tài khoản Phụ trách không phải quản trị) xem dashboard **toàn trường**. Trưởng/phó đơn vị xem dashboard **của đơn vị mình** (phạm vi theo `edu.hr.scope.grant`, gồm đơn vị con). Thư ký và người thường bị từ chối. Máy chủ kiểm phạm vi ở từng lần gọi, mặc định từ chối; quyền hết hạn, bị Tạm treo hoặc chọn nhầm vai thì bị từ chối hoặc chỉ thấy đúng phạm vi của vai đó; vai đơn vị không bao giờ thấy số toàn trường.
   - **Bản đơn vị không có kỷ luật** dưới mọi dạng (danh sách, số đếm tổng hoặc theo đơn vị). Có khen thưởng trong phạm vi.
   - Chỉ tính người có **đơn vị chính** nằm trong phạm vi. Kiêm nhiệm chỉ là một con số, không mở hồ sơ. Người nghỉ việc/hưu trong phạm vi thấy tên ở danh sách biến động, không mở hồ sơ.
   - Hồ sơ chưa có đơn vị và hồ sơ ngoài phạm vi không xuất hiện ở bất kỳ đâu (tổng, phân trang, tìm kiếm, tên đơn vị trong bộ lọc). Nhóm "Chưa phân đơn vị" chỉ BGH và Phụ trách thấy.
2. **Đường vào giao diện:** chỉ là mã, không cần `-u` (không thêm menu/action XML). Uid 7 (Phụ trách không phải quản trị) và tài khoản trưởng/phó phải **mở được giao diện**, không chỉ gọi RPC (kiểm bằng tour trình duyệt thật). Nếu không làm được mà không `-u` thì dừng để chọn menu riêng.
3. **Biến động:** Hồ sơ mới tạo (nhãn "ngày nhập hồ sơ", không phải ngày vào trường), Chuyển đơn vị, Lên chức vụ, Nghỉ việc, Nghỉ hưu, Tạm nghỉ, Trở lại công tác. Kỳ: tháng/quý/năm/tùy chọn, mặc định 30 ngày; tính theo **ngày hiệu lực**, dòng thiếu ngày dùng **ngày ghi nhận** (giờ Bangkok); không so sánh với kỳ trước.
4. Chưa thêm trường "ngày vào trường".
5. Không loại hồ sơ `TEST-…` theo tiền tố. Hồ sơ không mã không được đếm (53 cũ → 52).
6. **Nhân sự theo đơn vị:** theo đơn vị chính, gộp bộ môn vào khoa, nhóm "Chưa phân đơn vị", kiêm nhiệm một cột riêng. Xóa mềm không tính là nghỉ việc.
7. **Khen thưởng/kỷ luật (bản toàn trường):** ẩn lý do kỷ luật. Link tải file đi qua route F2 `/edu_hr/attachment/<id>` (vẫn ghi log tải file kỷ luật), không tạo đường tải mới.
8. Giữ hai báo cáo PDF hiện có, không thêm nút xuất file vào dashboard. Biểu đồ là thanh CSS thuần, không thêm thư viện.
9. `school_dashboard` giữ nguyên để không phá test F1.

**Định nghĩa chỉ số** (ngày "hôm nay" và mọi biên kỳ tính theo giờ Bangkok):

| Chỉ số | Định nghĩa |
|---|---|
| Tập hồ sơ tính | `hr.employee` của công ty hiện tại, **có mã nhân sự**, chưa xóa mềm (`deleted_at` rỗng). Hồ sơ không mã (tài khoản quản trị) không được đếm |
| Đơn vị chính | `department_id` của phiên bản công tác mới nhất có `date_version ≤ hôm nay` và `active` (cùng cách tính với F1). Hồ sơ lưu trữ vì nghỉ việc/hưu dùng đơn vị cuối cùng |
| Phạm vi | Toàn trường: mọi hồ sơ (kể cả chưa có đơn vị). Đơn vị: hồ sơ có đơn vị chính ∈ đơn vị của vai Trưởng/phó (đơn vị được cấp + bộ môn trực thuộc nếu là khoa/viện, như F1) |
| Đang dùng | Hồ sơ `active` trong phạm vi (Đang công tác + Tạm nghỉ) |
| Theo đơn vị | Số hồ sơ đang dùng theo đơn vị chính; dòng khoa/viện có "trực tiếp" và "tổng (gồm bộ môn con)"; chỉ hiện đơn vị có người hoặc có đơn vị con có người; trong bản đơn vị không hiện đơn vị cha ngoài phạm vi |
| Kiêm nhiệm | Số **người** (đếm một lần) có đơn vị chính tại đơn vị đó và đang giữ ít nhất một kiêm nhiệm hiệu lực (`date_from ≤ hôm nay`, `date_to` rỗng hoặc ≥ hôm nay, chưa kết thúc bởi phạm vi); không mở hồ sơ |
| Loại nhân sự | Giảng viên / Chuyên viên / Cả hai / Chưa có loại, trên hồ sơ đang dùng |
| Trạng thái làm việc | Đang công tác và Tạm nghỉ (hồ sơ đang dùng); Đã nghỉ việc và Đã nghỉ hưu (hồ sơ lưu trữ có `work_status` tương ứng). Hồ sơ xóa mềm không tính |
| Hồ sơ mới tạo | Hồ sơ trong tập tính có `create_date` (đổi sang ngày Bangkok) trong kỳ. Nhãn "ngày nhập hồ sơ" |
| Chuyển đơn vị / Lên chức vụ | `edu.hr.transfer` ở trạng thái **Đã áp dụng**, loại đơn vị / loại chức vụ, theo `effective_date`. Nháp, Đã xác nhận, Đã hủy, Đã bị thay thế không tính. Xét theo đơn vị chính **hiện tại** của người đó. Bản đơn vị chỉ thấy đơn vị đến/chức vụ mới, không thấy tên đơn vị ngoài phạm vi |
| Nghỉ việc / Nghỉ hưu | `edu.hr.departure` **Đã áp dụng**, theo `effective_date` (dự phòng: `applied_at`, `create_date`) |
| Tạm nghỉ / Trở lại công tác | `edu.hr.status.log`: sang Tạm nghỉ; từ Tạm nghỉ về Đang công tác; theo `effective_date`, dự phòng ngày ghi nhận. Nghỉ việc/hưu lấy từ quyết định nên không đếm trùng từ lịch sử trạng thái |
| Khen thưởng | `edu.hr.reward` theo `date` (dự phòng ngày ghi nhận) trong kỳ, của hồ sơ **đang dùng** trong phạm vi: nhân sự, đơn vị, hình thức, ngày, số quyết định, tệp |
| Kỷ luật (chỉ toàn trường) | `edu.hr.discipline` tương tự; **không có lý do**; tải tệp qua route F2 (có log) |
| Kỳ | `last30` (mặc định, 30 ngày tính cả hôm nay), `month` (`YYYY-MM`), `quarter` (`YYYY-Qn`), `year` (`YYYY`), `custom` (`from` ≤ `to`, tối đa 10 năm); sai định dạng thì từ chối |

**Cách vào giao diện (không `-u`):** thành phần OWL `EduHrDashboard` (tệp tĩnh mới, khai báo trong `assets` của manifest — manifest chỉ được đọc lại khi khởi động, không đổi cơ sở dữ liệu). (a) Trưởng/phó và BGH: nhúng vào client action `action_scoped_profiles` sẵn có ("Không gian nhân sự", đã là trang mặc định của họ), theo vai đang chọn. (b) Nhóm Phụ trách (kể cả Admin): `get_workspace` trả thêm vai giả "Phụ trách nhân sự" (`scope = manager`) chỉ hiện dashboard. (c) Mục **systray** "Dashboard" (JS) hiện khi máy chủ báo người dùng có ít nhất một dashboard, mở `action_scoped_profiles`. Không thêm model có bảng, ACL, view, menu, dữ liệu hay migration.

### Kết quả thực hiện Đợt G (05–06/12/2026, mã `19.0.2.13.0`, không đổi phiên bản) — mã và test xong; chỉ cần khởi động lại dịch vụ (không `-u`)

Kết quả, bằng chứng không cần `-u`, số liệu trên dữ liệu có hình dạng thật và hạn chế: xem `STATUS.md` (mục Đợt G). Tóm tắt: 556 test, 0 lỗi, 0 bị bỏ qua (test viết trước, pha đỏ 52/54 đúng lý do; 4 tour trình duyệt Chrome thật chứng minh Phụ trách nhân sự không phải quản trị và Trưởng khoa mở được giao diện); `git diff --stat` 11 file (không đổi ACL/CSV, data, view, menu, migration; manifest chỉ thêm `assets`); diễn tập không `-u` trên bản sao từ sao lưu `2026-12-05_134501` (25 kiểm tra HTTP đạt). Điều chỉnh/diễn giải so với bản duyệt: cột Kiêm nhiệm = số người có đơn vị chính tại đơn vị đó và đang giữ kiêm nhiệm; bản đơn vị tính chuyển đơn vị theo đơn vị chính hiện tại nên không hiện "chuyển đi" ở đơn vị cũ; Phụ trách và Admin vào từ mục systray (không có menu mới).

## Đợt H – Hoàn thiện vận hành (P1–P2, chạy song song được)

- **Đăng nhập Google đầu-cuối** (P1): **đã thử thật ngày 07/12/2026** — hai lần đăng nhập Google thành công (16:39 và 16:42 UTC) của hai tài khoản nội bộ (hồ sơ `0004` và `0003`), bằng chứng là log và `SELECT` chỉ đọc (xem `STATUS.md`, Đợt H2). Test tự động hiện có: `test_google_login.py` (4), `test_google_leeway.py` (10, chịu lệch đồng hồ 30 giây) và `test_google_redirect.py` (13, chuyển hướng sau đăng nhập). **Còn chưa thử đầu-cuối:** luồng khóa/mở bắt buộc Google (`edu_hr.google_required` = 1, đang `0`), lối kỹ thuật `/web/login?edu_hr_technical=1`, và đăng nhập qua tên miền/HTTPS (chưa có tên miền).
- **Khởi tạo Excel 4 sheet** (backlog `09_ton_dog`), **i18n `vi.po`** (X-3), **SMTP** (X-5), các tab Trang cá nhân B2-2..B2-5, nghiệm thu Dashboard BGH.
- **Rủi ro:** SMTP có thể không dùng được; cần người dùng cung cấp OAuth Client (không đọc secret). Siết `http_interface=0.0.0.0` khi đưa vào dùng thật (CLAUDE.md §10).

### H2 – Chuyển hướng sau đăng nhập Google (08/12/2026, mã xong, ĐÃ NẠP vào dịch vụ thật 08/12/2026 bằng khởi động lại, không `-u`; hành vi trên dịch vụ thật chưa thử qua trình duyệt)

- **Vấn đề (đọc log và mã, 07/12/2026):** sau đăng nhập Google, callback gọi `_login_redirect`; bản ghi đè của `openeducat_core` (`controllers/app_main.py`) trả `/my` cho **mọi** người dùng khi không có `redirect`, kể cả tài khoản nội bộ. Người dùng nhân sự vì vậy vào cổng `/my` thay vì Không gian nhân sự. Không phải lỗ hổng: cổng chặn của `_edu_hr_google_user` (không hồ sơ, portal, Tạm khóa, Vô hiệu hóa) đã đúng.
- **Quy tắc mới (chỉ trong `edu_hr`, không sửa `openeducat_core`, không đổi đăng nhập bằng mật khẩu):** callback không gọi `_login_redirect` nữa. Đích = tham số `redirect` hợp lệ nếu có; không thì màn hình chủ theo vai trò `/odoo/action-<xmlid>` từ `res.users._edu_hr_home_action` (Quản trị + Phụ trách → sơ đồ tổ chức; có quyền theo phạm vi → hồ sơ theo phạm vi; giảng viên/chuyên viên → Trang cá nhân). Phiên MFA từng phần vẫn đi qua `_get_login_redirect_url` của Odoo.
- **`redirect` hợp lệ** (`google_login.safe_local_redirect`): chỉ đường dẫn nội bộ bắt đầu bằng một dấu `/`; loại URL tuyệt đối (kể cả cùng máy chủ), `//host`, `\host`, `javascript:`, ký tự điều khiển/khoảng trắng, dạng mã hóa `%2F%2F`/`%5C`, dài quá 2.048 ký tự. Tham số được nhận ở `/edu_hr/login`, `/edu_hr/google/start` và `/web/login` (khi bắt buộc Google); giữ trong phiên và `pending` của lượt đăng nhập; trang `/edu_hr/login` không kèm `redirect` xóa giá trị cũ; đăng nhập lỗi thì trang thử lại giữ `redirect`. Không đổi `.xml`, không `-u`.
- **Sửa kèm theo:** route `google_callback` khai báo `readonly=False` (nó ghi CSDL khi xác thực). Mặc định `auth='none'` + GET là chỉ đọc; khi con trỏ chỉ đọc từ chối ghi, Odoo chạy lại cả yêu cầu lúc phiên (state) đã bị tiêu thụ → đăng nhập thất bại ở `stage=state`. Trên dịch vụ thật hiện chưa gặp vì chưa cấu hình bản sao đọc (chưa xác minh `odoo.conf`, chỉ suy từ việc đăng nhập Google thật thành công và log không có cảnh báo thử lại); bộ test mô phỏng chế độ chỉ đọc nên tái hiện được.
- **Test:** `tests/test_google_redirect.py` (`TestSafeLocalRedirect`, `TestGoogleRedirect`): vào màn hình chủ không vào `/my`; đích theo vai trò; `redirect` nội bộ được giữ (qua tham số, qua `/edu_hr/login`, qua `/web/login`); `redirect` ngoài/méo bị bỏ; không rò sang lượt đăng nhập sau; portal (có và không có hồ sơ) bị `AccessDenied` ở `stage=employee`; Tạm khóa/Vô hiệu hóa nhận thông báo chung, không lộ trạng thái; lớp controller không ghi đè `_login_redirect`.

### Vận hành và danh sách theo dõi (Đợt H, cập nhật 07/12/2026)

- **Nhập Excel tệp lớn nên làm ngoài giờ làm việc.** Hệ thống chạy **không worker** (`workers` không khai báo): mọi yêu cầu HTTP chạy trong luồng chung của dịch vụ, nên lúc đang lưu file lớn (tới 1.000 dòng ≈ 22 giây với Phụ trách thường, ≈ 61 giây với Administrator, xem `04_nhap_excel.md`) các thao tác khác của người dùng có thể chậm. Mỗi file tối đa 1.000 dòng; file lớn hơn chia nhỏ rồi nhập lần lượt.
- **Tải tệp lớn qua đường truyền rất chậm có thể làm dịch vụ tắt (Đợt H4, đo 07/12/2026).** Hệ thống chạy không worker; thời gian một yêu cầu tính từ lúc nhận kết nối. Nếu một yêu cầu (kể cả tải lên 10 MB) còn sống quá `limit_time_real` (120 s) ở lần kiểm 60 s của dịch vụ, Odoo gọi `reload()`, trên Windows là `os.kill(pid, -1)` = `TerminateProcess`: cả tiến trình bị giết, mọi yêu cầu đang chạy của mọi người dùng bị mất. Điều kiện thực tế: đường truyền duy trì dưới khoảng 0,08 MiB/s (≈0,7 Mbps) liên tục hơn 120 s. Dịch vụ NSSM `odoo-server-19.0` có `AppExit Default = Restart`, `AppRestartDelay = 0` nên tự bật lại trong vài giây. Quyết định 07/12/2026: giữ `limit_time_real = 120`, không sửa `odoo.conf`. Khuyến nghị vận hành: người dùng ở nơi mạng rất yếu nên tải tệp lớn khi mạng tốt hoặc giảm cỡ tệp. Xem `STATUS.md` (Đợt H4).
- **Danh sách theo dõi (chưa xử lý):**
  1. Khi nhập/lưu hàng loạt, thời gian mỗi lô 50 dòng tăng gấp 2–3 lần từ khoảng dòng 2.000–2.500 trong cùng một yêu cầu (đo ngày 07/12/2026 trên DB thử; 5.000 dòng lưu 187–196 s; Administrator 2.000 dòng 206 s). Nguyên nhân **chưa xác minh** (nghi: thống kê của PostgreSQL chưa cập nhật trong giao dịch dài và/hoặc bộ nhớ đệm ORM phình theo số hồ sơ). Giới hạn 1.000 dòng/file đang tránh vùng này. Chưa xử lý; chỉ xem lại nếu cần nâng giới hạn.
  2. Khi Administrator (hoặc người có quyền ghi `ir.ui.view`) tạo hồ sơ, lõi Odoo sinh 10 tệp ảnh đại diện mỗi hồ sơ (5 cỡ cho hồ sơ + 5 cỡ cho liên hệ), làm lưu chậm gấp ≈ 3 lần và thêm tệp vào filestore; Phụ trách nhân sự thường không bị. Hành vi lõi, chưa đổi; nên để Phụ trách nhân sự thường nhập file lớn.
  3. Chức năng xuất danh sách nhân sự riêng (cột không nhạy cảm, có nhật ký) — chưa làm; xem `03_phan_quyen.md`.
  4. **Ẩn nút "Xóa" chuẩn trên form/danh sách hồ sơ nhân sự (việc để sau, cần sửa XML nên phải `-u`):** từ 08/12/2026 máy chủ đã chặn xóa cứng hồ sơ có mã (xem STATUS, Đợt H5a; **đã nạp vào dịch vụ thật 08/12/2026**) nhưng nút vẫn hiện và chỉ báo lỗi khi bấm; ẩn nút để người dùng khỏi gặp thông báo lỗi.
  5. **Hai `hr_version` mồ côi trên `odoo_education` (id 54 và 55, tạo 29/11/2026, `employee_id` rỗng):** hậu quả của việc xóa cứng hai hồ sơ mã `0001` trước khi có chốt chặn; vô hại (không truy vấn nào của dashboard/tìm kiếm/cron điều chuyển thấy chúng). Dọn là sửa dữ liệu `odoo_education`: chỉ làm khi người dùng yêu cầu, sau sao lưu và có đồng ý (CLAUDE.md §2.3).
  6. **Form điều chuyển: đặt các ô chỉ đọc theo trạng thái và ẩn nút "Xóa" khi Đã áp dụng (việc để sau, cần sửa XML nên phải `-u`; ghi 08/12/2026, Đợt I1):** máy chủ đã khóa sửa/xóa quyết định điều chuyển theo trạng thái (xem Đợt I1 bên dưới) nhưng form (`views/process_views.xml`, record `edu.hr.transfer.form`) vẫn hiện ô nhập và nút Xóa ở mọi trạng thái, người dùng chỉ gặp thông báo lỗi khi lưu/xóa. Việc làm: đặt `readonly` các ô nghiệp vụ khi `state != 'draft'` (giữ tệp đính kèm sửa được) và ẩn nút Xóa khi `state` ngoài Nháp/Đã hủy. Cần nâng cấp module (`-u`) nên theo §2.3 CLAUDE.md: sao lưu, diễn tập trên DB bản sao, báo và chờ người dùng đồng ý.
  7. **Quyền tự động theo điều chuyển: truy vết bằng trường thật và bộ lọc (Đợt I4, phương án B; cần sửa model + XML nên phải `-u`; ghi 08/12/2026):** thêm trường `source_transfer_id` (Many2one `edu.hr.transfer`, `ondelete='set null'`, index) vào `edu.hr.scope.grant`; bộ lọc "Tự động / Thủ công" và "Quyền lệch đơn vị" ở view Quyền truy cập hồ sơ; hiện nguồn quyết định trên form; chuyển logic nhận biết dòng tự cấp từ dấu trong `edu.hr.audit.log` sang trường mới (giữ tương thích với dòng đã có dấu). Ưu: lọc được, rõ nguồn gốc, không phụ thuộc nhật ký. Nhược: cần `-u` (sao lưu, diễn tập, chờ chủ dự án đồng ý). Chưa làm.

### Khi triển khai thật (ghi 07/12/2026, Đợt H4)

Hiện hệ thống chạy ở localhost, chưa có tên miền và chưa có proxy; các mục dưới đây chưa áp dụng, chỉ làm khi đưa vào dùng thật.

- **Proxy/máy chủ phía trước (nếu dùng):** giới hạn kích thước thân yêu cầu phải **≥ 11 MB** (đường tải lên `/edu_hr/attachment/upload` nhận tối đa 11 MiB, tệp tối đa 10 MB), ví dụ `client_max_body_size 11m` ở nginx; kiểm thêm thời gian chờ đọc thân yêu cầu để không cắt người dùng mạng chậm. Thử lại tải 9,9 MB và 10,1 MB qua proxy.
- **Đăng nhập Google cần HTTPS và địa chỉ chuyển hướng theo tên miền:** Google chỉ chấp nhận địa chỉ chuyển hướng HTTP cho `localhost` (ngoại lệ); với tên miền thật phải là HTTPS. Khi có tên miền: đăng ký địa chỉ chuyển hướng mới trong OAuth Client của Google, cập nhật cấu hình nhà cung cấp OAuth trong Odoo (không ghi/chép bí mật vào tài liệu) và `web.base.url`, rồi **kiểm lại đăng nhập đầu-cuối** (cả luồng khóa/mở bắt buộc và lối `edu_hr_technical`).
- **Bật `edu_hr.google_required` khi chạy thật nếu muốn bắt buộc Google (08/12/2026):** hiện đang `0` trên `odoo_education`, nên tài khoản nhân sự vẫn đăng nhập được bằng mật khẩu và `/web/login` không tự chuyển sang trang Google. Chỉ bật (`1`) sau khi mọi tài khoản nhân sự cần dùng đã đăng nhập Google ít nhất một lần và có lối kỹ thuật `/web/login?edu_hr_technical=1` cho quản trị; đổi tham số hệ thống là thao tác cấu hình có chủ đích, làm sau khi thử đầu-cuối và báo người dùng.
- **Siết `http_interface=0.0.0.0`** khi đưa vào dùng thật (CLAUDE.md mục 10).
- **Tài khoản `uid 7` (`test.phutrach@example.invalid`) trên `odoo_education` (ghi 08/12/2026, Đợt I3):** đang giữ nhóm Phụ trách nhưng **không** phải quản trị (kết quả `SELECT` chỉ đọc 08/12/2026: hoạt động, nội bộ, đăng nhập một lần 27/11/2026, liên kết một hồ sơ). Theo định nghĩa mới, tài khoản này **mất** dashboard toàn trường và vai `manager`, vẫn dùng được các màn chỉ cần nhóm (nhập Excel, cấp tài khoản, tải tệp, báo cáo). **Trước ngày chạy thật:** gỡ nhóm Phụ trách khỏi `uid 7` hoặc vô hiệu hóa tài khoản, **sau sao lưu và khi chủ dự án đồng ý** (CLAUDE.md §2.3); chưa thực hiện, `odoo_education` không bị sửa ở Đợt I3.

### Đợt I1 – siết khóa điều chuyển, sửa chồng lấn kiêm nhiệm, cron nghỉ việc (08/12/2026, mã xong, chưa nạp vào dịch vụ thật)

Theo `14_ra_soat_ma_nguon.md` (báo cáo rà soát, chưa commit), điểm 1.1, 6.1, 6.2; chỉ sửa `.py`, **không cần `-u`**; 751 test `-Bridge` trên DB tạm, 0 lỗi (trước I1: 698). Mỗi điểm một commit.

- **1.1 Điều chuyển khóa theo trạng thái (`models/transfer.py`, commit `db1f7f71`):** `write()` chỉ sửa nội dung khi **Nháp**; ngoài Nháp chỉ bổ sung được tệp đính kèm. `state`, `applied_date`, `version_id`, `appointment_id`, `closed_appointment_id`, `apply_error`, `apply_warning`, `reverts_id` người dùng không ghi trực tiếp (kể cả khi tạo mới). `unlink()` (`@api.ondelete(at_uninstall=False)`) chỉ cho Nháp hoặc Đã hủy, với mọi vai kể cả Administrator, `sudo()` và superuser. Cách phân biệt đường hợp lệ (giống `departure.py`): thao tác hệ thống chạy trong `system_operation` (ContextVar gắn vào cursor, client không giả mạo được bằng context) gồm cron áp dụng, áp dụng thủ công, quyết định điều chỉnh làm bản gốc thành "Đã bị thay thế"; hai nút Xác nhận/Hủy dùng cổng riêng `_TRANSFER_STATE_WRITE` để vẫn bắt buộc số quyết định. Nhập Excel không đụng bảng điều chuyển (test chứng minh). Vai Officer bị từ chối nhờ ACL sẵn có, không nhờ guard mới.
- **Ngoại lệ bổ sung số quyết định một lần (ngoài yêu cầu gốc):** dòng điều chuyển **cũ chưa có số quyết định** ở trạng thái đã khóa vẫn được điền đúng trường `decision_no` (và chỉ trường đó) **một lần**; sau khi đã có số thì khóa như mọi dòng. Lý do: test cũ `test_transfer_e` (dòng cũ không số vẫn đọc được, người dùng chỉ cần bổ sung số) đòi hành vi này; bỏ ngoại lệ thì phải đổi test và dòng cũ không còn cách bổ sung số.
- **6.1 Chồng lấn kiêm nhiệm (`models/concurrent.py::_check_no_overlap`, commit `255a6f0c`):** trước đây mọi kiêm nhiệm đang mở cùng đơn vị bị coi là chồng lấn với mọi khoảng khác, nên không thêm được giai đoạn cũ đã kết thúc. Nay một phép so khoảng duy nhất: giao nhau khi `date_from_này <= date_to_kia` và `date_to_này >= date_from_kia` (ngày cuối tính cả ngày; chưa có ngày đến = mở không giới hạn). 17 test, gồm liền kề, trùng đúng một ngày, một bên mở, hai bên mở.
- **6.2 Cron nghỉ việc/hưu (`models/departure.py::_cron_apply_due_departures`, commit `ab51fa05`):** mỗi quyết định chạy trong savepoint riêng, bắt **mọi** `Exception` (trừ `LockError` thì bỏ qua lượt này); quyết định lỗi giữ "Chờ hiệu lực", thay đổi dở dang bị hoàn lại, quyết định sau vẫn được xử lý. 14 test.
  - **Dùng `_logger.error`, không dùng `_logger.exception` (cố ý):** `_logger.exception` in cả nội dung ngoại lệ; lỗi cơ sở dữ liệu có thể kèm giá trị, ví dụ `Key (staff_code)=(<mã nhân sự>) already exists`, nên mã nhân sự sẽ lọt vào log máy chủ. Log chỉ có mã quyết định (`id=`), tên lớp ngoại lệ và các dòng gọi hàm (`tập tin:dòng hàm`); không ghi nội dung ngoại lệ, tên, email, lý do. Test khẳng định log không chứa tên, mã, email, lý do hay chuỗi "already exists".
  - **Lỗi hiện cho Admin mà không thêm trường (không `-u`):** một dòng `edu.hr.audit.log` (`source='departure'`) trên hồ sơ nhân sự đó. Với `UserError` chép nguyên thông báo nghiệp vụ; với lỗi khác chỉ ghi tên lớp và dặn xem log máy chủ.
  - **Chống lặp vô hạn:** dấu nằm ngay trên dòng nhật ký, `field_name = departure.apply_error:<mã quyết định>:<ngày Bangkok>`. Cùng ngày, cron thấy dấu thì bỏ qua quyết định đó (không thử lại, không ghi thêm); sang ngày sau thử lại **một lần** và ghi dấu mới; lỗi khỏi thì tự áp dụng. Nút "Áp dụng" thủ công không xét dấu nên luôn thử ngay; hủy quyết định thì không còn trong danh sách đến hạn. Cron không bao giờ dừng hẳn một quyết định, chỉ giãn mỗi ngày một lần.
- **Chưa kiểm chứng:** (a) giao diện trình duyệt của form điều chuyển bị khóa (mới kiểm bằng ORM/RPC; form hiện vẫn cho gõ rồi báo lỗi khi lưu — xem việc cần `-u` ở `13_ke_hoach_hoan_thien.md`); (b) tác động lên các dòng điều chuyển Đã áp dụng/Đã hủy đã có sẵn trên `odoo_education` (chưa đối chiếu dữ liệu thật); (c) cron trên dịch vụ thật (mã chỉ có hiệu lực sau khi khởi động lại; chưa khởi động lại).

### Đợt I5 – nhật ký tải tệp Kỷ luật qua `/web/content` (08/12/2026, mã xong, chưa nạp vào dịch vụ thật)

Theo phát hiện 5.3 của `14_ra_soat_ma_nguon.md`; chủ dự án chọn cách A (ghi nhật ký, không chặn). Chỉ `.py`, **không cần `-u`**; 760 test `-Bridge` trên DB tạm, 0 lỗi (trước I5: 751; thêm 9, tệp `tests/test_discipline_content_log.py`). Commit `ff7dd49d`.

- **Bằng chứng ban đầu (test chỉ đọc trên DB tạm):** Phụ trách nhân sự và Administrator tải được tệp Kỷ luật qua cả năm biến thể (`/web/content/<id>`, `?download=true`, `/<tên>`, `/ir.attachment/<id>/raw`, `/datas`) và không để lại dòng nhật ký nào; Officer và người dùng thường bị 404.
- **Cách làm:** `models/ir_binary.py` kế thừa `ir.binary._get_stream_from` (nơi `/web/content` và `/web/image` cùng đi qua; `/web/image` qua `_get_image_stream_from` gọi đúng một lần). Sau khi tạo luồng dữ liệu, nếu bản ghi là `ir.attachment` gắn vào một quyết định Kỷ luật có thật thì gọi lại đúng `edu.hr.attachment.access._log_discipline_download` của route F2, nên dòng nhật ký giống hệt (nguồn `download`, trường `attachment.download`, tên tệp ở giá trị mới, người tải ở `user_id`). Ghi lỗi thì ngoại lệ lan ra và không trả tệp (404/500). Route F2 đọc `attachment.raw` trực tiếp, không qua `ir.binary`, nên không ghi đôi. **Quyết định về xem trước:** `?download=false`, `/web/image/<id>` và thumbnail `/web/image/<id>/80x80` **đều ghi** vì chúng đưa nội dung tệp cho người xem; mỗi yêu cầu tạo luồng dữ liệu là một dòng, kể cả yêu cầu có điều kiện `If-None-Match` (luồng được tạo trước khi so điều kiện). Hệ quả: một lần xem PDF bằng trình xem có thể sinh nhiều dòng nếu trình duyệt gửi nhiều yêu cầu; chấp nhận để không bỏ sót.
- **Giới hạn còn lại (ghi nhận, không phải lỗi):** (a) đọc trực tiếp bằng ORM/RPC (`ir.attachment.read(['raw'])`, `/web/dataset/call_kw`) và mã chạy `sudo()` không đi qua `ir.binary` nên **không có nhật ký**; người làm được là Phụ trách nhân sự và Administrator (thực tế là Admin kiêm Phụ trách, vai tin cậy; Officer và người dùng thường bị `AccessError`); (b) tệp chưa gắn bản ghi (`res_id = 0`, widget vừa tải lên khi form chưa lưu) chưa thuộc nhân sự nào nên không ghi; (c) chưa kiểm khi dịch vụ cấu hình bản sao đọc (route `/web/content` khai báo `readonly=True` ở lõi Odoo, ghi nhật ký cần con trỏ ghi được; Odoo sẽ thử lại yêu cầu bằng con trỏ ghi được, đã gặp ở H2 nhưng chưa thử riêng ở đây; chưa xác minh `odoo.conf`).
- **Test (viết trước, đỏ đúng lý do: 26 lần thất bại trên 9 test là thiếu dòng nhật ký và vẫn trả tệp khi nhật ký lỗi):** năm biến thể × Phụ trách/Administrator mỗi lượt đúng một dòng và đủ trường như route F2; nhật ký lỗi thì không có tệp (cả năm biến thể); tệp khen thưởng/bổ nhiệm/điều chuyển/ngoài `edu_hr` không ghi; route F2 vẫn đúng một dòng; Officer và Giảng viên/Chuyên viên vẫn 404/403 và không ghi; tải lại nhiều lần mỗi lượt một dòng; yêu cầu `If-None-Match`; xem trước và thumbnail; tệp `res_id = 0`.

### Đợt I3 – định nghĩa duy nhất của "Phụ trách nhân sự" (08/12/2026, mã xong, chưa nạp vào dịch vụ thật)

Theo `14_ra_soat_ma_nguon.md` mục 1.2 và 4.9; chủ dự án chốt: **Phụ trách nhân sự = quản trị hệ thống kiêm nhóm `group_edu_hr_manager`**, không có Phụ trách "thường". Chỉ `.py`, **không cần `-u`**; 773 test `-Bridge` trên DB tạm, 0 lỗi (trước I3: 760; thêm 13, tệp `tests/test_hr_admin_definition.py`). Commit `78c01249` (mã + test).

- **Cách làm:** hàm duy nhất `res.users._edu_is_hr_admin()` (hoạt động + `_is_system()` + nhóm Phụ trách). Gọi lại (không đổi hành vi): `_edu_hr_home_action`, sơ đồ tổ chức, `departure._can_confirm_departure`, `hr.employee._edu_is_administrator`. **Chặt hơn:** `dashboard._scope`, `dashboard.get_entries`, `scoped_profile.get_workspace` (tài khoản chỉ có nhóm Phụ trách bị từ chối / trả rỗng / không còn vai `manager`). Vẫn chỉ cần nhóm: nhập Excel, cấp tài khoản, `_manager_allows`, báo cáo, `_edu_own_profile`, yêu cầu Google, kiểm "Phụ trách cuối cùng", `_edu_protected_user`, ACL/menu. Hai chuỗi chữ nhóm trong wizard nhập Excel và cấp tài khoản đổi sang hằng `EDU_HR_MANAGER`.
- **Chặn cấp nhóm Phụ trách: chọn (b)** — không ràng buộc trên `res.users`; quy tắc thủ tục "chỉ gán cho Admin" và test khóa ba đường của `edu_hr` (wizard cấp tài khoản gồm cả liên kết user có sẵn, đồng bộ quyền phạm vi, Q2) không bao giờ thêm nhóm Phụ trách/quản trị/Officer.
- **Q2 và tài khoản có nhóm Phụ trách:** Q2 coi tài khoản này là được bảo vệ (`_edu_protected_user`), không bật nhóm Chuyên viên cho nó và không đụng nhóm Phụ trách của nó; test khóa đúng hành vi đã có.
- **Test cũ đã đổi (lý do: định nghĩa chặt hơn):** `dashboard_common.py` (thêm tài khoản `hr_admin_dash` = quản trị + Phụ trách; `dash()` mặc định dùng tài khoản này); `test_dashboard_access.py` (mọi `self.manager` → `self.hr_admin`; `test_manager_who_is_not_a_system_administrator_can_see_it` viết lại thành `…_is_denied`; thêm 2 test mới; thêm khẳng định `get_entries()==[]` và `get_workspace` bị từ chối cho nhóm đứng riêng); `test_dashboard_ui.py` (`u_manager` thêm quyền quản trị; đổi tên test thành `test_admin_manager_opens_the_dashboard_from_the_top_bar`; thêm test `test_manager_group_without_admin_has_no_dashboard_entry`); `test_performance_h7.py` (thẻ `edu_hr_perf`, không nằm trong bộ mặc định; đổi `self.manager` → `self.admin`; **chưa chạy lại ở I3**).
- **Việc phải làm trước ngày chạy thật:** xem mục "Khi triển khai thật" (tài khoản `uid 7`).
- **Chưa kiểm chứng:** hành vi trên dịch vụ thật (chưa khởi động lại); `test_performance_h7` sau khi đổi tài khoản; tour giao diện cho tài khoản chỉ có nhóm Phụ trách đã chạy xanh trong bộ 773 nhưng chưa xem bằng trình duyệt thật.

### Đợt I4 – quyền theo phạm vi tự động theo điều chuyển (08/12/2026, mã xong, chưa nạp vào dịch vụ thật)

Chủ dự án chốt 08/12/2026 (thay quyết định #12 của Đợt F "chỉ cảnh báo, không tự kết thúc quyền" và mục (d) của "Lên chức vụ" ở Đợt E "không tự cấp quyền"). Chỉ `.py` (model `edu.hr.scope.auto` là AbstractModel, không bảng), **không cần `-u`**; 815 test `-Bridge` trên DB tạm, 0 lỗi (trước I4: 773; thêm 42); bộ hiệu năng `-Tags edu_hr_perf` (không kèm `-Bridge`): 4 test, 0 lỗi. Mô tả hành vi đầy đủ: `11_quyen_ho_so_theo_pham_vi.md`, mục "Quyền tự động theo điều chuyển".

- **Quyết định đã duyệt:** (a) kết thúc quyền khi đơn vị đến **khác** đơn vị được cấp (so đúng đơn vị, kể cả bộ môn con; quyền toàn trường không bị điều chuyển đơn vị kết thúc, chỉ kết thúc khi nghỉ việc/hưu hoặc khi vai tự động mới thay thế); (b) tên chức vụ chuẩn hóa đúng "Hiệu trưởng" → `rector`, còn lại `vice_rector`; (c) kiêm nhiệm không tự cấp quyền; (d) điều chuyển đơn vị thuần túy chỉ kết thúc quyền cũ, quyền ở đơn vị mới chỉ có khi có "Lên chức vụ"; (e) phương án A (dấu nguồn trong `edu.hr.audit.log` + ghi chú trên hồ sơ), phương án B đưa vào danh sách việc cần `-u`.
- **Cách làm:** `models/scope_auto.py` (tra vai, kiểm điều kiện, tạo/kết thúc/lưu trữ dòng quyền, nhật ký, ghi chú trên hồ sơ, việc cần làm). Điểm gọi: `transfer._apply_one` → `_edu_update_scope_rights` (savepoint lồng, bắt mọi ngoại lệ → `_report_failure`: log chỉ có tên lớp ngoại lệ, không chặn điều chuyển); `transfer.action_supersede` → `_edu_end_scope_rights_superseded` (cùng hàm kết thúc); `departure._apply_due` → `_archive_scope_grants` (sau khi khóa tài khoản, savepoint riêng, `_logger.error`). Việc cần làm: `mail.activity` loại có sẵn `mail.mail_activity_data_todo` gắn vào hồ sơ nhân sự, mỗi Admin kiêm Phụ trách một việc, không trùng theo (hồ sơ, người nhận, tiêu đề có số quyết định), tạo với `mail_activity_quick_update` nên không gửi email.
- **Ngày:** `date_from` = ngày hiệu lực (cron chạy muộn thì lùi về ngày hiệu lực; không bao giờ cấp trước ngày hiệu lực); kết thúc `date_to` = ngày hiệu lực − 1; nếu ngày đó sớm hơn `date_from` thì lưu trữ (ràng buộc không cho `date_to < date_from` nên ghi riêng `active=False`); nếu ghi `date_to` bị ràng buộc từ chối (tài khoản không còn đủ điều kiện, ví dụ quyền bị tạm treo) thì ghi `date_to` và `active=False` trong một lần ghi.
- **Câu thông báo sửa ở Python (không cần `-u`):** `_compute_permission_notice`, `_compute_scope_warning` (`transfer.py`), `unit_warning` (`scope_grant.py`), `help` và docstring của `permission_hint` (`catalog.py`). XML chỉ gắn tên trường nên không phải sửa. **Chưa xác minh:** tooltip `help=` của `permission_hint` đọc từ mã hay từ bảng `ir.model.fields` (nếu từ bảng thì chỉ đổi sau `-u`; vô hại).
- **Test cũ đã đổi (lý do: hành vi mới):** `test_transfer_e.py::test_permission_notice_does_not_grant_anything` (đổi tên thành `…_before_the_decision_is_applied`; nay khẳng định câu "tự cấp", không còn "KHÔNG tự cấp"; vẫn khẳng định xác nhận chưa cấp gì); `test_scope_warnings.py::test_transfer_does_not_end_the_scope_grant` (thành `test_transfer_ends_the_scope_grant_the_day_before`: quyền kết thúc đến hết hôm trước, trạng thái "Hết hiệu lực", không còn cảnh báo sau khi áp dụng) và `test_transfer_warns_when_destination_is_outside_the_granted_unit` (chuyển xuống bộ môn con của khoa nay cũng cảnh báo; vào đúng đơn vị được cấp thì không). Mới: `tests/test_scope_auto_transfer.py` (tự cấp, tự kết thúc, điều chỉnh, thông báo) và `tests/test_scope_auto_departure.py`.
- **Rủi ro và cách giảm:** nhập nhầm quyết định → chỉ cấp khi đã xác nhận và áp dụng, mọi lần cấp có nhật ký, ghi chú, thu hồi bằng lưu trữ, Ban Giám hiệu thêm việc cần làm; hai trưởng cùng đơn vị → chỉ báo, không tự kết thúc người cũ; người cần giữ quyền cũ → quyền chỉ kết thúc (không xóa), bật lại tay; ngày hiệu lực tương lai → không cấp sớm; hủy quyết định đã xác nhận → chưa cấp gì; lỗi cấp quyền → savepoint lồng, điều chuyển vẫn được áp dụng.
- **Giới hạn đã biết:** chức vụ mới có gợi ý "Khác" không kết thúc vai tự động hiện hành (hạ chức cần Admin tự lưu trữ); quyết định điều chỉnh không khôi phục quyền đã kết thúc; kiêm nhiệm, xóa mềm hồ sơ và "Tạm nghỉ" không tự đổi quyền; điều chuyển đơn vị của người giữ chức mà không có "Lên chức vụ" chỉ kết thúc quyền cũ, không cấp quyền ở đơn vị mới (quyết định d).
- **Việc cần `-u` (đã ghi vào danh sách ở mục "Vận hành và danh sách theo dõi", mục 7):** trường `source_transfer_id` (Many2one `edu.hr.transfer`, `ondelete='set null'`) trên `edu.hr.scope.grant`; bộ lọc "Tự động/Thủ công" và "Quyền lệch đơn vị" ở view Quyền truy cập hồ sơ; hiển thị nguồn quyết định trên form. Làm sau khi sao lưu và được chủ dự án đồng ý (§2.3).
- **Chưa kiểm chứng:** hành vi trên dịch vụ thật và trình duyệt thật (form điều chuyển hiện câu mới, việc cần làm trong giao diện Admin); gửi email (đã tắt bằng `mail_activity_quick_update`, chưa thử trên SMTP thật); cron trên dịch vụ thật (chưa khởi động lại); tác động lên dữ liệu `odoo_education` (các dòng quyền và điều chuyển đã có sẽ chỉ bị tác động khi có quyết định mới được áp dụng sau khi nạp mã).

## Thứ tự và phụ thuộc

A → B → C → D → E → F → G. H chạy song song từ sau B.
B làm trước vì D, E dùng `position_id`; C trước F vì F dùng xóa mềm; D trước E vì lên chức vụ ghi Bổ nhiệm; F sau cùng trong nhóm dữ liệu vì phụ thuộc mọi thứ trước.

## Câu hỏi còn mở (không chặn Đợt B–C; cần trả lời trước khi làm đợt nêu)

1. **Báo cáo PDF** (Danh sách, Sơ yếu lý lịch) có giữ không, khi TK ghi "báo cáo chỉ xem trên màn hình, không xuất file"? Giữ nguyên cho tới khi có quyết định (Đợt G).
2. **`hr.job` có đúng là CHUC_DANH** của ERD không? Điều chuyển/kiêm nhiệm đang dùng nó (Đợt B).
3. **Ngân hàng:** mã dùng `res.partner.bank`/`res.bank` của Odoo; TK ghi "cột thường". Giữ chuẩn Odoo [Call] (Đợt B).
4. **Biến động nhân sự** gồm những gì (vào, chuyển đơn vị, nghỉ, đổi loại?) và theo kỳ nào (Đợt G).
5. **Kiêm nhiệm ở đơn vị B** có cho Trưởng/phó đơn vị B sửa hồ sơ người đó không (đang có, Đợt F).
6. **`edu.hr.salary.history`** đang hiện trên Trang cá nhân dù TK để lương sang giai đoạn 2: giữ hay ẩn (Đợt D).
7. **Admin = `base.group_system`:** TK mô tả Admin quyền cao nhất; CLAUDE.md §5 muốn tách. Giữ hiện trạng (Admin phải kiêm Phụ trách nhân sự).

(Hai câu cũ về script sao lưu và bản sao `odoo.conf` trong thư mục sao lưu đã được giải quyết: script `scripts\backup_odoo_education.ps1` đã tạo; các bản sao lưu cũ không xử lý.)

## Script sao lưu (`scripts\backup_odoo_education.ps1`, đã tạo ở Đợt A)

Bố cục thư mục giữ như các bản cũ: `D:\ERP_EDUCATION_BACKUPS\odoo_education\<yyyy-MM-dd_HHmmss>\` gồm `odoo_education.dump` (custom, `-Fc`), `dump-toc.txt` (`pg_restore --list`), `SHA256SUMS.txt`, `backup-info.json`, `filestore\odoo_education\`.

- Xác thực bằng `pgpass.conf` của người dùng (`--no-password`, `-U odoo_education`, `localhost:5432`); không đọc/in mật khẩu; **không** sao chép `odoo.conf`.
- Kiểm tra: `pg_restore --list` thành công và có các bảng chuẩn; số tệp filestore nguồn = đích; SHA-256 từng tệp; tùy chọn `-VerifyAttachments` đối chiếu `ir_attachment.store_fname` với bản sao filestore (`SELECT` chỉ đọc).
- Nhắc người dùng chạy khi không có phiên đăng nhập nào khác. Không tự dừng/khởi động Odoo, không nâng cấp. Thất bại thì đổi tên thư mục thành `_FAILED`.
- `restore_rehearsal` ghi `false`: script chỉ chứng minh dump đọc được danh mục và filestore khớp, **không** chứng minh khôi phục thành công.
- Đã chạy thật lần đầu 03/12/2026 (`2026-12-03_170436`, thành công sau khi sửa lỗi lệch 1 ký tự do thư mục `OpenERP S.A.` có dấu chấm cuối; chi tiết ở `STATUS.md`). Chạy khi dịch vụ Odoo đang chạy nên không phải bản chụp yên tĩnh; sao lưu lại khi dừng dịch vụ ngay trước nâng cấp thật.

## Kiểm chứng (mỗi đợt)

1. `.\scripts\run_edu_hr_tests.ps1 -Bridge` → báo số test và kết quả thật, không bỏ qua test lỗi.
2. Với đợt B–E: diễn tập migration trên `edu_hr_test_copy` (bản khôi phục của sao lưu, đúng một lần): đối chiếu số hồ sơ, đơn vị, quá trình, tài khoản trước/sau; chạy migration 2 lần; xóa DB thử.
3. Kiểm quyền qua ORM/RPC (không chỉ ẩn menu): người thường, Trưởng/phó, Thư ký, BGH, Phụ trách, Admin.
4. Nghiệm thu bằng trình duyệt trên `.\scripts\start_edu_hr_test_server.ps1` (`http://localhost:8070`).
5. Báo kết quả test → người dùng đồng ý → sao lưu mới thành công → nâng cấp `edu_hr` riêng trên `odoo_education` → kiểm tra chỉ đọc → cập nhật `STATUS.md`.
