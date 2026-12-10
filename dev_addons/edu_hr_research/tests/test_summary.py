"""GĐ3: tổng hợp giờ NCKH theo năm học (công thức sau quyết định Q6–Q8 ngày 10/12/2026), khóa và mở khóa kèm lý do."""
from datetime import date

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .record_common import RecordCase


class SummaryCase(RecordCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Sum = cls.env['edu.hr.research.summary'].with_user(cls.admin)       # ORM trực tiếp chỉ Admin kiêm Phụ trách

    def approved(self, parts=None, year=None, activity=None, **extra):
        """Tạo bản ghi, gửi duyệt và duyệt (Admin). Mặc định: A1 vai chính, A2 thành viên, H=800 → 520 và 280 giờ."""
        record = self.make_record(activity=activity, year=year, parts=parts or [(self.emp_a, 'main'), (self.emp_a2, 'member')],
                                  **extra)
        record.action_submit()
        record.action_approve()
        return record

    def row(self, employee, year=None):
        return self.Sum.search([('employee_id', '=', employee.id), ('year_id', '=', (year or self.year).id)])


@tagged('post_install', '-at_install', 'edu_hr_research')
class TestSummary(SummaryCase):

    # ---------------------------------------------------------------- tổng giờ theo bản ghi đã duyệt
    def test_rows_are_created_and_totalled_when_a_record_is_approved(self):
        self.assertFalse(self.row(self.emp_a))
        record = self.approved()
        self.assertEqual(record.state, 'approved')
        first, second = self.row(self.emp_a), self.row(self.emp_a2)
        self.assertAlmostEqual(first.total_hours, 520)
        self.assertAlmostEqual(second.total_hours, 280)
        self.assertEqual((first.record_count, second.record_count), (1, 1))
        self.assertEqual(first.result, 'no_quota')         # chưa nhập định mức thì chưa đánh giá

    def test_only_approved_records_with_hcmute_affiliation_count(self):
        self.approved(hcmute_affiliated=False, name='Ngoài ghi danh')
        self.assertAlmostEqual(self.row(self.emp_a).total_hours, 0)
        pending = self.make_record(parts=[(self.emp_a, 'main')], name='Chờ duyệt')
        pending.action_submit()
        self.assertAlmostEqual(self.row(self.emp_a).total_hours, 0)
        pending.action_approve()
        self.assertAlmostEqual(self.row(self.emp_a).total_hours, 800)
        self.assertEqual(self.row(self.emp_a).record_count, 1)

    def test_reopening_a_record_removes_its_hours_and_approving_again_restores_them(self):
        record = self.approved(parts=[(self.emp_a, 'main')])
        self.assertAlmostEqual(self.row(self.emp_a).total_hours, 800)
        record._do_reopen('Sửa số liệu')
        self.assertAlmostEqual(self.row(self.emp_a).total_hours, 0)
        self.assertEqual(self.row(self.emp_a).record_count, 0)
        record.action_submit()
        record.action_approve()
        self.assertAlmostEqual(self.row(self.emp_a).total_hours, 800)

    def test_hours_are_summed_over_records_and_kept_per_year(self):
        self.approved(parts=[(self.emp_a, 'main')])
        self.approved(parts=[(self.emp_a, 'main')], activity=self.act_equal, name='Hoạt động khác', people=1)
        self.assertAlmostEqual(self.row(self.emp_a).total_hours, 800 + 300)
        self.assertEqual(self.row(self.emp_a).record_count, 2)
        self.assertFalse(self.row(self.emp_a, self.old_year))      # năm khác không bị lẫn

    def test_recompute_action_repairs_a_stale_total(self):
        self.approved(parts=[(self.emp_a, 'main')])
        row = self.row(self.emp_a)
        self.env.cr.execute('UPDATE edu_hr_research_summary SET total_hours = 1 WHERE id = %s', [row.id])
        row.invalidate_recordset()
        self.assertAlmostEqual(row.total_hours, 1)
        row.with_user(self.admin).action_recompute()
        row.invalidate_recordset()
        self.assertAlmostEqual(row.total_hours, 800)

    # ---------------------------------------------------------------- công thức
    def test_formula_effective_quota_balance_and_result(self):
        self.approved(parts=[(self.emp_a, 'main')])                     # 800 giờ
        row = self.row(self.emp_a)
        row.write({'quota': 600})
        self.assertAlmostEqual(row.effective_quota, 600)
        self.assertAlmostEqual(row.balance, 200)
        self.assertAlmostEqual(row.surplus_hours, 200)
        self.assertEqual(row.result, 'done')
        row.write({'quota': 900})
        self.assertAlmostEqual(row.balance, -100)
        self.assertAlmostEqual(row.surplus_hours, 0)
        self.assertEqual(row.result, 'not_done')
        row.write({'reduction_rate': 0.5, 'reduction_reason': 'Đi học tiến sĩ'})
        self.assertAlmostEqual(row.effective_quota, 450)
        row.write({'concurrent_rate': 0.8})
        self.assertAlmostEqual(row.effective_quota, 900 * 0.5 * 0.8)    # 360
        self.assertEqual(row.result, 'done')
        row.write({'concurrent_rate': 0})                                # 0 là không kiêm nhiệm
        self.assertAlmostEqual(row.effective_quota, 450)

    def test_exactly_meeting_the_quota_is_done_and_full_exemption_is_done(self):
        self.approved(parts=[(self.emp_a, 'main')])
        row = self.row(self.emp_a)
        row.write({'quota': 800})
        self.assertEqual((row.result, row.balance), ('done', 0))
        row.write({'quota': 1200, 'reduction_rate': 1.0, 'reduction_reason': 'Miễn toàn bộ'})
        self.assertAlmostEqual(row.effective_quota, 0)
        self.assertEqual(row.result, 'done')

    def test_no_carry_over_between_years(self):
        """Q6: giờ dư chỉ ghi nhận ở năm học đó; năm sau bắt đầu từ 0 giờ và không mang giờ dư cũ sang."""
        self.approved(parts=[(self.emp_a, 'main')])
        old_row = self.row(self.emp_a)
        old_row.write({'quota': 600})
        self.assertAlmostEqual(old_row.surplus_hours, 200)
        self.assertNotIn('carried_hours', self.env['edu.hr.research.summary']._fields)
        self.assertNotIn('carry_forward', self.env['edu.hr.research.summary']._fields)
        next_year = self.Year.create({'name': '2027-2028', 'date_start': date(2027, 8, 22), 'date_end': date(2028, 7, 15)})
        next_row = self.Sum.create({
            'employee_id': self.emp_a.id, 'year_id': next_year.id, 'quota': 600})
        self.assertAlmostEqual(next_row.total_hours, 0)
        self.assertAlmostEqual(next_row.balance, -600)
        self.assertEqual(next_row.result, 'not_done')

    def test_there_is_no_multiplier_or_regime_field(self):
        """Q7, Q8: không có hệ số nhân tổng giờ, không có chế độ làm việc."""
        fields_ = self.env['edu.hr.research.summary']._fields
        for name in ('work_regime', 'multiplier', 'coefficient', 'regime2_check', 'min_new_hours'):
            self.assertNotIn(name, fields_)

    # ---------------------------------------------------------------- ràng buộc
    def test_constraints(self):
        row = self.Sum.create({'employee_id': self.emp_a.id, 'year_id': self.year.id})
        with self.assertRaises(Exception):                 # trùng (nhân sự, năm học)
            with self.env.cr.savepoint():
                self.Sum.create({'employee_id': self.emp_a.id, 'year_id': self.year.id})
        for vals in ({'quota': -1}, {'reduction_rate': 1.5, 'reduction_reason': 'x'},
                     {'reduction_rate': -0.1}, {'concurrent_rate': 1.2}, {'quota': 1e9}):
            with self.assertRaises(Exception):
                with self.env.cr.savepoint():
                    row.write(vals)
        with self.assertRaises(ValidationError):           # có miễn giảm thì phải có lý do
            row.write({'reduction_rate': 0.25})
        row.write({'reduction_rate': 0.25, 'reduction_reason': '  Đi   học  '})
        self.assertEqual(row.reduction_reason, 'Đi học')

    def test_identity_cannot_change_and_row_with_records_cannot_be_deleted(self):
        self.approved(parts=[(self.emp_a, 'main')])
        row = self.row(self.emp_a)
        with self.assertRaises(UserError):
            row.write({'employee_id': self.emp_a2.id})
        with self.assertRaises(UserError):
            row.write({'year_id': self.old_year.id})
        with self.assertRaises(UserError):
            row.unlink()
        empty = self.Sum.create({'employee_id': self.emp_b.id, 'year_id': self.year.id})
        empty.unlink()
        self.assertFalse(empty.exists())

    # ---------------------------------------------------------------- quyền
    def test_only_admin_edits_summaries_others_cannot_even_read(self):
        self.approved(parts=[(self.emp_a, 'main')])
        row = self.row(self.emp_a)
        for user in (self.u_a, self.head_a, self.deputy_sa, self.rector):
            with self.assertRaises(AccessError):
                row.with_user(user).read(['quota'])
            with self.assertRaises(AccessError):
                row.with_user(user).write({'quota': 1})
            with self.assertRaises(AccessError):
                self.env['edu.hr.research.summary'].with_user(user).create({
                    'employee_id': self.emp_b.id, 'year_id': self.year.id})
        with self.assertRaises(AccessError):
            self.env['edu.hr.research.summary'].with_user(self.u_a).search([])

    def test_non_admin_hr_manager_group_member_cannot_write(self):
        manager = self._make_user('sum_manager_only', [self.env.ref('edu_hr.group_edu_hr_manager').id])
        self.assertFalse(manager._edu_is_hr_admin())
        row = self.Sum.create({'employee_id': self.emp_a.id, 'year_id': self.year.id})
        with self.assertRaises(AccessError):
            row.with_user(manager).write({'quota': 600})

    # ---------------------------------------------------------------- tạo hàng loạt
    def test_generate_creates_rows_for_active_lecturers_once(self):
        self.emp_a2.write({'is_lecturer': False, 'is_staff': True})
        resigned = self.env['hr.employee'].create({'name': 'Giảng viên cũ', 'staff_code': 'F-OLD', 'is_lecturer': True,
                                                   'department_id': self.subject_a.id})
        self.env['hr.employee'].browse(resigned.id).sudo().write({'active': False})
        created = self.Sum._generate(self.year)
        rows = self.Sum.search([('year_id', '=', self.year.id)])
        self.assertEqual(created, len(rows))
        self.assertIn(self.emp_a, rows.employee_id)
        self.assertNotIn(self.emp_a2, rows.employee_id)         # chỉ giảng viên
        self.assertNotIn(resigned, rows.employee_id)            # chỉ người đang công tác
        self.assertEqual(self.Sum._generate(self.year), 0)

    def test_generate_button_is_admin_only_and_needs_open_year(self):
        manager = self._make_user('gen_manager_only', [self.env.ref('edu_hr.group_edu_hr_manager').id])
        with self.assertRaises(AccessError):
            self.year.with_user(manager).action_generate_summaries()
        self.year.with_user(self.admin).action_generate_summaries()
        self.old_year.with_user(self.admin).action_lock()
        with self.assertRaises(UserError):
            self.old_year.with_user(self.admin).action_generate_summaries()


@tagged('post_install', '-at_install', 'edu_hr_research')
class TestYearLock(SummaryCase):

    def test_locked_year_freezes_summary_and_records(self):
        record = self.approved(parts=[(self.emp_a, 'main')])
        row = self.row(self.emp_a)
        self.year.with_user(self.admin).action_lock()
        with self.assertRaises(UserError):
            row.write({'quota': 600})
        with self.assertRaises(UserError):
            self.Sum.create({'employee_id': self.emp_b.id, 'year_id': self.year.id})
        with self.assertRaises(UserError):
            record._do_reopen('Không được khi năm học khóa')
        self.assertAlmostEqual(row.total_hours, 800)
        self.year.with_user(self.admin)._do_unlock('Cần sửa định mức sau khi khóa')
        row.write({'quota': 600})
        self.assertEqual(row.result, 'done')

    def test_unlock_needs_a_reason_and_goes_through_the_dialog(self):
        year = self.old_year
        year.with_user(self.admin).action_lock()
        action = year.with_user(self.admin).action_unlock()
        self.assertEqual(action['res_model'], 'edu.hr.academic.year.unlock.wizard')
        self.assertEqual(year.state, 'locked')                    # chỉ mở hộp thoại, chưa mở khóa
        for reason in (False, '', '   ', 'abc'):
            with self.assertRaises(ValidationError):
                year.with_user(self.admin)._do_unlock(reason)
        with self.assertRaises(ValidationError):
            year.with_user(self.admin)._do_unlock('x' * 1001)
        self.assertEqual(year.state, 'locked')
        wizard = self.env['edu.hr.academic.year.unlock.wizard'].with_user(self.admin).create({
            'year_id': year.id, 'reason': '  Bổ sung   công trình quên kê khai  '})
        wizard.action_confirm()
        self.assertEqual(year.state, 'open')

    def test_lock_history_records_who_when_and_why_and_cannot_be_altered(self):
        year = self.old_year
        year.with_user(self.admin).action_lock()
        year.with_user(self.admin)._do_unlock('Bổ sung công trình quên kê khai')
        logs = year.lock_log_ids.sorted('id')
        self.assertEqual(logs.mapped('action'), ['lock', 'unlock'])
        self.assertFalse(logs[0].reason)
        self.assertEqual(logs[1].reason, 'Bổ sung công trình quên kê khai')
        self.assertEqual(logs.user_id, self.admin)
        self.assertTrue(all(logs.mapped('create_date')))
        with self.assertRaises(UserError):
            logs.write({'reason': 'sửa lén'})
        with self.assertRaises(UserError):
            logs.unlink()
        with self.assertRaises(AccessError):
            logs.with_user(self.admin).create({'year_id': year.id, 'action': 'lock', 'user_id': self.admin.id})
        body = ' '.join(str(text) for text in year.message_ids.mapped('body'))
        self.assertIn('Bổ sung công trình quên kê khai', body)

    def test_only_admin_unlocks_even_with_a_reason(self):
        manager = self._make_user('unlock_manager_only', [self.env.ref('edu_hr.group_edu_hr_manager').id])
        year = self.old_year
        year.with_user(self.admin).action_lock()
        with self.assertRaises(AccessError):
            year.with_user(manager)._do_unlock('Có lý do nhưng không phải Admin')
        with self.assertRaises(AccessError):
            year.with_user(self.u_a)._do_unlock('Nhân sự thường')
        self.assertEqual(year.state, 'locked')
