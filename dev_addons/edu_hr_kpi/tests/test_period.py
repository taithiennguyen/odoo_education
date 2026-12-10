from datetime import date

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .sheet_common import SheetCase


@tagged('post_install', '-at_install', 'edu_hr_kpi')
class TestPeriod(SheetCase):

    def test_default_name_one_period_per_year_and_deadline_order(self):
        year2 = self._year(2040)
        period = self.Period.create({'year_id': year2.id})
        self.assertEqual(period.name, 'KPI năm học 2040-2041')
        self.assertEqual(period.state, 'draft')
        with mute_logger('odoo.sql_db'), self.assertRaises(Exception):
            with self.env.cr.savepoint():
                self.Period.create({'year_id': year2.id, 'name': 'Trùng năm'})
        with self.assertRaises(ValidationError):
            self.Period.create({'year_id': self._year(2041).id, 'self_deadline': date(2041, 9, 10),
                                'unit_deadline': date(2041, 9, 1)})

    def test_state_and_year_cannot_be_written_directly(self):
        with self.assertRaises(UserError):
            self.period.write({'state': 'running'})
        self.open_period()
        with self.assertRaises(UserError):
            self.period.write({'year_id': self._year(2042).id})
        with self.assertRaises(UserError):
            self.Period.create({'year_id': self._year(2043).id, 'state': 'locked'})

    def test_only_hr_admin_manages_periods(self):
        self.deny(self.Period.with_user(self.head_a).create, {'year_id': self._year(2044).id})
        self.deny(self.period.with_user(self.head_a).action_open)
        self.deny(self.period.with_user(self.u_a).write, {'name': 'Sửa lén'})

    def test_opening_needs_a_published_template(self):
        self.template_lecturer.action_retire()
        self.template_staff.action_retire()
        with self.assertRaises(UserError):
            self.period.action_open()
        self.assertEqual(self.period.state, 'draft')

    def test_open_generates_one_sheet_per_group_for_working_staff_only(self):
        self.open_period()
        self.assertEqual(self.period.state, 'running')
        self.assertTrue(self.period.opened_at)
        lecturers = self.Sheet.sudo().search([('period_id', '=', self.period.id), ('staff_group', '=', 'lecturer')]).employee_id
        staff = self.Sheet.sudo().search([('period_id', '=', self.period.id), ('staff_group', '=', 'staff')]).employee_id
        self.assertEqual(lecturers & self.fixture, self.emp_a | self.emp_a2 | self.emp_b | self.emp_both | self.emp_head_a | self.emp_dep)
        self.assertEqual(staff & self.fixture, self.emp_c | self.emp_fac_a | self.emp_both)
        self.assertFalse(self.sheet_of(self.emp_leave), 'Người Tạm nghỉ không sinh phiếu tự động')
        self.assertEqual(len(self.sheet_of(self.emp_both, 'lecturer') | self.sheet_of(self.emp_both, 'staff')), 2)

    def test_sheet_copies_criteria_and_snapshots_the_unit(self):
        self.open_period()
        sheet = self.sheet_of(self.emp_a)
        self.assertEqual((sheet.state, sheet.department_id, sheet.template_id), ('in_progress', self.subject_a, self.template_lecturer))
        self.assertEqual(sheet.line_ids.mapped('code'), ['GD', 'NCKH', 'KL'])
        self.assertEqual(sum(sheet.line_ids.mapped('weight')), 100)
        self.assertEqual(self.line(sheet, 'NCKH').source, 'research_hours')
        self.assertEqual(self.line(sheet, 'GD').target, 2.0)
        self.assertTrue(all(line.criterion_id for line in sheet.line_ids))

    def test_generation_is_idempotent_and_picks_up_new_joiners(self):
        self.open_period()
        before = self.Sheet.sudo().search_count([('period_id', '=', self.period.id)])
        self.period.action_generate_sheets()
        self.assertEqual(self.Sheet.sudo().search_count([('period_id', '=', self.period.id)]), before)
        newcomer = self.env['hr.employee'].create({
            'name': 'NS vào giữa kỳ', 'staff_code': 'K-NEW', 'is_lecturer': True, 'department_id': self.subject_b.id})
        self.period.action_generate_sheets()
        self.assertEqual(self.Sheet.sudo().search_count([('period_id', '=', self.period.id)]), before + 1)
        self.assertTrue(self.sheet_of(newcomer))

    def test_group_without_published_template_is_skipped_and_reported(self):
        self.template_staff.action_retire()
        self.open_period()
        self.assertFalse(self.sheet_of(self.emp_c, 'staff'))
        self.assertTrue(self.sheet_of(self.emp_a))
        self.assertIn('Chuyên viên', ' '.join(self.period.message_ids.mapped('body')))

    def test_admin_adds_a_sheet_by_hand_for_someone_on_leave(self):
        self.open_period()
        sheet = self.period.add_sheet(self.emp_leave, 'lecturer')
        self.assertEqual((sheet.employee_id, sheet.state), (self.emp_leave, 'in_progress'))
        with self.assertRaises(UserError):
            self.period.add_sheet(self.emp_leave, 'staff')    # không thuộc nhóm Chuyên viên

    def test_no_sheet_for_departed_or_archived_staff(self):
        self.open_period()
        gone = self.env['hr.employee'].create({
            'name': 'NS đã lưu trữ', 'staff_code': 'K-GONE', 'is_lecturer': True, 'department_id': self.subject_a.id})
        gone.active = False
        with self.assertRaises(UserError):
            self.period.add_sheet(gone, 'lecturer')

    def test_duplicate_sheet_is_rejected(self):
        self.open_period()
        with mute_logger('odoo.sql_db'), self.assertRaises(Exception):
            with self.env.cr.savepoint():
                self.period.add_sheet(self.emp_a, 'lecturer')

    def test_unit_snapshot_survives_a_transfer(self):
        self.open_period()
        self.emp_a.with_user(self.admin).write({'department_id': self.subject_b.id})
        self.assertEqual(self.sheet_of(self.emp_a).department_id, self.subject_a)

    def test_template_change_after_opening_does_not_touch_sheets(self):
        self.open_period()
        self.template_lecturer.action_retire()
        sheet = self.sheet_of(self.emp_a)
        self.assertEqual(len(sheet.line_ids), 3)
        self.assertEqual(sheet.template_id, self.template_lecturer)
        with self.assertRaises(UserError):
            self.template_lecturer.criterion_ids[:1].write({'weight': 10})

    def test_only_draft_period_can_be_deleted(self):
        draft = self.Period.create({'year_id': self._year(2045).id})
        draft.unlink()
        self.open_period()
        with self.assertRaises(UserError):
            self.period.unlink()

    def test_sheet_cannot_be_created_outside_a_running_period(self):
        with self.assertRaises(UserError):
            self.Sheet.with_user(self.admin).create({
                'period_id': self.period.id, 'employee_id': self.emp_a.id, 'staff_group': 'lecturer',
                'template_id': self.template_lecturer.id})
