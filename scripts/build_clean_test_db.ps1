# Dựng DB THỬ NGHIỆM sạch hoàn toàn theo từng bước (kế hoạch làm sạch, doc 16 mục 9–10). CHỈ cho DB tên bắt đầu bằng "edu_hr_test".
# Mỗi bước là một lần chạy odoo-bin riêng (không `-u`), kiểm log và trạng thái module trước khi sang bước sau:
#   1 edu_hr  2 OpenEduCat (13 module)  3 edu_hr_openeducat  4 edu_hr_research  5 edu_hr_kpi
# Dùng:  .\scripts\build_clean_test_db.ps1                       # dựng edu_hr_test_clean (xóa bản cũ nếu có)
#        .\scripts\build_clean_test_db.ps1 -Database edu_hr_test_x -KeepExisting   # không xóa, chỉ cài tiếp
# Không gửi thư (không có máy chủ thư nào trong DB mới), không chạy cron (--max-cron-threads=0).
param(
    [string]$Database = 'edu_hr_test_clean',
    [switch]$KeepExisting,
    [switch]$KeepAutocomplete   # giữ partner_autocomplete (mặc định gỡ, giống bản dựng thật; doc 16 mục 10)
)
$ErrorActionPreference = 'Continue'
$env:PYTHONUTF8 = '1'
if ($Database -notmatch '^edu_hr_test') { Write-Error 'Chỉ được dựng DB thử nghiệm (tên bắt đầu bằng edu_hr_test).'; exit 2 }
$srv = 'C:\Program Files\Odoo 19.0.20261102\server'
$py  = 'C:\Program Files\Odoo 19.0.20261102\python\python.exe'
$run = Join-Path $env:TEMP 'edu_hr_test'
New-Item -ItemType Directory -Force $run | Out-Null
$addons = "$srv\odoo\addons,D:\ERP_EDUCATION\dev_addons"
$oe = 'openeducat_core,openeducat_admission,openeducat_timetable,openeducat_attendance,openeducat_classroom,openeducat_exam,openeducat_fees,openeducat_library,openeducat_parent,openeducat_activity,openeducat_facility,openeducat_assignment,openeducat_erp'
$steps = @(
    @{ n = 1; mods = 'edu_hr';             extra = @('--load-language=vi_VN') },
    @{ n = 2; mods = $oe;                  extra = @() },
    @{ n = 3; mods = 'edu_hr_openeducat';  extra = @() },
    @{ n = 4; mods = 'edu_hr_research';    extra = @() },
    @{ n = 5; mods = 'edu_hr_kpi';         extra = @() }
)
if (-not $KeepExisting) {
    & $py -I -X utf8 'D:\ERP_EDUCATION\scripts\drop_edu_hr_test_db.py' $Database
}
Push-Location $srv
try {
    foreach ($s in $steps) {
        $log = Join-Path $run ("build_{0}_step{1}.log" -f $Database, $s.n)
        $t0 = Get-Date
        & $py "$srv\odoo-bin" -c "$srv\odoo.conf" --addons-path="$addons" -d $Database -i $s.mods @($s.extra) `
            --without-demo=True --stop-after-init --http-port=8071 --gevent-port=8074 --max-cron-threads=0 --logfile=$log *> $null
        $sec = [int]((Get-Date) - $t0).TotalSeconds
        $bad = @(Select-String -Path $log -Pattern ' (ERROR|CRITICAL) ' -SimpleMatch:$false)
        $warn = @(Select-String -Path $log -Pattern ' WARNING ')
        $loaded = Select-String -Path $log -Pattern 'modules loaded in' | Select-Object -Last 1
        Write-Host ("Bước {0} ({1}): {2}s, ERROR/CRITICAL={3}, WARNING={4}" -f $s.n, ($s.mods.Split(',')[0] + $(if ($s.mods.Contains(',')) { ',…' } else { '' })), $sec, $bad.Count, $warn.Count)
        if ($loaded) { Write-Host ("   " + $loaded.Line.Substring(0, [Math]::Min(160, $loaded.Line.Length))) }
        $bad | Select-Object -First 5 | ForEach-Object { Write-Host ("   !! " + $_.Line.Substring(0, [Math]::Min(200, $_.Line.Length))) }
        if ($bad.Count -gt 0) { Write-Host "Dừng ở bước $($s.n): xem $log"; exit 1 }
    }
    if (-not $KeepAutocomplete) {
        $out = & $py -I -X utf8 'D:\ERP_EDUCATION\scripts\real_db_tools.py' remove_autocomplete $Database
        Write-Host ("Bước 6 (gỡ partner_autocomplete): " + ($out -join ' '))
    }
} finally { Pop-Location }
Write-Host "Xong: DB $Database đã cài đủ 5 bước (và gỡ partner_autocomplete trừ khi -KeepAutocomplete). Log trong $run (build_${Database}_step*.log)."
