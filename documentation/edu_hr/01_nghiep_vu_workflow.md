# Nghiệp vụ và workflow

## Workflow đã thống nhất (WF.pdf)
- **WF01** Nhập hồ sơ → lưu hồ sơ → thiết lập tài khoản (email là tên đăng nhập) → gán quyền theo role → nhân sự đăng nhập → Giảng viên / Chuyên viên / Cả hai (chọn trang).
- **WF02** Trang cá nhân: Hồ sơ – Quá trình – Bảng lương; chỉ xem dữ liệu của mình.
- **WF03** Người phụ trách cập nhật hồ sơ, quá trình, điều chuyển, kiêm nhiệm; lưu lịch sử thay đổi (người sửa, thời điểm, trước/sau); thay đổi có ngày hiệu lực tương lai được lưu chờ hiệu lực.

## Quyết định đã chốt
| # | Quyết định |
|---|---|
| D1 | Hồ sơ gốc là `hr.employee`; giao diện backend OWL |
| D2 | Nhập hồ sơ **tách** khỏi cấp tài khoản. Bước cấp tài khoản (Đợt 2) tạo/liên kết user, tự gán nhóm quyền theo role đã nhập, gửi lời mời; bỏ qua người Tạm nghỉ/Đã nghỉ việc |
| D3 | Bảng lương chỉ là mẫu minh họa cố định, nhãn MINH HỌA. Luồng WF02 (chọn kỳ → đã công bố → in) không làm ở các đợt hiện tại |
| D4 | Người **Đã nghỉ việc/hưu** bắt buộc có ngày hiệu lực và lý do; thiếu thì báo lỗi dòng |
| D5 | Đơn vị công tác chính = Bộ môn nếu có, nếu không thì "Mã đơn vị"; khoa luôn suy ra từ cây; báo lỗi nếu không khớp |
| D6 | Quá trình công tác: trước khi vào trường nhập tay; tại trường hiển thị từ `hr.version` + kiêm nhiệm + điều chuyển, không lưu hai lần |
| D7 | Ngày hiệu lực áp dụng cho điều chuyển, kiêm nhiệm, đổi trạng thái; sửa hồ sơ thường có hiệu lực ngay. Phân biệt **ngày ghi nhận** (hệ thống) và **ngày hiệu lực** (nghiệp vụ) |
| D8 | Nhóm quyền tài khoản quản lý riêng, **không tự đổi theo kiêm nhiệm** hay nút chuyển giao diện Giảng viên/Chuyên viên |
| D9 | Tổ chức: Trường → 13 Khoa + 1 Viện / 16 Phòng-Ban / 12 Trung tâm (phẳng dưới Trường); bộ môn dưới Khoa; Thư ký khoa thuộc khoa |
| D10 | Email = tên đăng nhập; mã nhân sự duy nhất; số hiệu công chức là trường riêng; nhân sự không tự sửa hồ sơ |

Lưu ý: hai câu trả lời ngày 14/11 mâu thuẫn nhau về việc kiêm nhiệm có tự đổi nhóm quyền không; đã áp dụng trả lời cuối (D8). Chờ bạn xác nhận (xem 06).

## Đối chiếu mâu thuẫn đã xử lý
| # | Phát hiện | Xử lý trong Đợt 1 |
|---|---|---|
| C1 | WF01 vẽ luồng thẳng nhập → tài khoản → quyền | Tách bước theo D2 (Đợt 2) |
| C3 | WF02 bảng lương có chọn kỳ/công bố/in | D3: chỉ mẫu |
| C4 | Excel có 2 cột Giảng viên/Chuyên viên (1/0); WF03 dùng 2 ô tích | Hai trường Boolean `is_lecturer`, `is_staff`; "Cả hai" là nhãn tính; cờ độc lập với kiêm nhiệm |
| C5 | 3 cột đơn vị (Mã đơn vị, Khoa, Bộ môn) dễ mâu thuẫn | Lưu đơn vị cụ thể nhất, kiểm tra nhất quán (D5) |
| C6 | Loại đơn vị, Nhóm hiển thị là danh mục mở rộng | `edu.hr.unit.type`, `edu.hr.display.group` |
| C7 | Dòng gốc `truong` nhưng con ghi `TRUONG` | Chuẩn hóa chữ hoa khi đối chiếu mã |
| C8 | Mã `0760` có số 0 đầu | Ô kiểu số bị từ chối, không tự đệm số 0 |
| C9 | Mã tự sinh khi thiếu | Số lớn nhất + 1, tối thiểu 4 chữ số |
| C11 | Cột Excel mà Odoo chưa có (dân tộc, tôn giáo, nhóm máu, chiều cao, cân nặng, sức khỏe, MST…) | Thêm trường trong `edu_hr`; dữ liệu nhạy cảm giới hạn nhóm HR |
| C14 | WF03: lưu người sửa, thời điểm, trước/sau | `edu.hr.audit.log` |

Các mục còn lại (C2, C10, C12, C13, C15–C20 và SYLL) thuộc Đợt 2–3 hoặc đang chờ thông tin: xem [06_cau_hoi_mo.md](06_cau_hoi_mo.md).
