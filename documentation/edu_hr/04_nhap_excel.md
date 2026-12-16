# Nhập Excel

Luồng: **Nhập đơn vị → tải Excel nhân sự → xem trước & kiểm tra → xác nhận lưu hồ sơ.** (Cấp tài khoản là bước riêng ở Đợt 2.)
Menu: Nhân sự trường → Nhập dữ liệu → *1. Nhập đơn vị* / *2. Nhập nhân sự*. Có nút **Tải file mẫu**.

## Quy tắc chung
- Chỉ nhận `.xlsx`; dòng tiêu đề là dòng đầu có ≥ 2 tiêu đề đã biết. Tiêu đề không phân biệt hoa/thường và dấu tiếng Việt.
- Bước **Xem trước không ghi gì** vào dữ liệu. Mỗi dòng được phân loại: **Tạo mới / Cập nhật (hiện giá trị cũ → mới) / Không thay đổi / Lỗi / Xung đột**.
- Nút **Xác nhận lưu** chỉ lưu các dòng Tạo mới/Cập nhật hợp lệ; dòng lỗi, xung đột bị bỏ qua và liệt kê. Lỗi ghi một dòng không làm hỏng dòng khác.
- **Ô trống khi cập nhật = giữ dữ liệu cũ.** Muốn xóa một giá trị ghi `[XOA]` (không áp dụng cho Họ tên, Email, Đơn vị: báo lỗi).
- Nhập lại cùng file: mọi dòng thành "Không thay đổi", không tạo trùng, không đụng tới tài khoản/mật khẩu.
- Giá trị danh mục mới (loại đơn vị, dân tộc, học vị…) được tự tạo khi lưu, có cảnh báo ở bước xem trước.
- **Danh mục Chức vụ nền (từ 12/12/2026, Phụ lục I, 23 mục):** Hiệu trưởng, Phó Hiệu trưởng, Trưởng khoa, Phó Trưởng khoa, Viện trưởng, Phó Viện trưởng, Trưởng phòng, Phó Trưởng phòng, Trưởng bộ môn, Phó Trưởng bộ môn, Thư ký khoa, Giám đốc Trung tâm, Phó Giám đốc Trung tâm, Trưởng ban, Phó Trưởng ban, Trưởng trạm Y tế, Phó Trưởng trạm Y tế, Giám đốc Phân hiệu, Phó Giám đốc Phân hiệu, Chánh văn phòng Đảng ủy, Phó Chánh văn phòng Đảng ủy, Tổng biên tập Tạp chí khoa học, Phó Tổng biên tập Tạp chí khoa học. **Cột "Chức vụ" trong file Excel KHÔNG tạo và KHÔNG gán chức vụ** (từ P3, 15/12/2026): mã bỏ qua giá trị ở cột này, chỉ báo cảnh báo ở bước xem trước ("Chức vụ quản lý cấp ở Ma trận phân quyền; giá trị ở cột Chức vụ không được lưu") và không tự tạo chức vụ mới. **Cách đúng:** nhập hồ sơ bằng Excel trước, sau đó gán chức vụ quản lý bằng cách tick **Vai trò nhân sự** trong **Nhân sự trường → Ma trận phân quyền** (nhập số quyết định và ngày hiệu lực). Loại đơn vị nền: 12 (thêm Phân hiệu, Tạp chí).
- Chỉ nhóm Phụ trách nhân sự dùng được (kiểm tra ở máy chủ).
- **Chữ tiếng Việt chuẩn hóa NFC (Đợt H3, 07/12/2026):** mọi ô văn bản và tên danh mục được đưa về dạng dựng sẵn (NFC) trước khi so sánh/lưu, vì Excel từ macOS có thể ghi dấu dạng tổ hợp (NFD). Nhờ vậy tên/danh mục không bị trùng, nhập lại không bị coi là "Cập nhật", tìm theo tên gõ trong trình duyệt ra đúng. Dữ liệu đã lưu trước đó không bị chuyển đổi (kiểm chỉ đọc trên `odoo_education` ngày 07/12/2026: 0 bản ghi chưa NFC trên 218 cột).
- **Lưu theo lô (Đợt H3):** hồ sơ mới được tạo theo lô 50 dòng bằng một lần `create` (cùng hàm tạo hồ sơ, cùng nhật ký tạo, phiên bản công tác, liên hệ, ngân hàng; không tắt thêm tính năng nào so với khi lưu từng dòng; theo dõi/thông báo vốn đã tắt khi nhập Excel). Lô nào có lỗi thì hoàn lại cả lô và lưu lại **từng dòng** để báo đúng dòng lỗi, các dòng còn lại vẫn lưu. Mã nhân sự tự sinh trong lô không trùng nhau và bỏ qua các mã được nêu rõ ở dòng khác trong cùng file.
- **Số dòng tối đa mỗi file nhân sự: 1.000 dòng dữ liệu** (`MAX_STAFF_ROWS` trong `wizard/import_utils.py`). Lý do: lưu cả file là một yêu cầu HTTP; cấu hình thật có `limit_time_real = 120` giây và không khai báo `workers`, nên một yêu cầu quá 120 giây làm cả dịch vụ khởi động lại. Giới hạn chọn theo **ca chậm nhất**: Administrator, vì Odoo sinh sẵn ảnh đại diện (10 tệp mỗi hồ sơ) khi người có quyền ghi `ir.ui.view` tạo hồ sơ (`odoo/addons/hr/models/hr_employee.py` dòng 1424). Đo trên bản sao dữ liệu thật (sao lưu `2026-12-07_145839`, 07/12/2026): 1.000 dòng lưu ≈ 22 giây với Phụ trách nhân sự thường, **≈ 61 giây với Administrator** (khoảng một nửa giới hạn); 2.000 dòng của Administrator đo trên DB sạch mất 206 giây, vượt giới hạn. File vượt giới hạn bị từ chối ở bước xem trước với thông báo yêu cầu chia file; nhập lại các file nhỏ không tạo trùng. Nếu đổi cấu hình máy chủ (worker, thời gian) hoặc số module cài thêm, phải đo lại trước khi đổi giá trị này. **Vận hành:** hệ thống chạy không worker nên nhập file lớn nên làm ngoài giờ làm việc (xem `13_ke_hoach_hoan_thien.md`, mục Vận hành và danh sách theo dõi).

## Nhập đơn vị – cột
`STT` (bỏ qua) · **Mã đơn vị** · Tên đơn vị · Loại đơn vị · Mã đơn vị cha · Nhóm hiển thị
- Khóa đối chiếu: mã đơn vị, chuẩn hóa `strip().upper()` (`truong` = `TRUONG`).
- Lỗi: thiếu mã; mã trùng trong file; thiếu tên/loại khi tạo mới; đơn vị cha không tồn tại (file hoặc hệ thống); tự làm cha; vòng lặp cha–con.
- Thứ tự dòng trong file không quan trọng (cha có thể ghi sau con).

## Nhập nhân sự – cột bắt buộc: Mã nhân sự, Họ và tên, Email
Các cột tùy chọn: xem bảng ánh xạ ở [02](02_to_chuc_va_du_lieu.md). Cột bổ sung **Ngày hiệu lực trạng thái**, **Lý do trạng thái**.
- Khóa đối chiếu chính: **mã nhân sự**; email là kiểm tra bổ sung. Thiếu mã: tìm theo email, không có thì tự sinh mã (số lớn nhất + 1, ≥ 4 chữ số).
- **Xung đột** (không tự gộp, không ghi): mã thuộc người A nhưng email thuộc hồ sơ khác; mã chưa có nhưng email đã thuộc hồ sơ khác; email thuộc nhiều hồ sơ.
- **Lỗi**: mã/email trùng trong file; ô mã nhân sự là số (mất số 0 đầu); email sai định dạng; đơn vị không tồn tại; bộ môn không thuộc Mã đơn vị/Khoa; thiếu đơn vị/email/họ tên khi tạo; không chọn Giảng viên/Chuyên viên; trạng thái không hợp lệ; Đã nghỉ việc/hưu thiếu ngày hiệu lực hoặc lý do; ngày hiệu lực tương lai; ngày/số không hợp lệ.
- Đơn vị: Bộ môn nếu có, không thì Mã đơn vị (hoặc Khoa); Khoa trong file phải trùng khoa suy ra từ cây.
- **Cột "Mã VTVL" và "Bậc" (A3, `19.0.2.18.0`, tùy chọn):** mã tra theo `edu.hr.vtvl.code` (bỏ khoảng trắng, không phân biệt hoa/thường); mã không có, ngừng dùng hoặc thuộc nhóm QL ⇒ **lỗi** (không tự tạo danh mục). Bậc là số 1–5 (hoặc "Bậc 3") phải thuộc `grade_ids` của VTVL; có Bậc mà không có VTVL, VTVL giữ bậc (`inherit`, HT55) hoặc bậc ngoài VTVL ⇒ lỗi kèm danh sách bậc hợp lệ. Ô trống = giữ cũ; `[XOA]` = xóa (xóa VTVL xóa luôn bậc; vừa xóa VTVL vừa nhập Bậc, hoặc vừa đổi VTVL vừa `[XOA]` Bậc ⇒ lỗi). Đổi VTVL mà không nêu Bậc: bậc cũ không còn hợp lệ thì bị bỏ (cảnh báo); VTVL một bậc ⇒ bậc tự xác định; CM76 ⇒ tự gán theo Chức danh/Học hàm trong file hoặc trên hồ sơ (cùng quy tắc `hr.version._edu_auto_grade`, không ghi đè bậc có sẵn, có nhật ký); VTVL nhiều bậc khác ⇒ để trống và cảnh báo, không tự đoán. Xem trước hiện cũ → mới như mọi cột khác. Code: `wizard/import_wizard.py::_plan_vtvl`; test: `tests/test_import_vtvl.py`.
- Hai cột Giảng viên/Chuyên viên nhận 1/0 (hoặc x/có/không). Ô trống khi cập nhật = giữ.
- Email khác hồ sơ hiện có: nếu hồ sơ **chưa có tài khoản** thì cập nhật; nếu đã có tài khoản chỉ cảnh báo, không đổi login.
- Tạm nghỉ: ngày hiệu lực chưa bắt buộc (cảnh báo). Đã nghỉ việc/hưu: bắt buộc; thành công thì lưu trữ hồ sơ.
- Không tạo `res.users`, không gửi email.

## Nhập tỷ lệ bậc và biên chế (Excel) – mục 5, 16/12/2026
Menu **Danh mục → Nhập tỷ lệ bậc và biên chế (Excel)** (nhóm Phụ trách nhân sự). Luồng như các wizard khác: **Chọn file → Xem trước → Xác nhận lưu**; xem trước **không ghi** gì. File mẫu `static/xls/mau_ty_le_bac.xlsx` (sinh bằng `tools/generate_quota_template.py` từ chính dữ liệu nền Phụ lục II v9: nạp lại file mẫu cho kết quả "Không đổi" toàn bộ).
- **Sheet "Tỷ lệ bậc"** (theo cách trình bày của Phụ lục II): cột `Mã VTVL`, `Bậc`, rồi các cột năm `2026`…`2031`. Ô là số (`15`), chữ (`15%`, `2,9%`) hoặc ô định dạng phần trăm của Excel; `-` hoặc ô trống = chưa có viên chức. 2026 là **thực trạng**, 2027–2031 là **tỷ lệ áp dụng**.
- **Sheet "Biên chế"**: `Mã VTVL`, `Năm` (2027–2031), `Biên chế` (số nguyên ≥ 0), `Nguồn` (tùy chọn). Hộp "Biên chế trong file là số MINH HỌA" (mặc định bật, giữ nhãn minh họa); tắt thì **bắt buộc ghi nguồn** (số quyết định giao biên chế) ở cột Nguồn hoặc ô "Nguồn biên chế".
- **Kiểm chặt (cùng quy tắc với CSV nền, một nơi duy nhất `quota_rules.py`):** mã VTVL phải có trong danh mục, không thuộc nhóm QL và có ít nhất 2 bậc; bậc phải thuộc VTVL; không trùng dòng; mỗi nhóm (VTVL, năm) tổng **100%** (2026 sai số làm tròn ≤ 0,2); 2027–2031 mỗi tỷ lệ là **bội của 5%** và đúng **trần khoản 4 Mục I** (5 tổ hợp bậc); một chữ số thập phân; tỷ lệ 0 < x < 1 không có dấu % bị từ chối (nghi ghi 0,05 thay cho 5%); cột năm ngoài 2026–2031 bị từ chối; biên chế 2026 bị từ chối (thực trạng không có chỉ tiêu).
- **Toàn bộ hoặc không gì cả:** còn **một** lỗi thì nút "Xác nhận lưu" bị ẩn và gọi trực tiếp cũng bị từ chối; kế hoạch được dựng lại từ file lúc xác nhận (không tin bản xem trước).
- **Phiên bản và lịch sử:** ô "Phiên bản tỷ lệ" là nhãn văn bản (ví dụ "Phụ lục II v10"). Nạp **cùng phiên bản** thì sửa tại chỗ (dòng không còn trong file được lưu trữ); nạp **phiên bản khác** thì tỷ lệ đang dùng của cùng (VTVL, năm) được **lưu trữ**, không xóa; VTVL và năm không có trong file giữ nguyên. Báo cáo kiểm tra tỷ lệ chỉ đọc bản đang dùng. Mỗi lần lưu ghi một dòng vào **Danh mục → Lịch sử nhập tỷ lệ và biên chế** (người nhập, thời điểm, phiên bản, tên file, từng thay đổi cũ → mới; chỉ đọc).
- Biên chế (một số duy nhất mỗi VTVL và năm) được ghi đè khi nhập; giá trị cũ nằm trong lịch sử nhập ở trên. Code: `wizard/quota_import_wizard.py`; test: `tests/test_quota_import.py`.

## File mẫu (`dev_addons\edu_hr\static\xls\`)
| File | Dùng để |
|---|---|
| `mau_ty_le_bac.xlsx` | Mẫu nhập tỷ lệ bậc (sheet "Tỷ lệ bậc", 328 dòng dữ liệu nền dạng bảng Phụ lục II) và biên chế minh họa (sheet "Biên chế"); sinh bằng `tools\generate_quota_template.py` |
| `mau_don_vi.xlsx`, `mau_nhan_su.xlsx` | Template tải từ nút "Tải file mẫu" (`mau_nhan_su.xlsx` có thêm 2 cột Mã VTVL, Bậc ở cuối và hai sheet tra cứu "Hướng dẫn", "Danh mục VTVL"; nhập chỉ đọc sheet đầu) |
| `du_lieu_don_vi_mau.xlsx` | 37 đơn vị: 20 dòng thấy trong ảnh + 17 dòng suy ra từ sơ đồ (đánh dấu ở cột Ghi chú) |
| `du_lieu_nhan_su_mau_50.xlsx` | 50 hồ sơ 0760–0809 dựng theo đúng quy luật dữ liệu mẫu (thêm ngày hiệu lực/lý do **minh họa** cho 0808, 0809) |
| `nghiem_thu_10_lan1.xlsx` | 10 hồ sơ nghiệm thu, **không** có 2 cột ngày/lý do → 0809 báo lỗi |
| `nghiem_thu_10_lan2.xlsx` | Cùng 10 hồ sơ, đã có ngày hiệu lực/lý do → 0809 nhập được |
Sinh lại bằng `tools\generate_samples.py`. Khi có file `.xlsx` thật của bạn, hãy dùng file đó để nghiệm thu.
