# Phụ lục: đối chiếu RD ↔ field của `edu_hr_research` và `edu_hr_kpi`

Cập nhật theo từng giai đoạn. Căn cứ: sơ đồ hợp nhất ("DFD, ERD, RD hợp nhất", tài liệu số 3), bảng ánh xạ ở mục 3.2 của `16_ke_hoach_trien_khai_nckh_kpi.md` và điều chỉnh E1–E7 ở `18_quy_dinh_tu_file_excel_nckh.md`. Quy ước đã chốt 10/12/2026: tên model và field bằng tiếng Anh theo bảng ánh xạ ở tài liệu 16; tên cột RD giữ không dấu để đối chiếu. Cột kỹ thuật của Odoo (`id`, `create_uid`, `create_date`, `write_uid`, `write_date`) không liệt kê.

Trạng thái: **GĐ1** (năm học, nhóm, loại hoạt động). Các bảng còn lại bổ sung ở giai đoạn làm tới chúng.

## 1. NAM_HOC → `edu.hr.academic.year` (bảng `edu_hr_academic_year`)

| Cột RD | Field | Kiểu | Ràng buộc RD | Ràng buộc trong mã |
| --- | --- | --- | --- | --- |
| id | `id` | PK | NOT NULL | như RD |
| ten | `name` | Char | UNIQUE, NOT NULL, ví dụ 2025-2026 | `UNIQUE(name)`, `required`; bỏ khoảng trắng thừa |
| ngay_bat_dau | `date_start` | Date | mặc định 22/08 | `required`; mặc định 22/08 của năm học chứa hôm nay (giờ Bangkok) |
| ngay_ket_thuc | `date_end` | Date | mặc định 15/07 năm sau | `required`; `CHECK(date_end > date_start)`; không chồng ngày với năm học khác (`@api.constrains`) |
| trang_thai | `state` | Selection | mở, khóa | `open` (mở), `locked` (khóa); chỉ đổi bằng nút `action_lock` / `action_unlock` (Admin kiêm Phụ trách) |
| — | `company_id` | Many2one | không vẽ trong RD | cột kỹ thuật cho `ir.rule` công ty; để trống = dùng chung |

Thêm ngoài RD: kế thừa `mail.thread` để ghi lại người khóa/mở khóa (tracking `state`, `name`, `date_start`, `date_end`). Năm học đã khóa không sửa tên và thời gian, không xóa được.

## 2. NHOM_HOAT_DONG_NCKH → `edu.hr.research.group` (bảng `edu_hr_research_group`)

| Cột RD | Field | Kiểu | Ràng buộc RD | Ràng buộc trong mã |
| --- | --- | --- | --- | --- |
| id | `id` | PK | NOT NULL | như RD |
| ten | `name` | Char | UNIQUE, NOT NULL | `UNIQUE(name)`; thêm kiểm tra không phân biệt hoa/thường và khoảng trắng (mixin `edu.hr.catalog.mixin` của `edu_hr`) |
| thu_tu | `sequence` | Integer | — | mặc định 10; dữ liệu khởi tạo 10, 20, … 160 theo thứ tự trong file nguồn |
| — | `active` | Boolean | không vẽ trong RD | từ mixin danh mục; dùng để ngưng nhóm |
| — | `company_id` | Many2one | không vẽ trong RD | cột kỹ thuật cho `ir.rule` công ty |

## 3. LOAI_HOAT_DONG_NCKH → `edu.hr.research.activity` (bảng `edu_hr_research_activity`)

| Cột RD | Field | Kiểu | Ràng buộc RD | Ràng buộc trong mã |
| --- | --- | --- | --- | --- |
| id | `id` | PK | NOT NULL | như RD |
| nhom_id | `group_id` | Many2one | FK → NHOM_HOAT_DONG_NCKH, NOT NULL | `required`, `ondelete='restrict'` |
| ten | `name` | Char | NOT NULL | `required`; **không** UNIQUE (file nguồn có hai dòng cùng tên trong một nhóm: "TBT tạp chí QT khác") |
| gio_chuan | `standard_hours` | Float | — | `CHECK(standard_hours IS NULL OR standard_hours >= 0)`; để trống với loại `manual` |
| don_vi_tinh | `unit` | Selection | cong_trinh, tin_chi, lan, du_an | xem bảng giá trị bên dưới |
| cach_chia | `split_method` | Selection | chinh_chung, chia_deu, moi_nguoi | xem bảng giá trị; thêm `manual` (E1) |
| ty_le_vai_chinh | `main_ratio` | Float | — | `CHECK` từ 0 đến 1; chỉ dùng cho `main_shared` |
| nhan_vai_chinh | `main_label` | Selection | TGC, CN, CB | bắt buộc khi `split_method = main_shared` |
| nam_hoc_tu_id | `year_from_id` | Many2one | FK → NAM_HOC, NULL được | `ondelete='restrict'` |
| nam_hoc_den_id | `year_to_id` | Many2one | FK → NAM_HOC, NULL được; rỗng = còn hiệu lực | `ondelete='restrict'`; năm bắt đầu không sau năm kết thúc |
| dang_dung | `active` | Boolean | — | mặc định `True` |
| — | `member_label` | Selection | thêm theo E2 (`ĐTG`, `TV`) | nhãn vai thành viên |
| — | `counts_for_regime2` | Boolean | thêm theo E2 | loại tính vào điều kiện CĐLV 2 |
| — | `note` | Text | thêm theo tài liệu 18 | ghi chú nội bộ: cột Excel nguồn và ghi chú của file |
| — | `company_id` | Many2one | không vẽ trong RD | cột kỹ thuật cho `ir.rule` công ty |
| — | `is_configured` | Boolean (tính, không lưu) | — | "đủ cấu hình": loại `manual`, hoặc có giờ chuẩn > 0 (và có nhãn vai chính nếu `main_shared`) |

### Bảng giá trị (RD → mã)

| Cột | Giá trị RD | Giá trị trong mã |
| --- | --- | --- |
| don_vi_tinh | cong_trinh | `work` |
| don_vi_tinh | tin_chi | `credit` |
| don_vi_tinh | lan | `time` |
| don_vi_tinh | du_an | `project` |
| cach_chia | chinh_chung | `main_shared` |
| cach_chia | chia_deu | `equal` |
| cach_chia | moi_nguoi | `each_full` |
| cach_chia | nhap_tay (tài liệu 18, E1) | `manual` |
| nhan_thanh_vien | ĐTG, TV (tài liệu 18, E2) | `DTG`, `TV` |
| NAM_HOC.trang_thai | mở, khóa | `open`, `locked` |

## 4. Điểm lệch có chủ đích so với RD (GĐ1)

1. Tên model/field bằng tiếng Anh, khóa giá trị Selection khác RD (bảng trên) theo quyết định 10/12/2026.
2. Thêm cột kỹ thuật `company_id` trên cả ba bảng (cho `ir.rule`) và `active` trên nhóm hoạt động.
3. Thêm `manual`, `member_label`, `counts_for_regime2`, `note` theo tài liệu 18 (E1, E2). Tài liệu 3 cần cập nhật tương ứng (do Thiện sửa).
4. `edu.hr.research.activity.name` không UNIQUE vì dữ liệu nguồn có tên trùng trong một nhóm. Nếu RD sau này đặt UNIQUE(nhom_id, ten) thì phải gộp hoặc đổi tên hai dòng đó trước (điểm Y3 của tài liệu 18).
