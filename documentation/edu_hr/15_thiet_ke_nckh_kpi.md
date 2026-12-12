# Thiết kế NCKH và KPIs – kế hoạch hoàn chỉnh, DFD, ERD, RD

Dec 9, 2026 · @Thiện

> **Cập nhật 10/12/2026 (bước G0).** (1) Chốt của Thiện: **NCKH và KPIs không có tệp đính kèm**; tệp chỉ gắn 6 loại quyết định (bổ nhiệm, khen thưởng, kỷ luật, điều chuyển, kiêm nhiệm, nghỉ việc/hưu). Mọi chỗ "minh chứng" của bản 09/12 đã bỏ. (2) Dữ liệu khởi tạo và công thức tổng hợp lấy từ `18_quy_dinh_tu_file_excel_nckh.md` (điều chỉnh E1–E7 áp dụng cho GĐ1 và GĐ3). (3) Tên model, field theo bảng ánh xạ ở `16_ke_hoach_trien_khai_nckh_kpi.md`; có phụ lục đối chiếu RD ↔ field. (4) Lịch 10 ngày ở mục 12 và phân vai "đẩy lên GitHub" chỉ là bản cũ: công việc nay chia theo giai đoạn GĐ1–GĐ6, mỗi giai đoạn dừng chờ Thiện xác nhận, chỉ commit cục bộ khi Thiện bảo, chưa mở pull request. (5) Thêm tiến trình 9.0 Nghỉ việc và nghỉ hưu (mục 9.3).

## 1. Tóm tắt và quyết định đã chốt

Hai phân hệ được xây thành hai module mở rộng của `edu_hr`: `edu_hr_research` (thống kê giờ NCKH theo năm học) và `edu_hr_kpi` (đánh giá KPIs theo năm học, tự lấy giờ NCKH đã duyệt). `edu_hr` chỉ thêm một điểm mở rộng nhỏ cho Trang cá nhân; không đổi cấu trúc DB, không phải `-u` `edu_hr`. Thời hạn: 10 ngày, từ 10/12 đến 19/12/2026, chạy thật trên `odoo_education`.

Tài liệu này tiếp nối `documentation/edu_hr/thiet_ke_module_nhan_su.docx` (02/12/2026): giữ nguyên 6 tác nhân, 6 tiến trình 1.0–6.0, 6 kho D1–D6 và 28 thực thể; chỉ **thêm** tiến trình 7.0, 8.0, kho D7–D10 và 13 thực thể mới.

| Mã | Quyết định | Nguồn |
| --- | --- | --- |
| Q1 | KPIs thuộc phạm vi, là phần mở rộng của `edu_hr` (thay ghi chú cũ trong tài liệu 07) | Thiện, 09/12 |
| Q2 | Thêm tab bằng điểm mở rộng nhỏ trong `edu_hr` (phương án A) | Thiện, 09/12 |
| Q3 | Tab NCKH và KPIs hiện ở cả chế độ Giảng viên và Chuyên viên | Thiện, 09/12 |
| Q4 | NCKH chỉ thống kê giờ NCKH theo năm học; không đăng ký đề tài, không kinh phí, không giải thưởng | Thiện, 09/12 |
| Q5 | Chỉ công trình đã duyệt và có ghi danh HCMUTE mới được tính | Thiện, 09/12 |
| Q6 | KPIs: mỗi nhóm (Giảng viên, Chuyên viên) một bộ tiêu chí; người "Cả hai" có 2 phiếu; không có bộ tiêu chí minh họa | Thiện, 09/12 |
| Q7 | Chấm theo tỷ lệ hoàn thành, không vượt 100%; tiêu chí NCKH đo bằng giờ chuẩn | Thiện, 09/12 |
| Q8 | Năm học là danh mục mới, mặc định 22/08 đến 15/07 năm sau | Thiện, 09/12 |
| Q9 | Admin kiêm Phụ trách quản lý toàn bộ; không tạo nhóm quyền mới | Thiện, 09/12 |
| Q10 | Hiệu trưởng, Phó Hiệu trưởng chỉ xem báo cáo thống kê | Thiện, 09/12 |
| Q11 | Trưởng/Phó đơn vị xem, sửa, duyệt, xóa trong đơn vị; **Thư ký khoa có quyền như Trưởng/Phó nhưng không được xóa**, phạm vi gồm các bộ môn thuộc khoa | Thiện, 09/12 |
| Q12 | Nhân sự chỉ xem dữ liệu của mình (NCKH và KPI cá nhân) | Thiện, 09/12 |
| Q13 | File "Bảng tính giờ NCKH 2025-2026" chỉ dùng tham khảo **cấu trúc**; không nhập dữ liệu nhân sự từ file | Thiện, 09/12 |
| Q14 | **NCKH và KPIs không có tệp đính kèm**; tệp chỉ gắn 6 loại quyết định. Bỏ cột `bat_buoc_minh_chung` | Thiện, 10/12 |
| Q15 | Dùng 16 nhóm và 103 loại hoạt động, giờ chuẩn, tỷ lệ vai chính trong `loai_hoat_dong_nckh_2025_2026.csv` làm dữ liệu khởi tạo (điểm X1) | Thiện, 10/12 |
| Q16 | Lệnh nghỉ việc và nghỉ hưu (9.0) chỉ do Admin kiêm Phụ trách nhập; không đổi mã | Thiện, 10/12 |
| Q17 | Chưa nạp mã Đợt I1–I5 lên `odoo_education` cùng lúc; chỉ diễn tập trên DB bản sao ở GĐ6, lần nâng cấp thật do Thiện duyệt riêng | Thiện, 10/12 |
| Q18 | Giờ dư chỉ ghi nhận ở năm học đó, **không bảo lưu sang năm sau** (điểm X2). Bỏ `gio_du_nam_truoc`, giờ tối thiểu phát sinh mới, giờ bảo lưu | Thiện, 10/12 |
| Q19 | **Không có hệ số nhân tổng giờ** (điểm X3) | Thiện, 10/12 |
| Q20 | **CĐLV để sau**; Admin nhập thẳng định mức nghĩa vụ cho từng người (điểm X4); bỏ kiểm tra điều kiện CĐLV 2 | Thiện, 10/12 |
| Q21 | Khóa năm học: mở khóa bắt buộc có lý do, có lịch sử và nhật ký; Hiệu trưởng/Phó Hiệu trưởng xem thống kê ở GĐ4 | Thiện, 10/12 |
| Q22 | (câu 15 của báo cáo GĐ4) **Chỉ tiêu cố định trên tiêu chí**: mọi người dùng cùng bộ tiêu chí có cùng chỉ tiêu, không giao chỉ tiêu riêng từng người. Tiêu chí nguồn giờ NCKH của người có định mức 0 do Admin ghi đè (kèm lý do) | Thiện, 10/12 |
| Q23 | (câu 16 của báo cáo GĐ4, chốt lại 11/12) **Nhóm chưa có bộ tiêu chí đang ban hành thì báo danh sách và không sinh phiếu cho nhóm đó** (ghi vào chatter của kỳ); **không mở lại kỳ đã khóa** (không có thao tác mở khóa kỳ); **hạn tự đánh giá và hạn đơn vị đánh giá chỉ nhắc, không chặn** | Thiện, 11/12 |
| Q25 | Khóa kỳ không đòi mọi phiếu đã đánh giá; phiếu chưa đánh giá khóa mà không có điểm cuối. **Trước khi khóa có hộp thoại cảnh báo** nêu số phiếu chưa đánh giá và danh sách đơn vị còn phiếu | Thiện, 11/12 |
| Q26 | Phiếu của người đang giữ vai quyền theo phạm vi (Trưởng/Phó đơn vị, Thư ký khoa) chỉ Admin đánh giá và xem; kết quả xác nhận khởi tạo bằng kết quả tự khai (duyệt ba điểm tự chọn của GĐ5). Việc "ai đánh giá Trưởng/Phó đơn vị trong thực tế" để bàn lại (`19` mục 19) | Thiện, 11/12 |
| Q24 | (câu 14 của báo cáo GĐ4) Giữ mặc định | Thiện, 10/12 |
| Q27 | (GĐ6a, chốt 11/12) Báo cáo KPI của Trưởng/Phó đơn vị, Thư ký khoa **giữ tổng đầy đủ** (gồm phiếu của người giữ vai quản lý và của chính người xem) và thêm dòng ghi chú "Trong tổng số phiếu có N phiếu do Admin đánh giá, không hiện trong danh sách từng người". Admin và Hiệu trưởng/Phó Hiệu trưởng không có ghi chú này. Mã: `admin_only_count` của `edu.hr.kpi.report.get_report`; test `test_note_counts_the_sheets_the_admin_evaluates` và tour `edu_hr_kpi_unit_report`. | Thiện, 11/12 |
| Q28 | (GĐ6b, duyệt 11/12) **Chatter của sáu model `mail.thread` (năm học, bản ghi NCKH, tổng hợp NCKH, bộ tiêu chí, kỳ và phiếu KPI) không phát sinh thông báo nào** (mở rộng ngày 11/12 từ ba model KPI sang cả ba model NCKH, Thiện duyệt). `_notify_thread` trả về rỗng (lớp dùng chung `edu.hr.silent.thread` nằm ở `edu_hr_research/models/silent_thread.py`, vì `edu_hr_kpi` phụ thuộc `edu_hr_research`) và tạo bản ghi không tự thêm người theo dõi (`mail_create_nosubscribe`). Tin nhắn nhật ký vẫn ghi đúng trên bản ghi. **Thông báo trong ứng dụng (hộp thư, chuông) và thông báo đẩy cũng bị tắt cho sáu model này**, không chỉ email: ai được nhắc tên hay đang theo dõi cũng không nhận gì; nhắc hạn chỉ bằng cờ trên màn hình (Q23). Không dùng `mail.activity`. Dòng phiếu và dòng giờ NCKH chụp không phải `mail.thread`. Test: `edu_hr_research/tests/test_research_mail.py` (ba model NCKH) và `edu_hr_kpi/tests/test_kpi_mail.py` (ba model KPI), cùng kiểu: (đếm `mail.mail`, `mail.notification` và `mail.activity` không đổi; có ca đối chứng chứng minh test đủ nhạy; kiểm cả khi thêm người theo dõi và gọi `message_post(partner_ids=...)`). | Thiện, 11/12 |
| Q29 | (GĐ6b, duyệt 11/12) **Thống kê phiếu KPI của Admin có action riêng** "Thống kê phiếu KPI" (menu KPIs → Thống kê phiếu KPI; pivot, graph, danh sách) với **bộ lọc mặc định "Đã đánh giá"**, và trường `final_score` khai báo `aggregator='avg'` nên pivot lấy **trung bình** điểm cuối, không cộng. Lý do: điểm cuối của phiếu chưa đánh giá là 0, nếu không lọc và cộng thì số liệu bị kéo lệch. Menu "Phiếu KPI" (danh sách, form) giữ nguyên, không lọc sẵn để Admin còn thấy phiếu đang thực hiện. Bỏ lọc trên thanh tìm kiếm thì trung bình gồm cả phiếu chưa đánh giá (điểm 0): đó là chủ ý của người bỏ lọc. | Thiện, 11/12 |

Từ file tham khảo, mình chỉ lấy cấu trúc: 16 nhóm hoạt động, mỗi nhóm có nhiều loại với số giờ chuẩn riêng; giờ chia theo vai trò (tác giả chính/đồng tác giả, chủ nhiệm/thành viên, chủ biên/thành viên); cuối bảng có định mức nghĩa vụ, miễn giảm, giờ dư năm trước, kết quả và đánh giá hoàn thành. Mình không dùng tên, mã, email hay số giờ của bất kỳ ai.

## 2. Phạm vi chức năng

| Chức năng | Trạng thái | Ghi chú |
| --- | --- | --- |
| Hồ sơ, đơn vị, chức vụ, quyền theo phạm vi, tệp đính kèm, nhật ký, Trang cá nhân 3 tab | **Đã có** | `edu_hr` 19.0.2.13.0, tái sử dụng, không sửa logic |
| Điểm mở rộng tab trên Trang cá nhân | **Cần bổ sung** | Sửa nhỏ `personal_page.js`, `personal_view.py` |
| Danh mục năm học | **Cần bổ sung** | 22/08 → 15/07 |
| Danh mục nhóm và loại hoạt động NCKH (giờ chuẩn, đơn vị tính, cách chia giờ) | **Cần bổ sung** | Admin nhập |
| Kê khai công trình/hoạt động NCKH, người tham gia (không tệp đính kèm) | **Cần bổ sung** | Nhân sự tự kê khai hoặc đơn vị nhập hộ |
| Duyệt / trả lại, tính giờ tự động, điều chỉnh giờ có lý do | **Cần bổ sung** |  |
| Tổng hợp giờ NCKH năm học theo nhân sự (định mức, miễn giảm, giờ dư, kết quả) | **Cần bổ sung** | Công thức kết quả chờ xác nhận (mục 14) |
| Bộ tiêu chí KPI, thang xếp loại, kỳ đánh giá, sinh phiếu | **Cần bổ sung** |  |
| Tự đánh giá, đơn vị đánh giá, khóa kỳ | **Cần bổ sung** |  |
| Tiêu chí KPI lấy giờ NCKH đã duyệt, chụp số liệu khi khóa | **Cần bổ sung** |  |
| Tab NCKH, tab KPIs trên Trang cá nhân | **Cần bổ sung** | Cả hai chế độ |
| Báo cáo thống kê NCKH, KPIs cho Ban Giám hiệu và Admin | **Cần bổ sung** | Theo khoa, theo năm học |
| Nhập Excel công trình NCKH có xem trước | Đề xuất mở rộng | Làm nếu còn thời gian ngày 10 |
| Giao chỉ tiêu riêng từng người, hội đồng, khiếu nại, KPI đơn vị, xếp loại viên chức | Để sau | Thiện giới hạn phạm vi |
| Đăng ký, xét duyệt đề tài, kinh phí, giải thưởng | Ngoài phạm vi | Q4 |

## 3. Kiến trúc module và tích hợp

| Module | Phụ thuộc | Nội dung | Nạp vào `odoo_education` |
| --- | --- | --- | --- |
| `edu_hr` (sửa nhỏ) | giữ nguyên | Registry tab trong `personal_page.js`; hàm `_edu_extra_tabs()` trong `edu.hr.personal.view` cho module khác bổ sung | Khởi động lại dịch vụ, không `-u` |
| `edu_hr_research` | `edu_hr` | Tiến trình 7.0, kho D7–D8 | `-i` sau sao lưu đã kiểm + Thiện đồng ý |
| `edu_hr_kpi` | `edu_hr_research` | Tiến trình 8.0, kho D9–D10 | `-i` sau sao lưu đã kiểm + Thiện đồng ý |

Tái sử dụng từ `edu_hr`, không sao chép:

- `hr.employee`, `hr.department`, `hr.version` qua khóa ngoại; **không thêm trường lên `hr.employee`** (tránh lỗi `groups=` đã gặp).
- Quyền theo phạm vi: `edu.hr.scope.grant`, `grant_kind()`, `_main_departments`, `_unit_ids`, cờ tự bảo vệ `protection['self']` trong `scoped_profile.py`.
- Tệp: NCKH và KPIs **không dùng** `edu.hr.attachment.mixin`; cơ chế tệp sẵn có chỉ phục vụ 6 loại quyết định của `edu_hr`.
- Nhật ký: `edu.hr.audit.log` với `source` mới `research` và `kpi`.
- Khóa trạng thái: cổng `system_operation()` như điều chuyển.
- Giao diện: lớp `.eh`, biến màu trong `edu_hr_theme.css`, quy tắc nút cam/tím.

Tên model giữ tiền tố `edu.hr.` để cơ chế kiểm tệp sẵn có tự áp dụng.

## 4. Quy trình nghiệp vụ và quy tắc tính

### 4.1 NCKH: kê khai → duyệt → tổng hợp

1. **Kê khai** (Nháp): nhân sự chọn năm học, loại hoạt động, nhập tên công trình, số lượng (tín chỉ/lần, mặc định 1), tổng số người tham gia (gồm người ngoài trường), danh sách người tham gia trong trường và vai trò, thông tin xuất bản, cờ ghi danh HCMUTE. Trưởng/Phó, Thư ký khoa, Admin được nhập hộ.
2. **Gửi duyệt** (Chờ duyệt): bản ghi khóa với người kê khai.
3. **Duyệt hoặc trả lại**: Trưởng/Phó đơn vị, Thư ký khoa hoặc Admin. Trả lại bắt buộc lý do, bản ghi về Nháp để sửa. Người duyệt được điều chỉnh giờ từng người, bắt buộc lý do. Không ai tự duyệt bản ghi có tên mình; khi đó Admin duyệt.
4. **Đã duyệt**: khóa. Chỉ Admin mở lại về Nháp, có lý do và nhật ký; không mở được nếu năm học đã khóa.
5. **Tổng hợp năm học**: mỗi nhân sự một dòng/năm học, tổng giờ tự cập nhật từ bản ghi đã duyệt; Admin nhập định mức và miễn giảm.

Xóa: nhân sự xóa bản ghi Nháp của mình; Trưởng/Phó và Admin xóa bản ghi chưa duyệt trong phạm vi; Thư ký khoa không xóa; bản ghi đã duyệt không ai xóa.

### 4.2 Cách tính giờ cho từng người

Mỗi loại hoạt động có giờ chuẩn H, đơn vị tính và một trong ba cách chia; SL = số lượng, N = tổng số người tham gia, C = số người vai chính, p = tỷ lệ phần vai chính cấu hình theo loại.

| Cách chia | Vai chính (tác giả chính, chủ nhiệm, chủ biên) | Vai thành viên |
| --- | --- | --- |
| Chính + chung | p × H × SL / C + (1 − p) × H × SL / N | (1 − p) × H × SL / N |
| Chia đều | H × SL / N | H × SL / N |
| Mỗi người đủ giờ | H × SL | H × SL |

Giờ được tính = giờ điều chỉnh nếu người duyệt đã nhập, ngược lại giờ tính theo bảng. Loại hoạt động chưa có giờ chuẩn thì báo "thiếu cấu hình", không tự cho 0. Giá trị H và p do Admin nhập (mục 14, điểm X1).

### 4.3 Tổng hợp giờ NCKH năm học

- **Tổng giờ thực hiện** = tổng giờ được tính của nhân sự trong các bản ghi Đã duyệt, có ghi danh HCMUTE, thuộc năm học.
- **Admin nhập**: định mức nghĩa vụ (nhập thẳng từng người), tỷ lệ miễn giảm (0..1) và lý do (bắt buộc khi có miễn giảm), tỷ lệ định mức khi kiêm nhiệm quản lý (0 hoặc trống = không kiêm nhiệm).
- **Định mức thực tính** = định mức × (1 − miễn giảm) × tỷ lệ kiêm nhiệm (0 hoặc trống = 1).
- **Kết quả** = tổng giờ thực hiện − định mức thực tính (âm là thiếu); **Đánh giá** = Hoàn thành nếu kết quả ≥ 0, Không hoàn thành nếu < 0, "Chưa nhập định mức" nếu định mức = 0. **Giờ dư** = max(0, kết quả), chỉ ghi nhận trong năm học đó, **không bảo lưu sang năm sau** (Q18). Không có hệ số nhân (Q19) và không có CĐLV (Q20): công thức 3 nhánh và giờ tối thiểu 600 trong `18` mục 4 chỉ phục vụ giờ dư năm trước nên không dùng. Cập nhật 10/12/2026.

### 4.4 KPIs: một kỳ mỗi năm học

1. **Admin chuẩn bị**: ban hành bộ tiêu chí cho từng nhóm (tổng trọng số = 100), nhập thang xếp loại nếu có, tạo kỳ gắn năm học và hạn từng bước.
2. **Mở kỳ, sinh phiếu**: mỗi nhân sự Đang công tác một phiếu cho mỗi nhóm mình thuộc; phiếu chụp đơn vị chính (từ `hr.version`) và bản sao tiêu chí, trọng số, chỉ tiêu. Người Tạm nghỉ không sinh tự động; Admin thêm phiếu bằng tay cho người vào giữa kỳ.
3. **Nhân sự tự đánh giá**: nhập kết quả tự khai từng tiêu chí; tiêu chí nguồn NCKH tự hiển thị giờ đã duyệt, không sửa được; gửi phiếu.
4. **Đơn vị đánh giá**: Trưởng/Phó hoặc Thư ký khoa nhập kết quả xác nhận và nhận xét, hoặc trả lại kèm lý do. Phiếu của chính người đánh giá do Admin đánh giá.
5. **Admin khóa kỳ**: điểm và xếp loại cố định; giờ NCKH được chụp vào bảng liên kết; nhân sự xem kết quả trên Trang cá nhân.

### 4.5 Cách tính điểm KPI

| Đại lượng | Công thức |
| --- | --- |
| Tỷ lệ hoàn thành tiêu chí (số lượng, %, giờ) | min(kết quả / chỉ tiêu, 1); chỉ tiêu phải > 0 |
| Tỷ lệ tiêu chí Đạt/Không đạt | 1 hoặc 0 |
| Điểm tiêu chí | trọng số × tỷ lệ hoàn thành |
| Điểm tự đánh giá / điểm đơn vị | tổng điểm tiêu chí tính từ kết quả tự khai / kết quả xác nhận; tối đa 100 |
| Điểm cuối | điểm đơn vị |
| Xếp loại | mức có điểm từ ≤ điểm cuối ≤ điểm đến; chưa có thang thì để trống |
| Kết quả tiêu chí nguồn NCKH | tổng giờ thực hiện năm học của kỳ (mục 4.3); chỉ Admin ghi đè, bắt buộc lý do |

## 5. Phân quyền

Quyền kiểm tra ở máy chủ theo đúng cách của `edu_hr`: ACL trực tiếp chỉ cấp cho nhóm Phụ trách; các vai khác đi qua phương thức RPC có whitelist trường, xác định người dùng từ `env.user`, không tin `employee_id` từ client.

| Vai | NCKH | KPIs | Báo cáo |
| --- | --- | --- | --- |
| Admin kiêm Phụ trách | Toàn quyền: danh mục, giờ chuẩn, duyệt, mở lại, tổng hợp năm học, khóa năm học | Toàn quyền: bộ tiêu chí, thang, kỳ, sinh phiếu, đánh giá thay, ghi đè NCKH, khóa kỳ | Toàn trường |
| Hiệu trưởng, Phó Hiệu trưởng | Không xem chi tiết | Không xem chi tiết | Toàn trường, chỉ số liệu tổng hợp |
| Trưởng/Phó đơn vị | Xem, nhập hộ, sửa, duyệt, trả lại, xóa bản ghi chưa duyệt trong đơn vị | Xem, đánh giá, trả lại phiếu trong đơn vị | Đơn vị mình |
| Thư ký khoa | Như Trưởng/Phó, **không xóa** | Như Trưởng/Phó, **không xóa** | Khoa mình |
| Nhân sự | Kê khai, sửa/xóa bản ghi Nháp của mình, gửi duyệt, xem bản ghi có tên mình và tổng hợp của mình | Xem phiếu của mình, nhập kết quả, gửi; xem kết quả sau khi khóa | Không |

Quy tắc bổ sung:

- **Phạm vi đơn vị**: Trưởng/Phó khoa và Thư ký khoa gồm các bộ môn thuộc khoa; Trưởng/Phó bộ môn chỉ bộ môn; các vai thêm 12/12/2026 (Giám đốc/Phó Giám đốc Phân hiệu, Tổng biên tập/Phó Tổng biên tập Tạp chí, Trưởng/Phó Trưởng trạm Y tế) chỉ gồm chính đơn vị được cấp. NCKH tính theo đơn vị chính hiện tại của người tham gia; KPI theo đơn vị được chụp trên phiếu.
- **Không tự duyệt, tự đánh giá**: không duyệt bản ghi có tên mình, không đánh giá phiếu của mình.
- **Không có tệp**: NCKH và KPIs không có file đính kèm. Phiếu KPI cá nhân chỉ chủ phiếu, người có quyền đánh giá phiếu đó và Admin xem.
- **Kiểm tra đủ đường**: ORM/RPC, `export_data`, `/web/content`, `read_group`; tách "tìm kiếm trả danh sách đã lọc" với "đọc trực tiếp bị từ chối".

## 6. Giao diện

| Màn hình | Người dùng | Nội dung chính |
| --- | --- | --- |
| Trang cá nhân – tab **Nghiên cứu khoa học** | Nhân sự | Chọn năm học; thẻ tổng giờ, định mức, kết quả; bảng công trình theo nhóm hoạt động, vai trò, giờ, trạng thái (xanh/hổ phách/đỏ/xám); nút cam "Kê khai mới" |
| Trang cá nhân – tab **KPIs** | Nhân sự | Chọn kỳ (và phiếu Giảng viên/Chuyên viên nếu Cả hai); bảng tiêu chí, trọng số, chỉ tiêu, kết quả, tỷ lệ; tổng điểm, xếp loại sau khi khóa; nút "Gửi đánh giá" |
| NCKH theo phạm vi | Trưởng/Phó, Thư ký khoa | Danh sách chờ duyệt, lọc năm học/bộ môn, duyệt/trả lại, nhập hộ; OWL như `scoped_profiles.js` |
| KPI theo phạm vi | Trưởng/Phó, Thư ký khoa | Danh sách phiếu của đơn vị theo trạng thái, mở phiếu để đánh giá |
| Báo cáo NCKH & KPIs | Ban Giám hiệu, Admin, đơn vị | Tổng giờ NCKH theo khoa, tỷ lệ hoàn thành định mức, phân bố xếp loại KPI, theo năm học |
| Backend Admin | Admin | Menu "Nhân sự trường" thêm: NCKH (Bản ghi, Tổng hợp năm học, Nhóm/Loại hoạt động), KPIs (Kỳ, Phiếu, Bộ tiêu chí, Thang xếp loại), Danh mục → Năm học; smart button trên form hồ sơ |

Tất cả dùng lớp `.eh` và biến màu sẵn có, tiếng Việt, nút hành động chính màu cam, nút phụ viền tím.

## 7. DFD mức 0: ngữ cảnh

Giữ 6 tác nhân và 12 luồng của hình 01 trong tài liệu hiện có; thêm 9 luồng mới (mã số 3, 4; tổng 21 luồng) cho NCKH và KPIs. Google không có luồng mới.

```mermaid
flowchart LR
    BGH["Ban Giám hiệu"]
    ADM["Admin"]
    TP["Trưởng/phó đơn vị"]
    TK["Thư ký khoa"]
    NS["Nhân sự"]
    GG["Google"]
    P0(("0<br/>Hệ thống quản lý<br/>nhân sự"))

    BGH -- "B1 quyết định kèm file" --> P0
    P0 -- "B2 dashboard thống kê" --> BGH
    P0 -- "B3 báo cáo thống kê NCKH, KPIs" --> BGH

    ADM -- "A1 dữ liệu, danh mục, phân quyền, điều chuyển" --> P0
    P0 -- "A2 kết quả, báo cáo" --> ADM
    ADM -- "A3 giờ chuẩn NCKH, định mức, bộ tiêu chí, kỳ KPI, duyệt, khóa kỳ" --> P0
    P0 -- "A4 tổng hợp giờ NCKH, phiếu KPI, báo cáo" --> ADM

    TP -- "T1 cập nhật nhân sự đơn vị" --> P0
    P0 -- "T2 hồ sơ, quá trình đơn vị" --> TP
    TP -- "T3 duyệt NCKH, đánh giá KPI đơn vị" --> P0
    P0 -- "T4 NCKH chờ duyệt, phiếu KPI đơn vị" --> TP

    TK -- "S1 cập nhật nhân sự khoa" --> P0
    P0 -- "S2 hồ sơ, quá trình khoa" --> TK
    TK -- "S3 như T3, không xóa" --> P0
    P0 -- "S4 NCKH chờ duyệt, phiếu KPI khoa" --> TK

    NS -- "N1 đăng nhập, xem hồ sơ" --> P0
    P0 -- "N2 hồ sơ, quá trình, lương mẫu" --> NS
    NS -- "N3 kê khai NCKH, tự đánh giá KPI" --> P0
    P0 -- "N4 giờ NCKH, kết quả KPI cá nhân" --> NS

    GG -- "G1 kết quả xác thực" --> P0
    P0 -- "G2 yêu cầu xác thực" --> GG
```

| Mã | Từ → đến | Luồng dữ liệu mới |
| --- | --- | --- |
| B3 | 0 → Ban Giám hiệu | Báo cáo tổng hợp: giờ NCKH theo khoa, tỷ lệ hoàn thành định mức, phân bố xếp loại KPI |
| A3 | Admin → 0 | Danh mục năm học, nhóm/loại hoạt động và giờ chuẩn, định mức và miễn giảm, bộ tiêu chí, thang xếp loại, mở/khóa kỳ, duyệt thay, ghi đè có lý do |
| A4 | 0 → Admin | Tổng hợp giờ NCKH năm học, phiếu KPI toàn trường, báo cáo |
| T3 | Trưởng/phó → 0 | Nhập hộ, duyệt/trả lại, điều chỉnh giờ, xóa bản ghi chưa duyệt; kết quả xác nhận và nhận xét phiếu KPI |
| T4 | 0 → Trưởng/phó | Bản ghi NCKH và phiếu KPI của đơn vị, báo cáo đơn vị |
| S3 | Thư ký khoa → 0 | Như T3, không có xóa |
| S4 | 0 → Thư ký khoa | Như T4, phạm vi khoa |
| N3 | Nhân sự → 0 | Kê khai hoạt động NCKH, gửi duyệt; kết quả tự khai KPI |
| N4 | 0 → Nhân sự | Giờ NCKH và tổng hợp năm học của mình, phiếu và kết quả KPI của mình |

## 8. DFD mức 1: tiến trình và kho dữ liệu mới

Tiến trình 1.0–5.0 và kho D1–D6 giữ nguyên; 6.0 Thống kê được mở rộng để đọc thêm D8, D10; thêm 7.0 Quản lý NCKH, 8.0 Đánh giá KPIs và 4 kho D7–D10. Hình dưới chỉ vẽ phần mới và các kho cũ mà phần mới đọc hoặc ghi.

```mermaid
flowchart LR
    ADM["Admin"]
    TP["Trưởng/phó đơn vị<br/>Thư ký khoa"]
    NS["Nhân sự"]
    BGH["Ban Giám hiệu"]

    P7(("7.0<br/>Quản lý NCKH"))
    P8(("8.0<br/>Đánh giá KPIs"))
    P6(("6.0<br/>Thống kê và<br/>báo cáo"))

    D1[("D1 Tài khoản và phân quyền")]
    D3[("D3 Hồ sơ nhân sự")]
    D7[("D7 Năm học và danh mục NCKH")]
    D8[("D8 Hoạt động và tổng hợp NCKH")]
    D9[("D9 Bộ tiêu chí KPI")]
    D10[("D10 Kỳ và phiếu KPI")]

    ADM -- "A3 danh mục, giờ chuẩn, định mức, duyệt" --> P7
    TP -- "T3 nhập hộ, duyệt, trả lại" --> P7
    NS -- "N3 kê khai" --> P7
    P7 -- "N4 giờ NCKH cá nhân" --> NS
    P7 -- "T4 bản ghi chờ duyệt" --> TP

    ADM -- "A3 bộ tiêu chí, kỳ, khóa kỳ" --> P8
    TP -- "T3 đánh giá phiếu" --> P8
    NS -- "N3 tự đánh giá" --> P8
    P8 -- "N4 phiếu, kết quả KPI" --> NS
    P8 -- "T4 phiếu KPI đơn vị" --> TP

    P6 -- "B3 báo cáo NCKH, KPIs" --> BGH
    P6 -- "A4 báo cáo toàn trường" --> ADM

    D1 --> P7
    D3 --> P7
    D7 --> P7
    P7 --> D7
    P7 <--> D8

    D1 --> P8
    D3 --> P8
    D7 --> P8
    D8 -- "giờ NCKH đã duyệt" --> P8
    P8 <--> D9
    P8 <--> D10

    D8 --> P6
    D10 --> P6
```

| Tiến trình | Việc làm | Ai dùng | Đọc | Ghi |
| --- | --- | --- | --- | --- |
| 7.0 Quản lý NCKH | Danh mục và giờ chuẩn, kê khai, duyệt, tính giờ, tổng hợp năm học | Admin; Trưởng/phó và Thư ký khoa (đơn vị); Nhân sự (của mình) | D1, D3, D7, D8 | D7, D8 |
| 8.0 Đánh giá KPIs | Bộ tiêu chí, kỳ, sinh phiếu, tự đánh giá, đơn vị đánh giá, khóa kỳ | Admin; Trưởng/phó và Thư ký khoa; Nhân sự | D1, D3, D7, D8, D9, D10 | D9, D10 |
| 6.0 Thống kê (mở rộng) | Thêm báo cáo NCKH và KPIs | Ban Giám hiệu, Admin, đơn vị | D3, D4, D8, D10 | Không |

Kho mới: **D7** Năm học, nhóm và loại hoạt động NCKH; **D8** Bản ghi NCKH, người tham gia, tổng hợp năm học; **D9** Bộ tiêu chí, tiêu chí, thang xếp loại; **D10** Kỳ đánh giá, phiếu, dòng phiếu, liên kết giờ NCKH. NCKH và KPIs không ghi vào D5 (không có tệp đính kèm).

## 9. DFD mức 2

### 9.1 Tiến trình 7.0 Quản lý NCKH

```mermaid
flowchart LR
    ADM["Admin"]
    TP["Trưởng/phó đơn vị<br/>Thư ký khoa"]
    NS["Nhân sự"]

    P71(("7.1<br/>Quản lý năm học,<br/>danh mục, giờ chuẩn"))
    P72(("7.2<br/>Kê khai hoạt động<br/>NCKH"))
    P73(("7.3<br/>Duyệt và<br/>điều chỉnh giờ"))
    P74(("7.4<br/>Tổng hợp giờ<br/>năm học"))
    P75(("7.5<br/>Xem NCKH<br/>cá nhân"))

    D1[("D1 Tài khoản và phân quyền")]
    D3[("D3 Hồ sơ nhân sự")]
    D7[("D7 Năm học và danh mục NCKH")]
    D8[("D8 Hoạt động và tổng hợp NCKH")]

    ADM -- "năm học, nhóm, loại, giờ chuẩn, cách chia" --> P71
    P71 --> D7

    NS -- "kê khai, gửi duyệt" --> P72
    TP -- "nhập hộ" --> P72
    D7 --> P72
    D3 --> P72
    P72 -- "bản ghi, người tham gia, giờ tính" --> D8

    TP -- "duyệt, trả lại, điều chỉnh giờ" --> P73
    ADM -- "duyệt thay, mở lại" --> P73
    D1 -- "vai và phạm vi" --> P73
    D3 -- "đơn vị chính" --> P73
    P73 <--> D8
    P73 -- "bản ghi chờ duyệt" --> TP

    ADM -- "định mức, miễn giảm, giờ dư" --> P74
    D8 -- "giờ đã duyệt" --> P74
    P74 -- "tổng hợp năm học" --> D8

    D8 --> P75
    P75 -- "giờ NCKH, kết quả năm học" --> NS
```

### 9.2 Tiến trình 8.0 Đánh giá KPIs

```mermaid
flowchart LR
    ADM["Admin"]
    TP["Trưởng/phó đơn vị<br/>Thư ký khoa"]
    NS["Nhân sự"]

    P81(("8.1<br/>Quản lý bộ tiêu chí<br/>và thang xếp loại"))
    P82(("8.2<br/>Mở kỳ và<br/>sinh phiếu"))
    P83(("8.3<br/>Tự đánh giá"))
    P84(("8.4<br/>Đơn vị<br/>đánh giá"))
    P85(("8.5<br/>Khóa kỳ và<br/>chụp số liệu"))

    D1[("D1 Tài khoản và phân quyền")]
    D3[("D3 Hồ sơ nhân sự")]
    D7[("D7 Năm học")]
    D8[("D8 Hoạt động và tổng hợp NCKH")]
    D9[("D9 Bộ tiêu chí KPI")]
    D10[("D10 Kỳ và phiếu KPI")]

    ADM -- "bộ tiêu chí, trọng số, thang" --> P81
    P81 --> D9

    ADM -- "tạo kỳ, hạn, thêm phiếu" --> P82
    D7 --> P82
    D9 --> P82
    D3 -- "nhân sự đang công tác, loại, đơn vị" --> P82
    P82 -- "phiếu, dòng phiếu" --> D10

    NS -- "kết quả tự khai, gửi" --> P83
    D8 -- "giờ NCKH đã duyệt" --> P83
    P83 <--> D10
    P83 -- "phiếu của mình" --> NS

    TP -- "kết quả xác nhận, nhận xét, trả lại" --> P84
    ADM -- "đánh giá thay" --> P84
    D1 -- "vai và phạm vi" --> P84
    P84 <--> D10
    P84 -- "phiếu của đơn vị" --> TP

    ADM -- "khóa kỳ" --> P85
    D8 -- "giờ NCKH tại thời điểm khóa" --> P85
    P85 -- "điểm, xếp loại, bản chụp giờ" --> D10
    P85 -- "kết quả KPI" --> NS
```

### 9.3 Tiến trình 9.0 Nghỉ việc và nghỉ hưu (bổ sung 10/12/2026)

Tiến trình này lấy từ sơ đồ hợp nhất (Hình 15, DFD mức 2 của 9.0: 4 tiến trình con, 5 kho). **Không viết mã mới**: toàn bộ đã có trong `edu_hr` (`models/departure.py`, `status_log.py`, `res_users.py`, `scope_auto.py`). Tác nhân duy nhất là **Admin kiêm Phụ trách nhân sự** (quyết định Q16, Thiện chốt 10/12/2026); tài liệu thiết kế tổng thể D6 đổi tên thành "Lệnh điều chuyển, kiêm nhiệm và nghỉ việc".

```mermaid
flowchart LR
    AD["Admin kiêm Phụ trách"]
    P91(("9.1 Nhập lệnh và<br/>kiểm tra điều kiện"))
    P92(("9.2 Xác nhận<br/>hoặc hủy lệnh"))
    P93(("9.3 Áp dụng khi đến<br/>ngày hiệu lực"))
    P94(("9.4 Vô hiệu hóa<br/>tài khoản"))

    D1[("D1 Tài khoản và phân quyền")]
    D3[("D3 Hồ sơ nhân sự")]
    D4[("D4 Quá trình nhân sự")]
    D5[("D5 Quyết định và file đính kèm")]
    D6[("D6 Lệnh điều chuyển, kiêm nhiệm, nghỉ việc")]

    AD -- "lệnh nghỉ việc, nghỉ hưu, quyết định, file đính kèm" --> P91
    D3 -- "hồ sơ, trạng thái làm việc" --> P91
    D1 -- "tài khoản liên kết" --> P91
    P91 -- "kết quả kiểm tra" --> AD
    P91 -- "lệnh nháp" --> D6
    P91 -- "quyết định, file" --> D5
    AD -- "xác nhận hoặc hủy lệnh" --> P92
    D6 -- "lệnh nháp" --> P92
    P92 -- "lệnh chờ hiệu lực hoặc đã hủy" --> D6
    D6 -- "lệnh đến ngày hiệu lực" --> P93
    P93 -- "đã nghỉ việc hoặc đã nghỉ hưu, nhật ký thay đổi" --> D3
    P93 -- "lịch sử trạng thái" --> D4
    P93 -- "đánh dấu đã áp dụng" --> D6
    P93 -- "yêu cầu vô hiệu hóa tài khoản" --> P94
    D1 -- "vai trò, tài khoản đang hoạt động" --> P94
    P94 -- "tài khoản Disable" --> D1
    P94 -- "tài khoản đã khóa" --> D6
    P94 -- "cảnh báo nếu không khóa được" --> AD
```

Đối chiếu với mã nguồn (kiểm 10/12/2026, `edu_hr` 19.0.2.13.0):

| Tiến trình | Nơi trong mã | Kết quả đối chiếu |
| --- | --- | --- |
| 9.1 Nhập lệnh, kiểm tra điều kiện | `departure.py`: `_check_administrator` (dòng 68), `create` (dòng 77) chỉ nhận trường trong whitelist và ép trạng thái Nháp | Khớp. **Lệch nhẹ:** việc kiểm tra điều kiện (`_check_target`, dòng 151) chạy ở bước xác nhận (dòng 176) và khi áp dụng (dòng 214), không chạy lúc tạo nháp, nên "kết quả kiểm tra" đến Admin muộn hơn hình vẽ |
| 9.2 Xác nhận hoặc hủy | `action_confirm` (dòng 168), `action_cancel` | Khớp. Nếu ngày hiệu lực ≤ hôm nay (giờ Bangkok) thì áp dụng ngay trong cùng giao dịch, không qua trạng thái chờ |
| 9.3 Áp dụng khi đến ngày | `_apply_due` (dòng 210) và cron 5 phút có savepoint, dấu lỗi theo ngày (dòng 267-296); ghi `departure_*`, lưu trữ hồ sơ, `edu.hr.status.log` | Khớp D3, D4, D6. **Lệch:** `_archive_scope_grants` (dòng 235, Đợt I4) lưu trữ quyền theo phạm vi của tài khoản, luồng ghi này chưa có trên Hình 15 |
| 9.4 Vô hiệu hóa tài khoản | `_edu_set_account_state('disable', strict=False)` (dòng 227); kết quả lưu ở `account_note` (dòng 238) | Khớp "tài khoản đã khóa → D6". **Lệch:** "cảnh báo nếu không khóa được → Admin" là `_report_skipped_account_lock` (dòng 252): ghi nhật ký và ghi chú trên hồ sơ, không có thông báo hay việc cần làm cho Admin; lệnh vẫn được áp dụng |

**Cửa vào thứ hai: sửa trực tiếp trạng thái công tác trên hồ sơ** ([hr_employee.py:382-396](../../dev_addons/edu_hr/models/hr_employee.py)). Khi người dùng đổi `work_status` sang Đã nghỉ việc hoặc Đã nghỉ hưu trên hồ sơ, hệ thống đi vào cùng đường 9.1 → 9.4 qua `_edu_confirm_profile_departure`. Kết quả kiểm bằng test tạm trên DB thử (10/12/2026; test đã xóa, không đổi mã):

| Người thực hiện | Hồ sơ | Kết quả |
| --- | --- | --- |
| Admin kiêm Phụ trách | có hoặc không có tài khoản | Tạo và xác nhận một lệnh (đúng cửa chính; đã có test `test_admin_status_save_creates_one_applied_departure`) |
| Nhóm Phụ trách nhưng không phải quản trị hệ thống | **đã có tài khoản** | Bị chặn: "Dùng Quyết định nghỉ việc và nghỉ hưu để cập nhật hồ sơ đã có tài khoản" |
| Nhóm Phụ trách nhưng không phải quản trị hệ thống | **chưa có tài khoản**, ngày hiệu lực ≤ hôm nay, có lý do | **Không bị chặn.** Hồ sơ chuyển Đã nghỉ việc, bị lưu trữ, hệ thống tự ghi một lệnh ở trạng thái Đã áp dụng với người ghi là người đó, không có người xác nhận (`confirmed_by` trống) |
| như trên | chưa có tài khoản, ngày hiệu lực trong tương lai | Bị chặn: "Dùng Quyết định nghỉ việc và nghỉ hưu để đặt ngày hiệu lực trong tương lai" |
| như trên | chưa có tài khoản, thiếu ngày hiệu lực | Bị chặn: bắt buộc có ngày hiệu lực |
| như trên | tạo hồ sơ mới ngay ở trạng thái Đã nghỉ việc | Cho phép (kết quả trả về `resigned`) |

Kết luận (trước khi sửa): cửa này **không chặn đúng Admin kiêm Phụ trách như cửa chính** đối với hồ sơ chưa có tài khoản.

**Đã đóng cửa (Thiện duyệt 10/12/2026, commit riêng của `edu_hr`):** chuyển sang Đã nghỉ việc/Đã nghỉ hưu bằng cách sửa `work_status` trên hồ sơ, tạo mới hồ sơ ở trạng thái đó, hoặc nhập Excel chỉ dành cho **Admin kiêm Phụ trách** (`_edu_require_departure_admin` trong `hr_employee.py`; kiểm thêm ở `wizard/import_wizard.py` ngay bước xem trước). Người chỉ thuộc nhóm Phụ trách phải đi qua Quyết định nghỉ việc/nghỉ hưu và chờ Admin xác nhận. Bảng trên là kết quả **trước** khi sửa; sau khi sửa, hai ca ghi "Không bị chặn" và "Cho phép" (hồ sơ chưa có tài khoản; tạo mới ở trạng thái nghỉ việc) đều bị chặn với người không phải Admin, còn Admin vẫn đi đúng cửa chính. Test: `edu_hr/tests/test_departure_door.py` (12 test).

**Nhập Excel (Thiện chốt 10/12/2026):** nhập Excel nhân sự có cột trạng thái công tác Đã nghỉ việc hoặc Đã nghỉ hưu **chỉ Admin kiêm Phụ trách** được thực hiện; người chỉ thuộc nhóm Phụ trách bị báo lỗi ngay ở bước xem trước (`wizard/import_wizard.py`) và phải đi qua Quyết định nghỉ việc/nghỉ hưu. Test: `test_import_staff.py::test_departure_status_by_excel_needs_admin`.

## 10. ERD phần mở rộng

ERD thêm 13 thực thể vào 28 thực thể giai đoạn 1; ba thực thể cũ được nối tới là NHAN\_SU, DON\_VI, TAI\_KHOAN (chỉ vẽ khóa). NCKH và KPIs không có tệp đính kèm, nên không có liên kết nào từ FILE\_DINH\_KEM tới 13 thực thể này (FILE\_DINH\_KEM giữ 6 liên kết đa hình của các loại quyết định).

```mermaid
erDiagram
    NHAN_SU {
        int id PK
        string ma_nhan_su UK
    }
    DON_VI {
        int id PK
        string ma_don_vi UK
    }
    TAI_KHOAN {
        int id PK
    }
    NAM_HOC {
        int id PK
        string ten UK "2025-2026"
        date ngay_bat_dau "mac dinh 22/08"
        date ngay_ket_thuc "mac dinh 15/07"
        string trang_thai "mo, khoa"
    }
    NHOM_HOAT_DONG_NCKH {
        int id PK
        string ten UK
        int thu_tu
    }
    LOAI_HOAT_DONG_NCKH {
        int id PK
        int nhom_id FK
        string ten
        float gio_chuan
        string don_vi_tinh "cong_trinh, tin_chi, lan, du_an"
        string cach_chia "chinh_chung, chia_deu, moi_nguoi"
        float ty_le_vai_chinh
        string nhan_vai_chinh "TGC, CN, CB"
        int nam_hoc_tu_id FK
        int nam_hoc_den_id FK "rong = con hieu luc"
        bool dang_dung
    }
    BAN_GHI_NCKH {
        int id PK
        int nam_hoc_id FK
        int loai_hoat_dong_id FK
        string ten
        float so_luong
        int tong_so_nguoi "gom nguoi ngoai truong"
        bool ghi_danh_hcmute
        string thong_tin_xuat_ban
        int nguoi_ke_khai_id FK
        string trang_thai "nhap, cho_duyet, tra_lai, da_duyet"
        string ly_do_tra_lai
        int nguoi_duyet_id FK
        datetime ngay_duyet
    }
    THAM_GIA_NCKH {
        int id PK
        int ban_ghi_id FK
        int nhan_su_id FK
        string vai_tro "chinh, thanh_vien"
        float gio_tinh
        float gio_dieu_chinh
        string ly_do_dieu_chinh
        float gio_duoc_tinh
    }
    TONG_HOP_NCKH_NAM {
        int id PK
        int nhan_su_id FK
        int nam_hoc_id FK
        float dinh_muc
        float ty_le_mien_giam
        string ly_do_mien_giam
        float ty_le_kiem_nhiem
        float dinh_muc_thuc_tinh
        float gio_du_nam_truoc
        float tong_gio_thuc_hien
        float ket_qua
        string danh_gia "hoan_thanh, khong_hoan_thanh"
    }
    BO_TIEU_CHI {
        int id PK
        string ten
        string nhom_ap_dung "giang_vien, chuyen_vien"
        string trang_thai "nhap, ban_hanh, ngung"
    }
    TIEU_CHI {
        int id PK
        int bo_tieu_chi_id FK
        string ma
        string ten
        float trong_so
        string kieu_do "so_luong, phan_tram, gio, dat_khong_dat"
        string don_vi_do
        float chi_tieu
        string nguon "nhap_tay, gio_nckh"
        int thu_tu
    }
    THANG_XEP_LOAI {
        int id PK
        int bo_tieu_chi_id FK
        string ten_muc
        float diem_tu
        float diem_den
    }
    KY_DANH_GIA {
        int id PK
        int nam_hoc_id FK
        string ten
        date han_tu_danh_gia
        date han_don_vi_danh_gia
        string trang_thai "nhap, dang_danh_gia, da_khoa"
    }
    PHIEU_KPI {
        int id PK
        int ky_id FK
        int nhan_su_id FK
        string nhom "giang_vien, chuyen_vien"
        int bo_tieu_chi_id FK
        int don_vi_id FK "chup luc sinh phieu"
        string trang_thai "dang_thuc_hien, da_gui, tra_lai, da_danh_gia, da_khoa"
        float diem_tu_danh_gia
        float diem_don_vi
        float diem_cuoi
        string xep_loai
        string nhan_xet
        int nguoi_danh_gia_id FK
        datetime ngay_danh_gia
    }
    DONG_PHIEU_KPI {
        int id PK
        int phieu_id FK
        int tieu_chi_id FK
        string ten_tieu_chi "ban sao"
        float trong_so "ban sao"
        float chi_tieu "ban sao"
        float ket_qua_tu_khai
        float ket_qua_xac_nhan
        float ket_qua_ghi_de
        string ly_do_ghi_de
        float diem_tu_khai
        float diem_xac_nhan
    }
    DONG_PHIEU_NCKH {
        int id PK
        int dong_phieu_id FK
        int tham_gia_id FK
        float so_gio "chup khi khoa ky"
    }

    NHOM_HOAT_DONG_NCKH ||--o{ LOAI_HOAT_DONG_NCKH : "gom"
    NAM_HOC ||--o{ LOAI_HOAT_DONG_NCKH : "hieu luc tu"
    NAM_HOC ||--o{ BAN_GHI_NCKH : "thuoc"
    LOAI_HOAT_DONG_NCKH ||--o{ BAN_GHI_NCKH : "phan loai"
    NHAN_SU ||--o{ BAN_GHI_NCKH : "ke khai"
    TAI_KHOAN |o--o{ BAN_GHI_NCKH : "duyet"
    BAN_GHI_NCKH ||--|{ THAM_GIA_NCKH : "co"
    NHAN_SU ||--o{ THAM_GIA_NCKH : "tham gia"
    NHAN_SU ||--o{ TONG_HOP_NCKH_NAM : "co"
    NAM_HOC ||--o{ TONG_HOP_NCKH_NAM : "theo"
    BO_TIEU_CHI ||--|{ TIEU_CHI : "gom"
    BO_TIEU_CHI ||--o{ THANG_XEP_LOAI : "xep loai"
    NAM_HOC ||--o| KY_DANH_GIA : "co"
    KY_DANH_GIA ||--o{ PHIEU_KPI : "sinh"
    NHAN_SU ||--o{ PHIEU_KPI : "duoc danh gia"
    BO_TIEU_CHI ||--o{ PHIEU_KPI : "ap dung"
    DON_VI ||--o{ PHIEU_KPI : "don vi danh gia"
    TAI_KHOAN |o--o{ PHIEU_KPI : "danh gia"
    PHIEU_KPI ||--|{ DONG_PHIEU_KPI : "gom"
    TIEU_CHI ||--o{ DONG_PHIEU_KPI : "sao tu"
    DONG_PHIEU_KPI ||--o{ DONG_PHIEU_NCKH : "lay gio"
    THAM_GIA_NCKH ||--o{ DONG_PHIEU_NCKH : "duoc tinh"
```

Nhãn quan hệ và ghi chú trong hình viết không dấu để Mermaid hiển thị ổn định; khi đưa vào file Word có thể thêm dấu như hình 12 hiện có. Trường phụ như ghi chú, người tạo, ngày tạo (Odoo tự có) không vẽ.

## 11. Lược đồ quan hệ (RD)

RD chuyển 13 thực thể mới thành bảng, cùng quy ước với mục 8 tài liệu hiện có: khóa chính `id`, NULL được nghĩa là có thể rỗng. Cột cuối là model Odoo dự kiến.

| Bảng | Khóa ngoại | Ràng buộc | Model Odoo |
| --- | --- | --- | --- |
| NAM\_HOC | không có | ten NOT NULL, UNIQUE; ngay\_ket\_thuc > ngay\_bat\_dau; hai năm học không chồng ngày | `edu.hr.academic.year` |
| NHOM\_HOAT\_DONG\_NCKH | không có | ten NOT NULL, UNIQUE (không phân biệt hoa/thường, như danh mục hiện có) | `edu.hr.research.group` |
| LOAI\_HOAT\_DONG\_NCKH | nhom\_id → NHOM\_HOAT\_DONG\_NCKH (NOT NULL); nam\_hoc\_tu\_id, nam\_hoc\_den\_id → NAM\_HOC (NULL được) | ten NOT NULL; gio\_chuan ≥ 0; 0 ≤ ty\_le\_vai\_chinh ≤ 1; cach\_chia thuộc 3 giá trị; UNIQUE (nhom\_id, ten, nam\_hoc\_tu\_id) | `edu.hr.research.activity` |
| BAN\_GHI\_NCKH | nam\_hoc\_id → NAM\_HOC, loai\_hoat\_dong\_id → LOAI\_HOAT\_DONG\_NCKH, nguoi\_ke\_khai\_id → NHAN\_SU (NOT NULL); nguoi\_duyet\_id → TAI\_KHOAN (NULL được) | ten NOT NULL; so\_luong > 0; tong\_so\_nguoi ≥ số dòng THAM\_GIA\_NCKH; trang\_thai thuộc 4 giá trị; tra\_lai bắt buộc ly\_do\_tra\_lai; da\_duyet bắt buộc nguoi\_duyet\_id, ngay\_duyet | `edu.hr.research.record` |
| THAM\_GIA\_NCKH | ban\_ghi\_id → BAN\_GHI\_NCKH (ON DELETE CASCADE), nhan\_su\_id → NHAN\_SU (NOT NULL) | UNIQUE (ban\_ghi\_id, nhan\_su\_id); vai\_tro thuộc 2 giá trị; gio\_dieu\_chinh có giá trị thì bắt buộc ly\_do\_dieu\_chinh; cách chia chính + chung cần ít nhất 1 vai chính | `edu.hr.research.participant` |
| TONG\_HOP\_NCKH\_NAM | nhan\_su\_id → NHAN\_SU, nam\_hoc\_id → NAM\_HOC (NOT NULL) | UNIQUE (nhan\_su\_id, nam\_hoc\_id); 0 ≤ ty\_le\_mien\_giam ≤ 1; tong\_gio\_thuc\_hien, dinh\_muc\_thuc\_tinh, ket\_qua, danh\_gia là cột tính (lưu) | `edu.hr.research.summary` |
| BO\_TIEU\_CHI | không có | ten NOT NULL; nhom\_ap\_dung thuộc 2 giá trị; ban\_hanh yêu cầu tổng trong\_so của TIEU\_CHI = 100; bộ đã dùng trong kỳ không sửa tiêu chí | `edu.hr.kpi.template` |
| TIEU\_CHI | bo\_tieu\_chi\_id → BO\_TIEU\_CHI (ON DELETE CASCADE) | ten NOT NULL; trong\_so > 0; chi\_tieu > 0 trừ kieu\_do = dat\_khong\_dat; nguon = gio\_nckh thì kieu\_do = gio; UNIQUE (bo\_tieu\_chi\_id, ma) | `edu.hr.kpi.criterion` |
| THANG\_XEP\_LOAI | bo\_tieu\_chi\_id → BO\_TIEU\_CHI (ON DELETE CASCADE) | 0 ≤ diem\_tu ≤ diem\_den ≤ 100; các mức trong một bộ không chồng khoảng | `edu.hr.kpi.rating` |
| KY\_DANH\_GIA | nam\_hoc\_id → NAM\_HOC (NOT NULL) | UNIQUE (nam\_hoc\_id) vì mỗi năm học một kỳ; trang\_thai thuộc 3 giá trị; da\_khoa thì mọi phiếu chỉ đọc | `edu.hr.kpi.period` |
| PHIEU\_KPI | ky\_id → KY\_DANH\_GIA, nhan\_su\_id → NHAN\_SU, bo\_tieu\_chi\_id → BO\_TIEU\_CHI (NOT NULL); don\_vi\_id → DON\_VI, nguoi\_danh\_gia\_id → TAI\_KHOAN (NULL được) | UNIQUE (ky\_id, nhan\_su\_id, nhom); nhom phải khớp cờ la\_giang\_vien / la\_chuyen\_vien của NHAN\_SU và nhom\_ap\_dung của bộ; 0 ≤ điểm ≤ 100 | `edu.hr.kpi.sheet` |
| DONG\_PHIEU\_KPI | phieu\_id → PHIEU\_KPI (ON DELETE CASCADE), tieu\_chi\_id → TIEU\_CHI (NULL được, giữ bản sao) | UNIQUE (phieu\_id, tieu\_chi\_id); ket\_qua ≥ 0; ket\_qua\_ghi\_de có giá trị thì bắt buộc ly\_do\_ghi\_de | `edu.hr.kpi.sheet.line` |
| DONG\_PHIEU\_NCKH | dong\_phieu\_id → DONG\_PHIEU\_KPI (ON DELETE CASCADE), tham\_gia\_id → THAM\_GIA\_NCKH (RESTRICT) | UNIQUE (dong\_phieu\_id, tham\_gia\_id); chỉ sinh khi khóa kỳ | `edu.hr.kpi.line.research` |

**Chuẩn hóa.** Dạng chuẩn 1: người tham gia và dòng phiếu tách bảng riêng. Dạng chuẩn 2: mọi bảng dùng khóa đơn `id`. Dạng chuẩn 3: loại hoạt động, nhóm, năm học tách danh mục. **Điểm chấp nhận có chủ đích:** DONG\_PHIEU\_KPI sao lại tên, trọng số, chỉ tiêu và PHIEU\_KPI chụp don\_vi\_id, để sửa bộ tiêu chí hoặc điều chuyển sau này không làm đổi phiếu đã lập; gio\_duoc\_tinh, tong\_gio\_thuc\_hien, điểm là cột tính được lưu để lọc và báo cáo nhanh.

**Chỉ mục.** Mọi khóa ngoại; BAN\_GHI\_NCKH (nam\_hoc\_id, trang\_thai); THAM\_GIA\_NCKH (nhan\_su\_id); PHIEU\_KPI (ky\_id, don\_vi\_id, trang\_thai).

## 12. Kế hoạch theo ngày, nghiệm thu và kiểm thử

Mỗi ngày kết thúc bằng một pull request lên nhánh mới từ `hoan-thien-edu-hr`; test viết trước, chạy trên DB tạm `edu_hr_test*` bằng `run_edu_hr_tests.ps1 -Bridge`; cập nhật `STATUS.md`. Chỉ ngày 9 chạm vào `odoo_education`.

| Ngày | Việc | Nghiệm thu | Kiểm thử tự động |
| --- | --- | --- | --- |
| 1 – Thứ Năm 10/12 | Khung 2 module; NAM\_HOC; registry tab + `_edu_extra_tabs()` trong `edu_hr`; cập nhật tài liệu 07, 09 và thêm tài liệu 15 (bản này) vào `documentation/` | Trang cá nhân giữ đúng 3 tab khi chưa cài module mới; cài/gỡ module mới không lỗi | 815 test cũ đạt; test cài/gỡ; test ràng buộc năm học |
| 2 – Thứ Sáu 11/12 | D7, D8: nhóm, loại hoạt động, bản ghi, người tham gia, tính giờ 3 cách chia, trạng thái, ACL Admin, form backend | Kê khai và duyệt được bằng tài khoản Admin; giờ đúng công thức mục 4.2 | Test từng cách chia với số biên; chặn ghi `state` trực tiếp; bản ghi đã duyệt không sửa/xóa |
| 3 – Thứ Bảy 12/12 | Quyền theo phạm vi cho NCKH (Trưởng/Phó, Thư ký khoa không xóa, nhân sự); trả lại, điều chỉnh giờ, nhật ký; tổng hợp năm học | Trưởng khoa A không thấy khoa B; Thư ký khoa không xóa được; không tự duyệt | Ma trận quyền theo mẫu `test_scope_matrix.py`; RPC, `export_data`, tải tệp |
| 4 – Chủ Nhật 13/12 | Tab NCKH trên Trang cá nhân; màn hình NCKH theo phạm vi | Giảng viên và chuyên viên kê khai, gửi duyệt trên Trang cá nhân | Tour Trang cá nhân; test không tin `employee_id` từ client |
| 5 – Thứ Hai 14/12 | D9, D10: bộ tiêu chí, thang, kỳ, sinh phiếu, tính điểm, lấy giờ NCKH | Admin tạo kỳ và sinh phiếu đúng số người; người Cả hai có 2 phiếu | Test công thức mục 4.5; tổng trọng số = 100; người Tạm nghỉ không sinh phiếu |
| 6 – Thứ Ba 15/12 | Quy trình phiếu: tự đánh giá, đơn vị đánh giá, trả lại, khóa kỳ, chụp giờ NCKH; quyền theo phạm vi | Một kỳ thử đi hết 5 trạng thái phiếu; sửa NCKH sau khi khóa không đổi kết quả | Test trạng thái, không tự đánh giá, phiếu chỉ chủ phiếu, người đánh giá và Admin xem được |
| 7 – Thứ Tư 16/12 | Tab KPIs; màn hình đánh giá theo phạm vi; smart button trên hồ sơ | Nhân sự tự đánh giá, Trưởng/Phó và Thư ký khoa đánh giá trên giao diện | Tour tab KPIs |
| 8 – Thứ Năm 17/12 | Báo cáo thống kê cho Ban Giám hiệu, Admin, đơn vị; chạy toàn bộ test và test hiệu năng | Hiệu trưởng chỉ thấy số liệu tổng hợp | Toàn bộ bộ test đạt; test hiệu năng theo mẫu `test_performance_h7.py` |
| 9 – Thứ Sáu 18/12 | Diễn tập cài trên DB bản sao; sao lưu `odoo_education` + filestore và kiểm; khởi động lại cho phần `edu_hr`; `-i` hai module khi Thiện đồng ý | Chạy thật trên `odoo_education`, Trang cá nhân cũ không đổi | `backup_odoo_education.ps1 -RequireStopped -VerifyAttachments` đạt |
| 10 – Thứ Bảy 19/12 | Dự phòng; sửa lỗi nghiệm thu; tài liệu khóa luận; nếu còn thời gian: nhập Excel bản ghi NCKH | Thiện nghiệm thu trên giao diện |  |

**Nếu trễ**, cắt theo thứ tự: nhập Excel → báo cáo đơn vị (giữ báo cáo Ban Giám hiệu) → thang xếp loại → tổng hợp năm học (giữ tổng giờ, bỏ định mức). Không cắt kiểm thử phân quyền.

**Phân vai thực hiện:** mình viết mã và test, đẩy lên GitHub; Thiện kéo code về máy Windows, chạy script test, sao lưu và cài đặt, vì mình không truy cập được Odoo và PostgreSQL đang chạy.

## 13. Rủi ro

| Rủi ro | Mức | Biện pháp |
| --- | --- | --- |
| Sửa Trang cá nhân làm hỏng 3 tab đang dùng | Cao | Chỉ thêm registry, giữ nguyên dữ liệu cũ; tour `personal_tour.js` và `test_personal_*` phải đạt trước khi mở PR |
| Lộ dữ liệu qua quyền mới (phiếu KPI, hồ sơ nhạy cảm) | Cao | Không thêm nhóm, không thêm trường lên `hr.employee`; RPC whitelist; test đủ đường ORM/RPC/export/tải tệp |
| Không kịp 10 ngày | Cao | Danh sách cắt giảm ở mục 12; mỗi ngày một PR dùng được |
| Giờ chuẩn, định mức chưa có văn bản xác nhận | Trung bình | Toàn bộ là cấu hình; báo "thiếu cấu hình" thay vì tự cho 0 |
| Cài lên `odoo_education` lỗi | Cao | Diễn tập trên DB bản sao, sao lưu đã kiểm, Thiện đồng ý riêng; module mới gỡ được mà không ảnh hưởng `edu_hr` |
| Quyền theo phạm vi tự đổi theo điều chuyển (Đợt I4) giữa kỳ | Trung bình | Phiếu chụp đơn vị; người duyệt là người có quyền tại thời điểm thao tác |
| Trùng hoạt động do nhiều đồng tác giả cùng kê khai | Trung bình | Một bản ghi, nhiều người tham gia; cảnh báo khi tên + năm học + loại đã tồn tại |
| Dữ liệu cá nhân trong file tham khảo | Thấp | Không đưa file vào repo, không dùng dữ liệu trong file; test dùng dữ liệu giả |

## 14. Điểm còn chờ xác nhận

Không điểm nào dưới đây chặn việc bắt đầu ngày 1; phương án mặc định được dùng cho đến khi Thiện trả lời.

| Mã | Câu hỏi | Mặc định nếu chưa trả lời | Cần trước |
| --- | --- | --- | --- |
| X1 | Có được dùng danh sách nhóm/loại hoạt động, giờ chuẩn và tỷ lệ vai chính in trên tiêu đề cột của file làm dữ liệu khởi tạo không? | **Đã chốt 10/12: có**, dùng CSV 103 loại (Q15) | GĐ1 |
| X2 | Quy tắc giờ dư: được dùng tối đa bao nhiêu, có mức giờ tối thiểu phải phát sinh mới không, giờ bảo lưu sang năm sau tính thế nào | **Đã chốt 10/12 (Q18):** không bảo lưu | GĐ3 |
| X3 | Có trường hợp tổng giờ được nhân hệ số (ví dụ ×1,1) không? Nếu có, áp dụng cho ai | **Đã chốt 10/12 (Q19):** không có hệ số | GĐ3 |
| X4 | Chế độ làm việc (CĐLV) đã đăng ký và kiểm tra điều kiện CĐLV 2 có cần trong 10 ngày không | **Đã chốt 10/12 (Q20):** để sau, Admin nhập định mức | GĐ3 |
| X5 | Mã GitHub: Thiện bấm Connect GitHub để mình đẩy nhánh và mở pull request | **Đã chốt 10/12:** chỉ commit cục bộ khi Thiện bảo, chưa mở pull request | Không còn chặn |
| X6 | Tiêu chí KPI thật của hai nhóm (tên, trọng số, chỉ tiêu) và thang xếp loại | Admin nhập khi chạy thật; test dùng dữ liệu giả | GĐ4 |
