# 14. Rà soát mã nguồn `edu_hr` (08/12/2026)

> **Chỉ đọc.** Không sửa mã, không sửa dữ liệu, không `-u`, không khởi động lại dịch vụ, không chạm `odoo_education`. File này chưa commit.
> Nhánh `hoan-thien-edu-hr`, commit `23d6dc04` (Đợt H5a), mã `19.0.2.13.0`.

## 0. Phạm vi và giới hạn (đọc trước)

- **Rà bằng đọc mã và quét tĩnh** (AST/grep các hàm, trường, XML id, action, menu, thành phần JS). **Không chạy lại test** trong lần rà này; số test lấy từ `STATUS.md` (698 test `-Bridge`, xanh ở Đợt H5a).
- **Đọc từng dòng:** `transfer.py`, `concurrent.py`, `departure.py`, `process.py`, `catalog.py`, `hr_version.py`, `hr_department.py`, `res_users.py`, `scope_grant.py`, `dashboard.py`, `personal_view.py`, `organization_chart.py`, `report_service.py`, `work_timeline.py`, `grant_user_wizard.py`, `import_utils.py`, `text_utils.py`, `dates.py`, `ir.model.access.csv`, danh sách `ir.rule`.
- **Đọc ở các lượt trước của phiên này:** `scoped_profile.py` (781 dòng), `hr_employee.py`, `attachment.py`, `attachment_access.py`, `controllers/*`, `http_files.py`, `google_login.py`, `menus.xml`, `personal_view_views.xml`. Lượt này chỉ đối chiếu lại điểm cần thiết.
- **Chưa đọc từng dòng (chưa kiểm chứng):** `wizard/import_wizard.py` dòng 307–608 (`_plan_staff`, luật kiểm tra từng cột); các file JS/XML OWL (chỉ kiểm có được đăng ký/tham chiếu hay không); `09_ton_dog_dot2_dot3.md`, `02`, `05`, `06`, `07`, `08`, `10`, `12`; các file `migrations/`.
- Không thử tấn công động (RPC giả mạo). Kết luận ở mục 5 dựa trên đọc mã và tên test hiện có, **không** phải thử xuyên thủng thực tế.
- Số dòng dẫn theo mã hiện tại; sau khi sửa sẽ lệch.

## 1. Bảng tổng

| Mục | P1 | P2 | P3 | Cộng |
|---|---:|---:|---:|---:|
| 1. Đúng quy trình (lệch quy trình) | 0 | 1 | 2 | 3 |
| 2. Thiếu | 0 | 3 | 3 | 6 |
| 3. Dư | 0 | 0 | 4 | 4 |
| 4. Trùng lặp | 0 | 3 | 6 | 9 |
| 5. Phân quyền | 0 | 0 | 3 | 3 |
| 6. Chất lượng kỹ thuật | 0 | 3 | 4 | 7 |
| 7. Tài liệu lệch mã | 0 | 5 | 2 | 7 |
| **Cộng** | **0** | **15** | **24** | **39** |

**Không tìm thấy lỗ hổng phân quyền hay lỗi nghiệp vụ mức P1 qua đọc mã.** Điểm gần P1 nhất là **1.1** (quyết định điều chuyển không khóa theo trạng thái). Tôi xếp P2 vì người làm được là Phụ trách nhân sự (vai tin cậy); nếu coi Phụ trách là không tin cậy thì nâng lên P1.

Quy ước mức: **P1** sai nghiệp vụ hoặc lỗ hổng quyền; **P2** nên sửa; **P3** dọn dẹp. Cột "`-u`" cho biết cần nâng cấp module hay chỉ cần khởi động lại dịch vụ.

---

## 2. Mục 1 – Đúng quy trình

### Đã đối chiếu và đúng (có bằng chứng)

| Quy trình | Bằng chứng |
|---|---|
| Điều chuyển: Nháp → Đã xác nhận → Đã áp dụng, có Hủy/Bị thay thế; áp dụng bằng `create_version`; cron áp dụng từng quyết định trong savepoint, lỗi ghi vào `apply_error` | `transfer.py:50-56, 166-224, 226-265, 365-376` |
| Chạy lặp không tạo trùng (chỉ mục duy nhất theo nhân sự + ngày hiệu lực, bỏ qua Hủy/Thay thế) | `transfer.py:73-76`, `_apply_position` tìm bổ nhiệm sẵn có `transfer.py:272-282` |
| Điều chỉnh bằng quyết định mới, không xóa lịch sử (bản gốc thành "Đã bị thay thế") | `transfer.py:261-263, 327-352` |
| Kiêm nhiệm: trạng thái theo ngày Bangkok, ngoại lệ Q2 (chỉ thu hồi phần chính kiêm nhiệm đó đã cấp, không thu hồi kiêm nhiệm cũ, chuyển dấu cấp cho kiêm nhiệm còn chạy, có nhật ký) | `concurrent.py:198-221, 284-341` |
| Nghỉ việc/hưu: chỉ Admin kiêm Phụ trách, Nháp → Chờ hiệu lực → Đã áp dụng, khóa tài khoản `Disable` (trừ tài khoản được bảo vệ, có ghi chú + nhật ký + chatter), bắt buộc lý do | `departure.py:60-68, 70-73, 166-237` |
| Hồ sơ có mã không xóa cứng được (H5a) | `hr_employee.py:489-500` |
| 8 quá trình (thời điểm rà soát; từ 16/12/2026 có thêm Xếp bậc), số quyết định bắt buộc khi tạo/sửa (không chặn dòng cũ, không chặn thao tác hệ thống) | `process.py:65-100` |
| Chống mạo danh: Trang cá nhân lấy nhân sự từ `env.user` | `hr_employee.py:322-332`, `personal_view.py:90-93` |
| Q2 đã triển khai trong mã (xem 7.1: tài liệu còn ghi "chưa triển khai") | `concurrent.py:1-10, 284-341` |

### Lệch quy trình

**1.1 – P2 – Quyết định điều chuyển không bị khóa theo trạng thái (sửa và xóa được ở mọi trạng thái, kể cả "Đã áp dụng")**
- Bằng chứng: `models/transfer.py` **không có** `write()`/`unlink()` ghi đè (đã đọc cả 376 dòng); trường `state` (`transfer.py:50-56`) không có `readonly=True`, `effective_date`/`department_to`… cũng không khóa. `security/ir.model.access.csv` dòng `access_edu_hr_transfer_manager` cho Phụ trách `perm_unlink=1`. So sánh: `edu.hr.departure` có `write()` chặn sửa ngoài Nháp (`departure.py:88-98`), ACL `perm_unlink=0`, view `delete="false"` (`departure_views.xml:7, 24`); `edu.hr.concurrent.post` lọc trường máy chủ (`concurrent.py:66-71`).
- Hậu quả: `CLAUDE.md §4` quy định "sửa/hủy quyết định đã áp dụng bằng quyết định điều chỉnh, không xóa lịch sử". Hiện Phụ trách (qua RPC hoặc giao diện) có thể: xóa quyết định đã áp dụng (mất dấu vết, `hr.version` và Bổ nhiệm vẫn còn); ghi thẳng `state='applied'` mà không có `hr.version`/`applied_date`; đổi `effective_date`/`department_to` sau khi áp dụng khiến bản ghi không còn khớp với `hr.version`.
- Đề xuất: thêm `write()` chỉ cho sửa nội dung khi `draft` (cho phép đính kèm), chặn `state` từ người dùng (chỉ qua `action_*`/`system_operation`), `unlink()` chỉ khi `draft`/`cancelled`. Test mới cho từng nhánh.
- `-u`: **không** cho phần `.py`. Ẩn nút "Xóa" trên giao diện (XML) thì cần `-u`; có thể gộp với việc ẩn nút "Xóa" hồ sơ đang chờ từ H5a.

**1.2 – P3 – Định nghĩa "Phụ trách nhân sự" không nhất quán giữa các màn hình**
- Bằng chứng: Dashboard nhận Phụ trách **kể cả không phải quản trị** (`dashboard.py:68`, docstring dòng 5). Màn chủ và Sơ đồ tổ chức đòi **quản trị + Phụ trách** (`res_users.py:223`, `organization_chart.py:34-35`); nghỉ việc đòi `_is_system()` + Phụ trách (`departure.py:63`). Người chỉ có nhóm Phụ trách (không phải quản trị): `_edu_hr_home_action` rơi xuống nhánh phạm vi (`_wide_rights` = có `hr.group_hr_user` ⇒ AccessError) rồi nhánh Trang cá nhân (cần nhóm giảng viên/chuyên viên) ⇒ có thể không có màn chủ. **Chưa kiểm chứng bằng chạy thật.**
- Hậu quả: nếu có tài khoản Phụ trách không phải quản trị, hành vi trang chủ/sơ đồ khác với dashboard; tài liệu (`doc 11`: "Administrator kiêm Phụ trách nhân sự") ngụ ý chỉ có Admin kiêm Phụ trách.
- Đề xuất: chốt một định nghĩa (hỏi người dùng), rồi thống nhất; nếu chỉ Admin kiêm Phụ trách thì dashboard nên đòi thêm quản trị, hoặc ngược lại cho sơ đồ/trang chủ chấp nhận Phụ trách thường.
- `-u`: không (chỉ `.py`).

**1.3 – P3 – "Quá trình công tác" tại trường không có liên kết điều chuyển; ngày kết thúc dùng ngày bắt đầu của phiên bản kế**
- Bằng chứng: `CLAUDE.md §4` nói hiển thị từ `hr.version` + kiêm nhiệm + **liên kết điều chuyển**. `work_timeline.py:14-27` (`_edu_versions`) chỉ dựng từ `hr.version`; `date_to` của giai đoạn = `date_version` của phiên bản kế (không trừ một ngày) nên hai giai đoạn chạm nhau ở cùng một ngày; `work_timeline.py:71-82` chỉ gộp phiên bản + kiêm nhiệm + giai đoạn nhập tay. Phần hiển thị nghỉ việc/hưu có thể nằm ở JS (STATUS.md:345 nói đã làm) – **chưa kiểm chứng**.
- Hậu quả: người xem không thấy số quyết định điều chuyển trong khối Quá trình công tác (số quyết định hiện nằm ở khối quyết định riêng); mốc ngày dễ gây hiểu nhầm.
- Đề xuất: kiểm lại với `08_dot3_qua_trinh_dieu_chuyen.md`; nếu đúng yêu cầu thì thêm `transfer_id`/số quyết định vào dòng `main`, đóng giai đoạn ở ngày trước ngày hiệu lực kế.
- `-u`: không.

---

## 3. Mục 2 – Thiếu

| ID | P | Nội dung | Bằng chứng | `-u` |
|---|---|---|---|---|
| 2.1 | P2 | Nhập Excel chỉ đọc **sheet đầu tiên**; "Excel 4 sheet" (hồ sơ + quá trình) chưa làm. Mất khả năng nhập quá trình hàng loạt. | `wizard/import_utils.py:164` (`workbook.worksheets[0]`); kế hoạch ở `13_ke_hoach_hoan_thien.md:328`; `CLAUDE.md §7` mục H | Có nếu thêm wizard/view mới; không nếu chỉ mở rộng luồng hiện có |
| 2.2 | P2 | Thư mời đặt mật khẩu: lỗi gửi chỉ hiện chữ "chưa xếp được thư mời" trong cột kết quả, không có lối thử lại, không ghi nhật ký máy chủ; SMTP chưa từng xác minh. Tài khoản đã tạo nhưng người dùng không biết cách vào. | `wizard/grant_user_wizard.py:196-209` (nuốt `UserError, ValueError`), `13_ke_hoach_hoan_thien.md:328` | Không |
| 2.3 | P2 | **Test thiếu ở các nhánh quan trọng:** (a) kiêm nhiệm cùng đơn vị, một bản đã đóng ở quá khứ + một bản mở ở tương lai (xem 6.1); (b) cron nghỉ việc khi một quyết định gây lỗi không phải `UserError` (6.2); (c) sửa/xóa điều chuyển đã áp dụng (1.1); (d) hai quyền phạm vi trùng hệt (2.4); (e) Phụ trách không phải quản trị vào màn chủ/sơ đồ (1.2). Test hiện có chỉ phủ trường hợp chồng lấn rõ ràng (`test_concurrent.py:36`, `test_concurrent_e.py:336`). | `tests/` (grep "overlap"), xem mục 2/3 | Không |
| 2.4 | P3 | Không có ràng buộc chống **hai quyền phạm vi trùng hệt** (cùng tài khoản, vai, đơn vị, khoảng ngày): chỉ có `_check_scope_grant`, không có kiểm trùng. Hậu quả: dòng lặp trong danh sách, mục lặp ở systray dashboard. | `models/scope_grant.py:142-165`, `dashboard.py:102-106` | Không (ràng buộc Python); có nếu dùng `models.Constraint` SQL |
| 2.5 | P3 | Bổ nhiệm: chỉ có ràng buộc duy nhất (nhân sự, đơn vị, chức vụ, từ ngày); không chặn hai bổ nhiệm mở cùng đơn vị. Điều chuyển "lên chức vụ" chỉ **cảnh báo** khi có >1 bổ nhiệm mở cũ. Có thể đúng thiết kế – **chưa kiểm chứng** với thiết kế gốc. | `process.py:207-211`, `transfer.py:296-315` | Không |
| 2.6 | P3 | Báo cáo thống kê đầu/cuối năm, in quyết định điều chuyển/kiêm nhiệm, sơ yếu lý lịch đầy đủ theo mẫu ảnh (O1) – STATUS.md còn ghi "Chưa có"; chưa có `i18n/vi.po` (xem 6.3). Đây là việc đã biết, không phải phát hiện mới. | `STATUS.md:472`, `13_ke_hoach_hoan_thien.md:328` | – |

---

## 4. Mục 3 – Dư

Quét tĩnh cho 230 trường, 153 XML id, 3 action client, 4 thành phần đăng ký JS. **Đa số "chỉ xuất hiện một lần" là bình thường** (view/menu/cron/dữ liệu danh mục được nạp bằng cách cài đặt, không cần ai tham chiếu); các thành phần JS đều có đăng ký và được dùng. Danh sách dưới chỉ gồm thứ **thật sự không ai gọi**.

| ID | P | Đối tượng | Dùng ở đâu / không dùng ở đâu | Xóa an toàn? | Cần `-u`? |
|---|---|---|---|---|---|
| 3.1 | P3 | Giao diện form cũ của Trang cá nhân: `ir.actions.act_window` `action_personal_view` (`views/personal_view_views.xml:102`), view form `edu.hr.personal.view.form` (`:5`), `default_get` (`personal_view.py:121-169`), `create` ghi đè (`:482-491`), `action_open_personal_page` (`:171-181`), và khoảng 30 trường lưu của model tạm (`:23-78`, gồm `is_dual_role`, `available_modes`, `view_mode`, `sex`…) | Không menu/JS nào mở `action_personal_view`; chỉ có định nghĩa. **Model `edu.hr.personal.view` vẫn phải giữ** vì `personal_page.js:37,121` gọi `get_personal_page`/`switch_view_mode` trên nó và `report_service.py:53` gọi `_edu_processes`. | Chỉ sau khi xác nhận không có đường dẫn đã lưu (bookmark `/odoo/action-edu_hr.action_personal_view`) và không có test nào dựa vào. Chưa kiểm chứng bookmark. | **Có** (XML + bỏ trường ⇒ bỏ cột) |
| 3.2 | P3 | `scoped_profile.school_dashboard` | `scoped_profile.py:276`; không JS/XML/mã sản phẩm nào gọi; chỉ 4 test (`test_dashboard_access.py:128-136`, `test_scoped_profile.py:50,149`). Dashboard Đợt G đã thay thế. | Có, sau khi sửa/xóa 4 test đó | Không |
| 3.3 | P3 | `transfer.action_supersede` | `transfer.py:354`; không nút/XML/JS; chỉ `test_transfer.py:86`. Hệ thống tự đặt "Đã bị thay thế" khi áp dụng điều chỉnh (`transfer.py:261-263`). | Có, sau khi sửa test | Không |
| 3.4 | P3 | Cột năm cũ `year_from`/`year_to` (Lịch sử bản thân) và `year_start`/`year_end` (Đào tạo) | `process.py:127-128, 167-168`; chỉ migration và test dùng; chú thích trong mã ghi "xóa ở một đợt sau". | Chưa: chờ một đợt riêng, **sao lưu trước**, kiểm migration | **Có** (xóa trường ⇒ Odoo xóa cột) |

Không phát hiện: nhóm quyền thừa (cả `group_edu_hr_lecturer`/`staff` đều được dùng), cron thừa (3 cron đều có hàm), `ir.rule` thừa, route thừa (`google_start`/`google_callback` chỉ do quét báo nhầm vì là route), báo cáo thừa (2 báo cáo đều có action + template), thành phần JS thừa.

---

## 5. Mục 4 – Trùng lặp

### (a) Trùng trong `edu_hr`

| ID | P | Chức năng trùng | Các chỗ | Chỗ chuẩn | Hợp nhất ở đâu | `-u` |
|---|---|---|---|---|---|---|
| 4.1 | P2 | **Ghi nhật ký `edu.hr.audit.log`**: 13 chỗ tự dựng dict cùng bộ khóa (`employee_id, employee_name, staff_code, action, source, user_id, field_name, field_label, old_value, new_value, effective_date`) | `attachment.py:178`, `attachment_access.py:110`, `concurrent.py:277`, `departure.py:244`, `hr_employee.py:319,535`, `hr_version.py:56,75`, `res_users.py:135`, `scoped_profile.py:527,706`, `transfer.py:320` | Chưa có hàm chuẩn; `hr_version._edu_version_audit_rows` (`hr_version.py:34-40`) là gần nhất | Thêm một hàm trên `edu.hr.audit.log` (ví dụ `_edu_log(employee, field, label, old, new, source, effective_date)`) và để 13 chỗ gọi. Thêm cột mới sẽ phải sửa 13 nơi. | Không |
| 4.2 | P2 | **"Tài khoản được bảo vệ"** (không khóa/gỡ nhóm): 5 phiên bản điều kiện khác nhau | `concurrent.py:270-273` (siêu quản trị/admin/system/Phụ trách); `res_users.py:74-96` (người đang thao tác, quản trị, Phụ trách cuối); `departure.py:158` (system/admin); `grant_user_wizard.py:216` (`_is_admin`); `scope_grant.py:80-83,153` (`_wide_rights`) | `res_users._edu_lock_blockers` (đủ điều kiện nhất) | Một hàm duy nhất trên `res.users` trả "lý do bảo vệ hoặc False", các nơi khác gọi. Hiện mỗi chỗ có thể khác nhau tinh vi (ví dụ kiêm nhiệm bảo vệ mọi Phụ trách, còn khóa tài khoản chỉ bảo vệ Phụ trách **cuối**). | Không |
| 4.3 | P2 | **"Kiêm nhiệm đang hiệu lực"**: 4 cách tính | `concurrent.py:198-204` (`_edu_target_state`, chuẩn); `personal_view.py:388-399` (gọi lại hàm chuẩn); `dashboard.py:201-207` (SQL riêng theo ngày, **không lọc công ty**, bỏ `state`); `scoped_profile.py:205` (`_active_posts`) | `_edu_target_state` (theo ngày Bangkok) | Dashboard dùng lại điều kiện của hàm chuẩn hoặc lọc theo `state` + công ty. Hiện số "kiêm nhiệm" của dashboard có thể lệch số ở màn khác khi cron chưa chạy hoặc khi nhiều công ty. | Không |
| 4.4 | P3 | **Nhãn loại nhân sự (Giảng viên/Chuyên viên/Cả hai)**: 4 bản | `personal_view.py:83` (`_compute_staff_type`), `personal_view.py:378-386`, `report_service.py:41-43`, `organization_chart.py:71-72`; nguồn thật là `staff_role` trên `hr.employee` | `hr.employee.staff_role` | Tạo nhãn từ `staff_role` một chỗ. | Không |
| 4.5 | P3 | **Chuẩn hóa NFC** | `catalog.py:24` (`_clean_name`), `import_utils.py:93` (`cell_text`), `http_files.py:50` | `text_utils.py` (hiện chỉ có `norm_text` kiểu NFD để so khớp) | Đưa `nfc()` vào `text_utils.py`, ba nơi gọi. | Không |
| 4.6 | P3 | **Kiểm khoảng thời gian** (đến ≥ từ) | `process.py:55-62` (mixin, chuẩn), `concurrent.py:127-134`, `scope_grant.py:148-149` | `_edu_check_period` | Hai nơi sau gọi mixin (cần mixin dạng hàm tự do hoặc chuyển hàm sang `text_utils`/`dates`). | Không |
| 4.7 | P3 | **Tiện ích nhỏ lặp:** chuẩn hóa mã đơn vị (`hr_department.py:22-25` `_edu_norm_code` vs `import_utils.py:76-78` `norm_code`: một trả `False`, một trả `None`); múi giờ Bangkok (`dates.py:5` chuỗi `'Asia/Bangkok'` vs `departure.py:14` `timezone(timedelta(hours=7))` vs `dashboard.py:42` chuỗi SQL); thoát ký tự `=ilike` (`hr_version.py:96` tự viết, `grant_user_wizard.py:170` tự viết, `res_users.py:238` dùng `tools.escape_psql`) | các file nêu trên | `dates.py`, `tools.escape_psql` của Odoo | Dùng một cách; riêng `escape_psql` là chuẩn của Odoo. | Không |
| 4.8 | P3 | **Giới hạn tệp**: `MAX_BYTES` (`attachment.py`) và giới hạn 11 MiB của route tải lên (`http_files.py`) và kiểm 10 MB phía giao diện JS là ba hằng số riêng | `attachment.py`, `http_files.py`, `static/src/js` | `attachment.MAX_BYTES` | Một nguồn (Python) và giao diện nhận từ máy chủ. | Không |
| 4.9 | P3 | **Điều kiện "là Phụ trách nhân sự"**: hằng `EDU_HR_MANAGER` có 22 chỗ dùng, nhưng viết thẳng chuỗi ở hai nơi; thêm 3 hàm kiểm riêng | chuỗi: `import_wizard.py:100`, `grant_user_wizard.py:84`; hàm: `departure.py:60-68`, `hr_employee.py:334-337`, `report_service.py:64` | `EDU_HR_MANAGER` | Đổi hai chuỗi sang hằng. | Không |

### (b) `edu_hr` làm lại thứ Odoo `hr`/OpenEduCat đã có

Tất cả các mục dưới là **quyết định thiết kế có chủ ý** (đã ghi trong tài liệu); liệt kê để biết, không phải lỗi.

| Chức năng | Của Odoo / OpenEduCat | Của `edu_hr` | Nhận xét |
|---|---|---|---|
| Lịch sử thay đổi hồ sơ | Theo dõi trường của `mail.thread` (chatter) | `edu.hr.audit.log` (che CCCD/MST) | Cần vì che dữ liệu và ghi nguồn; nên giữ. |
| Chức danh/chức vụ | `hr.job` (qua `hr.version.job_id`) | `edu.hr.position` + `job_title` + `position_title` (chữ cũ) | Ba nơi cùng nói "chức vụ/chức danh"; có đồng bộ `_edu_sync_title` nhưng dễ lệch. Nên xác nhận bản cuối cùng ở H. |
| Cấp tài khoản từ hồ sơ | Hành động tạo người dùng trong `hr` | `edu.hr.grant.user.wizard` | Có luật riêng (không cấp cho Tạm nghỉ/nghỉ việc, mời đặt mật khẩu). |
| Nhập Excel | `base_import` | `edu.hr.import.wizard` | Cần vì xem trước, xung đột, `[XOA]`. |
| Trạng thái tài khoản | `res.users.active` | `edu_hr_account_state` (3 mức) đồng bộ hai chiều (`res_users.py:111-211`) | Đã có cổng chống lặp; phức tạp nhưng có test. |
| Chuyển hướng đăng nhập an toàn | `request.redirect(local=True)` và `_get_login_redirect_url` của Odoo | `google_login.safe_local_redirect` (chặt hơn) | Dùng cả hai; không trùng đáng kể. Chi tiết `request.redirect` của Odoo 19 **chưa kiểm chứng**. |

---

## 6. Mục 5 – Phân quyền

Phạm vi so sánh: ma trận F1/F2 hiện nằm ở **`11_quyen_ho_so_theo_pham_vi.md`** và **`13_ke_hoach_hoan_thien.md:207-260`**, **không** nằm trong `03_phan_quyen.md` (xem 7.3).

### Kết quả đối chiếu bốn điểm bạn nêu (đọc mã; chưa thử xuyên thủng)

| Yêu cầu | Kết quả | Bằng chứng |
|---|---|---|
| Trưởng/phó **không** thấy Kỷ luật | **Đúng.** `UNIT_PROCESS` loại Kỷ luật; dashboard bản đơn vị `show_discipline=False` và `list_decisions('discipline')` bị từ chối | `scoped_profile.py:49`; `dashboard.py:85-87, 379-380, 447-449` |
| Thư ký **không** vào dashboard | **Đúng.** `grant_kind != 'head'` ⇒ từ chối; `get_entries` không liệt kê | `dashboard.py:83-84, 105-106` |
| Chủ hồ sơ **không** thấy Nghỉ việc | **Đúng.** Bảng quyết định chỉ 5 loại, không có nghỉ việc; danh sách tệp riêng của chính chủ loại nghỉ việc; chủ hồ sơ không có ACL trên `edu.hr.departure` | `personal_view.py:312-318`; `attachment_access.py` (`_own_decision_files`, `_self_allows` loại departure); `ir.model.access.csv` (departure chỉ `base.group_system`) |
| Tệp Kỷ luật có nhật ký tải | **Đúng cho đường F2** `/edu_hr/attachment/<id>`; ghi log trước khi trả tệp, lỗi ghi log thì không trả tệp | `attachment_access.py:110` (`_log_discipline_download`) |

Các điểm khác đã xem và **không thấy lỗ hổng**:
- Báo cáo PDF: chặn thật ở `_get_report_values` (`report_service.py:62-65` → `hr_employee.py:334-337`), không chỉ dựa vào `group_ids` của action (vốn chỉ ẩn nút).
- Dashboard dùng SQL trực tiếp (bỏ qua ORM rule) nhưng mọi RPC đều qua `_scope()` mặc định từ chối, kiểm `grant_id` đúng kiểu `int`, không cho Phụ trách chọn `grant_id` khác 0 (`dashboard.py:60-87`).
- Sơ đồ tổ chức: kiểm đơn vị thuộc phạm vi cho từng yêu cầu (`organization_chart.py:150-154, 186-196`).
- ACL: không có model nghiệp vụ nào cho nhóm nhân sự thường ngoài `edu.hr.personal.view`; `edu.hr.scope.grant` chỉ `base.group_system`; `edu.hr.departure` không có quyền xóa.

### Phát hiện

**5.1 – P3 – ACL của `edu.hr.personal.view` mở CRUD cho mọi người dùng nội bộ**
- Bằng chứng: `ir.model.access.csv` dòng `access_edu_hr_personal_view_user` (`base.group_user`, 1/1/1/1). Mọi phương thức máy chủ vẫn gọi `_edu_own_profile()` (`hr_employee.py:322-332`) nên **không rò dữ liệu**; đây là phòng thủ chiều sâu.
- Đề xuất: thu hẹp ACL xuống ba nhóm có quyền dùng Trang cá nhân. `-u`: **có** (CSV).

**5.2 – P3 – Không có `ir.rule` công ty cho các quá trình, điều chuyển, kiêm nhiệm**
- Bằng chứng: chỉ có hai rule `rule_edu_hr_scope_grant_company`, `rule_edu_hr_departure_company` (`security/edu_hr_security.xml`). Các model còn lại có `company_id` nhưng ACL Phụ trách nhìn thấy mọi công ty. Không có vấn đề khi chạy một công ty (cấu hình hiện tại); **chưa kiểm chứng** việc có dùng nhiều công ty hay không.
- Đề xuất: ghi nhận là giả định "một công ty" hoặc thêm rule. `-u`: **có** nếu thêm rule.

**5.3 – P3 – Phụ trách tải tệp quyết định qua `/web/content` không để lại nhật ký, kể cả tệp Kỷ luật**
- Bằng chứng: `doc 11` ghi Phụ trách "theo ACL của từng loại bản ghi"; nhật ký tải Kỷ luật chỉ nằm trong route F2 (`attachment_access.py:110`). `ir.attachment` ghi đè kiểm tra `create`/`write` cho `res_model` bắt đầu `edu.hr.` (`attachment.py`), **không** có kiểm tra đọc riêng. **Chưa kiểm chứng bằng chạy thật** rằng Phụ trách tải được qua `/web/content`.
- Hậu quả: yêu cầu "tệp Kỷ luật có nhật ký tải" chỉ đúng với đường F2, không đúng với Phụ trách dùng đường chuẩn.
- Đề xuất: hoặc ghi nhận đây là giới hạn đã chấp nhận (Phụ trách tin cậy), hoặc chặn đọc `edu.hr.discipline` attachment qua `/web/content`. `-u`: không.

---

## 7. Mục 6 – Chất lượng kỹ thuật

**6.1 – P2 – Kiểm chồng lấn kiêm nhiệm báo sai (dương tính giả)**
- Bằng chứng: `concurrent.py:160-171`. Phép tìm thứ nhất lấy **mọi kiêm nhiệm mở (`date_to = False`) cùng nhân sự + đơn vị** mà không so ngày bắt đầu.
- Kịch bản: nhân sự đã có kiêm nhiệm mở tại Khoa A từ 2025; Phụ trách nhập thêm một giai đoạn kiêm nhiệm **đã kết thúc** cũ (01/2020–12/2020) cùng Khoa A ⇒ `ValidationError` "đã có kiêm nhiệm ở đơn vị … trong khoảng thời gian này" dù hai giai đoạn không giao nhau.
- Đề xuất: bỏ phép tìm riêng cho `date_to = False`, dùng một phép tìm `date_from <= end` và `(date_to = False OR date_to >= start)`. Thêm test.
- `-u`: không.

**6.2 – P2 – Cron nghỉ việc chỉ bắt `UserError`/`ValidationError`**
- Bằng chứng: `departure.py:261-269`. Lỗi khác (ví dụ `IntegrityError` do chỉ mục duy nhất, lỗi dữ liệu) làm cả vòng cron dừng và **lặp lại ở lần chạy 5 phút sau**, chặn mọi quyết định xếp sau. So sánh `transfer.py:217` bắt `Exception` và ghi `apply_error` cho từng quyết định.
- Hậu quả: một quyết định "độc" chặn mọi quyết định nghỉ việc/hưu đến hạn; chỉ thấy trong log.
- Đề xuất: bắt `Exception`, `_logger.exception`, và (như điều chuyển) ghi lỗi vào bản ghi để Admin thấy. Thêm test với lỗi không phải `UserError`.
- `-u`: có nếu thêm trường lưu lỗi; không nếu chỉ log.

**6.3 – P2 – Chuỗi tiếng Việt cố định chưa qua `_()`, và chưa có `i18n/vi.po`**
- Bằng chứng: thư mục `i18n/` **không tồn tại** (`CLAUDE.md §9` yêu cầu `i18n/vi.po`); `__manifest__.py` không tham chiếu. Chuỗi thông báo lỗi không bọc `_()`: `process.py:60-62, 87-89`; `attachment.py:72,75,79,81,85,87,98` (7 chuỗi); `grant_user_wizard.py:38,44`; `transfer.py:338,347` (ghi chú và tên action điều chỉnh). Dữ liệu tiếng Việt do máy chủ trả cho giao diện (không phải nhãn trường): `personal_view.py` (tiêu đề/nhãn nhóm `:244-306, 341-372, 408-453, 459-480`, ~100 chuỗi), `report_service.py:41-43`, `work_timeline.py:27, 43, 60, 75-78`.
- Ghi chú về số: quét grep thô cho **~417 chuỗi** có dấu không nằm trong `_()`, nhưng con số này **gồm cả nhãn trường, nhãn `Selection`, `help`** (Odoo tự dịch các loại đó khi có `.po`), nên chỉ dùng làm cận trên. Số chuỗi thực phải bọc là vài chục đến trăm; phần lớn ở `personal_view.py`.
- Hậu quả: Đợt H5 (i18n) sẽ lọt các chuỗi này; giao diện chỉ có một ngôn ngữ cho tới khi sửa.
- Đề xuất: (1) bọc `_()` mọi thông báo lỗi và chuỗi trả cho giao diện (chỉ `.py`, **không `-u`**); (2) sau đó mới sinh `vi.po` (nạp `.po` mới cần `-u` hoặc nạp ngôn ngữ).
- `-u`: bước 1 không; bước 2 có.

**6.4 – P3 – Quét toàn bảng trong vòng lặp (O(n²) khi nhập lô)**
- Bằng chứng: `catalog.py:38-43` (`_check_name_unique` tải **toàn bộ** danh mục cho **từng** bản ghi); `catalog.py:45-53` (`_edu_find` quét toàn bảng mỗi lần gọi); `hr_version.py:90-103` (một truy vấn tìm CCCD cho từng phiên bản).
- Hậu quả: với danh mục nhỏ (hàng chục dòng) không thấy; sẽ chậm dần khi danh mục lớn. Đã đo nhập 1.000 dòng ở H3, không phải vấn đề hiện tại.
- Đề xuất: tải một lần theo lô, hoặc ràng buộc duy nhất ở mức SQL trên cột tên chuẩn hóa. `-u`: không (nếu giữ ở Python).

**6.5 – P3 – Cắt bớt dữ liệu âm thầm trên Trang cá nhân**
- Bằng chứng: `personal_view.py:246-248` mỗi quá trình `limit=50` không sắp xếp tường minh; `personal_view.py:310, 326, 376` quyết định giới hạn 200.
- Hậu quả: nhân sự nhiều dòng sẽ không thấy phần còn lại, không có dấu hiệu "còn nữa".
- Đề xuất: sắp xếp theo `_order` của model (đã có) và thêm cờ `truncated` trong payload. `-u`: không (JS thì cần tải lại tài nguyên, không `-u`).

**6.6 – P3 – Nhập Excel: nuốt lỗi từng dòng không ghi log, hiển thị nguyên văn ngoại lệ**
- Bằng chứng: `import_wizard.py:736-745` (`apply_one` bắt `Exception` và đặt `Lưu thất bại: %s` với `exc`), không `_logger`; `import_wizard.py:751-762` (lô thất bại lùi từng dòng) cũng không log.
- Hậu quả: người dùng có thể thấy thông báo kỹ thuật (tên ràng buộc, SQL); người vận hành không có dấu vết khi lỗi lặp lại.
- Đề xuất: log `exception` với số dòng, hiển thị thông báo gọn cho người dùng. `-u`: không.

**6.7 – P3 – Đặt tên không đồng nhất**
- Bằng chứng: `hr_employee.py:339` `edu_hr_work_timeline` (không gạch dưới, thành phương thức công khai/RPC được) khác chuẩn `_edu_*` ở mọi nơi; `action_close` (`concurrent.py:255`) bên cạnh `_edu_close`; `edu.hr.personal.view` vs "Trang cá nhân/personal_page".
- Đề xuất: đổi `edu_hr_work_timeline` thành `_edu_work_timeline` (sửa chỗ gọi ở `report/edu_hr_reports.xml:125`, ảnh hưởng báo cáo ⇒ **cần `-u`** vì sửa XML). Việc đặt tên còn lại để sau.

**Đã kiểm, không thấy vấn đề:** ngày theo giờ Bangkok nhất quán (`dates.py`, SQL `AT TIME ZONE` trong dashboard); chỉ mục duy nhất `models.UniqueIndex`/`models.Constraint` đúng cú pháp Odoo 19; dùng `group_ids`; ContextVar thay vì context ORM cho các cổng máy chủ; cron có savepoint; không có `commit()` thủ công trong mã sản phẩm (grep).

---

## 8. Mục 7 – Tài liệu lệch mã

**7.1 – P2 – `CLAUDE.md:45`: ngoại lệ Q2 ghi "chưa triển khai, thuộc Đợt E"**
- Mã đã triển khai (`concurrent.py:1-10, 284-341`), `STATUS.md` ghi Đợt E hoàn tất và đã nâng cấp 2.12.0. Câu cuối "cho tới khi triển khai, mã hiện tại vẫn chỉ cảnh báo" **sai**.

**7.2 – P2 – `CLAUDE.md:40`: "`edu_hr` đã cài bản 19.0.2.8.2"**
- Manifest và DB thật là `19.0.2.13.0` (STATUS.md: F1 nâng cấp 2.12.0 → 2.13.0 ngày 05/12/2026). Câu "`edu_hr_openeducat` chưa cài" cần xác minh lại trước khi giữ.

**7.3 – P2 – `03_phan_quyen.md` không chứa ma trận F1/F2 và có ba dòng lỗi thời**
- Ma trận quyền theo vai (BGH, Trưởng/phó, Thư ký) nằm ở `11_quyen_ho_so_theo_pham_vi.md` và `13_ke_hoach_hoan_thien.md:207-260`; `03` chỉ có đoạn tóm tắt (mục "Quyền theo phạm vi") và bảng "Ma trận quyền (Đợt 1)" gồm hai vai.
- Dòng 38: "chưa chặn ở Đợt 1 … bắt buộc" – nay đã chặn bằng `_EDU_BLOCKED` (`res_users.py:31-45, 213-217`).
- Dòng 39: "Ghi trực tiếp lên `hr.version` chưa vào nhật ký (Đợt 3)" – nay đã có (`hr_version.py:42-76`).
- Dòng 40: "`list_db=True`, `dbfilter` rỗng" – `CLAUDE.md:113` ghi đã `list_db=False`, `dbfilter=^odoo_education$` (chỉ còn `http_interface=0.0.0.0`).
- Đề xuất: thêm bảng F1/F2 hoặc trỏ rõ sang `11`/`13`, sửa ba dòng.

**7.4 – P2 – `STATUS.md` có nhiều đoạn cũ trộn với đoạn mới**
- Dòng 1: tiêu đề "(Đợt 1 + 2 + 3 + 4)". Dòng 409 và 522: "106 test" (hiện 698). Dòng 480-481: "chưa cài `edu_hr` vào `odoo_education`… `list_db=True`". Dòng 470-489 ("Hạn chế ghi nhận trước bản cài đầu", "Quyết định kỹ thuật tự chọn") không còn đúng ở nhiều ý. Đầu file (H2, H5a) ghi "CHƯA nạp vào dịch vụ thật" trong khi dịch vụ đã khởi động lại ngày 08/12/2026 và đã kiểm chỉ đọc.
- Đề xuất: cập nhật trạng thái H2/H5a, đánh dấu phần "trước bản cài đầu" là lịch sử.

**7.5 – P2 – `13_ke_hoach_hoan_thien.md` còn mô tả thứ đã xong như việc chưa làm**
- Dòng 326: "Đăng nhập Google đầu-cuối … chưa thử đầu-cuối (`test_google_login.py` chỉ 4 test)" – STATUS.md (H2) ghi hai lần đăng nhập Google thật ngày 07/12/2026 thành công; nay có thêm `test_google_leeway.py`, `test_google_redirect.py`.
- Mục H2 và H5a vẫn ghi "mã xong, chưa nạp vào dịch vụ thật" (xem 7.4).

**7.6 – P3 – `04_nhap_excel.md`: chưa đối chiếu luật cột nhân sự với mã**
- Tôi chưa đọc `import_wizard.py:307-608` từng dòng nên **chưa kiểm chứng** các câu "tự sinh mã (số lớn nhất + 1, ≥ 4 chữ số)", "Tạm nghỉ: ngày hiệu lực chưa bắt buộc (cảnh báo)", "ngày hiệu lực chỉ nhận ≤ hôm nay". Các luật khác của tài liệu (NFC, 1.000 dòng, lô 50) khớp `import_utils.py:11-16, 91-94`.

**7.7 – P3 – `09_ton_dog_dot2_dot3.md` và các tài liệu `02, 05–08, 10, 12` chưa đọc lại**
- `CLAUDE.md §7` đã ghi `09` là tồn đọng "chưa nghiệm thu đầy đủ". **Chưa kiểm chứng** tài liệu nào còn đúng.

---

## 9. Năm việc nên làm trước

| # | Việc | Mã | Vì sao trước | `-u` |
|---|---|---|---|---|
| 1 | **Khóa quyết định điều chuyển theo trạng thái** (`write`, `state`, `unlink`) + test | 1.1 | Khép lỗ hổng gần P1 nhất, đúng quy tắc "không xóa lịch sử" | Không (chỉ `.py`) |
| 2 | **Sửa cron nghỉ việc (bắt lỗi rộng + log) và kiểm chồng lấn kiêm nhiệm** + test cho cả hai | 6.2, 6.1 | Hai lỗi tiềm ẩn nhỏ, sửa rẻ, tránh chặn hàng loạt hoặc chặn nhập dữ liệu hợp lệ | Không |
| 3 | **Cập nhật tài liệu**: `CLAUDE.md` (Q2, phiên bản), `03_phan_quyen.md` (ma trận F1/F2 + ba dòng cũ), `STATUS.md` và `13` (trạng thái nạp H2/H5a, Google đầu-cuối) | 7.1–7.5 | Tài liệu là căn cứ của mọi đợt; đang dẫn sai | Không |
| 4 | **Gom hàm ghi nhật ký và hàm "tài khoản được bảo vệ"**; đồng nhất định nghĩa "Phụ trách nhân sự" (hỏi bạn trước) | 4.1, 4.2, 1.2 | Giảm 13 + 5 điểm sửa trước khi thêm tính năng; có thể có hành vi lệch giữa các chỗ | Không |
| 5 | **Bọc `_()` mọi thông báo và chuỗi trả cho giao diện** (chưa sinh `.po`) | 6.3 | Làm trước H5; chỉ `.py` nên rủi ro thấp, rồi mới tới bước `vi.po` | Không (bước `.po` sau: có) |

Việc cần `-u` nên gom vào **một lần nâng cấp** về sau (ẩn nút "Xóa" chuẩn của H5a, 3.1, 3.4, 5.1, 6.7, `vi.po`); mỗi lần nâng cấp vẫn phải sao lưu cả DB + filestore và xin bạn đồng ý theo quy tắc §2.3.

**Không làm trong lượt này:** không sửa mã, không sửa tài liệu khác, không commit file này.
