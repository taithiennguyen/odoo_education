# STATUS – Module Nhân sự `edu_hr` (Đợt 1 + 2 + 3 + 4)

## Đợt F – Phân quyền theo phạm vi đầy đủ (05/12/2026) — chia F1 và F2

- Người dùng duyệt 15 quyết định (05/12/2026); chi tiết, ma trận quyền và whitelist: `documentation/edu_hr/13_ke_hoach_hoan_thien.md`, mục "Đợt F – Quyết định đã duyệt". **F1** (19.0.2.13.0) và **F2** (tải lên/xuống file theo phạm vi, file chính chủ, log tải file kỷ luật) mỗi phần có báo cáo và xin đồng ý nâng cấp riêng.
- **Chưa làm / cần đo sau (L7, hiệu năng):** `edu.hr.scoped.profile._main_versions` nạp mọi `hr.version` của công ty ở mỗi lần gọi (danh sách, đọc hồ sơ, sơ đồ tổ chức). Với 55 hồ sơ không đáng kể; **cần đo khi vượt 1.000 hồ sơ**. Chưa làm.
- **5 hồ sơ đang dùng có mã nhưng chưa có đơn vị chính** (`SELECT` chỉ đọc 04/12/2026): id 2 `TEST-HR-PT`, id 3 `TEST-HR-GV` (tài khoản uid 8 đang giữ quyền `deputy_subject`), id 4 `TEST-HR-CV`, id 5 `TEST-HR-KN` (cả bốn là hồ sơ thử), id 56 mã `0003`. Không Trưởng/phó nào thấy các hồ sơ này; Admin xử lý (quyết định 14).

### F1 nâng cấp thật `odoo_education` 2.12.0 → 2.13.0 (05/12/2026, người dùng đồng ý) — ĐÃ NÂNG CẤP và đã kiểm sau khởi động (xem bên dưới)

0. **Sửa test cứng ngày** (commit `596ed742`): ngày kịch bản của 6 file (`test_transfer_e`, `test_concurrent_e`, `test_personal_concurrent`, `test_departure`, `test_soft_delete`, `test_dot_e_migration`) nay dịch theo ngày chạy thật bằng `sd`/`sdt`/`st` trong `tests/common.py`. `run_edu_hr_tests.ps1 -Bridge`: **416 test, 0 lỗi**; chạy lại với đồng hồ Python giả lập 10/03/2027 (freezegun bao ngoài tiến trình Odoo; đồng hồ PostgreSQL không giả lập được): **416 test, 0 lỗi**. Hai file test còn ngày cứng (`test_account_migration`, `test_import_staff`) là dữ liệu tĩnh trong quá khứ, không phụ thuộc đồng hồ.
1. Người dùng dừng `odoo-server-19.0` (`Stopped`, 0 tiến trình python, cổng 8069 đóng, 0 kết nối vào DB). Sao lưu yên tĩnh **`D:\ERP_EDUCATION_BACKUPS\odoo_education\2026-12-05_134501`**: dump 10,3 MB, SHA-256 khớp `SHA256SUMS`, `pg_restore --list` thành công (13.551 mục), filestore **547/547 tệp checksum khớp**, 1.164 tham chiếu `ir_attachment` đều có tệp, `odoo_conf_copied=false`. **Giữ làm bản quay lui.**
2. **Diễn tập trên chính bản sao lưu này** (ở 2.12.0) vào `edu_hr_test_copy`: khôi phục đúng một lần (24 s), filestore 547/547 tệp 0 khác SHA-256, bản khôi phục **giống hệt** DB thật (snapshot 16 bảng, 0 khác biệt); `neutralize`; migration chạy 2 lần: exit 0, 0 ERROR; lần 2 giống hệt lần 1; khác biệt duy nhất so với bản khôi phục là phiên bản `edu_hr` và cron 31 bị tắt bởi `neutralize` (hành vi của lệnh neutralize, đã thấy ở lần diễn tập trước); tình huống `nextcall` xa (chỉ trên bản sao): lần 3 rút ngắn, lần 4 không đổi. Kiểm chức năng bằng `odoo-bin shell` (rollback) cho **cùng kết quả** lần diễn tập trước: uid 15 (Hiệu trưởng) trạng thái `effective` (không Tạm treo), đọc đủ 53 hồ sơ, chỉ đọc 3 loại quyết định; uid 8 chỉ thấy 3 hồ sơ của đơn vị 109. Đã xóa DB + filestore bản sao.
3. **Nâng cấp thật:** `odoo-bin -c odoo.conf -d odoo_education -u edu_hr --stop-after-init --no-http --max-cron-threads=0` — **exit 0, 16 giây, 0 ERROR/CRITICAL/Traceback** (log `%TEMP%\edu_hr_test\upgrade_odoo_education_2_13_0.log`; 6 WARNING = manifest `test_addon` có từ trước). Snapshot chỉ đọc trước/sau (16 bảng, phiên bản module, cron): khác biệt **duy nhất** là `edu_hr` 19.0.2.12.0 → 19.0.2.13.0; 2 dòng quyền phạm vi (uid 8 `deputy_subject`, uid 15 `rector`) không đổi, filestore 547 tệp, 0 module dở dang. Migration `nextcall` là no-op trên bản thật (cron 30 đã tự chạy lại).
- **Kiểm sau khi người dùng khởi động lại dịch vụ (05/12/2026, chỉ đọc):** `http://localhost:8069/web/login` và `http://localhost:8069/edu_hr/login` đều **HTTP 200**. Log khởi động (từ dòng "Odoo version" 06:51:55 UTC): registry nạp 100 module trong 4,5 s, **0 truy vấn cập nhật lược đồ**, **0 ERROR/CRITICAL/Traceback, 0 WARNING**. `edu_hr` = `installed 19.0.2.13.0`; **100 module `installed`, 0 dở dang**; `edu_hr_openeducat` vẫn `uninstalled`. Số liệu: `res_users` 14 (8 đang hoạt động), `hr_employee` 55 (53 đang dùng), `ir_attachment` 1.457 (1.164 trong filestore), filestore 547 tệp (không đổi). **Hiệu lực 2 dòng quyền phạm vi** (tính theo đúng luật của mã bằng SQL chỉ đọc, giờ Bangkok, có xét nhóm quyền rộng qua `res_groups_implied_rel`): dòng 2 (uid 8, `deputy_subject`) và dòng 3 (uid 15, `rector`) đều **`effective`; uid 15 KHÔNG ở trạng thái Tạm treo** (không có quyền HR/quản trị rộng). Cron 30, 31, 32 đều chạy mỗi 5 phút (`lastcall` 13:55–13:58 giờ +07). Giao diện F1 **chưa được người dùng nghiệm thu** (F2 chưa làm).
- **Đăng nhập Google thất bại ở bước xác thực token (05/12/2026 13:54 và 13:55, người dùng thử tài khoản 23126130, hồ sơ id 57 / uid 15):** log `edu_hr Google callback rejected: stage=identity error=ImmatureSignatureError`. Không liên quan nâng cấp F1 (`google_login.py` và `controllers/google.py` không đổi trong F1; lỗi xảy ra ở bước `identity`, trước khi tra hồ sơ) và không do dữ liệu tài khoản (hồ sơ đang công tác, email công việc trùng tên đăng nhập, tài khoản active). Nguyên nhân: `jwt.decode(...)` ở `google_login.py` không đặt `leeway` (mặc định 0) nên claim `iat` của Google lớn hơn đồng hồ máy dù chỉ 1 giây là bị từ chối; đo lúc 13:57: đồng hồ máy chậm khoảng 1–2 giây so với giờ Google (header `Date`), `w32tm` không báo nguồn đồng bộ. **Chưa sửa** (đổi hành vi xác thực, chờ người dùng quyết): đề xuất (a) đồng bộ lại đồng hồ Windows, (b) thêm `leeway` nhỏ (ví dụ 60 giây) vào `jwt.decode` kèm test. Chưa xác minh bằng lần đăng nhập thành công sau khi đồng bộ đồng hồ.
- **Sửa đăng nhập Google: chịu lệch đồng hồ 30 giây (05/12/2026, người dùng duyệt, commit `google_login.py` + `tests/test_google_leeway.py`) — MÃ XONG, TEST ĐẠT, CHƯA nạp vào dịch vụ đang chạy.** `jwt.decode` trong `exchange_identity` có thêm `leeway=ID_TOKEN_LEEWAY_SECONDS` (= 30). **Không đổi gì khác** trong luồng đăng nhập (thuật toán RS256, người nhận, nhà phát hành, claim bắt buộc, nonce, email đã xác minh, controller). Không đổi lược đồ, không migration, không cần `-u` và không cần sao lưu: **chỉ cần khởi động lại dịch vụ** (`addons_path` thật đã trỏ `D:\ERP_EDUCATION\dev_addons`). 10 test mới (`TestGoogleIdTokenLeeway`, ký token bằng khóa RSA tạm, không gọi mạng): `iat` lệch 1/2/5/20 giây phải qua, lệch 40/120/3600 giây bị `ImmatureSignatureError`; token hết hạn 1/5/20 giây trước vẫn qua, hết hạn 40/120/3600 giây bị `ExpiredSignatureError`; sai người nhận, sai nhà phát hành, thiếu từng claim bắt buộc, sai nonce, email chưa xác minh, email sai dạng, chữ ký của khóa khác, token HS256 đều vẫn bị từ chối. **Test viết trước, đỏ đúng lý do:** 4 ca `iat` lệch nhỏ + 3 ca hết hạn nhỏ + ca "giữ nguyên" (lỗi `ImmatureSignatureError`/`ExpiredSignatureError`) và ca hằng số `None != 30`; các ca "phải từ chối" đã xanh sẵn vì hành vi cũ đã đúng. `run_edu_hr_tests.ps1 -Bridge`: **426 test, 0 thất bại, 0 lỗi** (trước đó 416). Giới hạn: leeway cũng áp cho `exp`, nên token hết hạn dưới 30 giây vẫn được nhận; chưa kiểm đăng nhập Google thật (cần người dùng khởi động lại dịch vụ rồi thử lại; nếu vẫn lỗi `ImmatureSignatureError` thì đồng hồ lệch hơn 30 giây và cần đồng bộ đồng hồ Windows).

### F1 (mã `19.0.2.13.0`, commit `3b5dccfe`, docx `fa42e708`) — MÃ XONG, TEST ĐẠT, ĐÃ DIỄN TẬP MIGRATION (lần đầu, từ sao lưu `2026-12-04_182053`); đã nâng cấp `odoo_education` ở mục trên

- **Đã làm:** vai **Thư ký khoa** (`secretary_faculty`, chỉ Khoa, không Viện/Bộ môn); bảng khả năng theo vai × kiểu phủ (`_Caps`: toàn trường / đơn vị chính / chỉ kiêm nhiệm) trong `models/scoped_profile.py`; RPC mới `list_processes`, `create_process`, `update_process`, `delete_process`, `set_work_status`, `get_process_options` với whitelist đóng 7 model và kiểm kiểu từng trường; bỏ `position_title` khỏi whitelist; chặn ghi vào hồ sơ của chính mình, tài khoản quản trị/HR và người đang giữ vai phạm vi (ngoại lệ: BGH nhập quyết định cho người giữ vai, không cho chính mình); người chỉ có kiêm nhiệm tại đơn vị chỉ thấy tóm tắt + Bổ nhiệm tại đơn vị (chỉ đọc) và kết thúc kiêm nhiệm (Trưởng/phó); Thư ký không xóa và không kết thúc kiêm nhiệm; xóa bản ghi quá trình chỉ khi do chính mình nhập; mỗi thao tác quá trình ghi `edu.hr.audit.log` (nguồn `scoped_profile`); cảnh báo nổi bật (chỉ cảnh báo): `account_warning`, `unit_warning` và trạng thái hiệu lực mới `suspended` ở Quyền truy cập, `scope_warning` ở Điều chuyển (form và danh sách); giao diện OWL "Không gian nhân sự": khối Trạng thái công tác, khu Quá trình (7 danh sách thêm/sửa/xóa theo quyền); migration `19.0.2.13.0` chỉ rút ngắn `nextcall` cron điều chuyển (`models/dot_f_migration.py`); sửa RD docx (dòng Ban Giám hiệu, Nhân sự, Thư ký khoa).
- **Test:** `run_edu_hr_tests.ps1 -Bridge` (DB tạm tự xóa): **416 test, 0 thất bại, 0 lỗi** (mốc trước 344; thêm 72 test ở `test_scope_matrix.py`, `test_scope_isolation.py`, `test_scope_warnings.py`, `test_scope_migration.py`). **Test viết trước mã, lần chạy đỏ: 147 lỗi/thất bại** (9 failed + 138 error) trên 410 test, tất cả đúng lý do thiếu tính năng (thiếu RPC, vai, trường cảnh báo, migration); riêng 1 lỗi không do F1 (xem dưới). Log chỉ còn 2 dòng `ERROR ... edu_hr_dept_map` có từ trước (test ràng buộc 1–1 của cầu nối). Ghi chú trung thực: lượt chạy thử sau khi viết mã còn 10 lỗi do chính hàm trợ giúp test của tôi (`assertRaises` của Odoo không nhận tuple lớp lỗi) và 1 test `get_process_options` viết sau; đã sửa test, không sửa mã để che.
- **Test cũ phải sửa:** `test_transfer_e.test_system_supersede_is_not_blocked_by_missing_number_on_row_one_like` chỉ lỗi đúng ngày 05/12/2026 (cứng `create_version` ngày `2026-12-05` trùng ngày version tạo ở `setUpClass` = hôm nay thật → lỗi đã biết "`create_version` trả version cùng ngày"). Đổi ngày cứng sang `2026-12-09`; vẫn là phụ thuộc ngày thật (sẽ trùng vào đúng 09/12/2026) — **chưa xử lý gốc**.
- **Diễn tập migration 2.12.0 → 2.13.0** (05/12/2026), từ sao lưu yên tĩnh mới nhất `2026-12-04_182053` (ở **2.11.0**, trước Đợt E) vào `edu_hr_test_copy`: checksum dump khớp `SHA256SUMS`; `pg_restore` exit 0, đúng một lần (25 s); filestore chép vào thư mục mang tên DB thử, **549/549 tệp, 0 khác SHA-256**; `odoo-bin neutralize` + `--no-http --max-cron-threads=0`. Bản sao được nâng 2.11.0 → 2.12.0 bằng mã Đợt E (commit `4d39fef2`, trích bằng `git archive`) trước, rồi mới diễn tập 2.12.0 → 2.13.0 bằng mã F1 (đây cũng là đường nâng cấp thật).
  - **Lần 1 và lần 2** (đặt lại `latest_version` về 2.12.0 chỉ trên bản sao): exit 0, **0 ERROR/CRITICAL/Traceback**; snapshot (số dòng + md5 toàn dòng của `hr_employee`, `hr_version`, `hr_department`, `res_users`, `res_groups_users_rel`, `edu_hr_scope_grant`, `edu_hr_transfer`, `edu_hr_departure`, `edu_hr_concurrent_post`, `edu_hr_reward`, `edu_hr_training`, `edu_hr_appointment`, `edu_hr_position`, `edu_hr_audit_log`, `edu_hr_status_log`, `ir_attachment`): khác biệt **duy nhất** so với 2.12.0 là phiên bản `edu_hr` 2.12.0 → 2.13.0; lần 2 **giống hệt** lần 1. Ở trạng thái thật của bản sao, cron 30 có `nextcall` đã qua nên migration **không** rút ngắn gì.
  - **Tình huống `nextcall` xa** (chỉ trên bản sao): đặt `nextcall` = hiện tại + 7 giờ; lần 3 rút ngắn về hiện tại (log: `nextcall ... 13:14:29 -> 06:14:41`), lần 4 không đổi gì; khác biệt so với 2.12.0 chỉ còn phiên bản và `nextcall` cron 30; cron khác không đổi.
  - **Kiểm chức năng trên dữ liệu có hình dạng thật** (`odoo-bin shell`, rollback; bản sao không đổi sau đó, 0 khác biệt snapshot): Hiệu trưởng (uid 15) đọc đủ 53 hồ sơ, chỉ đọc được Bổ nhiệm/Khen thưởng/Kỷ luật, bị từ chối sửa hồ sơ, đổi trạng thái, nhập Đào tạo, xóa Khen thưởng; Phó bộ môn (uid 8) chỉ thấy đúng 3 hồ sơ có đơn vị chính 109, bị từ chối Kỷ luật và Lương, tạo rồi xóa bản ghi của mình có nhật ký (`create_uid=8`), hồ sơ của chính uid 8 không nằm trong tập đọc được; uid 9, 10, 14 (không có quyền phạm vi) bị từ chối; cảnh báo `unit_warning` hiện đúng trên quyền của uid 8 (hồ sơ chưa có đơn vị chính). Đã **xóa bản sao + filestore thử**: không còn DB `edu_hr_test*`; thư mục filestore chỉ còn `odoo_education` (547 tệp).
- **Chưa kiểm / hạn chế:** giao diện OWL mới **chưa mở bằng trình duyệt** (chỉ kiểm cú pháp JS bằng `node --check` và XML parse được; cần nghiệm thu thủ công: khối Trạng thái công tác, khu Quá trình, cảnh báo ở Quyền truy cập/Điều chuyển); chưa kiểm đăng nhập Google đầu-cuối; không chạy test trên `odoo_education`. Trên `odoo_education` cron 30 **đã tự chạy lại** (`lastcall` 05/12 13:16, chu kỳ 5 phút) nên migration `nextcall` trên bản thật sẽ là no-op; vẫn giữ để an toàn.
- **Việc cần người dùng quyết:** đồng ý nâng cấp `odoo_education` 2.12.0 → 2.13.0 (cần dừng dịch vụ để sao lưu yên tĩnh mới theo CLAUDE.md §2.3). F2 (file) làm sau khi F1 được nâng cấp hoặc song song theo ý bạn.

## Chỉnh sửa nhỏ sau Đợt E (04/12/2026) — commit `4d39fef2`: MÃ XONG, **chưa nạp vào dịch vụ đang chạy**

- **Trang cá nhân, khối "Nghiệp vụ chuyên viên"** (`models/personal_view.py`): nếu nhân sự có kiêm nhiệm **đang hiệu lực** thì "Vị trí công việc / Chức vụ / Đơn vị công tác" lấy từ kiêm nhiệm (nhiều kiêm nhiệm thì liệt kê từng cái, nhãn "Kiêm nhiệm N – …"); không có thì như cũ (đơn vị chính). Khối "Thông tin công tác" bên trái không đổi. Kiêm nhiệm chờ hiệu lực/đã kết thúc không hiện. "Đang hiệu lực" tính theo **ngày Bangkok**, không dựa vào `state` lưu sẵn (cron chỉ đồng bộ mỗi 5 phút). Kiêm nhiệm không có chức danh hiện "—" (không mượn chức danh của đơn vị chính). Chỉ trả 3 trường hiển thị của chính nhân sự đăng nhập.
- **Tên hiển thị `edu.hr.concurrent.post`** (`models/concurrent.py`, `_compute_display_name`): "Tên nhân sự – Tên đơn vị kiêm nhiệm" thay cho `edu.hr.concurrent.post,<id>`.
- **Không đổi lược đồ, không migration, không đổi dữ liệu** (đã kiểm `git diff 0b808b1d..4d39fef2`: chỉ 2 file `models/*.py` + test; không có trường/ràng buộc/chỉ mục/XML/CSV/manifest mới; `display_name` là trường sẵn có không lưu cột). Phiên bản module giữ `19.0.2.12.0`. **Chỉ cần khởi động lại dịch vụ để nạp mã mới, không cần `-u`** (`addons_path` thật đã trỏ thẳng `D:\ERP_EDUCATION\dev_addons`, xác minh từ dòng "addons paths" của log khởi động).
- **Test:** `run_edu_hr_tests.ps1 -Bridge`: **344 test, 0 thất bại** (Đợt E: 332; thêm 12, viết trước: 7/12 đỏ đúng lý do). Log chỉ còn 2 dòng `ERROR … edu_hr_dept_map` có từ trước.
- **Chưa kiểm:** giao diện bằng trình duyệt.

## Đợt E – Điều chuyển và Kiêm nhiệm (04/12/2026) — HOÀN TẤT: ĐÃ nâng cấp `odoo_education` 2.11.0 → 2.12.0 (mã `19.0.2.12.0`)

- **Nâng cấp thật (người dùng đồng ý 04/12/2026, theo đúng trình tự §2.3):**
  1. Người dùng dừng dịch vụ (`Stopped`, không còn python, cổng 8069 đóng). Sao lưu yên tĩnh **`D:\ERP_EDUCATION_BACKUPS\odoo_education\2026-12-04_182053`**: dump 10,3 MB, SHA-256 khớp `SHA256SUMS`, `pg_restore --list` thành công (13.534 mục), filestore **549/549 tệp checksum khớp**, 1.164 tham chiếu `ir_attachment` đều có tệp, `odoo_conf_copied=false`. **Giữ làm bản quay lui** (đã khôi phục thật vào bản sao diễn tập và đọc được).
  2. **Diễn tập thêm một lần trên chính bản sao lưu này** (ở 2.11.0) vào `edu_hr_test_copy`: bản khôi phục **giống hệt** DB thật (snapshot 12 bảng không lệch), filestore 549/549 tệp 0 khác SHA-256, `neutralize`; chèn dữ liệu giả chỉ vào bản sao; migration chạy 2 lần: exit 0, 0 ERROR; lần 2 giống hệt lần 1; kết quả giống lần diễn tập trước (cùng số: `transfer_no_decision=4`, `post_no_decision=4`, `post_no_position=4`, `post_not_lecturer=1`, `post_same_as_main=1`, 8 kiêm nhiệm cũ → `legacy_post`). Chỉ khác `edu_hr_audit_log` 81 thay vì 79 dòng (do dữ liệu thật ở bản sao lưu mới, snapshot DB thật cũng là 81). Bản sao và filestore thử **đã xóa**.
  3. Nâng cấp `odoo_education`: `odoo-bin -c odoo.conf -d odoo_education -u edu_hr --stop-after-init --no-http --max-cron-threads=0` — **exit 0, 12 giây, 0 ERROR/CRITICAL/Traceback** (log `%TEMP%\edu_hr_test\upgrade_odoo_education_2_12_0.log`; 7 WARNING = 6 dòng manifest `test_addon` có từ trước + 1 dòng `transfer_no_decision = 1`). Snapshot trước/sau nâng cấp (12 bảng, nhóm người dùng, đính kèm): khác biệt **duy nhất** là `edu_hr` 2.11.0 → 2.12.0; điều chuyển id 1 **không đổi** (md5 giống hệt).
- **Kiểm sau khi người dùng khởi động lại dịch vụ (04/12/2026, chỉ đọc, ~11:25 UTC khởi động, kiểm lúc ~12:00 UTC):**
  - `http://localhost:8069/web/login` và `http://localhost:8069/edu_hr/login` đều **HTTP 200**.
  - Log khởi động (PID 13288, 207 dòng đến lúc kiểm): registry nạp 100 module trong 2,2 s, **0 truy vấn cập nhật lược đồ**, **0 ERROR/CRITICAL/Traceback, 0 WARNING**.
  - `edu_hr` = `installed 19.0.2.12.0`; **100 module `installed`, 0 dở dang**.
  - `res_users` 14 (8 đang hoạt động); `hr_employee` 55 (53 đang dùng); `ir_attachment` 1.457 (1.164 trong filestore); filestore 547 tệp.
  - **Filestore 549 → 547:** 2 tệp biến mất đều **không được DB tham chiếu** (0 tham chiếu), gồm 1 tệp `3e/3e94…` và bản đánh dấu cùng tên trong thư mục `checklist/` của Odoo, tức là **rác mồ côi do Odoo tự dọn** (khác Đợt D, lần này có dấu `checklist/` xác nhận). Hiện: 0 tệp DB tham chiếu mà thiếu trên đĩa, 0 tệp trên đĩa mà DB không tham chiếu. Bản sao lưu `2026-12-04_182053` vẫn giữ 549.
- **Điều chuyển id 1 — đã đổi SAU khi khởi động lại, do chính người dùng:** `decision_no` từ trống thành **`01`** (`write_uid=2`, `write_date` 11:27:16 UTC, sau khi dịch vụ khởi động 11:25). Mọi trường còn lại không đổi (nhân sự 0787, 64→111, hiệu lực 30/11/2026, `applied`, version 58, `apply_error` rỗng). Md5 trước và ngay sau nâng cấp giống hệt nhau, nên **nâng cấp/migration không đụng dòng này**; đây là thao tác người dùng đúng luật số quyết định của Đợt E. (Lưu ý: "điều chuyển id 1 không đổi" chỉ đúng đến lúc nâng cấp, không đúng đến hiện tại.)
- **Hoạt động thật của người dùng sau khởi động (dữ liệu thật, không do tôi tạo):** kiêm nhiệm id 2 (nhân sự 0004, đơn vị 85, chức vụ 14, từ 04/12/2026, `running`, `legacy_post=false`) do tài khoản người dùng tạo lúc 11:29 UTC; **Q2 hoạt động thật:** `is_staff` bật, thêm nhóm Chuyên viên (74) cho tài khoản 15, có 2 dòng nhật ký (audit 83, 84). Nhân sự id 17 (0771): một kiêm nhiệm được tạo rồi xóa (11:28–11:32 UTC): `is_staff` bật rồi tắt lại (audit 82, 85), hồ sơ về đúng như cũ. `edu_hr_position` 13 → 14 (người dùng thêm một chức vụ). `edu_hr_concurrent_post` 0 → 1, `edu_hr_audit_log` 81 → 85, `res_groups_users_rel` 70 → 71. Các bảng còn lại không đổi so với ngay sau nâng cấp.
- **3 cron `edu_hr` (kiểm chỉ đọc):** cron 31 (nghỉ việc/hưu) và cron 32 (đồng bộ kiêm nhiệm) chạy **8 lần mỗi cái** từ 11:26 đến 11:59 UTC, khoảng 5 phút/lần (`ir_cron_progress`), `failure_count=0`, `timed_out_counter=0`, `done=0` (không có việc đến hạn). **Cron 30 (áp dụng điều chuyển) CHƯA chạy lần nào sau nâng cấp:** `nextcall` vẫn là **2026-12-04 17:26:36 UTC (00:26 ngày 05/12 giờ Bangkok)** vì cron này trước đây chạy 1 ngày/lần và bản nâng cấp chỉ đổi chu kỳ sang 5 phút, **không đặt lại `nextcall`**. Từ lần chạy đó trở đi sẽ là 5 phút/lần. Hệ quả: điều chuyển đến hạn trong hôm nay chưa được áp dụng tự động trước 00:26 (nút áp dụng thủ công vẫn dùng được); không có điều chuyển nào đang chờ trong dữ liệu thật tại thời điểm kiểm. Không sửa `nextcall` trên DB thật (ngoài phạm vi đã đồng ý); cách xử lý do người dùng chọn.
- **Điểm cần xem sau — log không ghi dòng cho cron `edu_hr`:** trong `odoo.log` **không có dòng `Job 'Nhân sự …'` nào** (không riêng lần này: cả lịch sử 596 lần chạy cron nghỉ việc/hưu từ 29/11 cũng không có dòng nào), trong khi các cron chuẩn (Auto-vacuum, Mail, Notify) có. Việc cron chạy được chứng minh bằng `ir_cron_progress` và `lastcall`, không bằng log. **Nguyên nhân chưa xác minh.** Đã thử giả thuyết lỗi mã hóa tên cron có chữ "ự" và **bác bỏ** (file log là UTF-8). Hệ quả: lỗi cron `edu_hr` sẽ không thấy được qua `odoo.log` bằng dòng "Job" (lỗi thật vẫn ghi `ERROR` kèm Traceback, và `failure_count` tăng).
- **Hai dòng `hr_version` rỗng `employee_id` (id 54, 55) vẫn chưa rõ nguyên nhân** (xem mục dưới, có từ trước).
- **Chưa kiểm:** giao diện bằng trình duyệt cho form/tree mới; Google đầu-cuối; cron 30 chưa chạy thật (xem trên); không chạy bộ test trên `odoo_education` (CLAUDE.md §2.3).

### (Ghi chú trước nâng cấp — giữ để tra cứu) Đợt E mã xong + đã diễn tập lần 1

- Người dùng duyệt kế hoạch và 7 quyết định ngày 04/12/2026 (xem `documentation/edu_hr/13_ke_hoach_hoan_thien.md`, mục "Đợt E – Quyết định đã duyệt" và "Kết quả thực hiện Đợt E"). Trình tự: tài liệu → test viết trước (đỏ) → mã → migration 2.12.0 → diễn tập 2 lần với dữ liệu giả → báo kết quả → **chờ người dùng đồng ý riêng** trước khi nâng cấp.
- **Kết quả:** **332 test, 0 thất bại** (`run_edu_hr_tests.ps1 -Bridge`; Đợt D: 274; test viết trước, 51/56 test mới đỏ đúng lý do). Commit trên `hoan-thien-edu-hr`: `afc57889` (tài liệu), `314a0946` (test), `d1f50c86` (mã + migration), `910c11f4` (cờ `legacy_post`), và commit tài liệu kết quả.
- **Diễn tập migration 2.11.0 → 2.12.0** trên `edu_hr_test_copy` (từ sao lưu `2026-12-04_154058`, vốn ở 2.10.0 nên nâng lên 2.11.0 bằng mã `2ec4ed19` trước): chạy 2 lần với mã cuối, exit 0, 0 ERROR, snapshot lần 2 **giống hệt** lần 1; khác biệt so với trước chỉ là phiên bản module (+ các cột/dấu mới); dữ liệu xấu giữ nguyên và chỉ được báo cáo. Kiểm chức năng bằng `odoo-bin shell` (rollback): cron áp dụng, xung đột kiêm nhiệm, bật/thu hồi Q2, lên chức vụ, chặn ở Xác nhận đều đúng. **Bản sao và filestore thử đã xóa**; `odoo_education` nguyên vẹn (549 tệp filestore, không đổi).
- **Chưa kiểm:** giao diện trình duyệt cho form/tree mới; Google đầu-cuối; cron thật trên `odoo_education`. **Việc sau khi người dùng đồng ý:** dừng dịch vụ → `backup_odoo_education.ps1 -RequireStopped -VerifyAttachments` + kiểm → `odoo-bin -c odoo.conf -d odoo_education -u edu_hr --stop-after-init --no-http --max-cron-threads=0` → kiểm chỉ đọc → cập nhật STATUS.
- RD docx đã sửa: bảng LENH_DIEU_CHUYEN 5 trạng thái, "Admin" = nhóm Phụ trách nhân sự (hình ảnh DFD/ERD chưa cập nhật).
- Dữ liệu thật trước khi làm (`SELECT` chỉ đọc): điều chuyển 1 dòng `applied` (0787, hiệu lực 30/11/2026, không số quyết định, version 58), kiêm nhiệm 0, bổ nhiệm 0, đính kèm 0 → diễn tập phải chèn dữ liệu giả vào bản sao.
- **Điểm cần xem sau (có từ trước, chưa xác minh nguyên nhân):** `hr_version` có **2 dòng `employee_id` rỗng** (id 54, 55, `date_version` 2026-11-29, `active`). Đợt E không đụng tới.


## Đợt D – Quá trình theo ngày, số quyết định bắt buộc, đính kèm (04/12/2026) — mã `19.0.2.11.0`: HOÀN TẤT, ĐÃ nâng cấp `odoo_education` 2.10.0 → 2.11.0

- **Nâng cấp thật `odoo_education` 2.10.0 → 2.11.0 (người dùng đồng ý 04/12/2026, theo đúng trình tự):**
  0. **Chứng minh 2 dòng `ERROR ... bad query INSERT INTO "edu_hr_dept_map"` có từ trước:** chạy `run_edu_hr_tests.ps1 -Bridge` trên mã của commit `f8deaae5` (trích bằng `git archive`, DB tạm tự xóa): **212 test, 0 thất bại**, log **cũng có đúng 2 dòng ERROR đó**, từ `edu_hr_openeducat TestBridge.test_map_unique_both_sides` (test ràng buộc 1–1 của cầu nối, cố ý vi phạm unique). Bản Đợt D (274 test) có đúng 2 dòng ấy: không phải lỗi mới.
  1. Người dùng dừng dịch vụ `odoo-server-19.0` (`Get-Service` xác nhận `Stopped`, không còn tiến trình python, cổng 8069 đóng). Sao lưu yên tĩnh **`D:\ERP_EDUCATION_BACKUPS\odoo_education\2026-12-04_154058`** (`backup_odoo_education.ps1 -RequireStopped -VerifyAttachments -Yes`): `pg_dump -Fc` 10,3 MB; `pg_restore --list` thành công (13.479 mục); filestore **556/556 tệp, checksum khớp**; 1.164 tham chiếu `ir_attachment` (547 tệp khác nhau) đều có trong bản sao. Tự kiểm lại: SHA-256 dump khớp `SHA256SUMS`, `odoo_conf_copied=false`. **Giữ làm bản quay lui** (chưa diễn tập khôi phục riêng bản này; đường nâng cấp 2.10.0 → 2.11.0 đã diễn tập từ bản `2026-12-04_142216`).
  2. Nâng cấp: `odoo-bin -c odoo.conf -d odoo_education -u edu_hr --stop-after-init --no-http --max-cron-threads=0` — **exit 0, 11 giây**, 0 ERROR/CRITICAL/Traceback (log `%TEMP%\edu_hr_test\upgrade_odoo_education_2_11_0.log`). Migration: "lịch sử bản thân 0 dòng, đào tạo 0 dòng, năm không hợp lệ 0; bổ nhiệm điền từ ngày 0 dòng" (dữ liệu thật rỗng). Chỉ có 6 WARNING về manifest của `test_addon` (có từ trước).
  3. Kiểm trước khi khởi động lại (chỉ đọc, snapshot trước/sau): khác biệt **duy nhất** là `edu_hr` 19.0.2.10.0 → 19.0.2.11.0, cột ngày mới (cột `year_*` cũ còn nguyên), 6 bảng quan hệ đính kèm. Số dòng và md5 cột chính của `hr_employee`, `hr_version`, `hr_department`, `res_users`, `edu_hr_transfer`, `edu_hr_departure`, `edu_hr_audit_log`, `ir_attachment` **không đổi**.
- **Kiểm sau khi người dùng khởi động lại dịch vụ (04/12/2026, chỉ đọc, phiên `default_transaction_read_only=on`):**
  - `http://localhost:8069/web/login` và `http://localhost:8069/edu_hr/login` đều **HTTP 200**.
  - Log khởi động (`odoo.log`, từ dòng "Odoo version" 08:42:45 giờ ghi log, 28 dòng): registry nạp 100 module trong 1,68 giây, **0 truy vấn cập nhật lược đồ**, **0 ERROR/CRITICAL/Traceback, 0 WARNING**. Dòng duy nhất nhắc `edu_hr` là lượt `GET /edu_hr/login` trả 200.
  - `edu_hr` = `installed 19.0.2.11.0`; **100 module `installed`, 0 dở dang**; `edu_hr_openeducat` vẫn `uninstalled`.
  - `res_users` 14 (8 đang hoạt động); theo `edu_hr_account_state`: `active` 8, `inactive` 1, `disable` 2, không trạng thái 3. `hr_employee` 55 (53 đang dùng). `ir_attachment` 1.457 (1.164 trong filestore), 0 đính kèm gắn `edu.hr.*`.
  - **8 bảng quá trình đều 0 dòng** (đúng như trước nâng cấp); có 8 view mới (list+form của 4 quá trình) và 4 menu mới.
  - **Filestore:** 547 tệp (trước nâng cấp 556). 9 tệp biến mất đều **không được DB tham chiếu** (kiểm: 0/9 còn được tham chiếu; 547 tham chiếu khác nhau đều có tệp, 0 thiếu; 0 tệp thật không được tham chiếu; 0 tệp mới). Nhiều khả năng là rác mồ côi do Odoo tự dọn sau khi khởi động; **log không ghi dòng nào về việc dọn nên nguyên nhân chưa xác minh trực tiếp**. Không có dữ liệu nào bị mất; bản sao lưu `2026-12-04_154058` vẫn giữ đủ 556 tệp.
- **Chưa kiểm:** giao diện bằng trình duyệt (widget tải tệp, form/menu mới) — cần nghiệm thu thủ công; tệp `.doc`/`.xls` thật; đăng nhập thật bằng tài khoản người dùng. Việc nâng cấp này không chạy bộ test trên `odoo_education` (CLAUDE.md §2.3).

- **Kết quả test:** `run_edu_hr_tests.ps1 -Bridge` (DB tạm tự xóa): **274 test, 0 thất bại, 0 lỗi** (mốc Đợt C: 212; thêm 62). Test viết trước mã, lần chạy đầu 57/64 đỏ đúng lý do (thiếu trường/mixin/migration). Commit: `dfff85ca` (test), `22af4ea6` (mã), `0bb257ee` (giữ cột năm cũ) trên `hoan-thien-edu-hr`.
- **Dữ liệu thật trước khi làm (`SELECT` chỉ đọc):** cả 8 bảng quá trình **0 dòng**; điều chuyển 1, nghỉ việc/hưu 2; không có đính kèm nào gắn `edu.hr.*` (275 đính kèm gắn `hr.employee` đều là ảnh đại diện). Vì vậy diễn tập phải chèn dữ liệu giả vào bản sao.
- **Diễn tập migration 2.10.0 → 2.11.0** (đúng đường nâng cấp thật) từ sao lưu yên tĩnh `2026-12-04_142216`, vào `edu_hr_test_copy`:
  - **Lần diễn tập 1 phát hiện lỗi thiết kế của tôi:** sau nâng cấp Odoo **xóa** cột `year_*` (do tôi bỏ khai báo trường), làm mất giá trị năm xấu (0, 3000); trái quyết định Q3 (giữ cột năm 1 phiên bản). Đã sửa (4 trường năm còn khai báo, chỉ đọc, ẩn khỏi màn hình; có test), **xóa bản sao đó và làm lại từ đầu** (khôi phục lại từ sao lưu).
  - **Lần diễn tập 2 (chính thức):** checksum dump khớp `SHA256SUMS`; `pg_restore` exit 0 (đúng một lần); filestore chép vào thư mục mang tên DB thử, **547/547 tệp, 0 khác SHA-256**; `odoo-bin neutralize` (cron tắt, mail giả) + `--max-cron-threads=0 --no-http`. Chèn dữ liệu giả **chỉ trên bản sao**: 5 lịch sử bản thân (năm hợp lệ, 0, 3000, thiếu năm đầu, một năm), 3 đào tạo (hợp lệ, cả hai năm xấu, thiếu năm cuối), 5 bổ nhiệm (đơn vị xác định được, trước mọi bản ghi công tác, không ngày, bản ghi công tác không có đơn vị, chỉ ngày hưởng), 2 khen thưởng (1 thiếu số quyết định), 1 kỷ luật, 4 đính kèm cũ (1 mồ côi `res_id=0`).
  - **Nâng cấp lần 1:** exit 0. Migration: lịch sử bản thân 5 dòng và đào tạo 2 dòng được chuyển (01/01–31/12, `date_approx=true`); **4 giá trị năm không hợp lệ bị bỏ qua và ghi WARNING kèm id dòng**; 4 bổ nhiệm được điền `date_from` (`date_enjoyed` ưu tiên hơn `date`), 2 dòng không xác định được đơn vị để trống và ghi chú đúng một lần; dòng không có ngày giữ nguyên. Cột `year_*` còn nguyên; thêm 6 bảng quan hệ đính kèm. **Số dòng và md5 cột chính** của `hr_employee`, `hr_version`, `hr_department`, `res_users`, `edu_hr_transfer`, `edu_hr_departure`, `edu_hr_audit_log`, `ir_attachment` (kể cả 4 đính kèm cũ) **không đổi**; **filestore 551 tệp trước = sau** (547 + 4 tệp giả của tôi).
  - **Lần 2 (đặt lại `latest_version` về 2.10.0 chỉ trên bản sao):** chuyển 0 dòng; số liệu DB, dữ liệu năm/ngày, bổ nhiệm và filestore **giống hệt lần 1**.
  - **Kiểm chức năng trên bản sao đã nâng cấp** (`odoo-bin shell`, đã rollback): đính kèm cũ Phụ trách đọc được, người thường bị từ chối; dòng khen thưởng cũ thiếu số quyết định bị buộc bổ sung khi sửa; tải lên → gắn → gỡ (xóa hẳn tệp) hoạt động, có dòng nhật ký; tệp `.exe` bị chặn; 8 view mới nạp được; menu Quá trình công tác có 11 mục.
  - Log: không `Traceback`; chỉ có `ERROR ... Some modules are not loaded: ['erp_claude_developer']` — **không do Đợt D**: bản sao lưu 14:22 chụp **trước** khi gỡ module đó, còn `odoo_education` thật đã gỡ rồi. Log chỉ nhắc `odoo_education` ở dòng banner cấu hình.
  - Sau khi xóa (`drop_edu_hr_test_db.py`): không còn DB `edu_hr_test*`; thư mục filestore chỉ còn `odoo_education`. `odoo_education` kiểm chỉ đọc: `edu_hr` vẫn `19.0.2.10.0`, chưa có cột `date_approx`, chưa có bảng quan hệ đính kèm, 0 đính kèm `edu.hr.*`. **Lưu ý:** filestore thật hiện **556 tệp** (bản sao lưu 14:22 có 547): dịch vụ đang chạy và đã sinh thêm tệp từ sau lúc sao lưu — trước lần nâng cấp thật phải **sao lưu mới** (§2.3).
- Chi tiết thiết kế/lệch kế hoạch: `documentation/edu_hr/13_ke_hoach_hoan_thien.md` mục "Kết quả thực hiện Đợt D".

## Gỡ module `erp_claude_developer` (04/12/2026) — ĐÃ gỡ cài đặt khỏi `odoo_education` và xóa mã

- **Lý do:** người dùng tạo nhầm module này (công cụ AI dev, không thuộc dự án nhân sự). Người dùng chọn cách "gỡ cài đặt rồi xóa mã" (không chỉ xóa thư mục, vì module đang `installed` trên `odoo_education` với 8 model `claude.developer.*`, 8 bảng, 9 view, 5 menu, 170 bản ghi `ir_model_data`; không module nào phụ thuộc vào nó).
- **Trình tự (người dùng đồng ý, theo CLAUDE.md §2.3):** (1) người dùng dừng dịch vụ `odoo-server-19.0`; (2) sao lưu yên tĩnh **`D:\ERP_EDUCATION_BACKUPS\odoo_education\2026-12-04_142216`** — `pg_dump -Fc` 10,45 MB, `pg_restore --list` thành công (13.672 mục), filestore 547/547 tệp khớp checksum, 1.164 tham chiếu `ir_attachment` đều có trong bản sao; **giữ làm bản quay lui**; (3) diễn tập trên `edu_hr_test_copy` (khôi phục đúng một lần từ bản sao lưu đó, 20 giây; filestore 547/547, 0 khác SHA-256; `odoo-bin neutralize` rồi `odoo-bin shell --no-http --max-cron-threads=0`), chạy gỡ **2 lần**; (4) gỡ thật trên `odoo_education` bằng `ir.module.module.button_immediate_uninstall()` (exit 0, không ERROR/CRITICAL/Traceback; log `%TEMP%\edu_hr_test\uninstall_odoo_education_erp_claude_developer.log`); (5) xóa thư mục `custom_addons\erp_claude_developer`; (6) đã xóa DB + filestore bản sao (không còn DB `edu_hr_test*`).
- **Kết quả diễn tập = kết quả thật (diff trống ngoài các dòng dưới):** `erp_claude_developer` `installed 19.0.1.0.0` → `uninstalled`; module `installed` 101 → 100; model `claude.developer*` 8 → 0; bảng `claude_developer*` 8 → 0; `ir_model_data` của module 170 → 0; view 9 → 0; menu 5 → 0; `orm_signaling_registry` 10 → 12 (sổ sách Odoo). **Không đổi:** md5 cột chính của `hr_employee`, `hr_version`, `hr_department`, `res_users` (gồm `edu_hr_account_state`), `ir_attachment` ngoài module, số dòng `res_groups_users_rel` (70), `edu_hr` vẫn `19.0.2.10.0`, 0 module dở dang. Lần gỡ thứ 2 trên bản sao không đổi gì (chạy lặp an toàn).
- **Mất dữ liệu có chủ đích:** dữ liệu của module (khoảng 47 tin nhắn, 10 dòng dashboard của công cụ AI dev). Khôi phục chỉ bằng bản sao lưu `2026-12-04_142216` hoặc cũ hơn.
- **Mã đã xóa:** 35 tệp đã nằm trong git (lấy lại từ lịch sử git nếu cần) + 37 tệp `.bak*`/`__pycache__` bị `.gitignore` loại (**không khôi phục được**).
- **Chưa làm / lưu ý:** `tests\test_source_hash_mismatch.py` (test rời ở gốc dự án) vẫn tham chiếu tên module `erp_claude_developer`; người dùng không chọn xóa — giữ nguyên. `custom_addons\test_addon` vẫn còn. Các mục bên dưới nhắc lỗi `ir_autovacuum ... claude.developer.source.preview` là của module này; lỗi đó **đã hết** (xác minh ngay dưới).
- **Kiểm sau khi người dùng khởi động lại dịch vụ (04/12/2026, chỉ đọc):**
  - `http://localhost:8069/web/login` và `/edu_hr/login` đều **HTTP 200**.
  - Log khởi động (`odoo.log`, từ dòng "Odoo version" 07:27:43, 167 dòng): registry nạp 2,5 giây, **100 module**, 0 truy vấn cập nhật lược đồ; **0 dòng ERROR/CRITICAL/Traceback**; **0 dòng nhắc autovacuum/claude**. Lần `ir_autovacuum` lỗi gần nhất trong log là 06:58:40 (lần khởi động trước, khi module còn cài) → **lỗi đã hết**. Một WARNING duy nhất: `DeprecationWarning ustr()` ở `openeducat_core/models/update.py:91` (07:33, khi một cron chạy) — của OpenEduCat, **có từ trước** (41 dòng cùng loại trong log cũ), không thuộc `edu_hr`. Cron "Skills: ... certifications" chạy xong bình thường.
  - `SELECT` chỉ đọc: `edu_hr` = `installed 19.0.2.10.0`; `erp_claude_developer` = `uninstalled`; **100 module `installed`**, 0 dở dang; 0 bảng `claude_developer*`; `res_users` 14 (7 đang hoạt động), `hr_employee` 55 (53 đang dùng).
  - **Ghi nhận:** theo `edu_hr_account_state`, hiện `active` 7 (uid 2, 5, 7, 9, 10, 14, 15), `inactive` (Tạm khóa) 2 (uid 1 OdooBot, **uid 8**), `disable` 2 (uid 11, 12), không trạng thái 3 (portal/public). **uid 8 ở Tạm khóa** khác lúc diễn tập Đợt C (đang `active`): `write_date` 07:01:24 UTC ngày 04/12 bởi `write_uid`=2 (Admin), tức **sau lần nâng cấp 2.10.0 (06:56) và trước lần sao lưu 14:22 giờ địa phương** — phù hợp với việc người dùng thử trên giao diện; **chưa xác minh** đó có chủ ý hay không, việc gỡ `erp_claude_developer` **không** làm thay đổi này (md5 `res_users` trước/sau khi gỡ giống nhau).

## Đợt C – Xóa mềm, trạng thái tài khoản, nhật ký (04/12/2026) — mã `19.0.2.10.0`, HOÀN TẤT: đã diễn tập migration và ĐÃ nâng cấp `odoo_education` 2.9.0 → 2.10.0

- **Nâng cấp thật `odoo_education` 2.9.0 → 2.10.0 (người dùng đồng ý 04/12/2026, theo đúng thứ tự đã duyệt):**
  1. Người dùng dừng dịch vụ `odoo-server-19.0` (tôi không có quyền dừng; `Get-Service` xác nhận `Stopped`).
  2. Sao lưu yên tĩnh **`D:\ERP_EDUCATION_BACKUPS\odoo_education\2026-12-04_135314`** (`backup_odoo_education.ps1 -RequireStopped -VerifyAttachments -Yes`; `pg_dump -Fc` + `pg_restore --list` + filestore đối chiếu số tệp/SHA-256 — đều thành công). **Giữ làm bản quay lui.**
  3. Diễn tập thêm một lần **trên chính bản sao lưu này** (ở 2.9.0, đúng đường nâng cấp thật 2.9.0 → 2.10.0) vào `edu_hr_test_copy`, chạy migration 2 lần với mail/cron tắt: kết quả **khớp lần diễn tập trước** (khóa 2 tài khoản uid 11, 12; lần 2 khóa 0; md5 cột chính không đổi); đã xóa DB + filestore bản sao.
  4. Nâng cấp thật: `odoo-bin -c odoo.conf -d odoo_education -u edu_hr --stop-after-init --no-http --max-cron-threads=0` — exit 0, không ERROR/CRITICAL/Traceback (log `%TEMP%\edu_hr_test\upgrade_odoo_education_2_10_0.log`). Migration: phân loại xóa mềm 0 hồ sơ; khởi tạo 11 tài khoản; khóa uid 11 và 12 → `disable` (cả hai là tài khoản thử, người dùng đã xác nhận).
  5. Kiểm trước khi khởi động lại (chỉ đọc): `edu_hr` 19.0.2.10.0, 101 module `installed`, 0 module dở dang; `res_users` 14; `hr_employee` 55 (53 đang dùng, 0 xóa mềm); filestore 547 tệp; md5 cột chính của `hr_employee`/`hr_version`/`hr_department`/`ir_attachment` không đổi.
- **Kiểm sau khi người dùng khởi động lại dịch vụ (04/12/2026, chỉ đọc):**
  - `http://localhost:8069/web/login` và `http://localhost:8069/edu_hr/login` đều **HTTP 200**.
  - Log khởi động (`odoo.log`, từ dòng "Odoo version" 06:57:35 → 07:13:34, giờ ghi trong log): registry nạp 3,5 giây, 101 module, **0 truy vấn cập nhật lược đồ**. Không có ERROR/CRITICAL/Traceback/WARNING nào của `edu_hr`. Chỉ một ERROR: `ir_autovacuum` không dọn được `claude.developer.source.preview` (`erp_claude_developer`) — **có từ trước**, không thuộc `edu_hr`. Dòng log duy nhất chứa chữ "edu_hr" là lượt `GET /edu_hr/login` trả 200.
  - `SELECT` chỉ đọc trên `odoo_education` (`default_transaction_read_only=on`): tài khoản theo `edu_hr_account_state` — `active` 7, `inactive` (Tạm khóa) 2 (uid 1 OdooBot, uid 8), `disable` (Vô hiệu hóa) 2 (uid 11 → hồ sơ 52 `retired`; uid 12 → hồ sơ 13 `resigned`; cả hai `active=false`), không trạng thái 3 (portal/public). Hồ sơ: tổng 55, đang dùng 53, lưu trữ 2 (đúng 2 hồ sơ nghỉ hưu/nghỉ việc), **xóa mềm 0**. Module `edu_hr` = `installed 19.0.2.10.0`, 0 module ở trạng thái dở dang, 101 `installed`. Filestore `odoo_education` 547 tệp (không đổi). Bản sao lưu quay lui còn nguyên.
- **Người dùng tự xác nhận trên giao diện (04/12/2026; tôi không tự kiểm được bằng trình duyệt):** (a) tài khoản **admin bị chặn** khi đặt **Tạm khóa**; (b) tài khoản **Vô hiệu hóa** được **khôi phục** qua bộ lọc "Người dùng Không hoạt động".
- **Vẫn chưa kiểm / còn lưu ý:** chưa kiểm đăng nhập Google thật với tài khoản Tạm khóa/Vô hiệu hóa (chỉ test tự động); chưa kiểm bằng giao diện nút xóa mềm/khôi phục và bộ lọc "Đã xóa mềm" (người dùng chỉ báo hai mục ở trên); Odoo đã gỡ uid 11, 12 khỏi kênh Discuss khi lưu trữ (`active=True` không thêm lại). Việc nâng cấp này không chạy lại bộ test trên `odoo_education` (test chỉ chạy trên DB tạm, CLAUDE.md §2.3).

- **Lỗi đã biết đã sửa** `TestGrantUser.test_link_rechecks_employee_and_email` (`wizard/grant_user_wizard.py`; commit `1b508149`). Đã tái hiện trước khi sửa. Nguyên nhân gốc: domain đặt trên trường `employee_ids` bị `Many2many.read` áp lại nên nhân sự vừa có tài khoản biến khỏi danh sách và kiểm tra thành viên chặn trước `_can_grant()`. Bỏ domain khỏi trường (view đã có domain y hệt); máy chủ vẫn kiểm tra lại.
- **Mã Đợt C** (commit `d0ac5d55`): xóa mềm (`deleted_at`/`deleted_by_id`), trạng thái tài khoản `edu_hr_account_state` (Đang hoạt động/Tạm khóa/Vô hiệu hóa) đồng bộ với `active` bằng một lần ghi (không vòng lặp), chốt an toàn (người đang thao tác, tài khoản quản trị, Phụ trách nhân sự cuối cùng), quyết định nghỉ → Vô hiệu hóa (ca bảo vệ: vẫn áp dụng, bỏ qua khóa, ghi `account_note` + nhật ký + chatter), nhật ký `hr.version`, migration `19.0.2.10.0` + `post_init_hook`. Chi tiết, các điểm lệch so với kế hoạch và việc chưa làm: `documentation/edu_hr/13_ke_hoach_hoan_thien.md` mục "Kết quả thực hiện Đợt C".
- **Kết quả test:** `run_edu_hr_tests.ps1 -Bridge` trên DB tạm tự xóa (edu_hr + cầu nối OpenEduCat): **212 test, 0 thất bại, 0 lỗi** (04/12/2026, trên mã đã commit `d0ac5d55`). So mốc Đợt B (166 test, 1 lỗi đã biết): thêm 46 test mới (trạng thái tài khoản, xóa mềm, nhật ký `hr.version`, migration, nghỉ việc, scoped), lỗi đã biết đã hết. Một test cũ (`test_identification_counts_archived_employees`) phải đổi sang lưu trữ bằng Admin vì quy tắc mới (chỉ Admin/Trưởng-phó được xóa mềm). Lần chạy đầu của chính tôi từng lỗi vì sai view kế thừa (đã sửa) và 2 lỗi thật (admin có sẵn chưa có trạng thái trên DB cài mới → thêm `post_init_hook`; một kỳ vọng sai về `create_version` → sửa test). Test mới được viết trước mã, nhưng lần chạy đầu hỏng ngay ở bước nạp view nên **không có pha đỏ sạch** cho từng test; chỉ lỗi đã biết của wizard là có đỏ đúng nguyên nhân trước khi sửa.
- **Số liệu thật `odoo_education` đã duyệt phân loại** (`SELECT` chỉ đọc, 04/12/2026): hồ sơ 55 (53 đang dùng, 2 lưu trữ: 1 `resigned`, 1 `retired`; 0 hồ sơ lưu trữ có `work_status` active/on_leave); tài khoản 14 (11 nội bộ, 3 portal/public đang tắt). Người dùng duyệt: khóa Vô hiệu hóa 2 tài khoản của hồ sơ nghỉ việc/nghỉ hưu (uid 11, 12; trước đó còn hoạt động); các tài khoản nội bộ còn lại Đang hoạt động (OdooBot Tạm khóa); portal/public ngoài phạm vi.
- **Diễn tập migration (04/12/2026, bản sao `edu_hr_test_copy` từ sao lưu `2026-12-03_171536`, đã xóa DB + filestore của nó):** khôi phục đúng một lần (checksum dump khớp SHA256SUMS, `pg_restore` exit 0, 19,7 giây); filestore chép vào thư mục mang tên DB thử, **547/547 tệp, 0 khác SHA-256**; `odoo-bin neutralize` (mail giả, cron tắt) + `--max-cron-threads=0 --no-http`. **Lưu ý:** bản sao lưu này chụp **trước** lần nâng cấp 2.9.0 nên diễn tập đi **2.8.2 → 2.10.0** (chạy cả migration 2.9.0 và 2.10.0); lần nâng cấp thật sẽ đi **2.9.0 → 2.10.0**. Migration 2.9.0 chỉ thêm 12 chức vụ, không đổi tài khoản/hồ sơ, nên không ảnh hưởng kết quả 2.10.0 (chưa chứng minh bằng một bản sao ở 2.9.0 vì không có sao lưu sau 17:17 ngày 03/12).
  - **Lần 1:** exit 0, không ERROR/CRITICAL/Traceback. "phân loại xóa mềm 0 hồ sơ"; "khởi tạo 11 tài khoản, khóa 2, bỏ qua 0"; log từng tài khoản: uid=11 (employee_id=52) và uid=12 (employee_id=13) `active -> disable` (lý do: hồ sơ đã nghỉ việc/nghỉ hưu) kèm hướng dẫn hoàn tác. Trạng thái sau: uid 11, 12 = `active=false`, `disable`; uid 2, 5, 7, 8, 9, 10, 14, 15 = `active`; uid 1 = `inactive`; uid 3, 4, 6 (portal/public) không có trạng thái. md5 cột chính của `hr_employee`, `hr_version`, `hr_department`, `ir_attachment` **không đổi**; khác biệt còn lại: +12 `edu_hr_position` (migration 2.9.0), +2 `edu_hr_audit_log` (nguồn `migration`), `discuss_channel_member` 28→26 (Odoo tự gỡ 2 người dùng bị lưu trữ khỏi kênh Discuss), `ir_cron_trigger` +1 (lịch auto-vacuum do Odoo), số dòng metadata `ir_model*`/`ir_ui_*`, phiên bản `edu_hr` 2.8.2 → 2.10.0.
  - **Lần 2** (đặt lại `latest_version` về 19.0.2.8.2 chỉ trên bản sao): "tạo 0 chức vụ", "khởi tạo 0, khóa 0, bỏ qua 0"; số liệu **giống hệt** lần 1 (chỉ khác `ir_cron_trigger`, `orm_signaling_registry` là sổ sách Odoo); vẫn 2 dòng nhật ký `migration`.
  - **Hoàn tác và chốt an toàn trên dữ liệu có hình dạng thật** (phiên shell trên bản sao, đã rollback): ghi `active=True` cho uid 11 → `active`/`active`; khóa admin (uid 2) bị chặn; khóa cùng lúc cả hai Phụ trách (uid 2, 7) bị chặn; ghi `disable` cho tài khoản hệ thống uid 5 bị chặn. Phụ trách nhân sự đang hoạt động: uid 2, 7.
  - Sau khi xóa: không còn DB `edu_hr_test*`; thư mục filestore chỉ còn `odoo_education` (547 tệp, không đổi). `odoo_education` kiểm chỉ đọc: `edu_hr` vẫn 19.0.2.9.0, chưa có cột `edu_hr_account_state`, `res_users` 14 (10 active), `hr_employee` 55.
- **Việc cần người dùng quyết:** (1) ~~đồng ý nâng cấp `odoo_education` 2.9.0 → 2.10.0~~ — đã đồng ý và đã nâng cấp (xem đầu mục này); (2) giữ hay nới việc chặn cứng quyết định nghỉ với tài khoản admin/hệ thống (xem điểm lệch 1 trong tài liệu) — **còn mở**.

## Đợt B – Danh mục Chức vụ và ràng buộc nền (03/12/2026) — mã `19.0.2.9.0`, ĐÃ nâng cấp `odoo_education` (17:17 giờ Bangkok)

- **Nâng cấp thật `odoo_education` 2.8.2 → 2.9.0 (người dùng đồng ý 03/12/2026):** người dùng dừng dịch vụ `odoo-server-19.0` (tôi không có quyền dừng); sao lưu yên tĩnh **`D:\ERP_EDUCATION_BACKUPS\odoo_education\2026-12-03_171536`** (dịch vụ đã dừng; `pg_dump -Fc` 10,4 MB; `pg_restore --list` thành công, 13.637 mục; filestore 547/547 tệp, checksum khớp; 1.164 tham chiếu `ir_attachment` đủ); chạy `odoo-bin -c odoo.conf -d odoo_education -u edu_hr --stop-after-init --no-http --max-cron-threads=0` (13 giây, exit 0, không ERROR/CRITICAL/Traceback; log `%TEMP%\edu_hr_test\upgrade_odoo_education_2_9_0.log`). Migration: "tạo 12 chức vụ; gán cho 12 hồ sơ, 0 kiêm nhiệm, 0 bổ nhiệm", `permission_hint` đều `khac`.
- **Đối chiếu `SELECT` chỉ đọc trước/sau:** khác biệt duy nhất là +12 dòng `edu_hr_position` và `edu_hr` 19.0.2.8.2 → 19.0.2.9.0. Số dòng mọi bảng (`hr_employee` 55, `hr_version` 58, `res_users` 14, `ir_attachment` 1.457 …) và md5 cột chính của `hr_employee`, `hr_version`, `hr_department`, `res_users`, `ir_attachment`, kiêm nhiệm, bổ nhiệm **không đổi**; vẫn 101 module `installed`, không module nào ở trạng thái dở dang; `edu_hr_openeducat` vẫn chưa cài. 12/12 hồ sơ có chữ chức vụ đã có `position_id`.
- **Khởi động lại và kiểm tra sau nâng cấp (03/12/2026):** người dùng khởi động lại dịch vụ lúc 17:19:46 giờ Bangkok. Log `odoo.log`: registry nạp 3,35 giây, 101 module, **0 truy vấn cập nhật lược đồ**, không lỗi nạp. `http://localhost:8069/web/login` và `/edu_hr/login` đều **HTTP 200**. Trong log khởi động chỉ có một ERROR: `ir_autovacuum` không dọn được `claude.developer.source.preview` (`erp_claude_developer`: "Preview sessions cannot be deleted directly"); lỗi này **có từ trước** (49 lần từ 06/11/2026) và không thuộc `edu_hr`. **Chưa kiểm** bằng đăng nhập thật vào giao diện (menu Danh mục → Chức vụ, hồ sơ có `position_id`): việc này người dùng làm khi tự gán `permission_hint`.
- **Quyết định của người dùng (03/12/2026):** giữ ràng buộc cây đơn vị như hiện tại (chỉ buộc **Bộ môn** có cha là khoa/viện). Đã **xóa** thư mục sao lưu dở dang `2026-12-03_170312_FAILED` theo yêu cầu; **giữ** `2026-12-03_171536` làm **bản quay lui** của lần nâng cấp 2.9.0 (cùng `2026-12-03_170436` chụp lúc dịch vụ còn chạy). Người dùng tự gán `permission_hint` cho 12 chức vụ trong giao diện.

- **Mã + test:** `run_edu_hr_tests.ps1 -Bridge` trên DB tạm: **166 test, 165 đạt, 1 lỗi** (sau khi đổi `permission_hint` sang 5 giá trị; trước đó 165/164/1) — lỗi duy nhất là lỗi đã biết `TestGrantUser.test_link_rechecks_employee_and_email` (sửa ở Đợt C). So mốc chuẩn (137 test, 136 đạt, 1 lỗi): thêm 29 test mới, không test cũ nào hỏng. Commit `fd8bed2f` trên nhánh `hoan-thien-edu-hr`. Chi tiết thay đổi và quyết định: `documentation/edu_hr/13_ke_hoach_hoan_thien.md` mục "Kết quả thực hiện Đợt B".
- **Test đã chạy đỏ trước khi viết mã** (23 lỗi/thất bại đúng lý do: thiếu model `edu.hr.position`, thiếu ràng buộc), sau đó xanh. Một lỗi trong chính test của tôi (tạo hồ sơ gán `user_id` bằng tài khoản Phụ trách, bị chặn ghi `res.partner`) đã sửa ở test, không phải lỗi mã.
- **Sao lưu thật trước nâng cấp (03/12/2026 17:04):** `D:\ERP_EDUCATION_BACKUPS\odoo_education\2026-12-03_170436` — `pg_dump -Fc` 10,4 MB, `pg_restore --list` thành công (13.637 mục), filestore **547/547 tệp, checksum khớp**, 1.164 tham chiếu `ir_attachment` đến 547 tệp đều có trong bản sao (`-VerifyAttachments`). Bản này ở `edu_hr 19.0.2.8.2`. **Lưu ý:** dịch vụ Odoo thật **đang chạy** (không dừng vì chưa được đồng ý) và có 1 tệp phiên ghi lúc 16:52, 10 phút trước khi sao lưu — không rõ có người đăng nhập hay không. Script tự kiểm số tệp/checksum nên bản sao nhất quán về mặt tệp, nhưng không phải bản chụp "yên tĩnh"; nên **sao lưu lại khi dừng dịch vụ ngay trước lần nâng cấp thật** nếu có thay đổi dữ liệu từ nay đến đó. Thư mục `2026-12-03_170312_FAILED` là lần chạy đầu bị script báo lỗi (xem dưới), **không dùng**, chưa xóa (chưa được yêu cầu).
- **Sửa `scripts\backup_odoo_education.ps1` (lỗi thật ở lần chạy thật đầu tiên):** bước đối chiếu checksum báo cả 547 tệp "thiếu" dù số tệp khớp, vì thư mục nguồn tên `OpenERP S.A.` (dấu chấm cuối): `Resolve-Path` giữ dấu chấm còn `FullName` của tệp con thì cắt, nên chuỗi con tính lệch 1 ký tự. Nay lấy gốc từ `Get-Item(...).FullName`. Lần chạy sau thành công.
- **Diễn tập migration lần 2 (sau khi đổi `permission_hint`, từ bản sao lưu `2026-12-03_170436`, bản sao `edu_hr_test_copy` đã xóa):** `pg_restore` thành công; filestore 547/547, 0 khác SHA-256; neutralize (cron tắt, mail giả, 13 thư cũ ở trạng thái `exception`). Đúng đường nâng cấp thật **2.8.2 → 2.9.0**: lần 1 tạo 12 chức vụ (`permission_hint` đều `khac`), gán 12 hồ sơ; khác biệt duy nhất so với trước nâng cấp là +12 dòng `edu_hr_position` và số phiên bản. Lần 2 (đặt lại `latest_version` trên bản sao): tạo 0, gán 0, số liệu giống hệt lần 1. Log chỉ nhắc DB `edu_hr_test_copy`; đã xóa DB + filestore của nó, còn `odoo_education` (filestore 547 tệp, không đổi). Vẫn chưa kiểm trên dữ liệu thật phần kiêm nhiệm/bổ nhiệm (0 dòng).
- **Diễn tập migration lần 1 (trước khi đổi `permission_hint`; bản sao `edu_hr_test_copy`, đã xóa):** khôi phục đúng một lần bản sao lưu `2026-11-29_103500` (`pg_restore` thành công, 25 giây); filestore chép vào thư mục mang tên DB thử, **546/546 tệp, 0 khác SHA-256**; `odoo-bin neutralize` (tắt cron, mail giả; 11 thư cũ ở trạng thái `exception`) + `--max-cron-threads=0`. Lưu ý: bản sao lưu đó đang ở `edu_hr 19.0.2.7.1`, nên diễn tập đi **2.7.1 → 2.9.0** (chạy cả migration 2.7.2 cũ, tạo 2 bản ghi `edu_hr_departure`), không phải 2.8.2 → 2.9.0 như bản đang chạy thật.
  - Lần 1: tạo **12 chức vụ**, gán cho **12 hồ sơ** (0 kiêm nhiệm, 0 bổ nhiệm vì bản sao không có), `permission_hint` đều `khac`. Số dòng mọi bảng và md5 cột chính của `hr_employee`, `hr_version`, `hr_department`, `res_users`, `ir_attachment` **không đổi**; khác biệt duy nhất ngoài chức vụ là `edu_hr_departure` 0→2 (migration 2.7.2 cũ) và `ir_mail_server` 0→1 (máy chủ giả của bước neutralize).
  - Lần 2 (đặt lại `latest_version` về 2.8.2 **chỉ trên bản sao** rồi `-u edu_hr`): "tạo 0 chức vụ; gán 0", số liệu **giống hệt** lần 1.
  - Log diễn tập chỉ nhắc DB `edu_hr_test_copy`. Đã xóa DB + filestore của nó; còn lại chỉ `odoo_education`, filestore `odoo_education` vẫn **547 tệp** (không đổi).
  - **Chưa kiểm được** trên dữ liệu thật: migration cho kiêm nhiệm/bổ nhiệm (bản sao và DB thật đều có 0 dòng), chỉ có test tự động (`test_position.py`).
- **Dữ liệu thật hiện tại vi phạm ràng buộc mới? Không** (`SELECT` chỉ đọc trên `odoo_education`, phiên `default_transaction_read_only=on`): 0/17 bộ môn sai cha, 0 CCCD trùng, 0 email trùng, 0 khoa/phòng có cha là bộ môn, 0 hồ sơ có MST, 0 dòng nhật ký cũ chứa CCCD/MST cần che. Kết quả này đúng tại thời điểm kiểm (03/12/2026).
- **`permission_hint` đổi thành 5 giá trị** (`ban_giam_hieu`, `truong_don_vi`, `pho_don_vi`, `thu_ky`, `khac`, mặc định `khac`; thay cho 4 giá trị có `truong_pho`). Sơ đồ tổ chức nhận `truong_don_vi` và `pho_don_vi` như nhau (hành vi giữ nguyên: trưởng/phó vẫn phân biệt theo chữ chức vụ; không đổi quyền thật). Không cần chuyển dữ liệu: 2.9.0 chưa được cài ở DB nào. Commit riêng.
- **Danh sách chức vụ distinct (từ `position_title` trên `odoo_education`, 55 hồ sơ, 12 hồ sơ có chữ chức vụ, mỗi chức vụ 1 người):** bảng gợi ý đã duyệt — Hiệu trưởng, Phó Hiệu trưởng → `ban_giam_hieu`; Trưởng khoa, Viện trưởng, Trưởng bộ môn, Trưởng phòng, Giám đốc trung tâm → `truong_don_vi`; Phó khoa, Viện phó, Phó bộ môn, Phó phòng, Phó giám đốc trung tâm → `pho_don_vi`. **Người dùng tự gán trong giao diện sau khi nâng cấp**; migration để mọi chức vụ là `khac`.
- **Việc cần người dùng quyết:** (1) ràng buộc cây đơn vị — mã chỉ buộc **Bộ môn** có cha là khoa/viện, vì kế hoạch ghi "phòng/trung tâm/BGH không có cha" mâu thuẫn dữ liệu thật và sơ đồ tổ chức (đặt dưới gốc "Trường"); (2) ~~duyệt `permission_hint`~~ (đã duyệt, xem trên); (3) ~~đồng ý nâng cấp~~ (đã đồng ý và đã nâng cấp 17:17, xem trên). Ràng buộc cây đơn vị (1) **đã được người dùng xác nhận giữ nguyên** (chỉ buộc Bộ môn).

## Đợt A – Chốt nền (03/12/2026)

- **Hồi quy `run_edu_hr_tests.ps1 -Bridge`** (mã `19.0.2.8.2`, DB tạm tự xóa): **137 test, 136 đạt, 1 lỗi**. **Mốc chuẩn cho các đợt sau: 136 đạt, 1 lỗi đã biết** (bên dưới). Số 106 test cũ (bản 2.1.0) đã lỗi thời.
- **Lỗi đã biết (sẽ sửa ở Đợt C):** `TestGrantUser.test_link_rechecks_employee_and_email` (`tests/test_grant_user.py:171`). Điều tra chỉ đọc (đọc mã, chưa chạy lại để tái hiện): **sai thông báo, không phải lỗi chức năng**.
  - Test tạo wizard, bấm "chuẩn bị", rồi gán `user_id` cho nhân sự trước khi `action_grant`. `employee_ids` của wizard (`wizard/grant_user_wizard.py`) khai báo `domain=[('user_id','=',False), ...]`. Ở Odoo 19, `Many2many.read` (`odoo/orm/fields_relational.py`, hàm `read` của Many2many) áp domain của trường khi đọc, nên nhân sự vừa có tài khoản biến khỏi `employee_ids`.
  - Hệ quả: kiểm tra `emp not in self.employee_ids` (`grant_user_wizard.py:114-115`) chặn dòng đó trước khi tới `_can_grant()`, nên người dùng thấy "Hồ sơ không có trong danh sách nhân sự đã chọn" thay vì "đã có tài khoản" (`_can_grant`, dòng 52-53). Kết quả vẫn **an toàn**: không liên kết thêm, tài khoản có sẵn giữ nguyên, tài khoản tự do không nhận nhóm (các assert `user_id == original` và `has_group` trong test không phải chỗ lỗi).
  - Gợi ý sửa (chưa làm): bỏ phụ thuộc vào domain của trường khi kiểm tra tư cách thành viên (ví dụ so với id lưu ở dòng `line_ids`, đặt domain ở view thay vì ở trường), rồi để `_can_grant()` trả thông báo đúng; hoặc đổi test cho khớp thông báo mới. Chốt cách sửa khi làm Đợt C.
- **Kiểm tra log test: không có nâng cấp/migration/ghi dữ liệu trên `odoo_education`.** Chỉ còn hai log (`%TEMP%\edu_hr_test\tests_20261203_155156.log`, `..._155947.log`); log các lần chạy trước không còn nên không kiểm được. Lần chạy 155156: mọi dòng "creating or updating database tables", `-i`/loading module, migration đều gắn DB tạm; trên `odoo_education` chỉ có một lần nạp registry 1,4 giây (08:57:53–54 UTC) rồi `GET /edu_hr/login` (nguyên nhân đã nêu dưới), ghi "0 queries (+0 extra)", không có cập nhật bảng. Kiểm tra bổ sung bằng `SELECT` chỉ đọc (`default_transaction_read_only=on`): `max(write_date)` của `ir_module_module`, `ir_model_data` là 29/11, `ir_config_parameter` 29/11, `res_users` 30/11, `hr_employee` 30/11; không có dòng `res_users_log` mới. Có bản ghi mới ở `ir_cron_progress` (cron 31 lặp mỗi 5 phút, cron 29 lúc 08:54:39) và `base_automation.last_run` (08:54:39): đó là lịch của **dịch vụ Odoo thật đang chạy** (tiến trình test đặt `--max-cron-threads=0`; mốc giờ đều lệch cửa sổ 08:57:53–54). Ngoài ra `erp_claude_developer` được báo "not installable" trong lần nạp đó vì đường dẫn addon của test không có `custom_addons` — chỉ là cảnh báo, không ghi gì.
- **Phát hiện và sửa `scripts\run_edu_hr_tests.ps1`**: `TestGoogleLoginPage` gọi HTTP thật; do cấu hình thật có `dbfilter=^odoo_education$`, request đã nạp registry của `odoo_education` (0 test chạy ở đó, chưa thấy ghi dữ liệu nhưng chưa kiểm sâu). Script nay truyền `--db-filter=^<DB thử>$`. Đã chạy lại test này: đạt, log không còn nhắc `odoo_education`.
- **Sửa `scripts\drop_edu_hr_test_db.py`**: do `list_db=False`, Odoo chặn xóa DB (AccessDenied) nên các lần chạy trước có thể để lại DB tạm. Nay bật `list_db` chỉ trong tiến trình của script; vẫn chỉ xóa tên `edu_hr_test*`. Đã thử trên DB vừa tạo (xóa cả filestore), từ chối `odoo_education`; không còn DB `edu_hr_test*` nào sau các lần chạy.
- **Script sao lưu mới `scripts\backup_odoo_education.ps1`** (pg_dump -Fc, `pg_restore --list`, filestore + đối chiếu số tệp/SHA-256, không chép `odoo.conf`, nhắc chạy khi không có phiên đăng nhập khác). Mới chạy `-DryRun`; **chưa sao lưu thật, chưa nâng cấp gì**. `pgpass.conf` khớp theo chữ (`localhost` + `odoo_education`): sẽ không xác thực được `psql`/`pg_restore` vào DB khác (ví dụ `edu_hr_test_copy`) khi diễn tập migration từ Đợt B.
- **Kiểm tra sao lưu mới nhất** `2026-11-29_103500` (mức danh mục): `pg_restore --list` đạt, TOC khớp `dump-toc.txt`, 553/554 checksum khớp (1 tệp lệch là `upgrade-transcript.log`, ghi sau file checksum), 546 tệp filestore. **Chưa khôi phục thật lần nào** (X-7).
- **Bản cài thật** (`SELECT` chỉ đọc): `edu_hr 19.0.2.8.2` đã cài, `edu_hr_openeducat` chưa cài, `openeducat_core` đã cài. Các dòng "2.7.2/2.8.0 trên 8069" bên dưới là lịch sử.
- CLAUDE.md: viết lại §2.3 (3 điều kiện nâng cấp, kèm filestore), ngoại lệ Q2 (§4), kế hoạch A–H (§7), thông tin hạ tầng (§3, §10). `.gitignore` bổ sung `.claude/settings.local.json`.

## Đăng nhập Google cho nhân sự (29/11/2026)

- Mã nguồn `19.0.2.8.0` có trang với một nút Google cho nhân sự. Gmail và Google Workspace từ mọi tên miền có thể đăng nhập nếu email khớp với hồ sơ nhân sự và tài khoản Odoo đã liên kết. Quản trị kỹ thuật dùng lối đăng nhập riêng.
- Lần kiểm tra gần nhất, `8069` chưa cấu hình Google và đang chạy `19.0.2.7.2`. Chế độ bắt buộc chờ đăng nhập thử với OAuth Client. Xem [cấu hình và chạy thử](documentation/edu_hr/07_dot2_tai_khoan_trang_ca_nhan.md#đăng-nhập-bằng-google-cho-nhân-sự).

## Đồng bộ danh sách Nghỉ việc và nghỉ hưu khi lưu hồ sơ (29/11/2026)

- Đã nâng cấp `edu_hr` lên `19.0.2.7.2` trên `odoo_education`. Odoo `8069` trả HTTP 200 lúc 10:36 giờ Bangkok. Danh sách **Nghỉ việc và nghỉ hưu** có hai dòng **Đã áp dụng**, gồm một lần nghỉ việc và một lần nghỉ hưu được chuyển từ lịch sử. Đã đối chiếu nguyên trạng hồ sơ, tài khoản và nhật ký. Người dùng xác nhận nghiệm thu luồng lưu trạng thái từ hồ sơ Admin.
- Đã chốt hai thao tác **Tạm nghỉ** và **Đang công tác** có hiệu lực khi lưu hồ sơ. Người tạm nghỉ tiếp tục đăng nhập theo quyền hiện có.
- Đã gỡ thẻ và mẫu hiển thị thêm ở `19.0.2.7.1`, đưa Trang cá nhân và bản in về cấu trúc trước lần sửa nhầm. Lịch tự động nghỉ việc và nghỉ hưu đang bật.
- Sao lưu đồng bộ tại `D:\ERP_EDUCATION_BACKUPS\odoo_education\2026-11-29_103500`. Đã đọc toàn bộ dump, xác minh 555 checksum SHA-256 và 1.133 tham chiếu đến 542 tệp. Chưa diễn tập khôi phục.

## Hiển thị nghỉ việc và nghỉ hưu trong Quá trình công tác (29/11/2026)

- Đã nâng cấp `edu_hr` lên `19.0.2.7.1` trên `odoo_education`. Trang đăng nhập tại `8069` trả HTTP 200 lúc 10:19 giờ Bangkok. Kiểm tra chỉ đọc xác nhận thẻ **Quá trình công tác** trên hồ sơ Admin, mốc **Đã nghỉ hưu** ngày 28/11/2026 xuất hiện một lần trên hồ sơ đã lưu trữ và giai đoạn công tác chính có cùng ngày kết thúc.
- Sao lưu đồng bộ tại `D:\ERP_EDUCATION_BACKUPS\odoo_education\2026-11-29_101641`. Đã đọc toàn bộ dump, xác minh 552 checksum SHA-256 và 1.133 tham chiếu đến 542 tệp. Chưa diễn tập khôi phục.

## Luồng nghỉ việc và nghỉ hưu (29/11/2026)

- Đã nâng cấp riêng `edu_hr` lên `19.0.2.7.0` trên `odoo_education`. Odoo `8069` trả HTTP 200 lúc 10:03 theo giờ Bangkok. PostgreSQL tiếp tục chạy trong thời gian bảo trì.
- Kiểm tra chỉ đọc xác nhận menu và biểu mẫu của Admin, từ chối vai trò quản lý đơn vị, múi giờ Bangkok và lịch tự động đang bật. Lịch đã ghi nhận lần chạy lúc 10:04, lúc đó có 0 quyết định nghỉ việc và nghỉ hưu. Các ca duyệt quyết định và khóa tài khoản trên hồ sơ test còn chờ nghiệm thu. Xem [cách sử dụng quyết định nghỉ việc và nghỉ hưu](documentation/edu_hr/08_dot3_qua_trinh_dieu_chuyen.md#nghỉ-việc-và-nghỉ-hưu-theo-ngày-hiệu-lực).
- Sao lưu đồng bộ tại `D:\ERP_EDUCATION_BACKUPS\odoo_education\2026-11-29_100141`. Đã kiểm tra danh mục và đọc toàn bộ dump, 554 checksum SHA-256 và 1.133 tham chiếu đến 542 tệp. Chưa diễn tập khôi phục.

## Nghiệm thu và việc để sau (29/11/2026)

- Người dùng xác nhận các tài khoản test mở được trang theo vai trò và thêm, sửa được hồ sơ test với biểu mẫu hiện có. Phần trường và thao tác bổ sung được để sang đợt sau.
- Khoa và Viện đã đủ theo xác nhận của người dùng. Bổ sung các Bộ môn còn thiếu và sửa dòng **Thư ký khoa** thiếu loại nhân sự trong Excel ở lượt sau.
- Danh sách các việc cần bổ sung và các ca chưa nghiệm thu được cập nhật tại [việc cần hoàn thiện sau](documentation/edu_hr/09_ton_dog_dot2_dot3.md).

## Trang theo chức vụ và quyền quản lý đơn vị (28/11/2026)

- Đã nâng cấp riêng `edu_hr` lên `19.0.2.6.0` trên `odoo_education`. Odoo `8069` phục vụ lại lúc 17:10 theo giờ Bangkok. PostgreSQL tiếp tục chạy trong thời gian bảo trì.
- Đã xác minh phiên bản, 101 addon đã cài, số lượng hồ sơ, đơn vị, lịch sử và quyền. Phiên ORM chỉ đọc xác nhận trang mặc định của Administrator, một quyền Trưởng khoa đang hiệu lực và hai tài khoản Trang cá nhân.
- Sao lưu trước nâng cấp tại `D:\ERP_EDUCATION_BACKUPS\odoo_education\2026-11-28_170523`. Đã kiểm tra danh mục và đọc toàn bộ dump, 560 checksum SHA-256, 1.133 tham chiếu đến 542 tệp trong filestore. Chưa diễn tập khôi phục.

## Giao diện Sơ đồ tổ chức theo cấp

- Bản `19.0.2.5.1` sửa khung sơ đồ bị co trong bố cục Odoo và đổi chữ tiêu đề nhóm sang trắng. Đã nâng cấp trên `8069` lúc 13:02 ngày 28/11/2026 (giờ Bangkok). Kiểm tra trên trình duyệt dùng giao diện Odoo thật cho thấy bốn nhóm thử đứng cạnh nhau ở 1.270 px và xếp dọc ở 390 px. Bản sao trước nâng cấp tại `D:\ERP_EDUCATION_BACKUPS\odoo_education\2026-11-28_130211`.
- `19.0.2.5.0` thêm tổng quan theo nhóm đơn vị, tìm theo tên/mã và bố cục theo cấp lãnh đạo, đơn vị con và nhóm nhân sự. Giao diện dùng xanh dương làm màu chủ đạo. Xem [hướng dẫn sơ đồ tổ chức](documentation/edu_hr/12_so_do_to_chuc.md).
- Đã nâng cấp trên `odoo_education` và xác nhận `8069` phục vụ lại lúc 12:53 ngày 28/11/2026 (giờ Bangkok). Đã kiểm tra tổng quan, nhánh Ban Giám hiệu và nhánh khoa bằng dữ liệu hiện có ở máy chủ. Bản sao đã kiểm tra tại `D:\ERP_EDUCATION_BACKUPS\odoo_education\2026-11-28_125252`.

## Sơ đồ tổ chức và Tất cả nhân sự (28/11/2026)

- `19.0.2.4.0` bổ sung sơ đồ từ cây đơn vị và phân công đang hiệu lực, kiểm tra phạm vi ở máy chủ và giữ nhánh khi quay lại. Màn hình **Tất cả nhân sự** dùng lại danh sách hiện có và thêm nút mở wizard Excel. Xem [hướng dẫn sơ đồ tổ chức](documentation/edu_hr/12_so_do_to_chuc.md).
- Đã nâng cấp trên `odoo_education` và xác nhận `8069` phục vụ lại lúc 12:07 ngày 28/11/2026 (giờ Bangkok). Hai mục mới đã được kiểm tra ở máy chủ. Dữ liệu của 61 đơn vị và quyền theo phạm vi hiện có đã đối chiếu với bản sao trước nâng cấp tại `D:\ERP_EDUCATION_BACKUPS\odoo_education\2026-11-28_120433`.

## Quyền hồ sơ theo phạm vi (28/11/2026)

- `19.0.2.3.0` có quyền toàn trường chỉ đọc, quyền theo đơn vị và khoảng hiệu lực, màn hình cấp quyền cho Administrator và màn hình hồ sơ riêng theo phạm vi. Mặc định chưa bật quyền sửa. Xem [hướng dẫn phân quyền](documentation/edu_hr/11_quyen_ho_so_theo_pham_vi.md).
- Đã nâng cấp `edu_hr` trên `odoo_education` lúc 11:40 ngày 28/11/2026 (giờ Bangkok). Đã kiểm tra hai menu theo phạm vi và view cấp quyền của Administrator ở máy chủ. Người dùng xác nhận đã nghiệm thu đợt này. Chưa chạy bộ kiểm thử hồi quy tự động trên database hiện hữu. Bản sao trước nâng cấp nằm tại `D:\ERP_EDUCATION_BACKUPS\odoo_education\2026-11-28_113848`.

## Chuẩn bị bản cài đầu trên `odoo_education` (28/11/2026)

- Cây làm việc có bản ứng viên `edu_hr` `19.0.2.2.0`. Quyền xem hồ sơ cá nhân được kiểm tra ở máy chủ. Lịch sử theo hồ sơ và hai báo cáo yêu cầu nhóm Phụ trách cùng quyền đọc bản ghi. Wizard kiểm tra lại trạng thái, tài khoản và email ở bước thực thi. Thư mời dùng hàng đợi của Odoo.
- Đã thêm các ca hồi quy về quyền đọc, báo cáo và tài khoản. Kết quả 106 bài đạt bên dưới là lần chạy trước của bản `19.0.2.1.0`; bản ứng viên chưa chạy bộ kiểm thử Odoo. Giữ test, script và dữ liệu mẫu trong repo.
- Chờ duyệt riêng trước khi sửa cấu hình `8069` hoặc cài addon vào `odoo_education`. Google, cầu nối và nhập dữ liệu thật thuộc các lượt riêng.

## Mốc Đợt 1–4 trước khi chuẩn bị bản cài

Cập nhật lần cuối: 2026-11-16. File này ghi **tiến độ thực tế đã kiểm chứng**, không phải kế hoạch.
**Đợt 1: xong. Đợt 2: xong (OWL + nút chuyển vai trò; đã bỏ nút đổi mật khẩu). Đợt 3: xong. Đợt 4: đã triển khai và kiểm thử (báo cáo PDF, sơ yếu lý lịch, cầu nối OpenEduCat).**
Lỗi test gần nhất: không còn. Module `edu_hr` version `19.0.2.1.0`; module cầu nối `edu_hr_openeducat` `19.0.1.0.0`.
**Việc còn tồn đọng Đợt 2–3 được ghi ở `documentation\edu_hr\09_ton_dog_dot2_dot3.md`.**

## Git
- Mốc Đợt 2: commit `bb0fcd8` "Hoan thien Dot 2: Trang ca nhan OWL + chuyen vai tro Giang vien/Chuyen vien".
- **Đợt 3 + Đợt 4 chưa commit** (chờ bạn xem kết quả). Claude không commit nếu bạn chưa yêu cầu.

## Môi trường thử nghiệm
| DB | Mục đích | Trạng thái |
|---|---|---|
| `edu_hr_test` | Nghiệm thu thủ công + chạy test | 37 đơn vị, 10 hồ sơ, 8 tài khoản thử, 24 dòng quá trình mẫu, 1 kiêm nhiệm, 1 điều chuyển tương lai, báo cáo PDF sẵn sàng |
| `edu_hr_test_oe` | Tương thích OpenEduCat + nghiệm thu module cầu nối | Có `openeducat_core` + `edu_hr` + `edu_hr_openeducat`; 2 ánh xạ đơn vị mẫu + 1 giảng viên liên kết |
| `odoo_education` | DB đang dùng | **Không đụng tới**; server thật cổng 8069 vẫn chạy |

## Kết quả kiểm thử
- **106 test, 0 thất bại, 0 lỗi** (Đợt 1: 58 · Đợt 2: 16 · Đợt 3: 27 · Đợt 4: 5 cầu nối),
  chạy `run_edu_hr_tests.ps1 -Bridge` trên DB sạch tạm `edu_hr_test_ci_*` (tự xóa sau khi chạy).
  Không có `-Bridge`: 101 test.
- `run_edu_hr_tests.ps1` **tự tạo DB sạch tạm** thay vì dùng DB nghiệm thu (một số test đếm số dòng
  nhập Excel). Dùng `-InPlace` nếu muốn chạy ngay trên DB có sẵn (kết quả sẽ sai ở nhóm test đếm dòng).
- Kiểm tra đầu-cuối HTTP/JSON-RPC:
  - Đợt 2: 31/31 + 17/17 (OWL + vai trò).
  - Đợt 3: 7/7 (quá trình trên Trang cá nhân, không đọc trực tiếp model quá trình, không tạo điều chuyển).
  - Đợt 4: render báo cáo PDF thật — Danh sách nhân sự 25.181 bytes, Sơ yếu lý lịch 31.184 bytes
    (`scripts/check_reports.py`, dùng wkhtmltopdf tại `thirdparty\` của bản cài Odoo).

## Trạng thái hạng mục Đợt 2
| Hạng mục | Trạng thái |
|---|---|
| Wizard cấp/liên kết tài khoản (login = email, mật khẩu ngẫu nhiên, email mời) | Xong |
| Gán nhóm quyền theo loại nhân sự, chỉ whitelist | Xong |
| Từ chối Tạm nghỉ/Đã nghỉ việc/hưu; bỏ qua hồ sơ đã có tài khoản; kiểm login trùng | Xong |
| Trang cá nhân **OWL client action**: header navy/xanh, menu trái, 3 tab | Xong |
| **Nút chuyển vai trò Giảng viên ↔ Chuyên viên** (chỉ người có cả hai) | Xong |
| Nội dung khác nhau theo vai trò (Chuyên môn giảng dạy / Nghiệp vụ chuyên viên; bảng lương khác dòng) | Xong |
| Đổi mật khẩu | **Không làm riêng** – dùng chức năng có sẵn của Odoo: *Tùy chọn cá nhân → Bảo mật*. Đã bỏ nút và mã xử lý riêng khỏi module. |
| Chặn tự sửa `work_email`, địa chỉ, ngân hàng, barcode, pin qua `res.users` | Xong |
| Tông màu `#0B2A5B` / `#1E6FD9` | Xong (SCSS riêng) |
| KPIs / Chấm công / E-Office / UIS như ảnh | **Không làm** – ngoài phạm vi edu_hr (bạn đã loại trừ) |

## Trạng thái hạng mục Đợt 3
| Hạng mục | Trạng thái |
|---|---|
| 8 nhóm quá trình (model + màn hình quản lý + ACL) | Xong |
| Tổng hợp quá trình công tác: trước vào trường (nhập tay) + tại trường (`hr.version`) + kiêm nhiệm | Xong |
| Kiêm nhiệm `edu.hr.concurrent.post` (ràng buộc trùng/chồng lấn) | Xong |
| Điều chuyển `edu.hr.transfer` Nháp → Xác nhận → Áp dụng, + Hủy, + Điều chỉnh | Xong |
| Áp dụng theo `create_version` (không đổi công tác trước ngày hiệu lực) | Xong |
| Cron hằng ngày idempotent, xử lý quyết định quá hạn | Xong |
| Hiển thị quá trình thật trên Trang cá nhân (tab **Quá trình**) | Xong |
| Báo cáo tổng hợp, in ấn | **Chưa** – xem `09_ton_dog_dot2_dot3.md` (B3-3, B3-4) |
| Sơ yếu lý lịch đầy đủ theo mẫu ảnh ghi chú | **Chưa** – chờ O1; bản in hiện có các mục cố định đã thống nhất |
| Module cầu nối OpenEduCat (`edu_hr_openeducat`) | **Xong (Đợt 4)** |

## Trạng thái hạng mục Đợt 4 (16/11/2026)
| Hạng mục | Trạng thái |
|---|---|
| Báo cáo PDF **Danh sách nhân sự** (chọn nhiều hồ sơ, chỉ Phụ trách nhân sự) | Xong |
| Báo cáo PDF **Sơ yếu lý lịch** (1 hồ sơ; chỉ Phụ trách nhân sự) | Xong |
| Sơ yếu lý lịch: mục "Quan hệ gia đình / Đào tạo chi tiết / Khen thưởng – Kỷ luật" | **Chưa** – chờ O1, bản in ghi chú "chưa thống nhất" |
| Module cầu nối `edu_hr_openeducat`: bảng ánh xạ `edu.hr.dept.map` 1–1 | Xong |
| Đề xuất ánh xạ theo mã (`unit_code` ↔ `op.department.code`) có xem trước | Xong |
| Liên kết `op.faculty.emp_id` với ràng buộc 1–1 | Xong |
| Không đồng bộ tự động hai chiều; không khai báo trường OpenEduCat trong `edu_hr` | Đúng thiết kế |

## Lỗi thật đã phát hiện và sửa trong lúc kiểm thử
1. Trường mới trên `hr.employee` thiếu `groups="hr.group_hr_user"` → người dùng thường đọc tên nhân viên bị AccessError. Đã gắn groups cho mọi trường mới.
2. `[XOA]` ở Họ tên/Email bị lưu như chữ → nay báo lỗi "Không thể xóa trường bắt buộc".
3. Cú pháp Odoo 19: `<group string>` không hợp lệ trong search view; decoration trên trường bị giới hạn nhóm; related field khai báo thừa tham số.
4. `.ps1` không có BOM làm PowerShell 5.1 hiểu sai tiếng Việt → lưu UTF-8 có BOM.
5. **`ir.actions.client` không có `group_ids`** → quyền vào Trang cá nhân do menu quyết định (đã ghi vào tài liệu).
6. **`ValidationError`/`UserError` không nhận nhiều tham số vị trí** trong Odoo 19 → dùng `%` nối chuỗi.
7. **`create_version` trả lại version cùng ngày** thay vì tạo mới → khi áp dụng điều chuyển phải ghi bổ sung đơn vị/chức danh nếu version đó còn thiếu.
8. `views/process_views.xml` khai báo trước `views/menus.xml` → lỗi `External ID not found: menu_edu_hr_root`; đã đổi thứ tự.
9. `Registry.new(update_module=True)` không tạo bảng cho model mới → phải `odoo-bin -u edu_hr`.

## Hạn chế ghi nhận trước bản cài đầu

Xem [việc cần hoàn thiện sau](documentation/edu_hr/09_ton_dog_dot2_dot3.md) để biết trạng thái hiện tại của các mục dưới đây.
- **Chưa duyệt giao diện bằng trình duyệt thật**: máy không có Playwright/Selenium; đã kiểm bằng HTTP/JSON-RPC, render báo cáo PDF và xác nhận bundle OWL có chứa `edu_hr_personal_page`. Cần bạn mở trình duyệt xem.
- SMTP chưa xác minh: email mời đặt mật khẩu có thể không gửi được; tài khoản vẫn tạo với mật khẩu ngẫu nhiên.
- **Chưa có**: báo cáo thống kê đầu/cuối năm; in quyết định điều chuyển/kiêm nhiệm; sơ yếu lý lịch đầy đủ theo mẫu ảnh (chờ O1); `i18n/vi.po`; engine ngày hiệu lực cho trạng thái công tác; khóa tài khoản khi nghỉ việc/hưu; nhật ký `hr.version`.
- Các mục trên đã được ghi chi tiết tại **`documentation\edu_hr\09_ton_dog_dot2_dot3.md`** (mã B2-*, B3-*, X-*).
- `hr.version.wage` chưa đồng bộ với "Diễn biến lương" (đúng quyết định: để riêng).
- Ngày hiệu lực trạng thái công tác trong tương lai vẫn bị từ chối (engine chờ hiệu lực cho trạng thái chưa làm).
- Excel đơn vị đầy đủ (từ dòng 21) và file `.xlsx` nhân sự gốc chưa nhận; đang dùng file dựng lại.
- Chưa triển khai lên hệ thống thật: `addons_path` thật chưa có `dev_addons`; chưa cài `edu_hr` vào `odoo_education`.
- Chưa xử lý rủi ro hạ tầng đã báo (`backups\odoo.conf.backup`, `list_db=True`, nghe `0.0.0.0`).

## Quyết định kỹ thuật tự chọn
- `edu_hr` chỉ phụ thuộc `hr`, `mail`; mỗi nhóm quyền một `res.groups.privilege`.
- Loại nhân sự = 2 cờ `is_lecturer`/`is_staff`; **chuyển vai trò giao diện không đổi cờ và không đổi nhóm quyền** (chỉ đổi nội dung hiển thị).
- Mọi trường mới trên `hr.employee` có `groups="hr.group_hr_user"`; hàm nội bộ đọc bằng `sudo()`.
- Điều chuyển áp dụng bằng `create_version`; cron idempotent; quyết định đã áp dụng không xóa.
- Tám quá trình là 8 model riêng; mixin chỉ chứa phần thực sự chung.
- Nhãn giao diện viết thẳng tiếng Việt (chưa có `i18n/vi.po`).

## Kế hoạch trước bản cài đầu
1. **Nghiệm thu Đợt 4** (xem mục "Hướng dẫn nghiệm thu" ở dưới): in thử 2 báo cáo PDF, chạy thử 2 tiện ích của module cầu nối.
2. **Duyệt để commit mốc Đợt 3 + Đợt 4** (Claude không tự commit).
3. Trả lời câu hỏi mở **O1** (sơ yếu lý lịch đầy đủ), **O2** (file Excel gốc), **O4** (quyền theo kiêm nhiệm).
4. Xác nhận xử lý các tồn đọng trong `09_ton_dog_dot2_dot3.md` — nhất là **B2-5 (Giấy tờ hồ sơ)** và **B3-2 (khóa tài khoản khi nghỉ việc/hưu)** khi đưa vào sử dụng thật.

## Hướng dẫn nghiệm thu Đợt 4 ở môi trường thử trước đây

### A. In thử báo cáo PDF
1. `.\scripts\start_edu_hr_test_server.ps1` → http://localhost:8070
2. Đăng nhập `phutrach@test.local` / `Test@2026` → menu **Nhân sự trường**.
3. **Hồ sơ nhân sự** → chọn một số dòng → menu In (máy in ở góc trên) → **Danh sách nhân sự (PDF)**.
4. Mở một hồ sơ (VD 0760) → menu In → **Sơ yếu lý lịch (PDF)**.
5. Kiểm tra: đúng dữ liệu; mục "Quan hệ gia đình / Đào tạo chi tiết / Khen thưởng – Kỷ luật" có ghi chú "chưa thống nhất (O1)".

### B. Cầu nối OpenEduCat (chỉ trên DB `edu_hr_test_oe` — DB có `openeducat_core`)
6. Cài + nạp dữ liệu mẫu (đã làm sẵn; nếu chưa):
   ```powershell
   & $py "$srv\odoo-bin" -c "$srv\odoo.conf" --addons-path="$srv\odoo\addons,D:\ERP_EDUCATION\dev_addons" -d edu_hr_test_oe -i edu_hr_openeducat --stop-after-init --http-port=8079 --max-cron-threads=0 --logfile=$log
   & $py -I -X utf8 scripts\seed_dot4_bridge.py edu_hr_test_oe
   ```
7. Mở server trên DB này: `.\scripts\start_edu_hr_test_server.ps1 -Database edu_hr_test_oe -Port 8071`
   → http://localhost:8071 → `phutrach@test.local` / `Test@2026` → menu **Nhân sự trường** có thêm
   **"Ánh xạ đơn vị OpenEduCat"** (đang có 2 dòng mẫu K_KT, K_CK) và **"Đề xuất ánh xạ theo mã"**.
8. **"Đề xuất ánh xạ theo mã"**: chạy → danh sách khớp `unit_code` ↔ `op.department.code`
   (chỉ đề xuất những cặp chưa có) → chọn dòng → **Lưu**.
9. Kiểm tra ràng buộc 1–1: thử tạo bản ghi trùng đơn vị edu_hr hoặc trùng khoa OpenEduCat → bị từ chối.
10. Mở giảng viên OpenEduCat (Ứng dụng OpenEduCat → Faculty) thấy trường **"Mã nhân sự (edu_hr)"** = 0760.

### C. Chạy test
```powershell
.\scripts\run_edu_hr_tests.ps1 -Bridge        # 106 test (edu_hr + cầu nối)
.\scripts\run_edu_hr_tests.ps1                # 101 test (chỉ edu_hr)
.\scripts\check_reports.py edu_hr_test        # render báo cáo PDF thật
```
