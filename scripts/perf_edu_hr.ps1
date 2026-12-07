# Đo hiệu năng H7 trên DB thử `edu_hr_test_perf` (KHÔNG đụng odoo_education).
#   .\scripts\perf_edu_hr.ps1 -Step Create    # cài edu_hr vào DB thử mới
#   .\scripts\perf_edu_hr.ps1 -Step Seed      # dựng dữ liệu giả (PERF_SIZE, mặc định 5000)
#   .\scripts\perf_edu_hr.ps1 -Step Measure   # đo (đặt $env:PERF_PROFILE=1 để cProfile)
#   .\scripts\perf_edu_hr.ps1 -Step Drop      # xóa DB thử
param([ValidateSet('Create','Seed','Measure','Import','Drop')][string]$Step, [string]$Database = 'edu_hr_test_perf')
$ErrorActionPreference = 'Continue'
$OutputEncoding = New-Object System.Text.UTF8Encoding $false
$env:PYTHONUTF8 = '1'
if ($Database -notmatch '^edu_hr_test') { Write-Error 'Chỉ chạy trên DB thử nghiệm (edu_hr_test*).'; exit 2 }
$srv = 'C:\Program Files\Odoo 19.0.20261102\server'
$py  = 'C:\Program Files\Odoo 19.0.20261102\python\python.exe'
$addons = "$srv\odoo\addons,D:\ERP_EDUCATION\dev_addons"
$dbf = '^' + $Database + '$'
$log = Join-Path $env:TEMP ("edu_hr_perf_{0}.log" -f $Step)
$common = @('-c', "$srv\odoo.conf", "--addons-path=$addons", '-d', $Database, "--db-filter=$dbf", '--http-port=8070',
            '--gevent-port=8073', '--max-cron-threads=0', "--logfile=$log")
Push-Location $srv
try {
    switch ($Step) {
        'Create'  { & $py "$srv\odoo-bin" @common -i edu_hr --stop-after-init *> $null; Write-Host "Log: $log" }
        # Mã Python gửi qua đường ống: phải đặt $OutputEncoding = UTF-8 không BOM, nếu không dấu tiếng Việt thành "?".
        'Seed'    { (Get-Content (Join-Path $PSScriptRoot 'perf_edu_hr_seed.py') -Raw -Encoding UTF8).TrimStart([char]0xFEFF) | & $py "$srv\odoo-bin" shell @common }
        'Measure' { (Get-Content (Join-Path $PSScriptRoot 'perf_edu_hr_measure.py') -Raw -Encoding UTF8).TrimStart([char]0xFEFF) | & $py "$srv\odoo-bin" shell @common }
        'Import'  { (Get-Content (Join-Path $PSScriptRoot 'perf_edu_hr_import.py') -Raw -Encoding UTF8).TrimStart([char]0xFEFF) | & $py "$srv\odoo-bin" shell @common }
        'Drop'    { & $py '-I' '-X' 'utf8' (Join-Path $PSScriptRoot 'drop_edu_hr_test_db.py') $Database }
    }
} finally { Pop-Location }
