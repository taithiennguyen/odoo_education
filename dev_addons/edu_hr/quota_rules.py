"""Quy tắc kiểm tra tỷ lệ bậc theo VTVL (Phụ lục II, khoản 4 Mục I): MỘT nơi duy nhất, thuần Python (không import Odoo).

Dùng chung cho công cụ trích PDF (`tools/grade_quota_data.py`) và cho wizard nhập Excel (`wizard/quota_import_wizard.py`), để file Excel
bị kiểm đúng như bản CSV nền.
"""

FIRST_YEAR, LAST_YEAR = 2026, 2031          # 2026 là thực trạng, 2027-2031 là lộ trình áp dụng
ACTUAL_TOLERANCE = 0.2                      # sai số làm tròn tối đa của tổng cột thực trạng (%)

# Trần theo tổ hợp bậc: {tổ hợp bậc của VTVL: {bậc: (tối thiểu, tối đa)}}; chỉ nêu những ràng buộc có trong quy định.
CEILINGS = {
    (3, 4, 5): {5: (None, 30), 4: (None, 40), 3: (30, None)},
    (3, 4): {4: (None, 40), 3: (60, None)},
    (2, 3, 4): {4: (None, 40)},
    (2, 3): {3: (None, 50), 2: (50, None)},
    (1, 2, 3): {3: (None, 50)},
}


def group_problems(code, year, rates, levels):
    """Các lỗi của MỘT nhóm (VTVL, năm). `rates` = {bậc: tỷ lệ %}; `levels` = các bậc của VTVL. Trả danh sách chuỗi (rỗng = hợp lệ).

    Tổng phải bằng 100% (thực trạng 2026 cho sai số làm tròn 0,2); 2027-2031 mỗi tỷ lệ là bội của 5% và tuân trần khoản 4.
    """
    issues = []
    total = round(sum(rates.values()), 1)
    if abs(total - 100) > (ACTUAL_TOLERANCE if year == FIRST_YEAR else 0):
        issues.append('%s %s: tổng %s%% khác 100%%' % (code, year, total))
    if year > FIRST_YEAR:
        for level, rate in sorted(rates.items()):
            if round(rate % 5, 6) not in (0, 5):
                issues.append('%s %s bậc %s: %s%% không là bội của 5%%' % (code, year, level, rate))
        for level, (low, high) in CEILINGS.get(tuple(sorted(levels)), {}).items():
            value = rates.get(level, 0)
            if (high is not None and value > high) or (low is not None and value < low):
                issues.append('%s %s bậc %s: %s%% vượt giới hạn khoản 4 (%s..%s)' % (code, year, level, value, low, high))
    return issues
