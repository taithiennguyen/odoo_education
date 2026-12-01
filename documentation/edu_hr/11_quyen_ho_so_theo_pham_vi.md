# Quyền hồ sơ theo phạm vi

## Quản lý quyền

Administrator kiêm Phụ trách nhân sự mở **Nhân sự trường → Quyền truy cập hồ sơ** để chọn tài khoản nội bộ, vai trò, công ty, đơn vị và ngày hiệu lực. Cấp quyền theo công ty đang sử dụng trong Odoo. Tài khoản có quyền quản trị hoặc quyền HR rộng không dùng màn hình phân quyền theo phạm vi.

| Vai trò | Phạm vi |
|---|---|
| Hiệu trưởng, Phó Hiệu trưởng | Xem hồ sơ đang sử dụng trong công ty hiện tại. |
| Trưởng/phó khoa, viện | Khoa hoặc Viện được giao và các Bộ môn trực thuộc trực tiếp. |
| Trưởng/phó bộ môn, phòng, ban, trung tâm | Đơn vị được giao. |

Ngày bắt đầu và ngày kết thúc đều tính vào khoảng hiệu lực theo giờ Bangkok. Để trống ngày kết thúc nếu chưa chốt. Lưu trữ quyền để ngừng áp dụng. Vai trò theo đơn vị xét phiên bản công tác chính mới nhất đã tới ngày hiệu lực và các kiêm nhiệm đang hiệu lực. Khi một phân công chấm dứt, các phân công khác đang hiệu lực vẫn được xét. Gán vai trò và đơn vị là đủ để người quản lý có quyền xem, thêm, sửa và lưu trữ theo phạm vi.

## Màn hình của người được cấp quyền

Trang mặc định của Admin là **Sơ đồ tổ chức**. Hiệu trưởng và Phó Hiệu trưởng vào **Dashboard nhân sự toàn trường** ở chế độ chỉ đọc. Người quản lý đơn vị vào **Quản lý đơn vị**. Giảng viên, Thư ký và Chuyên viên vào **Thông tin cá nhân** theo tài khoản đã cấp. Nếu có nhiều vai trò quản lý còn hiệu lực, người dùng có thể chuyển vai trò trong **Không gian nhân sự**. Khi có cả vai trò toàn trường và vai trò đơn vị, dashboard mở trước.

Mở **Không gian nhân sự** và tìm theo họ tên hoặc mã nhân sự. Người quản lý có thể tạo hồ sơ trong đơn vị thuộc phạm vi, sửa thông tin hồ sơ có trên biểu mẫu, lưu trữ hồ sơ chính hoặc kết thúc kiêm nhiệm tại đúng đơn vị. Kết thúc kiêm nhiệm có hiệu lực ngay, lưu ngày kết thúc và giữ phân công để tra cứu lịch sử. Tài khoản, quyền truy cập và email liên kết tài khoản do Admin quản lý.

Máy chủ kiểm tra vai trò, công ty và phạm vi cho từng thao tác, đồng thời ghi nhật ký với tài khoản thực hiện.

## Kiểm tra trước phát hành

Các ca hồi quy trong `dev_addons/edu_hr/tests/test_scoped_profile.py` bao gồm trang mặc định theo vai trò, dashboard chỉ đọc, tạo hồ sơ tại Bộ môn trực thuộc Viện, từ chối ngoài phạm vi, sửa có nhật ký, lưu trữ hồ sơ chính và kết thúc kiêm nhiệm trong ngày. Các ca ghi trên `odoo_education` cần được duyệt riêng.
