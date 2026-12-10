# Việc cần hoàn thiện sau của phân hệ Nhân sự

Cập nhật ngày 29/11/2026 theo giờ Bangkok. Bản đang chạy là `edu_hr` `19.0.2.7.2` trên `odoo_education` tại `localhost:8069`. Người dùng đã nghiệm thu luồng Sơ đồ tổ chức trên desktop, xác nhận các tài khoản test mở được trang theo vai trò và đã thêm, sửa thành công hồ sơ test với biểu mẫu hiện có. Xem [trạng thái phát hành](../../STATUS.md).

## Dữ liệu và chức năng để bổ sung sau

| Việc | Hiện trạng và cách tiếp tục |
|---|---|
| Sửa dòng **Thư ký khoa** trong Excel nhân sự | Ảnh xem trước báo lỗi ở dòng 14 vì thiếu loại nhân sự. Giữ chức danh **Thư ký khoa**. Đánh dấu cột **Giảng viên** hoặc **Chuyên viên** theo hồ sơ thực tế, chọn cả hai nếu nhân sự thực sự thuộc cả hai loại. Chạy lại **Xem trước** để xác nhận hết lỗi trước khi lưu. |
| Bổ sung Bộ môn | Người dùng xác nhận Khoa và Viện đã đủ. Khi có danh sách Bộ môn, bổ sung các đơn vị còn thiếu và gắn từng Bộ môn vào đúng Khoa hoặc Viện. Kiểm tra nhánh trong Sơ đồ tổ chức sau khi nhập. |
| Hoàn thiện biểu mẫu quản lý theo đơn vị | Chức năng thêm và sửa hiện tại đã được thử thành công. Chờ người dùng liệt kê các trường và thao tác còn thiếu. Quyền quản lý theo vai trò có hiệu lực trong phạm vi được gán. Viện và Khoa đều bao gồm các Bộ môn trực thuộc. |
| Luồng khởi tạo Excel 4 sheet | Xem trước từng file Đơn vị và Hồ sơ nhân sự đã có. Hạng mục còn lại là một workbook có **Danh mục đơn vị**, **Hồ sơ nhân sự**, **Phân công** và **Quyền truy cập**. Dùng mã dạng văn bản, kiểm tra liên kết giữa các sheet và báo lỗi theo sheet, dòng, cột. Lần ghi khởi tạo cần hoàn tác toàn bộ nếu lỗi và nhập lại không tạo trùng. Dòng `TEST` hoặc `CHO_XAC_NHAN` được loại khỏi việc cấp quyền thật. Nhập dữ liệu thật thuộc lượt riêng. |
| Đăng nhập Google cho nhân sự | Mã nguồn `19.0.2.8.0` đã có trang đăng nhập và đối chiếu email Google với hồ sơ và tài khoản Odoo đã liên kết. Chờ nâng cấp, cấu hình OAuth Client và thử với tài khoản Google đã liên kết trước khi bật bắt buộc. |
| Cầu nối OpenEduCat | Mã cầu nối đã có. Chờ lượt kiểm tra và quyết định triển khai riêng trên môi trường hiện hữu. |

## Các ca còn chờ nghiệm thu

| Ca kiểm tra | Kết quả cần xác nhận |
|---|---|
| Quyền ngoài phạm vi và nhật ký | Thao tác sửa ngoài đơn vị được giao bị từ chối. Sửa thành công trong đơn vị được ghi đúng người thực hiện và giá trị thay đổi. |
| Lưu trữ hồ sơ chính | Hồ sơ test được lưu trữ và vẫn tra cứu được cùng lịch sử. |
| Kết thúc kiêm nhiệm | Chỉ phân công ở đơn vị được chọn kết thúc. Phân công vẫn có lịch sử và hồ sơ chính vẫn hoạt động ở đơn vị gốc. |
| Dashboard Ban Giám hiệu | Xác nhận riêng bằng tài khoản Hiệu trưởng hoặc Phó Hiệu trưởng. Lúc nâng cấp chưa có quyền Ban Giám hiệu đang hiệu lực. Dashboard phải mở theo vai trò và hồ sơ ở chế độ chỉ đọc. |
| Hồi quy ORM và báo cáo PDF | Chờ chạy bộ hồi quy của bản đang cài và nghiệm thu bản in Danh sách nhân sự, Sơ yếu lý lịch. Các ca ghi dữ liệu trên `odoo_education` cần được duyệt riêng. |

## Tồn đọng từ Đợt 2 (giao diện Trang cá nhân)

| # | Việc | Trạng thái | Ghi chú |
|---|---|---|---|
| B2-1 | Tab **"Thông tin lương"** (chi tiết hơn bảng lương MINH HỌA) | Chưa làm | Cần chốt cấu trúc dữ liệu lương thật (chưa có bảng lương trong hệ thống) |
| B2-2 | Tab **"Trình độ chuyên môn"** | Chưa làm | Đã có dữ liệu: học vị, học hàm, loại giảng viên, các bảng Đào tạo/Bồi dưỡng — chỉ cần tách thành tab riêng trên OWL |
| B2-3 | Tab **"Hợp đồng lao động"** | Chưa làm | Odoo Community không có `hr_contract`; hợp đồng gắn với `hr.version` (`contract_date_start/end`). Cần chốt hiển thị thế nào |
| B2-4 | Tab **"Quan hệ gia đình"** | Chưa làm | Chưa có trường dữ liệu; phụ thuộc O1 (danh sách trường sơ yếu lý lịch) |
| B2-5 | Tab **"Giấy tờ hồ sơ"** | Chưa làm | Cần quyết định lưu trữ file đính kèm (CCCD, bằng cấp) và phân quyền xem |
| B2-6 | Bảng lương: chọn kỳ / công bố / in | Chưa làm | Cố ý **không** làm (quyết định D3) — chỉ giữ bảng mẫu MINH HỌA |
| B2-7 | Nút **Đổi mật khẩu** trên Trang cá nhân | **Đã bỏ** (16/11) | Dùng *Tùy chọn cá nhân → Bảo mật* của Odoo |
| B2-8 | Mục **Nghiên cứu khoa học** trên Trang cá nhân | **Đang làm** (từ 10/12/2026) | Làm bằng module `edu_hr_research` qua điểm mở rộng tab của Trang cá nhân; hiện ở cả chế độ Giảng viên và Chuyên viên. Thiết kế: `15`, `16`, `18`. KPIs (`edu_hr_kpi`) cùng cơ chế. |

## Tồn đọng từ Đợt 3 (quá trình / điều chuyển)

| # | Việc | Trạng thái | Ghi chú |
|---|---|---|---|
| B3-1 | **Ngày hiệu lực cho nghỉ việc và nghỉ hưu** | Đã triển khai | Quyết định nghỉ việc và nghỉ hưu áp dụng theo ngày Bangkok. Với tạm nghỉ hoặc quay lại, người phụ trách đổi trực tiếp giữa **Tạm nghỉ** và **Đang công tác**. |
| B3-2 | **Thu hồi truy cập khi nghỉ việc hoặc nghỉ hưu** | Đã triển khai | Khóa tài khoản liên kết khi áp dụng quyết định đã xác nhận, giữ hồ sơ và lịch sử. Người tạm nghỉ tiếp tục đăng nhập theo quyền hiện có. |
| B3-3 | **Báo cáo tổng hợp** (thống kê đầu/cuối năm, theo đơn vị, theo loại nhân sự) | Chưa làm | Đã có số liệu trên dashboard và hai mẫu in Danh sách nhân sự, Sơ yếu lý lịch. Còn báo cáo thống kê theo kỳ và đơn vị. |
| B3-4 | **In ấn quyết định điều chuyển / kiêm nhiệm** | Chưa làm | Chỉ có báo cáo danh sách + sơ yếu lý lịch ở Đợt 4 |
| B3-5 | **Ghi nhật ký `hr.version`** (đọc/sửa lịch sử công tác) | Chưa làm | Nhật ký hiện chỉ ghi trường trên `hr.employee`, chưa ghi thay đổi trực tiếp trên `hr.version` |
| B3-6 | **Quy tắc quyền theo kiêm nhiệm** | Còn nghiệm thu | Phạm vi theo đơn vị đã xét phân công kiêm nhiệm đang hiệu lực. Kiểm tra kết thúc một phân công và giữ phạm vi từ các phân công còn lại. Xem thêm O4 về nhóm quyền tài khoản. |
| B3-7 | **Cảnh báo role lệch quyền** (người phụ tách quyền nhưng hồ sơ không có cờ tương ứng) | Chưa làm | Cần bố trí hiển thị ở màn hình quản lý |

## Việc chưa thuộc đợt nào nhưng còn tồn đọng

| # | Việc | Trạng thái | Ghi chú |
|---|---|---|---|
| X-1 | **Sơ yếu lý lịch đầy đủ theo mẫu** ("Quan hệ gia đình", "Đào tạo chi tiết"…) | Chờ O1 | Cần bạn gửi ảnh ghi chú; bản in hiện có ghi chú "chưa thống nhất" |
| X-2 | **Đối chiếu file Excel gốc** | Chờ O2 | Danh sách Bộ môn còn thiếu và việc sửa dòng Thư ký khoa được theo dõi ở mục dữ liệu phía trên. |
| X-3 | **i18n `vi.po`** | Chưa làm | Nhãn giao diện viết thẳng tiếng Việt trong mã |
| X-4 | **Duyệt giao diện bằng trình duyệt thật** | Đạt các luồng đã thử | Sơ đồ tổ chức trên desktop và trang theo vai trò của tài khoản test đã được người dùng xác nhận. Các ca còn lại nằm ở mục nghiệm thu phía trên. |
| X-5 | **SMTP** (email mời đặt mật khẩu) | Chưa xác minh | Log hệ thống thật có dấu hiệu lỗi kết nối SMTP |
| X-6 | **Triển khai lên hệ thống hiện hữu** | Đã làm | `edu_hr` `19.0.2.7.2` đang chạy trên `odoo_education` tại `8069`. |
| X-7 | **Hạ tầng và phục hồi** | Còn rà soát | Cấu hình hiệu lực đã giới hạn database và đặt `list_db=False`. Còn rà phạm vi lắng nghe HTTP, quản lý các bản sao cấu hình và diễn tập khôi phục khi được duyệt. |
| X-8 | **Thông báo tài khoản mới qua email thật** | Chưa xác minh | Phụ thuộc kiểm tra SMTP ở X-5. Thu hồi truy cập được theo dõi tại B3-2. |

Các quyết định nghiệp vụ đang mở được theo dõi trong [06_cau_hoi_mo.md](06_cau_hoi_mo.md).
