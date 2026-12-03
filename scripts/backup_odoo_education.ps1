# Sao lưu odoo_education TRƯỚC KHI nâng cấp module (CLAUDE.md §2.3, điều kiện 1): database + filestore.
#
# Cách dùng (PowerShell, ở thư mục gốc dự án), CHỈ khi không có người dùng nào khác đang đăng nhập:
#   .\scripts\backup_odoo_education.ps1 -DryRun          # kiểm tra công cụ, xác thực, dịch vụ; KHÔNG sao lưu
#   .\scripts\backup_odoo_education.ps1                  # sao lưu thật (hỏi xác nhận)
#   .\scripts\backup_odoo_education.ps1 -RequireStopped -VerifyAttachments -Yes
#
# Kết quả: <OutRoot>\<yyyy-MM-dd_HHmmss>\ gồm odoo_education.dump (pg_dump -Fc), dump-toc.txt
# (pg_restore --list), filestore\<db>\, SHA256SUMS.txt, backup-info.json. Cùng bố cục các bản cũ.
#
# Xác thực: dùng --no-password. Script KHÔNG đọc, nhận hay in mật khẩu và KHÔNG sao chép odoo.conf.
# Hãy dùng pgpass.conf (%APPDATA%\postgresql\pgpass.conf) hoặc $env:PGPASSWORD trong phiên của bạn.
# Lưu ý: pgpass khớp theo CHỮ: host phải đúng là "localhost" và tên DB phải đúng "odoo_education".
#
# Script KHÔNG dừng/khởi động Odoo và KHÔNG nâng cấp. Dừng dịch vụ là bước riêng cần bạn đồng ý (§2.3.3).
# Chỉ đọc từ DB và filestore nguồn; mọi thứ được ghi vào thư mục sao lưu mới.
[CmdletBinding()]
param(
    [string]$PgUser = 'odoo_education',
    [string]$PgHost = 'localhost',
    [int]$PgPort = 5432,
    [string]$Database = 'odoo_education',
    [string]$OutRoot = 'D:\ERP_EDUCATION_BACKUPS\odoo_education',
    [string]$Filestore = (Join-Path $env:LOCALAPPDATA 'OpenERP S.A.\Odoo\filestore\odoo_education'),
    [string]$PgBin = 'C:\Program Files\Odoo 19.0.20261102\PostgreSQL\bin',
    [string]$OdooService = 'odoo-server-19.0',
    [int]$SessionWindowMinutes = 30,
    [switch]$RequireStopped,     # thất bại nếu dịch vụ Odoo còn chạy
    [switch]$VerifyAttachments,  # kiểm mọi store_fname trong ir_attachment đều có trong bản sao filestore
    [switch]$DryRun,             # chỉ kiểm tra điều kiện, không tạo thư mục, không dump, không sao chép
    [switch]$Yes                 # bỏ qua câu hỏi xác nhận
)
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'

$pgDump    = Join-Path $PgBin 'pg_dump.exe'
$pgRestore = Join-Path $PgBin 'pg_restore.exe'
$psql      = Join-Path $PgBin 'psql.exe'
$script:BackupDir = $null

function Stop-Backup([string]$Reason, [int]$Code = 1) {
    Write-Host ''
    Write-Host ("FAIL: {0}" -f $Reason) -ForegroundColor Red
    if ($script:BackupDir -and (Test-Path -LiteralPath $script:BackupDir)) {
        $failed = $script:BackupDir + '_FAILED'
        try {
            Move-Item -LiteralPath $script:BackupDir -Destination $failed -Force
            Write-Host ("Thư mục dở dang đã đổi tên (KHÔNG dùng làm bản sao lưu): {0}" -f $failed) -ForegroundColor Yellow
        } catch { Write-Host ("Không đổi tên được thư mục dở dang: {0}" -f $script:BackupDir) -ForegroundColor Yellow }
    }
    exit $Code
}

# Chạy lệnh gốc (psql, pg_dump...) mà không để stderr của chúng biến thành lỗi chết trong PowerShell 5.1.
function Invoke-Native([scriptblock]$Block) {
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $out = & $Block 2>&1
        $code = $LASTEXITCODE
    } finally { $ErrorActionPreference = $prev }
    return [pscustomobject]@{ Code = $code; Output = @($out | ForEach-Object { "$_" }) }
}

Write-Host '=============================================================='
Write-Host ' SAO LƯU odoo_education (database + filestore)'
Write-Host ' NHẮC: chỉ chạy khi KHÔNG có phiên đăng nhập nào khác.'
Write-Host '       Hãy báo mọi người đóng phiên, hoặc dừng dịch vụ Odoo trước'
Write-Host '       (dừng dịch vụ cần bạn đồng ý theo CLAUDE.md §2.3.3).'
Write-Host '=============================================================='
if ($DryRun) { Write-Host '[DryRun] Chỉ kiểm tra, không sao lưu.' -ForegroundColor Cyan }

# 1) Công cụ và nguồn
foreach ($tool in @($pgDump, $pgRestore, $psql)) {
    if (-not (Test-Path -LiteralPath $tool)) { Stop-Backup ("Không thấy công cụ: {0}" -f $tool) 2 }
}
if (-not (Test-Path -LiteralPath $Filestore -PathType Container)) { Stop-Backup ("Không thấy filestore nguồn: {0}" -f $Filestore) 2 }
if ((Split-Path -Leaf $Filestore) -ne $Database) { Stop-Backup ("Thư mục filestore phải mang tên DB '{0}': {1}" -f $Database, $Filestore) 2 }
Write-Host ("pg_dump: {0}" -f (& $pgDump --version))

# 2) Xác thực (không hỏi mật khẩu)
$auth = Invoke-Native { & $psql --no-password -h $PgHost -p $PgPort -U $PgUser -d $Database -Atc 'select 1' }
if ($auth.Code -ne 0 -or (($auth.Output -join '').Trim() -ne '1')) {
    Write-Host ("psql: {0}" -f (($auth.Output -join ' ') -replace '\s+', ' ')) -ForegroundColor Yellow
    Stop-Backup ("Chưa xác thực được với PostgreSQL ({0}@{1}:{2}/{3}). Hãy đặt pgpass.conf hoặc `$env:PGPASSWORD trong phiên của bạn (host phải đúng chữ '{1}', DB đúng '{3}') rồi chạy lại. Script không bao giờ hỏi hay đọc mật khẩu." -f $PgUser, $PgHost, $PgPort, $Database) 3
}
Write-Host ("Xác thực PostgreSQL: OK ({0}@{1}:{2}/{3})" -f $PgUser, $PgHost, $PgPort, $Database)

# 3) Dịch vụ và phiên đang hoạt động (cảnh báo)
$serviceRunning = $false
$svc = Get-Service -Name $OdooService -ErrorAction SilentlyContinue
if ($svc) { $serviceRunning = ($svc.Status -eq 'Running') }
if ($serviceRunning) {
    Write-Host ("CẢNH BÁO: dịch vụ '{0}' đang chạy: filestore có thể đổi giữa lúc dump và lúc sao chép." -f $OdooService) -ForegroundColor Yellow
    if ($RequireStopped) { Stop-Backup ("Dịch vụ '{0}' còn chạy và đã chỉ định -RequireStopped." -f $OdooService) 4 }
} elseif ($svc) {
    Write-Host ("Dịch vụ '{0}': đã dừng." -f $OdooService)
} else {
    Write-Host ("Không tìm thấy dịch vụ '{0}' (bỏ qua kiểm tra)." -f $OdooService) -ForegroundColor Yellow
}
$sessionsDir = Join-Path (Split-Path -Parent (Split-Path -Parent $Filestore)) 'sessions'
if (Test-Path -LiteralPath $sessionsDir -PathType Container) {
    $since = (Get-Date).AddMinutes(-$SessionWindowMinutes)
    $recent = @(Get-ChildItem -LiteralPath $sessionsDir -Recurse -File -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -gt $since }).Count
    if ($recent -gt 0) {
        Write-Host ("CẢNH BÁO: có {0} tệp phiên được ghi trong {1} phút gần đây (ước lượng, có thể có người đang đăng nhập)." -f $recent, $SessionWindowMinutes) -ForegroundColor Yellow
    } else {
        Write-Host ("Không thấy phiên nào hoạt động trong {0} phút gần đây (ước lượng)." -f $SessionWindowMinutes)
    }
}

if ($DryRun) { Write-Host ''; Write-Host 'OK (DryRun): các điều kiện đã kiểm tra; chưa sao lưu gì.' -ForegroundColor Green; exit 0 }

if (-not $Yes) {
    $answer = Read-Host 'Không có phiên đăng nhập nào khác và bạn đã đồng ý sao lưu/nâng cấp? Gõ YES để tiếp tục'
    if ($answer -cne 'YES') { Stop-Backup 'Bạn chưa xác nhận (cần gõ đúng YES).' 5 }
}

# 4) Thư mục sao lưu mới
if (-not (Test-Path -LiteralPath $OutRoot)) { New-Item -ItemType Directory -Force -Path $OutRoot | Out-Null }
$stamp = Get-Date -Format 'yyyy-MM-dd_HHmmss'
$dir = Join-Path $OutRoot $stamp
if ((Test-Path -LiteralPath $dir) -or (Test-Path -LiteralPath ($dir + '_FAILED'))) { Stop-Backup ("Thư mục sao lưu đã tồn tại: {0}" -f $dir) 6 }
New-Item -ItemType Directory -Path $dir | Out-Null
$script:BackupDir = $dir
$dump = Join-Path $dir ($Database + '.dump')
$toc  = Join-Path $dir 'dump-toc.txt'
$fsDest = Join-Path $dir ('filestore\' + $Database)
Write-Host ("Thư mục sao lưu mới: {0}" -f $dir)

# 5) pg_dump -Fc
Write-Host 'pg_dump -Fc ...'
$r = Invoke-Native { & $pgDump --no-password -h $PgHost -p $PgPort -U $PgUser -Fc -f $dump $Database }
if ($r.Code -ne 0) { Stop-Backup ("pg_dump thất bại (mã {0}): {1}" -f $r.Code, (($r.Output -join ' ') -replace '\s+', ' ')) 7 }
$dumpSize = (Get-Item -LiteralPath $dump).Length
if ($dumpSize -le 0) { Stop-Backup 'File dump rỗng.' 7 }
Write-Host ("  dump: {0:N0} byte" -f $dumpSize)

# 6) pg_restore --list (chỉ đọc file dump, không kết nối DB)
Write-Host 'pg_restore --list ...'
$r = Invoke-Native { & $pgRestore --list -f $toc $dump }
if ($r.Code -ne 0) { Stop-Backup ("pg_restore --list thất bại (mã {0}): {1}" -f $r.Code, (($r.Output -join ' ') -replace '\s+', ' ')) 8 }
$tocText = Get-Content -LiteralPath $toc -Raw
$tocEntries = ([regex]::Matches($tocText, '(?m)^\d+;')).Count
foreach ($needle in @('TABLE public hr_employee ', 'TABLE public res_users ', 'TABLE public ir_attachment ')) {
    if (-not $tocText.Contains($needle)) { Stop-Backup ("dump-toc.txt thiếu mục bắt buộc: {0}" -f $needle.Trim()) 8 }
}
Write-Host ("  danh mục dump: {0:N0} mục, có các bảng bắt buộc" -f $tocEntries)

# 7) Sao chép filestore (robocopy /E: không /MIR, không /MOV, không /PURGE: nguồn không bị thay đổi)
Write-Host 'Sao chép filestore ...'
$srcFull = (Resolve-Path -LiteralPath $Filestore).Path
$dstParent = Split-Path -Parent $fsDest
New-Item -ItemType Directory -Force -Path $dstParent | Out-Null
if ($fsDest -notlike ($dir + '\*')) { Stop-Backup 'Đường dẫn đích filestore nằm ngoài thư mục sao lưu mới (dừng để an toàn).' 9 }
$r = Invoke-Native { & robocopy $srcFull $fsDest /E /COPY:DAT /R:1 /W:1 /NFL /NDL /NJH /NJS /NP }
if ($r.Code -ge 8) { Stop-Backup ("robocopy thất bại (mã {0})." -f $r.Code) 9 }
$srcFiles = @(Get-ChildItem -LiteralPath $srcFull -Recurse -File)
$dstFiles = @(Get-ChildItem -LiteralPath $fsDest -Recurse -File)
Write-Host ("  filestore: nguồn {0} tệp, bản sao {1} tệp" -f $srcFiles.Count, $dstFiles.Count)
if ($srcFiles.Count -ne $dstFiles.Count) {
    Stop-Backup ("Số tệp filestore không khớp: nguồn {0}, bản sao {1} (filestore có thể đã đổi trong lúc sao chép; hãy dừng dịch vụ rồi chạy lại)." -f $srcFiles.Count, $dstFiles.Count) 9
}

# 8) Đối chiếu checksum từng tệp filestore: nguồn so với bản sao
Write-Host 'Đối chiếu checksum filestore ...'
# Lấy gốc từ Get-Item (cùng dạng chuẩn hóa với FullName của tệp con). Resolve-Path giữ dấu chấm cuối
# của thư mục "OpenERP S.A." còn FullName thì cắt nó: dùng $srcFull làm gốc sẽ lệch 1 ký tự và báo
# mọi tệp là "thiếu" (lỗi gặp ở lần chạy thật đầu tiên, 03/12/2026).
$srcLen = (Get-Item -LiteralPath $srcFull).FullName.TrimEnd('\').Length + 1
$mismatch = 0
foreach ($f in $srcFiles) {
    $rel = $f.FullName.Substring($srcLen)
    $copy = Join-Path $fsDest $rel
    if (-not (Test-Path -LiteralPath $copy)) { $mismatch++; continue }
    if ((Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath $copy -Algorithm SHA256).Hash) { $mismatch++ }
}
if ($mismatch -gt 0) { Stop-Backup ("{0} tệp filestore thiếu hoặc khác checksum giữa nguồn và bản sao." -f $mismatch) 10 }
Write-Host ("  {0} tệp: checksum khớp" -f $srcFiles.Count)

# 9) Tùy chọn: mọi tệp được ir_attachment tham chiếu phải có trong bản sao
$refTotal = $null; $refFiles = $null
if ($VerifyAttachments) {
    Write-Host 'Kiểm tra tham chiếu ir_attachment (SELECT chỉ đọc) ...'
    $r = Invoke-Native { & $psql --no-password -h $PgHost -p $PgPort -U $PgUser -d $Database -Atc "select distinct store_fname from ir_attachment where store_fname is not null" }
    if ($r.Code -ne 0) { Stop-Backup 'Không đọc được danh sách store_fname từ ir_attachment.' 11 }
    $names = @($r.Output | Where-Object { $_ })
    $r = Invoke-Native { & $psql --no-password -h $PgHost -p $PgPort -U $PgUser -d $Database -Atc "select count(*) from ir_attachment where store_fname is not null" }
    if ($r.Code -ne 0) { Stop-Backup 'Không đếm được tham chiếu ir_attachment.' 11 }
    $refTotal = [int](($r.Output -join '').Trim()); $refFiles = $names.Count
    $missing = @($names | Where-Object { -not (Test-Path -LiteralPath (Join-Path $fsDest ($_ -replace '/', '\'))) })
    if ($missing.Count -gt 0) { Stop-Backup ("{0} tệp được ir_attachment tham chiếu nhưng không có trong bản sao filestore." -f $missing.Count) 11 }
    Write-Host ("  {0} tham chiếu, {1} tệp khác nhau: đều có trong bản sao" -f $refTotal, $refFiles)
}

# 10) backup-info.json (không chứa mật khẩu, không sao chép odoo.conf)
$info = [ordered]@{
    timestamp                 = (Get-Date).ToString('o')
    target                    = $Database
    pg_dump_version           = (& $pgDump --version)
    dump_file                 = ($Database + '.dump')
    dump_bytes                = $dumpSize
    dump_toc_entries          = $tocEntries
    filestore_source          = $srcFull
    filestore_files           = $srcFiles.Count
    filestore_checksum_match  = $true
    attachment_reference_count = $refTotal
    distinct_referenced_files = $refFiles
    odoo_service              = $OdooService
    odoo_service_running      = $serviceRunning
    restore_rehearsal         = $false
    odoo_conf_copied          = $false
}
$info | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $dir 'backup-info.json') -Encoding UTF8

# 11) SHA256SUMS.txt cho toàn bộ tệp trong thư mục sao lưu (trừ chính nó)
Write-Host 'Ghi SHA256SUMS.txt ...'
$sumPath = Join-Path $dir 'SHA256SUMS.txt'
$dirLen = $dir.TrimEnd('\').Length + 1
$lines = foreach ($f in (Get-ChildItem -LiteralPath $dir -Recurse -File | Where-Object { $_.FullName -ne $sumPath })) {
    '{0}  {1}' -f (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash.ToLower(), ($f.FullName.Substring($dirLen) -replace '\\', '/')
}
$lines | Set-Content -LiteralPath $sumPath -Encoding ASCII

Write-Host ''
Write-Host ("OK: sao lưu hoàn tất và đã kiểm tra: {0}" -f $dir) -ForegroundColor Green
Write-Host '    (pg_restore --list thành công; filestore khớp số tệp và checksum; chưa diễn tập khôi phục)'
exit 0
