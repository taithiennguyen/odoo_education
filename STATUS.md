# STATUS – Module Nhân sự `edu_hr` (Đợt 1 + Đợt 2)

Cập nhật lần cuối: 2026-11-15. File này ghi **tiến độ thực tế đã kiểm chứng**, không phải kế hoạch.
**Đợt 1: xong. Đợt 2: đã triển khai và kiểm thử tự động đạt; chờ duyệt giao diện trên trình duyệt.**
Lỗi test gần nhất: không còn. Module version `19.0.2.0.0`.

## Git
- Repo do người dùng khởi tạo; 1 commit `Khoi tao du an ERP Education` (không có file nhạy cảm).
- Chưa commit: `dev_addons/`, `documentation/`, `scripts/`, `STATUS.md`, thay đổi `CLAUDE.md`. Claude không commit nếu người dùng chưa yêu cầu.

## Môi trường thử nghiệm
| DB | Mục đích | Trạng thái |
|---|---|---|
| `edu_hr_test` | Nghiệm thu thủ công + chạy test | Sạch (0 đơn vị, 0 hồ sơ); có 3 tài khoản thử + admin |
| `edu_hr_test_oe` | Tương thích OpenEduCat | Có `openeducat_core` + `edu_hr` |
| `odoo_education` | DB đang dùng | **Không đụng tới**; server thật cổng 8069 vẫn chạy |

## Kết quả kiểm thử
- `edu_hr_test`: **74 test, 0 thất bại, 0 lỗi** (Đợt 1: 58 + Đợt 2: 16).
- `edu_hr_test_oe`: **74 test, 0 thất bại, 0 lỗi** (3 test OpenEduCat chạy thật).
- Cài/nâng cấp module: 0 lỗi. (Cài lần đầu có cảnh báo `selection` trên related field — đã sửa.)
- Kiểm tra đầu-cuối qua HTTP/JSON-RPC:
  - Đợt 1 (DB riêng đã xóa): 16/16 đạt.
  - Đợt 2 (DB riêng đã xóa): cấp tài khoản 3 hồ sơ + **31/31 đạt** — 3 loại nhân sự (0760 Cả hai, 0761 Giảng viên, 0790 Chuyên viên) đăng nhập, thấy menu "Thông tin cá nhân", không thấy "Nhân sự trường", xem đúng hồ sơ của mình, gửi mã giả bị bỏ qua, không sửa được hồ sơ, không đổi được email qua `res.users`, không vào wizard cấp quyền.

## Trạng thái hạng mục Đợt 1
| Hạng mục | Trạng thái |
|---|---|
| Khung module, nhóm quyền, ACL, danh mục khởi tạo | Xong |
| Đơn vị `hr.department`: mã, loại, nhóm hiển thị, khoa suy ra từ cây | Xong |
| Hồ sơ `hr.employee`: mã, số hiệu công chức, 2 cờ loại nhân sự, trạng thái, thông tin cá nhân | Xong |
| Lịch sử trạng thái + nhật ký thay đổi (người sửa, thời điểm, trước/sau) | Xong |
| Nhập Excel đơn vị / nhân sự: xem trước, xung đột, nhập lại không trùng, `[XOA]` | Xong |
| Phân quyền máy chủ | Xong |
| Màn hình quản lý (list/form/search/menu), file mẫu và template Excel | Xong (dựng view đã kiểm; **chưa duyệt bằng mắt**) |
| Tương thích OpenEduCat | Xong |
| Tài liệu `documentation/edu_hr/` (8 file) | Xong |

## Trạng thái hạng mục Đợt 2
| Hạng mục | Trạng thái |
|---|---|
| Wizard cấp/liên kết tài khoản (login = email, mật khẩu ngẫu nhiên, email mời) | Xong |
| Gán nhóm quyền theo loại nhân sự, chỉ whitelist | Xong |
| Từ chối Tạm nghỉ/Đã nghỉ việc/hưu; bỏ qua hồ sơ đã có tài khoản; kiểm login trùng | Xong |
| Trang cá nhân (Tab Hồ sơ / Quá trình / Bảng lương mẫu), xác định từ phiên đăng nhập | Xong |
| Đổi mật khẩu (wizard chuẩn, yêu cầu mật khẩu cũ) | Xong |
| Chặn tự sửa `work_email`, địa chỉ, ngân hàng, barcode, pin qua `res.users` | Xong |
| Kiểm thử tự động + kiểm thử HTTP đầu-cuối | Xong |
| Giao diện đúng ảnh minh họa (OWL, menu trái riêng, tông navy/xanh, tab lương/chuyên môn/hợp đồng…) | **Chưa** – xem giới hạn bên dưới |

## Lỗi thật đã phát hiện và sửa trong lúc kiểm thử
1. Trường mới trên `hr.employee` thiếu `groups="hr.group_hr_user"` làm người dùng thường đọc tên nhân viên cũng bị AccessError. Đã gắn groups cho mọi trường mới; hàm nội bộ đọc bằng sudo.
2. `[XOA]` ở Họ tên/Email bị lưu như chữ; nay báo lỗi "Không thể xóa trường bắt buộc".
3. Cú pháp Odoo 19: `<group string>` không hợp lệ trong search view; list dùng decoration trên trường bị giới hạn nhóm gây cảnh báo; trường related khai báo thừa tham số.
4. Script `.ps1` không có BOM làm PowerShell 5.1 hiểu sai tiếng Việt → đã lưu UTF-8 có BOM.

## Hạn chế / chưa làm
- **Trang cá nhân chưa giống ảnh minh họa**: hiện là form/tab chuẩn Odoo (tiếng Việt, chỉ đọc, đủ 3 tab), **chưa** là OWL client action với menu trái riêng, **chưa** tông navy `#0B2A5B`/xanh `#1E6FD9`, **chưa** các tab "Thông tin lương / Trình độ chuyên môn / Hợp đồng lao động / Quan hệ gia đình / Giấy tờ hồ sơ", và các mục KPIs / Chấm công / E-Office / UIS trong ảnh không thuộc edu_hr.
- **Chưa duyệt giao diện bằng trình duyệt thật** (đã kiểm test tự động và HTTP/RPC).
- SMTP trên máy này chưa xác minh: email mời đặt mật khẩu có thể không gửi ra được; tài khoản vẫn tạo với mật khẩu ngẫu nhiên (cần quản trị đặt lại hoặc cấu hình SMTP).
- Chưa có Đợt 3: 8 quá trình, kiêm nhiệm, điều chuyển, engine ngày hiệu lực, báo cáo, module cầu nối OpenEduCat.
- Ghi trực tiếp lên `hr.version` chưa vào nhật ký (Đợt 3). Ngày hiệu lực trạng thái tương lai bị từ chối.
- Sơ yếu lý lịch chưa có (chờ ảnh ghi chú). Excel đơn vị đầy đủ và file `.xlsx` nhân sự gốc chưa nhận: đang dùng file dựng lại; loại Ban/Trung tâm/Bộ môn và nhóm "Hỗ trợ" là suy ra từ sơ đồ.
- Chưa triển khai lên hệ thống thật: `addons_path` thật chưa có `dev_addons`; chưa cài `edu_hr` vào `odoo_education`.
- Chưa xử lý các rủi ro hạ tầng đã báo (mật khẩu DB dạng văn bản trong `backups\odoo.conf.backup`, `list_db=True`, nghe 0.0.0.0).

## Quyết định kỹ thuật tự chọn
- `edu_hr` chỉ phụ thuộc `hr`, `mail`; mỗi nhóm quyền một `res.groups.privilege`.
- Ràng buộc loại nhân sự/email/trạng thái chỉ áp dụng cho hồ sơ có `staff_code` (không phá luồng tạo `hr.employee` chuẩn/OpenEduCat).
- Tạm nghỉ: ngày hiệu lực/lý do không bắt buộc (O3 chưa trả lời); Đã nghỉ việc/hưu: bắt buộc.
- Danh mục tự tạo khi file Excel có giá trị mới (có cảnh báo). Mã tự sinh: số lớn nhất + 1, tối thiểu 4 chữ số. Ký hiệu xóa: `[XOA]` (chờ xác nhận).
- Nhãn giao diện viết thẳng tiếng Việt trong mã (chưa có `i18n/vi.po`). Xác nhận nhập chỉ lưu dòng hợp lệ.

## Việc tiếp theo (cần người dùng)
1. Nghiệm thu giao diện theo `documentation/edu_hr/05_kiem_thu_nghiem_thu.md`.
2. Trả lời các câu hỏi mở trong `documentation/edu_hr/06_cau_hoi_mo.md` (nhất là O1 sơ yếu lý lịch, O2 file Excel thật, O4 quyền theo kiêm nhiệm).
3. Duyệt trước khi bắt đầu Đợt 2.
