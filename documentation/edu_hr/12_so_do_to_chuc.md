# Sơ đồ tổ chức và Tất cả nhân sự

## Mở sơ đồ

Administrator kiêm Phụ trách nhân sự vào **Nhân sự trường → Sơ đồ tổ chức**. Trang tổng quan đặt Ban Giám hiệu ở trên và chia các đơn vị thành nhóm Khoa/Viện, Phòng/Ban, Trung tâm, Bộ môn hoặc Đơn vị khác khi có dữ liệu tương ứng. Ô tìm kiếm lọc theo tên hoặc mã trong nhánh đang hiển thị.

Khi chọn một đơn vị, tên đơn vị nằm trên cùng, sau đó là các tầng người đứng đầu và cấp phó. Các đơn vị trực thuộc và nhóm **Giảng viên**, **Thư ký**, **Nhân sự khác** hiện bên dưới. Chọn một người để xem thông tin cơ bản. Administrator có thể mở biểu mẫu quản lý trong hộp thoại. Đóng biểu mẫu hoặc bấm **Quay lại đơn vị** để trở về đúng nhánh.

Hiệu trưởng, Phó Hiệu trưởng và trưởng/phó đơn vị mở **Hồ sơ theo phạm vi → Sơ đồ tổ chức**. Mỗi nhánh và hồ sơ được kiểm tra theo quyền đang hiệu lực. Sơ đồ hiển thị dữ liệu chỉ đọc cho các vai trò này. Quyền sửa trường đã cấp tiếp tục thao tác tại **Hồ sơ theo phạm vi → Hồ sơ**.

## Dữ liệu của sơ đồ

- Cây lấy từ **Danh mục đơn vị**, theo quan hệ đơn vị cha–con. Administrator và người có quyền xem toàn trường thấy tất cả các khoa và đơn vị đang hoạt động thuộc phạm vi công ty hiện tại. Người xem theo đơn vị thấy các đơn vị đã cấp ngay ở cấp đầu nếu đơn vị cha nằm ngoài phạm vi.
- Mỗi khoa có nhánh riêng với các bộ môn và nhân sự theo phân công. Thư ký xuất hiện tại khoa được giao. Giảng viên xuất hiện tại bộ môn được giao. Trong Ban Giám hiệu, Hiệu trưởng và Phó Hiệu trưởng xuất hiện khi được phân công vào đơn vị và có chức vụ hoặc chức danh tương ứng.
- **Tầng hiển thị (B4, 16/12/2026)** không còn nhận dạng theo chữ của tên chức vụ mà đồng bộ với **Vai trò nhân sự** (`edu.hr.role.assignment`, nguồn duy nhất của vai quản lý), theo thứ tự: (1) vai đang hiệu lực tại đúng đơn vị đang mở (hoặc vai toàn trường như Hiệu trưởng/Phó Hiệu trưởng): Trưởng/Hiệu trưởng → tầng người đứng đầu, Phó/Phó Hiệu trưởng → tầng cấp phó, Thư ký khoa → nhóm Thư ký; không cần người đó có tài khoản; vai chưa đến ngày, đã kết thúc hoặc đã hủy nhập nhầm không tính; nhiều vai trong một đơn vị thì lấy cao nhất; (2) nếu không có vai: chức vụ trong danh mục, theo **mã VTVL quản lý** của chức vụ (QL10, QL31–QL39, QL50 là người đứng đầu; QL20, QL41–QL49, QL60 là cấp phó), rồi **gợi ý quyền** (`truong_don_vi`/`ban_giam_hieu` → người đứng đầu, `pho_don_vi` → cấp phó, `thu_ky` → Thư ký) - bước này bị bỏ qua với người chỉ giữ vai ở một đơn vị khác (ví dụ Giám đốc Trung tâm kiêm giảng viên ở Khoa: ở Khoa vẫn là Giảng viên); (3) còn lại theo cờ: Giảng viên hoặc Chuyên viên (Nhân sự khác). Quyền cấp tay (`edu.hr.scope.grant` không qua Vai trò nhân sự) không làm đổi sơ đồ. Chức vụ có tên giống "Trưởng khoa" nhưng không thuộc danh mục thì **không** được nhận ra theo chữ nữa (hiện theo cờ). Phân nhóm một đơn vị đọc vai trò bằng **một** truy vấn cho cả lô thành viên. Loại đơn vị Phân hiệu và Tạp chí chưa có nhóm riêng nên hiện trong nhóm **Đơn vị khác**.  Nếu có một đơn vị gốc loại **Trường**, tổng quan đưa các đơn vị ngay dưới cấp Trường lên màn hình đầu. Đường dẫn đơn vị vẫn dùng cây gốc đã khai báo.
- Công tác chính lấy từ phiên bản có hiệu lực mới nhất. Kiêm nhiệm xuất hiện khi đến ngày hiệu lực và được đánh dấu **Kiêm nhiệm**. Sơ đồ dùng chung truy vấn phân công với màn hình hồ sơ theo phạm vi.

## Quản lý toàn bộ hồ sơ

Administrator mở **Nhân sự trường → Tất cả nhân sự** để dùng lại danh sách và bộ lọc hiện có. Nút **Mới** mở biểu mẫu hồ sơ. Nút **Nhập Excel** mở wizard nhập nhân sự một sheet hiện hành.

## Nghiệm thu

Kiểm tra Administrator thấy tất cả các khoa đã khai báo. Mở Ban Giám hiệu và ít nhất hai khoa khác nhau, kiểm tra thứ tự cấp trưởng và cấp phó, đi xuống bộ môn, mở hồ sơ rồi quay lại đúng nhánh. Kiểm tra thêm một phòng, một viện và tìm đơn vị bằng tên không dấu. Kiểm tra Trưởng khoa thấy khoa mình và bộ môn trực thuộc. Thử mở khoa khác để xác nhận bị từ chối. Kiêm nhiệm tương lai chưa xuất hiện.

Giao diện phân tầng với tông xanh dương đang chạy trên `8069` ở bản `19.0.2.5.1`. Trên màn hình máy tính đủ rộng, các nhóm đơn vị đứng cạnh nhau. Trên điện thoại, các nhóm xếp dọc để dễ đọc.
