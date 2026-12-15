# Quyền hồ sơ theo phạm vi

> Đợt F (05/12/2026, chia F1/F2) mở rộng tài liệu này. Quyết định, ma trận quyền và whitelist đầy đủ nằm ở `13_ke_hoach_hoan_thien.md`, mục "Đợt F – Quyết định đã duyệt". Phần dưới là mô tả vận hành.

## Quản lý quyền

**Định nghĩa (Đợt I3, 08/12/2026):** "Phụ trách nhân sự" trong tài liệu này luôn là **quản trị hệ thống kiêm nhóm `group_edu_hr_manager`** (`res.users._edu_is_hr_admin()`); xem `03_phan_quyen.md`. Quy tắc thủ tục: chỉ gán nhóm Phụ trách cho Admin (không có chặn kỹ thuật trên form người dùng chuẩn của Odoo). Dashboard toàn trường và vai `manager` của `get_workspace` đòi đủ định nghĩa này; nhập Excel, cấp tài khoản, tải tệp và báo cáo vẫn chỉ cần nhóm.

Administrator kiêm Phụ trách nhân sự mở **Nhân sự trường → Quyền truy cập hồ sơ** để chọn tài khoản nội bộ, vai trò, công ty, đơn vị và ngày hiệu lực. Cấp quyền theo công ty đang sử dụng trong Odoo. Tài khoản có quyền quản trị hoặc quyền HR rộng không dùng màn hình phân quyền theo phạm vi (nếu được thêm quyền HR rộng sau khi cấp, quyền phạm vi chuyển sang trạng thái **Tạm treo**).

| Vai trò | Phạm vi | Quyền chính |
|---|---|---|
| Hiệu trưởng, Phó Hiệu trưởng | Xem hồ sơ đang sử dụng trong công ty hiện tại. | Chỉ đọc. Đọc và **nhập quyết định** Bổ nhiệm, Khen thưởng, Kỷ luật; sửa bản ghi do chính mình nhập; không xóa. |
| Trưởng/phó khoa, viện | Khoa hoặc Viện được giao và các Bộ môn trực thuộc trực tiếp. | Sửa hồ sơ, nhập/sửa 6 quá trình (không Kỷ luật, không Lương), đổi Tạm nghỉ ↔ Đang công tác, xóa mềm hồ sơ, kết thúc kiêm nhiệm; xóa bản ghi quá trình chỉ khi do chính mình nhập. |
| Trưởng/phó bộ môn, phòng, ban, trung tâm | Đơn vị được giao. | Như trên. |
| Giám đốc/Phó Giám đốc **Phân hiệu**, Tổng biên tập/Phó Tổng biên tập **Tạp chí**, Trưởng/Phó trưởng **Trạm Y tế** (thêm 12/12/2026, Phụ lục I, `edu_hr` 19.0.2.14.0) | **Chỉ chính đơn vị được cấp** (không kéo theo đơn vị con; `_unit_ids` không đổi, chỉ Khoa/Viện gồm thêm Bộ môn trực thuộc). Mỗi vai chỉ gắn đúng loại đơn vị của nó (Phân hiệu, Tạp chí, Trạm Y tế). | Như Trưởng/phó phòng; không có nhóm hay quy tắc riêng, dùng chung nhóm "người dùng theo phạm vi". |
| **Thư ký khoa** (mới, chỉ gắn với Khoa) | Khoa được giao và các Bộ môn trực thuộc. | Như Trưởng/phó nhưng **không xóa hồ sơ** và **không kết thúc kiêm nhiệm**. |

**Nhãn vai (đồng bộ Phụ lục I, 12/12/2026; chỉ đổi nhãn, khóa vai và quyền không đổi):** Trưởng khoa / Phó Trưởng khoa; Viện trưởng / Phó Viện trưởng; Trưởng phòng / Phó Trưởng phòng; Trưởng ban / Phó Trưởng ban; Giám đốc Trung tâm / Phó Giám đốc Trung tâm; Trưởng bộ môn / Phó Trưởng bộ môn; Trưởng trạm Y tế / Phó Trưởng trạm Y tế; Giám đốc Phân hiệu / Phó Giám đốc Phân hiệu; Tổng biên tập Tạp chí khoa học / Phó Tổng biên tập Tạp chí khoa học.

Ngày bắt đầu và ngày kết thúc đều tính vào khoảng hiệu lực theo giờ Bangkok. Để trống ngày kết thúc nếu chưa chốt. Lưu trữ quyền để ngừng áp dụng. Vai trò theo đơn vị xét phiên bản công tác chính mới nhất đã tới ngày hiệu lực và các kiêm nhiệm đang hiệu lực. Khi một phân công chấm dứt, các phân công khác đang hiệu lực vẫn được xét.

**Người chỉ thuộc đơn vị qua kiêm nhiệm** (đơn vị chính ở nơi khác): người quản lý chỉ thấy tóm tắt, Bổ nhiệm có đơn vị thuộc phạm vi của mình (chỉ đọc) và kiêm nhiệm tại đơn vị; không sửa hồ sơ, không đọc các quá trình khác.

**Bảo vệ:** người quản lý không sửa, không xóa, không đổi trạng thái hay nhập quá trình cho **hồ sơ của chính mình** và của **người đang giữ vai phạm vi còn hiệu lực**; việc đó do Phụ trách làm. Ngoại lệ: BGH nhập quyết định cho người giữ vai (không áp dụng với chính mình).

**Người đã chuyển đơn vị** không còn giữ quyền cũ: từ Đợt I4 điều chuyển đơn vị **tự kết thúc** dòng quyền ở đơn vị khác đơn vị đến (xem mục "Quyền tự động theo điều chuyển" ngay dưới). Màn **Điều chuyển** báo trước quyền sẽ bị kết thúc; màn **Quyền truy cập** vẫn cảnh báo các dòng cấp tay/cũ còn lệch đơn vị.

## Quyền tự động theo điều chuyển (Đợt I4, 08/12/2026)

Chủ dự án chốt: quyền ở `edu.hr.scope.grant` **tự động theo điều chuyển** cho mọi vai gợi ý (Ban Giám hiệu, Trưởng/Phó đơn vị, Thư ký khoa), không cần Admin cấp tay. Menu **Quyền truy cập hồ sơ** giữ nguyên để xem, kiểm tra và xử lý ngoại lệ (mọi việc cần xử lý giao cho Admin kiêm Phụ trách, `res.users._edu_is_hr_admin()`). Mã: `models/scope_auto.py` (chỉ mã, không bảng, không `-u`), gọi từ `transfer._apply_one`, `transfer.action_supersede` và `departure._apply_due`.

| Sự kiện | Việc hệ thống làm |
|---|---|
| Quyết định **"Lên chức vụ"** được áp dụng (cron hoặc nút "Áp dụng"; đúng ngày hiệu lực, không cấp sớm) | Chức vụ đến có `permission_hint`: `truong_don_vi` → `head_<loại đơn vị>`, `pho_don_vi` → `deputy_<loại>`, `thu_ky` → `secretary_faculty` (chỉ đơn vị loại Khoa), `ban_giam_hieu` → `rector` nếu tên chức vụ chuẩn hóa đúng "Hiệu trưởng", còn lại `vice_rector` (toàn trường). Dòng quyền ở đơn vị của Bổ nhiệm mới, `date_from` = ngày hiệu lực. `khac` không cấp gì. |
| Điều chuyển **đổi đơn vị** (kể cả "Lên chức vụ" có đơn vị đến) | Mọi dòng quyền **theo đơn vị** của người đó mà đơn vị đến **khác** đơn vị được cấp bị kết thúc: `date_to` = ngày hiệu lực − 1 (lưu trữ nếu ngày đó sớm hơn `date_from`; không xóa). So đúng đơn vị, không so theo phạm vi: Trưởng khoa chuyển xuống bộ môn con của chính khoa cũng mất quyền Trưởng khoa. Chuyển vào đúng đơn vị được cấp thì giữ. Quyền toàn trường (Ban Giám hiệu) **không** bị điều chuyển đơn vị kết thúc. |
| Cấp vai tự động mới | "Mỗi người một vai tự động hiện hành": kết thúc các dòng **tự động** cũ (kể cả Ban Giám hiệu). Dòng **cấp tay** giữ nguyên, chỉ báo trong ghi chú trên hồ sơ. Còn người khác giữ cùng vai ở đơn vị đó: không tự kết thúc, chỉ báo. |
| Quyết định điều chỉnh được áp dụng, hoặc nút "Đánh dấu bị thay thế" | Kết thúc mọi dòng tự cấp của quyết định cũ (`date_to` = hôm trước), rồi áp dụng quy tắc của quyết định mới. Quyền đã kết thúc không tự khôi phục (Admin bật lại tay nếu cần). |
| **Nghỉ việc/hưu** được áp dụng | Lưu trữ mọi dòng quyền của tài khoản (kể cả cấp tay), có nhật ký; làm **sau** bước khóa tài khoản, trong savepoint riêng, lỗi chỉ ghi log (`_logger.error`, không ghi nội dung ngoại lệ) và không làm hỏng việc khóa. |
| **Kiêm nhiệm** | Không tự cấp quyền. |
| Sửa chức vụ/đơn vị trực tiếp trên hồ sơ (không qua điều chuyển) | Không đổi quyền; màn Quyền truy cập cảnh báo nếu đơn vị chính nằm ngoài đơn vị được cấp. |

**Không đủ điều kiện (không chặn điều chuyển):** không có tài khoản, tài khoản không hoạt động/không nội bộ, có quyền quản trị hoặc HR rộng (`hr.group_hr_user`), chưa có quyền vào công ty, đơn vị không hợp lệ, đơn vị không có vai phù hợp (loại ngoài Khoa/Bộ môn/Viện/Phòng/Ban/Trung tâm; Thư ký ở bộ môn), hoặc lỗi bất ngờ. Khi đó điều chuyển **vẫn được áp dụng**; có dòng nhật ký (`scope.grant.skip:<id quyết định>`), ghi chú trên hồ sơ (chatter, không gửi email) và **đúng một việc cần làm** (`mail.activity`, loại có sẵn "To-Do") cho mỗi Admin kiêm Phụ trách, nêu lý do chung chung (không email, không lý do nhạy cảm). Không có Admin nào thì chỉ có nhật ký, ghi chú và log cảnh báo. Việc cần làm tạo với `mail_activity_quick_update` nên **không gửi email**.

**Ban Giám hiệu:** mỗi lần tự cấp còn tạo một việc cần làm "Đã tự cấp quyền Ban Giám hiệu cho … (quyết định …)" để Admin rà lại; không chặn việc áp dụng.

**Dấu nguồn (phương án A, không `-u`):** mỗi dòng quyền tự cấp có một dòng `edu.hr.audit.log` (`source='transfer'`, `field_name='scope.grant.auto:<id quyết định>:<id quyền>'`); các dòng `scope.grant.end:…`, `scope.grant.skip:…`, `scope.grant.archive:…` ghi việc kết thúc/không cấp/lưu trữ. Chạy lại cron hoặc áp dụng lại không tạo trùng (dấu theo quyết định + khóa tự nhiên người/vai/đơn vị/công ty; việc cần làm theo người nhận + tiêu đề có số quyết định). Phương án B (trường `source_transfer_id` trên `edu.hr.scope.grant`, bộ lọc "Tự động/Thủ công" và "Quyền lệch đơn vị") cần `-u`: xem `13_ke_hoach_hoan_thien.md`, mục Đợt I4.

**Thu hồi nhanh:** Nhân sự trường → Quyền truy cập hồ sơ → mở dòng quyền → bỏ chọn "Đang sử dụng" (lưu trữ); nhóm menu tự gỡ nếu người đó hết quyền.

**Giới hạn đã biết:** chức vụ mới có gợi ý "Khác" không kết thúc vai tự động hiện hành (hạ chức cần Admin tự lưu trữ); điều chỉnh không khôi phục quyền đã kết thúc; kiêm nhiệm và xóa mềm hồ sơ chưa tự đổi quyền; hai người cùng vai ở một đơn vị chỉ được báo, không tự kết thúc.

## Một vai quản lý mỗi người ở mỗi đơn vị (chủ dự án chốt 15/12/2026)
Ở **Ma trận phân quyền** (`edu.hr.role.assignment._edu_assign`, gọi từ `edu.hr.role.matrix.confirm_assign`): cấp vai quản lý mới cho một người thì mọi vai quản lý **khác** của chính người đó ở **cùng đơn vị** tự bị thu hồi, không hỏi lại. Vai quản lý gồm Hiệu trưởng, Phó Hiệu trưởng, Trưởng/Phó đơn vị, Trưởng/Phó bộ môn, Thư ký khoa (Trưởng thay Phó và Phó thay Trưởng đều áp dụng).
- **Cùng đơn vị** = đúng cùng `department_id` (hai vai toàn trường cũng là "cùng đơn vị"). Vai ở đơn vị khác, kể cả bộ môn con của khoa, **không** bị đụng (kiêm nhiệm giữa các đơn vị vẫn được). Cờ Giảng viên/Chuyên viên (vai chuyên môn) không bao giờ bị đụng.
- **Thu hồi** = kết thúc vai cũ ở `ngày hiệu lực mới - 1`, `end_decision_no` = số quyết định của vai mới, không xóa lịch sử (vai cũ bắt đầu cùng hoặc sau ngày hiệu lực mới thì chỉ **lưu trữ**), ghi nhật ký "thu hồi do cấp vai quản lý mới cùng đơn vị", cùng một transaction với việc tạo vai mới (lỗi ở đâu thì không đổi gì). Dòng quyền do vai sinh ra kết thúc theo vai.
- **Dòng quyền cấp tay** (`edu.hr.scope.grant` không do vai nào sinh ra, kể cả dòng đang được một vai liên kết) cùng người, cùng đơn vị, khác loại vai cũng bị kết thúc cùng ngày; nhật ký ghi rõ nguồn "cấp tay".
- **Form xác nhận hiện trước** danh sách "Sẽ kết thúc: <chức danh> · <đơn vị> (nguồn)"; không có ô bỏ tick; danh sách cập nhật khi đổi đơn vị hoặc ngày hiệu lực. Quy tắc "thay người" (chức vụ một người) giữ nguyên và chạy cùng transaction.
- Không áp dụng cho vai tạo qua điều chuyển (`scope_auto`) vào lúc áp dụng quyết định; vai điều chuyển đã có thì **bị thu hồi như vai khác** khi tick vai mới.
Test: `tests/test_role_one_per_unit.py` (18 test) và tour `edu_hr_role_matrix_one_per_unit`.

## Bảng quyền theo vai (B3, hoàn thiện 16/12/2026)
Bảng "vai nào được làm gì" có **sáu cột** (Giảng viên, Chuyên viên, Hiệu trưởng/Phó HT, Trưởng/Phó đơn vị, Thư ký khoa, Phụ trách nhân sự) và hai phần **Document** (hồ sơ, quá trình) và **Technical** (AAA: xác thực, phân quyền, kiểm toán; Sysadmin; Dashboard). Ba cột theo phạm vi tính từ `_Caps.for_grant` (nguồn thi hành quyền của mục "Quản lý quyền"), nên khi đổi quyền phạm vi bảng đổi theo và test đỏ nếu lệch. Vai theo phạm vi **cộng thêm** vào quyền của chính mình (Giảng viên/Chuyên viên). Xem ở dashboard Ma trận phân quyền (nút "Bảng quyền theo vai") và ở màn chỉ đọc **Nhân sự trường → Bảng quyền theo vai** (chỉ Admin kiêm Phụ trách); bảng đầy đủ ở `03_phan_quyen.md`.

## Màn hình của người được cấp quyền

Trang mặc định của Admin là **Sơ đồ tổ chức**. Hiệu trưởng và Phó Hiệu trưởng vào **Dashboard nhân sự toàn trường** ở chế độ chỉ đọc. Người quản lý đơn vị vào **Quản lý đơn vị**. Giảng viên, Thư ký và Chuyên viên vào **Thông tin cá nhân** theo tài khoản đã cấp. Nếu có nhiều vai trò quản lý còn hiệu lực, người dùng có thể chuyển vai trò trong **Không gian nhân sự**. Khi có cả vai trò toàn trường và vai trò đơn vị, dashboard mở trước.

Mở **Không gian nhân sự** và tìm theo họ tên hoặc mã nhân sự. Người quản lý có thể tạo hồ sơ trong đơn vị thuộc phạm vi, sửa thông tin hồ sơ có trên biểu mẫu (không gồm Chức vụ), nhập các quá trình theo ma trận quyền, đổi Tạm nghỉ ↔ Đang công tác (bắt buộc ngày hiệu lực và lý do), lưu trữ hồ sơ chính hoặc kết thúc kiêm nhiệm tại đúng đơn vị. Kết thúc kiêm nhiệm có hiệu lực ngay, lưu ngày kết thúc và giữ phân công để tra cứu lịch sử. Tài khoản, quyền truy cập và email liên kết tài khoản do Admin quản lý.

Máy chủ kiểm tra vai trò, công ty và phạm vi cho **từng** thao tác (mặc định từ chối, không tin dữ liệu client gửi), đồng thời ghi nhật ký với tài khoản thực hiện.

## Kiểm tra trước phát hành

Các ca hồi quy trong `dev_addons/edu_hr/tests/test_scoped_profile.py`, `test_scope_matrix.py`, `test_scope_isolation.py`, `test_scope_warnings.py` bao gồm trang mặc định theo vai trò, dashboard chỉ đọc, ma trận vai × thao tác, không lộ dữ liệu giữa các đơn vị, chặn tự sửa mình/người giữ vai, whitelist trường, từ chối ngoài phạm vi, sửa có nhật ký. Các ca ghi trên `odoo_education` cần được duyệt riêng.

## Tệp đính kèm (Đợt F2)

Tệp quyết định (Bổ nhiệm, Khen thưởng, Kỷ luật, Điều chuyển, Kiêm nhiệm, Nghỉ việc) tải qua route riêng `/edu_hr/attachment/<id>`, **không** dùng `/web/content`. Máy chủ kiểm lại ở từng lần tải: tệp nằm trong tệp đính kèm của bản ghi, đúng loại, nhân sự đang trong phạm vi và vai được phép.

| Vai | Tải xuống | Tải lên |
|---|---|---|
| Chính chủ | Khen thưởng, Bổ nhiệm, Kỷ luật, Điều chuyển (đã xác nhận trở đi), Kiêm nhiệm của mình; không có Nghỉ việc | Không |
| Trưởng/phó, Thư ký | Bổ nhiệm, Khen thưởng của nhân sự trong phạm vi | Bổ nhiệm, Khen thưởng mà vai được sửa |
| Người chỉ có kiêm nhiệm tại đơn vị | Bổ nhiệm có đơn vị thuộc phạm vi | Không |
| BGH | Bổ nhiệm, Khen thưởng, Kỷ luật của mọi người | Ba loại trên, chỉ bản ghi do chính mình nhập |
| Phụ trách nhân sự | Theo ACL của từng loại bản ghi | Qua form quản trị |

Mỗi lượt tải file **Kỷ luật** được ghi vào nhật ký (nguồn `download`) trước khi trả tệp; ghi log lỗi thì không trả tệp. **Từ Đợt I5 điều này đúng cho cả đường chuẩn `/web/content` và `/web/image`** (Phụ trách nhân sự và Administrator qua được kiểm quyền chuẩn của Odoo nên tải được bằng đường đó; Officer và Giảng viên/Chuyên viên vẫn bị chặn 404/403): mỗi lượt đúng một dòng như route F2, kể cả xem trước và thumbnail; tải lại nhiều lần thì mỗi lượt một dòng. Tệp Khen thưởng, Bổ nhiệm, Điều chuyển và tệp ngoài `edu_hr` không ghi.

**Giới hạn còn lại:** không bắt đọc trực tiếp bằng ORM/RPC hoặc mã chạy `sudo()` (không đi qua `ir.binary`); người làm được là Admin kiêm Phụ trách (vai tin cậy). Tệp chưa gắn bản ghi (`res_id = 0`) cũng không ghi. Chi tiết: `13_ke_hoach_hoan_thien.md`, mục Đợt I5. Tệp tối đa 10 MB, mỗi bản ghi tối đa 10 tệp; người theo phạm vi không gỡ được tệp.
