# Đợt 2 – Tài khoản và Trang cá nhân

## Phạm vi đã làm
| Hạng mục | File / cơ chế |
|---|---|
| Cấp/liên kết tài khoản theo loại nhân sự | `wizard/grant_user_wizard.py` (`edu.hr.grant.user.wizard`, `edu.hr.grant.user.line`), menu **Nhập dữ liệu → 3. Cấp tài khoản** |
| Trang cá nhân (Hồ sơ / Quá trình / Bảng lương mẫu) | `models/personal_view.py` (`edu.hr.personal.view`, TransientModel), `views/personal_view_views.xml`, menu **Thông tin cá nhân** |
| Đổi mật khẩu | **Không làm riêng**: dùng chức năng có sẵn **Tùy chọn cá nhân → Bảo mật** của Odoo (`change.password.wizard` chuẩn, yêu cầu mật khẩu cũ) |
| Chặn nhân sự tự sửa hồ sơ | `models/res_users.py`: loại `work_email`, địa chỉ, ngân hàng, `barcode`, `pin` khỏi `_self_accessible_fields` |

## Cấp tài khoản
- Trang thái: chọn nhân sự → **Chuẩn bị danh sách** (xem trước) → **Cấp tài khoản**.
- Tài khoản mới dùng email công việc làm login. Thư mời đặt mật khẩu dùng mẫu của `auth_signup` và được xếp vào hàng đợi. Kết quả trên wizard cho biết thư đã được xếp hay chưa. Trạng thái gửi thực tế xem trong hàng đợi email của Odoo.
- Nhóm quyền **chỉ từ whitelist**: `base.group_user` + `group_edu_hr_lecturer` (nếu `is_lecturer`) + `group_edu_hr_staff` (nếu `is_staff`). Không bao giờ gán `base.group_system`, `group_erp_manager`, OpenEduCat Manager, `group_edu_hr_manager`.
- Bước thực thi kiểm tra lại quyền trên hồ sơ và bỏ qua hồ sơ đã có tài khoản trong bản xem trước. Khi tạo hoặc liên kết, wizard từ chối hồ sơ lưu trữ, thiếu mã/email, tạm nghỉ, đã nghỉ việc hoặc đã nghỉ hưu. Trạng thái tạm nghỉ giữ nguyên quyền của tài khoản đã cấp.
- Liên kết chỉ thực hiện khi người phụ trách chọn thủ công. Tài khoản phải là tài khoản nội bộ đang hoạt động, có quyền vào công ty của hồ sơ, chưa gắn nhân sự khác và có email khớp duy nhất. Tài khoản quản trị kỹ thuật được quản lý riêng.
- Một hồ sơ ↔ một tài khoản (ràng buộc chuẩn `unique(user_id, company_id)` của Odoo).

## Trang cá nhân
- Máy chủ kiểm tra nhóm Giảng viên, Chuyên viên hoặc Phụ trách rồi xác định hồ sơ của người đăng nhập bằng `env.user.employee_id`. Sau đó mới nâng quyền để đọc các trường được phép trên hồ sơ này. `create()` của Trang cá nhân dựng dữ liệu từ `default_get`.
- Trả **danh sách trường whitelist** (không trả ngân hàng, giấy tờ, phụ cấp, kỷ luật…).
- Tab:
  - **Hồ sơ**: mã nhân sự, số hiệu công chức, họ tên, tên gọi khác, giới tính, ngày sinh, nơi sinh, quê quán, dân tộc, quốc tịch, CCCD, chiều cao, cân nặng, sức khỏe, nhóm máu, liên hệ, đơn vị, khoa, chức danh, chức vụ, loại nhân sự, trạng thái.
  - **Quá trình**: thông báo đang xây dựng (Đợt 3).
  - **Bảng lương**: bảng **MINH HỌA** cố định, không lấy dữ liệu thật, chưa tính lương/chọn kỳ/in/công bố.
- Người dùng không có hồ sơ liên kết → `AccessError` ("Tài khoản của bạn chưa được liên kết với hồ sơ nhân sự").
- **Không có nút "Đổi mật khẩu" trên Trang cá nhân**: dùng chức năng có sẵn của Odoo tại
  **Tùy chọn cá nhân → Bảo mật** (menu người dùng góc trên bên phải → *Tùy chọn cá nhân* →
  khu vực *Bảo mật* / *Đổi mật khẩu*). `edu_hr` **không** cài hay xử lý riêng hành động này.

## Giao diện OWL (bổ sung sau Đợt 2)
- Trang cá nhân là **client action OWL** (`edu_hr_personal_page`), không phải form chuẩn:
  header navy `#0B2A5B` → xanh `#1E6FD9`, cột trái (vai trò + 3 tab), cột phải nội dung.
- **Chuyển vai trò Giảng viên ↔ Chuyên viên**: chỉ hiện với người có cả hai cờ
  `is_lecturer` và `is_staff`. Đổi **nội dung hiển thị** (nhóm thông tin, dòng bảng lương),
  **không** đổi hồ sơ và **không** đổi nhóm quyền của tài khoản.
  Server từ chối (`UserError`) nếu yêu cầu vai trò mà hồ sơ không có.
- Tệp: `static/src/js/personal_page.js`, `static/src/xml/personal_page.xml`,
  `static/src/scss/personal_page.scss`.

## Phân quyền thêm
- `edu.hr.personal.view`: ACL cho `base.group_user` (transient, mỗi người chỉ dùng được theo phiên).
- `edu.hr.grant.user.wizard` / `.line`: chỉ `group_edu_hr_manager`; mọi method kiểm `has_group` ở server.
- Menu "Thông tin cá nhân" chỉ cho nhóm Giảng viên/Chuyên viên; menu "Nhân sự trường" giữ nguyên chỉ cho Phụ trách nhân sự.

## Hạn chế đã biết
- Trong ảnh minh hoạ có các mục **KPIs / Chấm công / E-Office / UIS**. **Chấm công / E-Office / UIS** không thuộc
  `edu_hr` và không được xây dựng. **KPIs đã được đưa vào phạm vi từ 09/12/2026** (Thiện chốt Q1) dưới dạng module mở rộng
  `edu_hr_kpi`, cùng tab **Nghiên cứu khoa học** của `edu_hr_research`: xem `15_thiet_ke_nckh_kpi.md`,
  `16_ke_hoach_trien_khai_nckh_kpi.md`, `18_quy_dinh_tu_file_excel_nckh.md`. Hai tab này gắn vào Trang cá nhân bằng một điểm mở rộng nhỏ.
- Chưa có tab "Thông tin lương / Trình độ chuyên môn / Hợp đồng lao động / Quan hệ gia đình /
  Giấy tờ hồ sơ" như trong ảnh — thuộc các đợt sau cùng sơ yếu lý lịch.
- Chưa duyệt giao diện bằng mắt; đã kiểm chứng qua HTTP/JSON-RPC và test tự động.

## Đăng nhập bằng Google cho nhân sự

Mã nguồn từ bản `19.0.2.8.0` bổ sung trang **Đăng nhập nhân sự HCMUTE** tại `/edu_hr/login`. Email Google đã xác minh phải khớp với email công việc của một hồ sơ nhân sự và tên đăng nhập của tài khoản Odoo đã liên kết. Odoo kiểm tra hồ sơ đang công tác hoặc tạm nghỉ, tài khoản đang hoạt động và vai trò được cấp. Lần liên kết đầu tự động áp dụng với Gmail và Google Workspace từ mọi tên miền. Google Account dùng địa chỉ do nhà cung cấp khác quản lý cần xác minh bổ sung trước khi liên kết. Sau lần đầu, Odoo đối chiếu thêm định danh Google đã liên kết. Trang sau đăng nhập tiếp tục mở theo vai trò.

### Cấu hình và chạy thử

1. Chọn **External** trong **Audience** của Google Auth Platform để thử với nhiều tên miền Google. Tạo OAuth Client loại **Web application**. Đăng ký chính xác URI `http://localhost:8069/edu_hr/google/callback` để thử trên trình duyệt tại máy cài Odoo. Khi dùng tên miền truy cập chính thức, khai báo một URI HTTPS tương ứng.
2. Admin nhập thông số tại **Cài đặt → Kỹ thuật → Tham số hệ thống**. Dùng `edu_hr.google_client_id`, `edu_hr.google_client_secret` và `edu_hr.google_redirect_uri` cho ba giá trị tương ứng. Giữ bí mật Client Secret trong Odoo và giữ `edu_hr.google_required` ở `0` trong lúc thử.
3. Chuẩn bị một hồ sơ và tài khoản Odoo đã liên kết với email Google được dùng để thử. Mở `http://localhost:8069/edu_hr/login` trong cửa sổ ẩn danh. Kiểm tra trang theo vai trò, tài khoản Google đã liên kết, email Google chưa được cấp, hồ sơ lưu trữ và tài khoản bị khóa.
4. Sau khi nghiệm thu Google thật và kiểm tra tài khoản nhân sự sẽ sử dụng, Admin đặt `edu_hr.google_required` thành `1` để bắt buộc đăng nhập Google đối với nhân sự. Đường vào cho Admin kỹ thuật là `/web/login?edu_hr_technical=1`. Đặt tham số thành `0` để quay lại trang đăng nhập chuẩn nếu cần.

[Google OpenID Connect](https://developers.google.com/identity/openid-connect/openid-connect) · [Quy tắc URI chuyển hướng](https://developers.google.com/identity/protocols/oauth2/web-server#uri-validation) · [Khi nào Google xác nhận quyền sở hữu email](https://developers.google.com/identity/sign-in/android/backend-auth)
