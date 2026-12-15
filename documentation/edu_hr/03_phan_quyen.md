# Phân quyền

## Nhóm quyền (`security\edu_hr_security.xml`)
| Nhóm | Ý nghĩa | Kế thừa |
|---|---|---|
| `edu_hr.group_edu_hr_manager` – Phụ trách nhân sự | Xem, thêm, nhập Excel, cập nhật hồ sơ toàn trường | `hr.group_hr_user` (Officer). **Không** kế thừa `base.group_system` |
| `edu_hr.group_edu_hr_lecturer` – Giảng viên | Quyền dùng Trang cá nhân (Đợt 2); không cấp quyền gì trên `hr.employee` | `base.group_user` |
| `edu_hr.group_edu_hr_staff` – Chuyên viên | Như trên | `base.group_user` |

**Định nghĩa "Phụ trách nhân sự" (chủ dự án chốt 08/12/2026, Đợt I3):** Phụ trách nhân sự = **quản trị hệ thống (`base.group_system`) kiêm nhóm `group_edu_hr_manager`**, tài khoản còn hoạt động. Không có Phụ trách "thường" (không phải quản trị). Hàm chuẩn duy nhất: `res.users._edu_is_hr_admin()` (`models/res_users.py`). Quy tắc thủ tục: **chỉ gán nhóm Phụ trách cho Admin**; Odoo không có chặn kỹ thuật trên form người dùng chuẩn (cách chặn bằng ràng buộc trên `res.users` đã bị loại), nên đây là kỷ luật vận hành. Ba đường của `edu_hr` (wizard cấp tài khoản, đồng bộ quyền theo phạm vi, quy tắc Q2) không bao giờ thêm nhóm này, có test khóa (`tests/test_hr_admin_definition.py`).

- **Đòi định nghĩa đầy đủ (quản trị + nhóm):** dashboard toàn trường và `get_workspace` (từ Đợt I3; trước đó chỉ cần nhóm), sơ đồ tổ chức, màn chủ (`_edu_hr_home_action`), xác nhận/quản lý quyết định nghỉ việc, xóa mềm/khôi phục hồ sơ. Tài khoản chỉ có nhóm Phụ trách (không phải quản trị) bị từ chối ở dashboard (`get_entries` trả rỗng) và không còn vai `manager` ở `get_workspace`.
- **Vẫn chỉ cần nhóm Phụ trách (không đổi):** nhập Excel, cấp tài khoản (wizard), tải tệp đính kèm theo ACL (`edu.hr.attachment.access._manager_allows`), báo cáo PDF và timeline (`_edu_check_private_profile_access`), ACL/menu của `hr.employee` và các quá trình, kiểm tra "Phụ trách cuối cùng", tài khoản được bảo vệ (`_edu_protected_user`), yêu cầu Google.

Mỗi nhóm một `res.groups.privilege` riêng để cấp đồng thời cho người "Cả hai". Quyền quản lý nhân sự **cấp riêng**, không mặc định cho chuyên viên. Quản trị viên mặc định (`base.user_admin`) và `base.user_root` được gán nhóm Phụ trách nhân sự để có thể vận hành.

## Ma trận quyền (Đợt 1)
| Dữ liệu | Phụ trách nhân sự | Giảng viên / Chuyên viên (tài khoản thường) |
|---|---|---|
| Danh bạ công khai (tên) | Đọc | Đọc (qua `hr.employee.public`, hành vi chuẩn Odoo) |
| Hồ sơ riêng: mã, loại, trạng thái, cá nhân, ngân hàng, sức khỏe, MST | Đọc/ghi | **Bị từ chối** (đọc, ghi, lọc, xuất) |
| Đơn vị (`hr.department`) | CRUD | Chỉ đọc (quyền chuẩn của Odoo) |
| Danh mục, nhật ký thay đổi, lịch sử trạng thái | Danh mục CRUD; nhật ký và lịch sử chỉ đọc | Không có quyền |
| Nhập Excel | Có | Không |
| Gán nhóm quyền `base.group_system` / sửa nhóm quyền người dùng | **Không** | Không |
| Menu "Nhân sự trường" | Thấy | Không thấy |

Trang cá nhân (Đợt 2) sẽ xác định nhân sự từ `env.user` ở máy chủ, không tin `employee_id` do client gửi, chỉ trả danh sách trường được phép.

## Quyền theo phạm vi (Đợt F)
Nhóm `edu_hr.group_edu_hr_scoped_user` chỉ làm hiện menu; quyền thật nằm ở `edu.hr.scope.grant` và được máy chủ kiểm trong từng lần gọi của `edu.hr.scoped.profile`. Không có ACL nào trên `hr.employee`, `hr.version` hay các model quá trình cho nhóm này. Vai trò (BGH, Trưởng/phó, **Thư ký khoa**), ma trận quyền, whitelist trường và các quy tắc bảo vệ: xem `11_quyen_ho_so_theo_pham_vi.md` và `13_ke_hoach_hoan_thien.md` (Đợt F – Quyết định đã duyệt).

### Ma trận theo vai (Đợt F1/F2, bản tóm tắt; nguồn gốc ở `11_quyen_ho_so_theo_pham_vi.md`)
Quyền theo phạm vi cấp qua `edu.hr.scope.grant` (màn "Quyền truy cập hồ sơ"), tách khỏi ma trận Đợt 1 ở trên. Chi tiết, bảng tải tệp theo vai (F2) và quy tắc bảo vệ: xem `11_quyen_ho_so_theo_pham_vi.md`; các quyết định đã duyệt ngày 05/12/2026: `13_ke_hoach_hoan_thien.md` (mục "Đợt F – Quyết định đã duyệt").

| Vai | Phạm vi | Quyền chính |
|---|---|---|
| Hiệu trưởng, Phó Hiệu trưởng (BGH) | Hồ sơ đang sử dụng trong công ty hiện tại | Chỉ đọc; **nhập quyết định** Bổ nhiệm, Khen thưởng, Kỷ luật (sửa bản ghi do chính mình nhập, không xóa) |
| Trưởng/phó khoa, viện | Khoa/Viện được giao và Bộ môn trực thuộc | Sửa hồ sơ, 6 quá trình (không Kỷ luật, không Lương), đổi Tạm nghỉ ↔ Đang công tác, xóa mềm, kết thúc kiêm nhiệm |
| Trưởng/phó bộ môn, phòng, ban, trung tâm | Đơn vị được giao | Như trên |
| Thư ký khoa (chỉ gắn với Khoa) | Khoa được giao và Bộ môn trực thuộc | Như Trưởng/phó nhưng **không xóa hồ sơ**, **không kết thúc kiêm nhiệm** |
| Chỉ thuộc đơn vị qua kiêm nhiệm | Đơn vị kiêm nhiệm | Chỉ tóm tắt, Bổ nhiệm trong phạm vi (chỉ đọc) và kiêm nhiệm tại đơn vị |

Người quản lý không sửa/xóa/đổi trạng thái hồ sơ của chính mình và của người đang giữ vai phạm vi còn hiệu lực. Từ 12/12/2026 (Phụ lục I) có thêm vai Trưởng/Phó của Phân hiệu, Tạp chí, Trạm Y tế (phạm vi chỉ là chính đơn vị; xem `11_quyen_ho_so_theo_pham_vi.md`). Từ Đợt I4 quyền phạm vi **tự động theo điều chuyển** (tự cấp khi "Lên chức vụ" được áp dụng, tự kết thúc khi đổi đơn vị, tự lưu trữ khi nghỉ việc/hưu; kiêm nhiệm không tự cấp): xem `11_quyen_ho_so_theo_pham_vi.md`, mục "Quyền tự động theo điều chuyển"; màn Điều chuyển và màn Quyền truy cập hiện báo trước việc sẽ xảy ra.

## Bảng quyền theo vai (chức năng × vai trò) – B3, hoàn thiện 16/12/2026
Một nguồn duy nhất: `models/role_capabilities.py` (`capability_table()`). Các ô của ba vai theo phạm vi tính từ chính `_Caps.for_grant` mà `scoped_profile` dùng để cho phép/từ chối; các ô còn lại khai báo ở `ROLE_CAPABILITIES` (cùng file). Hiện ở hai nơi, cùng bảng: (1) dashboard **Ma trận phân quyền → nút "Bảng quyền theo vai"** (RPC `get_capabilities`); (2) màn chỉ đọc **Nhân sự trường → Bảng quyền theo vai** (`edu.hr.capability.screen`, dùng để chụp hình cho báo cáo). Cả hai chỉ Admin kiêm Phụ trách. Trưởng và Phó của một đơn vị (kể cả bộ môn, phòng, ban, trung tâm, phân hiệu, tạp chí, trạm y tế) cùng một cột.

**Sáu cột:** Giảng viên · Chuyên viên (chỉ có quyền của chính mình) · Hiệu trưởng/Phó HT · Trưởng/Phó đơn vị · Thư ký khoa (vai theo phạm vi, **cộng thêm** vào quyền của chính mình) · Phụ trách nhân sự (Admin kiêm nhóm Phụ trách; thao tác qua màn hình Nhân sự của Odoo).

**Phần Document – hồ sơ và quá trình**
| Chức năng | Giảng viên | Chuyên viên | Hiệu trưởng, Phó HT | Trưởng/Phó đơn vị | Thư ký khoa | Phụ trách |
|---|---|---|---|---|---|---|
| Xem tóm tắt hồ sơ người khác (trong phạm vi) | Không | Không | Được | Được | Được | Được |
| Sửa hồ sơ người khác | Không | Không | Không | Được | Được | Được |
| Đổi Đang công tác ↔ Tạm nghỉ | Không | Không | Không | Được | Được | Được |
| Xóa mềm hồ sơ | Không | Không | Không | Được | **Không** | Được |
| Kết thúc kiêm nhiệm | Không | Không | Không | Được | **Không** | Được |
| Bổ nhiệm, Khen thưởng | Không | Không | Đọc, nhập, sửa bản do mình nhập | Đọc, nhập, sửa mọi bản ghi, xóa bản do mình nhập | như Trưởng/Phó | Đọc, nhập, sửa, xóa |
| Kỷ luật | Không | Không | Đọc, nhập, sửa bản do mình nhập | Không | Không | Đọc, nhập, sửa, xóa |
| Lịch sử bản thân, Công tác trước khi vào trường, Đào tạo, Bồi dưỡng | Không | Không | Không | Đọc, nhập, sửa mọi bản ghi, xóa bản do mình nhập | như Trưởng/Phó | Đọc, nhập, sửa, xóa |
| Diễn biến lương | Không | Không | Không | Không | Không | Đọc, nhập, sửa, xóa |
| Xếp bậc (quá trình thứ 9, A5) | Không | Không | Không | Không | Không | Đọc, nhập, sửa, xóa |
| Xem hồ sơ, quá trình, bảng lương mẫu (MINH HỌA) của chính mình | Được | Được | Được | Được | Được | Được |
| Tự sửa hồ sơ của mình | Không | Không | Không | Không | Không | Được (màn hình Nhân sự của Odoo) |

Trang cá nhân cần nhóm Giảng viên, Chuyên viên hoặc Phụ trách và hồ sơ liên kết với tài khoản; chế độ Giảng viên/Chuyên viên suy từ hai cờ trên hồ sơ, không từ nhóm quyền.

**Phần Technical – hệ thống**
| Nhóm | Chức năng | Ai được |
|---|---|---|
| AAA – Xác thực | Đổi mật khẩu của chính mình (đăng nhập Google nằm ngoài bảng, cấu hình riêng) | Mọi tài khoản |
| AAA – Phân quyền | Ma trận phân quyền: xem, cấp, kết thúc, hủy vai | Chỉ Phụ trách |
| AAA – Kiểm toán | Xem nhật ký thay đổi hồ sơ (ai sửa gì, khi nào) | Chỉ Phụ trách (chỉ đọc) |
| Sysadmin | Đồng bộ lại vai trò; nhập Excel nhân sự; quản lý danh mục (chức vụ, VTVL, bậc, tỷ lệ bậc…); cấp tài khoản | Chỉ Phụ trách |
| Dashboard | Dashboard toàn trường của Phụ trách (Trang quản lý) | Chỉ Phụ trách |
| Dashboard | Thống kê VTVL và bậc (tab "VTVL và bậc" của dashboard, A7) | Chỉ Phụ trách |
| Dashboard | Dashboard toàn trường của Ban Giám hiệu (số liệu tổng, chỉ đọc) | Chỉ Hiệu trưởng, Phó HT |
| Dashboard | Trang cá nhân | Mọi tài khoản có hồ sơ và nhóm phù hợp |

Test: `tests/test_role_capabilities.py` (nay gồm cả ô của Giảng viên, Chuyên viên, Phụ trách và phần Technical): từng ô đối chiếu với `read_profile()['capabilities']`, lời gọi thật vào RPC theo phạm vi, lời gọi ORM của Phụ trách, Trang cá nhân, đổi mật khẩu, quyền ACL của wizard/danh mục (được ⇒ làm được rồi hoàn tác, chặn ⇒ `AccessError`); thêm dòng vào bảng mà không viết cách kiểm thì test đỏ. Màn chỉ đọc được test là sinh từ cùng bảng, chỉ Admin mở được. Tour `edu_hr_role_matrix_capabilities` kiểm giao diện. Đột biến: bảng lệch nguồn (6 test đỏ), bỏ kiểm quyền nhập quá trình ở máy chủ (6 đỏ), bỏ kiểm quyền Admin của RPC bảng (5 đỏ), mở thêm quyền "Nhập Excel" cho Chuyên viên (2 đỏ).

## Hành vi Odoo 19 đã kiểm chứng (cập nhật so với bản ghi chú cũ)
1. `base.group_user` không có ACL trên `hr.employee`/`hr.version`. Nhưng `hr.employee` override `search_fetch`/`fetch`: người dùng đó **vẫn tìm được và đọc trường công khai** qua `hr.employee.public`; **mọi trường riêng đều `AccessError`**. Form hồ sơ chuyển hướng (`RedirectWarning`) về danh bạ công khai.
2. Vì vậy trường mới trên `hr.employee` **phải** có `groups="hr.group_hr_user"` (xem docstring `odoo19\odoo\addons\hr\models\hr_employee.py`); thiếu thì người dùng thường đọc tên cũng lỗi (đã gặp và sửa).
3. Chỉnh nhóm quyền người dùng cần `base.group_erp_manager`/`base.group_system`; Phụ trách nhân sự bị từ chối khi ghi `group_ids` hoặc tạo `res.users`.
4. Xuất dữ liệu (`export_data`) của người dùng thường bị từ chối bằng `UserError`.
   **Quyết định 07/12/2026 (Đợt H3):** `export_data` cần nhóm chuẩn `base.group_allow_export` ngoài quyền đọc; nhóm Phụ trách nhân sự **không** kèm nhóm này và **không được cấp** nó, vì nhóm đó xuất được cả CCCD, ngân hàng… ngoài phạm vi quyền theo phạm vi F1. Giữ nguyên việc chặn `export_data`. Nếu cần xuất danh sách nhân sự: làm chức năng xuất riêng, chỉ gồm cột không nhạy cảm và có ghi nhật ký (việc sau Đợt H, **chưa làm**).
5. `ir.ui.menu.search_read` vẫn trả tên menu gốc cho mọi user (tên thôi, không mở được); menu thật hiển thị qua `load_web_menus` (đã lọc theo nhóm).

## Rủi ro đã biết
- `openeducat_core.group_op_back_office_admin` ("Manager") kế thừa `base.group_system` và có CRUD trên `hr.employee`: **không** dùng làm quyền nhân sự, **không** cấp cho nhân sự thường; cần kiểm kê tài khoản đang giữ nhóm này.
- Tài khoản tự ghi được một số trường employee của chính mình qua `res.users` (`HR_WRITABLE_FIELDS`: `work_email`, `private_*`, ngân hàng, `barcode`, `pin`…). **Đã chặn từ Đợt 2:** `models/res_users.py` khai báo `_EDU_BLOCKED` (13 trường: `work_email`, `private_*`, `km_home_work`, `employee_bank_account_ids`, `barcode`, `pin`) và `_self_accessible_fields` loại chúng khỏi tập trường tự ghi.
- Ghi trực tiếp lên `hr.version` **đã vào nhật ký** (`models/hr_version.py`: `create`/`write` ghi `edu.hr.audit.log` khi thay đổi không đi qua `hr.employee`; có test).
- Cấu hình thật (xác minh 03/12/2026 qua cấu hình Odoo nạp, không đọc `odoo.conf`; chưa xác minh lại 08/12/2026): đã `list_db=False`, `dbfilter=^odoo_education$`. **Còn `http_interface=0.0.0.0`**, cần siết khi đưa vào dùng thật (xem `CLAUDE.md` mục 10).
