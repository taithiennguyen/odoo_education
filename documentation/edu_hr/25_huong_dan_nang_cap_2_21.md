# 25. Hướng dẫn nâng cấp `odoo_education` lên `edu_hr 19.0.2.21.0`, dọn dữ liệu minh họa và nhập tệp 29 người (soạn 17/12/2026, cho Thiện tự chạy)

> Viết cho: Thiện, người tự chạy các lệnh trên máy chủ. **Chưa chạy trên `odoo_education`.** Mọi lệnh dưới đây đã được diễn tập trên **bản khôi phục** của bản sao lưu `2026-12-16_191549` (DB tạm `edu_hr_test_*`, đã xóa), xem mục "Đã thử gì". Lệnh dùng PowerShell ở `D:\ERP_EDUCATION`.
> Theo CLAUDE.md mục 2.3 chỉ được nâng cấp khi: (1) đã sao lưu **cả DB lẫn filestore** vào thư mục **mới** và kiểm đạt; (2) test chạy xanh trên DB tạm (đã: 1602 test 0 lỗi + 4 test hiệu năng 0 lỗi, mã `dot-2-21`); (3) Thiện đồng ý cho **đúng lần này** (đồng ý lần này không áp cho lần sau).
> Không nhập, không dán mật khẩu PostgreSQL vào tài liệu, log hay tin nhắn. Phần cách đặt mật khẩu tạm trong cửa sổ PowerShell giống `22_huong_dan_nang_cap_odoo_education.md` mục 2 (chỉ khi lệnh `psql` báo `no password supplied`).

## 0. Hai lộ trình và việc cần Thiện quyết

| | **A. Nâng cấp 2.21 + dọn + nhập tệp 29 người** | **B. Giữ 2.20, chỉ dọn dữ liệu minh họa** |
|---|---|---|
| Đổi mã dịch vụ | Có: `D:\ERP_EDUCATION` chuyển sang nhánh `dot-2-21` (`19.0.2.21.0`) | Không (vẫn `19.0.2.20.0`); chỉ lấy **hai tệp** script dọn |
| `-u edu_hr` | Có (một lần) | Không |
| Thêm gì | Sheet "Vai và kiêm nhiệm" khi nhập Excel, chức vụ "Chuyên viên" (24 chức vụ), Ma trận cột Giảng viên/Chuyên viên chỉ đọc, sơ đồ tổ chức theo Vai trò nhân sự, nhãn "Mã QL của chức vụ" | Không có gì mới |
| Rủi ro | Một lần nâng cấp (đã diễn tập: 18 giây, 0 lỗi) | Thấp nhất: không đụng mã và cấu trúc bảng |
| Số chức vụ sau cùng | **24** | **23** |

Quyết định cần có **trước** khi bắt đầu (ghi lại): (1) chọn A hay B; (2) đồng ý nâng cấp/dọn **lần này**; (3) **không bật `EDU_CLEAN_RESEARCH_FORCE=1`** trừ khi bước chạy thử (dry-run) cho thấy `[P1]` > 0 **và** bạn đã nói đồng ý (G7). Trên bản diễn tập `[P1]` = 0 nên không cần FORCE.

**Bản sao lưu phải là bản MỚI:** Thiện tạo bản sao lưu mới từ `odoo_education` đang ở `edu_hr 19.0.2.20.0` (bước 3) rồi **không sửa `odoo_education` nữa cho đến khi nâng cấp**. **Không dùng** thư mục `2026-12-16_163740` (đó là DB `2.14.0`, trước lần nâng cấp 16/12). Bản `2026-12-16_191549` là bản đã dùng để diễn tập; bản mới ở bước 3 sẽ có ngày giờ khác.

## 1. Điều kiện trước (không cần dừng dịch vụ)

```powershell
cd D:\ERP_EDUCATION
git status --short                       # không được có dòng ' M' hay 'M ' (tệp đã sửa chưa commit); '??' là bình thường
git rev-parse --short dot-2-21           # GHI LẠI mã băm này: đây là mã sẽ nạp (không đổi giữa diễn tập và bước thật)
git log --oneline vtvl-ma-tran-quyen..dot-2-21 | Measure-Object -Line     # số commit mới so với mã 2.20 đang chạy (nhiều: đây là một đợt)
```
Chạy kiểm chỉ đọc trên `odoo_education` (dịch vụ **còn chạy** vẫn được, đây là `SELECT`); lưu kết quả để so sau. Cần `$pgbin`; nếu `psql` hỏi mật khẩu xem ghi chú đầu tài liệu:
```powershell
$pgbin = 'C:\Program Files\Odoo 19.0.20261102\PostgreSQL\bin'
$env:PGOPTIONS = '-c default_transaction_read_only=on'
$env:PGCLIENTENCODING = 'UTF8'
# Dùng tệp kiểm của NHÁNH dot-2-21 (tệp trong thư mục D:\ERP_EDUCATION còn bản 2.20). Chép tạm ra thư mục tạm, KHÔNG ghi đè tệp trong kho.
# Dùng cmd /c để chép đúng từng byte (PowerShell 5.1 sẽ đổi mã hóa tệp khi dùng > hoặc Set-Content):
New-Item -ItemType Directory -Force "$env:TEMP\edu221" | Out-Null
cmd /c "git show dot-2-21:scripts/check_after_upgrade.sql > %TEMP%\edu221\check_after_upgrade.sql"
cmd /c "git show dot-2-21:scripts/audit_dong_bo.sql > %TEMP%\edu221\audit_dong_bo.sql"
& "$pgbin\psql.exe" --no-password -h localhost -U odoo_education -d odoo_education -f "$env:TEMP\edu221\check_after_upgrade.sql" -o "$env:TEMP\edu221\truoc_nang_cap.txt"
& "$pgbin\psql.exe" --no-password -h localhost -U odoo_education -d odoo_education -f "$env:TEMP\edu221\audit_dong_bo.sql" -o "$env:TEMP\edu221\audit_truoc.txt"
Remove-Item Env:PGOPTIONS
```
Đọc `truoc_nang_cap.txt`: **[U1]** `edu_hr 19.0.2.20.0`, bốn module `installed`; **[U10] phải 0 dòng** (chưa có chức vụ tên "Chuyên viên"; nếu ra 1 dòng thì **DỪNG**: `-u` sẽ báo "đã tồn tại trong danh mục", hỏi Claude); **[U3]** 23 chức vụ. Đã thử bằng `psql` thật trên DB tạm: các tệp `.sql` lấy theo cách này chạy sạch, không có thông báo lỗi nào.

## 2. Dừng dịch vụ và chụp số đếm trước

```powershell
# [ADMIN] [DỪNG HỆ THỐNG] từ đây không ai đăng nhập được cho đến bước 9.
Stop-Service odoo-server-19.0
(Get-Service odoo-server-19.0).Status                 # phải in Stopped
$env:PGOPTIONS = '-c default_transaction_read_only=on'; $env:PGCLIENTENCODING = 'UTF8'
& "$pgbin\psql.exe" --no-password -h localhost -U odoo_education -d odoo_education -c "SELECT count(*) AS ket_noi FROM pg_stat_activity WHERE datname='odoo_education'"   # 0 hoặc 1 (chính lệnh này)
& "$pgbin\psql.exe" --no-password -h localhost -U odoo_education -d odoo_education -f "$env:TEMP\edu221\check_after_upgrade.sql" -o "$env:TEMP\edu221\truoc_nang_cap.txt"
Remove-Item Env:PGOPTIONS
```
Giữ `truoc_nang_cap.txt` (bước 6 so sánh 4 dòng đầu, phần **[U0]**: tên cột, gạch ngang, 12 số đếm, `(1 row)`).

## 3. Sao lưu MỚI DB + filestore (điều kiện 1)

Xác định `$filestoreRoot` như `22_huong_dan_nang_cap_odoo_education.md` mục 1 (lấy `data_dir` từ `odoo.conf`, **chỉ** dòng đó; trên máy này ra `C:\Users\LENOVO\AppData\Local\OpenERP S.A.\Odoo\filestore`), rồi:
```powershell
.\scripts\backup_odoo_education.ps1 -RequireStopped -VerifyAttachments -Filestore (Join-Path $filestoreRoot 'odoo_education')   # gõ YES khi được hỏi
$backup = Get-ChildItem D:\ERP_EDUCATION_BACKUPS\odoo_education -Directory | Where-Object { $_.Name -notmatch '_FAILED$' } | Sort-Object Name | Select-Object -Last 1
$backup.FullName                                            # PHẢI là thư mục có ngày giờ VỪA TẠO (hôm nay), KHÔNG phải 2026-12-16_*
& "$pgbin\pg_restore.exe" --list "$($backup.FullName)\odoo_education.dump" | Select-Object -First 5      # in được nội dung
(Get-ChildItem "$($backup.FullName)\filestore\odoo_education" -Recurse -File).Count                      # bằng
(Get-ChildItem "$filestoreRoot\odoo_education" -Recurse -File).Count                                     # số này
Get-Content "$($backup.FullName)\backup-info.json"
```
Cả ba kiểm tra phải đạt; không đạt thì **không nâng cấp**, chỉ `Start-Service odoo-server-19.0` (mã vẫn là 2.20). Script sao lưu mới **không** chép `odoo.conf`; các thư mục sao lưu cũ có bản sao `odoo.conf` (chứa mật khẩu DB): đừng mở.

## 4. Đưa mã sang `dot-2-21` (lộ trình A)

Dịch vụ vẫn dừng. **Không** `git switch dot-2-21` (Git từ chối: `'dot-2-21' is already used by worktree at 'D:/ERP_EDUCATION_dot221'`, đã thử). `vtvl-ma-tran-quyen` là tổ tiên của `dot-2-21`, nên dùng **fast-forward** (không tạo commit merge, tự dừng nếu có gì lệch):
```powershell
cd D:\ERP_EDUCATION
git status --short                                         # không dòng ' M' / 'M '
git merge --ff-only dot-2-21
git log --oneline -1                                       # phải là mã băm đã ghi ở bước 1
Select-String -Path dev_addons\edu_hr\__manifest__.py -Pattern '"version"'      # phải in 19.0.2.21.0
git tag ma-2.21.0-nang-cap                                 # nhãn đánh dấu mã dùng cho lần nâng cấp này
```
Tệp `scripts\audit_dong_bo.sql` trong thư mục chính (bị `.gitignore` bỏ qua) sẽ được ghi đè bằng bản của nhánh: bình thường (đã thử trong thư mục tạm). **Từ đây đến hết bước 6, KHÔNG `Start-Service`** (mã 2.21 + DB 2.20: tương thích **chưa xác minh**).

## 5. Diễn tập trên bản khôi phục (không chạm `odoo_education`)

Dùng chính script đã diễn tập. Tên DB **phải** bắt đầu `edu_hr_test`; mọi lệnh chỉ đụng DB đó và thư mục filestore tên đó. Thư mục `edu_rehearsal` còn từ lần 16/12 trong `$filestoreRoot` **không liên quan**, không dùng lại tên đó.
```powershell
$env:PYTHONUTF8 = '1'
$srv = 'C:\Program Files\Odoo 19.0.20261102\server'
$py  = 'C:\Program Files\Odoo 19.0.20261102\python\python.exe'
$addons = "$srv\odoo\addons,D:\ERP_EDUCATION\custom_addons,D:\ERP_EDUCATION\dev_addons"
$db = 'edu_hr_test_dientap221'
$o  = "$env:TEMP\edu221"

# 5.1 Khôi phục bản sao lưu MỚI vào DB tạm (có kiểm SHA256, tự neutralize: tắt cron, thay máy chủ thư). Không cần mật khẩu.
& $py -I -X utf8 .\scripts\rehearse_2_21.py restore $db $backup.FullName 'D:\ERP_EDUCATION\custom_addons,D:\ERP_EDUCATION\dev_addons'
#   Phải in: SHA256 dump khớp; SHA256 N tệp filestore khớp; pg_restore --list đọc được; module edu_hr: installed 19.0.2.20.0.

# 5.2 Kiểm trước, nâng cấp, kiểm sau
& $py -I -X utf8 .\scripts\rehearse_2_21.py sql $db .\scripts\check_after_upgrade.sql "$o\dt_truoc.txt"
Push-Location $srv
& $py -X utf8 "$srv\odoo-bin" -c "$srv\odoo.conf" --addons-path="$addons" -d $db --db-filter="^$db`$" -u edu_hr --stop-after-init --http-port=8071 --gevent-port=8074 --max-cron-threads=0 --logfile="$o\dt_u1.log"
"Mã thoát: $LASTEXITCODE"                                   # phải 0
Pop-Location
Select-String -Path "$o\dt_u1.log" -Pattern ' ERROR | CRITICAL ' | Select-Object -First 10   # MONG ĐỢI không in gì (WARNING về test_addon là cũ, vô hại)
& $py -I -X utf8 .\scripts\rehearse_2_21.py sql $db .\scripts\check_after_upgrade.sql "$o\dt_sau.txt"
Compare-Object (Get-Content "$o\dt_truoc.txt" -Encoding UTF8 -TotalCount 8) (Get-Content "$o\dt_sau.txt" -Encoding UTF8 -TotalCount 8)
```
`Compare-Object` phải in **đúng một cặp dòng** [U0] khác nhau, và chỉ ở cột `chuc_vu` (23 → 24); mọi số đếm khác giữ nguyên. [U1] `edu_hr 19.0.2.21.0`; [U3] 24 chức vụ, 22 có mã QL, hai chức vụ không mã là "Chuyên viên" và "Thư ký khoa"; [U9] 0 dòng; [U10] đúng 1 dòng có `edu_hr.position_chuyen_vien`; [U11] toàn số 0; [U8] máy chủ thư **1** (do neutralize; trên `odoo_education` thật phải 0).

Tùy chọn nên làm: chạy `-u` lần hai (cùng lệnh) rồi sinh `dt_sau2.txt` bằng lệnh `sql`; `Compare-Object (Get-Content "$o\dt_sau.txt") (Get-Content "$o\dt_sau2.txt")` phải **không in gì**. Thử lần hai trên bản diễn tập (17/12): y nguyên.

Diễn tập tiếp phần dọn và nhập (nên làm; dùng các lệnh của bước 7 và bước 10 nhưng thay `odoo_education` bằng `$db` và `EDU_CLEAN_CONFIRM=$db`); script nhập tệp 29 người dùng cho DB thử:
```powershell
$env:SAMPLE_FILE = 'D:\ERP_EDUCATION\dev_addons\edu_hr\static\xls\du_lieu_minh_hoa_29.xlsx'; $env:DO_CONFIRM = '1'
Push-Location $srv
cmd /c "`"$py`" -X utf8 `"$srv\odoo-bin`" shell -c `"$srv\odoo.conf`" --addons-path=`"$addons`" -d $db --db-filter=^$db`$ --max-cron-threads=0 --logfile=`"$o\dt_nhap.log`" < D:\ERP_EDUCATION\scripts\rehearse_import_sample29.py"
Pop-Location
```
Phải in: `XEM TRƯỚC: hồ sơ 29 {'create': 29} | vai 20 {'create': 20}`; tổng tạo mới 49, lỗi 0, xung đột 0; 3 dòng vai có cảnh báo (1 loại); xác nhận: vai 20, Bổ nhiệm sinh từ vai 20, kiêm nhiệm 0, quyền phạm vi 0; nhập lại: không đổi 49.

**Dừng và KHÔNG nâng cấp thật** nếu bất kỳ mục nào lệch hoặc log có `ERROR`/`CRITICAL`: gửi log và kết quả cho Claude; để dịch vụ dừng và đưa mã về 2.20 (bước 15, phần "Đưa mã về 2.20") trước khi bật lại. Xóa bản diễn tập khi xong (xóa cả filestore, chỉ nhận tên `edu_hr_test*`):
```powershell
& $py -I -X utf8 .\scripts\drop_edu_hr_test_db.py $db
```

## 6. Nâng cấp thật (một lần duy nhất)

Chỉ làm khi bước 3 và 5 đạt **và** Thiện đồng ý cho lần này. Lệnh `-u` **ghi vào `odoo_education` thật**. Dịch vụ vẫn dừng. Mở cửa sổ PowerShell mới thì khai lại `$pgbin`, `$srv`, `$py`, `$addons` (khối đầu bước 5).
```powershell
(Get-Service odoo-server-19.0).Status                      # Stopped
git log --oneline -1                                       # vẫn đúng mã băm bước 1
$log = "D:\ERP_EDUCATION_BACKUPS\nang_cap_221_$(Get-Date -Format yyyyMMdd_HHmmss).log"
& $py -X utf8 "$srv\odoo-bin" -c "$srv\odoo.conf" --addons-path="$addons" -d odoo_education --db-filter='^odoo_education$' `
    -u edu_hr --stop-after-init --http-port=8071 --gevent-port=8074 --max-cron-threads=0 --logfile=$log
"Mã thoát: $LASTEXITCODE"                                   # phải 0
Select-String -Path $log -Pattern ' ERROR | CRITICAL ' | Select-Object -First 20     # không in gì
```
Kiểm ngay sau `-u` (**trước** khi dọn; dịch vụ vẫn dừng), rồi so [U0] với bước 2:
```powershell
$env:PGOPTIONS = '-c default_transaction_read_only=on'; $env:PGCLIENTENCODING = 'UTF8'
& "$pgbin\psql.exe" --no-password -h localhost -U odoo_education -d odoo_education -f "$env:TEMP\edu221\check_after_upgrade.sql" -o "$env:TEMP\edu221\sau_nang_cap.txt"
Remove-Item Env:PGOPTIONS
Compare-Object (Get-Content "$env:TEMP\edu221\truoc_nang_cap.txt" -Encoding UTF8 -TotalCount 4) (Get-Content "$env:TEMP\edu221\sau_nang_cap.txt" -Encoding UTF8 -TotalCount 4)
```
`Compare-Object` phải in **đúng một cặp dòng** (hai dòng 12 số đếm) khác nhau **chỉ ở cột `chuc_vu`: 23 → 24**; mọi số khác giữ nguyên. Đọc thêm `sau_nang_cap.txt`: [U1] `edu_hr 19.0.2.21.0`; [U3] 24/22; [U9] 0 dòng; [U10] 1 dòng; [U11] toàn 0.

**Không** chạy `neutralize` ở đây (chỉ dành cho bản sao). **Không** chạy `-u` lần hai trên DB thật. Có lỗi: **không** bật dịch vụ, giữ log, sang bước 15 (quay lại).

## 7. Dọn dữ liệu minh họa (cả hai lộ trình)

Lộ trình B làm bước này **thay** cho bước 4, 5, 6 (xem Phụ lục). Script chỉ in **số đếm**. Chạy **thử trước** (mặc định `dry-run`: làm đủ rồi hoàn tác):
```powershell
$env:EDU_CLEAN_MODE = 'dry-run'; $env:EDU_CLEAN_CONFIRM = ''; $env:EDU_CLEAN_RESEARCH_FORCE = ''
Push-Location $srv
cmd /c "`"$py`" -X utf8 `"$srv\odoo-bin`" shell -c `"$srv\odoo.conf`" --addons-path=`"$addons`" -d odoo_education --db-filter=^odoo_education`$ --max-cron-threads=0 --logfile=`"$env:TEMP\edu221\don_thu.log`" < D:\ERP_EDUCATION\scripts\clean_demo_data.py"
"Mã thoát: $LASTEXITCODE"
Pop-Location
```
Đọc kết quả: **mã thoát 0**, dòng cuối `CHẠY THỬ: đã hoàn tác`, **`[B15] Tự kiểm sau dọn: ĐẠT`**, và **dòng `[P1]`**: nếu `0 bản ghi, 0 dòng tổng hợp năm khóa` thì không cần FORCE. Mã thoát 4 (có NCKH đã duyệt/năm khóa mà chưa bật FORCE) nghĩa là script **chưa xóa gì** và dừng: **báo Claude/Thiện quyết định**, không tự bật FORCE. Số ở dry-run là số sẽ xóa; trên bản diễn tập (21 hồ sơ, 1 hồ sơ giữ mã 0007): vai 1, Bổ nhiệm 1, kiêm nhiệm 2, hồ sơ có mã bị xóa 19, liên hệ 19.

Chạy thật (mặc định **giữ** hồ sơ mã `0007`, mọi danh mục và tài khoản quản trị):
```powershell
$env:EDU_CLEAN_MODE = 'execute'; $env:EDU_CLEAN_CONFIRM = 'odoo_education'
Push-Location $srv
cmd /c "`"$py`" -X utf8 `"$srv\odoo-bin`" shell -c `"$srv\odoo.conf`" --addons-path=`"$addons`" -d odoo_education --db-filter=^odoo_education`$ --max-cron-threads=0 --logfile=`"$env:TEMP\edu221\don_that.log`" < D:\ERP_EDUCATION\scripts\clean_demo_data.py"
"Mã thoát: $LASTEXITCODE"                                   # phải 0; dòng cuối 'ĐÃ DỌN XONG và lưu (commit)'
Pop-Location
Remove-Item Env:EDU_CLEAN_MODE, Env:EDU_CLEAN_CONFIRM -ErrorAction SilentlyContinue
```

## 8. Kiểm sau dọn (chỉ đọc)

Kiểm độc lập với script dọn (đọc thẳng bảng), tệp `check_after_cleanup.sql` của nhánh `dot-2-21` (lộ trình B: tệp bạn vừa lấy ở Phụ lục):
```powershell
$env:PGOPTIONS = '-c default_transaction_read_only=on'; $env:PGCLIENTENCODING = 'UTF8'
& "$pgbin\psql.exe" --no-password -h localhost -U odoo_education -d odoo_education -f .\scripts\check_after_cleanup.sql -o "$env:TEMP\edu221\sau_don.txt"
Remove-Item Env:PGOPTIONS
Get-Content "$env:TEMP\edu221\sau_don.txt" -Encoding UTF8
```
Mong đợi: **[C1]** mọi số 0; **[C2]** đúng 1 hồ sơ có mã (mã `0007`); **[C3]** 0/0; **[C4]** danh mục giữ nguyên: lộ trình A **24** chức vụ, lộ trình B **23**, 56 VTVL, 5 bậc, 12 loại đơn vị, 91 đơn vị, 328 tỷ lệ, 125 biên chế; **[C5]** admin hoạt động; **[C6]** bốn tác vụ định kỳ (trên bản đã neutralize có thể có `f`: bình thường, trên `odoo_education` thật phải như trước dọn); **[C7]** 0 tin nhắn/tệp mồ côi; **[C8]** đúng 1 dòng mốc; **[C9]** thư chờ gửi 0.

## 9. Kiểm lần cuối rồi bật dịch vụ

Chạy lại kiểm chỉ đọc (sau dọn, nên [U0] **khác** bước 2 vì hồ sơ đã bị xóa: đừng so [U0] ở đây) và đọc: [U1] `edu_hr 19.0.2.21.0`, [U3] 24/22, [U9] 0 dòng, [U10] đúng 1 dòng, [U11] toàn 0, [U7] bốn cron `t`, [U8] máy chủ thư **0**:
```powershell
$env:PGOPTIONS = '-c default_transaction_read_only=on'; $env:PGCLIENTENCODING = 'UTF8'
& "$pgbin\psql.exe" --no-password -h localhost -U odoo_education -d odoo_education -f "$env:TEMP\edu221\check_after_upgrade.sql" -o "$env:TEMP\edu221\sau_don.txt"
Remove-Item Env:PGOPTIONS
Get-Content "$env:TEMP\edu221\sau_don.txt" -Encoding UTF8
```
Bật lại và kiểm:
```powershell
# [ADMIN] BẬT LẠI HỆ THỐNG
Start-Service odoo-server-19.0
Start-Sleep -Seconds 20; (Get-Service odoo-server-19.0).Status                        # Running
curl.exe -s -o NUL -w "%{http_code}`n" http://localhost:8069/web/login                 # 200
Select-String -Path 'C:\Program Files\Odoo 19.0.20261102\server\odoo.log' -Pattern ' ERROR | CRITICAL ' | Select-Object -Last 10   # không có dòng MỚI sau giờ khởi động
Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue
```
Đăng nhập `admin`, nhấn **Ctrl+F5** một lần. Kiểm nhanh: **Nhân sự trường → Danh mục → Chức vụ** có **24** dòng (lộ trình A); **Nhân sự trường → Ma trận phân quyền** mở được; **Nhập dữ liệu → 2. Nhập nhân sự → Tải file mẫu** tải được tệp có **4 sheet** ("Nhân sự", "Vai và kiêm nhiệm", "Hướng dẫn", "Danh mục VTVL").

## 10. Nhập tệp minh họa 29 người trên giao diện (lộ trình A)

Điều kiện: bước 6 đến 9 đạt; **danh mục đơn vị đã có** các mã `BGH`, `KHOA-KT`, `P-QHDN`, `BM-KT-QTKD`, `BM-KT-KTTC`, `BM-KT-TMDT`, `BM-KT-LOGISTICS`, `BM-KT-KDQT`, `BM-KT-QTNH` (trên bản sao lưu 16/12 đã có đủ: 91 đơn vị từ `Danhmucdonvi.xlsx`; nếu thiếu thì nhập đơn vị trước, `20_huong_dan_nhap_du_lieu_giao_dien.md` mục A). Tệp: `D:\ERP_EDUCATION\dev_addons\edu_hr\static\xls\du_lieu_minh_hoa_29.xlsx` (bản sao y hệt ở `D:\ERP_EDUCATION\documentation\edu_hr\mau\`).

1. **Nhân sự trường → Nhập dữ liệu → 2. Nhập nhân sự**, chọn tệp, **Xem trước**.
2. **Mong đợi (đã đo bằng mã trên bản diễn tập, chưa mở bằng trình duyệt):** tổng **Tạo mới 49 = 29 hồ sơ + 20 vai**; Cập nhật 0; Không đổi 0; **Lỗi 0**; **Xung đột 0**. Ba dòng vai của **BGH002, BGH003, BGH004** có **cùng một cảnh báo** "hơn 2 Phó Hiệu trưởng (khuyến nghị tối đa 2)" — **chấp nhận, không chặn**. Sheet hồ sơ có thể có thông báo **"Sẽ tạo mới danh mục/chức danh …"** (học hàm, chức danh): là **thông báo**, không phải lỗi; đọc theo `20_...md` mục B4 rồi quyết định.
3. Số liệu khác (đặc biệt Lỗi ≠ 0 hoặc Xung đột ≠ 0): **DỪNG, không bấm Xác nhận**, báo Claude.
4. **Xác nhận lưu**. Mong đợi: "Đã lưu" = số dòng hợp lệ; "Lưu thất bại" = 0.
5. Nhập lại cùng tệp (Xem trước): **Không đổi 49**, Tạo mới 0.

Bảng vai (A', đã chốt): Bộ môn QTKD Trưởng KT007/Phó KT013; KTTC Trưởng KT008/Phó KT014; LOGISTICS Trưởng KT010/Phó KT004; KDQT Trưởng KT011; QTNH Trưởng KT006; TMDT Trưởng KT009. KHOA-KT: KT001 Trưởng, KT002 Phó, KT003 Phó, KT016 Thư ký khoa. P-QHDN: QHDN001 Trưởng, QHDN002 Phó, KT002 Phó. BGH: BGH001 Hiệu trưởng, BGH002–004 Phó Hiệu trưởng.

## 11. Kiểm trên giao diện (sau khi lưu)

- **Nhân sự trường → Ma trận phân quyền:** chỉ hiện hồ sơ **có mã nhân sự**; hai cột Giảng viên/Chuyên viên **chỉ đọc**; chip vai khớp bảng vai trên; KT002 có **hai** chip (Phó khoa KHOA-KT và Phó phòng P-QHDN).
- **Sơ đồ tổ chức:** người giữ vai hiện ở **đơn vị giữ chức** (Phó phòng QHDN hiện ở P-QHDN dù đơn vị chính của KT002 là khoa); người không giữ vai xếp theo Loại nhân sự (Giảng viên/Chuyên viên).
- **Vai trò nhân sự:** 20 dòng, nguồn "import"; mỗi dòng có Bổ nhiệm chỉ đọc tương ứng (**Quá trình công tác → Bổ nhiệm**: 20 dòng).
- Quyền theo phạm vi **chưa có** (chưa tài khoản nào): sinh khi người đó có tài khoản (bước 13).

## 12. Kiểm đồng bộ sau nhập (chỉ đọc)

```powershell
$env:PGOPTIONS = '-c default_transaction_read_only=on'; $env:PGCLIENTENCODING = 'UTF8'
& "$pgbin\psql.exe" --no-password -h localhost -U odoo_education -d odoo_education -f .\scripts\audit_dong_bo.sql -o "$env:TEMP\edu221\audit_sau.txt"
Remove-Item Env:PGOPTIONS
Get-Content "$env:TEMP\edu221\audit_sau.txt" -Encoding UTF8 | Select-Object -First 14
```
Mong đợi (đo trên bản diễn tập sau nhập): **[S0]** `vai_tro_dang_luu` **20**, `bo_nhiem` **20**, `bo_nhiem_sinh_tu_vai` **20**, `nguoi_co_vai_hieu_luc` **19** (KT002 giữ hai vai), `kiem_nhiem` 0, `quyen_pham_vi_dang_dung` 0, `ho_so_co_vtvl` 29; **[A1]** `(0 dòng)`; [A1b], [A2], [B1] cũng 0 dòng.

## 13. Cấp tài khoản demo (tùy chọn, `chưa xác minh trên giao diện thật`)

Gợi ý dùng năm hồ sơ: **KT001** (Trưởng khoa), **BGH001** (Hiệu trưởng), **KT008** (Trưởng bộ môn KTTC), **KT005** (giảng viên thường), **QHDN003** (chuyên viên thường). Làm theo `20_huong_dan_nhap_du_lieu_giao_dien.md` mục C. Email trong tệp là `@example.com` (giả), `odoo_education` không có máy chủ thư ([U8] = 0) nên **không gửi được thư mời**: không dùng mật khẩu đặt tay nào ghi vào tài liệu; nếu cần đăng nhập thử, hỏi Claude cách đặt mật khẩu tạm an toàn. Khi tài khoản được cấp, quyền phạm vi của KT001, BGH001, KT008 sinh theo vai (tài khoản quản trị bị "tạm treo" quyền phạm vi: quy tắc có sẵn).

## 14. Ghi sổ

Sau khi đạt, ghi vào `STATUS.md`: giờ dừng/bật dịch vụ, mã băm commit, tên thư mục sao lưu, kết quả [U0]–[U11], [C1]–[C9], [S0]/[A1]. Giữ nguyên thư mục sao lưu (và bản sao lưu 16/12) cho đến khi bạn yêu cầu xóa.

## 15. Quay lại (rollback)

Dùng khi bước 6 báo lỗi, bước 7/8 kiểm không đạt, hoặc bước 9 không đạt. Dịch vụ phải **dừng**. Luôn dùng **bản sao lưu mới ở bước 3**; làm đúng như `22_huong_dan_nang_cap_odoo_education.md` mục 8 (Quay lại) (đổi tên DB hỏng thành `odoo_education_failed_<ngày>`, đổi tên filestore, `createdb`, `pg_restore`, `robocopy`; **không xóa** gì), với `$backup` là thư mục bước 3; kiểm bằng `check_after_upgrade.sql` ra `edu_hr 19.0.2.20.0`, [U0] bằng `truoc_nang_cap.txt`.

**Đưa mã về 2.20** (lộ trình A, trước khi bật lại dịch vụ). Thẻ `ma-2.20.0-truoc-nang-cap` (commit `32eda561`) có mã `dev_addons` **giống hệt** mã 2.20 hiện chạy (đã kiểm `git diff` rỗng giữa `32eda561` và `37d6a2e5` ở `dev_addons`):
```powershell
cd D:\ERP_EDUCATION
git status --short                                         # không dòng ' M' / 'M '
git switch --detach ma-2.20.0-truoc-nang-cap               # chỉ đổi thư mục làm việc, không xóa commit nào (ĐỪNG commit ở trạng thái này)
Select-String -Path dev_addons\edu_hr\__manifest__.py -Pattern '"version"'      # phải in 19.0.2.20.0
```
Sau bước 4 nhánh `vtvl-ma-tran-quyen` đã trỏ tới mã 2.21, nên muốn **quay lại mã mới** sau khi sửa lỗi (trước khi nâng cấp lại): dừng dịch vụ, `git switch vtvl-ma-tran-quyen`, kiểm manifest in `19.0.2.21.0`. Chỉ sau khi DB và mã **khớp phiên bản** mới `Start-Service odoo-server-19.0`.

## Phụ lục. Lộ trình B (giữ 2.20, chỉ dọn)

Làm các bước 1–3 như trên (bước 1 vẫn lấy tệp kiểm từ nhánh `dot-2-21` bằng `git show`; **không đổi mã**), **bỏ bước 4, 5, 6**, rồi:
```powershell
cd D:\ERP_EDUCATION
git status --short                                        # không dòng ' M' / 'M '
git checkout dot-2-21 -- scripts/clean_demo_data.py scripts/check_after_cleanup.sql     # chỉ lấy HAI tệp script; mã module vẫn 2.20.0
Select-String -Path dev_addons\edu_hr\__manifest__.py -Pattern '"version"'              # vẫn 19.0.2.20.0
```
(Hai tệp trở thành "đã thêm, chưa commit": bình thường, không ảnh hưởng mã chạy.) Làm tiếp **bước 7** (dọn) và **bước 8** (kiểm [C1]–[C9] với **23** chức vụ), rồi bước 8 và 9 như trên (kiểm [U1] ra `19.0.2.20.0`, [U3] ra 23 chức vụ, [U10] 0 dòng), `Start-Service` và kiểm HTTP 200. Không có nhập tệp 29 người (mã 2.20 chưa có sheet "Vai và kiêm nhiệm"); nhập hồ sơ thủ công hoặc nâng cấp lên 2.21 sau.

## Đã thử gì, chưa thể thử gì (17/12/2026, chỉ trên DB tạm `edu_hr_test_*`, đã xóa)

**Đã thử (kết quả thật), trên bản khôi phục của bản sao lưu `2026-12-16_191549` (`edu_hr 19.0.2.20.0`, 21 hồ sơ, 91 đơn vị, 23 chức vụ, 501 tệp filestore):**

| # | Việc | Kết quả |
|---|---|---|
| 1 | `rehearse_2_21.py restore`: SHA256 dump và 501 tệp filestore, `pg_restore --list` (14478 mục), `restore_db` + neutralize, chép filestore | Đạt, 37 giây |
| 2 | `check_after_upgrade.sql` **trước** `-u` trên bản 2.20 | Chạy sạch; [U10] 0 dòng; [U3] 23 chức vụ |
| 3 | Lỗi tìm thấy nhờ chạy bằng `psql` thật: dấu huyền trong dòng `\echo` của [U10]/[U11] bị hiểu là lệnh shell | Đã sửa; thêm test chặn dấu huyền trong `\echo` (`tests/test_scope_migration.py`) |
| 4 | `-u edu_hr` với mã 2.21 (bốn module cài), cổng 8071/8074, `--max-cron-threads=0` | Mã thoát 0, **0 dòng ERROR/CRITICAL**, **18 giây** |
| 5 | `check_after_upgrade.sql` sau `-u` | [U0] chỉ khác `chuc_vu` 23→24; [U1] 2.21.0; [U3] 24/22 (hai chức vụ không mã: "Chuyên viên", "Thư ký khoa"); [U9] 0; [U10] 1 dòng; [U11] 0 |
| 6 | `-u` lần hai | Toàn bộ kết quả kiểm **y nguyên** |
| 7 | `clean_demo_data.py` dry-run rồi execute (`EDU_CLEAN_CONFIRM` = tên DB), `[P1]` = 0 | Mã thoát 0, `[B15] ĐẠT`; [C1]–[C9] đạt; 24 chức vụ; còn 1 hồ sơ có mã + 1 hồ sơ không mã (admin) |
| 8 | Nhập tệp 29 người qua wizard (ORM): xem trước, xác nhận, nhập lại | 29 hồ sơ + 20 vai Tạo mới (tổng 49), 0 lỗi/xung đột, 3 dòng cảnh báo (1 loại); lưu: 20 vai, 20 Bổ nhiệm sinh từ vai, 0 kiêm nhiệm, 0 quyền phạm vi; nhập lại **49 Không đổi** |
| 9 | `audit_dong_bo.sql` sau nhập | [S0] 20 vai/20 Bổ nhiệm/19 người có vai/29 hồ sơ có VTVL; **[A1] 0 dòng**; [A2], [A3], [A4], [B1], [B2] 0 dòng |
| 10 | Lộ trình B: mã 2.20 (không `-u`), dọn bằng script lấy từ nhánh `dot-2-21` | Mã thoát 0, `[B15] ĐẠT`, [C1]–[C9] đạt, **23** chức vụ, `edu_hr` vẫn 2.20.0 |
| 11 | `git merge --ff-only dot-2-21` và `git checkout dot-2-21 -- <hai tệp>` trong **thư mục tạm** (từ `37d6a2e5`), có tệp `audit_dong_bo.sql` bị ignore sẵn | Chạy được; tệp ignore bị ghi đè êm; mã vẫn 2.20 sau `checkout` hai tệp |
| 12 | Chạy lại toàn bộ chuỗi 4 + 7 + 8 từ một bản khôi phục mới bằng `rehearse_import_sample29.py` | Cùng kết quả |
| 13 | Hồi quy đầy đủ `run_edu_hr_tests.ps1 -Bridge -Modules edu_hr_research,edu_hr_kpi` + `-Tags edu_hr_perf` | **1602 test 0 lỗi** (1090 giây) và **4 test hiệu năng 0 lỗi** (387 giây) |

**Chưa thể thử (và vì sao):**
- **Mọi thứ trên `odoo_education`**: cấm theo quy tắc. Số liệu bản diễn tập là của chính bản sao lưu, nhưng `odoo_education` có thể đã khác nếu có ai nhập thêm sau bản sao lưu.
- **`backup_odoo_education.ps1`, `Stop-Service`, `Start-Service`, kiểm HTTP 200**: cần quyền quản trị và/hoặc đọc `odoo_education`.
- **`psql` với `pgpass` trên `odoo_education`**: bản diễn tập chạy `psql` bằng thông tin đăng nhập lấy từ cấu hình Odoo, không phải `pgpass` của bạn; hai cách cùng chạy các tệp `.sql`, nhưng đường `pgpass` chưa thử lần này (đã dùng được ngày 16/12).
- **Giao diện bằng trình duyệt**: nhập tệp 29 người, Ma trận, sơ đồ tổ chức, tải file mẫu 4 sheet đã được test tự động (`test_import_sample29.py`, `test_import_roles*.py`, `test_chart_roles.py`, ...) và chạy qua wizard bằng ORM, nhưng **chưa mở bằng trình duyệt trên bản nâng cấp**. Số "Tạo mới 49" lấy từ các ô đếm của wizard (`count_create`); chưa xác minh hình dạng màn hình.
- **Cấp tài khoản và quyền phạm vi thật** (mục 13): chưa thử trên DB có dữ liệu thật.
- **Mã 2.21 chạy trên DB 2.20 khi chưa `-u`**: chưa xác minh (vì vậy cấm `Start-Service` giữa bước 4 và 6).
- **Quay lại (mục 8)** trên `odoo_education`: chưa thử đổi tên DB thật; chỉ thử khôi phục từ bản sao lưu vào DB tạm (bước 1 trên).
- **Thời gian thật** khi có dữ liệu lớn hơn: bản diễn tập nhỏ (21 hồ sơ).
