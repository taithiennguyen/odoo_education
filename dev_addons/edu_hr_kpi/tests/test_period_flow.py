from datetime import date

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .sheet_common import SheetCase


@tagged('post_install', '-at_install', 'edu_hr_kpi')
class TestPeriodFlow(SheetCase):
    """Một kỳ đi hết các bước: tự đánh giá → gửi → đơn vị đánh giá → Admin khóa; số liệu NCKH được chụp."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.period.action_open()

    def test_full_flow_from_self_assessment_to_locked_period(self):
        record = self.approve_hours(self.emp_a)                           # 800 giờ NCKH
        sheet = self.sheet_of(self.emp_a)
        overview = self.call_kpi(self.u_a, 'get_overview')
        self.assertEqual([row['id'] for row in overview['my_sheets']], [sheet.id])
        self.assertEqual(overview['period']['state'], 'running')
        self.assertFalse(overview['can_evaluate'])

        detail = self.submit_flow(self.u_a, self.emp_a, GD=2, KL=1)
        self.assertEqual(detail['state'], 'submitted')
        self.assertAlmostEqual(sheet.self_score, 100.0)

        listing = self.call_kpi(self.head_a, 'list_unit_sheets', self.period.id)
        row = next(r for r in listing['rows'] if r['id'] == sheet.id)
        self.assertTrue(row['caps']['evaluate'])
        view = self.call_kpi(self.head_a, 'get_sheet', sheet.id)
        manual = {line['code']: line['id'] for line in view['lines'] if line['can_confirm']}
        self.assertEqual(set(manual), {'GD', 'KL'})
        done = self.call_kpi(self.head_a, 'evaluate_sheet', sheet.id,
                             [{'line_id': manual['GD'], 'value': 1}, {'line_id': manual['KL'], 'value': 1}],
                             'Hoàn thành tốt nhiệm vụ.')
        self.assertEqual(done['state'], 'evaluated')
        self.assertAlmostEqual(sheet.unit_score, 20 + 40 + 20)
        self.assertEqual((sheet.final_score, sheet.rating_name, sheet.evaluator_id), (80.0, 'Tốt', self.head_a))
        # Chủ phiếu chưa thấy kết quả của đơn vị khi kỳ chưa khóa.
        mine = self.call_kpi(self.u_a, 'get_sheet', sheet.id)
        self.assertNotIn('final_score', mine)
        self.assertNotIn('rating', mine)
        self.assertEqual(mine['comment'], '')
        self.assertTrue(all('unit_points' not in line and 'unit_value' not in line for line in mine['lines']))

        # Khóa kỳ: điểm cố định, giờ NCKH được chụp, chủ phiếu thấy kết quả.
        self.period.action_lock()
        self.assertEqual((self.period.state, sheet.state), ('locked', 'locked'))
        snapshot = self.line(sheet, 'NCKH').research_line_ids
        self.assertEqual(snapshot.participant_id, record.participant_ids)
        self.assertAlmostEqual(sum(snapshot.mapped('hours')), 800.0)
        after = self.call_kpi(self.u_a, 'get_sheet', sheet.id)
        self.assertEqual((after['final_score'], after['rating'], after['comment']), (80.0, 'Tốt', 'Hoàn thành tốt nhiệm vụ.'))
        # Sửa NCKH sau khi khóa không đổi điểm.
        record._do_reopen('Rút công trình sau khi khóa kỳ')
        self.assertAlmostEqual(self.line(sheet, 'NCKH').research_value, 800.0)
        self.assertEqual((sheet.final_score, sheet.rating_name), (80.0, 'Tốt'))
        self.assertAlmostEqual(self.line(sheet, 'NCKH').unit_points, 40.0)

    def test_locking_a_period_with_unevaluated_sheets_leaves_them_without_a_final_score(self):
        self.submit_flow(self.u_a2, self.emp_a2, GD=2, KL=1)
        self.period.action_lock()
        sheet = self.sheet_of(self.emp_a2)
        self.assertEqual((sheet.state, sheet.final_score, sheet.rating_name, sheet.evaluated_at), ('locked', 0.0, '', False))
        untouched = self.sheet_of(self.emp_b)
        self.assertEqual(untouched.state, 'locked')

    def test_locked_period_freezes_everything(self):
        self.period.action_lock()
        sheet = self.sheet_of(self.emp_a)
        for call in (lambda: self.period.action_lock(), lambda: self.period.action_open(),
                     lambda: self.period.action_generate_sheets(), lambda: self.period.add_sheet(self.emp_leave, 'lecturer'),
                     lambda: self.period.write({'name': 'Đổi tên sau khóa'}),
                     lambda: self.line(sheet, 'GD').write({'self_value': 1}),
                     lambda: self.line(sheet, 'NCKH').write({'override_value': 1, 'override_reason': 'Sửa sau khi khóa'}),
                     lambda: sheet.write({'comment': 'Sửa sau khi khóa'}), lambda: sheet.unlink()):
            self.deny(call, exc=(UserError, AccessError))

    def test_returned_sheet_goes_back_to_the_owner_and_can_be_resubmitted(self):
        sheet = self.sheet_of(self.emp_a)
        self.submit_flow(self.u_a, self.emp_a, GD=1, KL=1)
        self.denied_kpi(self.head_a, 'return_sheet', sheet.id, '  ')
        self.denied_kpi(self.head_a, 'return_sheet', sheet.id, 'abc')
        returned = self.call_kpi(self.head_a, 'return_sheet', sheet.id, 'Thiếu số liệu hướng dẫn đề tài')
        self.assertEqual((returned['state'], sheet.state, sheet.evaluator_id), ('returned', 'returned', self.head_a))
        seen = self.call_kpi(self.u_a, 'get_sheet', sheet.id)
        self.assertEqual(seen['return_reason'], 'Thiếu số liệu hướng dẫn đề tài')
        self.assertTrue(seen['caps']['edit'])
        again = self.submit_flow(self.u_a, self.emp_a, GD=2, KL=1)
        self.assertEqual(again['state'], 'submitted')
        self.assertFalse(sheet.return_reason)
        self.assertFalse(sheet.evaluator_id)

    def test_unit_value_starts_from_the_self_value_when_submitted(self):
        self.submit_flow(self.u_a, self.emp_a, GD=1.5, KL=1)
        sheet = self.sheet_of(self.emp_a)
        self.assertAlmostEqual(self.line(sheet, 'GD').unit_value, 1.5)
        self.assertAlmostEqual(sheet.unit_score, sheet.self_score)

    def test_evaluation_can_change_the_self_declared_value(self):
        self.submit_flow(self.u_a, self.emp_a, GD=2, KL=1)
        sheet = self.sheet_of(self.emp_a)
        detail = self.call_kpi(self.head_a, 'get_sheet', sheet.id)
        self.call_kpi(self.head_a, 'evaluate_sheet', sheet.id, self.values(detail, GD=0, KL=0), '')
        self.assertAlmostEqual(sheet.self_score, 60.0)
        self.assertAlmostEqual(sheet.unit_score, 0.0)
        self.assertEqual(sheet.rating_name, 'Chưa đạt')

    def test_overdue_flags_are_informational(self):
        self.period.write({'self_deadline': date(2026, 12, 1), 'unit_deadline': date(2026, 12, 5)})
        sheet = self.sheet_of(self.emp_a)
        self.assertTrue(sheet.self_overdue)
        self.assertFalse(sheet.unit_overdue)
        detail = self.submit_flow(self.u_a, self.emp_a, GD=1, KL=1)        # quá hạn vẫn gửi được
        self.assertEqual(detail['state'], 'submitted')
        self.assertFalse(sheet.self_overdue)
        self.assertTrue(sheet.unit_overdue)
        self.assertTrue(detail['unit_overdue'])

    def test_admin_evaluates_for_anyone_and_logs_a_self_evaluation(self):
        own = self.admin.employee_id
        own.write({'is_lecturer': True})
        self.period.action_generate_sheets()
        sheet = self.sheet_of(own)
        self.assertTrue(sheet)
        sheet.action_submit()
        sheet.action_evaluate()
        self.assertEqual(sheet.state, 'evaluated')
        self.assertIn('tự đánh giá', ' '.join(sheet.message_ids.mapped('body')))

    def test_admin_return_wizard_needs_a_reason(self):
        sheet = self.sheet_of(self.emp_a)
        sheet.action_submit()
        wizard = self.env['edu.hr.kpi.sheet.return.wizard'].with_user(self.admin).create({
            'sheet_id': sheet.id, 'reason': 'abc'})
        with self.assertRaises(UserError):
            wizard.action_confirm()
        wizard.reason = 'Thiếu minh chứng số liệu'
        wizard.action_confirm()
        self.assertEqual((sheet.state, sheet.return_reason), ('returned', 'Thiếu minh chứng số liệu'))

    def denied_kpi(self, user, method, *args):
        self.deny(self.call_kpi, user, method, *args, exc=(AccessError, UserError))


@tagged('post_install', '-at_install', 'edu_hr_kpi')
class TestLockWarning(SheetCase):
    """Nút Khóa kỳ mở hộp thoại cảnh báo: số phiếu chưa đánh giá và danh sách đơn vị; không có mở khóa kỳ."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.period.action_open()

    def wizard(self):
        action = self.period.action_lock_wizard()
        self.assertEqual((action['res_model'], action['target']), ('edu.hr.kpi.period.lock.wizard', 'new'))
        return self.env[action['res_model']].with_user(self.admin).with_context(**action['context']).create({})

    def test_wizard_counts_unevaluated_sheets_and_lists_their_units(self):
        self.submit_flow(self.u_a, self.emp_a, GD=2, KL=1)
        sheet = self.sheet_of(self.emp_a)
        sheet.action_evaluate()
        wizard = self.wizard()
        total = self.Sheet.sudo().search_count([('period_id', '=', self.period.id)])
        self.assertEqual((wizard.total_count, wizard.pending_count), (total, total - 1))
        text = wizard.summary
        self.assertIn('Bộ môn A1', text)            # đơn vị còn phiếu chưa đánh giá
        self.assertIn('Bộ môn B1', text)
        self.assertIn(str(total - 1), text)
        self.assertEqual(self.period.state, 'running', 'Mở hộp thoại chưa khóa')

    def test_wizard_with_everything_evaluated_says_so(self):
        for sheet in self.Sheet.sudo().search([('period_id', '=', self.period.id)]):
            sheet.with_user(self.admin).action_submit()
            sheet.with_user(self.admin).action_evaluate()
        wizard = self.wizard()
        self.assertEqual(wizard.pending_count, 0)
        self.assertIn('đã được đánh giá', wizard.summary)

    def test_confirm_locks_the_period_and_only_the_admin_can_open_the_dialog(self):
        self.deny(self.period.with_user(self.head_a).action_lock_wizard)
        self.deny(self.period.with_user(self.u_a).action_lock_wizard)
        self.wizard().action_confirm()
        self.assertEqual(self.period.state, 'locked')
        self.deny(self.period.action_lock_wizard, exc=UserError)
        self.assertFalse(hasattr(self.period, 'action_unlock'), 'Không có mở khóa kỳ')

    def test_escapes_unit_names(self):
        self.subject_a.write({'name': 'Bộ môn <script>alert(1)</script>'})
        text = str(self.wizard().summary)
        self.assertNotIn('<script>', text)
        self.assertIn('&lt;script&gt;', text)
