# Dựng DB `odoo_education` SẠCH (kế hoạch làm sạch, doc 16 mục 10). KHÔNG chạy cho tới khi Thiện đã sao lưu, báo giờ dừng dịch vụ và đồng ý riêng.
# Thứ tự cài khớp build_clean_test_db.ps1 (đã diễn tập): 1 edu_hr  2 OpenEduCat (13 module)  3 edu_hr_openeducat  4 edu_hr_research  5 edu_hr_kpi,
# rồi 6 gỡ partner_autocomplete (không module nào phụ thuộc; lý do ở doc 16 mục 10) và 7 đặt mật khẩu quản trị mạnh (nhập lúc chạy).
#
# CHỐT CHẶN (đều phải đạt, kiểm trước khi làm bất cứ điều gì):
#   - tên DB chỉ được là `odoo_education` (kèm -Real) hoặc `edu_hr_test*` (không kèm -Real); không tên nào khác;
#   - -Real chỉ dùng cho đúng `odoo_education`;
#   - DB cùng tên đã tồn tại  -> TỪ CHỐI (không bao giờ ghi đè, không bao giờ xóa DB; script không có lệnh xóa);
#   - thư mục filestore cùng tên đã tồn tại -> TỪ CHỐI (phải đổi tên bản cũ trước, theo doc 16 mục 10 B3-B4);
#   - -Real: dịch vụ `odoo-server-19.0` phải đang Stopped;
#   - -Real: Thiện phải GÕ đúng cụm xác nhận (không có tham số bỏ qua; môi trường không tương tác thì tự thất bại).
# Dùng:
#   .\scripts\build_odoo_education.ps1 -SelfTest                  # thử logic chốt chặn bằng tên giả, KHÔNG chạm DB nào
#   .\scripts\build_odoo_education.ps1 -Real -DryRun              # kiểm các chốt chặn thật (chỉ đọc), in kế hoạch, không dựng gì
#   .\scripts\build_odoo_education.ps1 -Real                      # dựng thật (chỉ khi đã duyệt)
#   .\scripts\build_odoo_education.ps1 -Database edu_hr_test_x    # diễn tập trên DB thử (không cần xác nhận gõ)
# Không sửa odoo.conf. Không đọc/in mật khẩu: mật khẩu quản trị nhập lúc chạy (SecureString), đi qua biến môi trường của tiến trình con rồi xóa.
param(
    [string]$Database = 'odoo_education',
    [switch]$Real,
    [switch]$DryRun,
    [switch]$SelfTest
)
$ErrorActionPreference = 'Continue'
$env:PYTHONUTF8 = '1'
$srv = 'C:\Program Files\Odoo 19.0.20261102\server'
$py  = 'C:\Program Files\Odoo 19.0.20261102\python\python.exe'
$tools = Join-Path $PSScriptRoot 'real_db_tools.py'
$ServiceName = 'odoo-server-19.0'
$ConfirmPhrase = 'DUNG odoo_education SACH'

function Test-BuildGuard {
    param([string]$Name, [bool]$IsReal, [bool]$DbExists, [bool]$FilestoreExists, [bool]$ServiceStopped)
    # Trả về chuỗi lý do từ chối, hoặc '' nếu được phép. -cmatch: phân biệt hoa/thường.
    if ($Name -cnotmatch '^(odoo_education|edu_hr_test[A-Za-z0-9_]*)$') { return "tên DB '$Name' không được phép" }
    if ($Name -ceq 'odoo_education' -and -not $IsReal) { return 'odoo_education cần tham số -Real' }
    if ($IsReal -and $Name -cne 'odoo_education') { return '-Real chỉ dùng cho đúng odoo_education' }
    if ($DbExists) { return "DB '$Name' đã tồn tại (không ghi đè, không xóa; đổi tên bản cũ trước)" }
    if ($FilestoreExists) { return "thư mục filestore '$Name' đã tồn tại (đổi tên bản cũ trước)" }
    if ($IsReal -and -not $ServiceStopped) { return "dịch vụ $ServiceName chưa dừng" }
    return ''
}
function Test-Confirmation {
    param([string]$Typed, [string]$Phrase)
    return ($Typed -ceq $Phrase)
}

if ($SelfTest) {
    # (tên, -Real, DB tồn tại, filestore tồn tại, dịch vụ dừng) -> kỳ vọng: '' = cho phép, 'X' = từ chối
    $cases = @(
        @('odoo_education',        $false, $false, $false, $true,  'X'),
        @('odoo_education',        $true,  $false, $false, $true,  ''),
        @('odoo_education',        $true,  $true,  $false, $true,  'X'),
        @('odoo_education',        $true,  $false, $true,  $true,  'X'),
        @('odoo_education',        $true,  $false, $false, $false, 'X'),
        @('ODOO_EDUCATION',        $true,  $false, $false, $true,  'X'),
        @('odoo_education_old',    $true,  $false, $false, $true,  'X'),
        @('odoo_education_x',      $false, $false, $false, $true,  'X'),
        @('postgres',              $true,  $false, $false, $true,  'X'),
        @('template1',             $false, $false, $false, $true,  'X'),
        @('edu_hr_test_guard',     $false, $false, $false, $true,  ''),
        @('edu_hr_test_guard',     $true,  $false, $false, $true,  'X'),
        @('edu_hr_test_guard',     $false, $true,  $false, $true,  'X'),
        @('edu_hr_test_a;drop',    $false, $false, $false, $true,  'X'),
        @('',                      $false, $false, $false, $true,  'X')
    )
    $bad = 0
    foreach ($c in $cases) {
        $reason = Test-BuildGuard -Name $c[0] -IsReal $c[1] -DbExists $c[2] -FilestoreExists $c[3] -ServiceStopped $c[4]
        $got = $(if ($reason) { 'X' } else { '' })
        $ok = ($got -eq $c[5])
        if (-not $ok) { $bad++ }
        Write-Host ("{0}  tên='{1}' Real={2} DBcó={3} FScó={4} DVdừng={5} -> {6}{7}" -f $(if ($ok) { 'ĐẠT ' } else { 'LỖI '}), $c[0], $c[1], $c[2], $c[3], $c[4], $(if ($reason) { 'TỪ CHỐI: ' + $reason } else { 'cho phép' }), '')
    }
    foreach ($t in @(@($ConfirmPhrase, $true), @('dung odoo_education sach', $false), @(($ConfirmPhrase + ' '), $false), @('', $false), @('có', $false), @('DUNG odoo_education_old SACH', $false))) {
        $ok = ((Test-Confirmation -Typed $t[0] -Phrase $ConfirmPhrase) -eq $t[1])
        if (-not $ok) { $bad++ }
        Write-Host ("{0}  xác nhận gõ '{1}' -> {2}" -f $(if ($ok) { 'ĐẠT ' } else { 'LỖI '}), $t[0], $(if ($t[1]) { 'chấp nhận' } else { 'từ chối' }))
    }
    Write-Host ("Tổng: {0} lỗi. (Không chạm DB nào.)" -f $bad)
    exit $(if ($bad -eq 0) { 0 } else { 1 })
}

# --- Kiểm các chốt chặn thật (chỉ đọc) ---
$nameOk = $Database -cmatch '^(odoo_education|edu_hr_test[A-Za-z0-9_]*)$'
$dbExists = $false; $fsExists = $false
if ($nameOk) {
    $e = (& $py -I -X utf8 $tools exists $Database) -join ''
    if ($e -notmatch '^(YES|NO)$') { Write-Error "Không kiểm được DB tồn tại ($e). Dừng."; exit 2 }
    $dbExists = ($e -eq 'YES')
    $f = (& $py -I -X utf8 $tools filestore $Database) -join ''
    # Python in dấu hiệu ASCII EXISTS/MISSING (chữ có dấu bị PowerShell giải mã sai bảng mã). Không thấy dấu hiệu nào -> dừng, không đoán.
    if ($f -notmatch '(EXISTS|MISSING)$') { Write-Error "Không kiểm được filestore ($f). Dừng."; exit 2 }
    $fsExists = ($f -match 'EXISTS$')
    Write-Host "Filestore: $f"
}
$svc = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
$serviceStopped = ($null -ne $svc -and $svc.Status -eq 'Stopped')
$reason = Test-BuildGuard -Name $Database -IsReal ([bool]$Real) -DbExists $dbExists -FilestoreExists $fsExists -ServiceStopped $serviceStopped
if ($reason) { Write-Host "TỪ CHỐI: $reason"; exit 2 }
Write-Host "Chốt chặn đạt cho '$Database' (Real=$([bool]$Real); DB chưa có, filestore chưa có$(if ($Real) { '; dịch vụ đã dừng' }))."

$addons = "$srv\odoo\addons,D:\ERP_EDUCATION\dev_addons"
$oe = 'openeducat_core,openeducat_admission,openeducat_timetable,openeducat_attendance,openeducat_classroom,openeducat_exam,openeducat_fees,openeducat_library,openeducat_parent,openeducat_activity,openeducat_facility,openeducat_assignment,openeducat_erp'
$steps = @(
    @{ n = 1; mods = 'edu_hr';             extra = @('--load-language=vi_VN') },
    @{ n = 2; mods = $oe;                  extra = @() },
    @{ n = 3; mods = 'edu_hr_openeducat';  extra = @() },
    @{ n = 4; mods = 'edu_hr_research';    extra = @() },
    @{ n = 5; mods = 'edu_hr_kpi';         extra = @() }
)
if ($DryRun) {
    Write-Host 'DRY-RUN: kế hoạch (không dựng gì):'
    $steps | ForEach-Object { Write-Host ("  Bước {0}: -i {1}" -f $_.n, $_.mods) }
    Write-Host '  Bước 6: gỡ partner_autocomplete'
    Write-Host '  Bước 7: đặt mật khẩu quản trị (nhập lúc chạy), múi giờ Asia/Ho_Chi_Minh, ngôn ngữ vi_VN'
    Write-Host '  Sau đó: KHÔNG tự khởi động dịch vụ; làm bảng kiểm thiết lập (doc 16 mục 10 bảng C).'
    exit 0
}

if ($Real) {
    Write-Host ''
    Write-Host "Sắp dựng DB MỚI 'odoo_education' (DB cũ phải đã được đổi tên, dịch vụ đang dừng)."
    Write-Host "Để tiếp tục, gõ đúng cụm sau rồi Enter (khác một ký tự là dừng):  $ConfirmPhrase"
    try { $typed = Read-Host 'Xác nhận' } catch { Write-Host 'Không đọc được xác nhận (môi trường không tương tác). Dừng.'; exit 3 }
    if (-not (Test-Confirmation -Typed $typed -Phrase $ConfirmPhrase)) { Write-Host 'Xác nhận không khớp. Dừng, chưa làm gì.'; exit 3 }
    # Hỏi mật khẩu trước khi dựng để không phải dừng giữa chừng.
    $pw1 = Read-Host 'Mật khẩu quản trị mới (>= 12 ký tự, ít nhất 3 loại ký tự; không lưu ở đâu)' -AsSecureString
    $pw2 = Read-Host 'Nhập lại mật khẩu' -AsSecureString
    $b1 = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($pw1); $p1 = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b1)
    $b2 = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($pw2); $p2 = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b2)
    $same = ($p1 -ceq $p2)
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b1); [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b2)
    if (-not $same) { Write-Host 'Hai lần nhập không khớp. Dừng, chưa làm gì.'; exit 3 }
    $adminPw = $p1; $p1 = $null; $p2 = $null
}

$run = Join-Path $env:TEMP 'edu_hr_real'
New-Item -ItemType Directory -Force $run | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
Push-Location $srv
try {
    foreach ($s in $steps) {
        $log = Join-Path $run ("build_{0}_{1}_step{2}.log" -f $Database, $stamp, $s.n)
        $t0 = Get-Date
        & $py "$srv\odoo-bin" -c "$srv\odoo.conf" --addons-path="$addons" -d $Database -i $s.mods @($s.extra) `
            --without-demo=True --stop-after-init --http-port=8071 --gevent-port=8074 --max-cron-threads=0 --logfile=$log *> $null
        $sec = [int]((Get-Date) - $t0).TotalSeconds
        $bad = @(Select-String -Path $log -Pattern ' (ERROR|CRITICAL) ')
        $loaded = Select-String -Path $log -Pattern 'modules loaded in' | Select-Object -Last 1
        Write-Host ("Bước {0}: {1}s, ERROR/CRITICAL={2}" -f $s.n, $sec, $bad.Count)
        if ($loaded) { Write-Host ("   " + $loaded.Line.Substring(0, [Math]::Min(150, $loaded.Line.Length))) }
        $bad | Select-Object -First 5 | ForEach-Object { Write-Host ("   !! " + $_.Line.Substring(0, [Math]::Min(200, $_.Line.Length))) }
        if ($bad.Count -gt 0) {
            Write-Host "Dừng ở bước $($s.n): xem $log. Script KHÔNG xóa DB '$Database'; xử lý tay theo doc 16 mục 10 (cách quay lại)."
            exit 1
        }
    }
    Write-Host 'Bước 6: gỡ partner_autocomplete'
    & $py -I -X utf8 $tools remove_autocomplete $Database
    if ($LASTEXITCODE -ne 0) { Write-Host 'Bước 6 lỗi. Dừng (DB giữ nguyên).'; exit 1 }
    Write-Host 'Bước 7: mật khẩu quản trị'
    if ($Real) {
        $env:EDU_ADMIN_PW = $adminPw
        try { & $py -I -X utf8 $tools set_admin $Database } finally { Remove-Item Env:\EDU_ADMIN_PW -ErrorAction SilentlyContinue; $adminPw = $null }
        if ($LASTEXITCODE -ne 0) { Write-Host 'Bước 7 lỗi: CHƯA khởi động dịch vụ khi mật khẩu quản trị còn mặc định. DB giữ nguyên.'; exit 1 }
    } else {
        Write-Host '   (DB thử: bỏ qua đặt mật khẩu; đây không phải bản thật.)'
    }
} finally { Pop-Location }
Write-Host "Xong: DB '$Database' đã dựng (7 bước). Log: $run. CHƯA khởi động dịch vụ: làm bảng kiểm thiết lập trước (doc 16 mục 10)."
