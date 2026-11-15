# Chạy toàn bộ test của module edu_hr trên DB THỬ NGHIỆM (không đụng DB đang dùng odoo_education).
# Cách dùng (PowerShell, ở thư mục gốc dự án):
#   .\scripts\run_edu_hr_tests.ps1
#   .\scripts\run_edu_hr_tests.ps1 -Database edu_hr_test_oe   # DB có cài OpenEduCat
param(
    [string]$Database = 'edu_hr_test',
    [string]$Tags = '/edu_hr'
)
$ErrorActionPreference = 'Continue'
$env:PYTHONUTF8 = '1'   # tránh lỗi mã hóa tiếng Việt trên console Windows
$srv = 'C:\Program Files\Odoo 19.0.20261102\server'
$py  = 'C:\Program Files\Odoo 19.0.20261102\python\python.exe'
$run = Join-Path $env:TEMP 'edu_hr_test'
New-Item -ItemType Directory -Force $run | Out-Null
$addons = "$srv\odoo\addons,D:\ERP_EDUCATION\dev_addons"
$log = Join-Path $run ("tests_{0}.log" -f (Get-Date -Format 'yyyyMMdd_HHmmss'))

if ($Database -notmatch '^edu_hr_test') { Write-Error "Chỉ được chạy test trên DB thử nghiệm (tên bắt đầu bằng edu_hr_test)."; exit 2 }

Push-Location $srv
try {
    # -u edu_hr: nâng cấp module rồi chạy test. Cổng 8070/8073 để không đụng server đang chạy ở 8069.
    & $py "$srv\odoo-bin" -c "$srv\odoo.conf" --addons-path="$addons" -d $Database -u edu_hr `
        --test-enable --test-tags $Tags --stop-after-init `
        --http-port=8070 --gevent-port=8073 --max-cron-threads=0 --logfile=$log *> $null
} finally { Pop-Location }

Write-Host "Log: $log"
Select-String -Path $log -Pattern 'tests.result|post-tests in' | ForEach-Object { $_.Line.Substring(0, [Math]::Min(200, $_.Line.Length)) }
Select-String -Path $log -Pattern ' (ERROR|FAIL): Test' | ForEach-Object { $_.Line.Substring(0, [Math]::Min(220, $_.Line.Length)) }
