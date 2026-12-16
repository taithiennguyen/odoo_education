# Yêu cầu v2: VTVL, bậc nghề nghiệp, tỷ lệ bậc và dashboard ma trận phân quyền (edu_hr)

Người yêu cầu: Nguyễn Tài Thiện, đồ án HCMUTE HR trên Odoo 19 Community. Ngày: 15/12/2026.

## 0. Vai trò và cách làm việc

Hãy đóng vai Senior Odoo ERP Architect, Full-stack Developer và Business Analyst có hơn 20 năm kinh nghiệm, chuyên hệ thống quản lý nhân sự đại học. Hãy phản biện và đề xuất giải pháp tốt hơn nếu yêu cầu của tôi chưa phù hợp kiến trúc hiện tại. Tôi muốn một kiến trúc sư hiểu nghiệp vụ, không phải người làm theo máy móc.

**Đây là phiên bản bổ sung cho kế hoạch đã có, không phải khởi động lại.** Bạn đã khảo sát mã và lập kế hoạch ở `documentation/edu_hr/21_ke_hoach_vtvl_bac_ma_tran_quyen.md` (doc 21). Hãy:

1. Đọc doc 21, `STATUS.md`, `CLAUDE.md` và đối chiếu lại với mã chỉ ở những chỗ cần kiểm.
2. **Cập nhật doc 21** theo yêu cầu bổ sung dưới đây. Không tạo file kế hoạch thứ hai.
3. Dừng lại và chờ tôi phê duyệt. **Chưa sửa mã, dữ liệu hay database ở lượt này.**

## 1. Tài liệu căn cứ

- `1. PL1 - danh muc VTVL - bac nghe nghiep.pdf` (Phụ lục I)
- `1. PL2 Ty le bac nghe nghiep VTVL 2026-2031_v9_NTB.pdf` (Phụ lục II, dự thảo v9)
- `Link cac Ban mo ta cong viec VTVL.pdf`
- `Danhmucdonvi.xlsx` (90 đơn vị)
- Hai bản vẽ mẫu dashboard (mô tả ở mục 5 nếu bạn không xem được hình).

Các tài liệu này là căn cứ nghiệp vụ. Không tự suy diễn hay đổi quy định. Thiếu căn cứ thì hỏi tôi.

## 2. Quyết định tôi đã nhận từ doc 21 (mục 8)

Các câu sau dùng mặc định đã đề xuất trong doc 21: **1, 2, 3, 6, 8, 9, 10, 11, 13, 17, 18, 19, 20, 22**.

Hai điều chỉnh so với doc 21:
- **Câu 2 (bậc giảng viên):** Giảng viên = bậc 3, Giảng viên chính = bậc 4, Giảng viên cao cấp (gồm Giáo sư, Phó Giáo sư) = bậc 5 chỉ là **gợi ý và cảnh báo khi lệch**. Hệ thống **không tự gán bậc**.
- **Câu 4 (mẫu số):** báo cáo được hiện số người đang có như "thực tế". **Không dùng số này thay cho biên chế được duyệt.** Chỉ tiêu được duyệt và chỉ tiêu còn lại chỉ tính khi đã có biên chế được phê duyệt.

**Chưa chốt: câu 4, 5, 7, 12, 14, 15, 16, 21, 23.** Với các câu này, bạn hiển thị mặc định tạm trong kế hoạch, nhưng **không triển khai logic liên quan** cho đến khi tôi xác nhận. Hãy liệt kê chúng trong danh sách câu hỏi cuối cùng.

## 3. Mục tiêu

1. Tích hợp mã VTVL, bậc nghề nghiệp và cơ cấu tỷ lệ bậc vào hệ thống nhân sự hiện tại.
2. Xây dựng dashboard ma trận vai trò và phân quyền nhân sự theo cơ cấu tổ chức.

## 4. Yêu cầu chức năng

### 4.1 Danh mục VTVL
- 56 mã theo Phụ lục I: 22 quản lý (QL), 8 chuyên môn nghiệp vụ (CM), 26 hỗ trợ (HT).
- Mỗi VTVL gồm: mã, tên, nhóm, chức danh tại trường, các bậc được phép dùng, đường dẫn bản mô tả khung, quy tắc đặc biệt. Cột "Tên VTVL" của QL31 đến QL39 trong Phụ lục I là một câu chung, còn "Chức danh tại Trường" mới là tên riêng, nên cần hai trường.
- Không dựng phân hệ quản lý VTVL độc lập, cồng kềnh. Ưu tiên mở rộng model chức vụ, chức danh hiện có. 22 mã QL nối vào 22 chức vụ hiện có. Không tạo bảng chức vụ thứ hai.

### 4.2 Trang cá nhân
Giữ nguyên giao diện, bố cục và chức năng hiện tại. Thêm nhóm thông tin "Vị trí việc làm và bậc nghề nghiệp" gồm: mã VTVL, tên, nhóm, chức danh nghề nghiệp, bậc hiện tại, link bản mô tả, chức vụ quản lý đang giữ, mã VTVL quản lý tương ứng, số quyết định và ngày hiệu lực của chức vụ.

Ví dụ minh họa (người giả): Giảng viên chính kiêm Trưởng khoa Kinh tế: VTVL chuyên môn CM76, bậc 4; VTVL quản lý QL31, đơn vị Khoa Kinh tế.

Nhân sự chỉ xem, không sửa được mã VTVL, bậc, chức vụ của mình.

### 4.3 Trang quản lý nhân sự của Admin
Không xây lại. Mở rộng danh sách hiện tại: thêm cột mã VTVL, tên VTVL, bậc, chức vụ quản lý, mã VTVL quản lý. Thêm tìm, lọc, sắp xếp theo mã VTVL, nhóm VTVL, bậc, đơn vị, chức vụ quản lý.

Form thêm hoặc sửa: chọn VTVL thì danh sách bậc hợp lệ tự hiện theo VTVL đó (ví dụ CM76 có bậc 3, 4, 5; HT46 có 2, 3, 4; HT61 có 1, 2, 3; HT58 chỉ bậc 3). Không cho nhập bậc không hợp lệ.

Với VTVL nhiều bậc, không tự xác định bậc nếu chưa có căn cứ. Lưu **lịch sử** thay đổi VTVL và bậc, không ghi đè mất dữ liệu cũ.

### 4.4 Quy tắc VTVL và bậc
- VTVL quản lý (QL) không có bậc riêng. Người giữ chức vụ quản lý dùng bậc của VTVL chuyên môn hoặc hỗ trợ gắn kèm. Một người có thể giữ đồng thời VTVL chuyên môn hoặc hỗ trợ và các chức vụ quản lý hợp lệ.
- Kết thúc chức vụ quản lý không làm mất VTVL chuyên môn hoặc bậc. Bổ nhiệm chức vụ quản lý không tự nâng bậc.
- Bậc phải thuộc danh sách bậc của mã VTVL.
- HT55 Kế toán trưởng (Phụ trách kế toán): giữ bậc của VTVL chuyên môn hoặc hỗ trợ đang giữ.
- Phân biệt rõ bậc nghề nghiệp với bậc lương, học hàm, học vị, chức vụ quản lý.

### 4.5 Tỷ lệ bậc (Phụ lục II)
- Tích hợp đủ dữ liệu 25 VTVL, 2026 đến 2031. 2026 là **thực trạng**, không phải tỷ lệ phê duyệt. 2027 đến 2031 là lộ trình. Phụ lục còn là **dự thảo**: lưu kèm nhãn phiên bản, nạp lại được bản mới mà không mất lịch sử.
- Không hard-code tỷ lệ vào hàm nghiệp vụ. Dữ liệu cập nhật được theo năm.
- Giới hạn theo tổ hợp bậc: (3,4,5) bậc 5 tối đa 30%, bậc 4 tối đa 40%, bậc 3 còn lại và không dưới 30%; (3,4) bậc 4 tối đa 40%, bậc 3 không dưới 60%; (2,3,4) bậc 4 tối đa 40%, bậc 2 và 3 là phần còn lại; (2,3) bậc 3 tối đa 50%, bậc 2 không dưới 50%; (1,2,3) bậc 3 tối đa 50%, bậc 1 và 2 là phần còn lại.
- Không áp dụng cơ cấu tỷ lệ cho VTVL chỉ một bậc hoặc không xác định bậc.
- Người giữ chức vụ quản lý tính theo VTVL chuyên môn hoặc hỗ trợ gắn kèm, mỗi người chỉ tính một lần. Chỉ tiêu thiếu ở bậc này không tự chuyển sang bậc khác.
- Kiểm tra chỉ tiêu khi tuyển dụng, tiếp nhận, bố trí, đổi bậc. Mặc định cảnh báo, không chặn (câu 5, chờ tôi xác nhận).
- Phân biệt rõ sáu khái niệm: tổng biên chế được phân bổ, số lượng thực tế, tỷ lệ kế hoạch, tỷ lệ thực tế, chỉ tiêu được duyệt, chỉ tiêu còn lại.
- Chưa có biên chế được duyệt thì đề xuất cách bổ sung. Phụ lục II nhắc "Mục III" (thuyết minh số lượng) nhưng file chỉ có 5 trang, chưa có Mục III.
- Nếu chưa có quy định làm tròn chỉ tiêu hoặc điều kiện xét nâng bậc cá nhân, **hỏi tôi trước khi triển khai logic chính thức**.

### 4.6 Dashboard thống kê VTVL (ưu tiên 2, xem mục 6)
Mở rộng dashboard quản lý nhân sự hiện có, không dựng phân hệ riêng. Nội dung: số nhân sự đã xác định VTVL và chưa xác định VTVL hoặc bậc; phân bố theo nhóm QL, CM, HT (phân biệt số người và số lượt vị trí); theo từng mã; theo bậc; so thực tế với tỷ lệ theo năm; chỉ tiêu còn lại khi có dữ liệu được duyệt. Lọc theo năm, đơn vị, VTVL.

## 5. Dashboard ma trận vai trò và phân quyền (chức năng trọng tâm)

### 5.1 Bố cục (mô tả bản vẽ mẫu)
- Mỗi hàng là một nhân sự: họ tên, mã nhân sự, đơn vị, bộ môn, mã VTVL và bậc nếu vừa bố cục.
- Cột vai trò nhóm chuyên môn: Giảng viên, Chuyên viên. Nhóm quản lý: Hiệu trưởng, Phó Hiệu trưởng, Trưởng đơn vị, Phó đơn vị, Trưởng bộ môn, Phó bộ môn, Thư ký khoa. Có thể điều chỉnh theo mã và nghiệp vụ. **Không tự tạo mã VTVL cho vai không có trong 56 mã** (Thư ký khoa không có mã).
- Ô vai quản lý hiện chức danh theo đơn vị (người ở khoa tick "Trưởng đơn vị" thì hiện "Trưởng khoa · QL31"). Một người nhiều vai thì nhiều ô tick.
- Thanh công cụ: tìm theo tên hoặc mã, lọc đơn vị, lọc vai trò (kể cả "chưa có vai quản lý"), nhóm theo đơn vị, lọc trạng thái hiệu lực. Dòng vừa sửa tô vàng đến khi lưu. Nút xem 22 chức danh quản lý.
- Người dùng cuối của hệ thống: Hiệu trưởng, Phó Hiệu trưởng, Trưởng khoa, Trưởng phòng, Giảng viên, Nhân viên. Ghi chú của thầy hướng dẫn nhắc thêm Dashboard, Sysadmin (thiết lập hệ thống, quản trị user) và AAA (xác thực, phân quyền, nhật ký); xử lý theo câu 20.

### 5.2 Cấp vai trò
Tick checkbox vai quản lý thì mở form xác nhận gồm: nhân sự, vai trò, đơn vị áp dụng, mã VTVL tương ứng, **số quyết định (bắt buộc)**, ngày hiệu lực, ngày kết thúc (nếu có), nút xác nhận và hủy. Chỉ ghi dữ liệu sau khi xác nhận. Cờ Giảng viên, Chuyên viên không cần số quyết định, chỉ ghi nhật ký.

### 5.3 Ánh xạ mã VTVL tự động theo vai và loại đơn vị
Hiệu trưởng QL10; Phó Hiệu trưởng QL20; Khoa QL31 và QL41; Viện QL32 và QL42; Phòng QL33 và QL43; Ban QL34 và QL44; Trạm Y tế QL35 và QL45; Trung tâm QL36 và QL46; Phân hiệu QL37 và QL47; Tạp chí QL39 và QL49; Bộ môn QL50 và QL60.

**Ngoại lệ:** Văn phòng Đảng ủy có loại Phòng nhưng chức danh là QL38 (Chánh văn phòng) và QL48 (Phó Chánh văn phòng). Ngoại lệ phải ghi ở mức đơn vị, không chỉ theo loại.

### 5.4 Xung đột chức vụ
Cấp vai quản lý thì kiểm tra người đang giữ chức vụ đó tại đơn vị và thời điểm hiệu lực. Nếu đã có: hiện cảnh báo và thông tin người đang giữ, yêu cầu xác nhận thay thế, kết thúc hiệu lực chức vụ cũ tại thời điểm chức vụ mới bắt đầu, tạo bản ghi mới, giữ nguyên lịch sử người cũ, xử lý trong **cùng một transaction**. Không áp quy tắc một người cho mọi chức vụ: Trưởng đơn vị một người, cấp phó nhiều người, theo câu 11 và quy định của trường. Tên người trong ví dụ là dữ liệu giả để minh họa.

### 5.5 Kết thúc vai trò
Bỏ tick thì hiện form xác nhận, yêu cầu số quyết định (với vai quản lý), ngày kết thúc. Không xóa lịch sử. Không ảnh hưởng VTVL chuyên môn hoặc bậc.

### 5.6 Tìm kiếm, lọc, lịch sử
Tìm theo tên hoặc mã, lọc đơn vị, vai trò, trạng thái hiệu lực, nhóm theo đơn vị, xem lịch sử vai trò và chi tiết quyết định. Phân trang và lọc phía máy chủ.

## 6. Mức ưu tiên (đề xuất, cần Claude Code xác nhận lại theo mã thực tế)

- **Ưu tiên 1:** A1 (danh mục), A2 (hồ sơ có VTVL và bậc, trang cá nhân, form Admin), A3 (Excel), B1 (bảng vai trò và tự sinh quyền), B2 (dashboard ma trận).
- **Ưu tiên 2:** A4 (bảng tỷ lệ và báo cáo kiểm tra, vì chưa có biên chế), dashboard thống kê VTVL (mục 4.6), B3 (bảng quyền theo vai và test), lịch sử vai trò, đồng bộ sơ đồ tổ chức.
- A5 (khối Xếp bậc có số quyết định) chỉ làm nếu tôi trả lời câu 7 là có.

## 7. Tích hợp và bảo mật

- Không tạo nhiều nguồn dữ liệu độc lập cho cùng một thông tin chức vụ. Một nguồn chính, các màn hình khác tái sử dụng. Đồng bộ giữa hồ sơ cá nhân, trang Admin, dashboard, ma trận, sơ đồ tổ chức.
- Trong kế hoạch cũ, bạn đề xuất bảng vai trò mới thay vì dùng `edu.hr.appointment` làm nguồn quyền, vì Trưởng hoặc Phó đơn vị có thể sửa quá trình của người trong phạm vi và tự nâng quyền. **Giữ nguyên nguyên tắc này: không cấp quyền trực tiếp từ bảng Bổ nhiệm.** Nhưng hãy nêu rõ bảng nào trong `edu.hr.appointment`, `edu.hr.concurrent.post`, `edu.hr.scope.grant`, `position_id` trở thành dữ liệu dẫn xuất hoặc được chuyển sang bảng mới, để chức vụ không có hai nguồn mâu thuẫn.
- **Tick vai trò tự sinh quyền truy cập ngay sau khi lưu là tính năng cần làm.** "Không tự ý thay đổi quyền" nghĩa là không đổi quyền ngoài luồng này. Nếu chưa có chính sách ánh xạ quyền rõ ràng cho một vai, hỏi tôi trước khi triển khai việc cấp hoặc thu hồi tự động cho vai đó (câu 14).
- Phân biệt rõ VTVL, chức vụ và vai trò nghiệp vụ, quyền truy cập hệ thống. Không mặc định chức vụ quản lý có quyền quản trị.
- Kiểm tra quyền ở backend (ACL, record rules, nhóm, cơ chế tùy chỉnh), không chỉ ẩn hiện ở giao diện.
- Ghi nhật ký mọi thay đổi VTVL, bậc, bổ nhiệm, phân quyền.
- Không đổi nghiệp vụ NCKH và KPI, trừ điều chỉnh tích hợp thật sự cần và được tôi duyệt. Riêng câu hỏi KPI của Trưởng hoặc Phó khoa tính vào đơn vị nào (câu 15) phải hỏi lại tôi.

## 8. Ràng buộc bắt buộc

- Không xây lại hệ thống, không tạo phân hệ hay model dư thừa, không trùng trường dữ liệu.
- Không hard-code dữ liệu nghiệp vụ có thể thay đổi. Không làm mất dữ liệu và lịch sử nhân sự.
- Không ảnh hưởng chức năng đang ổn định. Giao diện chuyên nghiệp, trang trọng, đồng nhất với hệ thống hiện tại.
- Không đổi tài liệu dự án, mã nguồn hay dữ liệu khi chưa được tôi duyệt.
- **Không chạm `odoo_education`** khi chưa có phê duyệt rõ ràng. Mọi lần test phải có `--db-filter` trỏ vào cơ sở dữ liệu thử.
- Chỉ commit local, không push GitHub. Không dùng `-u edu_hr` trên production.
- Không để mật khẩu PostgreSQL, `admin_passwd`, mật khẩu admin, Google Client Secret vào repo hay báo cáo.
- Dữ liệu thử là dữ liệu giả, chỉ để minh họa.
- Mọi thay đổi cần `-u` trên `odoo_education` chỉ làm **sau 19/12/2026**, và mỗi lần cần sao lưu CSDL và filestore cùng đồng ý riêng của tôi.
- Viết tiếng Việt. Khi thiếu quy tắc nghiệp vụ, **hỏi, không tự suy**.

## 9. Quy trình

1. **Lượt này:** cập nhật doc 21 (thiết kế, ERD phần mở rộng, giao diện và luồng, danh sách tệp, kế hoạch giai đoạn, test, rủi ro, rollback). Mỗi giai đoạn nêu mục tiêu, phạm vi, tệp, model và phương thức, logic, phụ thuộc, rủi ro, kiểm thử, tiêu chí nghiệm thu, **phương án rollback**.
2. Bổ sung **ước lượng số buổi làm** cho từng giai đoạn. Hạn chót đồ án: [Thiện điền ngày].
3. Đối chiếu từng yêu cầu mới ở mục 4 và 5 với doc 21: đã có, cần nâng cấp, còn thiếu, cần dựng mới, chưa rõ.
4. Danh sách câu hỏi còn mở (mục 2 phần chưa chốt, và câu mới nếu có).
5. Dừng lại chờ tôi phê duyệt. Sau đó thực hiện tuần tự từng giai đoạn, mỗi giai đoạn dừng báo cáo trước khi sang giai đoạn tiếp theo.
