"""Đợt H1: MỘT cách tính "hôm nay" (giờ Bangkok) cho cả `edu_hr` lẫn module `hr` của Odoo, và bộ test
không phụ thuộc đồng hồ thật.

Gốc lỗi: `hr` quyết định phiên bản công tác hiện hành (`current_version_id`) theo ngày UTC, còn `edu_hr`
tính ngày hiệu lực theo giờ Bangkok. Từ 00:00 đến 07:00 giờ Bangkok, ngày Bangkok đi trước ngày UTC một
ngày, nên điều chuyển "có hiệu lực hôm nay" được ghi là Đã áp dụng nhưng đơn vị hiện hành của hồ sơ chưa đổi.

Đồng hồ giả lập (freezegun) dùng hai thời điểm: 00:30 và 08:00 giờ Bangkok của cùng ngày 11/12/2026."""
import ast
import os
from datetime import date

from freezegun import freeze_time

from odoo.tests import tagged

from .. import dates
from . import common
from .common import STAFF_HEADERS, EduHrCase

AT_0030 = '2026-12-10 17:30:00'     # 00:30 ngày 11/12 giờ Bangkok; theo UTC vẫn là ngày 10/12
AT_0800 = '2026-12-11 01:00:00'     # 08:00 ngày 11/12 giờ Bangkok; UTC cũng là ngày 11/12
DAY = date(2026, 12, 11)            # ngày Bangkok của cả hai thời điểm trên
SETUP_AT = '2026-11-01 03:00:00'    # lúc dựng hồ sơ: phiên bản đầu mang ngày 01/11/2026
FIRST_DAY = date(2026, 11, 1)

TESTS_DIR = os.path.dirname(__file__)
MODULE_DIR = os.path.dirname(TESTS_DIR)
# Cách đọc đồng hồ thật. Gọi hay chỉ tham chiếu (ví dụ `default=fields.Date.today`) đều bị coi là vi phạm.
REAL_CLOCK = {
    'fields.Date.today', 'fields.Date.context_today', 'fields.Datetime.now', 'fields.Datetime.today',
    'date.today', 'datetime.now', 'datetime.today', 'datetime.utcnow', 'time.time',
}
# Mã sản phẩm: ngày làm việc chỉ được lấy qua `dates.py` (dấu thời gian `fields.Datetime.now` vẫn dùng được).
PRODUCTION_FORBIDDEN = {
    'fields.Date.today', 'fields.Date.context_today', 'date.today', 'datetime.today',
}


def _dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return '.'.join(reversed(parts))
    return ''


def _clock_uses(path, forbidden):
    with open(path, encoding='utf-8') as handle:
        tree = ast.parse(handle.read(), filename=path)
    return sorted({(_dotted(node), node.lineno) for node in ast.walk(tree)
                   if isinstance(node, ast.Attribute) and _dotted(node) in forbidden})


def _python_files(root, skip_dirs=()):
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in skip_dirs and d != '__pycache__']
        for name in files:
            if name.endswith('.py'):
                yield os.path.join(folder, name)


@tagged('post_install', '-at_install', 'edu_hr')
class TestClockH1(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.dept_a = env['hr.department'].create({'name': 'ĐV H1-A', 'unit_code': 'H1_A'})
        cls.dept_b = env['hr.department'].create({'name': 'ĐV H1-B', 'unit_code': 'H1_B'})
        with freeze_time(SETUP_AT):
            cls.emp = env['hr.employee'].create({
                'name': 'Hồ sơ H1', 'staff_code': 'H1-1', 'is_lecturer': True,
                'department_id': cls.dept_a.id})
            cls.emp2 = env['hr.employee'].create({
                'name': 'Hồ sơ H1 hai', 'staff_code': 'H1-2', 'is_lecturer': True,
                'department_id': cls.dept_a.id})
        cls.Transfer = env['edu.hr.transfer']

    # ---------------------------------------------------------------- nền: bộ test không dùng đồng hồ thật
    def test_every_test_class_runs_on_a_frozen_clock(self):
        frozen = getattr(common, 'FROZEN_TODAY', None)
        self.assertEqual(frozen, date(2026, 12, 10))
        self.assertEqual(dates.bangkok_today(self.env), frozen)

    def test_the_scenario_shift_hack_is_gone(self):
        for name in ('SCENARIO_ANCHOR', 'SCENARIO_SHIFT'):
            self.assertFalse(hasattr(common, name), '%s dịch ngày kịch bản theo đồng hồ thật' % name)

    def test_tests_never_read_the_real_clock(self):
        # Ngoại lệ DUY NHẤT là các test HttpCase mở trình duyệt thật (đồng hồ của trình duyệt không đóng băng được);
        # chúng chỉ dùng các độ lệch tương đối nhiều ngày nên kết quả không đổi theo giờ chạy.
        offenders = {}
        for path in _python_files(TESTS_DIR):
            uses = _clock_uses(path, REAL_CLOCK)
            if uses:
                offenders[os.path.relpath(path, TESTS_DIR)] = uses
        self.assertFalse(offenders, 'Test còn đọc đồng hồ thật: %s' % offenders)

    def test_production_code_gets_today_only_from_the_dates_module(self):
        offenders = {}
        for path in _python_files(MODULE_DIR, skip_dirs=('tests', 'migrations')):
            if os.path.basename(path) == 'dates.py' and os.path.dirname(path) == MODULE_DIR:
                continue
            uses = _clock_uses(path, PRODUCTION_FORBIDDEN)
            if uses:
                offenders[os.path.relpath(path, MODULE_DIR)] = uses
        self.assertFalse(offenders, 'Còn tính "hôm nay" ngoài dates.py: %s' % offenders)

    # ---------------------------------------------------------------- hàm ngày
    def test_bangkok_day_is_the_same_at_00_30_and_08_00(self):
        for instant in (AT_0030, AT_0800):
            with self.subTest(instant=instant), freeze_time(instant):
                self.assertEqual(dates.bangkok_today(self.env), DAY)

    def test_redefining_the_version_date_keeps_its_original_attributes(self):
        """Chỉ mặc định được đổi: bắt buộc, theo dõi và nhóm quyền của `hr` phải còn nguyên (mở rộng bằng _inherit)."""
        field = self.env['hr.version']._fields['date_version']
        self.assertTrue(field.required)
        self.assertTrue(field.tracking)
        self.assertEqual(field.groups, 'hr.group_hr_user')

    # ---------------------------------------------------------------- kịch bản dùng chung
    def _new_version_becomes_current(self):
        version = self.emp.create_version({'date_version': DAY, 'department_id': self.dept_b.id})
        self.emp.invalidate_recordset()
        self.assertEqual(self.emp.current_version_id, version)
        self.assertEqual(self.emp.current_version_id.date_version, DAY)
        self.assertEqual(self.emp.sudo().department_id, self.dept_b)

    def _get_version_without_date_uses_the_bangkok_day(self):
        version = self.emp.create_version({'date_version': DAY, 'department_id': self.dept_b.id})
        self.assertEqual(self.emp._get_version(), version)

    def _new_version_default_date_is_the_bangkok_day(self):
        self.assertEqual(self.env['hr.version'].default_get(['date_version'])['date_version'], DAY)

    def _transfer_effective_today_changes_the_unit_at_once(self):
        record = self.Transfer.with_user(self.manager).create({
            'employee_id': self.emp.id, 'department_to': self.dept_b.id, 'effective_date': DAY,
            'decision_no': 'QĐ-H1'})
        record.with_user(self.manager).action_confirm()
        self.assertEqual(self.Transfer._cron_apply_due_transfers(), 1)
        self.assertEqual(record.state, 'applied')
        self.emp.invalidate_recordset()
        self.assertEqual(self.emp.current_version_id, record.version_id)
        self.assertEqual(self.emp.sudo().department_id, self.dept_b)

    def _model_defaults_use_the_bangkok_day(self):
        post = self.env['edu.hr.concurrent.post'].default_get(['date_from'])
        transfer = self.Transfer.default_get(['effective_date'])
        self.assertEqual(post['date_from'], DAY)
        self.assertEqual(transfer['effective_date'], DAY)

    def _status_date_of_the_bangkok_day_is_not_future(self):
        self.emp2.with_context(tz='UTC').write({
            'work_status': 'resigned', 'work_status_date': DAY, 'work_status_reason': 'Thôi việc'})
        self.assertEqual(self.emp2.work_status, 'resigned')

    def _import_status_date_of_the_bangkok_day_is_not_future(self):
        self.import_units()
        headers = list(STAFF_HEADERS) + ['Trạng thái nhân sự', 'Ngày hiệu lực trạng thái', 'Lý do trạng thái']
        row = ['9901', 'Người Thử H1', '9901@t.vn', 'K_KT', 'K_KT', '', 1, 0,
               'Đã nghỉ việc', DAY.strftime('%d/%m/%Y'), 'Thôi việc']
        wiz = self.run_import('staff', self.xlsx(headers, [row]), confirm=False)
        self.assertEqual(wiz.line_ids.action, 'create', wiz.line_ids.message)

    def _daily_hr_cron_uses_the_bangkok_day(self):
        self.emp.create_version({'date_version': DAY, 'department_id': self.dept_b.id})
        self.env['hr.employee']._cron_update_current_version_id()
        self.emp.invalidate_recordset()
        self.assertEqual(self.emp.current_version_id.date_version, DAY)

    def _run_at(self, instant, scenario):
        with freeze_time(instant):
            getattr(self, scenario)()

    # Mỗi kịch bản chạy hai lần: lúc 00:30 (ngày Bangkok ≠ ngày UTC) và lúc 08:00 (hai ngày trùng nhau).
    def test_new_version_becomes_current_at_00_30(self):
        self._run_at(AT_0030, '_new_version_becomes_current')

    def test_new_version_becomes_current_at_08_00(self):
        self._run_at(AT_0800, '_new_version_becomes_current')

    def test_get_version_without_date_at_00_30(self):
        self._run_at(AT_0030, '_get_version_without_date_uses_the_bangkok_day')

    def test_get_version_without_date_at_08_00(self):
        self._run_at(AT_0800, '_get_version_without_date_uses_the_bangkok_day')

    def test_new_version_default_date_at_00_30(self):
        self._run_at(AT_0030, '_new_version_default_date_is_the_bangkok_day')

    def test_new_version_default_date_at_08_00(self):
        self._run_at(AT_0800, '_new_version_default_date_is_the_bangkok_day')

    def test_transfer_effective_today_at_00_30(self):
        self._run_at(AT_0030, '_transfer_effective_today_changes_the_unit_at_once')

    def test_transfer_effective_today_at_08_00(self):
        self._run_at(AT_0800, '_transfer_effective_today_changes_the_unit_at_once')

    def test_model_defaults_at_00_30(self):
        self._run_at(AT_0030, '_model_defaults_use_the_bangkok_day')

    def test_model_defaults_at_08_00(self):
        self._run_at(AT_0800, '_model_defaults_use_the_bangkok_day')

    def test_status_date_of_the_day_at_00_30(self):
        self._run_at(AT_0030, '_status_date_of_the_bangkok_day_is_not_future')

    def test_status_date_of_the_day_at_08_00(self):
        self._run_at(AT_0800, '_status_date_of_the_bangkok_day_is_not_future')

    def test_import_status_date_of_the_day_at_00_30(self):
        self._run_at(AT_0030, '_import_status_date_of_the_bangkok_day_is_not_future')

    def test_import_status_date_of_the_day_at_08_00(self):
        self._run_at(AT_0800, '_import_status_date_of_the_bangkok_day_is_not_future')

    def test_daily_hr_cron_at_00_30(self):
        self._run_at(AT_0030, '_daily_hr_cron_uses_the_bangkok_day')

    def test_daily_hr_cron_at_08_00(self):
        self._run_at(AT_0800, '_daily_hr_cron_uses_the_bangkok_day')

    # ---------------------------------------------------------------- qua nửa đêm Bangkok
    def test_five_minute_cron_makes_a_future_version_current_at_bangkok_midnight(self):
        with freeze_time('2026-12-10 16:50:00'):                       # 23:50 ngày 10/12 giờ Bangkok
            self.emp.create_version({'date_version': DAY, 'department_id': self.dept_b.id})
            self.assertEqual(self.emp.current_version_id.date_version, FIRST_DAY)
        with freeze_time('2026-12-10 16:59:59'):                       # còn 1 giây nữa mới sang ngày 11
            self.Transfer._cron_apply_due_transfers()
            self.emp.invalidate_recordset()
            self.assertEqual(self.emp.sudo().department_id, self.dept_a)
        with freeze_time('2026-12-10 17:00:00'):                       # 00:00 ngày 11/12 giờ Bangkok
            self.Transfer._cron_apply_due_transfers()
            self.emp.invalidate_recordset()
            self.assertEqual(self.emp.current_version_id.date_version, DAY)
            self.assertEqual(self.emp.sudo().department_id, self.dept_b)

    def test_midnight_refresh_is_idempotent_and_leaves_up_to_date_records_alone(self):
        with freeze_time(AT_0800):
            self.Transfer._cron_apply_due_transfers()
            before = {e.id: e.current_version_id.id for e in self.emp | self.emp2}
            self.Transfer._cron_apply_due_transfers()
            after = {e.id: e.current_version_id.id for e in self.emp | self.emp2}
        self.assertEqual(before, after)
