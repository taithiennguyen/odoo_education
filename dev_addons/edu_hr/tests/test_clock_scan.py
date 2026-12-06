"""Đợt H1 (bổ sung A): bộ quét AST chặn MỌI cách đọc đồng hồ thật, không chỉ bốn cách đầu.

Quy ước: mã sản phẩm lấy "ngày làm việc" duy nhất qua `dates.py`; dấu thời gian (`fields.Datetime.now`) vẫn dùng được trong
mã sản phẩm. Test thì không đọc đồng hồ thật dưới bất kỳ hình thức nào (kể cả `now()` trong câu SQL)."""
import importlib
import inspect
import os
import re
import sys

from odoo.tests import HttpCase, TransactionCase, tagged

from .common import EduHrCase

TESTS_DIR = os.path.dirname(__file__)
MODULE_DIR = os.path.dirname(TESTS_DIR)

# Ngoại lệ có chủ đích của mã sản phẩm (đường dẫn tương đối, mã hiệu) và lý do.
PRODUCTION_ALLOWED = {
    ('google_login.py', 'time.time'): 'hạn 600 giây của phiên đăng nhập Google, không phải ngày làm việc',
    ('models/hr_employee.py', 'sql:NOW()'): 'lệnh gán một lần cho cột deleted_at của dữ liệu cũ (khi nâng cấp)',
}


def scanner():
    return importlib.import_module('odoo.addons.edu_hr.tests.clock_scan')


def python_files(root, skip_dirs=()):
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in skip_dirs and d != '__pycache__']
        for name in files:
            if name.endswith('.py'):
                yield os.path.join(folder, name)


@tagged('post_install', '-at_install', 'edu_hr')
class TestClockScanner(EduHrCase):

    def tokens(self, source, timestamps=False):
        return sorted({token for token, _line in scanner().scan_source(source, include_timestamps=timestamps)})

    # ---------------------------------------------------------------- bộ quét bắt được những gì
    def test_scanner_catches_every_way_of_reading_the_working_date(self):
        cases = {
            'fields.Date.today()': 'Date.today',
            'default = fields.Date.today': 'Date.today',
            'fields.Date.context_today(self)': 'Date.context_today',
            'date.today()': 'date.today',
            'datetime.date.today()': 'date.today',
            'datetime.today()': 'datetime.today',
            'datetime.datetime.now()': 'datetime.now',
            'datetime.utcnow()': 'datetime.utcnow',
            'time.time()': 'time.time',
            'time.localtime()': 'time.localtime',
            'time.gmtime()': 'time.gmtime',
            'time.strftime("%Y")': 'time.strftime',
            'time.ctime()': 'time.ctime',
            'time.asctime()': 'time.asctime',
            'from time import time': 'from time import time',
            'from time import localtime as lt': 'from time import localtime',
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(self.tokens(source), [expected])

    def test_scanner_catches_the_clock_inside_sql_text(self):
        for sql in ('now()', 'NOW ()', 'CURRENT_DATE', 'current_timestamp', 'CURRENT_TIME', 'localtimestamp',
                    'clock_timestamp()', 'statement_timestamp()', 'transaction_timestamp()'):
            with self.subTest(sql=sql):
                found = self.tokens('cr.execute("UPDATE t SET d = %s WHERE x")' % sql)
                self.assertEqual(len(found), 1)
                self.assertTrue(found[0].startswith('sql:'), found)

    def test_scanner_ignores_docstrings_and_unrelated_code(self):
        source = '"""Tính theo now() của máy chủ."""\n\ndef f():\n    """CURRENT_DATE trong chú thích."""\n    return 1 + 2\n'
        self.assertEqual(self.tokens(source), [])
        self.assertEqual(self.tokens('from datetime import date, timedelta\nx = date(2026, 12, 10) + timedelta(days=1)'), [])
        self.assertEqual(self.tokens('time.sleep(1)\nx.time\nclock.time()'), [])

    def test_timestamps_are_allowed_in_production_but_not_in_tests(self):
        for source in ('fields.Datetime.now()', 'fields.Datetime.today()'):
            with self.subTest(source=source):
                self.assertEqual(self.tokens(source, timestamps=False), [])
                self.assertEqual(len(self.tokens(source, timestamps=True)), 1)

    # ---------------------------------------------------------------- áp dụng vào mã thật
    def test_production_code_has_no_clock_reads_outside_the_documented_exceptions(self):
        found = {}
        for path in python_files(MODULE_DIR, skip_dirs=('tests', 'migrations')):
            relative = os.path.relpath(path, MODULE_DIR).replace(os.sep, '/')
            if relative == 'dates.py':
                continue
            with open(path, encoding='utf-8') as handle:
                tokens = {token for token, _line in scanner().scan_source(handle.read(), include_timestamps=False)}
            tokens = {t for t in tokens if (relative, t) not in PRODUCTION_ALLOWED}
            if tokens:
                found[relative] = sorted(tokens)
        self.assertFalse(found, 'Mã sản phẩm còn đọc đồng hồ thật: %s' % found)

    def test_the_documented_exceptions_still_exist(self):
        """Ngoại lệ lỗi thời (mã đã đổi) phải bị xóa khỏi danh sách, nếu không danh sách trở thành lỗ hổng."""
        for (relative, token), reason in PRODUCTION_ALLOWED.items():
            with self.subTest(file=relative, token=token):
                with open(os.path.join(MODULE_DIR, relative), encoding='utf-8') as handle:
                    tokens = {t for t, _line in scanner().scan_source(handle.read())}
                self.assertIn(token, tokens, reason)

    def test_tests_do_not_read_the_clock_in_any_way(self):
        found = {}
        for path in python_files(TESTS_DIR):
            if os.path.basename(path) in ('test_clock_scan.py', 'clock_scan.py'):
                continue            # chính bộ quét: chứa các đoạn mã mẫu và mẫu regex dạng chuỗi
            with open(path, encoding='utf-8') as handle:
                tokens = sorted({t for t, _line in scanner().scan_source(handle.read(), include_timestamps=True)})
            if tokens:
                found[os.path.relpath(path, TESTS_DIR)] = tokens
        self.assertFalse(found, 'Test còn đọc đồng hồ thật: %s' % found)

    def test_every_non_browser_test_class_runs_on_the_frozen_clock(self):
        """Lớp TransactionCase không đi qua EduHrCase phải tự đóng băng đồng hồ (freeze_class_clock) nếu chạm tới ngày."""
        touches_day = re.compile(r'_scope_today|bangkok_today|context_today|_cron_|fields\.Date|date_version')
        offenders = []
        for name, module in sorted(sys.modules.items()):
            if not name.startswith('odoo.addons.edu_hr.tests.') or module is None:
                continue
            for cls_name, cls in vars(module).items():
                if not inspect.isclass(cls) or cls.__module__ != name or not issubclass(cls, TransactionCase):
                    continue
                if issubclass(cls, (HttpCase, EduHrCase)):
                    continue
                source = inspect.getsource(cls)
                if touches_day.search(source) and 'freeze_class_clock' not in source:
                    offenders.append('%s.%s' % (name.rsplit('.', 1)[-1], cls_name))
        self.assertFalse(offenders, 'Lớp test chạm tới ngày nhưng không đóng băng đồng hồ: %s' % offenders)
