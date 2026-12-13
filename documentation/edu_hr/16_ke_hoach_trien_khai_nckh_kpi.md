# Kế hoạch triển khai NCKH và KPIs cho Claude Code

Bản ngày 10/12/2026. Căn cứ: sơ đồ hợp nhất của Thiện "DFD, ERD, RD hợp nhất: quản lý nhân sự, NCKH và KPIs" (https://claude.ai/artifact/8SC26HWM2zzKsMUwYssxST), thiết kế 15 (`15_thiet_ke_nckh_kpi.md`) và mã nguồn nhánh `hoan-thien-edu-hr` (commit 57eae39b, edu_hr 19.0.2.13.0, 815 test).

Cách dùng: chép file này vào `documentation/edu_hr/16_ke_hoach_trien_khai_nckh_kpi.md`, chép thêm `15_thiet_ke_nckh_kpi.md`, rồi mở Claude Code tại thư mục repo và dán lời nhắc ở mục 8 cho từng giai đoạn. Mỗi giai đoạn là một phiên làm việc, kết thúc bằng test đạt và một commit.

---

## 1. Khác biệt giữa sơ đồ hợp nhất và thiết kế 15

| # | Điểm | Thiết kế 15 | Sơ đồ hợp nhất | Ảnh hưởng tới mã |
| --- | --- | --- | --- | --- |
| K1 | Tiến trình 9.0 Nghỉ việc và nghỉ hưu | Không có | Thêm 9.0 với 4 tiến trình con; D6 đổi tên "Lệnh điều chuyển, kiêm nhiệm và nghỉ việc" | **Không viết mã mới.** Đã có sẵn: `edu.hr.departure` (`models/departure.py`), lịch sử trạng thái `edu.hr.status.log`, tự khóa tài khoản (Disable) trong `res_users.py`, thu quyền phạm vi trong `scope_auto.py`. Chỉ cập nhật tài liệu |
| K2 | Minh chứng NCKH | Có minh chứng khi kê khai | **NCKH không có file đính kèm** | `edu.hr.research.record` không kế thừa `edu.hr.attachment.mixin`; bỏ ô minh chứng trên form và tab NCKH; bỏ chữ "minh chứng" ở luồng N3 của NCKH |
| K3 | Minh chứng KPI | Có minh chứng | Sơ đồ vẽ gắn với `DONG_PHIEU_KPI`; **Thiện chốt 10/12: KPI không cần minh chứng** | Không model nào của NCKH, KPIs kế thừa `edu.hr.attachment.mixin`; bỏ cột `bat_buoc_minh_chung` khỏi `TIEU_CHI`; cần sửa sơ đồ hợp nhất (bỏ liên kết `FILE_DINH_KEM` tới `DONG_PHIEU_KPI`, còn 6 liên kết đa hình) |
| K4 | 13 bảng mới | 13 bảng | 13 bảng, **trùng khớp từng cột, khóa ngoại và ràng buộc** | Không đổi |
| K5 | `LICH_SU_TRANG_THAI`, `NHAT_KY_THAY_DOI` | Không nhắc | Vẽ vào D4, D3 | Tương ứng `edu.hr.status.log`, `edu.hr.audit.log` đã có. Không đổi mã |
| K6 | Số luồng mức 0 | Ghi "10 luồng mới" | 9 luồng mới, tổng 21 | Chỉ sửa tài liệu |

**Trả lời các câu hỏi trong sơ đồ hợp nhất** (mục "Cần Thiện xác nhận"):

- *Ai nhập lệnh nghỉ việc:* mã hiện tại chỉ cho Admin kiêm Phụ trách nhân sự (`departure.py`, dòng 70: "Chỉ Admin kiêm Phụ trách nhân sự được quản lý quyết định nghỉ việc và nghỉ hưu"), có đính kèm file quyết định. Giả định trong sơ đồ đúng với mã.
- *Minh chứng KPI:* Thiện chốt ngày 10/12 là không cần (K3).
- *Hai bảng có dấu \*:* xếp như sơ đồ là hợp lý, không ảnh hưởng mã.

---

## 2. Quy tắc bắt buộc cho Claude Code

Claude Code phải đọc `CLAUDE.md` của repo trước. Tóm tắt những điều kế hoạch này dựa vào:

1. Không sửa mã Odoo core, OpenEduCat core.
2. Test chỉ chạy trên DB tạm `edu_hr_test*` bằng `scripts\run_edu_hr_tests.ps1`. **Không** chạy test, `-u`, `-i` trên `odoo_education`.
3. Cài lên `odoo_education` chỉ ở giai đoạn G8, sau khi sao lưu DB và filestore đã kiểm (`backup_odoo_education.ps1 -RequireStopped -VerifyAttachments`) và Thiện đồng ý trong lần đó.
4. Không đọc, in, ghi mật khẩu, khóa, `odoo.conf`. Không gửi email thật.
5. **Không thêm trường lên `hr.employee`, không thêm nhóm quyền mới.** Quan hệ đi từ model mới tới `hr.employee`.
6. Không dùng dữ liệu trong file Excel thống kê giờ NCKH của Thiện; test dùng dữ liệu giả. Không commit file đó.
7. File `.ps1` lưu UTF-8 có BOM. Chạy Python của Odoo với `PYTHONUTF8=1`.
8. Chỉ commit khi Thiện bảo; không commit `*.dump`, `*.zip`, `backups\`, `odoo.conf*`.
9. Báo cáo trung thực số test đạt/lỗi; cập nhật `STATUS.md` cuối mỗi giai đoạn.

---

## 3. Kiến trúc

| Module | Phụ thuộc | Nội dung | Cách nạp vào `odoo_education` |
| --- | --- | --- | --- |
| `edu_hr` (sửa nhỏ) | giữ nguyên | Điểm mở rộng tab Trang cá nhân: registry trong `personal_page.js`, vùng hiển thị trong `personal_page.xml`, hàm `_edu_extra_tabs()` trong `personal_view.py`; không đổi manifest, không đổi model, không đổi dữ liệu | Khởi động lại dịch vụ, **không** `-u` |
| `edu_hr_research` | `edu_hr` | Tiến trình 7.0, kho D7, D8; `edu.hr.academic.year` | `-i` |
| `edu_hr_kpi` | `edu_hr_research` | Tiến trình 8.0, kho D9, D10 | `-i` |

Tiến trình 6.0 mở rộng: báo cáo NCKH nằm trong `edu_hr_research`, báo cáo KPI nằm trong `edu_hr_kpi`, gắn vào menu Báo cáo sẵn có. Không sửa `dashboard.py`.

### 3.1 Cây thư mục

```
dev_addons/edu_hr_research/
  __init__.py, __manifest__.py
  models/  academic_year.py  research_group.py  research_activity.py
           research_record.py  research_participant.py  research_summary.py
           research_scope.py  (RPC theo phạm vi)  personal_tab.py  (_edu_extra_tabs)
           research_report.py
  security/ ir.model.access.csv  research_security.xml  (ir.rule company)
  views/   academic_year_views.xml  research_catalog_views.xml  research_record_views.xml
           research_summary_views.xml  research_report_views.xml  menus.xml
  data/    research_data.xml  (sequence, năm học hiện tại nếu chưa có)
  static/src/js/  research_tab.js  research_scope.js
  static/src/xml/ research_tab.xml  research_scope.xml
  static/tests/tours/ research_tour.js
  tests/   common.py  test_academic_year.py  test_hours.py  test_record_flow.py
           test_research_scope.py  test_summary.py  test_personal_tab.py  test_install.py
dev_addons/edu_hr_kpi/
  (cấu trúc tương tự) models/ kpi_template.py  kpi_criterion.py  kpi_rating.py  kpi_period.py
           kpi_sheet.py  kpi_sheet_line.py  kpi_line_research.py  kpi_scope.py  personal_tab.py  kpi_report.py
  tests/   test_template.py  test_scoring.py  test_period_flow.py  test_kpi_scope.py
           test_personal_tab.py  test_install.py
```

### 3.2 Ánh xạ bảng RD sang model Odoo

Tên cột trong RD giữ không dấu cho tài liệu; trong mã dùng tên tiếng Anh theo phong cách `edu_hr`. Cột kỹ thuật Odoo (`company_id`, `create_uid`, `write_date`, `active`) không vẽ trong RD.

| Bảng RD | Model | Trường chính (RD → mã) |
| --- | --- | --- |
| NAM_HOC | `edu.hr.academic.year` | ten→`name`, ngay_bat_dau→`date_start` (mặc định 22/08), ngay_ket_thuc→`date_end` (15/07 năm sau), trang_thai→`state` (`open`, `locked`) |
| NHOM_HOAT_DONG_NCKH | `edu.hr.research.group` | ten→`name`, thu_tu→`sequence` |
| LOAI_HOAT_DONG_NCKH | `edu.hr.research.activity` | nhom_id→`group_id`, ten→`name`, gio_chuan→`standard_hours`, don_vi_tinh→`unit` (`work`, `credit`, `time`, `project`), cach_chia→`split_method` (`main_shared`, `equal`, `each_full`), ty_le_vai_chinh→`main_ratio`, nhan_vai_chinh→`main_label` (`TGC`, `CN`, `CB`), nam_hoc_tu_id→`year_from_id`, nam_hoc_den_id→`year_to_id`, dang_dung→`active` |
| BAN_GHI_NCKH | `edu.hr.research.record` | nam_hoc_id→`year_id`, loai_hoat_dong_id→`activity_id`, ten→`name`, so_luong→`quantity` (mặc định 1), tong_so_nguoi→`total_people`, ghi_danh_hcmute→`hcmute_affiliated`, thong_tin_xuat_ban→`publication_info`, nguoi_ke_khai_id→`declarant_id` (hr.employee), trang_thai→`state` (`draft`, `submitted`, `returned`, `approved`), ly_do_tra_lai→`return_reason`, nguoi_duyet_id→`approved_by` (res.users), ngay_duyet→`approved_at`. **Không có file đính kèm (K2)** |
| THAM_GIA_NCKH | `edu.hr.research.participant` | ban_ghi_id→`record_id` (cascade), nhan_su_id→`employee_id`, vai_tro→`role` (`main`, `member`), gio_tinh→`computed_hours` (tính lưu), gio_dieu_chinh→`adjusted_hours`, ly_do_dieu_chinh→`adjust_reason`, gio_duoc_tinh→`counted_hours` (tính lưu) |
| TONG_HOP_NCKH_NAM | `edu.hr.research.summary` | nhan_su_id→`employee_id`, nam_hoc_id→`year_id`, dinh_muc→`quota`, ty_le_mien_giam→`reduction_rate`, ly_do_mien_giam→`reduction_reason`, ty_le_kiem_nhiem→`concurrent_rate`, dinh_muc_thuc_tinh→`effective_quota`, gio_du_nam_truoc→`carried_hours`, tong_gio_thuc_hien→`total_hours`, ket_qua→`balance`, danh_gia→`result` (`done`, `not_done`) |
| BO_TIEU_CHI | `edu.hr.kpi.template` | ten→`name`, nhom_ap_dung→`staff_group` (`lecturer`, `staff`), trang_thai→`state` (`draft`, `published`, `retired`) |
| TIEU_CHI | `edu.hr.kpi.criterion` | bo_tieu_chi_id→`template_id` (cascade), ma→`code`, ten→`name`, trong_so→`weight`, kieu_do→`measure` (`count`, `percent`, `hours`, `pass_fail`), don_vi_do→`uom`, chi_tieu→`target`, nguon→`source` (`manual`, `research_hours`), thu_tu→`sequence` |
| THANG_XEP_LOAI | `edu.hr.kpi.rating` | bo_tieu_chi_id→`template_id` (cascade), ten_muc→`name`, diem_tu→`score_from`, diem_den→`score_to` |
| KY_DANH_GIA | `edu.hr.kpi.period` | nam_hoc_id→`year_id` (UNIQUE), ten→`name`, han_tu_danh_gia→`self_deadline`, han_don_vi_danh_gia→`unit_deadline`, trang_thai→`state` (`draft`, `running`, `locked`) |
| PHIEU_KPI | `edu.hr.kpi.sheet` | ky_id→`period_id`, nhan_su_id→`employee_id`, nhom→`staff_group`, bo_tieu_chi_id→`template_id`, don_vi_id→`department_id` (chụp), trang_thai→`state` (`in_progress`, `submitted`, `returned`, `evaluated`, `locked`), diem_tu_danh_gia→`self_score`, diem_don_vi→`unit_score`, diem_cuoi→`final_score`, xep_loai→`rating_name`, nhan_xet→`comment`, nguoi_danh_gia_id→`evaluator_id`, ngay_danh_gia→`evaluated_at` |
| DONG_PHIEU_KPI | `edu.hr.kpi.sheet.line` | phieu_id→`sheet_id` (cascade), tieu_chi_id→`criterion_id`, ten_tieu_chi→`name`, trong_so→`weight`, chi_tieu→`target`, ket_qua_tu_khai→`self_value`, ket_qua_xac_nhan→`unit_value`, ket_qua_ghi_de→`override_value`, ly_do_ghi_de→`override_reason`, diem_tu_khai→`self_points`, diem_xac_nhan→`unit_points`. **Không có file đính kèm (K3)** |
| DONG_PHIEU_NCKH | `edu.hr.kpi.line.research` | dong_phieu_id→`line_id` (cascade), tham_gia_id→`participant_id` (restrict), so_gio→`hours` |

Ràng buộc, chỉ mục: lấy đúng mục 4.2 và 4.3 của sơ đồ hợp nhất (SQL constraint cho UNIQUE và CHECK đơn giản; `@api.constrains` cho điều kiện liên bảng như tổng trọng số, không chồng năm học, không chồng khoảng xếp loại).

---

## 4. Quy tắc nghiệp vụ dùng trong mã

Giữ nguyên mục 4 và 5 của thiết kế 15. Nhắc lại phần mã phải làm đúng:

- **Giờ từng người.** H = giờ chuẩn, SL = số lượng, N = tổng số người, C = số vai chính, p = tỷ lệ vai chính. Chính + chung: vai chính p·H·SL/C + (1−p)·H·SL/N, thành viên (1−p)·H·SL/N. Chia đều: H·SL/N. Mỗi người đủ giờ: H·SL. Giờ được tính = giờ điều chỉnh nếu có, ngược lại giờ tính. Loại chưa có giờ chuẩn báo "thiếu cấu hình", không tự cho 0.
- **Tổng hợp năm học.** Tổng giờ = tổng giờ được tính của bản ghi Đã duyệt, có ghi danh HCMUTE, thuộc năm học. Định mức thực tính = định mức × (1 − miễn giảm) × tỷ lệ kiêm nhiệm (trống = 1). Kết quả = tổng giờ + giờ dư − định mức thực tính; Hoàn thành nếu ≥ 0.
- **Điểm KPI.** Tỷ lệ = min(kết quả/chỉ tiêu, 1), Đạt/Không đạt = 1/0. Điểm tiêu chí = trọng số × tỷ lệ. Điểm tự đánh giá, điểm đơn vị là tổng, tối đa 100. Điểm cuối = điểm đơn vị. Xếp loại theo thang của bộ. Tiêu chí nguồn giờ NCKH lấy tổng giờ năm học của kỳ, chỉ Admin ghi đè (bắt buộc lý do).
- **Trạng thái chỉ đổi qua nút hành động**, chặn ghi `state` trực tiếp (theo mẫu `system_operation()` của điều chuyển).
- **Quyền.** Admin kiêm Phụ trách toàn quyền. Hiệu trưởng, Phó Hiệu trưởng chỉ báo cáo tổng hợp. Trưởng/Phó đơn vị xem, nhập hộ, sửa, duyệt, trả lại, xóa bản ghi chưa duyệt trong đơn vị; đánh giá phiếu KPI đơn vị. Thư ký khoa như Trưởng/Phó nhưng **không xóa**. Nhân sự chỉ của mình. Không tự duyệt, không tự đánh giá (Admin làm thay). Phiếu KPI là dữ liệu nhạy cảm: chỉ chủ phiếu, người có quyền đánh giá phiếu đó và Admin xem chi tiết.
- **Phạm vi đơn vị.** NCKH theo đơn vị chính hiện tại của người kê khai và người tham gia; KPI theo `department_id` chụp trên phiếu. Dùng lại `grant_kind()`, `_main_departments`, `_unit_ids` trong `scoped_profile.py`, không viết lại logic phạm vi.
- **Cách cấp quyền giống `edu_hr`.** ACL đọc/ghi trực tiếp chỉ cho `group_edu_hr_manager`; vai theo phạm vi và nhân sự đi qua phương thức RPC có whitelist trường, lấy người dùng từ `env.user`, không tin `employee_id` gửi từ client.

---

## 5. Giai đoạn và task

Ngày 1 là hôm nay (Thứ Năm 10/12), hạn 19/12. Mỗi task ghi: tệp, việc, điều kiện xong, test.

### G0. Chuẩn bị (10/12, nửa buổi)

| Task | Việc | Xong khi |
| --- | --- | --- |
| G0.1 | Tạo nhánh `nckh-kpi` từ `hoan-thien-edu-hr` | `git status` sạch trên nhánh mới |
| G0.2 | Chép `15_thiet_ke_nckh_kpi.md`, `16_ke_hoach_trien_khai_nckh_kpi.md` vào `documentation/edu_hr/`; sửa tài liệu 07 (KPIs vào phạm vi) và 09 (B2-8 chuyển "Đang làm"); thêm 9.0 và K1–K6 vào phần DFD/ERD của tài liệu thiết kế | Tài liệu nhất quán với sơ đồ hợp nhất |
| G0.3 | Thêm tham số `-Modules` (mặc định `edu_hr`) và `-ExtraTags` vào `scripts\run_edu_hr_tests.ps1`, giữ nguyên hành vi cũ khi không truyền; lưu UTF-8 có BOM | `run_edu_hr_tests.ps1` (không tham số) vẫn chạy 815 test như cũ |
| G0.4 | Chạy test nền: `.\scripts\run_edu_hr_tests.ps1 -Bridge` | Ghi số test đạt vào `STATUS.md` làm mốc |

### G1. Điểm mở rộng Trang cá nhân trong `edu_hr` (10/12)

| Task | Tệp | Việc | Xong khi |
| --- | --- | --- | --- |
| G1.1 | `edu_hr/models/personal_view.py` | Thêm `_edu_extra_tabs(self, emp, mode)` trả `[]`; `get_personal_page` gộp kết quả vào khóa mới `extra_tabs` (danh sách `{key, label, icon, sequence, data}`). Không đổi khóa cũ | Gọi RPC cũ trả đúng dữ liệu cũ + `extra_tabs: []` |
| G1.2 | `edu_hr/static/src/js/personal_page.js` | Tạo `registry.category("edu_hr.personal_tabs")`; getter `tabs` = 3 tab cũ + tab có trong registry **và** có trong `extra_tabs` của máy chủ, sắp theo `sequence` | Không cài module mới thì vẫn đúng 3 tab |
| G1.3 | `edu_hr/static/src/xml/personal_page.xml` | Thêm nhánh `t-else` hiển thị `t-component` của tab registry, truyền `data`, `mode`, `reload` | Không đổi giao diện 3 tab cũ |
| G1.4 | `edu_hr/tests/` | Test `extra_tabs` rỗng; chạy lại `test_personal_*` và tour `personal_tour.js` | Toàn bộ test cũ đạt |

Ghi chú: các tệp tĩnh và Python đổi nội dung chỉ cần khởi động lại dịch vụ; manifest, view, ACL, model của `edu_hr` không đổi nên không cần `-u`.

### G2. Khung `edu_hr_research`, năm học, danh mục, bản ghi, tính giờ (11/12)

| Task | Việc | Test |
| --- | --- | --- |
| G2.1 | Manifest (`depends: ['edu_hr']`, version `19.0.1.0.0`), `edu.hr.academic.year` với ràng buộc ngày, không chồng ngày, khóa năm học | `test_academic_year.py`; `test_install.py` cài và gỡ không lỗi, gỡ không đụng dữ liệu `edu_hr` |
| G2.2 | `edu.hr.research.group`, `edu.hr.research.activity` với ràng buộc RD, hiệu lực theo năm học | Ràng buộc UNIQUE, giới hạn 0..1 |
| G2.3 | `edu.hr.research.record`, `edu.hr.research.participant`: tính `computed_hours`, `counted_hours` theo 3 cách chia; `total_people` ≥ số người tham gia; cảnh báo trùng (tên + năm học + loại) | `test_hours.py` với số biên: N=1, C=N, p=0, p=1, SL lẻ, thiếu giờ chuẩn |
| G2.4 | Luồng trạng thái: gửi, duyệt, trả lại (bắt buộc lý do), Admin mở lại (có lý do, nhật ký `edu.hr.audit.log` nguồn `research`); chặn sửa, xóa bản ghi đã duyệt; chặn ghi `state` trực tiếp | `test_record_flow.py` |
| G2.5 | ACL Admin, `ir.rule` công ty, view list/form/search backend, menu "NCKH" dưới "Nhân sự trường", danh mục "Năm học" | Admin kê khai và duyệt được trên backend |

### G3. Quyền theo phạm vi và tổng hợp năm học (12/12)

| Task | Việc | Test |
| --- | --- | --- |
| G3.1 | `research_scope.py`: RPC cho Trưởng/Phó, Thư ký khoa (danh sách theo đơn vị, nhập hộ, sửa, duyệt, trả lại, điều chỉnh giờ có lý do; **Thư ký khoa không có xóa**), whitelist trường | `test_research_scope.py` theo mẫu `test_scope_matrix.py`: khoa A không thấy khoa B, bộ môn chỉ bộ môn, Thư ký khoa xóa bị từ chối, không tự duyệt |
| G3.2 | RPC cho nhân sự: kê khai, sửa, xóa bản ghi Nháp của mình, gửi duyệt, xem bản ghi có tên mình | Không tin `employee_id` từ client; `export_data`, `read_group` không lộ bản ghi người khác |
| G3.3 | `edu.hr.research.summary`: tự tạo dòng khi bản ghi được duyệt, tổng giờ tính lưu, Admin nhập định mức, miễn giảm, kiêm nhiệm, giờ dư; khóa theo năm học | `test_summary.py`: công thức mục 4, năm học khóa thì không đổi |

### G4. Giao diện NCKH (13/12)

| Task | Việc | Test |
| --- | --- | --- |
| G4.1 | `personal_tab.py` kế thừa `_edu_extra_tabs` trả tab "Nghiên cứu khoa học" cho cả chế độ Giảng viên và Chuyên viên; `research_tab.js/.xml`: chọn năm học, thẻ tổng giờ, định mức, kết quả, bảng công trình theo nhóm, nút cam "Kê khai mới" (không có ô tệp) | `test_personal_tab.py`; tour `research_tour.js` kê khai và gửi duyệt |
| G4.2 | `research_scope.js/.xml`: màn hình NCKH theo phạm vi (chờ duyệt, lọc năm học, bộ môn, duyệt, trả lại, nhập hộ) theo mẫu `scoped_profiles.js` | Tour cho Trưởng khoa duyệt một bản ghi |
| G4.3 | Dùng lớp `.eh`, biến màu `edu_hr_theme.css`, nút chính cam `#ff4f00`, nút phụ viền tím `#451d3f` | Xem trên server thử `start_edu_hr_test_server.ps1` |

### G5. Khung `edu_hr_kpi`, bộ tiêu chí, kỳ, sinh phiếu, tính điểm (14/12)

| Task | Việc | Test |
| --- | --- | --- |
| G5.1 | `edu.hr.kpi.template`, `criterion`, `rating`: ban hành khi tổng trọng số = 100; bộ đã dùng trong kỳ không sửa tiêu chí; thang không chồng khoảng | `test_template.py` |
| G5.2 | `edu.hr.kpi.period`: một kỳ mỗi năm học; nút "Mở kỳ" sinh phiếu cho nhân sự Đang công tác, mỗi nhóm mình thuộc một phiếu (người Cả hai có 2 phiếu), chụp đơn vị chính và bản sao tiêu chí; Admin thêm phiếu tay | Người Tạm nghỉ không có phiếu; UNIQUE (kỳ, nhân sự, nhóm) |
| G5.3 | Tính điểm dòng, phiếu, xếp loại; tiêu chí nguồn giờ NCKH đọc `edu.hr.research.summary` | `test_scoring.py`: tỷ lệ vượt 100% bị chặn ở 1, Đạt/Không đạt, tổng ≤ 100 |

### G6. Quy trình phiếu và quyền (15/12)

| Task | Việc | Test |
| --- | --- | --- |
| G6.1 | Tự đánh giá, gửi, đơn vị đánh giá hoặc trả lại có lý do, Admin đánh giá thay phiếu của người đánh giá, Admin khóa kỳ: sinh `edu.hr.kpi.line.research` chụp giờ | `test_period_flow.py`: một kỳ đi hết 5 trạng thái; sửa NCKH sau khóa không đổi điểm |
| G6.2 | `kpi_scope.py`: RPC Trưởng/Phó, Thư ký khoa theo `department_id` của phiếu; Thư ký khoa không xóa | `test_kpi_scope.py` |
| G6.3 | Chặn đọc chi tiết phiếu ngoài phạm vi: đồng nghiệp cùng khoa, Hiệu trưởng, Phó Hiệu trưởng chỉ thấy số liệu tổng hợp | Trong `test_kpi_scope.py`: ORM, RPC, `export_data`, `read_group` đều bị từ chối |

### G7. Giao diện KPI, báo cáo, kiểm thử toàn bộ (16/12–17/12)

| Task | Việc | Test |
| --- | --- | --- |
| G7.1 | Tab "KPIs" trên Trang cá nhân: chọn kỳ, phiếu theo chế độ Giảng viên/Chuyên viên, nhập kết quả, gửi; kết quả sau khi khóa | Tour tab KPIs |
| G7.2 | Màn hình đánh giá KPI theo phạm vi; smart button NCKH/KPI trên form hồ sơ (view kế thừa trong module mới, chỉ nhóm Phụ trách) | Tour đánh giá |
| G7.3 | Báo cáo (6.0 mở rộng): tổng giờ NCKH theo khoa, tỷ lệ hoàn thành định mức, phân bố xếp loại KPI theo năm học; Hiệu trưởng, Phó Hiệu trưởng chỉ số liệu tổng hợp; đơn vị chỉ đơn vị mình | Hiệu trưởng không mở được bản ghi chi tiết |
| G7.4 | Chạy toàn bộ: `run_edu_hr_tests.ps1 -Bridge -Modules edu_hr,edu_hr_openeducat,edu_hr_research,edu_hr_kpi`; test hiệu năng theo mẫu `test_performance_h7.py` | 815 test cũ + test mới đều đạt |

### G8. Chạy thật trên `odoo_education` (18/12, cần Thiện đồng ý)

| Task | Việc | Xong khi |
| --- | --- | --- |
| G8.1 | Diễn tập: khôi phục bản sao `odoo_education` thành `edu_hr_test_rehearsal`, khởi động lại, `-i edu_hr_research,edu_hr_kpi` | Trang cá nhân cũ không đổi, 2 tab mới hiện |
| G8.2 | Dừng dịch vụ; `backup_odoo_education.ps1 -RequireStopped -VerifyAttachments`; kiểm `pg_restore --list` và checksum | Sao lưu đạt |
| G8.3 | **Thiện đồng ý** rồi mới: kéo mã, khởi động lại (phần `edu_hr`), `-i edu_hr_research,edu_hr_kpi` trên `odoo_education` | Admin nhập năm học 2026-2027, danh mục, bộ tiêu chí thật |

### G9. Dự phòng và nghiệm thu (19/12)

Sửa lỗi nghiệm thu, hoàn thiện tài liệu khóa luận, cập nhật `STATUS.md`. Nếu trễ, cắt theo thứ tự: báo cáo đơn vị (giữ báo cáo Ban Giám hiệu) → thang xếp loại → định mức trong tổng hợp năm học (giữ tổng giờ). Không cắt test phân quyền.

---

## 6. Rủi ro chính

| Rủi ro | Biện pháp |
| --- | --- |
| Sửa Trang cá nhân làm hỏng 3 tab đang dùng | G1 chỉ thêm; `test_personal_*` và `personal_tour.js` phải đạt trước khi sang G2 |
| Lộ dữ liệu qua quyền mới | Không thêm nhóm, không thêm trường lên `hr.employee`; RPC whitelist; test ORM, RPC, `export_data`, `read_group`, `/web/content` |
| Không kịp | Mỗi giai đoạn tự đứng được; danh sách cắt ở G9 |
| Cài lên DB thật lỗi | Diễn tập trên bản sao, sao lưu đã kiểm, Thiện đồng ý từng lần; module mới gỡ được mà không ảnh hưởng `edu_hr` |
| Quyền phạm vi tự đổi theo điều chuyển (Đợt I4) giữa kỳ | Phiếu chụp đơn vị; người duyệt là người có quyền tại thời điểm thao tác |

---

## 7. Điểm còn chờ Thiện

Không điểm nào chặn G0, G1. Mặc định dùng cho đến khi Thiện trả lời.

| Mã | Câu hỏi | Mặc định | Cần trước |
| --- | --- | --- | --- |
| X1 | Dùng danh sách nhóm, loại hoạt động, giờ chuẩn, tỷ lệ vai chính trên tiêu đề cột file Excel làm dữ liệu khởi tạo? (quy định, không phải dữ liệu cá nhân) | Không; Admin tự nhập | G2 |
| X2 | Quy tắc giờ dư | Dùng toàn bộ, không bảo lưu | G3 |
| X3 | Hệ số nhân tổng giờ (ví dụ ×1,1) | Không có | G3 |
| X4 | Kiểm tra chế độ làm việc CĐLV/CĐLV2 | Để sau | G3 |
| X6 | Tiêu chí KPI thật và thang xếp loại | Admin nhập khi chạy thật | G8 |

X5 (Connect GitHub) không còn cần nếu Thiện chạy Claude Code trên máy mình và tự đẩy mã.

---

## 8. Lời nhắc dán vào Claude Code

**Mở đầu mỗi phiên:**

```
Đọc CLAUDE.md, STATUS.md, documentation/edu_hr/15_thiet_ke_nckh_kpi.md và
documentation/edu_hr/16_ke_hoach_trien_khai_nckh_kpi.md. Tuân thủ mục 2 của tài liệu 16.
Làm giai đoạn <Gx> đúng các task trong bảng, theo thứ tự. Viết test trước, chạy test chỉ
trên DB tạm bằng scripts\run_edu_hr_tests.ps1. Không chạm vào DB odoo_education.
Không thêm trường lên hr.employee, không thêm nhóm quyền. Khi xong: báo số test đạt/lỗi,
liệt kê tệp đã đổi, cập nhật STATUS.md, rồi hỏi tôi trước khi commit.
```

**Lời nhắc riêng từng giai đoạn** (ghép sau lời mở đầu):

- G0: "Làm G0.1 đến G0.4. Ở G0.3 giữ nguyên hành vi cũ khi không truyền tham số và lưu tệp UTF-8 có BOM."
- G1: "Làm G1. Chỉ thêm điểm mở rộng, không đổi manifest, view, ACL, model của edu_hr. Chứng minh 3 tab cũ không đổi bằng test và tour hiện có."
- G2: "Tạo module edu_hr_research theo mục 3.1, 3.2. Bản ghi NCKH không có file đính kèm. Test công thức giờ ở mục 4 với các số biên."
- G3: "Làm quyền theo phạm vi theo mục 4, dùng lại grant_kind, _main_departments, _unit_ids trong scoped_profile.py. Thư ký khoa có quyền như Trưởng/Phó trừ xóa."
- G4: "Làm tab Nghiên cứu khoa học qua _edu_extra_tabs và registry edu_hr.personal_tabs, và màn hình NCKH theo phạm vi theo mẫu scoped_profiles.js."
- G5, G6: "Tạo module edu_hr_kpi phụ thuộc edu_hr_research theo mục 3.2. KPI không có minh chứng, không kế thừa edu.hr.attachment.mixin."
- G7: "Làm tab KPIs, màn hình đánh giá theo phạm vi, smart button, báo cáo. Chạy toàn bộ test với -Bridge -Modules edu_hr,edu_hr_openeducat,edu_hr_research,edu_hr_kpi."
- G8: "Chỉ chuẩn bị lệnh và diễn tập trên DB bản sao edu_hr_test_rehearsal. Không chạy gì trên odoo_education cho đến khi tôi gõ đồng ý."

---

## 7. Cập nhật 11/12/2026: các giai đoạn GĐ (đánh số theo báo cáo) và việc tách GĐ6

Các giai đoạn "G0–G9" ở mục 5 là kế hoạch ban đầu; trong báo cáo tiến độ dùng đánh số GĐ: G0, GĐ1 (khung NCKH), GĐ2 (bản ghi, duyệt, tab), GĐ3 (tổng hợp, khóa năm học, thống kê), GĐ4 (khung KPI, quyền xem NCKH của Ban Giám hiệu), GĐ5 (kỳ, phiếu, tự đánh giá, đơn vị đánh giá, kéo giờ NCKH, khóa kỳ). Từ GĐ6 tách làm hai phần (Thiện duyệt 11/12):

| Phần | Nội dung | Điều kiện kết thúc |
| --- | --- | --- |
| **GĐ6a** | Tab **KPIs** trên Trang cá nhân (chọn kỳ, phiếu của mình, tự đánh giá, lưu nháp, gửi; xem kết quả sau khi kỳ khóa); màn hình **đơn vị đánh giá theo phạm vi** (danh sách phiếu đã gửi, xác nhận kết quả, nhận xét, trả lại kèm lý do); **báo cáo KPI** (Admin toàn trường, đơn vị mình, Ban Giám hiệu chỉ số liệu tổng hợp) | Test đạt, tour giao diện, ảnh Chrome thật; báo cáo và dừng chờ Thiện |
| **GĐ6b** | Dashboard, test tích hợp toàn chuỗi NCKH → KPI, dữ liệu mẫu, diễn tập trên DB bản sao, sao lưu; **nạp lên `odoo_education` chỉ sau khi Thiện đồng ý riêng** | Thiện duyệt từng bước; không nâng cấp `odoo_education` nếu chưa đủ ba điều kiện của CLAUDE.md mục 2.3 |

---

## 8. Kế hoạch GĐ6b (lập 11/12/2026, CHƯA ĐƯỢC DUYỆT, chưa làm gì chạm DB thật)

Mục tiêu: hoàn thiện phần còn lại của KPI (dashboard, kiểm thử tích hợp, dữ liệu mẫu) và **diễn tập nạp** `edu_hr` (Đợt I1–I5) cùng `edu_hr_research`, `edu_hr_kpi` lên **bản sao** của `odoo_education`. Không có bước nào trong kế hoạch này nâng cấp hay ghi vào `odoo_education`; việc nạp thật là một yêu cầu riêng sau khi Thiện xem kết quả diễn tập (CLAUDE.md mục 2.3).

### 8.1 Dashboard KPI (đề xuất, cần Thiện chọn vị trí và phạm vi ở 8.6)
- **Vị trí đề xuất:** thêm mục **Tổng quan** vào tab KPIs (cùng `edu.hr.kpi.report`, cùng quy tắc phạm vi và Q27), không tạo màn hình riêng; Admin có thêm menu backend dạng pivot/graph chỉ đọc nếu Thiện muốn.
- **Nội dung:** tiến độ theo kỳ (đã gửi/đã đánh giá/chưa gửi theo đơn vị), số phiếu **quá hạn** tự đánh giá và đơn vị đánh giá (hiện mới có cờ trên từng phiếu), phân bố xếp loại, điểm trung bình theo Khoa/Viện, so sánh với kỳ trước, tỷ lệ người đạt chỉ tiêu giờ NCKH. Hiệu trưởng/Phó Hiệu trưởng: chỉ số liệu tổng hợp (không có từng người), như GĐ6a.
- **Không làm:** xuất Excel/PDF, thông báo nhắc qua email (không gửi email thật ở môi trường thử; nhắc chỉ bằng cờ trên màn hình, đúng Q23).
- **Kiểm thử:** test quyền và số liệu của từng chỉ số (viết trước), một tour Chrome thật cho Admin, Trưởng khoa, Hiệu trưởng; ảnh nghiệm thu `anh_nghiem_thu_gd6b/`.

### 8.2 Test tích hợp NCKH → KPI (toàn chuỗi, `edu_hr_kpi/tests/test_chain.py`)
Một kịch bản đi hết: năm học → loại hoạt động → bản ghi NCKH (nhiều người, nhiều vai) → duyệt → tổng hợp năm học → mở kỳ KPI → giờ NCKH vào đúng dòng phiếu → tự đánh giá/gửi → đơn vị đánh giá → khóa năm học NCKH và khóa kỳ KPI → sửa/mở lại NCKH sau khóa không đổi điểm. Các ca biên cần kiểm: người nghỉ việc giữa kỳ; điều chuyển đơn vị giữa kỳ (phiếu giữ đơn vị chụp); người có cả hai nhóm; hai kỳ nối tiếp hai năm học (giờ không bảo lưu, Q6); ghi đè NCKH và xóa ghi đè; hủy bản ghi NCKH đã được tính; quyền theo phạm vi sau điều chuyển tự động (Đợt I4) với người đánh giá; chạy lặp sinh phiếu. Thêm **đo hiệu năng** sinh phiếu và tổng hợp ở quy mô 2.000 nhân sự (theo mẫu `scripts/perf_edu_hr_*.py`), vì hiện chưa đo.

### 8.3 Dữ liệu mẫu (chỉ để thử, không nằm trong module)
- Script `scripts/seed_kpi_demo.py`: **từ chối chạy** nếu tên DB không bắt đầu bằng `edu_hr_test`; sinh khoa/bộ môn, nhân sự, tài khoản, một bộ tiêu chí Giảng viên và Chuyên viên mẫu, bản ghi NCKH đã duyệt, một kỳ KPI ở nhiều trạng thái. Không email thật, tên giả.
- Đúng Q6 (không có bộ tiêu chí minh họa trong module): bộ tiêu chí mẫu chỉ do script này tạo trên DB thử; trên `odoo_education` Admin tự nhập bộ tiêu chí thật.

### 8.4 Diễn tập trên bản sao (theo thủ tục đã dùng ở Đợt B–F, `13_ke_hoach_hoan_thien.md`)
Điều kiện trước: Thiện đồng ý từng bước 1 và 2 (cần dừng dịch vụ).
1. **Xác định phạm vi nạp kèm theo:** từ `git log` và `odoo.log` (chỉ đọc) tìm commit đã nạp gần nhất, rồi `git diff --stat <commit>..HEAD -- dev_addons/edu_hr` để liệt kê **chính xác** thay đổi cần `-u` (XML, CSV, manifest, trường mới) và thay đổi chỉ cần khởi động lại (I1 khóa điều chuyển, chồng lấn kiêm nhiệm, cron nghỉ việc; I3 định nghĩa Phụ trách; I4 quyền tự động theo điều chuyển; I5 nhật ký tải tệp Kỷ luật; điểm mở rộng tab). **Kết quả đã chốt 11/12 (xem `STATUS.md`, mục GĐ6b bước 1):** không có thay đổi nào cần `-u edu_hr` từ commit `23d6dc04`; theo log, mã I1–I5 đã chạy trên dịch vụ thật từ 08/12 (chưa kiểm hành vi). Nạp mới chỉ cần `-i edu_hr_research,edu_hr_kpi`; bước A của diễn tập chỉ là phép kiểm `-u edu_hr` không làm thay đổi gì.
2. **Sao lưu thật** `odoo_education` khi dịch vụ đã dừng: `backup_odoo_education.ps1 -DryRun` trước, rồi `-RequireStopped -VerifyAttachments`; kiểm `pg_restore --list`, SHA256SUMS, số tệp filestore (CLAUDE.md 2.3.1). Chỉ đọc `odoo_education`.
3. **Dựng bản sao** `edu_hr_test_copy`: `createdb -T template0`, `pg_restore --no-owner --no-acl` đúng một lần; filestore chỉ chép vào thư mục mang tên DB thử (không bao giờ vào thư mục của `odoo_education`); đối chiếu số tệp và SHA-256; `odoo-bin neutralize` (tắt cron và mail), `--no-http --max-cron-threads=0`.
4. **Chụp số liệu trước** (số dòng + md5 các bảng chính như Đợt F1, không in dữ liệu cá nhân; thêm `ir_attachment`, `res_groups_users_rel`, `edu_hr_scope_grant`).
5. **Bước A – nâng `edu_hr`** lên mã hiện hành (`-u edu_hr`): I1–I5 và điểm mở rộng tab. Chụp số liệu; đối chiếu: chỉ khác phần dự kiến; 0 ERROR/Traceback.
6. **Bước B – cài `edu_hr_research`** (`-i`): kiểm 16 nhóm và 103 loại hoạt động nạp một lần, không động vào bảng của `edu_hr`; ACL/rule; `ir_attachment` không đổi.
7. **Bước C – cài `edu_hr_kpi`** (`-i`): kiểm không có bộ tiêu chí/kỳ/phiếu nào được tạo sẵn.
8. **Chạy lặp** (`-u` lần hai, đặt `latest_version` về phiên bản cũ chỉ trên bản sao): kết quả phải giống hệt lần 1.
9. **Thử chức năng trên bản sao** bằng server `127.0.0.1:8071` (không email, không tác vụ nền): đăng nhập với tài khoản thật đã đặt lại mật khẩu thử chỉ trong bản sao; chạy `seed_kpi_demo.py` (script tự từ chối DB không phải `edu_hr_test*`, nên cần một cờ riêng cho bản sao; sẽ xin Thiện đồng ý cờ này) và chạy `smoke` các vai Admin, Trưởng khoa, Hiệu trưởng, nhân sự; thời gian sinh phiếu và mở tab trên dữ liệu thật.
10. **Dọn:** `drop_edu_hr_test_db.py edu_hr_test_copy`; kiểm DB và thư mục filestore bản sao đã mất, `odoo_education` giữ nguyên số tệp và không bị sửa.

Sản phẩm của diễn tập: báo cáo trong `STATUS.md` (số liệu trước/sau, thời gian, lỗi, việc phải làm tay sau khi nạp, ví dụ gán `permission_hint` cho chức vụ) và một **danh sách lệnh nạp thật** để Thiện duyệt; không chạy danh sách đó.

### 8.5 Rủi ro và điểm kiểm cần làm trong GĐ6b
- **Thông báo email từ chatter:** **đã xử lý bằng mã và test** (11/12, Q28): sáu model `mail.thread` dùng `edu.hr.silent.thread`; test đếm `mail.mail`, `mail.notification`, `mail.activity`. **Còn phải kiểm trên bản sao** (máy chủ thư đã tắt bằng `neutralize`): thực hiện một vòng sinh phiếu → gửi → trả lại → đánh giá → khóa bằng giao diện thật và đếm lại ba bảng trên.
- **Theo dõi giá trị trường (`tracking=True`):** trong test không thấy giá trị theo dõi vì dấu "bỏ theo dõi" còn treo khi không có commit (xem `19` mục 21); **kiểm trên bản sao:** đổi tên một kỳ nháp bằng giao diện rồi xem chatter có dòng thay đổi "tên: A → B".
- **Hiệu năng** sinh phiếu và tổng hợp ở hàng nghìn nhân sự: chưa đo (xem 8.2).
- **Thiết bị di động:** tab KPIs chưa xem trên thiết bị thật; sẽ chụp ở khung hẹp bằng Chrome.
- **Bộ lọc quyền tự động của Đợt I4:** cần nghiệm lại trên dữ liệu thật của bản sao (đúng người đang giữ vai quyền).
- **SMTP** của bản cài thật có dấu hiệu lỗi (CLAUDE.md mục 6): không ảnh hưởng diễn tập vì neutralize, nhưng ghi lại cho lần nạp thật.
- **Tour `TestFilesUi`** đã tách ba tour ngắn (11/12) vì từng bị ngắt kết nối Chrome khi máy nặng; chạy hồi quy đầy đủ nên để máy rảnh.

### 8.6 Điểm cần Thiện quyết trước khi bắt đầu
1. Dashboard nằm ở mục **Tổng quan** trong tab KPIs (đề xuất) hay thêm menu backend riêng cho Admin, hay cả hai?
2. Có cần so sánh nhiều kỳ/năm học và tỷ lệ đạt giờ NCKH trong dashboard (đề xuất: có), hay chỉ số liệu của kỳ đang xem?
3. Thứ tự: làm 8.1–8.3 trước rồi mới diễn tập (đề xuất), hay diễn tập `edu_hr` Đợt I1–I5 trước vì nó độc lập với KPI?
4. Thời điểm dừng dịch vụ để sao lưu (bước 2): Thiện báo khi không có người dùng đăng nhập.
5. Cờ cho phép `seed_kpi_demo.py` chạy trên bản sao `edu_hr_test_copy` (đề xuất: tham số `--allow-copy` chỉ nhận đúng tên DB đó).

### 8.7 Ước lượng và điều kiện kết thúc
8.1 + 8.2 + 8.3: mỗi phần một báo cáo ngắn, test viết trước, hồi quy đầy đủ cuối mỗi phần (khoảng 18 phút/lần). 8.4: trong một buổi, từng bước dừng chờ Thiện ở bước 2 (dừng dịch vụ) và trước khi kết thúc. Hoàn thành GĐ6b khi: test đạt, diễn tập hai lần giống nhau, bản sao đã xóa, báo cáo và danh sách lệnh nạp thật nộp cho Thiện. **Nạp thật là yêu cầu riêng.**

### 8.8 Kết quả làm ngày 11/12: tích hợp NCKH → KPI, hiệu năng, dữ liệu giả
- **Test tích hợp** `edu_hr_kpi/tests/test_chain.py` (10 test): một kịch bản đi hết (năm học → công trình hai người 520/280 giờ → mở kỳ → tự đánh giá 94,67 điểm → đơn vị đánh giá "Xuất sắc" → duyệt thêm giờ khi kỳ còn chạy → khóa năm học và kỳ → mở khóa năm, mở lại công trình: điểm, xếp loại, giờ chụp của phiếu đã khóa không đổi) và các ca biên: nghỉ việc giữa kỳ, điều chuyển giữa kỳ (phiếu giữ đơn vị chụp), người có hai nhóm (giờ chỉ ở phiếu Giảng viên), hai năm học nối tiếp (không bảo lưu giờ, Q6), ghi đè NCKH đặt/xóa/giữ sau khóa, mở lại công trình đã duyệt, không mở lại được khi năm học còn khóa, chạy lặp sinh phiếu và đồng bộ, quyền đánh giá tự cấp theo quyết định "Lên chức vụ" (Đợt I4). **Điều đáng ghi nhận:** phiếu đã **đánh giá nhưng chưa khóa** vẫn đổi điểm theo giờ NCKH được duyệt thêm (giờ chỉ đóng băng khi khóa kỳ); đó là hành vi hiện có, test ghi lại, chưa thay đổi.
- **Hiệu năng** (`test_performance_kpi.py`, thẻ `edu_hr_kpi_perf`, DB thử trống, ngưỡng do tôi đặt chưa duyệt: thao tác người dùng < 3 giây, hàng loạt < 120 giây; số truy vấn của "duyệt một công trình" không tăng khi phiếu tăng): 500 → 2.000 nhân sự (mỗi người một hoặc hai phiếu): mở kỳ sinh 500 nhân sự 1,6 giây (1.649 truy vấn); sinh bổ sung 1.500 nhân sự 4,9 giây (4.781 truy vấn, tuyến tính, khoảng 3 truy vấn/người); duyệt một công trình 0,05 giây (30–32 truy vấn, không tăng); dashboard Admin 0,06 → 0,28 giây; báo cáo Admin 0,04 → 0,17 giây; danh sách phiếu Trưởng khoa 0,04 → 0,17 giây; khóa kỳ (chụp giờ) 2,9 giây ở 2.000 nhân sự. Đo trên máy phát triển, DB trống không có người dùng khác; con số trên dữ liệu thật của bản sao sẽ đo lại ở bước diễn tập.
- **Dữ liệu giả** `scripts/seed_kpi_demo.py`: xem đầu file. Đã chạy thử trên DB tạm `edu_hr_test_seedcheck` (đã xóa): 3 khoa, 6 bộ môn, 64 nhân sự, 14 tài khoản `kd_*@example.invalid`, 3 năm học, 84 bản ghi NCKH, 3 kỳ (đã khóa, đang đánh giá đủ 4 trạng thái phiếu, nháp). Từ chối `odoo_education`, `edu_hr_test_copy` khi thiếu `--allow-copy`, và `--allow-copy` với tên khác; chạy lặp thì dừng, không tạo trùng.

## 9. Kế hoạch làm sạch trước khi nạp dữ liệu nhân sự thật (lập 11/12/2026, CHƯA ĐƯỢC DUYỆT, chưa thực hiện thay đổi nào trên DB)

### 9.1 Bối cảnh Thiện đã nêu (11/12/2026)
- Toàn bộ dữ liệu trên `odoo_education` là dữ liệu thử, không có gì cần giữ. Sau khi hệ thống xong, dữ liệu nhân sự thật nạp vào **DB sạch**. Hạn mục tiêu 19/12/2026.
- Quy tắc giữ nguyên: chỉ thao tác thử trên `edu_hr_test*`; không ghi `odoo_education`; chỉ commit cục bộ, không đẩy GitHub; Thiện tự sao lưu rồi mới gửi chặng tiếp theo.
- Mục này **thay hướng** của G8 (mục 5, dòng "Chạy thật trên `odoo_education`", `-i edu_hr_research,edu_hr_kpi` trên DB hiện tại) nếu Thiện duyệt. Tôi **không sửa** G8; chờ Thiện quyết (9.8).

### 9.2 Hiện trạng đo ngày 11/12/2026 (`SELECT` chỉ đọc, chỉ đếm và tên khóa, không đọc giá trị bí mật)
| Hạng mục | Hiện trạng trên `odoo_education` |
|---|---|
| Module đã cài | 100 module; `edu_hr` 19.0.2.13.0; 13 module OpenEduCat (core, admission, timetable, attendance, classroom, exam, fees, library, parent, activity, facility, assignment, erp). **`edu_hr_research`, `edu_hr_kpi` và `edu_hr_openeducat` CHƯA cài** |
| Dữ liệu OpenEduCat | Chỉ 3 dòng `op_activity_type`; các bảng `op_*` khác trống. Không có ánh xạ đơn vị |
| Công ty | 1 công ty tên **"My Company"** (mặc định của Odoo), chưa có địa chỉ, MST, website; có số điện thoại và email; `uses_default_logo` = đúng (chưa có logo riêng); chưa chọn bố cục báo cáo; chưa có `report_header`/`report_footer` |
| Google | 4 khóa `ir.config_parameter` đều có giá trị: `edu_hr.google_client_id`, `edu_hr.google_client_secret`, `edu_hr.google_redirect_uri`, `edu_hr.google_required` (giá trị không đọc) |
| Máy chủ thư | **0 máy chủ gửi** (`ir_mail_server`) và 0 máy chủ nhận trong DB. SMTP nếu có nằm ở `odoo.conf` (không đọc theo quy tắc 6): **chưa xác minh** |
| `web.base.url` | Có giá trị |
| Người dùng | 14 dòng, 8 đang hoạt động: tài khoản quản trị chính, `erp_ai_reviewer_test` (quản trị, tàn dư của module AI đã gỡ), 4 tài khoản `test.*@example.invalid`, 2 tài khoản Gmail/sinh viên của Thiện, 2 tài khoản `@hcmute.edu.vn` đã tắt |
| Hồ sơ nhân sự | 55 hồ sơ (2 lưu trữ), 62 đơn vị, 2 dòng quyền phạm vi, 6 điều chuyển, 113 dòng nhật ký, 2 phiên bản công tác mồ côi (`employee_id` rỗng) |
| Danh mục tự nhập | 13 chức vụ được giữ (`edu.hr.position`, **không có xml_id**, mỗi dòng có `permission_hint`; bản đo ngày 11/12 còn một dòng giữ chỗ không cấp quyền, chủ dự án đã quyết bỏ); 3 loại đơn vị không có xml_id (Thư viện, Trạm Y tế, BGH) cạnh 7 loại có sẵn trong `data/edu_hr_data.xml` |
| Tệp đính kèm | 1.459 dòng `ir_attachment` (1.166 trên filestore), chỉ **2** thuộc `edu.hr*`; phần còn lại là tệp tài nguyên giao diện do Odoo tự sinh |

### 9.3 Khuyến nghị: dựng DB mới sạch (không xóa dữ liệu thử tại chỗ)
Lý do chính:
1. Mã chủ động **chặn xóa** lịch sử: quyết định điều chuyển đã áp dụng/thay thế chỉ xóa được khi Nháp hoặc Đã hủy, kể cả quản trị và `sudo` (`transfer.py`, `_edu_unlink_only_draft_or_cancelled`); nhật ký, phiên bản công tác, bổ nhiệm cũng được giữ làm lịch sử. Xóa tại chỗ buộc phải dùng `DELETE` thô vào `odoo_education`, trái quy tắc 2.3 và dễ để lại mồ côi (đã có 2 phiên bản `employee_id` rỗng).
2. `edu_hr_research` và `edu_hr_kpi` **chưa từng cài** trên DB này; cài mới là đường duy nhất mà mọi lần chạy test đã đi (mỗi lần test dựng DB tạm bằng `-i`), còn nâng cấp 8 đợt migration trên DB cũ mang theo dấu vết riêng (chức vụ không xml_id, 3 loại đơn vị tay, tàn dư module AI).
3. Dữ liệu hiện hành không có gì phải giữ, nên ưu điểm lớn nhất của xóa tại chỗ (giữ cấu hình) có thể bù bằng bảng kiểm 9.5.

| Tiêu chí | Dựng DB mới sạch (khuyến nghị) | Xóa dữ liệu thử trên DB hiện tại |
|---|---|---|
| Rủi ro dữ liệu thử sót | Không còn gì cũ (số id, nhật ký, hồ sơ, tàn dư đều từ đầu) | Dễ sót: mồ côi, `mail_message`/theo dõi, chuỗi id, nhật ký, quyền, việc cần làm, tệp |
| Tuân quy tắc 2.3 | Dựng DB mới và nạp trên DB mới; DB cũ không bị ghi | Phải `DELETE`/`-u` trên `odoo_education`: mỗi lần cần sao lưu, kiểm tra và đồng ý riêng |
| Cấu hình (công ty, Google, thư, người dùng) | **Phải làm lại** (bảng 9.5); có thể sót | Giữ nguyên |
| Đường cài | Cài mới, đã được test; kiểm thêm bằng một lần dựng thử `edu_hr_test_clean` | Nâng cấp từ 2.13.0 + cài thêm hai module trên DB 100 module |
| Danh mục tay (13 chức vụ, 3 loại đơn vị) | Phải dựng lại có chủ đích (một lần, đúng danh sách chốt) | Còn nguyên nhưng lẫn dữ liệu thử |
| Thời gian | Dựng thử (nửa ngày), dựng thật (nửa ngày), nạp Excel | Viết và diễn tập kịch bản xóa an toàn (chưa có, rủi ro cao hơn) |
| Quay lui | Còn nguyên DB cũ (đổi tên, giữ làm bản lưu) | Chỉ còn bản sao lưu |
| Tên DB và cấu hình dịch vụ | Cần giữ `dbfilter=^odoo_education$` và URI Google: **dựng DB mới mang tên `odoo_education`** sau khi đổi tên DB cũ (xem 9.7) | Không đổi |

### 9.4 Thứ tự cài module trên DB mới (đề xuất, phải kiểm trên `edu_hr_test_clean`)
1. DB trống mã hóa UTF-8, không dữ liệu mẫu (`--without-demo=all`), nạp ngôn ngữ `vi_VN`, đặt múi giờ `Asia/Ho_Chi_Minh` cho quản trị (mã tính "hôm nay" theo giờ Bangkok).
2. `-i edu_hr` (kéo theo `hr`, `mail`, `auth_signup`, `web` và phụ thuộc của chúng). Tạo ba cron 5 phút và dữ liệu nền (loại đơn vị, nhóm hiển thị, trình độ, dân tộc, tôn giáo, loại giảng viên) qua `data/edu_hr_data.xml`; `post_init_hook` khởi tạo trạng thái tài khoản.
3. `-i edu_hr_research` (nạp `data/research_activity_data.xml`: nhóm hoạt động và 103 loại hoạt động từ CSV, `noupdate`), rồi `-i edu_hr_kpi`.
4. **Chỉ khi Thiện quyết có dùng OpenEduCat:** `openeducat_core` và các module cần thiết, sau cùng `edu_hr_openeducat`. Cài OpenEduCat **sau** nhóm `edu_hr` để dễ kiểm: nhóm `group_op_back_office_admin` kéo theo `base.group_system` (CLAUDE.md mục 5); sau khi cài phải kiểm kê tài khoản nào có nhóm này. Hiện không có dữ liệu OpenEduCat thật cần chuyển (chỉ 3 loại hoạt động).
5. Số module của một DB chỉ có nhóm `edu_hr`: **chưa đo**, sẽ đo ở bước dựng thử.
6. Mọi lệnh dựng DB thật đặt trong một script PowerShell mới (UTF-8 có BOM), tên DB truyền bằng tham số và **từ chối** mọi tên khác `odoo_education` hoặc `edu_hr_test*`; chưa viết, chờ duyệt.

### 9.5 Bảng kiểm thiết lập phải làm lại trên DB mới
| # | Hạng mục | Làm gì | Ai | Ghi chú / điểm chưa xác minh |
|---|---|---|---|---|
| 1 | Công ty | Đổi tên "My Company" thành tên trường; địa chỉ, MST, điện thoại, email, website; **logo** (`logo`); chọn bố cục báo cáo (`web.external_layout` dùng tên, logo, địa chỉ công ty; cả hai mẫu PDF của `edu_hr` và mẫu PDF của NCKH đều gọi bố cục này); `report_header`/`report_footer` nếu cần; đơn vị tiền (kiểm là VND) | Thiện cung cấp nội dung, tôi hướng dẫn nhập | Cần chữ và ảnh logo từ Thiện. Khổ giấy hiện mặc định |
| 2 | Cài đặt chung | `web.base.url` đúng địa chỉ thật; ngôn ngữ vi_VN làm mặc định; múi giờ | Thiện/tôi | Chưa có tên miền và HTTPS (STATUS Đợt H): ảnh hưởng mục 3 |
| 3 | Đăng nhập Google | Tạo lại 4 khóa `edu_hr.google_client_id`, `edu_hr.google_client_secret`, `edu_hr.google_redirect_uri` (đường dẫn phải là `/edu_hr/google/callback`, `https` hoặc `http` chỉ khi localhost), `edu_hr.google_required` (để **0** cho tới khi thử xong) | **Thiện tự nhập** (tôi không đọc, không ghi bí mật) | Đã thử thật ngày 07/12 qua localhost. Chưa thử: bắt buộc Google (`required=1`), lối kỹ thuật `/web/login?edu_hr_technical=1`, tên miền/HTTPS. Quản trị đăng nhập Google cần hồ sơ nhân sự có `staff_code`, đang công tác và `work_email` trùng tên đăng nhập; vì vậy bước 7 phải xong trước khi bật `required` |
| 4 | Máy chủ gửi thư | Hiện DB cũ **0** máy chủ trong bảng; SMTP có thể ở `odoo.conf`. Chọn: (a) cấu hình `ir.mail.server` trong DB mới; (b) để tắt cho tới khi có SMTP | Thiện quyết | **Chưa xác minh SMTP chạy được** (STATUS, mục tồn từ Đợt 2). Khi chưa có: tài khoản vẫn tạo với mật khẩu ngẫu nhiên, thư mời đặt mật khẩu không gửi được. Việc cần làm của quản trị đã tắt email (`mail_activity_quick_update`), phiếu/kỳ NCKH-KPI đã im lặng (Q28) |
| 5 | Người dùng quản trị | Trong DB mới quản trị là tài khoản gốc: đổi tên đăng nhập sang email công việc, đặt mật khẩu riêng (Thiện tự đặt), gán nhóm Phụ trách nhân sự (`group_edu_hr_manager`) để thành Admin kiêm Phụ trách (`_edu_is_hr_admin`) | Thiện | Không tạo lại `erp_ai_reviewer_test`, 4 tài khoản `test.*`, 2 tài khoản `@hcmute.edu.vn` tắt; không gán `base.group_system` cho ai ngoài quản trị |
| 6 | Hồ sơ của quản trị | Tạo hồ sơ nhân sự (mã, email công việc = tên đăng nhập, đang công tác) và liên kết với tài khoản quản trị | Thiện (form) | Cần cho Google, cho Trang cá nhân và cho việc cấp quyền tự động |
| 7 | Danh mục tay | Nhập lại **13 chức vụ** với `permission_hint` đúng (Hiệu trưởng → ban_giam_hieu; Phó Hiệu trưởng → ban_giam_hieu; Trưởng/Phó khoa-viện-bộ môn-phòng-trung tâm → truong_don_vi/pho_don_vi; Thư ký khoa → thu_ky) và 3 loại đơn vị (Thư viện, Trạm Y tế, BGH) | Thiện chốt danh sách, tôi hướng dẫn | Chức vụ trên DB cũ **không có xml_id**, nên cài mới có thể để trống; **chưa xác minh** hành vi trên DB trống (đoán: danh mục chỉ sinh từ migration 19.0.2.9.0 và khi nhập chữ chức danh). Sẽ kiểm ở `edu_hr_test_clean`. Phương án: đưa 13 chức vụ vào dữ liệu nền của module (cần duyệt vì đổi mã) hoặc tập lệnh nạp riêng |
| 8 | Đơn vị | Nhập qua Excel (sheet đơn vị); mã đơn vị duy nhất không phân biệt hoa/thường | Thiện (file thật) | Excel đơn vị đầy đủ từ dòng 21 vẫn là câu hỏi mở (CLAUDE.md mục 8) |
| 9 | Bảng nhập Excel | Mẫu `mau_don_vi.xlsx`, `mau_nhan_su.xlsx` nằm trong mã (`static/xls`), không cần cài lại; nhập hồ sơ theo luồng đơn vị → nhân sự → xem trước → xác nhận | Thiện | **Hiện không có nhập Excel cho NCKH** (không tìm thấy mã Excel trong `edu_hr_research`); nạp NCKH vào DB mới đi qua giao diện hoặc phải quyết làm thêm. Khởi tạo Excel 4 sheet vẫn là việc Đợt H chưa làm |
| 10 | Danh mục NCKH | 103 loại hoạt động và các nhóm tự nạp khi cài `edu_hr_research` (CSV `loai_hoat_dong_nckh_2025_2026.csv`); Admin nhập **năm học thật**, định mức/cấu hình năm học, hệ số | Thiện | Điểm X1 trong tài liệu 18 coi như đã chốt. Không nạp dữ liệu từ `seed_kpi_demo.py` vào DB thật (có sẵn chốt chặn tên DB) |
| 11 | KPI | Bộ tiêu chí và thang xếp loại do Admin nhập theo quy chế thật (Q6: không có bộ mẫu trong module) | Thiện | Chưa có số liệu quy chế thật trong dự án |
| 12 | Quyền phạm vi | Cấp vai Trưởng/Phó/Ban Giám hiệu/Thư ký cho tài khoản thật sau khi có tài khoản; tự động từ điều chuyển "Lên chức vụ" kể từ Đợt I4 | Thiện | Kiểm chức vụ `permission_hint` trước (mục 7); tên chức vụ Hiệu trưởng phải đúng "Hiệu trưởng" mới ra vai `rector` |
| 13 | Cron | 3 cron 5 phút của `edu_hr` tự có khi cài | Không | Kiểm đang bật và chạy |
| 14 | Thông tin đăng nhập kỹ thuật | `list_db=False`, `dbfilter=^odoo_education$`, `http_interface=0.0.0.0`: chỉ xem lại, **không sửa `odoo.conf`** | Thiện | CLAUDE.md mục 10: siết cổng khi đưa vào dùng thật |
| 15 | Ngôn ngữ đối tác công ty và PDF | Đặt `partner.lang = vi_VN` cho đối tác của công ty **và** nhãn thuế của nước Việt Nam (`vat_label`), in lại PDF báo cáo NCKH để xác nhận nhãn "Tax ID"/tên nước tiếng Việt (bước h, mục 12) | Thiện/tôi | **Chưa xác minh** (bản in thử ngày 11/12 còn nhãn tiếng Anh trước khi đặt; nhãn thuế có thể không theo ngôn ngữ) |

### 9.6 Các bước đề xuất và cổng đồng ý (chưa làm bước nào)
| Bước | Việc | Chạm DB nào | Cổng |
|---|---|---|---|
| 1 | Viết script dựng DB sạch có chốt chặn tên; dựng `edu_hr_test_clean` từ trống; đo số module, chạy `-i edu_hr,edu_hr_research,edu_hr_kpi` (có và không `edu_hr_openeducat`); kiểm chức vụ, loại đơn vị, 103 hoạt động, cron, nhóm quyền | `edu_hr_test_clean` (xóa sau) | Thiện duyệt tập lệnh |
| 2 | Điền thử bảng kiểm 9.5 trên DB thử bằng dữ liệu giả; chốt "danh mục nền" (13 chức vụ) vào module hay tập lệnh | `edu_hr_test_clean` | Thiện quyết (đổi mã cần duyệt) |
| 3 | Hồi quy đầy đủ (đã đạt 1143); commit cục bộ mã và tài liệu tách riêng | DB thử | Không |
| 4 | Thiện báo giờ dừng dịch vụ; Thiện sao lưu; tôi chạy `backup_odoo_education.ps1 -RequireStopped -VerifyAttachments` chỉ khi Thiện yêu cầu | `odoo_education` (chỉ đọc) | Thiện |
| 5 | Đổi tên DB cũ thành bản lưu (ví dụ `odoo_education_old_20261212`, cả thư mục filestore), dựng DB mới `odoo_education`, cài theo 9.4, làm bảng kiểm 9.5 | DB mới | **Thiện đồng ý riêng** (quy tắc 2.3 áp dụng cho `odoo_education` hiện tại) |
| 6 | Thiện nạp Excel đơn vị, nhân sự thật; nghiệm thu | DB mới | Thiện |

Đường tiến độ đề xuất (nếu duyệt 12/12): 12–13/12 bước 1–2; 14/12 bước 3; 15–16/12 Thiện sao lưu và dừng dịch vụ, bước 5; 17–18/12 nạp dữ liệu thật và sửa lỗi; 19/12 nghiệm thu. Còn dư ít ngày, nên các bước này không chờ phần "so sánh kỳ trước" (tùy chọn).

### 9.7 Tên DB và cấu hình dịch vụ
- Cấu hình thật có `dbfilter=^odoo_education$` và URI Google gắn với một địa chỉ; đổi tên DB mới sang tên khác buộc sửa `odoo.conf`, điều tôi **không làm**. Vì vậy đề xuất: DB cũ **đổi tên** (kèm thư mục filestore cùng tên) rồi DB mới nhận lại đúng tên `odoo_education`.
- Đổi tên cần dịch vụ dừng và không phiên nào kết nối. Thư mục filestore thật chưa được xác minh trong tài liệu này (không có đường dẫn trong dự án); sẽ xác minh bằng lệnh hỏi cấu hình tiến trình của Odoo (không đọc `odoo.conf`).
- Cách khác (không khuyến nghị): tên DB mới khác, Thiện tự sửa `dbfilter`.

### 9.8 Điều cần Thiện quyết
1. Duyệt hướng **DB mới sạch** (9.3) và đổi tên DB cũ (9.7); hay chọn xóa tại chỗ.
2. Có dùng OpenEduCat trên DB thật không; nếu có thì module nào (9.4 bước 4).
3. SMTP: có cung cấp tài khoản gửi thư hay để tắt tới khi có (mục 4 bảng 9.5).
4. Địa chỉ truy cập thật (tên miền, HTTPS) và có bật bắt buộc Google trước 19/12 không.
5. Nội dung công ty (tên, địa chỉ, MST, logo).
6. 13 chức vụ và 3 loại đơn vị đưa vào **dữ liệu nền của module** (cần đổi mã và duyệt) hay nhập tay một lần.
7. Có cần nhập Excel cho NCKH trước 19/12 không (hiện chưa có).
8. G8 ở mục 5 thay bằng mục này, hay giữ song song.

### 9.9 Rủi ro và điểm chưa xác minh
- Thiết lập sót khi dựng lại: giảm bằng bảng 9.5 và bước "điền thử trên DB thử" (bước 2); nên in một bản đối chiếu tên khóa và số lượng giữa DB cũ và DB mới (chỉ đếm, không giá trị).
- Số module, hành vi cài mới không có migration, chức vụ trên DB trống: chưa xác minh (bước 1).
- Khôi phục từ sao lưu đã được diễn tập nhiều lần ở Đợt B–F (tài liệu 13), nhưng **đổi tên DB cũ cùng thư mục filestore** thì chưa diễn tập lần nào; sẽ thử trên một DB `edu_hr_test*` trước. Bước 4 vẫn phải có `pg_restore --list` và so checksum filestore.
- Dữ liệu thật có thể có chữ không chuẩn NFC hay mã có số 0 đầu; luồng nhập Excel đã xử lý (Đợt H3) nhưng chưa thử với file thật của Thiện.

## 10. Danh sách lệnh dựng `odoo_education` sạch (lập 11/12/2026, **CHƯA CHẠY, CHƯA ĐƯỢC DUYỆT**; chỉ chạy khi Thiện báo giờ dừng dịch vụ và đồng ý riêng theo CLAUDE.md §2.3)

Nguyên tắc: mỗi bước có **kiểm tra** (lệnh đọc, kết quả mong đợi) và **quay lại** (cách trở về trạng thái trước bước đó). Dừng ngay nếu kiểm tra sai, không chạy tiếp. Mọi lệnh PowerShell, thư mục `D:\ERP_EDUCATION`, cổng thử 8071/8074 (không trùng 8069 của dịch vụ). Dấu **[CHỜ GIÁ TRỊ THẬT]** là mục Thiện phải cung cấp; tôi không đọc, không ghi bí mật.

Đã kiểm trên `edu_hr_test_clean` (ngày 11/12/2026) với đúng thứ tự 5 bước bên dưới: ERROR/CRITICAL = 0 mỗi bước, tổng cuối 99 module (xem STATUS). Script dựng thật đã viết (chưa chạy thật): **`scripts\build_odoo_education.ps1 -Real`** (công cụ phụ `scripts\real_db_tools.py`): chốt chặn tên (chỉ `odoo_education` kèm `-Real`, hoặc `edu_hr_test*`), từ chối nếu DB hoặc thư mục filestore cùng tên đã tồn tại hoặc dịch vụ chưa dừng, bắt Thiện gõ cụm xác nhận, **không có lệnh xóa DB nào**. Đã thử logic bằng tên giả (`-SelfTest`: 21 ca, 0 lỗi; `-Real -DryRun` trên máy này bị từ chối vì `odoo_education` đang tồn tại). Xem mục 11.

> Bản chi tiết từng lệnh (ai chạy, dịch vụ chạy hay dừng, kết quả mong đợi, cách quay lui) của các bước B1-B9 nằm ở **mục 12** (soạn sau khi Thiện chốt 13 chức vụ); khi thực hiện dùng mục 12.

### A. Điều kiện trước khi bắt đầu (không chạm gì)
| # | Việc | Kiểm tra |
|---|---|---|
| A1 | Thiện đã tự sao lưu và gửi chặng tiếp theo; Thiện báo giờ dừng dịch vụ | Có tin nhắn của Thiện |
| A2 | Hồi quy đầy đủ đạt, mã đã commit cục bộ (không đẩy GitHub), **dữ liệu nền 13 chức vụ + 3 loại đơn vị đã được Thiện xác nhận và đã commit** | `git status` sạch (trừ `.claude/`), `git log -1` |
| A3 | Thiện đồng ý bằng lời cho **đúng lần này** | Có tin nhắn |

### B. Các bước (chạy tuần tự)
| Bước | Lệnh / việc | Kiểm tra sau bước | Quay lại nếu hỏng |
|---|---|---|---|
| B1 Dừng dịch vụ | `Stop-Service odoo-server-19.0` (PowerShell quản trị) | `(Get-Service odoo-server-19.0).Status` = `Stopped`; kết nối tới DB `odoo_education` = 0 (`SELECT count(*) FROM pg_stat_activity WHERE datname='odoo_education'` bằng psql chỉ-đọc) | `Start-Service odoo-server-19.0` |
| B2 Sao lưu | `.\scripts\backup_odoo_education.ps1 -RequireStopped -VerifyAttachments` (chỉ đọc DB) | Thư mục sao lưu **mới** có file `-Fc`; `pg_restore --list` thành công; số tệp và checksum filestore khớp | Không đổi gì ở DB, chỉ cần `Start-Service` |
| B3 Đổi tên DB cũ | `ALTER DATABASE odoo_education RENAME TO odoo_education_old_<yyyymmdd>;` chạy **từ kết nối DB khác** (ví dụ DB `postgres`). `pgpass` hiện chỉ khớp host `localhost` + DB `odoo_education`, nên Thiện tự đặt `PGPASSWORD` trong phiên PowerShell (tôi không đọc, không in); tài khoản DB là superuser nên có quyền | `SELECT datname FROM pg_database` có `odoo_education_old_<ngày>` và **không còn** `odoo_education` | `ALTER DATABASE odoo_education_old_<ngày> RENAME TO odoo_education;` |
| B4 Đổi tên filestore | Trước hết **xác minh** thư mục filestore của dịch vụ: `C:\Users\LENOVO\AppData\Local\OpenERP S.A.\Odoo\filestore\odoo_education` (chưa xác minh khớp `store_fname` trong `ir_attachment`: đếm vài tệp có thật). Rồi `Rename-Item <thư mục>\odoo_education odoo_education_old_<ngày>` | Thư mục mới đặt tên đúng; số tệp bằng số lúc B2 | `Rename-Item` ngược lại |
| B5 Dựng DB mới (5 bước cài, cổng 8071/8074, `--without-demo=True`, `--max-cron-threads=0`) | `.\scripts\build_odoo_education.ps1 -Real` (kiểm lại bằng `-Real -DryRun` ngay trước đó), gồm: (1) `-i edu_hr --load-language=vi_VN`; (2) 13 module OpenEduCat (`openeducat_core` … `openeducat_erp`); (3) `-i edu_hr_openeducat`; (4) `-i edu_hr_research`; (5) `-i edu_hr_kpi`; (6) gỡ `partner_autocomplete`; (7) đặt mật khẩu quản trị mạnh (Thiện nhập lúc chạy); với `-c odoo.conf` (không sửa conf) | Sau **mỗi** bước: log `ERROR`/`CRITICAL` = 0; `SELECT name,state FROM ir_module_module WHERE name IN (...)` = `installed`; sau bước 6: 98 module; `python scripts\check_clean_db.py` bản trỏ DB thật **chưa có** (hiện chỉ cho `edu_hr_test*`, tránh ghi: chỉ nên dùng phần chỉ-đọc, viết riêng nếu cần) | Dừng ở bước lỗi; `DROP DATABASE odoo_education` (DB mới, rỗng giá trị) + xóa thư mục filestore mới; làm lại B3–B4 ngược lại (đổi tên DB/filestore cũ về `odoo_education`) |
| B6 Dữ liệu nền kiểm lại | Truy vấn đọc: 13 chức vụ, 10 loại đơn vị, 103 hoạt động NCKH, 3 cron hoạt động, `hr_version` có `employee_id` rỗng = 0, `ir_mail_server` = 0 | Số đếm đúng | Như B5 |
| B7 Thiết lập (giao diện, Thiện hoặc tôi hướng dẫn) | Xem bảng C | Xem bảng C | Xem C |
| B8 Khởi động | `Start-Service odoo-server-19.0` | `curl.exe -s -o NUL -w "%{http_code}" http://localhost:8069/web/login` = 200; log dịch vụ không có `ERROR`; 3 cron nhân sự chạy | `Stop-Service`, đổi tên ngược B3–B4, `Start-Service` |
| B9 Nghiệm thu nhập liệu | Thiện nhập Excel đơn vị rồi nhân sự thật; không nhập Excel cho NCKH (Thiện đã chốt) | Xem trước đúng, nhập lại không trùng | Nếu hỏng nặng: quay lại B3–B4 (DB cũ vẫn nguyên) |

### C. Thiết lập trên DB mới (bảng kiểm 9.5 sau khi đã thử)
| # | Hạng mục | Cách làm | Trạng thái giá trị |
|---|---|---|---|
| C1 | **Mật khẩu quản trị** | **Đã xác minh (11/12/2026): DB tạo bằng dòng lệnh có tài khoản `admin` mật khẩu mặc định `admin`** (kiểm bằng so khớp băm trên DB thử, không in gì). Script dựng đặt lại ở bước 7 (nhập lúc chạy, >= 12 ký tự, >= 3 loại ký tự, không chứa chuỗi dễ đoán); nếu bước 7 lỗi thì **không khởi động dịch vụ**. Việc đặt mật khẩu tạo thêm một thư "Cập nhật bảo mật" trong hàng đợi (không có SMTP nên không gửi đi) | Thiện tự nhập, tôi không thấy giá trị |
| C2 | Đăng nhập quản trị = email công việc; hồ sơ nhân sự của quản trị (`staff_code`, email trùng đăng nhập, đang công tác); nhóm Phụ trách nhân sự | Form Odoo | Email thật: **[CHỜ GIÁ TRỊ THẬT]** |
| C3 | Công ty: tên, địa chỉ, MST, điện thoại, email, website, **logo**; tiền VND; bố cục báo cáo; `partner.lang = vi_VN` (để nhãn PDF tiếng Việt) | Cài đặt → Công ty | **[CHỜ GIÁ TRỊ THẬT]**: tên, địa chỉ, MST, logo |
| C3b | Ngôn ngữ đối tác công ty | Đặt `partner.lang = vi_VN` cho đối tác của công ty **và** đặt nhãn thuế của nước Việt Nam (`res.country.vat_label` = "Mã số thuế"; mã nguồn Odoo `web.external_layout_*` in `company.country_id.vat_label or 'Tax ID'`, chữ "Tax ID" nằm trong biểu thức nên **không dịch theo ngôn ngữ**, đây là giả thuyết chưa in thử) rồi **in lại PDF báo cáo NCKH năm học** để xác nhận (bản in thử ngày 11/12 trước khi đặt còn nhãn tiếng Anh); chi tiết bước h ở mục 12 | Thiện/tôi, **chưa xác minh** |
| C4 | `web.base.url` | Cài đặt kỹ thuật | **[CHỜ GIÁ TRỊ THẬT]**: tên miền, HTTPS |
| C5 | Đăng nhập Google: `edu_hr.google_client_id`, `edu_hr.google_client_secret`, `edu_hr.google_redirect_uri` (`/edu_hr/google/callback`), `edu_hr.google_required` giữ **0** | Thiện tự nhập | **[CHỜ GIÁ TRỊ THẬT]** (Google OAuth) |
| C6 | SMTP | **Để tắt** (không tạo `ir.mail_server`) tới khi Thiện có tài khoản | Thiện chốt: tắt |
| C7 | `partner_autocomplete` | **Bước 6 của script gỡ sẵn** (đã thử trên DB thử: không module nào phụ thuộc, 303 test NCKH/KPI (gồm tour trình duyệt) đạt sau khi gỡ, cài thêm module khác không kéo nó lại). **Không gỡ `iap`/`iap_mail`**: OpenEduCat (`sms`) cần chúng. Lý do ở mục 11.2 | Đề xuất, chờ Thiện duyệt |
| C8 | Quyền phạm vi, kỳ KPI, bộ tiêu chí, năm học NCKH | Admin nhập theo quy chế thật (bảng 9.5 mục 10–12) | **[CHỜ GIÁ TRỊ THẬT]** (quy chế, năm học) |

### D. Quay lại tổng quát (trong mọi trường hợp DB cũ còn nguyên)
1. `Stop-Service odoo-server-19.0`; kiểm 0 kết nối.
2. Từ DB `postgres`: `ALTER DATABASE odoo_education RENAME TO odoo_education_failed_<ngày>;` rồi `ALTER DATABASE odoo_education_old_<ngày> RENAME TO odoo_education;`.
3. Đổi tên ngược hai thư mục filestore (DB mới → `..._failed_<ngày>`, DB cũ → `odoo_education`).
4. `Start-Service odoo-server-19.0`; kiểm HTTP 200. Chỉ xóa `..._failed_` khi Thiện yêu cầu.

### E. Điều đã phát hiện khi diễn tập cần Thiện biết (chi tiết ở STATUS)
1. Core Odoo gửi thư "Cập nhật bảo mật" tới email quản trị mỗi lần đổi đăng nhập hoặc mật khẩu quản trị; khi có SMTP thật, thư đi tới email thật. Không do `edu_hr*`. Nên đặt đăng nhập/mật khẩu quản trị **trước** khi cấu hình SMTP.
2. `partner_autocomplete` và `iap` đã cài sẵn; khi mở giao diện có lệnh `res.company/iap_enrich_auto` (làm giàu thông tin công ty). **Chưa xác minh** có gửi tên/MST công ty ra dịch vụ IAP bên ngoài hay không.
3. `http_interface=0.0.0.0`: cổng 8069 mở trên mọi giao diện; siết khi đưa vào dùng thật (CLAUDE.md §10, tôi không sửa `odoo.conf`).
4. Trang cá nhân (`edu_hr`) ở khung điện thoại 390 px: menu trái không thu gọn, vùng nội dung còn khoảng 130 px (ảnh `*_hep_*`). Khung ≥ 1440 px đạt. Cần Thiện quyết có sửa không.

## 11. Kết quả xác minh bổ sung (11/12/2026, chiều): `partner_autocomplete`/`iap`, bảo mật khởi động, filestore, script dựng thật (chưa chạm `odoo_education`)

### 11.1 Dữ liệu nền: "Không" và "BGH" có được tham chiếu không (chỉ đọc)
| Mục | Trong mã / test / Excel | Trên `odoo_education` (SELECT chỉ đọc) | Nhận xét |
|---|---|---|---|
| Chức vụ giữ chỗ (gợi ý quyền `khac`) | **Đã quyết bỏ (11/12/2026).** Không có trong mã sản xuất, không có trong 5 file Excel mẫu. **Đính chính:** nhập Excel không chỉ khớp danh mục; chữ chức vụ chưa có trong danh mục được **tạo thành chức vụ mới** (gợi ý quyền `khac`, preview báo "danh mục mới"; test `test_position_column_uses_catalog`), nên file Excel thật có ô chức vụ ghi đúng chữ giữ chỗ sẽ tự sinh lại dòng này; ô để trống thì không tạo gì (test `test_blank_position_is_valid_in_excel_and_creates_no_catalog_entry`) | trên `odoo_education` cũ: 0 hồ sơ, 0 kiêm nhiệm, 0 điều chuyển dùng | Bỏ đi không hỏng gì; để trống chức vụ vẫn lưu được hồ sơ (test `test_profile_can_be_saved_without_a_position`) |
| Loại đơn vị "BGH" | **Có**: `models/organization_chart.py` (`_overview`) nhận loại tên `BGH` hoặc `Ban Giám hiệu` (hoặc tên đơn vị bắt đầu "Ban Giám hiệu") để dựng khối Ban Giám hiệu của sơ đồ tổ chức; không có trong Excel mẫu; quyền theo phạm vi dùng loại "Ban" (không phải BGH) | 1 đơn vị dùng loại BGH; loại "Ban" cũng có 1 đơn vị | Mã chủ động hỗ trợ tên `BGH`; nên **giữ** để sơ đồ nhận đúng khi nạp đơn vị thật có loại này. Không trùng "Ban": "Ban" nhận quyền Trưởng/Phó ban, "BGH" chỉ để nhận diện khối Ban Giám hiệu |

### 11.2 `partner_autocomplete` và `iap` (đọc mã Odoo, log, và thử trên DB thử `edu_hr_test_ac`)
- **Có gửi dữ liệu ra ngoài không.** Hai đường, cả hai cần địa chỉ ra Internet tới `partner-autocomplete.odoo.com`: (a) khi quản trị mở giao diện, `res.company.iap_enrich_auto` làm giàu thông tin công ty **một lần** (cờ `iap_enrich_auto_done`); hàm trước hết rút tên miền từ email/website của công ty, **không có tên miền thì dừng, không gọi mạng** (trên DB sạch log ghi "Starting enrich of company…" rồi trả về sau ~20 ms, không có yêu cầu mạng). Nếu công ty đã có email/website khi cờ còn chưa đặt, nó gửi tên miền kèm `database.uuid`, phiên bản Odoo, ngôn ngữ, mã nước, mã bưu chính; (b) các ô tên/MST trên form công ty và liên hệ có widget gợi ý, gửi chữ đang gõ (tên đơn vị/MST) tới IAP; có token tài khoản IAP tự tạo cục bộ nên **gọi được**. Khi chạy test thì chặn ("Test mode"). Tóm lại: **có khả năng gửi dữ liệu ra ngoài, nhưng không tự gửi dữ liệu nhân sự**; rủi ro chính là tên công ty/MST/tên miền và chữ gõ vào ô gợi ý.
- **Gỡ có hỏng module khác không.** `partner_autocomplete`: **không module nào phụ thuộc** (trong 99 module của bản dựng; trong cây Odoo chỉ `point_of_sale`, không cài). Đã thử gỡ bằng `button_immediate_uninstall` trên DB thử: không lỗi, còn 98 module; cài thêm `hr_skills` sau đó **không** kéo nó lại (dù `auto_install=True`); chạy lại `edu_hr_research`, `edu_hr_kpi` (gồm các tour trình duyệt) sau khi gỡ: 303 test đạt (lần chạy đó có thêm test bố cục mới của Trang cá nhân, lỗi do đo sai bề rộng trong chính test, đã sửa và chạy lại đạt). **`iap` và `iap_mail` không gỡ được** nếu giữ OpenEduCat: `sms` (cần `iap_mail`) bị `openeducat_assignment`, `openeducat_library`, `openeducat_erp` phụ thuộc; gỡ `iap` kéo theo cả ba và `base_automation`. `iap` không gọi mạng nếu không ai dùng dịch vụ.
- **Đề xuất:** đưa việc gỡ `partner_autocomplete` vào bước dựng thật (đã làm: bước 6 của `build_odoo_education.ps1`; cũng chạy trong `build_clean_test_db.ps1` trừ khi `-KeepAutocomplete`); giữ `iap`/`iap_mail`/`sms`. Không còn là việc phải nhớ làm tay. **Chưa gỡ trên DB nào ngoài DB thử.** `snailmail` (thư giấy qua IAP) cũng cài tự động và không cần dùng; để nguyên (gỡ cần quyết riêng) vì không gọi mạng khi không dùng.

### 11.3 Bảo mật khởi động (đề xuất, **không sửa `odoo.conf`**)
- **Mật khẩu mặc định (đã xác minh):** DB tạo bằng `odoo-bin -i` có tài khoản `admin` với mật khẩu **`admin`** (so khớp băm trên DB thử; DB thử đã dùng làm mẫu, không phải DB thật). Với `http_interface=0.0.0.0` đây là lỗ hổng nếu dịch vụ khởi động trước khi đổi.
- **Cách đặt mật khẩu mạnh khi dựng:** bước 7 của `build_odoo_education.ps1 -Real`: hỏi mật khẩu hai lần bằng `Read-Host -AsSecureString` (không hiện, không ghi vào script, log, kho hay lịch sử lệnh), chuyển cho tiến trình con qua biến môi trường `EDU_ADMIN_PW` rồi xóa; `real_db_tools.py set_admin` từ chối mật khẩu < 12 ký tự, < 3 loại ký tự, hoặc chứa `admin`/`password`/`odoo`…; ghi xong **kiểm lại bằng băm** (không in) và đặt luôn múi giờ `Asia/Ho_Chi_Minh`, ngôn ngữ `vi_VN` (tài khoản mới có `tz` rỗng; mã tính "hôm nay" theo giờ Bangkok). Nếu bước này lỗi, script dừng và dặn **không khởi động dịch vụ**. Đã thử trên DB thử: mật khẩu cũ `admin` hết đúng, mật khẩu mới đúng, tz/lang đặt đúng. Phát hiện khi thử: lần đầu script nhắm nhầm người dùng nội bộ id 1 thay vì quản trị id 2; đã sửa và có bước kiểm lại bằng băm nên lỗi dạng này không thể lọt qua.
- **Cấu hình an toàn cho tới khi có HTTPS (Thiện tự sửa trong `odoo.conf`, phần `[options]`, rồi khởi động lại dịch vụ):**
  | Khóa | Hiện tại (xác minh) | Đề xuất | Tác dụng |
  |---|---|---|---|
  | `http_interface` | `0.0.0.0` (đã xác minh: cổng 8069 đang nghe ở mọi giao diện, tiến trình 8136) | `127.0.0.1` | Chỉ máy này truy cập được (`http://localhost:8069`); đủ để nạp dữ liệu và thử Google OAuth qua localhost. Khi có HTTPS thì đặt sau reverse proxy (cùng máy) và vẫn giữ `127.0.0.1` |
  | `list_db` | `False` (đã đặt) | giữ nguyên | Chặn hàm quản lý DB |
  | `dbfilter` | `^odoo_education$` (đã đặt) | giữ nguyên | Chỉ một DB |
  | `admin_passwd` | **chưa xác minh** (không đọc `odoo.conf`) | mật khẩu mạnh riêng, khác mật khẩu quản trị, Thiện tự đặt, không đưa vào kho | Mật khẩu chủ của DB manager; với `list_db=False` đã bị chặn nhưng vẫn nên mạnh |
  | `proxy_mode` | chưa đặt | `True` **chỉ khi** có reverse proxy HTTPS | Tin tiêu đề `X-Forwarded-*`; không bật khi không có proxy |
  | `smtp_*` | không đặt (SMTP tắt) | giữ không đặt | Không gửi thư; hàng đợi thư bảo mật không đi đâu |
  Thêm lớp phòng thủ ngoài Odoo (Thiện làm bằng Windows Firewall): chặn kết nối **vào** cổng 8069 từ mạng ngoài cho tới khi có HTTPS. Google OAuth qua `http` chỉ hợp lệ với `localhost`, nên cấu hình trên không cản việc thử đăng nhập Google.

### 11.4 Đường dẫn filestore thật của dịch vụ (xác minh chỉ đọc)
- Dịch vụ Windows `odoo-server-19.0` chạy bằng **LocalSystem** (qua `nssm`), nên nếu không có `data_dir` thì nó sẽ dùng thư mục hồ sơ của LocalSystem (không truy cập được từ tài khoản của tôi). Nhưng `odoo.conf` **có đặt `data_dir`** (đọc đúng khóa này, không đọc khóa nào khác) = `C:\Users\LENOVO\AppData\Local\OpenERP S.A.\Odoo`.
- Đối chiếu: lấy 400 `store_fname` mới nhất trong `ir_attachment` của `odoo_education` (SELECT chỉ đọc), **400/400** có mặt trong `...\Odoo\filestore\odoo_education` (549 tệp). Kết luận: thư mục filestore thật là `C:\Users\LENOVO\AppData\Local\OpenERP S.A.\Odoo\filestore\odoo_education`. Bước B4 đổi tên đúng thư mục này (`Rename-Item … odoo_education odoo_education_old_<ngày>`); `build_odoo_education.ps1` tự từ chối nếu thư mục này còn tồn tại.

### 11.5 Chốt chặn của `build_odoo_education.ps1` (thử bằng tên giả, không tạo DB `odoo_education`)
`-SelfTest` (không chạm DB) chạy 21 ca: tên không hợp lệ (`postgres`, `template1`, `odoo_education_old`, `ODOO_EDUCATION`, tên có dấu `;`, tên rỗng) → từ chối; `odoo_education` thiếu `-Real` → từ chối; `-Real` với tên khác → từ chối; DB đã có → từ chối; filestore đã có → từ chối; dịch vụ chưa dừng → từ chối; cụm xác nhận sai hoa/thường, thừa dấu cách, tên khác, rỗng → từ chối. Kết quả 0 lỗi. Chạy thật các chốt chặn chỉ-đọc: `-Real -DryRun` → "TỪ CHỐI: DB 'odoo_education' đã tồn tại"; `-DryRun` không `-Real` → từ chối; `-Database odoo_education_x` → từ chối; `-Database edu_hr_test_ac -DryRun` → từ chối vì đã có; `-Database edu_hr_test_guard -DryRun` → đạt và in kế hoạch 7 bước. Script **không chứa lệnh xóa** DB hay thư mục; nếu một bước lỗi thì giữ nguyên DB và chỉ in cách xử lý tay.

## 12. Danh sách lệnh chặng 3: dựng `odoo_education` sạch (soạn 11/12/2026; **CHƯA CHẠY lệnh nào, CHƯA chạm `odoo_education`**; thay thế bảng B ở mục 10 khi thực hiện)

**Quy ước.** "Thiện" = chủ dự án chạy trong PowerShell **quản trị** (Run as administrator), thư mục `D:\ERP_EDUCATION`. "Claude" = tôi, chỉ chạy lệnh **chỉ đọc** hoặc trên DB `edu_hr_test*`. Mọi lệnh Thiện chạy được lấy nguyên văn từ cột "Lệnh". Dừng ngay và báo nếu bất kỳ kết quả nào khác cột "Mong đợi"; **không** tự xử lý bằng `DROP DATABASE`, `pg_terminate_backend` hay xóa tệp. Đặt một lần ở đầu phiên và dùng xuyên suốt (thay bằng ngày thật, **cùng một giá trị cho mọi bước**):

```powershell
$ngay = '20261215'   # yyyymmdd của ngày thực hiện
$psql = 'C:\Program Files\Odoo 19.0.20261102\PostgreSQL\bin\psql.exe'
$fs   = 'C:\Users\LENOVO\AppData\Local\OpenERP S.A.\Odoo\filestore'   # data_dir đã xác minh ở mục 11.4
$conf = 'C:\Program Files\Odoo 19.0.20261102\server\odoo.conf'
```

### Bước 0. Chuẩn bị (dịch vụ **đang chạy**)
| # | Lệnh | Ai | Dịch vụ | Mong đợi | Quay lui |
|---|---|---|---|---|---|
| 0.1 | `git status --short; git log --oneline -3` | Thiện hoặc Claude | chạy | Chỉ còn `.claude/` chưa theo dõi; 3 commit mới nhất của dự án đã có (dữ liệu nền 13 chức vụ, script dựng, tài liệu) | Không đổi gì |
| 0.2 | `.\scripts\build_odoo_education.ps1 -SelfTest` | Thiện hoặc Claude | chạy | Kết thúc bằng dòng `Tổng: 0 lỗi. (Không chạm DB nào.)` | Không đổi gì |
| 0.3 | `.\scripts\backup_odoo_education.ps1 -DryRun` | Thiện | chạy | Báo công cụ, xác thực `pgpass`, dịch vụ; **không** có dòng `FAIL`; không tạo thư mục | Không đổi gì |
| 0.4 | Thiện chuẩn bị sẵn: mật khẩu quản trị mới (>= 12 ký tự, >= 3 loại ký tự, không chứa `admin`, `password`, `odoo`...), mật khẩu `admin_passwd` mới cho `odoo.conf`, **mật khẩu PostgreSQL** của tài khoản `odoo_education` (cho bước c), thông tin còn chờ: Google OAuth, tên miền, công ty, logo (bảng C mục 10) | Thiện | - | Có đủ trước khi dừng dịch vụ (giảm thời gian ngừng) | - |

### (a) Dừng dịch vụ
| # | Lệnh | Ai | Dịch vụ | Mong đợi | Quay lui |
|---|---|---|---|---|---|
| a1 | `Stop-Service -Name odoo-server-19.0` | Thiện | chạy → **dừng** | Trả về sau vài giây | `Start-Service -Name odoo-server-19.0` |
| a2 | `(Get-Service odoo-server-19.0).Status` | Thiện | dừng | `Stopped`. Nếu `StopPending` quá 60 giây: **dừng và báo**, không `Stop-Process` cưỡng bức khi chưa hỏi | Như a1 |
| a3 | `$env:PGOPTIONS='-c default_transaction_read_only=on'; & $psql --no-password -h localhost -U odoo_education -d odoo_education -At -c "SELECT count(*) FROM pg_stat_activity WHERE datname='odoo_education' AND pid <> pg_backend_pid()"` | Thiện hoặc Claude | dừng | `0` (không phiên nào khác; bản thân kết nối này đã loại trừ). Nếu > 0: đóng pgAdmin/DBeaver/phiên khác rồi chạy lại | Không đổi gì |

### (b) Sao lưu `pg_dump` + sao chép filestore (chỉ đọc nguồn; **cổng §2.3.1**)
| # | Lệnh | Ai | Dịch vụ | Mong đợi | Quay lui |
|---|---|---|---|---|---|
| b1 | `.\scripts\backup_odoo_education.ps1 -RequireStopped -VerifyAttachments` | Thiện | dừng | Tạo thư mục **mới** `D:\ERP_EDUCATION_BACKUPS\odoo_education\<yyyy-MM-dd_HHmmss>\` gồm `odoo_education.dump` (`-Fc`), `dump-toc.txt`, `filestore\odoo_education\`, `SHA256SUMS.txt`, `backup-info.json`; cuối cùng in `pg_restore --list thành công; filestore khớp số tệp và checksum` | Script chỉ ghi vào thư mục mới (khi lỗi tự đổi tên `_FAILED`, **không dùng**). Không đổi DB/filestore thật; chạy lại hoặc `Start-Service` |
| b2 | Đặt `$bk = 'D:\ERP_EDUCATION_BACKUPS\odoo_education\<thư mục vừa tạo>'` rồi `Get-Content "$bk\backup-info.json"` | Thiện | dừng | Có tên DB, kích thước dump, số tệp filestore, thời điểm | - |
| b3 | `(Get-Item "$bk\odoo_education.dump").Length` | Thiện | dừng | > 0 và cùng bậc kích thước với các bản sao lưu cũ (`Get-ChildItem D:\ERP_EDUCATION_BACKUPS\odoo_education -Recurse -Filter *.dump \| Select-Object FullName,Length`) | Chạy lại b1 |
| b4 | `& 'C:\Program Files\Odoo 19.0.20261102\PostgreSQL\bin\pg_restore.exe' --list "$bk\odoo_education.dump" \| Select-String 'TABLE DATA public (res_users\|hr_employee\|ir_attachment\|edu_hr_position)'` | Thiện hoặc Claude | dừng | Có đủ 4 dòng `TABLE DATA` (đọc tệp dump, không kết nối DB) | Chạy lại b1; **không** sang bước c |
| b5 | `(Get-ChildItem "$bk\filestore\odoo_education" -Recurse -File \| Measure-Object).Count` và `(Get-ChildItem "$fs\odoo_education" -Recurse -File \| Measure-Object).Count` | Thiện | dừng | Hai số **bằng nhau** (ngày 11/12 nguồn có 549 tệp; số lúc dựng sẽ khác) | Chạy lại b1 |
| b6 | `Get-Content "$bk\SHA256SUMS.txt" \| Select-Object -First 3` rồi so với `(Get-FileHash "$bk\odoo_education.dump" -Algorithm SHA256).Hash` | Thiện | dừng | Hash dump khớp dòng của `odoo_education.dump` (đã bỏ phân biệt hoa/thường) | Chạy lại b1 |
| b7 | (**Khuyến nghị**) Sao chép thư mục `$bk` sang **ổ khác** (USB/ổ ngoài): `robocopy $bk "E:\sao_luu\odoo_education_$ngay" /E /COPY:DAT` | Thiện | dừng | Mã thoát < 8 | Không đổi gì |
| b8 | (**Tùy chọn, nên làm một lần**) Diễn tập khôi phục vào DB **thử**: Claude chạy `pg_restore` của bản sao lưu vào `edu_hr_test_restore`, kiểm số bảng và số dòng chính, rồi xóa DB thử | Claude (theo yêu cầu) | không cần | `pg_restore` thành công, số dòng khớp. Script sao lưu ghi rõ "chưa diễn tập khôi phục" | Xóa DB thử bằng `drop_edu_hr_test_db.py` |

**Cổng:** chỉ sang (c) khi b3-b6 đều đạt và Thiện nói "đã kiểm sao lưu".

### (c) Đổi tên DB cũ và thư mục filestore cũ (**tách khỏi script dựng; script KHÔNG làm bước này**)
`pgpass` chỉ khớp DB `odoo_education`, nên lệnh đổi tên (kết nối DB `postgres`) cần mật khẩu PostgreSQL do Thiện nhập trong phiên; tôi không đọc, không ghi.
| # | Lệnh | Ai | Dịch vụ | Mong đợi | Quay lui |
|---|---|---|---|---|---|
| c1 | `$sec = Read-Host 'Mật khẩu PostgreSQL (không lưu)' -AsSecureString; $env:PGPASSWORD = [System.Net.NetworkCredential]::new('', $sec).Password` | Thiện | dừng | Không in gì; biến chỉ tồn tại trong phiên này | `Remove-Item Env:\PGPASSWORD` |
| c2 | `& $psql -h localhost -U odoo_education -d postgres -At -c "SELECT count(*) FROM pg_stat_activity WHERE datname='odoo_education'"` | Thiện | dừng | `0` (kết nối này ở DB `postgres` nên không tính). Nếu > 0: `& $psql -h localhost -U odoo_education -d postgres -c "SELECT pid, usename, application_name, client_addr, state FROM pg_stat_activity WHERE datname='odoo_education'"`, đóng công cụ đang giữ phiên, chạy lại c2 | Không đổi gì |
| c3 | `& $psql -h localhost -U odoo_education -d postgres -v ON_ERROR_STOP=1 -c "ALTER DATABASE odoo_education RENAME TO odoo_education_old_$ngay;"` | Thiện | dừng | In `ALTER DATABASE`. Lỗi `database is being accessed by other users` nghĩa là còn kết nối: quay lại c2 | `& $psql -h localhost -U odoo_education -d postgres -c "ALTER DATABASE odoo_education_old_$ngay RENAME TO odoo_education;"` |
| c4 | `& $psql -h localhost -U odoo_education -d postgres -At -c "SELECT datname FROM pg_database WHERE datname LIKE 'odoo_education%' ORDER BY 1"` | Thiện hoặc Claude | dừng | Đúng một dòng: `odoo_education_old_<ngày>` (**không còn** `odoo_education`) | Như c3 |
| c5 | `Rename-Item -LiteralPath "$fs\odoo_education" -NewName "odoo_education_old_$ngay"` | Thiện | dừng | Không lỗi. Nếu báo đang bị dùng: còn tiến trình giữ tệp (dịch vụ chưa dừng hẳn): quay lại a2 | `Rename-Item -LiteralPath "$fs\odoo_education_old_$ngay" -NewName odoo_education` |
| c6 | `Test-Path "$fs\odoo_education"` rồi `(Get-ChildItem "$fs\odoo_education_old_$ngay" -Recurse -File \| Measure-Object).Count` | Thiện | dừng | `False`; số tệp **bằng** số ở b5 | Như c5 |
| c7 | `Remove-Item Env:\PGPASSWORD` | Thiện | dừng | Biến mất | - |

### (d) Chạy script dựng thật (**không gồm bước đổi tên (c)**; nó từ chối nếu DB hoặc filestore cùng tên còn tồn tại)
| # | Lệnh | Ai | Dịch vụ | Mong đợi | Quay lui |
|---|---|---|---|---|---|
| d1 | `.\scripts\build_odoo_education.ps1 -Real -DryRun` | Thiện | dừng | `Chốt chặn đạt cho 'odoo_education' (Real=True; DB chưa có, filestore chưa có; dịch vụ đã dừng).` rồi kế hoạch 7 bước; thoát mã 0. Nếu `TỪ CHỐI: ...`: làm theo lý do (thường là c chưa xong) | Không đổi gì |
| d2 | `.\scripts\build_odoo_education.ps1 -Real` | Thiện (cần gõ tay; không chạy được ở môi trường không tương tác) | dừng | Gõ đúng `DUNG odoo_education SACH`, rồi mật khẩu quản trị hai lần. Khoảng 3-10 phút (trên máy này bước OpenEduCat đã đo từ 1 đến 7 phút). In `Bước 1..5` với `ERROR/CRITICAL=0` và số module nạp 60/96/97/98/99; `Bước 6: partner_autocomplete: installed`; `Bước 7: Đã đặt mật khẩu quản trị (không in)...`; dòng cuối `Xong: DB 'odoo_education' đã dựng (7 bước)... CHƯA khởi động dịch vụ` | Script **không bao giờ xóa DB**. Nếu lỗi ở bước n: giữ nguyên, gửi tôi đường dẫn log. Đưa DB dở dang sang bên: `ALTER DATABASE odoo_education RENAME TO odoo_education_failed_$ngay;` (kết nối DB `postgres`, như c1-c3) và `Rename-Item "$fs\odoo_education" "odoo_education_failed_$ngay"` nếu thư mục có; rồi **hoặc** sửa lỗi và chạy lại d2, **hoặc** quay về bản cũ theo mục "Quay lui tổng quát" |
| d3 | `Get-ChildItem "$env:TEMP\edu_hr_real" \| Sort-Object LastWriteTime -Descending \| Select-Object -First 5 Name,Length` | Thiện hoặc Claude | dừng | Có 5 tệp log `build_odoo_education_<ngày giờ>_step1..5.log` | - |

### (e) Sửa `odoo.conf` (Thiện tự làm; tôi không đọc, không sửa)
| # | Lệnh | Ai | Dịch vụ | Mong đợi | Quay lui |
|---|---|---|---|---|---|
| e1 | `Copy-Item $conf "$conf.truoc_$ngay"` | Thiện | dừng | Có bản sao cùng thư mục `server\` (nằm ngoài kho dự án; **không** commit, không chép vào thư mục sao lưu) | - |
| e2 | Mở `$conf` bằng Notepad quản trị, trong phần `[options]` đặt: `http_interface = 127.0.0.1`; `admin_passwd = <mật khẩu mạnh mới>`; **giữ nguyên** `list_db = False`, `dbfilter = ^odoo_education$`, `data_dir`; **không** thêm `smtp_*`, **không** đặt `proxy_mode` khi chưa có proxy HTTPS | Thiện | dừng | Lưu tệp | `Copy-Item "$conf.truoc_$ngay" $conf -Force` |
| e3 | `Select-String -Path $conf -Pattern '^(http_interface\|list_db\|dbfilter\|data_dir)\s*='` (chỉ bốn khóa, **không** in cả tệp) | Thiện | dừng | `http_interface = 127.0.0.1`, `list_db = False`, `dbfilter = ^odoo_education$`, `data_dir = C:\Users\LENOVO\AppData\Local\OpenERP S.A.\Odoo` | Như e2 |
| e4 | (Tùy chọn) Windows Firewall: `New-NetFirewallRule -DisplayName 'Chan Odoo 8069 tu ngoai' -Direction Inbound -LocalPort 8069 -Protocol TCP -Action Block` | Thiện | dừng | Quy tắc tạo thành công | `Remove-NetFirewallRule -DisplayName 'Chan Odoo 8069 tu ngoai'` |

### (f) Khởi động dịch vụ
| # | Lệnh | Ai | Dịch vụ | Mong đợi | Quay lui |
|---|---|---|---|---|---|
| f1 | `Start-Service -Name odoo-server-19.0` | Thiện | dừng → **chạy** | Không lỗi; đợi 30-60 giây | `Stop-Service -Name odoo-server-19.0` rồi **Quay lui tổng quát** |
| f2 | `(Get-Service odoo-server-19.0).Status; Get-NetTCPConnection -LocalPort 8069 -State Listen \| Select-Object LocalAddress` | Thiện hoặc Claude | chạy | `Running`; `LocalAddress` = `127.0.0.1` (không còn `0.0.0.0`) | Như f1 |
| f3 | `curl.exe -s -o NUL -w "%{http_code}" http://localhost:8069/web/login` | Thiện hoặc Claude | chạy | `200` | Như f1 |
| f4 | `Select-String -Path 'C:\Program Files\Odoo 19.0.20261102\server\odoo.log' -Pattern ' (ERROR\|CRITICAL) ' \| Select-Object -Last 5` | Thiện hoặc Claude | chạy | Không có dòng mới sau thời điểm `Start-Service` (dòng cũ trước đó bỏ qua) | Như f1 |

### (g) Kiểm tra sau dựng
| # | Lệnh / thao tác | Ai | Dịch vụ | Mong đợi | Quay lui |
|---|---|---|---|---|---|
| g1 | Mở `http://localhost:8069`, đăng nhập `admin` + **mật khẩu mới** | Thiện | chạy | Vào được, giao diện tiếng Việt, múi giờ Việt Nam | Quay lui tổng quát |
| g2 | `curl.exe -s -X POST -H "Content-Type: application/json" -d '{\"jsonrpc\":\"2.0\",\"method\":\"call\",\"params\":{\"db\":\"odoo_education\",\"login\":\"admin\",\"password\":\"admin\"}}' http://localhost:8069/web/session/authenticate` | Thiện hoặc Claude | chạy | Phản hồi có trường `error` (sai đăng nhập), **không** có `uid`. (Định dạng chính xác chưa thử trên dịch vụ này; tiêu chí là mật khẩu mặc định bị từ chối) | **Nếu `admin`/`admin` vào được: dừng dịch vụ ngay và báo** |
| g3 | `$env:PGOPTIONS='-c default_transaction_read_only=on'; & $psql --no-password -h localhost -U odoo_education -d odoo_education -f scripts\check_after_build.sql` | Claude hoặc Thiện | chạy | Từng mục `[G1]`..`[G12]` đúng giá trị dòng "MONG ĐỢI" (đã chạy trên DB dựng thử ngày 11/12, khớp): **1 tài khoản hoạt động** (quản trị); **13 chức vụ** đều có xml_id; **10 loại đơn vị** gồm Thư viện, Trạm Y tế, BGH; **3 cron** `ir_cron_edu_hr_*` bật; `partner_autocomplete` = `uninstalled`; `iap`, `iap_mail`, `snailmail`, `sms` = `installed`; `edu_hr 19.0.2.13.0`, `edu_hr_research 19.0.1.2.1`, `edu_hr_kpi 19.0.1.3.1`, `edu_hr_openeducat 19.0.1.0.0` đều `installed`; 13 module `openeducat_*`; tổng **98** module `installed`; `hr_employee` = 1, `hr_department` = 1 (đơn vị "Quản trị": đơn vị gốc mặc định của module `hr`, mã trống, không theo công ty; lưu trữ khi nhập đơn vị thật), mọi bảng nghiệp vụ khác = 0; `hr_version` mồ côi = 0; máy chủ thư = 0, thư hàng đợi = 1 (thư bảo mật do đặt mật khẩu, không gửi đi); tên công ty còn "My Company" cho tới khi nhập thật | Chỉ đọc, không đổi gì |
| g4 | `(Get-ChildItem "$fs\odoo_education" -Recurse -File \| Measure-Object).Count` sau khi đã mở trang đăng nhập và vào được | Thiện hoặc Claude | chạy | > 0 (chứng tỏ dịch vụ ghi vào đúng thư mục filestore mới) | Quay lui tổng quát |
| g5 | Trong giao diện: ứng dụng OpenEduCat mở được (danh sách trống, không lỗi); "Quản lý nhân sự" và "Thông tin cá nhân" mở được; tab Nghiên cứu khoa học và KPIs ở Trang cá nhân mở được | Thiện | chạy | Không có thông báo lỗi; danh sách trống | Quay lui tổng quát |
| g6 | Kiểm `edu_hr.google_required` = 0 (Cài đặt kỹ thuật → Tham số hệ thống) | Thiện | chạy | `0` hoặc chưa có (chưa bật bắt buộc Google trước khi thử xong) | - |

### (h) Mục 15 bảng kiểm: ngôn ngữ đối tác công ty, nhãn thuế và in lại PDF (sau khi nhập công ty, bảng C mục 10; **chờ giá trị thật**)
| # | Lệnh / thao tác | Ai | Dịch vụ | Mong đợi | Quay lui |
|---|---|---|---|---|---|
| h1 | Cài đặt → Công ty: nhập tên, địa chỉ, **Quốc gia = Việt Nam**, **mã số thuế**, logo; chọn bố cục báo cáo (Tiêu chuẩn) | Thiện | chạy | Lưu được. Trên DB mới bố cục báo cáo **chưa chọn** nên phần đầu trang PDF trống cho tới khi chọn | Sửa lại giá trị |
| h2 | Mở `http://localhost:8069/odoo/action-base.action_partner_form/<id đối tác của công ty>` (đã đăng nhập; id xem ở form Công ty) → **Ngôn ngữ = Tiếng Việt** | Thiện | chạy | Lưu được | Đặt lại ngôn ngữ cũ |
| h3 | Mở `http://localhost:8069/odoo/action-base.action_country`, mở "Vietnam"/"Việt Nam", ô **Nhãn thuế (Vat Label)** = `Mã số thuế` | Thiện | chạy | Lưu được. Lý do: bố cục báo cáo in `company.country_id.vat_label or 'Tax ID'`; ngôn ngữ đối tác **có thể không đủ** (giả thuyết) | Xóa ô nhãn thuế |
| h4 | Nghiên cứu khoa học → Năm học: tạo một năm học (ví dụ 2026-2027), mở và in "Tổng hợp giờ NCKH năm học" ra PDF, lưu về máy | Thiện | chạy | Có PDF. (Dữ liệu năm học trống nhưng phần đầu trang có logo, tên công ty, địa chỉ, MST) | Xóa năm học thử nếu không dùng nữa |
| h5 | Thiện báo đường dẫn tệp PDF; Claude trích chữ bằng PyMuPDF và xem ảnh trang | Claude | chạy | Phần đầu trang có `Mã số thuế: <MST>` (không còn `Tax ID`), tên nước `Việt Nam` (không còn `Vietnam`), chữ Việt đủ dấu, logo hiển thị | Nếu vẫn `Tax ID`/`Vietnam`: báo để tôi tìm cách (ví dụ đặt `report_header` của công ty); **không** coi là xong bước 15 |
| h6 | (Tùy) In thử "Danh sách nhân sự (PDF)" từ danh sách hồ sơ | Thiện | chạy | PDF mở được, chữ Việt đủ dấu. **Lưu ý:** kiểm bằng tay trên DB thử cho thấy bản in này **không có** phần đầu trang công ty (chưa rõ do cách gọi kiểm thử hay do mẫu in); đừng dùng nó để kiểm nhãn thuế | - |

### Quay lui tổng quát (khi cần trở về DB cũ; mọi bước chỉ **đổi tên**, không xóa)
1. `Stop-Service -Name odoo-server-19.0`; chạy lại c1-c2 (cần 0 kết nối).
2. `& $psql -h localhost -U odoo_education -d postgres -c "ALTER DATABASE odoo_education RENAME TO odoo_education_failed_$ngay;"`
3. `& $psql -h localhost -U odoo_education -d postgres -c "ALTER DATABASE odoo_education_old_$ngay RENAME TO odoo_education;"`
4. `Rename-Item -LiteralPath "$fs\odoo_education" -NewName "odoo_education_failed_$ngay"` (nếu thư mục mới có) rồi `Rename-Item -LiteralPath "$fs\odoo_education_old_$ngay" -NewName odoo_education`
5. `Copy-Item "$conf.truoc_$ngay" $conf -Force` (nếu đã sửa ở e); `Start-Service -Name odoo-server-19.0`; `curl.exe -s -o NUL -w "%{http_code}" http://localhost:8069/web/login` = `200`.
6. Chỉ khi Thiện yêu cầu mới xóa `..._failed_<ngày>`; bản sao lưu ở (b) giữ nguyên.

### Điểm chưa xác minh của chặng này
- Thời gian chạy d2 và hành vi `Read-Host -AsSecureString` trong **Windows PowerShell 5.1 quản trị** (đã thử logic bằng `-SelfTest`, `-DryRun`; **chưa chạy `-Real`** vì sẽ tạo `odoo_education`).
- Định dạng phản hồi của g2 trên dịch vụ thật; quy trình `Rename-Item` filestore khi dịch vụ vừa dừng (c5); diễn tập khôi phục từ bản sao lưu (b8) chưa làm.
- Giả thuyết ở h3 (nhãn thuế lấy từ nước, không theo ngôn ngữ) chưa in thử vì phần đầu trang không trích được trong lần kiểm bằng tay.

## 13. Chặng 3b: dựng lại DB sau khi đổi chức vụ và vai (soạn 12/12/2026; **CHƯA CHẠY lệnh nào, CHƯA chạm `odoo_education`**)

**Vì sao dựng lại mà không `-u`.** Dữ liệu nền chức vụ và loại đơn vị nằm trong khối `noupdate="1"` của `data/edu_hr_data.xml` (có test chặn đổi), nên `-u edu_hr` **không** đổi tên 6 chức vụ đã có và **không** thêm lại gì trên DB đã cài; chỉ DB dựng mới nhận bản mới (23 chức vụ, 12 loại đơn vị, `edu_hr` 19.0.2.14.0). `odoo_education` hiện (dựng ngày 11/12) chỉ có dữ liệu nền, nên dựng lại ít mất mát; mọi thứ nhập tay từ 11/12 phải kiểm ở bước 3b.0 trước khi dừng dịch vụ.

**Quy ước** như mục 12 (Thiện chạy trong PowerShell **quản trị**, thư mục `D:\ERP_EDUCATION`; Claude chỉ chạy lệnh chỉ đọc hoặc trên DB `edu_hr_test*`; dừng và báo nếu kết quả khác cột "Mong đợi"; không `DROP DATABASE`, không `pg_terminate_backend`). **Hậu tố mới phải khác `20261211`** (DB `odoo_education_old_20261211` và thư mục filestore cùng tên **đang giữ bản chặng 3, không được đụng, không đổi tên đè**). Đặt một lần đầu phiên:

```powershell
$ngay = '20261213'   # yyyymmdd ngày thực hiện chặng 3b; PHẢI khác 20261211
$psql = 'C:\Program Files\Odoo 19.0.20261102\PostgreSQL\bin\psql.exe'
$fs   = 'C:\Users\LENOVO\AppData\Local\OpenERP S.A.\Odoo\filestore'
$conf = 'C:\Program Files\Odoo 19.0.20261102\server\odoo.conf'
```

### 3b.0 Chuẩn bị (dịch vụ **đang chạy**)
| # | Lệnh | Ai | Dịch vụ | Mong đợi | Quay lui |
|---|---|---|---|---|---|
| 0.1 | `git status --short; git log --oneline -6` | Thiện hoặc Claude | chạy | Chỉ còn `.claude/` chưa theo dõi; có 3 commit căn chỉnh Phụ lục I (mã+test, script kiểm, tài liệu) | Không đổi gì |
| 0.2 | `.\scripts\build_odoo_education.ps1 -SelfTest` | Thiện hoặc Claude | chạy | Kết thúc `Tổng: 0 lỗi. (Không chạm DB nào.)` | Không đổi gì |
| 0.3 | `$env:PGOPTIONS='-c default_transaction_read_only=on'; & $psql --no-password -h localhost -U odoo_education -d odoo_education -At -c "SELECT (SELECT count(*) FROM hr_employee), (SELECT count(*) FROM hr_department), (SELECT count(*) FROM edu_hr_scope_grant), (SELECT count(*) FROM edu_hr_audit_log), (SELECT count(*) FROM ir_attachment WHERE res_model LIKE 'edu.hr.%')"` | Thiện hoặc Claude | chạy | Số nhỏ, đúng với dữ liệu Thiện nhớ đã nhập từ 11/12 (sạch: `1\|1\|0\|0\|0`). **Nếu có dữ liệu thật đã nhập: dừng, báo**; dữ liệu đó sẽ nằm lại ở DB cũ và phải nhập lại (hoặc chọn hướng khác) | Không đổi gì |
| 0.4 | `.\scripts\backup_odoo_education.ps1 -DryRun` | Thiện | chạy | Không có dòng `FAIL`; không tạo thư mục | Không đổi gì |
| 0.5 | Thiện chuẩn bị mật khẩu quản trị mới cho DB dựng lại (có thể dùng lại giá trị chặng 3; **không** ghi vào tệp nào) và mật khẩu PostgreSQL của `odoo_education` (cho c1) | Thiện | - | Có đủ trước khi dừng dịch vụ | - |

### 3b.a Dừng dịch vụ
| # | Lệnh | Ai | Dịch vụ | Mong đợi | Quay lui |
|---|---|---|---|---|---|
| a1 | `Stop-Service -Name odoo-server-19.0` | Thiện | chạy → **dừng** | Trả về sau vài giây | `Start-Service -Name odoo-server-19.0` |
| a2 | `(Get-Service odoo-server-19.0).Status` | Thiện | dừng | `Stopped` (nếu `StopPending` quá 60 giây: dừng và báo) | Như a1 |
| a3 | `$env:PGOPTIONS='-c default_transaction_read_only=on'; & $psql --no-password -h localhost -U odoo_education -d odoo_education -At -c "SELECT count(*) FROM pg_stat_activity WHERE datname='odoo_education' AND pid <> pg_backend_pid()"` | Thiện hoặc Claude | dừng | `0` | Không đổi gì |

### 3b.b Sao lưu (cổng CLAUDE.md §2.3.1; thư mục sao lưu **mới**)
| # | Lệnh | Ai | Dịch vụ | Mong đợi | Quay lui |
|---|---|---|---|---|---|
| b1 | `.\scripts\backup_odoo_education.ps1 -RequireStopped -VerifyAttachments` | Thiện | dừng | Thư mục **mới** `D:\ERP_EDUCATION_BACKUPS\odoo_education\<yyyy-MM-dd_HHmmss>\` (khác `2026-12-11_222148`); cuối in `pg_restore --list thành công; filestore khớp số tệp và checksum` | Chạy lại hoặc `Start-Service` |
| b2 | Đặt `$bk` = thư mục vừa tạo; `Get-Content "$bk\backup-info.json"` | Thiện | dừng | Có tên DB, kích thước dump, số tệp filestore | - |
| b3 | `& 'C:\Program Files\Odoo 19.0.20261102\PostgreSQL\bin\pg_restore.exe' --list "$bk\odoo_education.dump" \| Select-String 'TABLE DATA public (res_users\|hr_employee\|ir_attachment\|edu_hr_position)'` | Thiện hoặc Claude | dừng | Đủ 4 dòng | Chạy lại b1; không sang c |
| b4 | `(Get-ChildItem "$bk\filestore\odoo_education" -Recurse -File \| Measure-Object).Count` và `(Get-ChildItem "$fs\odoo_education" -Recurse -File \| Measure-Object).Count` | Thiện | dừng | Hai số bằng nhau (lần dựng 11/12: 472 tệp, có thể đã đổi) | Chạy lại b1 |
| b5 | `Get-Content "$bk\SHA256SUMS.txt" \| Select-Object -First 3` rồi so với `(Get-FileHash "$bk\odoo_education.dump" -Algorithm SHA256).Hash` | Thiện | dừng | Hash dump khớp | Chạy lại b1 |

**Cổng:** chỉ sang (c) khi b2-b5 đạt và Thiện nói "đã kiểm sao lưu".

### 3b.c Đổi tên DB và filestore hiện tại sang hậu tố MỚI (không đụng `odoo_education_old_20261211`)
| # | Lệnh | Ai | Dịch vụ | Mong đợi | Quay lui |
|---|---|---|---|---|---|
| c1 | `$sec = Read-Host 'Mật khẩu PostgreSQL (không lưu)' -AsSecureString; $env:PGPASSWORD = [System.Net.NetworkCredential]::new('', $sec).Password` | Thiện | dừng | Không in gì | `Remove-Item Env:\PGPASSWORD` |
| c2 | `& $psql -h localhost -U odoo_education -d postgres -At -c "SELECT datname FROM pg_database WHERE datname LIKE 'odoo_education%' ORDER BY 1"` | Thiện | dừng | Đúng hai dòng: `odoo_education` và `odoo_education_old_20261211`. **Nếu đã có `odoo_education_old_$ngay`: dừng, chọn hậu tố khác** | Không đổi gì |
| c3 | `& $psql -h localhost -U odoo_education -d postgres -At -c "SELECT count(*) FROM pg_stat_activity WHERE datname='odoo_education'"` | Thiện | dừng | `0` (nếu > 0 đóng công cụ đang giữ phiên rồi chạy lại) | Không đổi gì |
| c4 | `& $psql -h localhost -U odoo_education -d postgres -v ON_ERROR_STOP=1 -c "ALTER DATABASE odoo_education RENAME TO odoo_education_old_$ngay;"` | Thiện | dừng | In `ALTER DATABASE` | `& $psql -h localhost -U odoo_education -d postgres -c "ALTER DATABASE odoo_education_old_$ngay RENAME TO odoo_education;"` |
| c5 | `Test-Path "$fs\odoo_education_old_$ngay"` | Thiện | dừng | `False` (thư mục đích chưa có; nếu `True` thì khôi phục tên DB bằng lệnh quay lui c4 rồi dừng) | - |
| c6 | `Rename-Item -LiteralPath "$fs\odoo_education" -NewName "odoo_education_old_$ngay"` | Thiện | dừng | Không lỗi | `Rename-Item -LiteralPath "$fs\odoo_education_old_$ngay" -NewName odoo_education` |
| c7 | `& $psql -h localhost -U odoo_education -d postgres -At -c "SELECT datname FROM pg_database WHERE datname LIKE 'odoo_education%' ORDER BY 1"` rồi `Test-Path "$fs\odoo_education"` và `(Get-ChildItem "$fs\odoo_education_old_$ngay" -Recurse -File \| Measure-Object).Count` | Thiện | dừng | Hai dòng `odoo_education_old_20261211`, `odoo_education_old_<ngày>` (**không còn** `odoo_education`); `False`; số tệp bằng số ở b4 | Như c4, c6 |
| c8 | `Remove-Item Env:\PGPASSWORD` | Thiện | dừng | Biến mất | - |

### 3b.d Dựng lại
| # | Lệnh | Ai | Dịch vụ | Mong đợi | Quay lui |
|---|---|---|---|---|---|
| d1 | `.\scripts\build_odoo_education.ps1 -Real -DryRun` | Thiện | dừng | `Chốt chặn đạt cho 'odoo_education' (Real=True; DB chưa có, filestore chưa có; dịch vụ đã dừng).`, mã thoát 0 | Không đổi gì |
| d2 | `.\scripts\build_odoo_education.ps1 -Real` | Thiện (gõ tay) | dừng | Gõ `DUNG odoo_education SACH`, mật khẩu quản trị hai lần; 5 bước `ERROR/CRITICAL=0`, module nạp 60/96/97/98/99; gỡ `partner_autocomplete`; đặt mật khẩu quản trị | Script không bao giờ xóa DB; nếu lỗi: giữ nguyên, báo, rồi **Quay lui tổng quát** |

### 3b.e `odoo.conf` (đã đặt ở chặng 3; chỉ kiểm, không sửa)
| # | Lệnh | Ai | Dịch vụ | Mong đợi | Quay lui |
|---|---|---|---|---|---|
| e1 | `Select-String -Path $conf -Pattern '^(http_interface\|list_db\|dbfilter\|data_dir)\s*='` (chỉ bốn khóa) | Thiện | dừng | `http_interface = 127.0.0.1`, `list_db = False`, `dbfilter = ^odoo_education$`, `data_dir` như cũ | Khôi phục từ `$conf.truoc_20261211` nếu sai |

### 3b.f Khởi động và kiểm tra
| # | Lệnh / thao tác | Ai | Dịch vụ | Mong đợi | Quay lui |
|---|---|---|---|---|---|
| f1 | `Start-Service -Name odoo-server-19.0` | Thiện | dừng → **chạy** | Không lỗi; đợi 30-60 giây | `Stop-Service` rồi Quay lui tổng quát |
| f2 | `(Get-Service odoo-server-19.0).Status; Get-NetTCPConnection -LocalPort 8069 -State Listen \| Select-Object LocalAddress` | Thiện hoặc Claude | chạy | `Running`; `127.0.0.1` | Như f1 |
| f3 | `curl.exe -s -o NUL -w "%{http_code}" http://localhost:8069/web/login` | Thiện hoặc Claude | chạy | `200` | Như f1 |
| f4 | `$env:PGOPTIONS='-c default_transaction_read_only=on'; & $psql --no-password -h localhost -U odoo_education -d odoo_education -f scripts\check_after_build.sql` | Claude hoặc Thiện | chạy | `[G1]`..`[G12]` đúng dòng "MONG ĐỢI" của bản mới: 1 tài khoản hoạt động; **23 chức vụ** có xml_id và `[G2b]` 0 dòng; **12 loại đơn vị** gồm Phân hiệu, Tạp chí; 3 cron bật; `partner_autocomplete` uninstalled; `edu_hr 19.0.2.14.0`; 98 module installed | Quay lui tổng quát |
| f5 | Đăng nhập `admin` bằng mật khẩu mới; mở Danh mục → Chức vụ và Loại đơn vị | Thiện | chạy | Thấy 23 chức vụ (tên mới "Phó Trưởng khoa"…) và 12 loại đơn vị | Quay lui tổng quát |
| f6 | **Làm lại việc thủ công của chặng 3 (DB mới không giữ):** lưu trữ hai menu cầu nối OpenEduCat "Ánh xạ đơn vị OpenEduCat", "Đề xuất ánh xạ theo mã" (Cài đặt kỹ thuật → Mục menu), theo quyết định 11/12/2026 | Thiện | chạy | `ir_ui_menu.active = f` cho cả hai (kiểm bằng `SELECT` chỉ đọc) | Bật lại menu |
| f7 | Kiểm `edu_hr.google_required` như g6 chặng 3; (h) công ty thật vẫn hoãn như chặng 3 | Thiện | chạy | `0` hoặc chưa có | - |

### Quay lui tổng quát chặng 3b (về DB chặng 3, mọi bước chỉ đổi tên)
1. `Stop-Service -Name odoo-server-19.0`; chạy lại c1 và c3 (cần 0 kết nối).
2. `& $psql -h localhost -U odoo_education -d postgres -c "ALTER DATABASE odoo_education RENAME TO odoo_education_failed_$ngay;"` (nếu DB mới đã dựng).
3. `& $psql -h localhost -U odoo_education -d postgres -c "ALTER DATABASE odoo_education_old_$ngay RENAME TO odoo_education;"`
4. `Rename-Item -LiteralPath "$fs\odoo_education" -NewName "odoo_education_failed_$ngay"` (nếu thư mục mới có) rồi `Rename-Item -LiteralPath "$fs\odoo_education_old_$ngay" -NewName odoo_education`.
5. `Start-Service -Name odoo-server-19.0`; `curl.exe -s -o NUL -w "%{http_code}" http://localhost:8069/web/login` = `200`.
6. `odoo_education_old_20261211` và bản sao lưu ở 3b.b **không đổi, không xóa**; chỉ xóa `..._failed_<ngày>` khi Thiện yêu cầu.

**Điểm chưa xác minh:** `-Real` và các lệnh đổi tên chưa chạy lại với hậu tố mới; số tệp filestore sau 11/12 có thể đã đổi; việc nâng cấp riêng `edu_hr_openeducat` sau này có làm hai menu hiện lại không (xem STATUS.md).
