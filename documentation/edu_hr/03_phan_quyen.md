# Phân quyền

## Nhóm quyền (`security\edu_hr_security.xml`)
| Nhóm | Ý nghĩa | Kế thừa |
|---|---|---|
| `edu_hr.group_edu_hr_manager` – Phụ trách nhân sự | Xem, thêm, nhập Excel, cập nhật hồ sơ toàn trường | `hr.group_hr_user` (Officer). **Không** kế thừa `base.group_system` |
| `edu_hr.group_edu_hr_lecturer` – Giảng viên | Quyền dùng Trang cá nhân (Đợt 2); không cấp quyền gì trên `hr.employee` | `base.group_user` |
| `edu_hr.group_edu_hr_staff` – Chuyên viên | Như trên | `base.group_user` |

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

## Hành vi Odoo 19 đã kiểm chứng (cập nhật so với bản ghi chú cũ)
1. `base.group_user` không có ACL trên `hr.employee`/`hr.version`. Nhưng `hr.employee` override `search_fetch`/`fetch`: người dùng đó **vẫn tìm được và đọc trường công khai** qua `hr.employee.public`; **mọi trường riêng đều `AccessError`**. Form hồ sơ chuyển hướng (`RedirectWarning`) về danh bạ công khai.
2. Vì vậy trường mới trên `hr.employee` **phải** có `groups="hr.group_hr_user"` (xem docstring `odoo19\odoo\addons\hr\models\hr_employee.py`); thiếu thì người dùng thường đọc tên cũng lỗi (đã gặp và sửa).
3. Chỉnh nhóm quyền người dùng cần `base.group_erp_manager`/`base.group_system`; Phụ trách nhân sự bị từ chối khi ghi `group_ids` hoặc tạo `res.users`.
4. Xuất dữ liệu (`export_data`) của người dùng thường bị từ chối bằng `UserError`.
   **Quyết định 07/12/2026 (Đợt H3):** `export_data` cần nhóm chuẩn `base.group_allow_export` ngoài quyền đọc; nhóm Phụ trách nhân sự **không** kèm nhóm này và **không được cấp** nó, vì nhóm đó xuất được cả CCCD, ngân hàng… ngoài phạm vi quyền theo phạm vi F1. Giữ nguyên việc chặn `export_data`. Nếu cần xuất danh sách nhân sự: làm chức năng xuất riêng, chỉ gồm cột không nhạy cảm và có ghi nhật ký (việc sau Đợt H, **chưa làm**).
5. `ir.ui.menu.search_read` vẫn trả tên menu gốc cho mọi user (tên thôi, không mở được); menu thật hiển thị qua `load_web_menus` (đã lọc theo nhóm).

## Rủi ro đã biết
- `openeducat_core.group_op_back_office_admin` ("Manager") kế thừa `base.group_system` và có CRUD trên `hr.employee`: **không** dùng làm quyền nhân sự, **không** cấp cho nhân sự thường; cần kiểm kê tài khoản đang giữ nhóm này.
- Tài khoản tự ghi được một số trường employee của chính mình qua `res.users` (`HR_WRITABLE_FIELDS`: `work_email`, `private_*`, ngân hàng, `barcode`, `pin`…). Chưa chặn ở Đợt 1 vì chưa có tài khoản nhân sự; **bắt buộc xử lý ở Đợt 2**.
- Ghi trực tiếp lên `hr.version` chưa vào nhật ký (Đợt 3).
- `list_db=True`, `dbfilter` rỗng, `http_interface=0.0.0.0` ở cấu hình thật: cần siết khi đưa vào dùng thật.
