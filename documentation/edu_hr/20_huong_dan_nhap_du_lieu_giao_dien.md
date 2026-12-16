# 20. Hướng dẫn thao tác giao diện: nhập đơn vị, nhập nhân sự, cấp tài khoản (13/12/2026)

**Đối tượng đọc:** người phụ trách nhân sự (Admin kiêm Phụ trách) thao tác trên `odoo_education` bằng trình duyệt.
**Phạm vi:** chỉ hướng dẫn, chưa thực hiện gì trên `odoo_education`. Căn cứ: mã `edu_hr 19.0.2.14.0` khi viết; đã cập nhật phần cột Mã VTVL/Bậc (từ `19.0.2.18.0`), mã hiện hành `19.0.2.20.0` (wizard nhập `wizard/import_wizard.py`, wizard cấp tài khoản `wizard/grant_user_wizard.py`, các view XML tương ứng) và lần nhập thử trên DB tạm ngày 12/12/2026.
**Chưa xác minh bằng giao diện thật:** tên nút và menu **của Odoo chuẩn** (ví dụ "Hành động", "Lưu trữ", "Tìm kiếm thêm…") ghi theo hiểu biết về Odoo 19, có thể lệch một vài chữ trong bản dịch tiếng Việt. Tên menu và nút **của `edu_hr`** lấy trực tiếp từ mã nguồn.

Điều kiện chung: đăng nhập `admin` (đã thuộc nhóm Phụ trách nhân sự, kiểm `SELECT` ngày 13/12/2026). Thứ tự bắt buộc: **A (đơn vị) → B (nhân sự) → C (tài khoản)**. Mọi lệnh ở đây chạy trong trình duyệt, không có lệnh PowerShell.

---

## A. Nhập `Danhmucdonvi.xlsx` rồi lưu trữ đơn vị "Quản trị"

**File:** `C:\Users\LENOVO\Downloads\Danhmucdonvi.xlsx` (đã nhập thử trên DB tạm: 90 dòng, 0 lỗi). Wizard chỉ đọc **sheet đầu tiên** ("Danh mục đơn vị"); ba sheet còn lại ("Hướng dẫn", "Danh mục", "Bộ môn - nháp") **không** được nhập. Cột bắt buộc ở sheet đầu: Mã đơn vị, Tên đơn vị, Loại đơn vị, Mã đơn vị cha, Nhóm hiển thị.

### A1. Trước khi nhập: ghi lại trạng thái ban đầu
1. Menu trên cùng **Nhân sự trường → Danh mục đơn vị**.
2. Phải thấy đúng **1 dòng**: "Quản trị" (cột Mã đơn vị trống, Số nhân sự 1: hồ sơ của `admin`). Nếu khác 1 dòng, dừng và báo.
3. (Tuỳ chọn) **Nhân sự trường → Sơ đồ tổ chức**: ghi lại để so sánh sau (chưa có đơn vị nào của trường nên gần như trống).

### A2. Nhập
1. Menu **Nhân sự trường → Nhập dữ liệu → 1. Nhập đơn vị**.
2. Màn hình "Nhập Excel", ô **Loại dữ liệu** hiện "Danh mục đơn vị" (không sửa được).
3. Ô **File Excel (.xlsx)**: bấm biểu tượng tải lên (hoặc kéo thả), chọn `Danhmucdonvi.xlsx`.
4. Bấm **Xem trước** (nút xanh ở thanh đầu). Chưa có gì được ghi vào cơ sở dữ liệu ở bước này.
5. Kiểm tra các ô đếm phía trên bảng:

| Ô đếm | Mong đợi |
|---|---|
| Tạo mới | **90** |
| Cập nhật | 0 |
| Không đổi | 0 |
| Lỗi | **0** |
| Xung đột | 0 |

   Cột "Thông báo" của cả 90 dòng phải **trống** (không cảnh báo "Sẽ tạo mới danh mục…": 12 loại đơn vị và 3 nhóm hiển thị đã có sẵn).
6. Nếu đạt, bấm **Xác nhận lưu các dòng hợp lệ**, đọc hộp thoại ("Chỉ các dòng Tạo mới / Cập nhật hợp lệ được lưu…") rồi bấm đồng ý.
7. Màn hình chuyển sang "Đã nhập": **Đã lưu = 90**, **Lưu thất bại = 0**; mọi dòng cột "Kết quả" là "Đã lưu".

**Nếu "Lỗi" > 0 hoặc có cảnh báo "Sẽ tạo mới danh mục loại đơn vị…":** đừng bấm Xác nhận. Bấm **Chọn file khác** (hoặc đóng màn hình), chép nội dung cột Thông báo và gửi lại. Xem trước không ghi gì nên bỏ đi không để lại dấu vết.

### A3. Lưu trữ đơn vị "Quản trị"
1. **Nhân sự trường → Danh mục đơn vị**. Bây giờ phải có **91 dòng** (90 + Quản trị).
2. Ô tìm kiếm: bấm mũi tên lọc, chọn bộ lọc **Chưa có mã đơn vị**. Chỉ còn 1 dòng "Quản trị".
3. Mở dòng đó (bấm vào tên) để vào form. Kiểm tra "Mã đơn vị" trống và "Đơn vị cha" trống.
4. Biểu tượng bánh răng (⚙, "Hành động") ở đầu form → **Lưu trữ** → xác nhận **Lưu trữ**.
5. Quay lại danh sách, bỏ bộ lọc: còn **90 dòng** đang hoạt động; bật bộ lọc **Đã lưu trữ** thấy "Quản trị" (chữ mờ).

**Quay lui:** bộ lọc **Đã lưu trữ** → mở "Quản trị" → ⚙ → **Bỏ lưu trữ**.
**Không xóa** đơn vị này, chỉ lưu trữ.

### A4. Dấu hiệu nhận biết nhập đúng (đủ cả ba)
- Danh mục đơn vị: **90** đơn vị đang hoạt động; tổng cả lưu trữ là **91**.
- Nhóm theo **Loại đơn vị** (bộ lọc nhóm): vẫn chỉ các loại có sẵn, không xuất hiện loại lạ.
- **Nhân sự trường → Sơ đồ tổ chức**: gốc là "Trường Đại học Công nghệ Kỹ thuật TP. Hồ Chí Minh" (không đổi trước/sau). Dấu hiệu khác biệt nằm ở nhóm **"Đơn vị khác"**: trước khi lưu trữ có **4** đơn vị (Phân hiệu, Tạp chí, Trạm Y tế **và "Quản trị"**), sau khi lưu trữ còn **3**. (Đã diễn tập trên DB tạm 13/12/2026: nhóm này 4 → 3, tổng đơn vị trong sơ đồ 47 → 46, các nhóm còn lại Khoa/Viện 15, Phòng/Ban 15, Trung tâm 13. "Quản trị" không hiện thành một gốc riêng trong sơ đồ.)
- Hồ sơ của chính tài khoản `admin` vẫn ghi đơn vị "Quản trị" (đơn vị lưu trữ), cột "Số nhân sự" của đơn vị này là 1. Việc này không gây lỗi; chỉ cần biết khi thấy hồ sơ admin nằm ở đơn vị đã lưu trữ.

Tiêu chí kiểm bằng `SELECT` chỉ đọc (nếu muốn): `SELECT count(*) FILTER (WHERE active), count(*) FROM hr_department;` mong đợi `90 | 91`.

**Đã diễn tập trên DB tạm `edu_hr_test_clean` (13/12/2026, đã quay lui, không phải `odoo_education`):** trước nhập 1 đơn vị ("Quản trị", không mã); Xem trước 90 Tạo mới, 0 Cập nhật, 0 Lỗi, 0 Xung đột, 0 dòng có thông báo; Lưu 90/90, 0 thất bại; tổng 91; lưu trữ "Quản trị" còn 90 hoạt động và 1 đã lưu trữ; bỏ lưu trữ lại được. Đây là diễn tập bằng mã (gọi cùng hàm của wizard), **chưa phải thao tác chuột thật**.

---

## B. Nhập file hồ sơ nhân sự (khoảng 50+ người)

### B1. Chuẩn bị file (quan trọng nhất, làm trước khi mở Odoo)
1. Lấy file mẫu: **Nhân sự trường → Nhập dữ liệu → 2. Nhập nhân sự**, bấm **Tải file mẫu**. Dùng đúng tiêu đề cột của mẫu (tiêu đề không phân biệt hoa/thường và dấu).
2. Dữ liệu đặt ở **sheet đầu tiên**. Dòng tiêu đề là dòng đầu tiên có ít nhất 2 tiêu đề nhận ra; dòng trống bị bỏ qua.
3. Tối đa **1.000 dòng mỗi file**; 50+ người nhập một lần là được.
4. Ba cột **bắt buộc có trong file**: **Mã nhân sự**, **Họ và tên**, **Email**. Mỗi dòng mới cần có: họ tên, email, một đơn vị, và ít nhất một loại (Giảng viên hoặc Chuyên viên bằng 1).
5. **Định dạng cột là Văn bản (Text) TRƯỚC khi gõ dữ liệu** cho: Mã nhân sự (giữ số 0 đầu như `0760`), CCCD, Số tài khoản, Điện thoại. Ô lưu dạng số sẽ mất số 0 đầu: Mã nhân sự dạng số bị báo **Lỗi**, CCCD/Số tài khoản dạng số chỉ cảnh báo nhưng dữ liệu đã sai.
6. Ngày sinh gõ `dd/mm/yyyy` (hoặc ô kiểu ngày). Giới tính `Nam`/`Nữ`. Giảng viên/Chuyên viên: `1` hoặc `0`. Trạng thái: Đang công tác / Tạm nghỉ / Đã nghỉ việc / Đã nghỉ hưu.
7. **Đơn vị:** dùng **Mã đơn vị** đã có ở bước A (cột Mã đơn vị, hoặc Khoa/Bộ môn; lưu đơn vị cụ thể nhất, Bộ môn nếu có). Mã không có trong Danh mục đơn vị thì báo lỗi.
8. Cột **Chức vụ** của sheet Nhân sự: **không dùng để gán chức vụ.** Hệ thống bỏ qua giá trị ở cột này (bước Xem trước chỉ cảnh báo, không lưu, không tạo thêm danh mục). Cách đúng (từ `19.0.2.21.0`): ghi chức vụ quản lý vào sheet **"Vai và kiêm nhiệm"** của cùng tệp (xem **B1b** bên dưới), hoặc nhập hồ sơ trước rồi tick **Vai trò nhân sự** trong **Nhân sự trường → Ma trận phân quyền** (nhập số quyết định và ngày hiệu lực). Danh sách 24 chức vụ (23 chức vụ Phụ lục I + "Chuyên viên" chỉ dùng cho kiêm nhiệm) xem ở **Nhân sự trường → Danh mục → Chức vụ**.
9. Cột **Mã số thuế** không được nhập (bị bỏ qua, có cảnh báo). Ô trống khi cập nhật = giữ dữ liệu cũ; muốn xóa một giá trị ghi `[XOA]`.

### B1b. Sheet "Vai và kiêm nhiệm" (từ `19.0.2.21.0`, tùy chọn)
Muốn cấp luôn Hiệu trưởng, Trưởng/Phó đơn vị, Trưởng/Phó bộ môn, Thư ký khoa, hoặc kiêm nhiệm chuyên viên cho người trong tệp, điền **sheet thứ hai "Vai và kiêm nhiệm"** của file mẫu (không điền thì bỏ qua, nhập hồ sơ như thường). Quy tắc đầy đủ ở `04_nhap_excel.md`; những điều cần nhớ khi điền:
1. Mỗi dòng một việc; cột **Loại dòng** là `Vai` hoặc `Kiêm nhiệm`. **Số quyết định** và **Ngày hiệu lực** (dd/mm/yyyy) bắt buộc ở mọi dòng.
2. Dòng **Vai**: chọn một trong 7 nhãn (Hiệu trưởng, Phó Hiệu trưởng, Trưởng đơn vị, Phó đơn vị, Trưởng bộ môn, Phó bộ môn, Thư ký khoa). **Mã đơn vị là đơn vị giữ chức**; riêng Hiệu trưởng/Phó Hiệu trưởng để **trống** Mã đơn vị.
3. Dòng **Kiêm nhiệm**: chỉ cho giảng viên kiêm chuyên viên; điền Mã đơn vị kiêm nhiệm và Chức vụ kiêm nhiệm = `Chuyên viên`. Chức vụ quản lý không nhập ở dòng này.
4. Excel **không thay người đang giữ chức** (Hiệu trưởng, Trưởng đơn vị, Trưởng bộ môn): đơn vị đã có người giữ thì dòng báo **lỗi**; muốn thay người thì dùng Ma trận phân quyền.
5. Chỉ **một** dòng lỗi (ở sheet nào) là **cả tệp không lưu**: sửa file rồi nạp lại.
6. Cảnh báo "hơn 2 Phó cùng đơn vị" (hoặc hơn 2 Phó Hiệu trưởng) **không chặn**; đọc rồi quyết định.
7. Lần đầu nên thử bằng tệp minh họa 29 người `du_lieu_minh_hoa_29.xlsx` (ở `documentation\edu_hr\mau\`), trên **DB thử**, không phải `odoo_education`: mong đợi **29 hồ sơ Tạo mới, 20 vai Tạo mới, 0 kiêm nhiệm, 1 cảnh báo (3 Phó Hiệu trưởng), 0 lỗi**.

### B2. Nhập
1. **Nhân sự trường → Nhập dữ liệu → 2. Nhập nhân sự**. Hoặc từ **Nhân sự trường → Tất cả nhân sự**, bấm nút **Nhập Excel** ở thanh đầu danh sách.
2. Chọn file ở ô **File Excel (.xlsx)**, bấm **Xem trước**.
3. Đọc các ô đếm và **từng dòng** trong bảng. Lần nhập đầu trên DB trống, mong đợi: **Tạo mới = số người trong file**, Cập nhật 0, Không đổi 0, Lỗi 0, Xung đột 0.
4. Kiểm cột **Thông báo** của các dòng có cảnh báo (xem bảng B4), sửa file nếu cần, bấm **Chọn file khác** và nạp lại.
5. Khi sạch lỗi, bấm **Xác nhận lưu các dòng hợp lệ**. Chỉ dòng Tạo mới/Cập nhật hợp lệ được lưu; dòng lỗi, xung đột bị bỏ qua.
6. Màn hình "Đã nhập": **Đã lưu** phải bằng số dòng hợp lệ; **Lưu thất bại** phải 0.
7. Kiểm ở **Nhân sự trường → Tất cả nhân sự**: số dòng, mã nhân sự đúng số 0 đầu, đơn vị đúng. Thêm "Quản trị" (admin) thì tổng = số người trong file + 1.

**Nhập lại cùng file là an toàn:** khớp theo mã nhân sự nên không tạo trùng (kết quả Không đổi). Excel **không** tạo tài khoản đăng nhập và không đặt mật khẩu.

### B3. Lỗi thường gặp (Dự kiến = Lỗi/Xung đột) và cách xử lý
| Thông báo trong cột Thông báo | Nguyên nhân | Cách xử lý |
|---|---|---|
| Mã nhân sự "…" là ô số, có thể đã mất số 0 đầu | Cột Mã nhân sự lưu dạng số | Định dạng cột là Văn bản, gõ lại mã |
| Mã nhân sự / Email "…" trùng trong file | Hai dòng cùng mã hoặc cùng email | Sửa một dòng |
| Email "…" không hợp lệ / Thiếu email / Thiếu họ và tên | Thiếu hoặc sai ô bắt buộc | Điền lại |
| Không tìm thấy đơn vị "…". Hãy nhập danh mục đơn vị trước | Mã đơn vị trong file không có ở bước A | Dùng đúng mã trong Danh mục đơn vị |
| Mã đơn vị "…" không khớp / Khoa "…" không khớp cây đơn vị | Khoa/Bộ môn/Mã đơn vị mâu thuẫn nhau | Chỉ giữ cột đơn vị cụ thể nhất |
| Phải chọn ít nhất một loại: Giảng viên hoặc Chuyên viên | Cả hai cột đều 0 hoặc trống | Đặt một cột bằng 1 |
| Ngày "…" không hợp lệ (dùng dd/mm/yyyy) / Giới tính không hợp lệ | Sai định dạng | Sửa theo mẫu |
| CCCD "…" trùng trong file / đã thuộc hồ sơ nhân sự khác | Trùng CCCD | Kiểm lại người đúng, sửa dữ liệu |
| Trạng thái "Đã nghỉ việc/Đã nghỉ hưu" bắt buộc có Ngày hiệu lực và Lý do | Thiếu hai cột trạng thái | Điền Ngày hiệu lực trạng thái (không ở tương lai) và Lý do |
| Mã VTVL "…" không có trong danh mục / đã ngừng sử dụng / là VTVL quản lý | Mã sai, hoặc nhập mã QL (chức vụ quản lý cấp ở menu "Ma trận phân quyền") | Dùng đúng mã CM../HT.. ở sheet "Danh mục VTVL" của file mẫu |
| Bậc … không thuộc các bậc hợp lệ của VTVL … (…) / Bậc "…" không hợp lệ / Có Bậc nhưng hồ sơ chưa có VTVL | Bậc ngoài các bậc của VTVL, không phải số, hoặc thiếu Mã VTVL cùng dòng | Nhập số bậc đúng như thông báo liệt kê; nhập kèm Mã VTVL |
| Xung đột: mã … nhưng email … thuộc hồ sơ khác | Mã và email trỏ hai người khác nhau (hệ thống không tự gộp) | Xác định đúng người rồi sửa file; có thể trùng email của tài khoản quản trị |

### B4. Cảnh báo "Sẽ tạo mới …" (không chặn lưu, nhưng phải quyết định trước khi xác nhận)
Cảnh báo này nghĩa là **giá trị trong file chưa có trong danh mục** nên bước Lưu sẽ **tự tạo thêm một dòng danh mục**. Đó là cách hệ thống nhập `Dân tộc`, `Tôn giáo`, `Học vị`, `Học hàm`, `Loại giảng viên`, `Chức danh` (cột `Chức vụ` không thuộc nhóm này: nó bị bỏ qua, xem bước 8). Trạng thái danh mục trên DB mới: dân tộc `Kinh`; tôn giáo `Không`; học vị `Cử nhân`, `Thạc sĩ`, `Tiến sĩ`; học hàm **trống**; loại giảng viên `Cơ hữu`; chức vụ **24**; chức danh **trống**.

Cách quyết định (mỗi giá trị lạ):
- **Giá trị thật sự mới, đúng chính tả** (ví dụ học hàm "Phó giáo sư", "Giáo sư"; chức danh "Giảng viên chính"; một dân tộc khác `Kinh`): cho phép, chấp nhận tạo mới.
- **Sai chính tả hoặc khác cách viết** của giá trị đã có (ví dụ "Tiến sỹ" thay vì "Tiến sĩ", "Phó trưởng khoa" thiếu dấu, "Co huu"): **đừng lưu**. Sửa file cho khớp rồi nạp lại. So khớp không phân biệt hoa/thường nhưng **có phân biệt dấu**; nếu lưu rồi sẽ có danh mục trùng nghĩa (xóa/gộp sau rất phiền).
- **Cột Chức vụ (sheet Nhân sự):** không lưu và không tạo danh mục (chỉ cảnh báo). Muốn gán chức vụ quản lý, dùng sheet **Vai và kiêm nhiệm** (B1b) hoặc tick **Vai trò nhân sự** ở **Ma trận phân quyền** sau khi nhập hồ sơ; chức vụ mới ngoài 24 tên thì thống nhất tên với người phụ trách trước khi thêm vào danh mục Chức vụ.
- **Tên ngân hàng** lạ **không có cảnh báo**: wizard lặng lẽ tạo ngân hàng mới. Đọc kỹ cột Tên ngân hàng trong file trước (cùng một ngân hàng viết nhiều kiểu sẽ ra nhiều bản ghi).

Các cảnh báo khác, an toàn:
- "Thiếu mã nhân sự: hệ thống sẽ tự sinh khi lưu": mã tự sinh = số lớn nhất hiện có + 1, tối thiểu 4 chữ số; nên có mã sẵn trong file nếu muốn kiểm soát.
- "Cột Mã số thuế không được nhập vào hệ thống": bỏ qua, đúng thiết kế.
- "Tạm nghỉ chưa có ngày hiệu lực": khuyến nghị bổ sung, không chặn.
- "CCCD là ô số / Số tài khoản là ô số, có thể mất số 0 đầu": **đừng bỏ qua**, kiểm lại ô gốc.

**Đã diễn tập bằng mã trên DB tạm (13/12/2026, dữ liệu giả `@example.test`, đã quay lui):** 4 dòng nhập → Xem trước 4 Tạo mới, 0 Lỗi. Dòng có học hàm "Phó giáo sư" báo `Sẽ tạo mới danh mục học hàm "Phó giáo sư".`; dòng có "Tiến sỹ" và chức vụ "Truong khoa" (thiếu dấu) báo hai cảnh báo; sau Lưu, số chức vụ từ 23 lên **24** (chức vụ lạ có nhóm quyền "khac") và học vị có thêm bản trùng nghĩa "Tiến sỹ". Đây là hậu quả cụ thể của việc bỏ qua cảnh báo, nên sửa file trước khi bấm Xác nhận.

### B5. Lưu ý riêng
- **Hai cột tùy chọn "Mã VTVL" và "Bậc"** (A3, mã `19.0.2.18.0`): ô trống khi cập nhật = giữ dữ liệu cũ; nhập `[XOA]` để xóa (xóa Mã VTVL thì Bậc cũng bị xóa). Bỏ trống Bậc mà có Mã VTVL: VTVL chỉ có một bậc thì lấy bậc đó, **CM76 (Giảng viên đại học)** tự gán theo cột Chức danh/Học hàm (Giảng viên 3, Giảng viên chính 4, Giảng viên cao cấp/Giáo sư/Phó Giáo sư 5); VTVL nhiều bậc khác để trống và bước xem trước cảnh báo "hệ thống không tự đoán". Bước xem trước hiện cũ → mới của VTVL và Bậc. File mẫu có thêm sheet "Hướng dẫn" và "Danh mục VTVL" (mã, nhóm, các bậc hợp lệ); nhập chỉ đọc sheet đầu.
- Người ghi **Đã nghỉ hưu/Đã nghỉ việc** trong file bị **lưu trữ** (ẩn khỏi danh sách mặc định, vẫn tra cứu bằng bộ lọc "Đã nghỉ hưu"). Chỉ Admin kiêm Phụ trách đặt được hai trạng thái này bằng Excel.
- Cột Chức vụ của sheet Nhân sự bị bỏ qua (không gán chức vụ). Vai quản lý ở sheet **Vai và kiêm nhiệm** (hoặc tick ở Ma trận phân quyền) tạo **Vai trò nhân sự**, từ đó sinh quyền theo phạm vi khi người đó có tài khoản; sheet Nhân sự đơn thuần **không đổi quyền theo phạm vi**.
- Lần đầu nên **thử với 3–5 dòng** (cắt từ file thật) để xem cách hệ thống đọc từng cột, rồi nạp phần còn lại (nhập lại không tạo trùng).

---

## C. Cấp tài khoản đăng nhập từ hồ sơ nhân sự

### C0. Trả lời nhanh
- **Có cấp hàng loạt được.** Wizard **Nhân sự trường → Nhập dữ liệu → 3. Cấp tài khoản** cho chọn nhiều hồ sơ cùng lúc (trường "Nhân sự cần cấp tài khoản" nhận nhiều người). Nút "Cấp hoặc liên kết tài khoản" ở **từng form hồ sơ** chỉ cấp cho 1 người (ngắn gọn khi cấp lẻ).
- Mỗi người: **đăng nhập = email công việc** (chữ thường), mật khẩu ngẫu nhiên (không ai biết), nhóm quyền theo loại nhân sự (Giảng viên → nhóm Giảng viên, Chuyên viên → nhóm Chuyên viên, kèm người dùng nội bộ). Không cấp quyền Phụ trách/quản trị.
- **Điều kiện để cấp:** hồ sơ đang sử dụng, có mã nhân sự, có email công việc, trạng thái **Đang công tác**; chưa có tài khoản. Người Tạm nghỉ, Đã nghỉ việc/hưu bị loại.

### C1. Làm hàng loạt (khoảng 50 người)
1. **Nhân sự trường → Nhập dữ liệu → 3. Cấp tài khoản**.
2. Ô **Nhân sự cần cấp tài khoản**: bấm vào ô, gõ vài chữ rồi chọn **Tìm kiếm thêm…** (Search More) ở cuối danh sách gợi ý. Trong hộp thoại: lọc theo đơn vị/tên (nếu cần), bấm ô vuông trên tiêu đề cột để chọn cả trang, rồi nút **Chọn**. (Chưa xác minh bằng giao diện thật: nhãn "Tìm kiếm thêm…" và ô chọn tất cả của Odoo.) Danh sách chỉ liệt kê hồ sơ chưa có tài khoản và có mã nhân sự.
3. Bấm **Chuẩn bị danh sách**. Bảng bên dưới liệt kê từng người với: Họ tên, Email, Loại, **Trạng thái hiện tại**, **Hành động**.
4. Mỗi dòng có **Hành động**: mặc định **Tạo tài khoản mới**; người không đủ điều kiện được đặt sẵn **Bỏ qua**. Đổi tại dòng nếu cần: **Bỏ qua** cho người chưa cần đăng nhập; **Liên kết tài khoản có sẵn** chỉ dùng khi đã có tài khoản Odoo cùng email (chọn tài khoản ở cột "Liên kết với tài khoản").
5. Kiểm lại bảng (đúng người, đúng email), rồi bấm **Cấp tài khoản** và đồng ý hộp thoại.
6. Màn hình "Hoàn tất" liệt kê **Tạo mới (n) / Liên kết / Bỏ qua / Lỗi** kèm tên đăng nhập và ghi chú "đã xếp thư mời" hoặc "chưa xếp được thư mời". Mỗi dòng cột "Kết quả" cũng ghi rõ.
7. Mỗi người xử lý **độc lập**: một dòng lỗi (ví dụ "Email công việc đã được dùng cho một tài khoản Odoo") không làm hỏng các dòng khác.

**Quay lui:** chưa có nút hoàn tác. Tài khoản tạo nhầm: **Cài đặt → Người dùng** → mở tài khoản → ⚙ → **Lưu trữ** (không xóa); hồ sơ vẫn giữ liên kết, nên báo tôi trước khi xử lý để gỡ liên kết đúng cách.

**Đã diễn tập bằng mã trên DB tạm (13/12/2026, dữ liệu giả, đã quay lui):** chọn 4 hồ sơ cùng lúc → "Chuẩn bị danh sách": 3 dòng **Tạo tài khoản mới**, 1 dòng (Tạm nghỉ) tự đặt **Bỏ qua** với trạng thái "Không được cấp (Tạm nghỉ)" → "Cấp tài khoản": 3 tạo (đăng nhập = email, "đã xếp thư mời"), 1 bỏ qua. Giảng viên chỉ thuộc nhóm Giảng viên, Chuyên viên chỉ thuộc nhóm Chuyên viên, không ai là Phụ trách nhân sự. Thư mời: **3 thư trạng thái `outgoing` (chờ gửi)**, 0 máy chủ thư, nên chưa thư nào rời máy.

### C2. Điều quan trọng cần biết TRƯỚC khi cấp hàng loạt
- **Hiện chưa ai đăng nhập được bằng tài khoản mới.** Thư mời đặt mật khẩu chỉ được **xếp hàng đợi**; DB mới có **0 máy chủ gửi thư** và SMTP chưa xác minh. Đăng nhập Google chưa cấu hình (giá trị `google_client_id`… đang chờ giá trị thật, mục C5 doc 16). Cho đến khi một trong hai có, tài khoản mới tồn tại nhưng **chưa dùng được**.
- **Rủi ro gửi thư thật:** nếu sau này cấu hình SMTP, các thư mời còn nằm trong hàng đợi có thể **gửi thật** tới `@hcmute.edu.vn`. Trước khi bật SMTP, vào **Cài đặt → Kỹ thuật → Email → Email** (cần bật chế độ nhà phát triển), kiểm các thư đang chờ và **xóa** những thư mời cũ (hoặc để Odoo gửi có chủ đích khi đã sẵn sàng). Hiện đã có 1 thư chờ (thư báo đặt mật khẩu quản trị).
- Vì vậy cách an toàn nhất là **hoãn cấp hàng loạt** đến khi đã chọn cách đăng nhập (Google hoặc SMTP) và đã có người dùng thử.

### C3. Cách an toàn nếu muốn cấp sớm
1. **Cấp thí điểm 1–3 người** (chính bạn và vài người cần dùng thử): dùng wizard ở C1 chỉ với vài người; kiểm "Hoàn tất" và danh sách người dùng (**Cài đặt → Người dùng**: đúng nhóm, đúng email). Cấp tiếp khi mọi thứ ổn.
2. **Chỉ cấp cho người cần đăng nhập** (Trưởng/Phó đơn vị, thư ký, chuyên viên nhập liệu, giảng viên thử): đặt các dòng còn lại là **Bỏ qua**. Người không có tài khoản vẫn có hồ sơ đầy đủ và Phụ trách xem/sửa được.
3. **Không cấp** cho người Tạm nghỉ/Đã nghỉ việc/Đã nghỉ hưu (hệ thống tự chặn).
4. Quyền theo phạm vi (Trưởng khoa, Ban Giám hiệu, Thư ký) cấp **riêng** bằng **Vai trò nhân sự**: tick ở **Ma trận phân quyền**, ghi ở sheet **Vai và kiêm nhiệm** của tệp nhập (B1b), hoặc tự động theo điều chuyển "Lên chức vụ" (menu "Quyền truy cập hồ sơ" chỉ để xem, kiểm tra, xử lý ngoại lệ); **cấp tài khoản không cấp các quyền này**.
5. Gán nhóm **Phụ trách nhân sự** chỉ cho Admin (CLAUDE.md §5); đừng gán cho tài khoản thường.

### C4. Dấu hiệu cấp đúng
- Số người dùng hoạt động tăng đúng bằng số "Tạo mới" ở màn hình Hoàn tất.
- Mỗi người: đăng nhập = email công việc; thuộc nhóm Giảng viên và/hoặc Chuyên viên theo hồ sơ; **không** thuộc Phụ trách nhân sự, **không** có quyền quản trị hệ thống.
- Hồ sơ nhân sự hiện email/tài khoản được liên kết (nút "Cấp hoặc liên kết tài khoản" biến mất ở form đó).
