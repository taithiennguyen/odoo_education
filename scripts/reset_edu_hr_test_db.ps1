# Dựng lại DB THỬ NGHIỆM từ đầu: xóa DB, cài edu_hr, nạp tiếng Việt, tạo tài khoản thử.
# CHỈ áp dụng cho DB có tên bắt đầu bằng "edu_hr_test". Phải DỪNG server thử trước khi chạy.
#   .\scripts\reset_edu_hr_test_db.ps1
# Mã được cài: dev_addons cạnh thư mục scripts chứa file này (chạy từ git worktree thì cài mã của worktree),
# hoặc thư mục chỉ định bằng -DevAddons.
param([string]$Database = 'edu_hr_test', [string]$DevAddons = '')
$ErrorActionPreference = 'Continue'
$env:PYTHONUTF8 = '1'
if ($Database -notmatch '^edu_hr_test') { Write-Error "Chỉ được thao tác DB thử nghiệm (tên bắt đầu bằng edu_hr_test)."; exit 2 }
$srv = 'C:\Program Files\Odoo 19.0.20261102\server'
$py  = 'C:\Program Files\Odoo 19.0.20261102\python\python.exe'
$run = Join-Path $env:TEMP 'edu_hr_test'
New-Item -ItemType Directory -Force $run | Out-Null
if (-not $DevAddons) { $DevAddons = Join-Path $PSScriptRoot '..\dev_addons' }
if (-not (Test-Path (Join-Path $DevAddons 'edu_hr\__manifest__.py'))) { Write-Error "Không thấy edu_hr\__manifest__.py trong $DevAddons"; exit 2 }
$DevAddons = (Resolve-Path $DevAddons).Path
$addons = "$srv\odoo\addons,$DevAddons"
Write-Host "Mã được cài: $DevAddons"

$dropScript = Join-Path $run 'drop_db.py'
@"
import sys, os
sys.path.insert(0, r'$srv')
from odoo.tools import config
config.parse_config(['-c', r'$srv\odoo.conf', '--logfile', os.path.join(os.environ['TEMP'], 'edu_hr_test', 'drop.log')])
from odoo.service import db
# odoo.conf thật đặt list_db=False nên db.list_dbs/exp_drop bị chặn (AccessDenied, in ra 'Traceback' và KHÔNG xóa DB cũ).
# Tên DB đã bị giới hạn edu_hr_test* ở trên, nên chỉ bật list_db TRONG TIẾN TRÌNH này; không sửa odoo.conf.
config['list_db'] = True
name = r'$Database'
assert name.startswith('edu_hr_test')
if name in db.list_dbs(True):
    db.exp_drop(name)
    print('Da xoa DB', name)
else:
    print('DB chua ton tai:', name)
"@ | Set-Content -Encoding utf8 $dropScript

Push-Location $srv
try {
    & $py $dropScript 2>&1 | Select-String -Pattern 'Da xoa|chua ton tai|Error|Traceback'
    Write-Host "Cài đặt module và nạp tiếng Việt (khoảng 1–2 phút)..."
    & $py "$srv\odoo-bin" -c "$srv\odoo.conf" --addons-path="$addons" -d $Database -i edu_hr `
        --load-language=vi_VN --stop-after-init --http-port=8070 --gevent-port=8073 `
        --max-cron-threads=0 --logfile="$run\reset_install.log" *> $null
} finally { Pop-Location }
& $py -I -X utf8 (Join-Path $PSScriptRoot 'setup_edu_hr_test_users.py') $Database $DevAddons 2>&1 | Select-String -Pattern 'Tao moi|Cap nhat|Xong|Error|Traceback'
Write-Host "Xong. Mở hệ thống bằng: .\scripts\start_edu_hr_test_server.ps1"
