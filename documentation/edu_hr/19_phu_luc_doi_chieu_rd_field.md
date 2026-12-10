# Phụ lục: đối chiếu RD ↔ field của `edu_hr_research` và `edu_hr_kpi`

Cập nhật theo từng giai đoạn. Căn cứ: sơ đồ hợp nhất ("DFD, ERD, RD hợp nhất", tài liệu số 3), bảng ánh xạ ở mục 3.2 của `16_ke_hoach_trien_khai_nckh_kpi.md` và điều chỉnh E1–E7 ở `18_quy_dinh_tu_file_excel_nckh.md`. Quy ước đã chốt 10/12/2026: tên model và field bằng tiếng Anh theo bảng ánh xạ ở tài liệu 16; tên cột RD giữ không dấu để đối chiếu. Cột kỹ thuật của Odoo (`id`, `create_uid`, `create_date`, `write_uid`, `write_date`) không liệt kê.

Trạng thái: **GĐ1** (năm học, nhóm, loại hoạt động) và **GĐ2** (bản ghi NCKH, người tham gia; mục 5, 6) và **GĐ3** (tổng hợp năm học, lịch sử khóa; mục 8, 9) và **GĐ4** (khung KPI: bộ tiêu chí, tiêu chí, thang xếp loại; mục 11–14). Các bảng còn lại bổ sung ở giai đoạn làm tới chúng.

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

## 4. Điểm lệch có chủ đích so với RD (GĐ1; GĐ2 ở mục 7)

1. Tên model/field bằng tiếng Anh, khóa giá trị Selection khác RD (bảng trên) theo quyết định 10/12/2026.
2. Thêm cột kỹ thuật `company_id` trên cả ba bảng (cho `ir.rule`) và `active` trên nhóm hoạt động.
3. Thêm `manual`, `member_label`, `counts_for_regime2`, `note` theo tài liệu 18 (E1, E2). Tài liệu 3 cần cập nhật tương ứng (do Thiện sửa).
4. `edu.hr.research.activity.name` không UNIQUE vì dữ liệu nguồn có tên trùng trong một nhóm. Nếu RD sau này đặt UNIQUE(nhom_id, ten) thì phải gộp hoặc đổi tên hai dòng đó trước (điểm Y3 của tài liệu 18).

## 5. BAN_GHI_NCKH → `edu.hr.research.record` (bảng `edu_hr_research_record`) – GĐ2

| Cột RD | Field | Kiểu | Ràng buộc RD | Ràng buộc trong mã |
| --- | --- | --- | --- | --- |
| nam_hoc_id | `year_id` | Many2one | NOT NULL | `required`, `ondelete='restrict'`; loại hoạt động phải hiệu lực trong năm học (`_check_activity_year`) |
| loai_hoat_dong_id | `activity_id` | Many2one | NOT NULL | `required`; `group_id` (liên quan, lưu) lấy từ loại hoạt động để lọc/nhóm |
| ten | `name` | Char | NOT NULL | `required`, bỏ khoảng trắng thừa (`_check_name` chặn tên rỗng) |
| so_luong | `quantity` | Float | mặc định 1 | `CHECK(quantity > 0)` |
| tong_so_nguoi | `total_people` | Integer | ≥ 1 | `CHECK(total_people >= 1)`; không nhỏ hơn số người trong trường (`_check_total_people`); mặc định 1 |
| ghi_danh_hcmute | `hcmute_affiliated` | Boolean | — | mặc định có |
| thong_tin_xuat_ban | `publication_info` | Char | — | tùy chọn |
| nguoi_ke_khai_id | `declarant_id` | Many2one `hr.employee` | NOT NULL | do máy chủ đặt từ tài khoản đang đăng nhập (kê khai hộ thì do Admin chọn); phải còn đang công tác (`_check_declarant_active`) |
| trang_thai | `state` | Selection | nháp, chờ duyệt, trả lại, đã duyệt | `draft`, `submitted`, `returned`, `approved`; chỉ đổi qua các hàm chuyển trạng thái trong cổng `state_write` |
| ly_do_tra_lai | `return_reason` | Text | — | `CHECK` bắt buộc khi `returned`; ≤ 1000 ký tự |
| nguoi_duyet_id | `approved_by` | Many2one `res.users` | — | `CHECK` bắt buộc khi `approved` |
| ngay_duyet | `approved_at` | Datetime | — | đặt cùng `approved_by` |
| — | `participant_ids`, `company_id` | One2many, Many2one | không vẽ trong RD | `company_id` cho `ir.rule` công ty |
| — | `participant_count`, `main_count`, `counted_total`, `hours_issue`, `duplicate_warning` | tính, không lưu | không vẽ trong RD | hiển thị và cảnh báo (trùng tên cùng năm học chỉ là cảnh báo mềm) |

Kế thừa `mail.thread` để ghi chuyển trạng thái; mọi chuyển trạng thái còn ghi `edu.hr.audit.log` (`source='research'`). Không có tệp đính kèm (K2).

## 6. THAM_GIA_NCKH → `edu.hr.research.participant` (bảng `edu_hr_research_participant`) – GĐ2

| Cột RD | Field | Kiểu | Ràng buộc RD | Ràng buộc trong mã |
| --- | --- | --- | --- | --- |
| ban_ghi_id | `record_id` | Many2one | NOT NULL, cascade | `required`, `ondelete='cascade'` |
| nhan_su_id | `employee_id` | Many2one `hr.employee` | NOT NULL | `required`, `ondelete='restrict'`; nhân sự phải còn đang công tác khi thêm; `UNIQUE(record_id, employee_id)` |
| vai_tro | `role` | Selection | chính, thành viên | `main`, `member` |
| gio_tinh | `computed_hours` | Float (16,4) | tính lưu | công thức hàm `share_hours` (tài liệu 15 §4.2, 18 §4); thiếu giờ chuẩn hoặc loại `manual` thì để 0 và đánh dấu `needs_adjustment` |
| gio_dieu_chinh | `adjusted_hours` | Float (16,4) | — | `CHECK(adjusted_hours >= 0)`; chỉ người duyệt/Admin sửa, không sửa khi đã duyệt |
| ly_do_dieu_chinh | `adjust_reason` | Char | — | bắt buộc khi có giờ điều chỉnh; **có lý do thì giờ điều chỉnh thay giờ tính theo bảng** (khóa phân biệt "đã điều chỉnh") |
| gio_duoc_tinh | `counted_hours` | Float (16,4) | tính lưu | = `adjusted_hours` nếu `adjust_reason` không rỗng, ngược lại `computed_hours` |
| — | `needs_adjustment`, `year_id`, `record_state`, `company_id` | tính / liên quan lưu | không vẽ trong RD | `year_id`, `record_state` lưu để tổng hợp GĐ3 và lọc; `company_id` cho `ir.rule` |

Bảng giá trị: BAN_GHI_NCKH.trang_thai nháp, chờ duyệt, trả lại, đã duyệt → `draft`, `submitted`, `returned`, `approved`; THAM_GIA_NCKH.vai_tro chính, thành viên → `main`, `member`.

## 7. Điểm lệch có chủ đích so với RD (GĐ2)

1. Giữ trạng thái **Trả lại** (`returned`) như RD; không quay về nháp. Nhân sự sửa rồi gửi duyệt lại.
2. Thêm `group_id` (liên quan, lưu), `company_id`, và các trường tính ở mục 5, 6; không có trong RD.
3. Số người chia giờ N = `max(total_people, số dòng tham gia, 1)`; số người vai chính C = số **dòng** vai chính (tác giả chính ngoài trường không có dòng nên không được đếm vào C).
4. Người duyệt xác định theo **đơn vị công tác chính hiện tại** của người kê khai; Admin kiêm Phụ trách được duyệt cả bản ghi có tên mình; người giữ vai theo phạm vi (Trưởng/Phó đơn vị, Thư ký khoa) khi là người kê khai thì chỉ Admin duyệt. Khi Admin duyệt bản ghi có tên mình (người kê khai hoặc người tham gia) hệ thống **không chặn** nhưng ghi riêng một dòng nhật ký "NCKH: người duyệt tự duyệt bản ghi của chính mình" (`edu.hr.audit.log`, `source='research'`) và một tin trong chatter của bản ghi (Thiện chốt 10/12/2026).
5. Mở lại bản ghi đã duyệt chỉ Admin, bắt buộc lý do, có nhật ký. Khóa theo năm học đòi lý do để GĐ3.
6. Hiệu trưởng và Phó Hiệu trưởng chưa có quyền xem NCKH ở GĐ2; chuyển sang GĐ4 cùng phần thống kê (Thiện chốt 10/12/2026).
7. Điểm lệch 1, 2, 3 (trạng thái trả lại; người duyệt theo đơn vị công tác chính; giao diện duyệt trong tab Trang cá nhân), 6 (giờ điều chỉnh cần lý do; trùng tên chỉ cảnh báo) và 7 (người nghỉ việc giữ bản ghi, không thêm mới) đã được Thiện chấp nhận 10/12/2026.

## 8. TONG_HOP_NCKH_NAM → `edu.hr.research.summary` (bảng `edu_hr_research_summary`) – GĐ3

| Cột RD | Field | Kiểu | Ràng buộc RD | Ràng buộc trong mã |
| --- | --- | --- | --- | --- |
| nhan_su_id | `employee_id` | Many2one `hr.employee` | NOT NULL | `required`, `restrict`; không đổi sau khi tạo; `UNIQUE(employee_id, year_id)` |
| nam_hoc_id | `year_id` | Many2one | NOT NULL | `required`, `restrict`; không đổi sau khi tạo |
| dinh_muc | `quota` | Float (16,4) | Admin nhập | `CHECK(quota >= 0)`, ≤ 100000; 0 nghĩa là chưa nhập |
| ty_le_mien_giam | `reduction_rate` | Float | 0..1 | `CHECK(0..1)` |
| ly_do_mien_giam | `reduction_reason` | Char | — | bắt buộc khi `reduction_rate > 0` |
| ty_le_kiem_nhiem | `concurrent_rate` | Float | 0 = không kiêm nhiệm | `CHECK(0..1)` |
| dinh_muc_thuc_tinh | `effective_quota` | Float, tính lưu | tính | `quota × (1 − reduction_rate) × (concurrent_rate nếu > 0, ngược lại 1)` |
| tong_gio_thuc_hien | `total_hours` | Float, tính lưu | tính | tổng `counted_hours` của người đó trong bản ghi Đã duyệt, có ghi danh HCMUTE, cùng năm học; tính lại khi duyệt/mở lại bản ghi và bằng nút "Tính lại tổng giờ" |
| ket_qua | `balance` | Float, tính lưu | tính | `total_hours − effective_quota` (âm là thiếu) |
| danh_gia | `result` | Selection, tính lưu | `done`, `not_done` | `done` (Hoàn thành) nếu `total_hours ≥ effective_quota` (so làm tròn 2 số lẻ), `not_done`, thêm `no_quota` khi `quota = 0` |
| gio_du_nam_truoc | — | — | — | **không có** (Q18: không bảo lưu giờ dư) |
| — | `surplus_hours` | Float, tính lưu | không vẽ trong RD | `max(0, balance)`, chỉ ghi nhận trong năm học đó |
| — | `unit_frozen`, `snapshot_department_id` | Boolean, Many2one `hr.department` | không vẽ trong RD | **ảnh chụp đơn vị**: ghi khi khóa năm học (đơn vị chính của nhân sự lúc khóa), bỏ khi mở khóa; chỉ máy chủ ghi |
| — | `department_id`, `faculty_id` | Many2one, tính lưu | không vẽ trong RD | đơn vị dùng để thống kê: năm đã khóa = `snapshot_department_id`; năm chưa khóa = đơn vị chính hiện tại của nhân sự (đổi khi điều chuyển); `faculty_id` suy ra từ cây đơn vị |
| — | `record_count`, `company_id` | Integer tính lưu, Many2one | không vẽ trong RD | số công trình đã duyệt; cột kỹ thuật `ir.rule` |

Ghi trực tiếp (ORM) chỉ Admin kiêm Phụ trách; năm học khóa thì không tạo, sửa, xóa dòng. Không xóa dòng đã có công trình được duyệt. Dòng được tạo tự động khi bản ghi được duyệt (cho mọi người tham gia) hoặc bằng nút "Tạo dòng tổng hợp cho giảng viên" trên form năm học (giảng viên đang công tác chưa có dòng).

## 9. Lịch sử khóa năm học → `edu.hr.academic.year.log` (không có trong RD) – GĐ3

| Field | Kiểu | Ghi chú |
| --- | --- | --- |
| `year_id` | Many2one, cascade | năm học |
| `action` | Selection `lock`, `unlock` | thao tác |
| `reason` | Text | bắt buộc khi mở khóa (≥ 5 ký tự, ≤ 1000); trống khi khóa |
| `user_id`, `create_date` | Many2one `res.users`, Datetime | người và thời điểm |

Chỉ thêm, không sửa, không xóa (kể cả Admin). Mở khóa luôn đi qua hộp thoại `edu.hr.academic.year.unlock.wizard`; còn ghi một tin vào chatter của năm học.

## 10. Điểm lệch có chủ đích so với RD (GĐ3, GĐ4)

Thiện đã chấp nhận các điểm 1–4 ngày 10/12/2026 để đối chiếu RD (điểm 3 và 4 được ghi riêng theo yêu cầu).

1. **Bỏ `gio_du_nam_truoc`** và mọi trường bảo lưu giờ dư (Q18); không có CĐLV, hệ số, giờ tối thiểu mới (Q19, Q20). Tài liệu 3 (RD hợp nhất) cần sửa tương ứng (do Thiện sửa).
2. **`result` thêm giá trị `no_quota`** (Chưa nhập định mức): người chưa có định mức không bị coi là Hoàn thành hay Không hoàn thành. RD chỉ có `done`, `not_done`.
3. **Nút "Tạo dòng tổng hợp" chỉ tạo cho giảng viên đang công tác** (cờ `is_lecturer`, `work_status = active`). Chuyên viên có dòng khi có công trình được duyệt hoặc Admin tạo tay. (Chấp nhận 10/12/2026.)
4. **Hiệu trưởng, Phó Hiệu trưởng xem thống kê ở GĐ4**, chỉ số liệu tổng hợp (không danh sách từng người, không chi tiết bản ghi). (Chấp nhận 10/12/2026.)
5. **Ảnh chụp đơn vị** (cột `unit_frozen`, `snapshot_department_id`) không có trong RD; ghi khi khóa năm học, bỏ khi mở khóa. Thống kê, báo cáo và phạm vi xem của Trưởng/Phó đơn vị đối với năm đã khóa đọc đơn vị đã chụp; năm chưa khóa đọc đơn vị chính hiện tại. Người chuyển đi sau khi khóa vẫn thuộc đơn vị cũ; người mới chuyển đến chưa tính vào đơn vị mới của năm đã khóa. (Thay lệch "không chụp lại đơn vị" của lần báo cáo trước.)
6. Báo cáo in (PDF) chỉ Admin.

## 11. BO_TIEU_CHI → `edu.hr.kpi.template` (bảng `edu_hr_kpi_template`) – GĐ4

| Cột RD | Field | Kiểu | Ràng buộc RD | Ràng buộc trong mã |
| --- | --- | --- | --- | --- |
| ten | `name` | Char | NOT NULL | `UNIQUE(name)`, bỏ khoảng trắng thừa; đổi được khi còn Nháp |
| nhom_ap_dung | `staff_group` | Selection | giảng viên, chuyên viên | `lecturer`, `staff`; đổi được khi còn Nháp |
| trang_thai | `state` | Selection | nháp, đã ban hành, ngừng dùng | `draft`, `published`, `retired`; chỉ đổi qua nút Ban hành / Ngừng dùng (Admin kiêm Phụ trách) |
| — | `criterion_ids`, `band_ids` (không đặt `rating_ids` vì trùng trường của module `rating` trên mail.thread) | One2many | — | sao chép theo bộ (`copy=True`) |
| — | `total_weight`, `criterion_count` | tính, không lưu | không vẽ trong RD | hiển thị và cảnh báo trên form |
| — | `published_by`, `published_at`, `note`, `company_id` | | không vẽ trong RD | người/ngày ban hành; ghi chú; cột `ir.rule` công ty |

Ban hành khi: có ít nhất một tiêu chí, **tổng trọng số = 100** (so làm tròn 2 số lẻ), và **chưa có bộ nào khác của cùng nhóm đang ban hành** (cho bộ cũ ngừng dùng trước; nhóm khác không ảnh hưởng). Bộ đã ban hành hoặc ngừng dùng không sửa tiêu chí, thang, tên, nhóm; không xóa; sao chép thành bộ nháp mới để chỉnh. Không có bộ tiêu chí minh họa (Q6).

## 12. TIEU_CHI → `edu.hr.kpi.criterion` (bảng `edu_hr_kpi_criterion`) – GĐ4

| Cột RD | Field | Kiểu | Ràng buộc RD | Ràng buộc trong mã |
| --- | --- | --- | --- | --- |
| bo_tieu_chi_id | `template_id` | Many2one, cascade | NOT NULL | `required`, `ondelete='cascade'` |
| ma | `code` | Char | NOT NULL | `UNIQUE(template_id, code)` |
| ten | `name` | Char | NOT NULL | `required` |
| trong_so | `weight` | Float (16,2) | > 0 | `CHECK(weight > 0 AND weight <= 100)` |
| kieu_do | `measure` | Selection | số lượng, %, giờ, đạt/không đạt | `count`, `percent`, `hours`, `pass_fail` |
| don_vi_do | `uom` | Char | — | tùy chọn |
| chi_tieu | `target` | Float (16,2) | > 0 | `CHECK(target >= 0)`; phải > 0 trừ `pass_fail` (`@api.constrains`) |
| nguon | `source` | Selection | nhập tay, giờ NCKH | `manual`, `research_hours`; `research_hours` bắt buộc kiểu đo `hours` |
| thu_tu | `sequence` | Integer | — | mặc định 10 |
| — | `company_id` | liên quan, lưu | không vẽ trong RD | `ir.rule` công ty |

## 13. THANG_XEP_LOAI → `edu.hr.kpi.rating` (bảng `edu_hr_kpi_rating`) – GĐ4

| Cột RD | Field | Kiểu | Ràng buộc RD | Ràng buộc trong mã |
| --- | --- | --- | --- | --- |
| bo_tieu_chi_id | `template_id` | Many2one, cascade | NOT NULL | `required`, `ondelete='cascade'` |
| ten_muc | `name` | Char | NOT NULL | `UNIQUE(template_id, name)` |
| diem_tu, diem_den | `score_from`, `score_to` | Float (16,2) | 0..100, từ ≤ đến | `CHECK(0 <= from <= to <= 100)`; **các khoảng không chồng nhau** trong cùng bộ (`@api.constrains`, chạm biên cũng là chồng); không bắt buộc phủ kín 0..100; chưa có thang thì xếp loại để trống |

## 14. Điểm lệch có chủ đích so với RD (GĐ4, khung KPI)

1. Mỗi nhóm chỉ một bộ **đang ban hành** tại một thời điểm (Q6: "mỗi nhóm một bộ tiêu chí"); đổi bộ = ngừng dùng bộ cũ rồi ban hành bộ mới. Quy tắc này do tôi đặt khi hiện thực hóa Q6, chưa nằm trong RD.
2. Bộ đã ban hành khóa ngay (không chờ có kỳ dùng): khi chưa có kỳ đánh giá, cách khóa an toàn nhất; quy tắc "bộ đã dùng trong kỳ không sửa" của tài liệu 16 G5.1 được thay bằng quy tắc chặt hơn này. Xét lại ở giai đoạn có kỳ nếu cần mở rộng.
3. Chưa có kỳ, phiếu, dòng phiếu, `edu.hr.kpi.line.research` (các bảng PHIEU_KPI, DONG_PHIEU_KPI, KY_DANH_GIA làm ở GĐ5 trở đi).
