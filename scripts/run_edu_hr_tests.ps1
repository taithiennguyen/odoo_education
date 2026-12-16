# Chạy toàn bộ test của module edu_hr trên DB THỬ NGHIỆM (không đụng DB đang dùng odoo_education).
# Cách dùng (PowerShell, ở thư mục gốc dự án):
#   .\scripts\run_edu_hr_tests.ps1                            # thử trên bản sao tạm của edu_hr_test
#   .\scripts\run_edu_hr_tests.ps1 -InPlace                   # chạy ngay trên edu_hr_test (cần DB sạch)
#   .\scripts\run_edu_hr_tests.ps1 -Database edu_hr_test_oe   # DB có cài OpenEduCat
#   .\scripts\run_edu_hr_tests.ps1 -Modules edu_hr_research   # cài thêm module mở rộng và chạy test của nó (tag /<module> tự thêm)
#   .\scripts\run_edu_hr_tests.ps1 -Modules edu_hr_research -Tags /edu_hr_research   # chỉ test module mới
#   .\scripts\run_edu_hr_tests.ps1 -ExtraTags edu_hr_probe     # thêm tag test rời (ví dụ: test thử tạm)
#   .\scripts\run_edu_hr_tests.ps1 -DevAddons D:\khac\dev_addons   # test mã ở thư mục khác
#
# Mã được test: mặc định là thư mục dev_addons CẠNH thư mục scripts chứa file này. Chạy script của
# một git worktree (ví dụ D:\ERP_EDUCATION_dot221\scripts\run_edu_hr_tests.ps1) thì test mã của
# worktree đó, không phải mã trong D:\ERP_EDUCATION mà dịch vụ thật đang nạp.
#
# Mặc định KHÔNG chạy trên DB nghiệm thu: một số test giả định DB trống (đếm dòng nhập Excel),
# nên dùng bản sao tạm mới "<Database>_ci_<timestamp>" (DB sạch, chỉ cài module edu_hr)
# rồi xóa sau khi chạy.
param(
    [string]$Database = 'edu_hr_test',
    [string]$Tags = '/edu_hr',
    [switch]$InPlace,
    [switch]$Bridge,  # cài/chạy thêm module cầu nối edu_hr_openeducat (cần openeducat_core)
    [string[]]$Modules = @(),   # module mở rộng cài thêm sau edu_hr, ví dụ edu_hr_research, edu_hr_kpi (cùng DB sạch tạm)
    [string[]]$ExtraTags = @(), # tag test thêm, ví dụ edu_hr_probe hoặc /edu_hr_research:TestX
    [string]$DevAddons = ''     # thư mục dev_addons cần test; trống = dev_addons cạnh thư mục scripts này
)
$ErrorActionPreference = 'Continue'
$env:PYTHONUTF8 = '1'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if (-not $DevAddons) { $DevAddons = Join-Path $root 'dev_addons' }
if (-not (Test-Path (Join-Path $DevAddons 'edu_hr\__manifest__.py'))) { Write-Error "Không thấy edu_hr\__manifest__.py trong $DevAddons"; exit 2 }
$DevAddons = (Resolve-Path $DevAddons).Path
# Tour trình duyệt cần websocket-client; cài riêng vào .pydeps (pip --target) để không đụng bản cài Odoo.
$pydeps = Join-Path $root '.pydeps'
if (Test-Path $pydeps) { $env:PYTHONPATH = (Resolve-Path $pydeps).Path }
else { Write-Warning "Không thấy $pydeps (websocket-client): các tour trình duyệt sẽ lỗi." }
$srv = 'C:\Program Files\Odoo 19.0.20261102\server'
$py  = 'C:\Program Files\Odoo 19.0.20261102\python\python.exe'
$run = Join-Path $env:TEMP 'edu_hr_test'
New-Item -ItemType Directory -Force $run | Out-Null
$addons = "$srv\odoo\addons,$DevAddons"
Write-Host "Mã được test: $DevAddons"
$log = Join-Path $run ("tests_{0}.log" -f (Get-Date -Format 'yyyyMMdd_HHmmss'))

if ($Database -notmatch '^edu_hr_test') { Write-Error "Chỉ được chạy test trên DB thử nghiệm (tên bắt đầu bằng edu_hr_test)."; exit 2 }

if ($InPlace) {
    $target = $Database
} else {
    $target = "{0}_ci_{1}" -f $Database, (Get-Date -Format 'yyyyMMdd_HHmmss')
    Write-Host "Tạo DB sạch tạm: $target ..."
}

# conf thật đặt dbfilter=^odoo_education$; test HttpCase gọi HTTP thật nên PHẢI ghi đè filter về DB thử,
# nếu không request sẽ nạp registry của odoo_education (đã gặp 03/12/2026).
$dbf = '^' + $target + '$'
Push-Location $srv
try {
    $mods = if ($Bridge) { 'edu_hr,edu_hr_openeducat' } else { 'edu_hr' }
    $testTags = if ($Bridge) { '/edu_hr,/edu_hr_openeducat' } else { $Tags }
    if ($Modules.Count -gt 0) {
        $mods = $mods + ',' + ($Modules -join ',')
        # Chỉ tự thêm tag /<module> khi đang chạy toàn bộ tag mặc định; nếu đã chỉ định -Tags thì giữ nguyên.
        if (-not $PSBoundParameters.ContainsKey('Tags')) {
            $testTags = $testTags + ',' + (($Modules | ForEach-Object { '/' + $_ }) -join ',')
        }
    }
    if ($ExtraTags.Count -gt 0) { $testTags = $testTags + ',' + ($ExtraTags -join ',') }
    if ($InPlace) {
        & $py "$srv\odoo-bin" -c "$srv\odoo.conf" --addons-path="$addons" -d $target -u $mods `
            --test-enable --test-tags $testTags --stop-after-init `
            --db-filter=$dbf --http-port=8079 --gevent-port=8078 --max-cron-threads=0 --logfile=$log *> $null
    } else {
        & $py "$srv\odoo-bin" -c "$srv\odoo.conf" --addons-path="$addons" -d $target -i $mods `
            --test-enable --test-tags $testTags --stop-after-init `
            --db-filter=$dbf --http-port=8079 --gevent-port=8078 --max-cron-threads=0 --logfile=$log *> $null
    }
} finally { Pop-Location }

Write-Host "Log: $log"
Select-String -Path $log -Pattern 'tests.result|post-tests in' | ForEach-Object { $_.Line.Substring(0, [Math]::Min(200, $_.Line.Length)) }
Select-String -Path $log -Pattern ' (ERROR|FAIL): Test' | ForEach-Object { $_.Line.Substring(0, [Math]::Min(220, $_.Line.Length)) }

if (-not $InPlace) {
    & $py "-I" "-X" "utf8" (Join-Path $PSScriptRoot 'drop_edu_hr_test_db.py') $target
}
