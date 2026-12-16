# Kiểm thử và nghiệm thu

## Môi trường thử nghiệm (tách hoàn toàn khỏi hệ thống đang dùng)
| DB | Dùng để |
|---|---|
| `edu_hr_test` | **Nghiệm thu thủ công** và chạy test; đang sạch (0 đơn vị, 0 hồ sơ) |
| `edu_hr_test_oe` | Tương thích OpenEduCat (có cài `openeducat_core`) |
| `odoo_education` | DB đang dùng — **không đụng tới**, server thật cổng 8069 vẫn chạy bình thường |

Server thử: cổng **8070**, chỉ nghe `127.0.0.1`, `--max-cron-threads=0` (không tác vụ nền, không gửi email), `--no-database-list`.

## Chạy test tự động
PowerShell, thư mục `D:\ERP_EDUCATION`:
```powershell
.\scripts\run_edu_hr_tests.ps1                              # DB edu_hr_test
.\scripts\run_edu_hr_tests.ps1 -Database edu_hr_test_oe     # DB có OpenEduCat (chạy thêm 3 test tương thích)
```
Kết quả in 2 dòng `post-tests` và `tests.result` (log đầy đủ ở đường dẫn script in ra, trong `%TEMP%\edu_hr_test`).

**Kết quả gần nhất:** **101 test, 0 thất bại, 0 lỗi** (Đợt 1: 58, Đợt 2: 16, Đợt 3: 27).
Chạy bằng `run_edu_hr_tests.ps1` nay **tự tạo DB sạch tạm** `<DB>_ci_<timestamp>` rồi xóa sau khi chạy
(vì một số test đếm số dòng nhập Excel, không chạy được trên DB đã có dữ liệu demo). Dùng `-InPlace`
nếu muốn chạy ngay trên DB có sẵn. Không còn cảnh báo (WARNING) khi cài/nâng cấp.

## Các nhóm test (`dev_addons\edu_hr\tests`)
| File | Kiểm tra |
|---|---|
| `test_units.py` | Mã đơn vị chuẩn hóa/duy nhất; khoa suy ra từ cây (đổi cha, đổi loại); danh mục duy nhất |
| `test_employee.py` | Hồ sơ ngoài edu_hr không bị ràng buộc; loại nhân sự; mã/email duy nhất; trạng thái (nghỉ việc/hưu bắt buộc ngày+lý do, ngày tương lai, lưu trữ, khôi phục); nhật ký trước/sau/người sửa; sinh mã |
| `test_import_units.py` | Nhập 37 đơn vị mẫu, cây cha–con, `truong`/`TRUONG`; nhập lại không trùng; cập nhật có giá trị cũ→mới; ô trống giữ; lỗi (cha lạ, trùng mã, vòng lặp, thiếu loại/mã); danh mục mới; chỉ Phụ trách nhân sự dùng được |
| `test_import_staff.py` | **Nghiệm thu 10 hồ sơ** (lần 1, lần 2, nhập lại không trùng, không tạo tài khoản, không email); 50 hồ sơ mẫu; xung đột; lỗi; ô mã dạng số; `[XOA]`; trạng thái; mã tự sinh; ngân hàng; tiêu đề không dấu |
| `test_security.py` | Phụ trách không phải admin; người dùng thường không đọc/lọc/xuất/ghi trường riêng (kiểm riêng *tìm kiếm danh sách* và *đọc trực tiếp*); không đọc `hr.version`, nhật ký, danh mục, wizard; mô hình công khai không lộ trường mới; nhật ký không sửa/xóa được; không gán `base.group_system`, không tạo user; menu; wizard bị chặn qua RPC |
| `test_views.py` | Mọi action dựng được view cho Phụ trách nhân sự; người dùng thường bị chuyển hướng; file mẫu tải/nhập được |
| `test_openeducat_compat.py` | `op.faculty.create_employee()` vẫn chạy; không tự gộp hồ sơ OpenEduCat khi trùng email; nhóm OpenEduCat Manager không bị kéo theo |
| `test_personal_view.py` | Trang cá nhân: hồ sơ theo phiên, bỏ qua giá trị client, cô lập giữa các nhân sự, **không còn hành động đổi mật khẩu riêng**, OWL: vai trò mặc định, chuyển vai trò (đổi nội dung, **không** đổi hồ sơ/quyền), từ chối vai trò không có, client action đăng ký đúng |
| `test_grant_user.py` | Cấp/liên kết tài khoản: nhóm quyền theo loại, bỏ qua Tạm nghỉ/Đã nghỉ việc, trùng login, thiếu email, người thường bị chặn |
| `test_processes.py` | 8 nhóm quá trình: tạo đủ, ràng buộc năm, cô lập giữa nhân sự, người thường không đọc/tạo được nhưng vẫn xem được trên trang cá nhân |
| `test_transfer.py` | Điều chuyển: ngày hiệu lực (chưa tới ngày thì **không** đổi công tác hiện tại), áp dụng tạo `hr.version`, cron idempotent, quá hạn vẫn áp dụng, không hủy quyết định đã áp dụng, điều chỉnh tạo quyết định mới |
| `test_concurrent.py` | Kiêm nhiệm: trạng thái, không trùng đơn vị chính, không chồng lấn; timeline hợp nhất 3 nguồn **không nhân đôi** dữ liệu |

Kiểm thử đầu-cuối qua HTTP/JSON-RPC (như trình duyệt) đã chạy một lần trên DB riêng rồi xóa: **16/16 đạt** (`scripts\smoke_http.py`). Muốn chạy lại cần dựng một DB `edu_hr_test_smoke` và server cổng 8071.

## Nghiệm thu thủ công
1. (Tùy chọn) Dựng lại DB sạch: dừng server thử rồi `.\scripts\reset_edu_hr_test_db.ps1`.
2. Mở hệ thống: `.\scripts\start_edu_hr_test_server.ps1` (giữ cửa sổ mở, Ctrl+C để dừng).
3. Trình duyệt: **http://localhost:8070**. Tài khoản thử:

| Tài khoản | Mật khẩu | Vai trò |
|---|---|---|
| `phutrach@test.local` | `Test@2026` | Phụ trách nhân sự (không phải quản trị) |
| `giangvien@test.local` | `Test@2026` | Giảng viên (tài khoản thường) |
| `chuyenvien@test.local` | `Test@2026` | Chuyên viên (tài khoản thường) |
| `admin` | `admin` | Quản trị DB thử |

4. Đăng nhập **phutrach@test.local** → menu **Nhân sự trường**.
5. **Nhập đơn vị**: *Nhập dữ liệu → 1. Nhập đơn vị* → chọn `du_lieu_don_vi_mau.xlsx` (thư mục `dev_addons\edu_hr\static\xls`) → **Xem trước**: 37 dòng *Tạo mới* → **Xác nhận lưu**. Vào *Danh mục đơn vị*: thấy cây Trường → Khoa/Viện/Phòng/Trung tâm, bộ môn dưới Khoa Kinh tế, cột Khoa/Viện tự suy ra.
6. **Nhập lại đơn vị** cùng file → 37 dòng *Không thay đổi*.
7. **Nhập 10 hồ sơ lần 1**: *2. Nhập nhân sự* → `nghiem_thu_10_lan1.xlsx` → Xem trước: **9 Tạo mới, 1 Lỗi** (dòng 0809 báo thiếu Ngày hiệu lực và Lý do) → Xác nhận lưu → 9 hồ sơ.
8. **Nhập lần 2**: `nghiem_thu_10_lan2.xlsx` → Xem trước: **8 Không thay đổi, 1 Cập nhật (0808), 1 Tạo mới (0809)** → Xác nhận. Nhập lại lần nữa → **10 Không thay đổi**.
9. Kiểm tra: *Hồ sơ nhân sự* → 10 người, không trùng. Lọc **Cả hai**: 0760, 0780, 0785. 0790/0797/0799 là Chuyên viên. 0808 *Tạm nghỉ*. 0809 *Đã nghỉ việc* (tick "Đã lưu trữ" để thấy). Mở hồ sơ 0760 → tab **Hồ sơ nhân sự trường** (đơn vị bộ môn, khoa suy ra, loại nhân sự…).
10. *Nhật ký → Nhật ký thay đổi hồ sơ* và *Lịch sử trạng thái*: có người sửa, thời điểm, trước/sau.
11. Không có tài khoản mới nào được tạo (Cài đặt → Người dùng: chỉ các tài khoản thử).
12. Đăng xuất, đăng nhập **giangvien@test.local**: **không có** menu Nhân sự trường; mở trực tiếp địa chỉ `http://localhost:8070/odoo/action-edu_hr.action_employee_profiles` phải bị từ chối/không hiển thị dữ liệu riêng.

Khi có file `.xlsx` thật của bạn, dùng chúng ở bước 5–8 thay file mẫu và ghi lại kết quả.

## Nghiệm thu thủ công – Trang cá nhân (Đợt 2 + Đợt 3)

### Tài khoản thử (đã có sẵn trên DB `edu_hr_test`)
| Tài khoản | Mật khẩu | Mã nhân sự | Loại |
|---|---|---|---|
| `0760@test.local` | `Test@2026` | 0760 | **Cả hai** (có nút chuyển vai trò) |
| `0761@test.local` | `Test@2026` | 0761 | Giảng viên |
| `0790@test.local` | `Test@2026` | 0790 | Chuyên viên |
| `phutrach@test.local` | `Test@2026` | — | Phụ trách nhân sự (không có trang cá nhân) |

> Tài khoản được tạo bằng `scripts\seed_dot2_demo.py` (email đổi sang `@test.local` để không bao giờ
> gửi ra ngoài). Mật khẩu thử `Test@2026`.

### Các bước kiểm tra
1. Mở **http://localhost:8070**, đăng nhập `0760@test.local`.
2. Menu trái → **Thông tin cá nhân**. Kiểm tra:
   - Header xanh navy→xanh dương, tên + mã nhân sự + loại + đơn vị.
   - Cột trái: ô **Vai trò** và 3 tab **Hồ sơ / Quá trình / Bảng lương**.
   - **Không có nút "Đổi mật khẩu"** trên trang (đã bỏ; dùng *Tùy chọn cá nhân → Bảo mật* của Odoo).
   - Tab **Hồ sơ**: các nhóm "Thông tin công tác", "Chuyên môn giảng dạy" (vì đang ở vai trò Giảng viên),
     "Thông tin định danh", "Liên hệ", "Sức khỏe".
3. **Chuyển vai trò**: bấm nút **Chuyên viên** ở góc phải → nhóm "Chuyên môn giảng dạy" đổi thành
   "Nghiệp vụ chuyên viên"; tab Bảng lương đổi dòng "Tiền giảng vượt giờ" → "Phụ cấp trách nhiệm";
   **mã nhân sự, họ tên, đơn vị, quyền tài khoản không đổi**.
4. Tab **Quá trình**: xem bảng **Quá trình công tác** (3 loại dòng: *Trước khi vào trường*,
   *Công tác chính* lấy từ hồ sơ công tác, *Kiêm nhiệm*) và 7 nhóm quá trình có dữ liệu mẫu.
5. Tab **Bảng lương**: bảng **MINH HỌA**, không có số liệu thật.
6. Đăng xuất, đăng nhập `0761@test.local` (chỉ Giảng viên) → **không có** nút chuyển vai trò.
7. Đăng xuất, đăng nhập `0790@test.local` (chỉ Chuyên viên) → mở trang ở vai trò Chuyên viên,
   không có nút chuyển.
8. Đổi mật khẩu: menu người dùng góc trên phải → **Tùy chọn cá nhân** → khu vực **Bảo mật**
   → **Đổi mật khẩu** (yêu cầu mật khẩu cũ). Đây là chức năng có sẵn của Odoo.

### Quản lý (Phụ trách nhân sự)
9. Đăng nhập `phutrach@test.local` → menu **Nhân sự trường**:
   - **Quá trình công tác → Điều chuyển**: tạo quyết định với ngày hiệu lực **tương lai** → *Xác nhận* →
     công tác hiện tại **không đổi**; ngày hiệu lực **hôm nay** → *Áp dụng* → đơn vị đổi theo.
   - **Quá trình công tác → Kiêm nhiệm**: thêm kiêm nhiệm ở đơn vị khác; thử trùng đơn vị chính → bị báo lỗi.
   - **Quá trình công tác → Diễn biến lương / Khen thưởng / Kỷ luật / Công tác trước khi vào trường**.
10. Nhân sự thường mở các màn hình này bằng URL trực tiếp → bị từ chối (không có ACL).

## Tiêu chí nghiệm thu và kết quả (Đợt 1–3)
| Tiêu chí | Kết quả |
|---|---|
| Nhập thử 5–10 hồ sơ trên DB thử nghiệm | Đạt (10 hồ sơ mẫu; kèm ca lỗi 0809 thiếu ngày/lý do) |
| Nhập lại không trùng, không tạo/đặt lại tài khoản, không email | Đạt |
| Đơn vị, loại nhân sự, trạng thái đúng | Đạt |
| Quyền được kiểm chứng (tìm kiếm ≠ đọc trực tiếp; RPC; xuất; không gán quyền admin) | Đạt |
| Tương thích OpenEduCat | Đạt (test trên `edu_hr_test_oe`) |
| Cấp/liên kết tài khoản theo loại nhân sự, chỉ whitelist | Đạt |
| Trang cá nhân OWL + nút chuyển vai trò (không đổi hồ sơ/quyền) | Đạt (test tự động + HTTP) |
| 8 quá trình (đợt 3; từ 16/12/2026 có thêm Xếp bậc, quá trình thứ 9, xem `STATUS.md`), kiêm nhiệm, điều chuyển + engine ngày hiệu lực (cron idempotent) | Đạt (test tự động + HTTP) |
| Đổi mật khẩu dùng tính năng sẵn của Odoo (không có nút riêng) | Đạt (kiểm tra không còn mã xử lý riêng) |
| Duyệt giao diện bằng mắt trên trình duyệt | **Chưa** (cần bạn thực hiện theo mục ở trên) |
