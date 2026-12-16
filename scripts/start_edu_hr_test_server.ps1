# Mở hệ thống THỬ NGHIỆM để nghiệm thu: http://localhost:8070  (DB edu_hr_test)
# Chỉ lắng nghe 127.0.0.1, không phải server đang dùng (8069 / odoo_education).
# Dừng bằng Ctrl+C trong cửa sổ này.
#   .\scripts\start_edu_hr_test_server.ps1
# Mã được nạp: dev_addons cạnh thư mục scripts chứa file này (chạy từ git worktree thì nạp mã của worktree),
# hoặc thư mục chỉ định bằng -DevAddons.
param([string]$Database = 'edu_hr_test', [int]$Port = 8070, [string]$DevAddons = '')
$ErrorActionPreference = 'Continue'
$env:PYTHONUTF8 = '1'   # tránh lỗi mã hóa tiếng Việt trên console Windows
$srv = 'C:\Program Files\Odoo 19.0.20261102\server'
$py  = 'C:\Program Files\Odoo 19.0.20261102\python\python.exe'
if (-not $DevAddons) { $DevAddons = Join-Path $PSScriptRoot '..\dev_addons' }
if (-not (Test-Path (Join-Path $DevAddons 'edu_hr\__manifest__.py'))) { Write-Error "Không thấy edu_hr\__manifest__.py trong $DevAddons"; exit 2 }
$DevAddons = (Resolve-Path $DevAddons).Path
$addons = "$srv\odoo\addons,$DevAddons"
Write-Host "Mã được nạp: $DevAddons"
$run = Join-Path $env:TEMP 'edu_hr_test'
New-Item -ItemType Directory -Force $run | Out-Null

if ($Database -notmatch '^edu_hr_test') { Write-Error "Chỉ mở DB thử nghiệm (tên bắt đầu bằng edu_hr_test)."; exit 2 }

Write-Host "Mở http://localhost:$Port  (DB: $Database). Nhấn Ctrl+C để dừng."
Push-Location $srv
try {
    # --max-cron-threads=0: không chạy tác vụ nền (không gửi email, không đồng bộ ngoài)
    & $py "$srv\odoo-bin" -c "$srv\odoo.conf" --addons-path="$addons" -d $Database `
        --http-interface=127.0.0.1 --http-port=$Port --gevent-port=8073 `
        --db-filter="^$Database$" --no-database-list --max-cron-threads=0 `
        --logfile="$run\server_$Database.log"
} finally { Pop-Location }
