import base64
import io
from datetime import date, datetime, timedelta

import openpyxl

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import TransactionCase
from odoo.tools import file_open


# ---------------------------------------------------------------------------------------------------
# Ngày của kịch bản test (đóng băng bằng freezegun) được DỊCH theo ngày chạy thật, để kết quả không phụ thuộc
# việc ngày thật có trùng/đi qua ngày trong kịch bản hay không. Dữ liệu dựng ở setUpClass mang ngày thật
# (hôm nay); kịch bản cứng ngày 12/2026 từng hỏng đúng ngày 05/12/2026 vì trùng ngày thật (lỗi `create_version`
# trả version cùng ngày). Mốc 05/12/2026 là ngày bộ test được viết/đã xanh: ngày kịch bản = ngày viết + (hôm nay − mốc),
# nên quan hệ tương đối giữa các ngày (hôm nay + 5 = "ngày 10/12") luôn giữ nguyên.
# ---------------------------------------------------------------------------------------------------
SCENARIO_ANCHOR = date(2026, 12, 5)
SCENARIO_SHIFT = timedelta(days=(fields.Date.today() - SCENARIO_ANCHOR).days)


def sd(year, month, day):
    """Ngày kịch bản (dịch theo ngày chạy thật)."""
    return date(year, month, day) + SCENARIO_SHIFT


def sdt(year, month, day, *time):
    """Ngày giờ kịch bản."""
    return datetime(year, month, day, *time) + SCENARIO_SHIFT


def st(text):
    """Chuỗi 'YYYY-MM-DD HH:MM:SS' kịch bản (dùng cho freeze_time)."""
    return (datetime.strptime(text, '%Y-%m-%d %H:%M:%S') + SCENARIO_SHIFT).strftime('%Y-%m-%d %H:%M:%S')

STAFF_HEADERS = [
    'Mã nhân sự', 'Họ và tên', 'Email', 'Mã đơn vị', 'Khoa', 'Bộ môn', 'Giảng viên', 'Chuyên viên',
]


def system_operation(env):
    """Cổng thao tác hệ thống (nhập lazy để module test vẫn nạp được khi mã chưa có)."""
    from odoo.addons.edu_hr.models.process import system_operation as op
    return op(env)


class EduHrCase(TransactionCase):
    """Dựng người dùng thật (Phụ trách nhân sự / người dùng thường) để kiểm tra cả phân quyền."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.manager = cls._make_user('hr_manager_test', [env.ref('edu_hr.group_edu_hr_manager').id])
        cls.plain = cls._make_user('plain_test', [
            env.ref('edu_hr.group_edu_hr_lecturer').id, env.ref('edu_hr.group_edu_hr_staff').id])

    @classmethod
    def _make_user(cls, login, group_ids):
        return cls.env['res.users'].with_context(
            no_reset_password=True, tracking_disable=True, mail_create_nosubscribe=True,
        ).create({
            'name': login,
            'login': '%s@test.local' % login,
            'email': '%s@test.local' % login,
            'group_ids': [(6, 0, group_ids)],
        })

    def assertDenied(self, func, msg=''):
        """Thao tác phải bị từ chối (AccessError/UserError, hoặc lỗi trường không tồn tại)."""
        try:
            with self.env.cr.savepoint():
                func()
        except (UserError, ValueError, KeyError):
            return
        self.fail('Thao tác lẽ ra phải bị từ chối. %s' % msg)

    # ---- Excel ----
    @staticmethod
    def xlsx(headers, rows, text_cols=()):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(headers)
        for row in rows:
            ws.append(row)
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    @staticmethod
    def sample(name):
        with file_open('edu_hr/static/xls/%s' % name, 'rb') as handle:
            return handle.read()

    def run_import(self, kind, data, user=None, confirm=True):
        wiz = self.env['edu.hr.import.wizard'].with_user(user or self.manager).create({
            'import_type': kind,
            'file': base64.b64encode(data),
            'filename': 'test.xlsx',
        })
        wiz.action_preview()
        if confirm:
            wiz.action_confirm()
        return wiz

    @staticmethod
    def lines(wiz):
        return {line.row_no: line for line in wiz.line_ids}

    def import_units(self):
        return self.run_import('unit', self.sample('du_lieu_don_vi_mau.xlsx'))

    def employee(self, code):
        return self.env['hr.employee'].with_context(active_test=False).search(
            [('staff_code', '=', code)])

    def department(self, code):
        return self.env['hr.department'].with_context(active_test=False).search(
            [('unit_code', '=', code)])
