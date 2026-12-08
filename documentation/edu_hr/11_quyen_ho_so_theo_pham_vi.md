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
| **Thư ký khoa** (mới, chỉ gắn với Khoa) | Khoa được giao và các Bộ môn trực thuộc. | Như Trưởng/phó nhưng **không xóa hồ sơ** và **không kết thúc kiêm nhiệm**. |

Ngày bắt đầu và ngày kết thúc đều tính vào khoảng hiệu lực theo giờ Bangkok. Để trống ngày kết thúc nếu chưa chốt. Lưu trữ quyền để ngừng áp dụng. Vai trò theo đơn vị xét phiên bản công tác chính mới nhất đã tới ngày hiệu lực và các kiêm nhiệm đang hiệu lực. Khi một phân công chấm dứt, các phân công khác đang hiệu lực vẫn được xét.

**Người chỉ thuộc đơn vị qua kiêm nhiệm** (đơn vị chính ở nơi khác): người quản lý chỉ thấy tóm tắt, Bổ nhiệm có đơn vị thuộc phạm vi của mình (chỉ đọc) và kiêm nhiệm tại đơn vị; không sửa hồ sơ, không đọc các quá trình khác.

**Bảo vệ:** người quản lý không sửa, không xóa, không đổi trạng thái hay nhập quá trình cho **hồ sơ của chính mình** và của **người đang giữ vai phạm vi còn hiệu lực**; việc đó do Phụ trách làm. Ngoại lệ: BGH nhập quyết định cho người giữ vai (không áp dụng với chính mình).

**Người đã chuyển đơn vị vẫn giữ quyền cũ.** Điều chuyển không tự kết thúc quyền phạm vi. Màn **Điều chuyển** và màn **Quyền truy cập** hiện cảnh báo nổi bật để Admin tự xử lý.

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
