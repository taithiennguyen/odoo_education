from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .sheet_common import SheetCase


@tagged('post_install', '-at_install', 'edu_hr_kpi')
class TestSheetSecurity(SheetCase):
    """Phiếu KPI là dữ liệu nhạy cảm: kiểm cả ORM, `read_group`, `export_data`, ghi trực tiếp và nhóm Phụ trách không phải Admin."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.period.action_open()
        cls.sheet = cls.sheet_of(cls, cls.emp_a)
        cls.line_gd = cls.line(cls, cls.sheet, 'GD')
        # Nhóm Phụ trách nhưng không phải quản trị hệ thống: không phải "Phụ trách nhân sự" theo định nghĩa I3.
        cls.manager_only = cls._make_user('k_manager_only', [
            cls.env.ref('base.group_user').id, cls.env.ref('edu_hr.group_edu_hr_manager').id])

    def test_ordinary_staff_cannot_touch_sheets_through_the_orm(self):
        for user in (self.u_a, self.head_a, self.rector, self.manager_only):
            Sheet = self.Sheet.with_user(user)
            Line = self.env['edu.hr.kpi.sheet.line'].with_user(user)
            Snapshot = self.env['edu.hr.kpi.line.research'].with_user(user)
            for label, call in (
                    ('search', lambda: Sheet.search([])), ('read', lambda: Sheet.browse(self.sheet.id).read(['state'])),
                    ('read_group', lambda: Sheet.read_group([], ['final_score:sum'], ['state'])),
                    ('_read_group', lambda: Sheet._read_group([], ['state'], ['__count'])),
                    ('export_data', lambda: Sheet.browse(self.sheet.id).export_data(['id', 'final_score'])),
                    ('write', lambda: Sheet.browse(self.sheet.id).write({'comment': 'x'})),
                    ('unlink', lambda: Sheet.browse(self.sheet.id).unlink()),
                    ('line search', lambda: Line.search([])),
                    ('line write', lambda: Line.browse(self.line_gd.id).write({'self_value': 1})),
                    ('line export', lambda: Line.browse(self.line_gd.id).export_data(['id', 'self_value'])),
                    ('snapshot search', lambda: Snapshot.search([]))):
                with self.subTest(user=user.login, call=label):
                    self.deny(call, exc=(AccessError, UserError))      # export_data từ chối bằng UserError

    def test_service_gate_is_not_open_to_clients(self):
        """Không có tham số hay context từ máy khách nào mở được cổng ghi."""
        self.deny(self.line_gd.with_user(self.u_a).with_context(kpi_operation=True, research_operation=True).write,
                  {'self_value': 1})

    def test_state_and_identity_cannot_be_written_directly_even_by_admin(self):
        sheet = self.sheet.with_user(self.admin)
        for vals in ({'state': 'evaluated'}, {'state': 'locked'}, {'evaluator_id': self.admin.id},
                     {'evaluated_at': '2026-12-10 00:00:00'}, {'return_reason': 'abc'}, {'submitted_at': '2026-12-10 00:00:00'}):
            with self.subTest(vals=vals):
                self.deny(sheet.write, vals, exc=UserError)
        for vals in ({'employee_id': self.emp_b.id}, {'period_id': self.period.id}, {'staff_group': 'staff'},
                     {'template_id': self.template_staff.id}, {'department_id': self.subject_b.id}):
            with self.subTest(vals=vals):
                self.deny(sheet.write, vals, exc=UserError)

    def test_sheet_values_follow_the_state_machine(self):
        sheet = self.sheet.with_user(self.admin)
        line = self.line_gd.with_user(self.admin)
        self.deny(line.write, {'unit_value': 1}, exc=UserError)          # chưa gửi nên chưa có kết quả xác nhận
        self.deny(sheet.write, {'comment': 'Nhận xét sớm'}, exc=UserError)
        line.write({'self_value': 1})
        sheet.action_submit()
        self.deny(line.write, {'self_value': 2}, exc=UserError)          # đã gửi
        line.write({'unit_value': 2})
        sheet.write({'comment': 'Nhận xét hợp lệ'})
        sheet.action_evaluate()
        self.deny(line.write, {'unit_value': 1}, exc=UserError)          # đã đánh giá
        self.deny(sheet.action_submit, exc=UserError)

    def test_only_hr_admin_uses_the_backend_buttons(self):
        for call in (self.sheet.with_user(self.manager_only).action_submit, self.sheet.with_user(self.u_a).action_evaluate,
                     self.sheet.with_user(self.head_a).action_return):
            self.deny(call)

    def test_snapshot_rows_cannot_be_changed_or_made_by_hand(self):
        self.approve_hours(self.emp_a)
        self.period.action_lock()
        snapshot = self.line(self.sheet, 'NCKH').research_line_ids
        self.assertTrue(snapshot)
        self.deny(snapshot.with_user(self.admin).write, {'hours': 1}, exc=UserError)
        self.deny(self.env['edu.hr.kpi.line.research'].with_user(self.admin).create, [{
            'line_id': self.line(self.sheet, 'NCKH').id, 'participant_id': snapshot.participant_id.id, 'hours': 1}],
            exc=UserError)

    def test_only_unstarted_sheets_of_a_running_period_can_be_deleted(self):
        extra = self.period.add_sheet(self.emp_leave, 'lecturer')
        extra.with_user(self.admin).unlink()
        self.sheet.with_user(self.admin).action_submit()
        self.deny(self.sheet.with_user(self.admin).unlink, exc=UserError)
        self.deny(self.line_gd.with_user(self.admin).unlink, exc=UserError)
