# Hướng dẫn nâng cấp `odoo_education` lên `edu_hr 19.0.2.20.0` (soạn 16/12/2026, cho Thiện tự chạy)

> **Tài liệu này đã được dùng để nâng cấp `odoo_education` lên `edu_hr 19.0.2.20.0` ngày 16/12/2026 (kết quả ghi ở `STATUS.md`).** Các lệnh đã được thử trên DB tạm `edu_hr_test_*` (xem mục 10: cái gì đã thử, cái gì chưa thể thử). Mọi lệnh chạy bằng **PowerShell** ở thư mục `D:\ERP_EDUCATION`, người chạy là Thiện. Theo CLAUDE.md mục 2.3: được nâng cấp chỉ khi (1) đã sao lưu **cả DB lẫn filestore** vào thư mục mới và kiểm đạt, (2) test đã chạy xanh trên DB tạm, (3) Thiện đồng ý cho **đúng lần này** (đồng ý lần này không áp cho lần sau).
> Tài liệu này và `scripts\check_after_upgrade.sql` (kiểm chỉ đọc) đã commit local.
> **Lần nâng cấp tiếp theo (đợt 2.21, `19.0.2.21.0`) xem `25_huong_dan_nang_cap_2_21.md`** (cùng cách làm, thêm bước đổi mã, dọn dữ liệu minh họa và nhập tệp 29 người; bản sao lưu phải là bản mới). Tài liệu này giữ nguyên làm tham chiếu cho lần 2.20.
> Không nhập, không dán mật khẩu PostgreSQL vào tài liệu, log hay tin nhắn. Mật khẩu chỉ gõ trong phiên PowerShell của bạn.

## ⚠ Cảnh báo: KHÔNG khởi động lại dịch vụ hay máy cho đến khi nâng cấp xong

Mã trong kho (`D:\ERP_EDUCATION\dev_addons`) hiện là `edu_hr 19.0.2.20.0`, còn `odoo_education` đang ở `19.0.2.14.0`. **Mã 2.20.0 không tương thích bảng của DB 2.14.0** (thiếu bảng và cột mới: `edu_hr_vtvl`, `hr_version.vtvl_id`…). Dịch vụ `odoo-server-19.0` nạp mã từ chính thư mục đó mỗi lần khởi động. Vì vậy từ nay đến khi bước nâng cấp thật (mục 5) xong:

- **Không** chạy `Restart-Service`/`Start-Service odoo-server-19.0` (trừ đúng các lệnh `Start-Service` trong mục 6 sau khi nâng cấp đạt, hoặc trong mục 8 sau khi quay lại và đã đưa mã về bản cũ).
- **Không** khởi động lại máy, kể cả cập nhật Windows tự khởi động lại. Dịch vụ đặt chế độ **Auto** (đã kiểm), nên máy khởi động lại là dịch vụ tự lên với mã mới + DB cũ và sẽ báo lỗi. Muốn chắc chắn, mở PowerShell **[ADMIN]** và chuyển dịch vụ sang tay: `Set-Service odoo-server-19.0 -StartupType Manual`; **sau khi nâng cấp xong và dịch vụ chạy tốt** đặt lại: `Set-Service odoo-server-19.0 -StartupType Automatic`. (Đây là thay đổi cấu hình hệ thống do bạn tự quyết; Claude không chạy.)
- Dịch vụ **đang chạy** từ trước vẫn giữ mã cũ trong bộ nhớ nên còn dùng được, nhưng giao diện (JS/XML nạp từ ổ đĩa) có thể lẫn mã mới: **chưa xác minh**. Đừng cho người dùng thật dùng lâu trước khi nâng cấp.
- Giữ nguyên nhánh `vtvl-ma-tran-quyen` và **đừng** `git switch`/`git checkout` sang commit khác trước khi nâng cấp xong (đổi mã giữa diễn tập và bước thật làm mất giá trị diễn tập). Đặt một nhãn (tag) đánh dấu mã sẽ dùng, làm một lần:
```powershell
cd D:\ERP_EDUCATION
git status --short                      # các dòng '??' (tệp chưa theo dõi) là bình thường; KHÔNG được có dòng ' M' hay 'M ' (tệp đã sửa chưa commit)
git tag ma-2.20.0-truoc-nang-cap        # nhãn trỏ vào commit hiện tại: dù sau này đổi nhánh vẫn tìm lại được
git log --oneline -1                    # GHI LẠI mã băm này
```

**Mã cũ khi cần quay lại (rollback): commit `008846d9`** (commit cuối cùng còn `edu_hr 19.0.2.14.0`, ngay trước `116fdef8` đổi sang 2.15.0). Không dùng `f1cbdbb6`: đó là commit đổi sang 2.14.0 nhưng **thiếu** thay đổi nhãn vai (`d7a00871`, 13/12) mà DB 2.14.0 đã được dựng cùng; dùng `008846d9` thì mã chạy giống hệt mã khi dựng DB.

Cách đưa mã về bản cũ **an toàn nhất, không mất công việc đã commit** (chỉ dùng trong mục 8, sau khi DB đã quay về 2.14.0). Việc này chỉ **đổi thư mục làm việc**, không xóa commit nào; nhánh `vtvl-ma-tran-quyen` và nhãn `ma-2.20.0-truoc-nang-cap` vẫn giữ nguyên các commit mới:
```powershell
cd D:\ERP_EDUCATION
git status --short                      # phải không có dòng ' M' / 'M ' (nếu có: DỪNG, hỏi Claude; đừng dùng --force)
git switch --detach 008846d9            # đưa thư mục làm việc về mã 2.14.0 (trạng thái "detached HEAD": chỉ để chạy dịch vụ, ĐỪNG commit ở đây)
Select-String -Path dev_addons\edu_hr\__manifest__.py -Pattern '"version"'     # phải in 19.0.2.14.0
```
Muốn **quay lại mã mới** (sau khi sửa lỗi, trước khi nâng cấp lại): dừng dịch vụ, rồi `git switch vtvl-ma-tran-quyen` (hoặc `git switch --detach ma-2.20.0-truoc-nang-cap`), kiểm manifest in `19.0.2.20.0`. Phương án khác (không đổi thư mục làm việc): `git worktree add D:\ERP_EDUCATION_ma_cu 008846d9` tạo một bản mã cũ **riêng** ở thư mục khác, nhưng dịch vụ chỉ đọc `D:\ERP_EDUCATION\dev_addons`, nên muốn dùng nó phải sửa `addons_path` trong `odoo.conf`; vì vậy **không** khuyến nghị.

## 0. Cái gì thay đổi khi nâng cấp (đối chiếu mã trong kho)

| Mục | Nội dung (từ `19.0.2.14.0` đang cài lên `19.0.2.20.0`) |
|---|---|
| Bảng mới | `edu_hr_grade`, `edu_hr_vtvl` (+ bảng liên kết bậc), `edu_hr_role_assignment`, `edu_hr_grade_quota`, `edu_hr_vtvl_headcount`, `edu_hr_grade_decision`, `edu_hr_quota_import_history`; bảng tạm của wizard/báo cáo; cột mới `vtvl_id`, `grade_id` trên `hr_version`, `vtvl_id` trên `edu_hr_position`, cột chức danh QL trên loại đơn vị và đơn vị |
| Dữ liệu nền (tạo mới, `noupdate`) | 5 bậc, 56 VTVL, 328 tỷ lệ bậc (Phụ lục II v9 dự thảo), 125 dòng biên chế **MINH HỌA**, 2 tham số hệ thống (`edu_hr.quota_rounding`, `edu_hr.quota_block`); 22 chức vụ QL được nối mã VTVL |
| Migration có sẵn | Chỉ `migrations/19.0.2.15.0/post-migrate.py` nằm giữa hai phiên bản (điền chức danh Trưởng/Phó cho loại đơn vị và ngoại lệ Văn phòng Đảng ủy, **chỉ điền ô còn trống**). Không có migration nào xóa hay đổi dữ liệu nghiệp vụ |
| Menu / màn hình mới | Nhân sự trường → Ma trận phân quyền (nút "Bảng quyền theo vai" ở trong màn này), Vai trò nhân sự, Kiểm tra tỷ lệ bậc; Danh mục → Vị trí việc làm (VTVL), Bậc nghề nghiệp, Tỷ lệ bậc (Phụ lục II), Biên chế theo VTVL (minh họa), Nhập tỷ lệ bậc và biên chế (Excel), Lịch sử nhập tỷ lệ và biên chế; Quá trình công tác → Xếp bậc; tab "VTVL và bậc" của dashboard |
| Module phụ thuộc | `-u edu_hr` cập nhật luôn `edu_hr_openeducat`, `edu_hr_research`, `edu_hr_kpi` (phụ thuộc `edu_hr`); ba module này **không đổi mã** kể từ bản `19.0.2.14.0` (`edu_hr_kpi`, `edu_hr_openeducat` không có commit; `edu_hr_research` chỉ thêm tệp test N2, kiểm `git log` 16/12/2026). Đã diễn tập đủ bốn module cùng lúc trên DB tạm (mục 10) |
| **Cảnh báo thứ tự** | Dịch vụ nạp mã từ `D:\ERP_EDUCATION\dev_addons` mỗi lần khởi động. **Khởi động lại dịch vụ KHI CHƯA `-u` thì mã mới chạy trên bảng cũ và báo lỗi.** Vì vậy luôn: dừng dịch vụ → sao lưu → `-u` → khởi động |

Thời gian dự kiến: 60–90 phút cho cả diễn tập và nâng cấp thật. Số đo duy nhất có: `-u edu_hr` trên DB tạm gần như rỗng mất **13–17 giây** (không đại diện cho `odoo_education`; số thật chưa đo, lần diễn tập sẽ cho số thật). Dịch vụ dừng khoảng 20–30 phút ở bước thật.

## 1. Điều kiện trước ngày nâng cấp (không cần dừng dịch vụ)

```powershell
cd D:\ERP_EDUCATION
git status --short            # chỉ còn các tệp ngoài mã: .claude/, hocsql.txt, "Yeu_cau_v2_VTVL_va_ma_tran_phan_quyen (1).md"
git log --oneline -1          # GHI LẠI mã băm (commit mà dịch vụ sẽ nạp); không đổi mã giữa diễn tập và bước thật
.\scripts\run_edu_hr_tests.ps1 -Bridge -Modules edu_hr_research,edu_hr_kpi    # hồi quy đầy đủ trên DB tạm tự xóa: phải 0 failed, 0 error
```
Xác định **filestore của dịch vụ nằm ở đâu** (chỉ đọc; lệnh chỉ lấy đúng dòng `data_dir` của `odoo.conf`, **không in mật khẩu hay dòng nào khác**):
```powershell
$conf = 'C:\Program Files\Odoo 19.0.20261102\server\odoo.conf'
$line = Select-String -Path $conf -Pattern '^\s*data_dir\s*=' | Select-Object -First 1      # chỉ khớp đúng dòng data_dir
if ($line) { $dataDir = ($line.Line -split '=', 2)[1].Trim() } else { $dataDir = $null }
if (-not $dataDir) { Write-Warning 'odoo.conf không đặt data_dir: DỪNG và hỏi Claude (dịch vụ chạy bằng LocalSystem nên filestore có thể nằm ở hồ sơ của LocalSystem, không phải của bạn).' }
$filestoreRoot = Join-Path $dataDir 'filestore'
$filestoreRoot                                                  # thư mục chứa các filestore (mỗi DB một thư mục con)
Test-Path (Join-Path $filestoreRoot 'odoo_education')           # phải in True
$filestoreRoot -eq "$env:LOCALAPPDATA\OpenERP S.A.\Odoo\filestore"   # True = trùng với tài khoản Windows của bạn; False = KHÁC: các lệnh dưới vẫn đúng vì dùng $filestoreRoot
```
Trên máy này lần kiểm 16/12/2026 ra `C:\Users\LENOVO\AppData\Local\OpenERP S.A.\Odoo\filestore`, trùng `$env:LOCALAPPDATA` (dịch vụ chạy bằng `LocalSystem` nhưng `odoo.conf` đặt `data_dir` rõ ràng nên không phụ thuộc hồ sơ của `LocalSystem`). **Mọi lệnh bên dưới dùng `$filestoreRoot`** (khai lại khối trên nếu mở cửa sổ PowerShell mới).

Kiểm điều kiện sao lưu (chỉ đọc, **không sao lưu gì**; chạy được khi dịch vụ **còn bật**, xem ngay dưới):
```powershell
.\scripts\backup_odoo_education.ps1 -DryRun -Filestore (Join-Path $filestoreRoot 'odoo_education')
```
- Khi dịch vụ còn chạy, `-DryRun` **vẫn chạy được**: in một dòng vàng "CẢNH BÁO: dịch vụ ... đang chạy" rồi kết thúc `OK (DryRun)`, mã thoát 0. Nó chỉ kiểm công cụ, xác thực PostgreSQL (`select 1`), có/không dịch vụ, tệp phiên gần đây; không tạo thư mục, không dump, không chép.
- Chỉ khi thêm `-RequireStopped` thì dịch vụ còn chạy mới làm nó dừng với `FAIL` (mã 4). Vì thế **sau khi `Stop-Service` ở mục 2** có thể chạy kiểm chặt hơn: `.\scripts\backup_odoo_education.ps1 -DryRun -RequireStopped -Filestore (Join-Path $filestoreRoot 'odoo_education')`.

Kiểm dung lượng ổ `D:` đủ chứa bản sao lưu mới (xem kích thước thư mục sao lưu gần nhất trong `D:\ERP_EDUCATION_BACKUPS\odoo_education`) và ổ chứa PostgreSQL đủ chỗ cho một bản khôi phục diễn tập.

Báo `FAIL` thì dừng, sửa rồi chạy lại; chưa được sang bước sau.

## 2. Dừng dịch vụ và chụp số đếm trước nâng cấp

> **Ký hiệu dùng trong cả tài liệu:** **[ADMIN]** = lệnh cần PowerShell mở bằng "Run as administrator". **[DỪNG HỆ THỐNG]** = lệnh làm hệ thống ngưng phục vụ (không ai đăng nhập được). **[MẬT KHẨU]** = chỗ bạn có thể phải tự gõ mật khẩu PostgreSQL (tài liệu và Claude không bao giờ in mật khẩu). Nên mở **một** cửa sổ PowerShell Administrator và làm hết từ mục 2 đến mục 6 trong cửa sổ đó (biến `$pgbin`, `$backup`, `$filestoreRoot`, `$srv`, `$py`, `$addons` chỉ còn trong cửa sổ đang mở; đóng cửa sổ thì phải khai lại).

**Hệ thống ngưng từ lúc `Stop-Service` ở dưới cho đến lúc `Start-Service` ở cuối mục 6** (dự kiến 60–90 phút nếu làm liền diễn tập và nâng cấp thật). Muốn ngưng ngắn hơn: làm riêng một buổi trước cho "mục 2 → 3 → 4" (diễn tập, dịch vụ chỉ cần dừng đủ để sao lưu), rồi buổi nâng cấp thật làm lại mục 2 → 3 → 5 → 6 với một bản sao lưu mới.

```powershell
cd D:\ERP_EDUCATION

# [ADMIN] [DỪNG HỆ THỐNG] Dừng dịch vụ Odoo. Từ giờ không ai dùng được hệ thống; không còn ai ghi vào cơ sở dữ liệu.
Stop-Service odoo-server-19.0

# Kiểm tra dịch vụ đã dừng thật: phải in ra chữ "Stopped". Nếu chưa phải, chờ vài giây rồi chạy lại dòng này.
(Get-Service odoo-server-19.0).Status
```
Kiểm không còn kết nối nào tới DB. Lệnh dưới chỉ **đọc** (không sửa gì). Nó dùng `pgpass` đã có sẵn trên máy, nên thường không hỏi mật khẩu:
```powershell
# Khai báo chỗ đặt công cụ PostgreSQL để các lệnh sau gọi gọn hơn.
$pgbin = 'C:\Program Files\Odoo 19.0.20261102\PostgreSQL\bin'

# Ép mọi lệnh psql sau đó ở chế độ "chỉ đọc" và đọc/ghi tiếng Việt đúng. (Chỉ có tác dụng trong cửa sổ này.)
$env:PGOPTIONS = '-c default_transaction_read_only=on'
$env:PGCLIENTENCODING = 'UTF8'

# Đếm số kết nối đang mở tới odoo_education. Mong đợi 0 hoặc 1 (1 là chính câu lệnh này).
& "$pgbin\psql.exe" --no-password -h localhost -U odoo_education -d odoo_education -c "SELECT count(*) AS ket_noi FROM pg_stat_activity WHERE datname='odoo_education'"
```
- Số lớn hơn 1: còn chương trình khác đang mở DB (pgAdmin, DBeaver…). Đóng chúng rồi chạy lại dòng cuối.
- **[MẬT KHẨU]** Nếu lệnh báo `no password supplied` hoặc `password authentication failed`: đặt mật khẩu **một lần** cho cả cửa sổ (gõ không hiện ra màn hình, không lưu vào lịch sử) rồi chạy lại dòng `psql`:
```powershell
$sec = Read-Host 'Mật khẩu PostgreSQL (gõ xong nhấn Enter, không hiện chữ)' -AsSecureString
$env:PGPASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
# (Cuối mục 6 có lệnh xóa biến này: Remove-Item Env:PGPASSWORD)
```

Chụp **số đếm trước** nâng cấp (phần [U0] của tệp kiểm). Hai lần chụp (trước và sau) phải giống hệt nhau:
```powershell
# Chạy tệp kiểm chỉ đọc, ghi kết quả ra tệp trong thư mục tạm. Màn hình sẽ in vài dòng lỗi "relation/column ... does not exist"
# ở các phần [U2]-[U5]: BÌNH THƯỜNG (chưa nâng cấp nên chưa có bảng mới), không phải sự cố.
& "$pgbin\psql.exe" --no-password -h localhost -U odoo_education -d odoo_education -f scripts\check_after_upgrade.sql -o "$env:TEMP\truoc_nang_cap.txt"

# `psql -o` ghi bảng số liệu vào TỆP, KHÔNG in ra màn hình. Muốn xem, đọc tệp (giữ tệp này để so sau nâng cấp):
Get-Content "$env:TEMP\truoc_nang_cap.txt" -Encoding UTF8
```

Phần [U0] là **4 dòng đầu** của tệp: dòng tên cột, dòng gạch ngang, dòng 12 con số đếm, dòng `(1 row)`. Sau nâng cấp (mục 6) chạy lại tệp kiểm vào `sau_nang_cap.txt`, rồi so đúng 4 dòng đầu của hai tệp; **không in gì nghĩa là giống hệt**:
```powershell
Compare-Object (Get-Content "$env:TEMP\truoc_nang_cap.txt" -Encoding UTF8 -TotalCount 4) (Get-Content "$env:TEMP\sau_nang_cap.txt" -Encoding UTF8 -TotalCount 4)
```

## 3. Sao lưu DB + filestore (bắt buộc, điều kiện 1)

Dịch vụ vẫn đang **dừng** (từ mục 2). Sao lưu làm đúng lúc này để bản sao lưu khớp từng byte với trạng thái ngay trước khi nâng cấp.
```powershell
# Sao lưu thật: tạo thư mục MỚI D:\ERP_EDUCATION_BACKUPS\odoo_education\<ngày_giờ> chứa
#   odoo_education.dump (bản sao CSDL), dump-toc.txt, filestore\odoo_education\ (tệp đính kèm), SHA256SUMS.txt, backup-info.json.
# -RequireStopped: từ chối chạy nếu dịch vụ còn chạy. -VerifyAttachments: kiểm mọi tệp đính kèm trong CSDL đều có trong bản sao.
# Script sẽ HỎI XÁC NHẬN: gõ đúng chữ YES (viết hoa) rồi Enter, nếu không nó dừng. Script không đọc, không in mật khẩu.
# [MẬT KHẨU] nếu script báo "Chưa xác thực được với PostgreSQL" thì đặt $env:PGPASSWORD như ở mục 2 rồi chạy lại.
.\scripts\backup_odoo_education.ps1 -RequireStopped -VerifyAttachments -Filestore (Join-Path $filestoreRoot 'odoo_education')
```
Kiểm bản sao lưu đạt (cả ba phải đạt, **không** đạt thì **không nâng cấp**, chỉ chạy `Start-Service odoo-server-19.0` để hệ thống chạy lại như cũ):
```powershell
# Tìm thư mục sao lưu mới nhất (bỏ thư mục lỗi có đuôi _FAILED) và nhớ nó vào biến $backup.
$backup = Get-ChildItem D:\ERP_EDUCATION_BACKUPS\odoo_education -Directory | Where-Object { $_.Name -notmatch '_FAILED$' } | Sort-Object Name | Select-Object -Last 1

# In đường dẫn: phải là thư mục có ngày giờ HÔM NAY, vừa tạo.
$backup.FullName

# Đọc thử 5 mục đầu của tệp dump: phải in ra nội dung, không báo lỗi.
& "$pgbin\pg_restore.exe" --list "$($backup.FullName)\odoo_education.dump" | Select-Object -First 5

# Đếm số tệp đính kèm trong bản sao và trong nguồn: hai con số phải BẰNG nhau.
(Get-ChildItem "$($backup.FullName)\filestore\odoo_education" -Recurse -File).Count
(Get-ChildItem "$filestoreRoot\odoo_education" -Recurse -File).Count

# Đọc báo cáo của script: đối chiếu số mục dump, số tệp, kết quả kiểm tệp đính kèm.
Get-Content "$($backup.FullName)\backup-info.json"
```
Thông báo cuối của script phải ghi đạt (dump đọc được, số tệp và checksum khớp, mọi `store_fname` có trong bản sao). Nếu được, chép thêm thư mục sao lưu sang ổ khác (bản cùng ổ chỉ chống xóa nhầm, không chống hỏng ổ). **Lưu ý:** `$filestoreRoot` lấy từ `data_dir` của `odoo.conf` (mục 1), nên đúng dù bạn mở PowerShell bằng tài khoản Windows nào. Nếu số tệp nguồn ra 0 thì dừng lại và hỏi trước.

## 4. Diễn tập trên bản sao tên `edu_rehearsal` (không chạm `odoo_education`)

Mục đích: nâng cấp thử trên **bản sao** từ chính bản sao lưu vừa tạo, để biết nâng cấp thật có chạy sạch không. Làm **đúng một lần**. Mọi lệnh ở mục này chỉ đụng DB `edu_rehearsal` và thư mục filestore `edu_rehearsal`. Dịch vụ vẫn đang dừng.

> **Lưu ý tên DB:** các script test của dự án chỉ cho xóa DB bắt đầu bằng `edu_hr_test`, nên với tên `edu_rehearsal` bước xóa ở cuối mục này dùng `dropdb` tay. **Gõ đúng tên `edu_rehearsal`, tuyệt đối không gõ `odoo_education`.**

```powershell
# BỎ chế độ "chỉ đọc" của mục 2 TRƯỚC KHI tạo/nạp DB. Nếu để lại, createdb và pg_restore thất bại
# (đã thử: "cannot execute CREATE DATABASE in a read-only transaction" / "cannot execute CREATE EXTENSION in a read-only transaction").
Remove-Item Env:PGOPTIONS -ErrorAction SilentlyContinue

# Tạo CSDL rỗng tên edu_rehearsal (bản sao). -T template0 và -E UTF8: bắt buộc để nạp được dữ liệu tiếng Việt.
# Nếu báo "database already exists" nghĩa là đã có từ lần trước: DỪNG, đừng ghi đè, hỏi trước.
& "$pgbin\createdb.exe" --no-password -h localhost -U odoo_education -T template0 -E UTF8 edu_rehearsal

# Nạp bản sao lưu vào edu_rehearsal. --no-owner --no-acl bỏ qua chủ sở hữu/quyền cũ. Có thể in vài cảnh báo vai trò/quyền: bình thường.
# [MẬT KHẨU] chỉ khi bị hỏi (xem mục 2).
& "$pgbin\pg_restore.exe" --no-password -h localhost -U odoo_education -d edu_rehearsal --no-owner --no-acl "$($backup.FullName)\odoo_education.dump"

# Mã thoát của lệnh trên: phải in ra 0.
$LASTEXITCODE
```
Chép tệp đính kèm **chỉ vào thư mục mang tên bản sao** (không bao giờ vào thư mục `odoo_education`):
```powershell
# Chép toàn bộ tệp đính kèm sang thư mục filestore của edu_rehearsal.
robocopy "$($backup.FullName)\filestore\odoo_education" "$filestoreRoot\edu_rehearsal" /E /NFL /NDL

# Đếm lại: phải bằng số tệp ở mục 3.
(Get-ChildItem "$filestoreRoot\edu_rehearsal" -Recurse -File).Count
```
Trung hòa bản sao (tắt tác vụ nền, tắt gửi thư thật) rồi nâng cấp bản sao:
```powershell
# Khai báo đường dẫn Odoo (dùng lại ở mục 5).
$srv = 'C:\Program Files\Odoo 19.0.20261102\server'
$py  = 'C:\Program Files\Odoo 19.0.20261102\python\python.exe'
$env:PYTHONUTF8 = '1'
$addons = "$srv\odoo\addons,D:\ERP_EDUCATION\custom_addons,D:\ERP_EDUCATION\dev_addons"

# Chế độ "chỉ đọc" phải đang TẮT (xem đầu mục này). Odoo tự bỏ qua PGOPTIONS khi nó kết nối (đã thử), nhưng vẫn gỡ cho chắc:
Remove-Item Env:PGOPTIONS -ErrorAction SilentlyContinue

# "Neutralize": tắt cron, tắt máy chủ thư thật trên bản sao để KHÔNG gửi email thật. --logfile để log vào tệp tạm (không in lỗi ghi log ra màn hình).
& $py -X utf8 "$srv\odoo-bin" neutralize -c "$srv\odoo.conf" -d edu_rehearsal --db-filter='^edu_rehearsal$' --addons-path="$addons" --logfile="$env:TEMP\neutralize_rehearsal.log"

# Nâng cấp module edu_hr (và module phụ thuộc) CHỈ trên edu_rehearsal. Cổng 8071/8074 để không đụng cổng 8069 của dịch vụ thật.
# --stop-after-init: nâng cấp xong tự thoát. --max-cron-threads=0: không chạy tác vụ nền. Log ghi vào tệp có ngày giờ.
$log1 = "D:\ERP_EDUCATION_BACKUPS\dien_tap_nang_cap_$(Get-Date -Format yyyyMMdd_HHmmss).log"
& $py -X utf8 "$srv\odoo-bin" -c "$srv\odoo.conf" --addons-path="$addons" -d edu_rehearsal --db-filter='^edu_rehearsal$' `
    -u edu_hr --stop-after-init --http-port=8071 --gevent-port=8074 --max-cron-threads=0 --logfile=$log1

# Mã thoát: phải là 0.
"Mã thoát: $LASTEXITCODE"

# Tìm dòng lỗi trong log: MONG ĐỢI không in ra dòng nào.
Select-String -Path $log1 -Pattern ' ERROR | CRITICAL ' | Select-Object -First 20

# Dòng xác nhận nạp xong module.
Select-String -Path $log1 -Pattern 'Modules loaded|edu_hr.*loaded' | Select-Object -Last 3
```
Kiểm bản sao đã nâng cấp (chỉ đọc):
```powershell
$env:PGOPTIONS = '-c default_transaction_read_only=on'        # trở lại chế độ chỉ đọc
& "$pgbin\psql.exe" --no-password -h localhost -U odoo_education -d edu_rehearsal -f scripts\check_after_upgrade.sql -o "$env:TEMP\dien_tap_sau.txt"
notepad "$env:TEMP\dien_tap_sau.txt"
```
Đối chiếu từng phần với dòng "MONG ĐỢI" ngay trên nó:
- **[U0] sau == [U0] trước** (cả 12 số đếm giống hệt `truoc_nang_cap.txt`);
- [U1] `edu_hr 19.0.2.20.0`, bốn module `installed`; [U9] không có dòng nào;
- [U2] 56 / 22 / 8 / 26 / 5 / 328 / 125; [U3] 23 chức vụ, 22 có mã QL, chỉ "Thư ký khoa" không có;
- [U4] bảng mới có tên (không `(null)`), `vai_tro_nhan_su`/`xep_bac`/`lich_su_nhap` = 0;
- [U6] các tài khoản có nhóm Phụ trách nhân sự vẫn giữ nhóm (so với lần chụp trước; có thêm `__system__` active = f);
- [U7] 4 cron (trên bản sao đã neutralize vài dòng có thể `f`: bình thường); [U8] mồ côi 0 và máy chủ thư **1** (máy chủ giả do neutralize; trên `odoo_education` thật phải là 0).

**Dừng và KHÔNG nâng cấp thật** nếu bất kỳ mục nào lệch hoặc log có `ERROR`/`CRITICAL`; gửi lại log và kết quả cho Claude. Lúc đó dịch vụ vẫn đang dừng: chạy `Start-Service odoo-server-19.0` **chỉ khi** mã trong kho vẫn tương thích DB (xem cảnh báo thứ tự ở mục 0: mã mới + DB cũ sẽ báo lỗi), nếu không thì hỏi Claude trước. **Sau một lần diễn tập hỏng, mã trong kho (2.20.0) KHÔNG tương thích DB 2.14.0**: trước khi bật lại dịch vụ hãy đưa mã về bản cũ bằng `git switch --detach 008846d9` (cách quay lại nhánh nằm ở khối cảnh báo đầu tài liệu), rồi mới `Start-Service odoo-server-19.0`.

(Tùy chọn, nên làm: chạy `-u edu_hr` **lần hai** trên chính bản sao này để chứng minh nâng cấp chạy lặp không đổi gì. Chạy trước (lệnh `UPDATE` này **ghi**, nên phải bỏ chế độ chỉ đọc trước): `Remove-Item Env:PGOPTIONS -ErrorAction SilentlyContinue`, rồi `& "$pgbin\psql.exe" --no-password -h localhost -U odoo_education -d edu_rehearsal -c "UPDATE ir_module_module SET latest_version='19.0.2.14.0' WHERE name='edu_hr'"`; rồi lặp lại lệnh `-u` ở trên với `$log2` khác tên; rồi chạy lại phần kiểm: [U0] vẫn giống hệt.)

Xóa bản sao diễn tập (chỉ khi đã kiểm xong):
```powershell
Remove-Item Env:PGOPTIONS -ErrorAction SilentlyContinue

# Xóa CSDL edu_rehearsal. KIỂM LẠI TÊN trước khi nhấn Enter: phải là edu_rehearsal, KHÔNG phải odoo_education.
& "$pgbin\dropdb.exe" --no-password -h localhost -U odoo_education edu_rehearsal

# Xóa thư mục tệp đính kèm của bản sao (đường dẫn có tên edu_rehearsal ở cuối; KHÔNG phải thư mục odoo_education).
Remove-Item -Recurse -Force "$filestoreRoot\edu_rehearsal"

# Liệt kê các DB còn lại: không còn edu_rehearsal.
& "$pgbin\psql.exe" --no-password -h localhost -U odoo_education -d postgres -Atc "SELECT datname FROM pg_database ORDER BY 1"
```

## 5. Nâng cấp thật (một lần duy nhất)

Chỉ làm khi mục 3 và 4 đều đạt **và** bạn đã quyết định bắt đầu (CLAUDE.md §2.3: đồng ý cho đúng lần này). Dịch vụ vẫn đang **dừng**; hệ thống vẫn ngưng từ mục 2. Lệnh `-u` dưới đây **ghi vào `odoo_education` thật** và không hoàn tác được bằng lệnh nào ngoài khôi phục từ bản sao lưu (mục 8).
```powershell
# Gỡ chế độ "chỉ đọc" còn sót từ mục 2/4 (lệnh -u ghi vào DB thật; createdb/pg_restore ở mục 8 cũng cần ghi).
Remove-Item Env:PGOPTIONS -ErrorAction SilentlyContinue

# Kiểm lại dịch vụ vẫn dừng: phải in "Stopped".
(Get-Service odoo-server-19.0).Status

# Kiểm mã nguồn vẫn đúng commit đã ghi ở mục 1 (mã băm phải GIỐNG đã ghi; không đổi mã giữa diễn tập và bước thật).
git log --oneline -1

# (Chỉ khi mở cửa sổ PowerShell mới sau mục 4) khai lại 4 dòng sau, giống hệt mục 4:
$srv = 'C:\Program Files\Odoo 19.0.20261102\server'
$py  = 'C:\Program Files\Odoo 19.0.20261102\python\python.exe'
$env:PYTHONUTF8 = '1'
$addons = "$srv\odoo\addons,D:\ERP_EDUCATION\custom_addons,D:\ERP_EDUCATION\dev_addons"

# NÂNG CẤP THẬT odoo_education. Giống lệnh diễn tập, chỉ khác tên DB. KHÔNG chạy neutralize ở đây (neutralize chỉ dành cho bản sao).
# Log ghi vào tệp có ngày giờ trong thư mục sao lưu.
$log = "D:\ERP_EDUCATION_BACKUPS\nang_cap_odoo_education_$(Get-Date -Format yyyyMMdd_HHmmss).log"
& $py -X utf8 "$srv\odoo-bin" -c "$srv\odoo.conf" --addons-path="$addons" -d odoo_education --db-filter='^odoo_education$' `
    -u edu_hr --stop-after-init --http-port=8071 --gevent-port=8074 --max-cron-threads=0 --logfile=$log

# Mã thoát: phải là 0. Rồi tìm dòng lỗi: MONG ĐỢI không in ra dòng nào.
"Mã thoát: $LASTEXITCODE"
Select-String -Path $log -Pattern ' ERROR | CRITICAL ' | Select-Object -First 20
```
`--max-cron-threads=0` giữ cho tác vụ nền không chạy trong lúc nâng cấp; cổng 8071/8074 để không đụng cổng 8069 của dịch vụ (đang dừng).
- **Mã thoát 0 và không có `ERROR`/`CRITICAL`** → sang mục 6. **Không chạy `-u` lần thứ hai** trên DB thật để "thử lại".
- **Lỗi** → **không** khởi động dịch vụ; giữ nguyên tệp log; chuyển sang **mục 8 (quay lại)** và gửi log cho Claude.

## 6. Kiểm sau nâng cấp (chỉ đọc), rồi mới khởi động dịch vụ

```powershell
# Chạy lại tệp kiểm (chỉ đọc) trên odoo_education đã nâng cấp, rồi mở kết quả.
$env:PGOPTIONS = '-c default_transaction_read_only=on'
$env:PGCLIENTENCODING = 'UTF8'
& "$pgbin\psql.exe" --no-password -h localhost -U odoo_education -d odoo_education -f scripts\check_after_upgrade.sql -o "$env:TEMP\sau_nang_cap.txt"
notepad "$env:TEMP\sau_nang_cap.txt"
```
Đối chiếu như mục 4: [U0] giống hệt `truoc_nang_cap.txt`; [U1]–[U9] đúng mong đợi; trên `odoo_education` thật [U7] phải 4 dòng `t` và [U8] máy chủ thư 0. Kiểm thêm bộ chuẩn của lần dựng sạch (`check_after_build.sql`: G6 đã sửa sang `19.0.2.20.0`; **chưa chạy thử** tệp này, và các phần G1–G12 viết cho DB dựng sạch nên có chỗ lệch khi DB đã có dữ liệu thật: lệch thì đọc kỹ, không tự coi là lỗi):
```powershell
& "$pgbin\psql.exe" --no-password -h localhost -U odoo_education -d odoo_education -f scripts\check_after_build.sql -o "$env:TEMP\sau_nang_cap_G.txt"
```
Khởi động lại hệ thống và kiểm:
```powershell
Remove-Item Env:PGOPTIONS -ErrorAction SilentlyContinue

# [ADMIN] BẬT LẠI HỆ THỐNG: từ lúc này người dùng đăng nhập được. Chỉ chạy khi các kiểm tra trên đạt.
Start-Service odoo-server-19.0

# Chờ 20 giây cho dịch vụ lên rồi in trạng thái: phải là "Running".
Start-Sleep -Seconds 20
(Get-Service odoo-server-19.0).Status

# Gọi thử trang đăng nhập: phải in 200.
curl.exe -s -o NUL -w "%{http_code}`n" http://localhost:8069/web/login

# 10 dòng lỗi cuối của nhật ký dịch vụ: không được có dòng MỚI sau giờ vừa khởi động.
Select-String -Path 'C:\Program Files\Odoo 19.0.20261102\server\odoo.log' -Pattern ' ERROR | CRITICAL ' | Select-Object -Last 10

# Xóa mật khẩu PostgreSQL khỏi cửa sổ (nếu đã đặt ở mục 2). Không báo lỗi nếu chưa đặt.
Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue
```
Kiểm nhanh trên giao diện (đăng nhập `admin` bằng **mật khẩu quản trị Odoo của bạn**; nhấn Ctrl+F5 một lần để tải lại tài nguyên trình duyệt): **Nhân sự trường → Ma trận phân quyền** mở được, nút "Bảng quyền theo vai" hiện; **Danh mục → Vị trí việc làm (VTVL)** có 56 dòng, **Tỷ lệ bậc (Phụ lục II)** có dòng; **Kiểm tra tỷ lệ bậc** mở được (biên chế ghi MINH HỌA); dashboard có tab **VTVL và bậc**; **Nhập tỷ lệ bậc và biên chế (Excel)** mở được và nút "Tải file mẫu" tải được; sơ đồ tổ chức mở được. Các màn hình này **chưa xác minh bằng giao diện thật trên `odoo_education`**; test tự động chỉ chạy trên DB tạm.

Sau khi đạt: ghi vào `STATUS.md` (giờ dừng/khởi động, mã băm commit, tên thư mục sao lưu, kết quả [U0]–[U9]).

## 7. Việc làm tay sau nâng cấp (không bắt buộc ngay)

- Số **biên chế** là MINH HỌA; khi có số thật, nhập bằng wizard Excel (hộp "số MINH HỌA" tắt và ghi nguồn).
- Tham số `edu_hr.quota_rounding` mặc định `down` (chưa xác nhận với trường); `edu_hr.quota_block` mặc định `0` (vượt chỉ tiêu chỉ báo đỏ, không chặn).
- Gán VTVL/bậc cho hồ sơ thật bằng Excel nhập nhân sự (hai cột Mã VTVL, Bậc) hoặc trên hồ sơ.
- Chỉ cấp **Vai trò nhân sự** (Ma trận phân quyền) cho người có tài khoản thường; tài khoản quản trị bị "tạm treo" quyền theo phạm vi (quy tắc có sẵn).

## 8. Quay lại (rollback) nếu nâng cấp thật hỏng

Dùng khi mục 5 báo lỗi, hoặc mục 6 kiểm không đạt. Dịch vụ phải đang **dừng** (nếu đã khởi động: `Stop-Service odoo-server-19.0` trước, **[ADMIN] [DỪNG HỆ THỐNG]**). Quay lại **luôn dùng bản sao lưu ở mục 3** (đã kiểm), vì `-u` có thể đã ghi một phần. **Không xóa gì**: DB hỏng được đổi tên để giữ làm chứng cứ.
```powershell
# [MẬT KHẨU] chỉ khi các lệnh dưới báo "no password supplied": đặt mật khẩu như ở mục 2 (Read-Host -AsSecureString).
# Lệnh ALTER DATABASE/createdb/pg_restore dưới đây cần GHI nên KHÔNG đặt PGOPTIONS chỉ-đọc.
Remove-Item Env:PGOPTIONS -ErrorAction SilentlyContinue
$stamp = Get-Date -Format yyyyMMdd

# Còn kết nối nào tới odoo_education không? Phải là 0, nếu không thì lệnh đổi tên ở dưới sẽ lỗi.
& "$pgbin\psql.exe" --no-password -h localhost -U odoo_education -d postgres -c "SELECT count(*) FROM pg_stat_activity WHERE datname='odoo_education'"

# Đổi tên DB hỏng thành odoo_education_failed_<ngày> (giữ lại, không xóa).
& "$pgbin\psql.exe" --no-password -h localhost -U odoo_education -d postgres -c "ALTER DATABASE odoo_education RENAME TO odoo_education_failed_$stamp"

# Đổi tên thư mục tệp đính kèm tương ứng (cũng giữ lại).
Rename-Item "$filestoreRoot\odoo_education" "odoo_education_failed_$stamp"

# Tạo lại CSDL odoo_education rỗng, rồi nạp lại từ bản sao lưu mục 3. Mã thoát phải là 0.
& "$pgbin\createdb.exe" --no-password -h localhost -U odoo_education -T template0 -E UTF8 odoo_education
& "$pgbin\pg_restore.exe" --no-password -h localhost -U odoo_education -d odoo_education --no-owner --no-acl "$($backup.FullName)\odoo_education.dump"
"Mã thoát pg_restore: $LASTEXITCODE"

# Khôi phục tệp đính kèm từ bản sao lưu.
robocopy "$($backup.FullName)\filestore\odoo_education" "$filestoreRoot\odoo_education" /E /NFL /NDL
```
Rồi kiểm (**trước khi** bật dịch vụ). Phần kiểm này đọc nên đặt lại chế độ chỉ đọc (đừng làm trước các lệnh ghi ở trên):
```powershell
$env:PGOPTIONS = '-c default_transaction_read_only=on'
$env:PGCLIENTENCODING = 'UTF8'
& "$pgbin\psql.exe" --no-password -h localhost -U odoo_education -d odoo_education -f scripts\check_after_upgrade.sql -o "$env:TEMP\sau_rollback.txt"
notepad "$env:TEMP\sau_rollback.txt"
Remove-Item Env:PGOPTIONS -ErrorAction SilentlyContinue
```
Số tệp filestore bằng số ở mục 3; phần [U0] phải **bằng `truoc_nang_cap.txt`**; `edu_hr` về `19.0.2.14.0`. Chỉ **sau đó** mới `Start-Service odoo-server-19.0` **[ADMIN]** và kiểm HTTP 200.

**Lưu ý quan trọng:** dịch vụ nạp mã từ `D:\ERP_EDUCATION\dev_addons`. Nếu mã trong kho vẫn là bản `19.0.2.20.0` thì DB đã quay về `19.0.2.14.0` sẽ báo lỗi khi khởi động (mã mới + bảng cũ). Trước khi `Start-Service` phải đưa mã về commit cũ `008846d9` bằng đúng các lệnh `git switch --detach 008846d9` ở phần **Cảnh báo** đầu tài liệu (không mất commit nào), hoặc nâng cấp lại sau khi sửa lỗi. Không xóa `odoo_education_failed_*` cho tới khi bạn yêu cầu.

Cách quay lại nhanh thứ hai (chỉ khi lỗi xảy ra **trước** mọi lệnh `-u` và dịch vụ chưa được khởi động): `Start-Service odoo-server-19.0` khi mã trong kho vẫn tương thích DB. Trong lần nâng cấp này mã mới **không** tương thích DB cũ, nên cách này **không dùng được** sau khi mã đã ở `2.20.0`.

## 9. Việc tôi (Claude) không làm
Không chạy bất kỳ lệnh nào ở trên trên `odoo_education`; không đọc `odoo.conf`; không đọc, in hay ghi mật khẩu. Mọi kết quả (đạt/không đạt) do Thiện dán lại để tôi đối chiếu.

## 10. Đã thử gì, chưa thể thử gì (rà soát 16/12/2026, chỉ trên DB tạm `edu_hr_test_*`, đã xóa sau khi thử)

**Đã thử (kết quả thật):**
1. Dựng DB 2.14.0 từ mã commit `f1cbdbb6` (chỉ `edu_hr`; một DB khác có đủ bốn module `edu_hr`, `edu_hr_openeducat`, `edu_hr_research`, `edu_hr_kpi`), thêm 3 hồ sơ + 1 đơn vị thử.
2. `check_after_upgrade.sql` **trước** nâng cấp: [U0] chạy được (4 hồ sơ, 12 số đếm), [U2]–[U5] báo thiếu bảng/cột như mô tả mục 2.
3. `odoo-bin neutralize` (cú pháp mục 4): mã thoát 0. Không đặt `--logfile` thì in "couldn't create the logfile directory" (vô hại); đã thêm `--logfile` vào lệnh.
4. `-u edu_hr` đúng cú pháp mục 4/5 (cổng 8071/8074, `--max-cron-threads=0`): mã thoát 0, **0 dòng ERROR/CRITICAL**, 13 giây (DB đủ bốn module: 17 giây, cả bốn `installed`).
5. `check_after_upgrade.sql` **sau** nâng cấp: [U0] **giống hệt** trước; [U1] `edu_hr 19.0.2.20.0`; [U2] 56/22/8/26/5/328/125; [U3] 23/22, chỉ Thư ký khoa thiếu mã; [U4] 3 bảng tồn tại, rỗng; [U9] 0 dòng.
6. Chạy `-u edu_hr` **lần hai** (đặt lại `latest_version` về 2.14.0 trên chính DB tạm): mã thoát 0, 0 lỗi, toàn bộ kết quả kiểm **y nguyên** (migration chạy lặp không đổi gì).
7. Chuỗi `pg_dump -Fc` → `pg_restore --list` → `createdb` → `pg_restore --no-owner --no-acl` trên DB tạm: chạy được, mã thoát 0, dữ liệu khôi phục đúng (không cần mật khẩu).
8. `psql ... pg_database`, `drop_edu_hr_test_db.py`: chạy được. Đường dẫn trong tài liệu tồn tại: `pg_restore.exe`, `createdb.exe`, `psql.exe`, thư mục filestore `odoo_education`, `odoo.log`, `D:\ERP_EDUCATION_BACKUPS\odoo_education`, `custom_addons`; dịch vụ `odoo-server-19.0` có (đang Running).
9. **PGOPTIONS chỉ-đọc (thử 16/12/2026 trên DB tạm):** với `PGOPTIONS='-c default_transaction_read_only=on'` còn đặt, `createdb` **thất bại** (`cannot execute CREATE DATABASE in a read-only transaction`) và `pg_restore` **thất bại** (`cannot execute CREATE EXTENSION in a read-only transaction`, mã thoát -1). Riêng `odoo-bin neutralize` và `odoo-bin -u edu_hr` **vẫn chạy và ghi được** (mã thoát 0; neutralize tạo đúng máy chủ thư giả) vì Odoo tự đặt phiên kết nối là đọc-ghi, bỏ qua `PGOPTIONS`. Doc đã đặt `Remove-Item Env:PGOPTIONS` trước `createdb` (mục 4), trước `neutralize` (mục 4), đầu mục 5 và đầu mục 8; chỉ bật chế độ chỉ đọc ngay trước các lệnh `psql -f check_after_upgrade.sql` rồi tắt lại.
10. **Lỗi tìm thấy nhờ chạy thật:** dấu huyền (backtick) trong dòng `\echo` của tệp SQL bị psql hiểu là lệnh shell (in "'neutralize' is not recognized"); đã bỏ hết dấu huyền, chạy lại sạch.
11. Cả các khối PowerShell của tài liệu qua bộ phân tích cú pháp PowerShell: **0 lỗi cú pháp**; `backup_odoo_education.ps1` có đủ tham số `-RequireStopped`, `-VerifyAttachments`, `-DryRun`.

**Chưa thể thử (và vì sao):**
- **Toàn bộ trên `odoo_education`**: cấm theo quy tắc; dữ liệu thật (lượng hồ sơ, tệp đính kèm, người dùng) có thể làm migration/thời gian khác DB thử. Đặc biệt các ràng buộc/dữ liệu mà DB thử không có: tài khoản người dùng thật, hồ sơ có quyền phạm vi thật, tệp đính kèm.
- **`backup_odoo_education.ps1` (kể cả `-DryRun`)**: đọc `odoo_education`, nên không chạy trong lượt rà soát. Chỉ đọc mã: tham số, tên tệp đầu ra (`odoo_education.dump`, `dump-toc.txt`, `SHA256SUMS.txt`, `backup-info.json`, hậu tố `_FAILED`) khớp tài liệu.
- **`Stop-Service` / `Start-Service` và kiểm HTTP 200**: cần quyền quản trị và sẽ làm gián đoạn dịch vụ đang chạy.
- **`robocopy` filestore, đếm số tệp bằng nhau, `SHA256SUMS`**: DB thử không có filestore thật.
- **Giao diện sau nâng cấp** (menu, dashboard, wizard Excel, tải file mẫu): chỉ có test tự động trên DB tạm, chưa mở bằng trình duyệt trên bản nâng cấp từ 2.14.0.
- **`Read-Host -AsSecureString` (gõ mật khẩu)**: chỉ thử phần chuyển SecureString → chuỗi bằng `ConvertTo-SecureString`, chưa thử gõ tay qua `Read-Host`; `dropdb.exe` đã thử trên DB tạm `edu_hr_test_dropcheck` (đã xóa).
- **Mục 8 quay lại (rollback)**: chỉ thử riêng `pg_restore` vào DB tạm; đổi tên DB/filestore thật (`ALTER DATABASE ... RENAME`) chưa thử vì cần ngắt hết kết nối và đụng DB thật.
- **`check_after_build.sql` (G1–G12)** chưa chạy lại.
- **Thời gian thật** trên DB lớn, và dung lượng ổ đĩa.
