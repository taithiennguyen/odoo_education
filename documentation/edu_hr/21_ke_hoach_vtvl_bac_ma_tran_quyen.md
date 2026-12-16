# Kế hoạch: Vị trí việc làm (VTVL), bậc nghề nghiệp, tỷ lệ bậc và ma trận phân quyền (edu_hr) – bản v2

Viết cho: Thiện (chủ dự án, đồ án HCMUTE HR). Ngày: 15/12/2026. Bản v1 lập 14/12; bản này cập nhật theo yêu cầu v2 (`Yeu_cau_v2_VTVL_va_ma_tran_phan_quyen.md`) và các quyết định ngày 15/12.

**Trạng thái: KẾ HOẠCH CHỜ DUYỆT. Chưa viết mã, chưa sửa dữ liệu, chưa chạm `odoo_education`, chưa commit.** Mọi giai đoạn dưới đây cần Thiện duyệt riêng; mỗi giai đoạn xong thì dừng báo cáo. Nâng cấp `odoo_education` (`-u`) chỉ khi đủ ba điều kiện CLAUDE.md §2.3 (sao lưu DB + filestore, test trên DB tạm có `--db-filter`, Thiện đồng ý riêng từng lần).

## 0. Thay đổi so với v1

1. Rủi ro leo thang quyền qua Bổ nhiệm **đã xác nhận bằng mã** (`scoped_profile.py:49,51`), không còn "chưa xác minh".
2. Trần theo tổ hợp bậc (khoản 4) **chuyển từ hằng số mã sang dữ liệu** trong "bộ tỷ lệ có phiên bản" (Thiện yêu cầu không hard-code tỷ lệ).
3. Thêm từ yêu cầu v2: bảng chuyển xếp gợi ý bậc (A6), dashboard thống kê VTVL (A7), lịch sử vai trò + đồng bộ sơ đồ tổ chức (B4), khối "Xếp bậc" (A5, đã được duyệt), bước ánh xạ loại đơn vị → chức danh QL tách riêng (A1b), phương án rút gọn B-lite (B0).
4. Xung đột chức vụ: từ "chặn hai Trưởng chồng nhau" thành "cảnh báo + xác nhận thay thế trong một transaction"; ràng buộc ở máy chủ vẫn chống hai người cùng giữ chức vụ một người.
5. Số QĐ miễn nhiệm bắt buộc cho vai quản lý (v1 để tùy chọn).
6. **Bỏ N1** (KPI Trưởng/Phó khoa: chọn phương án (a), không sửa). **N2 chỉ còn một lượt test xác minh**, chưa sửa nghiệp vụ.
7. Phụ lục II mục I.2, I.3 và chú thích 2 cho thêm ba quy tắc dữ liệu (mục 4).
8. Ước lượng buổi và đánh giá khả thi 19/12 viết lại (mục 9).

## 1. Quyết định đã chốt

| Mục | Quyết định |
|---|---|
| Câu 1 | Không thay cờ Giảng viên/Chuyên viên bằng VTVL; giữ hai cờ. Lệch cờ chỉ cảnh báo |
| Câu 2 | Bảng chuyển xếp cấu hình được gợi ý bậc, Admin xác nhận, không tự gán. Nguồn chính của bậc là danh sách viên chức chuyển xếp 11/2026 (nhập Excel). Chức vụ quản lý không quyết định bậc. **⚠ CẦN CHỈNH (15/12/2026):** vế "nguồn chính là danh sách chuyển xếp 11/2026 (nhập Excel)" **không còn đúng**: trường chưa có danh sách này. VTVL và bậc nhập qua hồ sơ (A2) hoặc hai cột "Mã VTVL" và "Bậc" trong Excel nhập nhân sự (A3); **A6 chưa làm**. File yêu cầu gốc của Thiện (mục 2, câu 2) chưa sửa, chỉ đánh dấu ở đây |
| Câu 4 | Chưa có biên chế thật: dùng bảng minh họa (Phụ lục A), nhãn "MINH HỌA, KHÔNG PHẢI BIÊN CHẾ ĐƯỢC DUYỆT". Không lấy số người đang có thay biên chế |
| Câu 5 | Vượt tỷ lệ: báo đỏ, không chặn; có tham số bật chặn |
| Câu 7 | Có: giai đoạn A5, khối "Xếp bậc" có số QĐ, thành khối thứ 9; cập nhật tài liệu liên quan |
| Câu 12 | Chỉ Admin kiêm Phụ trách được tick vai trò |
| Câu 14 | Hiệu trưởng/Phó xem chỉ đọc hồ sơ toàn trường (đã có theo doc 11); KPI/NCKH chỉ tổng hợp |
| Câu 15 | Chọn (a): chỉ cần số liệu cấp khoa/viện, đã đạt nhờ `faculty_id`. **Không làm N1** |
| Câu 16 | Chỉ một lượt test xác minh trên DB thử; câu nghĩa vụ giờ NCKH của chuyên viên hỏi trường |
| Câu 21 | Làm trước 19/12 theo mức khả thi (mục 9); mọi `-u` cần sao lưu và đồng ý riêng |
| Câu 23 | Chưa có chỉ tiêu thật (dùng Phụ lục A); danh sách bộ môn thiếu của 4 khoa vẫn xin trường |
| Mặc định v1 giữ nguyên | Câu 3 (không bắt buộc nhập VTVL/bậc khi lưu; đã chọn VTVL có bậc thì phải chọn bậc), 6 (~~chỉ lưu link khung~~ **đã đổi 15/12/2026: không lưu link bản mô tả công việc**), 8 (Chức vụ lỗi nếu ngoài danh mục; Mã VTVL/Bậc chặt; danh sách mở khác cảnh báo), 9 (nhãn phiên bản "PL II v9 dự thảo", nạp lại không mất lịch sử), 10 (bảng vai trò mới, Admin ghi), 11 (Trưởng 1 người; Phó nhiều, cảnh báo khi > 2), 13 (bắt buộc QĐ + ngày hiệu lực cho vai quản lý; cờ GV/CV chỉ ghi nhật ký), 17, 18 (Excel không có cột vai), 19 (admin/HR rộng: lưu vai, quyền "tạm treo"), 20 (AAA ánh xạ vào cái có sẵn), 22 (tên "Vai trò nhân sự", "Vị trí việc làm (VTVL)") |
| H1 | "Chức danh nghề nghiệp" lấy từ `hr.job` có sẵn, không tạo trường mới |
| H2 | Tick: ghi ngay sau form xác nhận; dòng vàng đến khi tải lại hoặc bấm "Xong"; có nút **Hoàn tác** |
| H3 | Khi thay thế, người cũ kết thúc ở `ngày hiệu lực mới − 1` |
| H5 | Số QĐ miễn nhiệm bắt buộc |
| H7 | Tick vai tự tạo một dòng Bổ nhiệm **chỉ đọc**, liên kết `assignment_id` |
| H10 | Dữ liệu 2027–2031 là "kế hoạch/dự thảo" đến khi trường ban hành; 2026 là thực trạng |
| H11 | Báo cáo chỉ đỏ khi **vượt trần**; thiếu so với mức tối thiểu chỉ ghi nhận |
| H12 | Điểm kiểm tỷ lệ: tạo hồ sơ (form, Excel), điều chuyển đến, đổi bậc (không có phân hệ tuyển dụng) |
| H15 | Văn phòng Đảng ủy (loại Phòng, QL38/QL48) dùng chính sách quyền vai Trưởng/Phó Phòng |
| H16 | Chỉ Admin kiêm Phụ trách xem dashboard thống kê VTVL |
| H17 | Ma trận có chip kiêm nhiệm chỉ đọc |
| H0 | **Tạm** làm tròn xuống chỉ tiêu; đặt thành tham số cấu hình (`edu_hr.quota_rounding`), báo cáo ghi rõ **"chưa xác nhận"** |
| H4 | **Tạm** cho nhiều Thư ký một khoa, cảnh báo khi quá 2 (tham số cấu hình), ghi rõ **chờ trường xác nhận** |
| H9 | Căn cứ pháp lý lưu chữ tự do theo Phụ lục II của trường: "khoản 2 Điều 22 NĐ 232/2026/NĐ-CP", nhãn **"chưa xác minh với văn bản chính thức"** (bài báo ghi Điều 18) |
| H8 | Trường chưa có danh sách chuyển xếp 11/2026 ⇒ **chưa làm A6**. Khi trường có, mẫu cột đề xuất: Mã nhân sự, Họ tên (không bắt buộc), Mã VTVL, Bậc, Nhóm lương hoặc hạng cũ (không bắt buộc), Số QĐ chuyển xếp, Ngày hiệu lực, Ghi chú; **không** chứa chức vụ quản lý, CCCD, tài khoản ngân hàng, mã số thuế. Chưa làm gì với mẫu này lúc này |
| H18 | Thiện điền (hạn nào, cần demo gì cho thầy) |
| H6 | Hoãn đến lúc bắt đầu B1; hiện nghiêng về P3 |
| Phương thức (15/12) | Phát triển và test **chỉ trên DB thử `edu_hr_test*`**; dữ liệu giả chỉ ở DB thử; không chạm `odoo_education`, không `-u` nó. Mục tiêu demo trên hệ thống hiện tại (`odoo_education`) **sau khi A1 + B-lite xong và test xanh**; việc nâng cấp do Thiện tự thực hiện kèm sao lưu và đồng ý riêng; khi đến lúc tôi đưa các bước nâng cấp, sao lưu, rollback cụ thể (chưa làm lúc này) |
| Thứ tự (15/12) | **A1 + B-lite** (phương án O-C). Phần dư dùng cho spike A2 và CSV 25 bảng tỷ lệ kèm kiểm tự động, **sau khi Thiện duyệt từng phần**. Bắt đầu: (1) dữ liệu giả, (2) A1; xong A1 thì dừng báo cáo, chờ duyệt rồi mới sang A1b và B-lite. Mỗi commit tách riêng, chỉ commit local; doc 21 chưa commit |

## 2. Đã đọc gì, hạn chế

- Bốn file gốc: ba PDF ở `D:\Khóa luận tốt nghiệp\` (PL1, PL2 v9, file Link), `Danhmucdonvi.xlsx` ở `C:\Users\LENOVO\Downloads\`. PDF đọc bằng `pdftotext -table -enc UTF-8` (chế độ mặc định mất dấu).
- Mã `edu_hr` (security, scope_grant, scope_auto, scoped_profile, concurrent, transfer, process, catalog, hr_employee, hr_version, work_timeline, import_utils, import_wizard, res_users, grant_user_wizard, organization_chart), `edu_hr_research`, `edu_hr_kpi`, STATUS.md, doc 11/13.
- **Hạn chế:** chưa chạy test hay Odoo; chưa kiểm hết 25 bảng tỷ lệ bằng máy (làm ở A4); **chưa xem hai bản vẽ mẫu** (Thiện sẽ gửi, đối chiếu mục 5.1 khi có); **chưa xác minh với văn bản chính thức** của Nghị định 232/2026/NĐ-CP (tìm web bị dừng).

## 3. Hiện trạng (đã kiểm trong mã)

| Mục | Hiện trạng | Nguồn |
|---|---|---|
| Nhóm quyền | `group_edu_hr_lecturer`, `group_edu_hr_staff`, `group_edu_hr_manager` (implied `hr.group_hr_user`), `group_edu_hr_scoped_user` (chỉ hiện menu, đồng bộ theo quyền phạm vi) | `security/edu_hr_security.xml:21-49`; `scope_grant.py:173-182` |
| "Phụ trách nhân sự" | = quản trị hệ thống + nhóm Phụ trách | `res_users.py:219-225` |
| ACL | `edu.hr.scope.grant` chỉ `base.group_system`; model quá trình/danh mục do `group_edu_hr_manager`; record rule chỉ theo công ty | `ir.model.access.csv:27` |
| Quyền theo phạm vi | `edu.hr.scope.grant`: 21 khóa vai (2 BGH + 9 loại đơn vị × Trưởng/Phó + Thư ký khoa). Bắt buộc `user_id`; **cấm** cấp cho admin/`hr.group_hr_user` (quyền "tạm treo"). Không có ràng buộc một người đứng đầu | `scope_grant.py:7-34,148-171` |
| Phạm vi đơn vị | Khoa/Viện (và Thư ký) gồm bộ môn trực thuộc; vai còn lại chỉ chính đơn vị | `scoped_profile.py:178-188` |
| Quá trình Trưởng/Phó được nhập | 6 loại **gồm Bổ nhiệm**, không có Kỷ luật; BGH: Bổ nhiệm, Khen thưởng, Kỷ luật | `scoped_profile.py:49,51` |
| Kiêm nhiệm | `edu.hr.concurrent.post`: chỉ giảng viên; bắt đầu → bật `is_staff` + nhóm Chuyên viên (Q2); không tự cấp quyền | `concurrent.py` |
| Chức vụ | `edu.hr.position`: `name`, `sequence`, `active`, `permission_hint`. Không có mã QLxx. **23 bản ghi, cả 23 đều có gợi ý quyền gán được** (2 BGH, 10 Trưởng, 10 Phó, 1 Thư ký) | `catalog.py:112-126`; `edu_hr_data.xml` |
| Cờ GV/CV | `is_lecturer`, `is_staff`, ràng buộc ≥1 cờ | `hr_employee.py:63-67,139-145` |
| Chức vụ trên hồ sơ | `hr.employee.position_id` toàn cục, **đồng bộ hai chiều với chữ `position_title`** (`catalog.py:129-143`); điều chuyển "Lên chức vụ" ghi trường này (`transfer.py:399`); sơ đồ tổ chức đọc nó (`organization_chart.py:71,78`); Excel ánh xạ chữ → danh mục và **tạo mục mới** (`import_wizard.py:45`) | như ghi |
| Bổ nhiệm | `edu.hr.appointment`: đơn vị, chức vụ, từ/đến, số QĐ bắt buộc, tệp | `process.py:192-211` |
| Quá trình công tác | Dựng từ `hr.version` + kiêm nhiệm + giai đoạn trước; hiển thị đơn vị, chức danh | `work_timeline.py:14-75` |
| Nhập Excel | 33 cột; không có VTVL/bậc/vai trò. Danh sách mở: dân tộc, tôn giáo, học vị, học hàm, loại GV, chức vụ, chức danh (`hr.job` tự tạo), ngân hàng | `import_utils.py:26-62`; `import_wizard.py:39-46` |
| KPI | Phiếu chụp `department_id` = đơn vị chính lúc sinh phiếu; báo cáo toàn trường gộp theo `department_id.faculty_id`; phiếu của người giữ quyền phạm vi chỉ Admin xem/đánh giá | `kpi_sheet.py:136`; `kpi_report.py:96,182`; `kpi_service.py:63-67` |
| NCKH | `department_id` tính từ đơn vị chính, chụp khi khóa năm học; tab NCKH hiện cho mọi nhân sự có tài khoản; người tham gia không lọc `is_lecturer`; chỉ nút Admin "tạo dòng còn thiếu" lọc giảng viên | `research_summary.py:79-82,189`; `personal_tab.py`; `research_service.py:~420` |
| "Lên chức vụ" không có đơn vị đích | `unit = department_from or đơn vị chính`; `_role_for` chỉ nhìn gợi ý + loại đơn vị ⇒ chức vụ "Trưởng khoa" tại Bộ môn sinh vai `head_subject` (đọc mã, chưa chạy) | `scope_auto.py:70-88,264-268` |

## 4. Đối chiếu tài liệu gốc

| # | Điểm | Kết luận |
|---|---|---|
| 1 | 56 VTVL = 22 QL + 8 CM + 26 HT | Khớp PL1 và file Link |
| 2 | Tên QL31–QL39 | Cột "Tên VTVL" là một câu chung; tên riêng nằm ở "Chức danh tại Trường" ⇒ cần hai trường |
| 3 | Hai loại số liệu | (a) Tỷ lệ cụ thể từng bậc/năm (Biểu 1–2) là dữ liệu; (b) trần theo tổ hợp bậc (khoản 4 Mục I, 5 tổ hợp) là quy tắc, **cũng lưu thành dữ liệu** |
| 4 | Phụ lục II mục I.2 | Tỷ lệ tính trên biên chế phân bổ cho từng VTVL, **gồm cả người giữ chức vụ quản lý và không giữ** ⇒ mỗi người đếm một lần theo VTVL CM/HT |
| 5 | Mục I.3.a, I.3.c | Tỷ lệ tối đa là giới hạn trên; tỷ lệ tối thiểu "không phải yêu cầu phải tuyển dụng hoặc bố trí đủ" ⇒ báo cáo chỉ đỏ khi vượt trần |
| 6 | Chú thích 2 (Biểu 1–2) | Tỷ lệ 2027–2031 làm tròn theo **bội số 5%** và tổng 100% ⇒ kiểm tra dữ liệu |
| 7 | Chú thích 1 | Cột 2026 là thực trạng theo danh sách viên chức tháng 11/2026, chuyển xếp theo khoản 2 Điều 22 NĐ 232/2026/NĐ-CP, "không phải tỷ lệ phê duyệt" |
| 8 | Căn cứ pháp lý trong PL2 | NĐ 232/2026/NĐ-CP ngày 26/6/2026: khoản 3 Điều 10 (tỷ lệ theo bậc), khoản 4 Điều 10 (VTVL một bậc không xác định cơ cấu), khoản 2 Điều 22 (chuyển xếp). Bài báo ghi khoản 2 Điều 18: **chưa xác minh bên nào đúng** |
| 9 | Mục III | PL2 nhắc "Mục III" thuyết minh số lượng nhưng file 5 trang không có ⇒ xin file đầy đủ |
| 10 | 25 VTVL có bảng (8 CM + 17 HT) | Khớp. Không áp dụng: HT26, 30, 31, 32, 35, 55, 57, 58, 59 |
| 11 | Cột 2026 suy ra số người | HT49 1/33/1 trên 35; HT50 0/6/1 trên 7; HT61 4/1/6 trên 11 ⇒ ca nghiệm thu |
| 12 | Phụ lục I/II là dự thảo | Số/ngày quyết định bỏ trống, "v9" ⇒ nhãn phiên bản, nạp lại được |
| 13 | Link mô tả | File Link có mẫu `https://link.hcmute.edu.vn/vtvl-<mã viết thường>` (56/56). **Không lưu link bản mô tả công việc, theo quyết định của chủ dự án (15/12/2026):** bỏ khỏi model, view, CSV, dữ liệu nạp, công cụ đối chiếu và test; file Link chỉ còn dùng để đối chiếu mã, chức danh, bậc |
| 14 | Excel 90 đơn vị | Khớp (1 Trường, 1 BGH, 12 Khoa, 3 Viện, 13 Phòng, 1 Trạm Y tế, 2 Ban, 13 Trung tâm, 1 Phân hiệu, 1 Tạp chí, 42 Bộ môn). Thiếu bộ môn của Khoa Hóa học và Khoa học Sự sống, Khoa học Ứng dụng, Ngoại ngữ, Đào tạo Tiên tiến; sheet "Hướng dẫn" thiếu loại Phân hiệu, Tạp chí |

## 5. Đối chiếu yêu cầu v2 với kế hoạch

Ký hiệu: **Mã** đã có trong mã; **K** doc 21 đã có kế hoạch; **N** nâng cấp kế hoạch; **M** mới hoàn toàn; **?** chưa rõ.

| Yêu cầu | Tình trạng | Ghi chú |
|---|---|---|
| 4.1 56 VTVL, hai trường tên, nối 22 QL vào 22 chức vụ, không phân hệ riêng | K (A1) | `position.vtvl_id`; không bảng chức vụ thứ hai |
| 4.2 Khối "VTVL và bậc" trên Trang cá nhân (9 mục, bỏ mục link theo quyết định 15/12/2026), chỉ xem | N (A2) | Mã VTVL, tên, nhóm, chức danh nghề nghiệp (`hr.job`), bậc, chức vụ QL, mã QL, số QĐ, ngày hiệu lực |
| 4.3 Cột, tìm, lọc, sắp xếp ở danh sách Admin; bậc hợp lệ theo VTVL; lịch sử | N (A2) | Mở rộng danh sách `hr.employee` hiện có (chưa xác minh đây đúng màn "Quản lý nhân sự") |
| 4.4 QL không bậc; hết chức vụ không mất VTVL/bậc; bổ nhiệm không nâng bậc; HT55; phân biệt bậc nghề nghiệp với bậc lương | K/N | Assignment không ghi `hr.version.grade_id`; test riêng; nhãn riêng |
| 4.4 Bảng chuyển xếp gợi ý | M (A6) | Cấu hình được, Admin xác nhận |
| 4.5 Dữ liệu 25 VTVL × 2026–2031, nhãn phiên bản | N (A4) | Bộ tỷ lệ có phiên bản |
| 4.5 Trần tổ hợp | N (A4) | Dữ liệu, không hằng số |
| 4.5 Sáu khái niệm; biên chế minh họa; báo cáo | M (A4) | Mục 6.5 |
| 4.5 Làm tròn chỉ tiêu | tạm | Tham số, mặc định xuống, "chưa xác nhận" |
| 4.5 Kiểm khi tuyển/tiếp nhận/bố trí/đổi bậc | N | Điểm kiểm thực tế theo H12 |
| 4.6 Dashboard thống kê VTVL | M (A7) | Chỉ Admin kiêm Phụ trách |
| 5.1 Lưới, thanh công cụ, dòng vàng, xem 22 chức danh | K/N (B2) | Cột Bộ môn, mã VTVL, bậc, Thư ký khoa; lọc "chưa có vai", lọc hiệu lực |
| 5.2 Tick mở form xác nhận | N (B2) | Ghi ngay sau xác nhận, Hoàn tác |
| 5.3 Ánh xạ mã VTVL theo vai/loại đơn vị; ngoại lệ mức đơn vị | N (A1b) | Phụ lục B |
| 5.4 Xung đột và thay thế một transaction | N (B1) | Cảnh báo + xác nhận; ràng buộc máy chủ |
| 5.5 Bỏ tick: QĐ miễn nhiệm bắt buộc, ngày kết thúc | N (B1/B2) | Không xóa lịch sử |
| 5.6 Lịch sử vai trò, chi tiết quyết định | M (B4) | |
| 7 Một nguồn, đồng bộ các màn hình | N | Mục 6.1; sơ đồ tổ chức đọc từ assignment ở B4 |
| 7 Nhật ký mọi thay đổi | N | Loại sự kiện mới trong `edu.hr.audit.log` |
| Câu 14 | **Mã** | Doc 11 dòng 13, 55; thêm test tường minh ở B3 |
| Câu 15 | Mã (đạt qua `faculty_id`) | Không làm gì |
| Câu 16 | M (N2-v) | Một lượt test xác minh |

## 6. Thiết kế

### 6.1 Một nguồn cho chức vụ quản lý và quyền

`edu.hr.role.assignment` là **nguồn duy nhất** cho "ai đang giữ vai quản lý nào, ở đâu, từ khi nào, theo quyết định nào". Chỉ Admin kiêm Phụ trách ghi (ACL `base.group_system`, kiểm lại ở máy chủ).

| Bảng/trường | Sau thay đổi |
|---|---|
| `edu.hr.role.assignment` (mới) | **Nguồn** |
| `edu.hr.scope.grant` | **Dẫn xuất**: sinh/kết thúc từ assignment qua `scope.auto._role_for` (không viết lại logic vai). Dòng cấp tay giữ nguyên, nhãn "cấp tay" |
| `edu.hr.appointment` | Hồ sơ quyết định ở tab Quá trình, **không bao giờ sinh quyền**. Tick vai ⇒ hệ thống tạo 1 dòng Bổ nhiệm **chỉ đọc** liên kết `assignment_id`, cập nhật theo assignment. Dòng nhập tay không đổi quyền |
| `edu.hr.concurrent.post` | Giữ độc lập; không cấp quyền; Q2 không đổi. Ma trận hiện chip chỉ đọc |
| `hr.employee.position_id` | Quyết định ở mục 6.8 (H6, **chưa chọn**) |
| `edu.hr.position.vtvl_id` | Mã QL của 22 chức danh; Thư ký khoa không mã |
| `hr.version.vtvl_id/grade_id` | VTVL chuyên môn/hỗ trợ và bậc của người; **không** bị assignment ghi đè |

### 6.2 ERD phần mở rộng

```
edu.hr.grade (bậc 1..5)
edu.hr.vtvl ──M2M grade_ids──▶ edu.hr.grade
     code, name, title, group(QL/CM/HT), grade_mode, special_rule     (KHÔNG có link bản mô tả công việc)
edu.hr.position ──vtvl_id──▶ edu.hr.vtvl          (22 QL; Thư ký khoa trống)
hr.version      ──vtvl_id──▶ vtvl (CM/HT)  ──grade_id──▶ grade     (lịch sử theo date_version)

edu.hr.grade.mapping   source_type(nhóm lương | hạng/chức danh cũ), source_code, grade_id,
                       legal_basis(chữ tự do), verified(bool, mặc định False), active

edu.hr.quota.set       version_label("PL II v9 dự thảo"), state(draft|active|retired),
                       source_doc, loaded_on
  ├─ edu.hr.grade.quota      set_id, vtvl_id, grade_id, year, rate, kind(actual|plan)
  ├─ edu.hr.grade.combo.rule set_id, combo(3-4-5|3-4|2-3-4|2-3|1-2-3), grade_id, max_rate, min_rate
  └─ edu.hr.vtvl.headcount   vtvl_id, year, headcount, kind(illustrative|approved), source_label

edu.hr.unit.type   head_position_id, deputy_position_id
hr.department      head_position_id, deputy_position_id   (ghi đè mức đơn vị)

edu.hr.role.assignment  employee_id, kind, department_id, position_id, date_from, date_to,
                        decision_no(bắt buộc), end_decision_no(bắt buộc khi kết thúc),
                        attachments, state, source(dashboard|transfer|migration),
                        appointment_id, grant_id, replaced_by_id
```

### 6.3 VTVL và bậc

- 56 bản ghi nền (`noupdate`) nạp từ CSV đối chiếu PL1 + file Link; script so từng dòng (mã, tên, chức danh, bậc; không so URL). **Phạm vi A1: không lưu link bản mô tả công việc, theo quyết định của chủ dự án (15/12/2026)**; không có trường `description_url` ở bất kỳ nơi nào.
- `hr.version.vtvl_id` chỉ nhận CM/HT; bậc phải thuộc `grade_ids`; QL dùng VTVL + bậc gắn kèm của chính người đó.
- Spike A2 (3 điểm chưa xác minh): quy tắc `groups=` cho trường mới của `hr.version`/`hr.employee`; hiển thị qua `_inherits`; ghi nhật ký (`VERSION_AUDIT_FIELDS`). Dự phòng: đặt trên `hr.employee` + bảng lịch sử.
- Cờ GV/CV giữ nguyên; VTVL chỉ cảnh báo lệch (CM76 ↔ giảng viên; CM/HT khác ↔ chuyên viên). HT30/HT31 mặc định Chuyên viên.
- Nhãn "Bậc nghề nghiệp" tách khỏi "mã ngạch/hệ số lương" của Diễn biến lương, học hàm, học vị, chức vụ.

### 6.4 Chuyển xếp gợi ý bậc

`edu.hr.grade.mapping` (cấu hình, không hard-code). Dữ liệu khởi tạo theo công thức Thiện nêu: B→1, A0→2, A1→3, A2→4, A3→5, mỗi dòng `verified=False`, `legal_basis` = "Phụ lục II của trường: khoản 2 Điều 22 NĐ 232/2026/NĐ-CP; chưa xác minh với văn bản chính thức (bài báo: Điều 18)". Gợi ý chỉ hiện khi bậc gợi ý ∈ `grade_ids` của VTVL; Admin xác nhận mới ghi. Nguồn chính của bậc là Excel danh sách chuyển xếp tháng 11/2026 (mẫu do Thiện gửi, H8). Chức vụ quản lý không quyết định bậc.

### 6.5 Tỷ lệ bậc, biên chế, sáu khái niệm

| Khái niệm | Nguồn |
|---|---|
| Biên chế phân bổ | `vtvl.headcount` (minh họa hoặc được duyệt) |
| Số lượng thực tế | Đếm từ `hr.version` (đang công tác + tạm nghỉ), mỗi người một lần theo VTVL CM/HT |
| Tỷ lệ kế hoạch | `grade.quota` (2027–2031) |
| Tỷ lệ thực tế | Thực tế chia biên chế |
| Chỉ tiêu được duyệt | Biên chế × tỷ lệ, làm tròn theo `edu_hr.quota_rounding` (mặc định xuống, **chưa xác nhận**) |
| Chỉ tiêu còn lại | Chỉ tiêu − thực tế, từng bậc, **không chuyển sang bậc khác** |

- Ràng buộc dữ liệu: tổng mỗi (VTVL, năm) = 100% (2026 sai số ≤ 0,2); tỷ lệ 2027–2031 là bội của 5; không vượt trần tổ hợp; unique (bộ, VTVL, bậc, năm).
- Không kiểm VTVL một bậc hoặc "Không áp dụng" (HT55 giữ bậc đang giữ).
- 2026 chỉ hiển thị thực trạng, không kết luận Đạt/Vượt. 2027–2031 mang nhãn "dự thảo" cho đến khi bộ tỷ lệ chuyển `active`.
- Báo cáo dùng biên chế minh họa in nhãn "MINH HỌA, KHÔNG PHẢI BIÊN CHẾ ĐƯỢC DUYỆT". Vượt trần ⇒ cảnh báo đỏ không chặn; tham số `edu_hr.quota_enforce` bật chặn.
- Nạp bản PL mới = tạo `quota.set` mới; bộ cũ giữ nguyên làm lịch sử.

### 6.6 Vai trò, ma trận và luồng

- **Ánh xạ** loại đơn vị → chức danh QL (Phụ lục B) bằng `head_position_id`/`deputy_position_id` trên loại đơn vị; ngoại lệ ghi ở mức đơn vị (Văn phòng Đảng ủy ⇒ QL38/QL48).
- **Tick vai quản lý:** form xác nhận (nhân sự, vai, đơn vị, mã VTVL, số QĐ bắt buộc, ngày hiệu lực, ngày kết thúc tùy chọn). Xác nhận ⇒ ghi ngay: assignment + dòng Bổ nhiệm chỉ đọc + `scope.grant` (nếu có tài khoản và không phải admin/HR rộng) + audit log, trong một transaction. Chưa có tài khoản: vai lưu, quyền sinh khi tài khoản được cấp/liên kết (móc `grant_user_wizard`). Tài khoản admin/HR rộng: vai lưu, quyền "tạm treo".
- **Thay thế:** nếu chức vụ một người đã có người giữ, hiện người đang giữ, yêu cầu xác nhận; người cũ `date_to` = `ngày hiệu lực mới − 1`, giữ nguyên lịch sử; xử lý cùng transaction. Phó và Thư ký khoa: nhiều người, cảnh báo khi > 2 (tham số, H4 chờ trường).
- **Bỏ tick:** form số QĐ miễn nhiệm (bắt buộc) + ngày kết thúc; không xóa lịch sử; không đụng VTVL/bậc.
- **Hoàn tác:** đảo thao tác ngay sau khi ghi (cùng phiên), có nhật ký.
- **Cờ GV/CV:** ghi qua đường ghi hồ sơ sẵn có (nhật ký; giữ ràng buộc ≥1 cờ; bỏ cờ GV bị chặn nếu còn kiêm nhiệm).
- **Dashboard OWL** (`registry.category("actions")`, mẫu `organization_chart.js`), dịch vụ `edu.hr.role.matrix`: phân trang/lọc/nhóm phía máy chủ (≤ 100 dòng/lần); cột GV, CV, Hiệu trưởng, Phó HT, Trưởng đơn vị, Phó đơn vị, Trưởng BM, Phó BM, Thư ký khoa; ô vai hiện "Trưởng khoa · QL31"; một người nhiều chip; client không được gửi đơn vị/nhân sự giả.
- **Hợp nhất `scope_auto`:** "Lên chức vụ" tạo assignment (`source=transfer`, `source_transfer_id`), giữ nguyên hành vi I4; sửa lỗi cấp nhầm khi chức vụ lệch loại đơn vị (báo lỗi, không cấp, có việc cần làm).
- **Ma trận chức năng × vai trò:** một bảng hằng số `ROLE_CAPABILITIES` dùng chung cho tab hiển thị, doc và test.

### 6.7 Trang cá nhân và danh sách Admin

Trang cá nhân đọc qua `edu.hr.personal.view` với danh sách trường whitelist (người dùng không sửa). Danh sách Admin: thêm cột mã VTVL, tên VTVL, bậc, chức vụ QL, mã QL; tìm/lọc/sắp xếp theo mã VTVL, nhóm, bậc, đơn vị, chức vụ QL; form chọn VTVL thì bậc hợp lệ tự hiện; đổi VTVL/bậc tạo version mới (không ghi đè).

### 6.8 `hr.employee.position_id` (H6): CHƯA CHỌN, quyết định khi bắt đầu B1

Hiện trạng: trường đồng bộ hai chiều với `position_title`; "Lên chức vụ" ghi trực tiếp; sơ đồ tổ chức, điều chuyển, dashboard đọc nó; Excel tạo mục danh mục mới.

| Phương án | Nội dung | Excel cột "Chức vụ" | Mã bị chạm | Test bị ảnh hưởng (ước từ `grep`, chưa chạy) |
|---|---|---|---|---|
| **P1** | Trường tính từ assignment hiệu lực cao nhất, chỉ đọc | Không ghi được. Giữ cột để tương thích: có giá trị thì xem trước báo "Chức vụ quản lý cấp ở Ma trận phân quyền; giá trị này không được lưu" và bỏ qua; không còn tạo danh mục từ Excel | `hr_employee.py`, `catalog.py` (`_edu_sync_title`, `_migrate_from_titles`), `transfer.py` (3 chỗ), `import_wizard.py`, `organization_chart.py`, `dashboard.py`, view | ≈ 12 test phải sửa hoặc viết lại (`test_base_data` 1, `test_position` ~4, `test_import_staff` 2, `test_scope_auto_transfer` 1, `test_transfer_e` ~3, `test_security` 2 kiểm lại) + sơ đồ tổ chức/dashboard chưa kiểm. Chiếm ≈ 1% trên 1155 |
| **P3** | Vẫn là trường lưu, **chỉ mã assignment được ghi** (ORM và form chặn ghi trực tiếp); bản dẫn xuất lưu sẵn | Như P1 | Như P1 nhưng các chỗ **đọc** (sơ đồ tổ chức, dashboard, `transfer.position_from_id`) không đổi | ≈ 7–9 test (chỉ nhóm ghi) |
| **P2** | Giữ nhập tay; cảnh báo lệch với assignment | Không đổi | Ít nhất | ≈ 0–2 test, nhưng **hai nguồn** có thể mâu thuẫn, trái yêu cầu mục 7 |

Cả 23 chức vụ nền đều gán được vai, nên P1/P3 không làm mất dữ liệu của danh mục nền; chức vụ do người dùng thêm với gợi ý "Khác" không có vai tương ứng và chỉ còn ở `position_title`. Khuyến nghị: **không chọn trước B1** (A1–A3, B0 không bị ảnh hưởng); khi bắt đầu B1 nghiêng về P3.

### 6.9 Câu 15 và 16

- **Câu 15 (a):** báo cáo toàn trường đã gộp theo `faculty_id` của đơn vị chính, nên Trưởng/Phó khoa có đơn vị chính là bộ môn đã được tính vào khoa/viện của bộ môn đó. **Không đổi `edu_hr_kpi`, `edu_hr_research`.** Chỉ báo cáo cấp bộ môn vẫn đếm họ ở bộ môn; không xử lý.
- **Câu 16 (N2-v):** một lượt thử trên DB thử (script khám phá chạy bằng Odoo shell, **không commit, không sửa nghiệp vụ**): (1) tài khoản chuyên viên có thấy và dùng được tab NCKH không; (2) kê khai, được thêm làm người tham gia, duyệt; (3) dòng tổng hợp tự sinh cho chuyên viên (định mức 0) thì kết quả/đánh giá ra sao; (4) nút "tạo dòng còn thiếu" bỏ sót chuyên viên; (5) thống kê theo khoa có đếm họ không. Kết quả báo cáo trong chat; **nghĩa vụ giờ NCKH của chuyên viên hỏi trường.**

## 7. Tệp sẽ chạm (tổng hợp)

- Mới: `models/vtvl.py`, `grade_mapping.py`, `grade_quota.py`, `role_assignment.py`, `role_matrix.py`; `data/edu_hr_vtvl.xml`; `views/vtvl_views.xml`, `quota_views.xml`, `role_assignment_views.xml`; `static/src/js/role_matrix.js`, `static/src/xml/role_matrix.xml`; `migrations/19.0.2.15.0…2.18.0`; tests tương ứng; script nạp CSV và dữ liệu giả cho server thử.
- Sửa: `__manifest__.py` (version, data, assets), `security/ir.model.access.csv`, `views/menus.xml`, `models/catalog.py`, `hr_version.py`, `hr_employee.py`, `hr_department.py`, `work_timeline.py`, `personal_view.py`, `dashboard.py`, `scope_auto.py`, `scope_grant.py`, `organization_chart.py`, `wizard/import_utils.py`, `import_wizard.py`, `grant_user_wizard.py`, `static/src/css/edu_hr_theme.css`, `static/src/js/dashboard.js`, `static/src/xml/dashboard.xml`, `personal_page.js/xml`, `tools/generate_samples.py`, `tests/__init__.py`, `STATUS.md`, doc 03/04/11/20, CLAUDE.md (khi A5 và các đổi quyết định được duyệt).

## 8. Các giai đoạn

Quy ước chung mọi giai đoạn: làm trên nhánh riêng, chỉ commit local, không push; test chỉ qua `scripts\run_edu_hr_tests.ps1` (script ép `--db-filter` về DB thử `edu_hr_test*`); hồi quy nền **1155 test, 0 lỗi** không được tụt (một lượt đầy đủ ≈ 11 phút); không `-u` trên production; không đưa mật khẩu/secret vào repo hay báo cáo; dữ liệu thử là dữ liệu giả. "Buổi" ≈ 3–4 giờ làm có test, sai số ±30%. Rollback chung: hoàn nguyên commit của giai đoạn; DB thử xóa tạo lại; production sau `-u` chỉ khôi phục từ sao lưu (Odoo không tự bỏ cột).

**P0 – Chốt kế hoạch (0,5 buổi).** Thiện duyệt doc 21 v2, trả lời câu mở (mục 12). Nghiệm thu: Thiện duyệt.

**A1 – Danh mục VTVL + bậc (1,5 buổi).** Mục tiêu: 56 VTVL, 5 bậc, `position.vtvl_id` cho 22 QL. Tệp: `vtvl.py`, `edu_hr_vtvl.xml`, `vtvl_views.xml`, `catalog.py`, csv ACL, menus, migration 2.15.0. Logic: mã duy nhất viết hoa; QL không bậc; HT55 giữ bậc; migration gán mã cho 22 chức vụ khớp tên chuẩn hóa NFC/casefold (không khớp thì log, không tự sửa). Phụ thuộc: P0. Rủi ro: tên chức vụ lệch hoa/thường (QL60 "Phó trưởng bộ môn" vs "Phó Trưởng bộ môn"). Kiểm thử: 56 = 22+8+26; ACL (chỉ Phụ trách ghi); so từng dòng với PL1/file Link bằng script. Nghiệm thu: danh mục xem được trên server thử, khớp PL1.

**A1b – Ánh xạ loại đơn vị → chức danh QL (0,5 buổi).** `head_position_id`/`deputy_position_id` trên `edu.hr.unit.type` và ghi đè trên `hr.department` (Văn phòng Đảng ủy). Dữ liệu nền là `noupdate` nên bản ghi đã có cần migration `post-migrate`; DB dựng mới nhận từ XML. Kiểm thử: 11 loại × (Trưởng, Phó) đúng Phụ lục B; ngoại lệ mức đơn vị thắng loại.

> **A1b – ĐÃ LÀM (15/12/2026, đã diễn tập trên DB thử, chưa nâng cấp `odoo_education`).** `head_position_id`/`deputy_position_id` trên `edu.hr.unit.type` (10 loại có ánh xạ theo Phụ lục B; **Trường và Thư viện không có ánh xạ** vì không thuộc Phụ lục I) và ghi đè trên `hr.department` (Văn phòng Đảng ủy, mã `VP-DANGUY`: QL38/QL48; tự điền khi tạo đơn vị hoặc đặt mã đó). Hàm `hr.department._edu_manager_positions()` trả (Trưởng, Phó): ghi đè thắng loại. Dữ liệu nền: hàm điền ô trống khi cài mới (`data/edu_hr_unit_position.xml`) và khi nâng cấp (`migrations/19.0.2.15.0/post-migrate.py`); không ghi đè chỉnh tay. Chỉ là nhãn/mã QL, **không cấp quyền**. Trên 90 đơn vị của `Danhmucdonvi.xlsx`: 89 có ánh xạ, 1 không (TRUONG, gốc, loại Trường). Một đơn vị chỉ nhận ngoại lệ nếu mã đơn vị đúng `VP-DANGUY`.

**A2 – VTVL và bậc trên hồ sơ (3 buổi, gồm spike 0,5).** Mục tiêu: `vtvl_id`/`grade_id` trên `hr.version`, khối Trang cá nhân, danh sách Admin. Tệp: `hr_version.py`, `hr_employee.py`, `personal_view.py`, `personal_page.xml/js`, `hr_employee_views.xml`, audit. Logic: bậc ∈ `grade_ids`; CM/HT; đổi tạo version mới; nhật ký trước/sau. Rủi ro: quy tắc `groups` (người thường đọc tên cũng lỗi nếu thiếu). Kiểm thử: người thường không đọc VTVL/bậc người khác qua ORM, `hr.employee.public`, `export_data`; không sửa được của mình; CM76 chỉ bậc 3–5; HT58 chỉ bậc 3; QL không bậc. Nghiệm thu: khối hiện đúng ví dụ giả "Giảng viên chính kiêm Trưởng khoa: CM76 bậc 4; QL31 Khoa Kinh tế". Cần `-u` khi lên production.

**A3 – Nhập Excel (1,5 buổi).** Cột Mã VTVL, Bậc; mã lạ/QL/bậc sai là lỗi; ô trống giữ cũ; xem trước cũ→mới; Chức vụ ngoài 23 mục là lỗi (câu 8, test cũ `test_import_staff.py:341` sửa có chủ đích); cập nhật sheet Hướng dẫn, doc 04/20, file mẫu. Nghiệm thu: nhập 5–10 hồ sơ giả, nhập lại không trùng.

**A6 – Chuyển xếp gợi ý (1,5 buổi).** `grade.mapping`, hàm gợi ý, wizard nhập danh sách chuyển xếp 11/2026. Phụ thuộc: A2, H8 (mẫu Excel của Thiện). Kiểm thử: gợi ý theo bảng; ngoài `grade_ids` thì cảnh báo; không tự gán. Nghiệm thu: nhập mẫu giả, Admin xác nhận.

**A4 – Tỷ lệ bậc và báo cáo (2,5 buổi).** `quota.set`, `grade.quota`, `combo.rule`, `headcount` (minh họa Phụ lục A), CSV 25 VTVL × 6 năm, báo cáo 6 khái niệm, cảnh báo khi lưu. Kiểm thử: tổng 100%, bội 5%, trần 5 tổ hợp, unique; 2026 khớp HT49/HT50/HT61; vượt chỉ cảnh báo; tham số chặn; làm tròn xuống. Rủi ro: Mục III chưa có; dự thảo thay đổi. Nghiệm thu: báo cáo khớp 2026 trên dữ liệu giả.

**A7 – Dashboard thống kê VTVL (2 buổi).** Mở rộng `dashboard.py/js/xml`: đã/chưa xác định VTVL hoặc bậc; theo nhóm (số người và số lượt vị trí); theo mã; theo bậc; thực tế so tỷ lệ; chỉ tiêu còn lại; lọc năm/đơn vị/VTVL; chỉ Admin kiêm Phụ trách. Nghiệm thu: số liệu khớp báo cáo A4.

**A5 – Khối "Xếp bậc" (1 buổi, đã duyệt).** Khối thứ 9 trong `process.py` + tab, số QĐ bắt buộc, tệp. Cập nhật CLAUDE.md và doc "8 quá trình" thành 9 (kèm Thiện duyệt khi làm). Phụ thuộc: A2.

**B0 – B-lite (2 buổi, phương án rút gọn).** Lưới ma trận **chỉ đọc**: hàng nhân sự, cột GV/CV từ cờ, cột vai quản lý từ `scope.grant` hiệu lực qua một hàm đọc riêng (adapter) để B1 đổi sang assignment; chức danh theo đơn vị kèm mã QL (cần A1b); tìm, lọc đơn vị, lọc vai, nhóm theo đơn vị, phân trang máy chủ; **không tick, không form, không ghi**; nút tick bị khóa kèm nhãn "chưa có thao tác". Hạn chế: người chưa có tài khoản không hiện vai (vai hiện chỉ từ `scope.grant`). Tái dùng ≈ 60% cho B2.

**B1 – Nguồn vai trò và biên dịch quyền (3 buổi, sau A1b).** `role_assignment.py`, ràng buộc không chồng một người đứng đầu, thay thế một transaction, sinh/kết thúc `scope.grant`, dòng Bổ nhiệm chỉ đọc, gộp `scope_auto`, sửa lỗi cấp nhầm, mọi ghi vào audit log. Chọn P1/P3/P2 (mục 6.8). Kiểm thử: toàn bộ test I4 hiện có vẫn xanh; tick có quyền hiệu lực ngay; bỏ tick kết thúc quyền; chưa tài khoản thì sinh khi có; admin thì "tạm treo"; Trưởng khoa/Hiệu trưởng nhập Bổ nhiệm không đổi quyền; Trưởng khoa không gọi ORM/RPC tạo assignment được. **Rủi ro cao nhất**: hồi quy I4.

**B2 – Dashboard OWL (3,5 buổi; còn ≈ 2,5 nếu đã làm B0).** Lưới đầy đủ, form xác nhận, thay thế, Hoàn tác, dòng vàng, nhóm theo đơn vị, nút xem 22 chức danh, chip kiêm nhiệm chỉ đọc. Kiểm thử: phân trang/lọc; lô có dòng sai không ghi; client gửi giả bị từ chối; tour UI; 1.000–5.000 hồ sơ giả dưới 1–2 giây/trang.

**B3 – Ma trận quyền và AAA (2 buổi).** `ROLE_CAPABILITIES`, tab hiển thị, bộ test vai trò (mục 10), cập nhật doc 03/11. Nghiệm thu: mỗi ô "được/chặn" có test hai chiều, gồm Hiệu trưởng/Phó chỉ đọc.

**B4 – Lịch sử vai trò và sơ đồ tổ chức (1,5 buổi).** Ngăn kéo lịch sử và chi tiết quyết định; `organization_chart.py` đọc từ assignment thay cho regex trên tên chức vụ. Nghiệm thu: sơ đồ, hồ sơ, ma trận cùng một người giữ chức.

**N2-v – Một lượt test xác minh NCKH (0,5 buổi).** Mục 6.9; không sửa mã; báo cáo trong chat.

**Dữ liệu giả cho server thử (0,5 buổi).** Script dựng nhân sự/đơn vị giả cho `edu_hr_test*` (sinh bằng mã ⇒ cần duyệt cùng giai đoạn đầu tiên).

**Tổng ≈ 25 buổi** (bản v1: 28).

## 9. Thứ tự, song song và khả thi 19/12/2026

- **A1 và A1b làm trước cả hai nhánh** (B cần mã QL gắn chức vụ và ánh xạ đơn vị). A, B độc lập sau đó (B1 chỉ cần A1/A1b). Một người làm thì xen kẽ; song song thật chỉ khi có hai worktree, hai DB thử, phiên bản chia trước (A: 2.15–2.16, B: 2.17–2.18), và **một** lần `-u` production sau khi gộp.
- Quỹ thời gian: còn 15–19/12, giả định 2 buổi/ngày ⇒ **khoảng 8–10 buổi** (chưa biết lịch Thiện).

| Phương án | Gồm | Buổi | Kịp trước 19/12? | Bỏ lại sau 19/12 |
|---|---|---|---|---|
| **O-A** A1 → A2 → A3 | P0, dữ liệu giả, A1, A2, A3 | 0,5+0,5+1,5+3+1,5 = **7** | Kịp, dư 1–3 buổi | A1b, A4, A6, A7, A5, B0–B4 |
| **O-B** A1 → B1 → B2 → A2 → A3 | P0, dữ liệu giả, A1, A1b, B1, B2; A2–A3 sau | đến B2: 0,5+0,5+1,5+0,5+3+3,5 = **9,5**; trọn bộ 14 | Chỉ tới B2 và **không còn dư**; A2, A3 (4,5) không kịp | A2, A3 và các giai đoạn còn lại |
| **O-C** A1 + B-lite | P0, dữ liệu giả, A1, A1b, B0 | 0,5+0,5+1,5+0,5+2 = **5** | Kịp, **dư 3–5 buổi** (dùng cho spike A2 0,5, CSV 25 bảng + kiểm tự động 1, hồi quy, sửa lỗi) | B1–B4 (ghi/tick), A2–A7 |

**Rủi ro O-B:** B1 đụng `scope_auto` (nền KPI/NCKH) và đòi chọn P1/P3/P2 sớm; dồn vào 19/12 không còn dư để sửa hồi quy I4; B2 ở chế độ "chỉ vừa kịp" dễ thiếu chiều sâu (lịch sử, thay thế). Ngược lại thầy thấy đúng "chức năng trọng tâm" có tick. **Rủi ro O-A:** không có dashboard cho thầy; nhưng rủi ro kỹ thuật thấp nhất. **Rủi ro O-C:** lưới chỉ đọc, thầy không tick được; B-lite đọc từ `scope.grant` nên người chưa có tài khoản không hiện vai; đổi sang assignment ở B1 là một lần nối lại (adapter nhỏ).

**Khuyến nghị tạm: O-C** nếu thầy ưu tiên thấy dashboard; O-A nếu ưu tiên dữ liệu VTVL/bậc nhập được. Chốt theo H18. Không khuyến nghị O-B.

**Quyết định 15/12/2026 (thay "Phương án 1" đề xuất ở bản đầu):** phát triển và test chỉ trên DB thử; **không `-u odoo_education` trong lúc phát triển**. Mục tiêu demo là trên hệ thống hiện tại (`odoo_education`) sau khi A1 + B-lite xong và test xanh; Thiện tự thực hiện nâng cấp kèm sao lưu DB + filestore và đồng ý riêng. Khi đến lúc, các bước nâng cấp, sao lưu và rollback cụ thể sẽ được soạn riêng (chưa làm). Dữ liệu giả (`scripts/seed_demo_fake_data.py`) chỉ nạp vào DB thử `edu_hr_test*`, **không** nạp vào `odoo_education`; vì vậy nếu demo trên `odoo_education`, màn hình sẽ dùng dữ liệu thật đã nhập và lưới B-lite chỉ hiện những người đã có tài khoản và quyền phạm vi. Server thử 8070 (`scripts\start_edu_hr_test_server.ps1`, chỉ nghe `127.0.0.1`) vẫn là nơi xem trước với dữ liệu giả.

**Rủi ro `-u` trong tuần nạp NCKH và KPI:** sao lưu đòi dừng dịch vụ (`-RequireStopped`); dữ liệu nạp sau bản sao lưu mà trước `-u` bị mất nếu phải khôi phục; `-u edu_hr` có thể kéo theo nâng cấp module phụ thuộc (`edu_hr_research`, `edu_hr_kpi`, `edu_hr_openeducat`) – **chưa xác minh** trên bản Odoo này, kiểm trên DB thử; phiên đang mở cần tải lại; Odoo không tự bỏ cột khi hoàn nguyên mã nên rollback chỉ bằng khôi phục sao lưu. CSDL hiện còn gần trống (hồ sơ 1) nên là lúc `-u` rẻ nhất, nhưng chỉ nên làm khi test xanh và có thời gian đệm.

## 10. Kiểm thử theo vai trò

Một bảng dữ liệu (vai × hành động → kết quả) sinh test; mỗi ô "chặn" chứng minh `AccessError`/từ chối **và** mỗi ô "được" chứng minh trạng thái thật đổi (phân biệt "search trả danh sách lọc" với "đọc trực tiếp bị từ chối").

- **Vai:** Admin kiêm Phụ trách; Admin không nhóm Phụ trách; chỉ nhóm Phụ trách; Hiệu trưởng; Phó HT; Trưởng/Phó khoa; Thư ký khoa; Trưởng bộ môn; Trưởng phòng; GĐ Trung tâm (+ giảng viên bộ môn); Giảng viên thường; Chuyên viên thường; tài khoản không có hồ sơ; hai công ty.
- **Hành động:** tick/bỏ tick/thay thế/hoàn tác (ORM và RPC); đọc ma trận (kể cả `employee_id`/đơn vị giả); xem/sửa VTVL, bậc của mình và người khác; `hr.employee.public`, `export_data`; báo cáo tỷ lệ; nhập Excel; danh mục VTVL/bậc; ghi trực tiếp `role.assignment`/`scope.grant`; tài khoản admin/ủy quyền hết hạn; tick người nghỉ việc; hai người cùng giữ chức vụ một người.
- **Ca riêng:** Trưởng khoa hoặc Hiệu trưởng nhập Bổ nhiệm "Trưởng khoa" cho người khác ⇒ quyền không đổi; dòng Bổ nhiệm sinh từ assignment không sửa được; hết chức vụ QL không đổi VTVL/bậc; Hiệu trưởng/Phó xem chỉ đọc, KPI/NCKH chỉ tổng hợp.
- **Hồi quy:** toàn bộ 1155 test; kiểm đột biến (bỏ kiểm quyền ⇒ test đỏ) cho RPC ghi của dashboard.

## 11. Rủi ro tổng

- **I4 hồi quy** khi hợp nhất `scope_auto` (B1): giữ nguyên test hiện có làm lưới an toàn; làm B1 sau khi A ổn hoặc khi có thời gian đệm.
- **Phụ lục dự thảo** đổi: tỷ lệ và trần là dữ liệu có nhãn phiên bản.
- **`groups=` của `hr.employee`:** spike A2; test ORM, `export_data`, `hr.employee.public`.
- **Ánh xạ loại đơn vị → chức danh QL không 1–1** (Văn phòng Đảng ủy; BGH; Thư ký khoa không thuộc Phụ lục I): ngoại lệ mức đơn vị, có test.
- **`position_id` hai nguồn** nếu chọn P2; P1/P3 tốn sửa test (mục 6.8).
- **Nâng cấp thật:** mỗi `-u` cần sao lưu + đồng ý riêng; gộp thành một lần.
- **Dashboard lớn:** phân trang và lọc phía máy chủ; đo với 1.000–5.000 hồ sơ giả.
- **Dữ liệu PDF:** đối chiếu bằng script, không gõ tay; soát tên riêng từng dòng.
- **Làm tròn, Thư ký nhiều người, căn cứ pháp lý** đều là tạm, có tham số và nhãn "chưa xác nhận".

## 12. Câu hỏi còn mở

- **H0:** quy tắc làm tròn chỉ tiêu chính thức (đang tạm làm tròn xuống, tham số, "chưa xác nhận").
- **H4:** số Thư ký tối đa một khoa (đang tạm nhiều, cảnh báo > 2, chờ trường).
- **H6:** `position_id` chọn P1/P3/P2 (quyết định khi bắt đầu B1; câu hỏi phụ: Excel cột "Chức vụ" bỏ qua có cảnh báo là chấp nhận được không).
- **H8:** mẫu Excel danh sách chuyển xếp tháng 11/2026 (Thiện gửi).
- **H9:** văn bản chính thức NĐ 232/2026/NĐ-CP (khoản 2 Điều 22 hay Điều 18) và cơ sở nhóm lương hay hạng/chức danh; hiện lưu chữ tự do, `verified=False`.
- **H18:** hạn 19/12 là hạn đồ án, hạn nạp NCKH/KPI hay cả hai; cần demo A hay B (chọn O-A/O-B/O-C).
- Hai bản vẽ mẫu (ma trận, danh mục VTVL): Thiện gửi, đối chiếu mục 5.1 và 4.1 khi có.
- Nghĩa vụ giờ NCKH của chuyên viên: hỏi trường (sau N2-v).
- **Câu 23:** Mục III Phụ lục II (hoặc biên chế từng VTVL) và danh sách bộ môn còn thiếu của 4 khoa/viện.
- Xin duyệt Phương án 1 (không `-u` trước 19/12).

## 13. Mâu thuẫn tài liệu và mã

- `CLAUDE.md` §3 ghi `edu_hr` `19.0.2.13.0` và `edu_hr_openeducat` chưa cài; STATUS chặng 3b (13/12) ghi `2.14.0` và các module bổ sung đã cài.
- `CLAUDE.md` §10 ghi nhánh `hoan-thien-edu-hr`; `git branch` hiện `nckh-kpi`.
- `CLAUDE.md` "8 khối Quá trình" cần đổi thành 9 khi làm A5.
- Excel đơn vị: sheet "Hướng dẫn" thiếu loại Phân hiệu, Tạp chí.
- Bài báo (Điều 18) lệch Phụ lục II của trường (khoản 2 Điều 22): chưa xác minh.

## Phụ lục A. Biên chế minh họa (KHÔNG PHẢI biên chế được duyệt)

Gắn nhãn nguồn "MINH HỌA" trong dữ liệu; 2027–2031 dùng cùng một số; thay bằng số thật khi trường cung cấp. Ba số suy ra từ cột 2026 PL2: HT49 = 35, HT50 = 7, HT61 = 11; các số còn lại là giả định.

| VTVL | Biên chế | VTVL | Biên chế |
|---|---|---|---|
| CM76 Giảng viên đại học | 350 | HT45 Tổ chức cán bộ, thi đua | 10 |
| CM79 Quản lý đào tạo | 12 | HT46 CNTT và chuyển đổi số | 20 |
| CM80 Quản lý chất lượng giáo dục | 10 | HT47 Tiếp công dân | 3 |
| CM63 Đổi mới sáng tạo | 6 | HT48 Phòng chống tham nhũng | 3 |
| CM64 Sở hữu trí tuệ | 3 | HT49 Hành chính - Tổng hợp | 35 |
| CM65 Quản lý KH, công nghệ | 10 | HT50 Quản trị công sở | 7 |
| CM103 Thư viện viên | 10 | HT51 Truyền thông | 10 |
| CM113 Biên tập viên | 5 | HT52 Kế hoạch, đầu tư | 8 |
| HT33 Quản lý học sinh, sinh viên | 15 | HT54 Tài chính | 10 |
| HT34 Kết nối doanh nghiệp | 8 | HT56 Kế toán | 12 |
| HT37 Y tế trường học | 6 | HT61 Kỹ thuật | 11 |
| HT43 Hợp tác, hội nhập quốc tế | 10 | HT62 Nghiên cứu viên | 10 |
| HT44 Pháp chế | 5 | | |

## Phụ lục B. Ánh xạ vai → mã VTVL quản lý theo loại đơn vị

| Đơn vị | Trưởng | Phó |
|---|---|---|
| Hiệu trưởng / Phó Hiệu trưởng | QL10 | QL20 |
| Khoa | QL31 | QL41 |
| Viện | QL32 | QL42 |
| Phòng | QL33 | QL43 |
| Ban | QL34 | QL44 |
| Trạm Y tế | QL35 | QL45 |
| Trung tâm | QL36 | QL46 |
| Phân hiệu | QL37 | QL47 |
| Tạp chí | QL39 | QL49 |
| Bộ môn | QL50 | QL60 |
| **Ngoại lệ mức đơn vị:** Văn phòng Đảng ủy (loại Phòng) | QL38 (Chánh văn phòng) | QL48 (Phó Chánh văn phòng) |

Thư ký khoa không có mã VTVL; không tự tạo mã cho vai không thuộc 56 mã.
