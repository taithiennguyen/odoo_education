# Quy định giờ NCKH trích từ file Excel thống kê năm học 2025-2026

Bản ngày 10/12/2026, Thiện yêu cầu ghi lại để đưa vào Claude Code.

**Phạm vi trích:** chỉ lấy phần quy định, tức tiêu đề cột, giờ chuẩn, công thức và các mức cấu hình. Mình **không** chép tên, mã, đơn vị hay số giờ của bất kỳ cá nhân nào. File Excel gốc không đưa vào repo.

Đi kèm: [du-lieu-khoi-tao/loai_hoat_dong_nckh_2025_2026.csv](du-lieu-khoi-tao/loai_hoat_dong_nckh_2025_2026.csv), gồm 103 loại hoạt động dùng làm dữ liệu khởi tạo. Điểm X1 coi như Thiện đã đồng ý.

---

## 1. Cấu trúc file

| Sheet | Nội dung | Dùng trong hệ thống |
| --- | --- | --- |
| GV1 2025-2026 | Mỗi giảng viên một dòng. Cột 1–23 là hồ sơ, cột 24–170 là giờ theo từng loại hoạt động, cột 171–183 là tổng hợp và đánh giá | Cột 24–170 tương ứng `LOAI_HOAT_DONG_NCKH`. Cột 171–183 tương ứng `TONG_HOP_NCKH_NAM` |
| CDLV da dang ky | Chế độ làm việc (CĐLV) đã đăng ký của từng người, có nhiều lần điều chỉnh trong năm | Thêm trường CĐLV vào tổng hợp năm học (mục 5) |
| Du 2024-2025 | Giờ dư năm trước: giờ dư, giờ đã dùng bù NV3, giờ còn lại chuyển sang | `gio_du_nam_truoc` = giờ còn lại chuyển sang |

Ghi chú:
- "NV2" trong file là nhiệm vụ NCKH, "NV3" là nhiệm vụ khác.
- File chỉ có giảng viên. Tab NCKH vẫn hiện cho cả chuyên viên như đã chốt, nhưng định mức của chuyên viên để trống cho đến khi có quy định.

## 2. Nhóm và loại hoạt động

Có 16 nhóm và 99 cột loại hoạt động. Mình tách thêm 4 dòng thưởng giải cho hướng dẫn sinh viên, nên tổng là 103 dòng trong file CSV.

| Nhóm | Số loại | Nhãn vai | Giờ chuẩn (thấp nhất – cao nhất) |
| --- | --- | --- | --- |
| Bài báo khoa học | 21 | TGC / ĐTG | 200 – 2500 |
| Báo cáo học thuật | 3 | một cột | 50 – 100 |
| Triển lãm nghệ thuật | 3 | một cột | 50 – 200 |
| Đề tài cấp Nhà nước | 4 | nộp hồ sơ: một cột; ký hợp đồng, nghiệm thu: CN / TV | 100 – 2200 |
| Đề tài Quỹ Nafosted và tương đương | 3 | như trên | 100 – 1200 |
| Đề tài cấp Bộ, Sở và tương đương | 3 | như trên | 100 – 1000 |
| Chương trình cấp nhà nước | 4 | một cột | 500 – 3000 |
| Chương trình cấp Bộ | 2 | một cột | 100 – 1200 |
| Dự án quốc tế | 2 | một cột | 300; 2200 giờ/dự án |
| Đề tài vườn ươm, đề tài cấp cơ sở | 5 | đề tài: CN / TV; hướng dẫn sinh viên: một cột | 150 – 700 |
| HD Đề tài NCKH SV | 1 + 4 thưởng | một cột | 75 khi tham gia; giải nhất, nhì, ba, khuyến khích cộng thêm 600, 450, 300, 150 |
| Chuyển giao công nghệ | 6 | một cột, theo giá trị hợp đồng | 400 – 2000 |
| Biên soạn sách, giáo trình | 6 | CB / TV | chuyên khảo 1200, 500; tham khảo, giáo trình tính giờ/tín chỉ (100 – 250) |
| Sở hữu trí tuệ | 10 | TGC / TV | 200 – 2500 |
| Hoạt động hỗ trợ NCKH | 23 | một cột, tính theo lần | 10 – 300 |
| Hoạt động khác do BGH phê duyệt | 3 | một cột | **không ghi giờ chuẩn**: Viết SAR CTĐT, Biên soạn bài giảng dùng chung đào tạo từ xa, Cuộc thi Kiến tạo UTE |

## 3. Cách chia giờ thấy được trong công thức

Mình đếm trên toàn sheet: trong các công thức nhập giờ chỉ có hai tỷ lệ, 70% (2.328 lần) và 30% (946 lần). Các mẫu công thức (chữ cái thay cho số):

- Vai chính (TGC, CN, CB): `30% × H / C + 70% × H / N`
- Thành viên (ĐTG, TV): `70% × H / N`
- Một số ô chia đều: `H / k`
- Hoạt động hỗ trợ: `giờ chuẩn × số lần`

Công thức này khớp với cách chia "Chính + chung" trong thiết kế 15, với p = 0,3. File CSV đặt `ty_le_vai_chinh = 0.3` cho mọi loại có cặp nhãn vai.

Với loại chỉ có một cột, file CSV tạm để `cach_chia = moi_nguoi` (mỗi người đủ giờ). Đây là **giả định**, vì file không cho thấy cách chia khi có nhiều người.

## 4. Công thức tổng hợp năm học (cột 171–183)

> **Cập nhật 10/12/2026:** Thiện chốt không bảo lưu giờ dư (Q18), không hệ số (Q19), CĐLV để sau (Q20). Công thức đang dùng trong mã chỉ còn: định mức thực tính = định mức × (1 − miễn giảm) × (tỷ lệ kiêm nhiệm nếu > 0, ngược lại 1); kết quả = tổng giờ − định mức thực tính; giờ dư = max(0, kết quả). Các cột 172, 173 (CĐLV), 178 (giờ tối thiểu mới), 179 (giờ dư năm trước), 182 (CĐLV 2), 183 (bảo lưu) và điều chỉnh E3–E6 bên dưới **không triển khai**; phần dưới giữ để đối chiếu với file gốc.

Công thức giống nhau ở cả 621 dòng. Viết lại bằng tên trường:

| Cột | Đại lượng | Công thức trong file, viết lại |
| --- | --- | --- |
| 171 | Tổng giờ thực hiện | tổng cột 24–170 |
| 172 | CĐLV đã đăng ký | tra từ sheet CĐLV |
| 173 | Định mức nghĩa vụ theo CĐLV | nhập |
| 174 | Tỷ lệ miễn/giảm (khoản 3, 4 điều 19 Quy định) | nhập; giá trị theo bước 1/24 (theo tháng) |
| 175 | Lý do miễn/giảm | nhập |
| 176 | Tỷ lệ định mức khi kiêm nhiệm quản lý (Phụ lục 4 quy chế) | nhập; 0 hoặc trống nghĩa là không kiêm nhiệm |
| 177 | Định mức thực tính | `nếu tỷ lệ kiêm nhiệm = 0: định mức × (1 − miễn giảm)`, ngược lại `tỷ lệ kiêm nhiệm × định mức × (1 − miễn giảm)` |
| 178 | Giờ tối thiểu phải phát sinh mới (khoản 6 điều 17) | `min(định mức thực tính, 600)` |
| 179 | Giờ dư năm trước chuyển sang | tra từ sheet Dư (giờ còn lại) |
| 180 | Kết quả (âm là thiếu) | xem bên dưới |
| 181 | Đánh giá | `Hoàn thành NV2` nếu kết quả ≥ 0, ngược lại `KHÔNG HOÀN THÀNH NV2` |
| 182 | Kiểm tra điều kiện đăng ký CĐLV 2 | xem bên dưới |
| 183 | Giờ dư bảo lưu cho năm sau | xem bên dưới |

**Kết quả (cột 180).** T = tổng giờ, Q = định mức thực tính, M = giờ tối thiểu mới, D = giờ dư năm trước.

```
nếu T ≥ Q:        kết quả = T − Q
nếu M ≤ T < Q:    kết quả = T + min(D, Q − M) − Q      (giờ dư chỉ bù phần chênh Q − M)
nếu T < M:        kết quả = T − Q                      (không được dùng giờ dư)
```

**Giờ dư bảo lưu cho năm sau (cột 183).**

```
giờ dư đã dùng = min(D, Q − M) nếu M ≤ T < Q, ngược lại 0
bảo lưu        = (D − giờ dư đã dùng) + max(0, T − Q)
```

**Điều kiện CĐLV 2 (cột 182).**

```
nếu CĐLV ≠ 2:  "Không xét"
ngược lại:     "Thỏa điều kiện" nếu có giờ VAI CHÍNH ở ít nhất một loại sau, ngược lại "KHÔNG THỎA ĐK":
               bài báo Q1, Q2, Q3, Q4 Scimago, SCIE chưa xếp hạng Q, Scopus chưa xếp hạng Q (TGC);
               đề tài Nhà nước, Nafosted, Bộ/Sở ký hợp đồng hoặc nghiệm thu đạt (CN)
```

Phần này trả lời các điểm chờ trong kế hoạch như sau:
- **X2** (giờ dư) đã có câu trả lời.
- **X4** (CĐLV) đã có công thức.
- **X3** (hệ số ×1,1) không thấy trong công thức nào. Xem mục 6.

## 5. Mức cấu hình quan sát được

Các số dưới đây là số đếm tổng hợp, không gắn với cá nhân nào.

- **Định mức theo CĐLV:** CĐLV 1 phổ biến nhất là 600, CĐLV 2 là 900, CĐLV 3 là 150. Ngoài ra còn các mức 690, 780 (CĐLV 1) và 810, 990, 1080 (CĐLV 2). Quy tắc sinh ra các mức này **chưa rõ**, có thể theo chức danh hoặc hạng.
- **Miễn/giảm:** từ 1/24 đến 1 (miễn toàn bộ). Các nhóm lý do: đi học tiến sĩ trong nước hoặc nước ngoài, học cao cấp chính trị, tập sự hoặc thử việc, mới vào cơ quan giữa năm.
- **Tỷ lệ kiêm nhiệm:** có các mức 0,15 đến 0,95 (thường gặp 0,8; 0,85; 0,7), tra theo Phụ lục 4 quy chế.

## 6. Điều chỉnh thiết kế (bổ sung tài liệu 15, 16)

| # | Bảng / model | Thay đổi | Lý do |
| --- | --- | --- | --- |
| E1 | `LOAI_HOAT_DONG_NCKH` / `edu.hr.research.activity` | `cach_chia` thêm giá trị `nhap_tay`: không cần giờ chuẩn, người duyệt nhập giờ (bắt buộc lý do) | 3 loại "do BGH phê duyệt" không có giờ chuẩn |
| E2 | như trên | Thêm `nhan_thanh_vien` (`ĐTG`, `TV`) → `member_label`; thêm cờ `tinh_dk_cdlv2` → `counts_for_regime2` | Nhãn vai trong file; điều kiện CĐLV 2 |
| E3 | `TONG_HOP_NCKH_NAM` / `edu.hr.research.summary` | Thêm `che_do_lam_viec` → `work_regime` (`1`, `2`, `3`); `gio_toi_thieu_moi` → `min_new_hours` (tính lưu); `gio_du_da_dung` → `carried_used` (tính lưu); `gio_du_bao_luu` → `carry_forward` (tính lưu); `kiem_tra_cdlv2` → `regime2_check` (`not_applicable`, `ok`, `not_ok`, tính lưu) | Cột 172, 178, 182, 183 |
| E4 | như trên | `ket_qua` tính theo công thức 3 nhánh ở mục 4, thay cho công thức cũ "tổng giờ + giờ dư − định mức" | Đúng với file |
| E5 | Cấu hình (`ir.config_parameter` hoặc trường trên `edu.hr.academic.year`) | Ngưỡng giờ tối thiểu mới, mặc định 600, Admin sửa được | Không viết cứng số 600 |
| E6 | `edu.hr.research.summary` | Năm học mới tự lấy `gio_du_nam_truoc` từ `carry_forward` của năm trước nếu có, Admin sửa được | Sheet Dư |
| E7 | Dữ liệu khởi tạo | Nạp file CSV 103 loại vào `data/` của `edu_hr_research` với `noupdate="1"`; gắn năm học từ 2025-2026, chỉnh được | X1 |

Tổng hợp chỉ tính bản ghi đã duyệt và có ghi danh HCMUTE, như đã chốt. File Excel không có cột ghi danh, nên quy tắc này giữ nguyên theo quyết định của Thiện.

## 7. Còn cần Thiện xác nhận

| Mã | Câu hỏi | Mặc định |
| --- | --- | --- |
| Y1 | Các mức định mức 690, 780, 810, 990, 1080 sinh ra theo quy tắc nào (chức danh, hạng)? | Admin nhập định mức từng người; gợi ý 600, 900, 150 theo CĐLV |
| Y2 | Loại chỉ có một cột (báo cáo, chuyển giao, hỗ trợ…) khi nhiều người cùng làm thì chia thế nào? | Mỗi người đủ giờ |
| Y3 | Cột "TBT tạp chí QT khác (150 giờ)" có phải là "Phó TBT tạp chí QT khác" không? | Ghi như file, đánh dấu cần xác nhận |
| Y4 | Đề tài cơ sở có tên theo năm ("2024, nghiệm thu sau 7/2025") có cần giữ đúng tên mỗi năm không, hay gộp thành "Đề tài cấp cơ sở"? | Giữ như file cho năm 2025-2026 |
| X3 | Hệ số ×1,1 áp dụng ở đâu? (Không thấy trong công thức; mức 990 = 900 × 1,1 có thể liên quan) | Không có hệ số |

---

## 8. Prompt bổ sung cho Claude Code

Dán sau prompt G2 (hoặc dùng riêng nếu G2 đã xong):

```
Đọc documentation/edu_hr/18_quy_dinh_tu_file_excel_nckh.md và file
documentation/edu_hr/du-lieu-khoi-tao/loai_hoat_dong_nckh_2025_2026.csv.
Áp dụng các điều chỉnh E1, E2, E7 cho module edu_hr_research:
- research.activity: thêm split_method 'manual' (nhap_tay, không cần standard_hours, người duyệt nhập giờ có lý do),
  member_label, counts_for_regime2.
- Tạo data/research_activity_data.xml (noupdate="1") từ file CSV: 16 nhóm (research.group, sequence theo thứ tự
  xuất hiện) và 103 loại (research.activity). cot_excel và ghi_chu đưa vào trường ghi chú nội bộ (note).
  Đánh dấu counts_for_regime2 = True cho: Tạp chí Q1, Q2, Q3, Q4 Scimago, SCIE chưa xếp hạng Q, Scopus chưa xếp hạng Q,
  và "Đề tài được ký hợp đồng", "Đề tài được nghiệm thu đạt" của 3 nhóm Đề tài cấp Nhà nước, Nafosted, Bộ/Sở.
  year_from_id để trống (Admin gán năm học sau khi cài), không tạo năm học giả trong dữ liệu.
- Test: nạp đủ 16 nhóm, 103 loại; chia giờ với p = 0,3 khớp ví dụ: H=800, C=1, N=3 thì vai chính 30%*800 + 70%*800/3,
  thành viên 70%*800/3; loại manual không cần giờ chuẩn nhưng bắt buộc giờ điều chỉnh khi duyệt.
Không dùng bất kỳ dữ liệu cá nhân nào; file Excel gốc không có trong repo.
```

Dán sau prompt G3 (hoặc dùng riêng nếu G3 đã xong):

```
Đọc documentation/edu_hr/18_quy_dinh_tu_file_excel_nckh.md mục 4 và 6.
Áp dụng E3, E4, E5, E6 cho edu.hr.research.summary:
- Thêm work_regime (selection '1','2','3'), min_new_hours, carried_used, carry_forward, regime2_check (đều tính lưu
  trừ work_regime).
- effective_quota = quota*(1-reduction_rate)*(concurrent_rate nếu > 0, ngược lại 1).
- min_new_hours = min(effective_quota, ngưỡng cấu hình, mặc định 600; đặt trên edu.hr.academic.year trường
  min_new_hours_cap, mặc định 600).
- balance theo 3 nhánh: T>=Q: T-Q; M<=T<Q: T+min(D,Q-M)-Q; T<M: T-Q. result = done nếu balance >= 0.
- carried_used = min(D, Q-M) nếu M<=T<Q, ngược lại 0; carry_forward = (D - carried_used) + max(0, T-Q).
- regime2_check: work_regime != '2' -> not_applicable; ngược lại ok nếu nhân sự có giờ vai chính (role main) đã duyệt
  ở loại có counts_for_regime2 trong năm học, ngược lại not_ok.
- Khi tạo tổng hợp năm học mới: carried_hours mặc định = carry_forward của năm học liền trước (nếu có), Admin sửa được.
- Test đủ các nhánh với số biên: T=Q, T=M, T<M có D lớn, D=0, Q<600, Q>600, concurrent_rate=0 và 0.8,
  reduction_rate=1 (miễn toàn bộ), regime 1 và 2.
Cập nhật tài liệu RD (TONG_HOP_NCKH_NAM, LOAI_HOAT_DONG_NCKH) cho khớp các cột mới.
```
