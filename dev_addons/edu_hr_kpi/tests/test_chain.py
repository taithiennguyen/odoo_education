"""Tích hợp NCKH → KPI (GĐ6b): một kịch bản đi hết và các ca biên của chuỗi năm học → bản ghi NCKH → tổng hợp → phiếu KPI.

Bộ tiêu chí Giảng viên của SheetCase: GD (40 điểm, chỉ tiêu 2, nhập tay), NCKH (40 điểm, chỉ tiêu 600 giờ, tự lấy), KL (20 điểm,
Đạt/Không đạt). Công trình mẫu `act_main` có H = 800 giờ, một người vai chính nhận 800 giờ; hai người (chính + thành viên) nhận 520 và 280.
"""
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .sheet_common import SheetCase

REFUSED = (AccessError, UserError)


class ChainCase(SheetCase):

    def evaluate(self, user, employee, group='lecturer', comment='Nhận xét', **by_code):
        sheet = self.sheet_of(employee, group)
        detail = self.call_kpi(user, 'get_sheet', sheet.id)
        return self.call_kpi(user, 'evaluate_sheet', sheet.id, self.values(detail, **by_code), comment)

    def nckh(self, employee, group='lecturer', period=None):
        return self.line(self.sheet_of(employee, group, period), 'NCKH')

    def lock_all(self, year=None, period=None):
        (year or self.year).with_user(self.admin).action_lock()
        (period or self.period).action_lock()

    def unlock_year(self, year=None):
        (year or self.year).with_user(self.admin)._do_unlock('Cần sửa số liệu NCKH sau khi khóa kỳ KPI')


@tagged('post_install', '-at_install', 'edu_hr_kpi')
class TestChainWholeFlow(ChainCase):

    def test_from_the_research_record_to_the_locked_kpi_sheet(self):
        # 1. Hai người cùng một công trình đã được duyệt TRƯỚC khi kỳ mở: 520 giờ (vai chính) và 280 giờ (thành viên).
        record = self.approved_pair()
        summary = self.env['edu.hr.research.summary'].with_user(self.admin)
        self.assertAlmostEqual(summary.search([('employee_id', '=', self.emp_a.id), ('year_id', '=', self.year.id)]).total_hours, 520)
        # 2. Mở kỳ: giờ NCKH có sẵn trên đúng dòng phiếu của từng người.
        self.open_period()
        self.assertAlmostEqual(self.nckh(self.emp_a).research_value, 520)
        self.assertAlmostEqual(self.nckh(self.emp_a2).research_value, 280)
        self.assertAlmostEqual(self.nckh(self.emp_b).research_value, 0)
        # 3. Tự đánh giá và gửi; điểm tự khai = GD 40 + NCKH 40 × 520/600 + KL 20.
        self.submit_flow(self.u_a, self.emp_a, GD=2, KL=1)
        sheet = self.sheet_of(self.emp_a)
        self.assertEqual(sheet.state, 'submitted')
        self.assertAlmostEqual(sheet.self_score, 94.67)
        # 4. Đơn vị đánh giá: phiếu có điểm cuối và xếp loại.
        self.assertEqual(self.evaluate(self.head_a, self.emp_a, GD=2, KL=1)['state'], 'evaluated')
        self.assertAlmostEqual(sheet.final_score, 94.67)
        self.assertEqual(sheet.rating_name, 'Xuất sắc')
        # 5. Giờ NCKH được duyệt thêm khi kỳ còn chạy: điểm theo giờ mới ở lần đồng bộ kế tiếp (phiếu chưa khóa).
        extra = self.approve_hours(self.emp_a, name='Công trình duyệt muộn')
        self.assertAlmostEqual(self.nckh(self.emp_a).research_value, 520 + 800)
        # 6. Khóa năm học NCKH rồi khóa kỳ KPI: điểm cuối giữ nguyên, giờ được chụp theo từng khoản.
        final_before = sheet.final_score
        self.lock_all()
        self.assertEqual(sheet.state, 'locked')
        self.assertEqual(self.period.state, 'locked')
        line = self.nckh(self.emp_a)
        self.assertAlmostEqual(line.research_value, 1320)
        self.assertEqual(sorted(round(hours, 2) for hours in line.research_line_ids.mapped('hours')), [520, 800])
        self.assertAlmostEqual(sheet.final_score, final_before)
        # 7. Sau khóa: mở khóa năm NCKH và mở lại công trình KHÔNG đổi điểm, giờ chụp hay xếp loại của phiếu đã khóa.
        self.unlock_year()
        extra._do_reopen('Sửa số liệu sau khi khóa kỳ KPI')
        record._do_reopen('Sửa số liệu sau khi khóa kỳ KPI')
        self.assertFalse(self.env['edu.hr.research.summary'].with_user(self.admin).search(
            [('employee_id', '=', self.emp_a.id), ('year_id', '=', self.year.id)]).total_hours)
        self.assertEqual((sheet.state, sheet.rating_name), ('locked', 'Xuất sắc'))
        self.assertAlmostEqual(sheet.final_score, final_before)
        self.assertAlmostEqual(self.nckh(self.emp_a).research_value, 1320)
        self.assertEqual(len(self.nckh(self.emp_a).research_line_ids), 2)
        with self.assertRaises(UserError):
            self.nckh(self.emp_a).write({'override_value': 10, 'override_reason': 'Sửa sau khi khóa'})

    def approved_pair(self):
        record = self.make_record(parts=[(self.emp_a, 'main'), (self.emp_a2, 'member')], name='Công trình hai người')
        record.action_submit()
        record.action_approve()
        return record


@tagged('post_install', '-at_install', 'edu_hr_kpi')
class TestChainEdgeCases(ChainCase):

    # ---------------------------------------------------------------- người đổi trạng thái hoặc đơn vị giữa kỳ
    def test_departure_in_the_middle_of_the_period_keeps_the_sheet_and_its_hours(self):
        self.approve_hours(self.emp_a)
        self.open_period()
        self.submit_flow(self.u_a, self.emp_a, GD=2, KL=1)
        sheet = self.sheet_of(self.emp_a)
        departure = self.env['edu.hr.departure'].with_user(self.admin).create({
            'employee_id': self.emp_a.id, 'departure_type': 'resigned', 'effective_date': self.today,
            'reason': 'Kết thúc công tác theo quyết định'})
        departure.action_confirm()
        self.env['edu.hr.departure']._cron_apply_due_departures()
        self.assertFalse(self.emp_a.active)
        # Phiếu và giờ NCKH còn nguyên; Admin đánh giá thay (tài khoản đã bị thu hồi); sinh phiếu lại không tạo phiếu thứ hai.
        self.assertEqual(sheet.state, 'submitted')
        self.assertAlmostEqual(self.nckh(self.emp_a).research_value, 800)
        self.period.action_generate_sheets()
        self.assertEqual(len(self.sheet_of(self.emp_a)), 1)
        self.assertEqual(self.evaluate(self.admin, self.emp_a, GD=2, KL=1)['state'], 'evaluated')
        with self.assertRaises(UserError):
            self.period.add_sheet(self.emp_a, 'lecturer')            # nghỉ việc: không thêm phiếu thủ công
        self.period.action_lock()
        self.assertEqual((sheet.state, sheet.final_score), ('locked', 100.0))

    def test_transfer_in_the_middle_of_the_period_keeps_the_snapshot_unit_and_the_hours(self):
        self.approve_hours(self.emp_a)
        self.open_period()
        self.submit_flow(self.u_a, self.emp_a, GD=2, KL=1)
        sheet = self.sheet_of(self.emp_a)
        self.assertEqual(sheet.department_id, self.subject_a)
        transfer = self.env['edu.hr.transfer'].with_user(self.manager).create({
            'employee_id': self.emp_a.id, 'department_to': self.subject_b.id, 'effective_date': self.today,
            'decision_no': 'QĐ-CHAIN-1'})
        transfer.action_confirm()
        self.env['edu.hr.transfer']._cron_apply_due_transfers()
        self.assertEqual(transfer.state, 'applied')
        self.assertEqual(self.emp_a.sudo().department_id, self.subject_b)
        # Phiếu giữ đơn vị lúc mở kỳ: Trưởng khoa A vẫn đánh giá, Trưởng khoa B không thấy; giờ NCKH theo người nên không mất.
        self.assertEqual(sheet.department_id, self.subject_a)
        self.refused(self.head_b, 'get_sheet', sheet.id)
        self.assertAlmostEqual(self.nckh(self.emp_a).research_value, 800)
        self.period.action_generate_sheets()
        self.assertEqual(len(self.sheet_of(self.emp_a)), 1, 'không sinh phiếu thứ hai ở đơn vị mới')
        self.assertEqual(self.evaluate(self.head_a, self.emp_a, GD=2, KL=1)['state'], 'evaluated')

    def refused(self, user, method, *args):
        self.deny(self.call_kpi, user, method, *args, exc=REFUSED)

    def test_a_promotion_gives_the_evaluator_scope_automatically(self):
        """Đợt I4: quyết định "Lên chức vụ" được áp dụng tự cấp vai Trưởng khoa; người đó đánh giá được phiếu khoa mình."""
        env = self.env
        position = env['edu.hr.position'].create({'name': 'Trưởng khoa (chuỗi KPI)', 'permission_hint': 'truong_don_vi'})
        user = self._make_user('chain_new_head', [env.ref('base.group_user').id])
        person = env['hr.employee'].create({
            'name': 'Người sắp lên Trưởng khoa B', 'staff_code': 'K-NH', 'is_lecturer': True,
            'department_id': self.faculty_b.id, 'user_id': user.id})
        self.open_period()
        self.submit_flow(self.u_b, self.emp_b, GD=2, KL=1)
        sheet_b = self.sheet_of(self.emp_b)
        self.refused(user, 'list_unit_sheets', self.period.id, 'submitted')
        transfer = env['edu.hr.transfer'].with_user(self.manager).create({
            'employee_id': person.id, 'transfer_type': 'position', 'position_to_id': position.id,
            'department_to': self.faculty_b.id, 'effective_date': self.today, 'decision_no': 'QĐ-CHAIN-2'})
        transfer.action_confirm()
        env['edu.hr.transfer']._cron_apply_due_transfers()
        self.assertEqual(transfer.state, 'applied')
        grants = env['edu.hr.scope.grant'].search([('user_id', '=', user.id)])
        self.assertEqual((grants.role, grants.department_id), ('head_faculty', self.faculty_b))
        rows = self.call_kpi(user, 'list_unit_sheets', self.period.id, 'submitted')['rows']
        self.assertIn(sheet_b.id, {row['id'] for row in rows})
        self.assertEqual(self.evaluate(user, self.emp_b, GD=2, KL=1)['state'], 'evaluated')
        sheet_a = self.sheet_of(self.emp_a)
        self.refused(user, 'get_sheet', sheet_a.id)                      # khoa A nằm ngoài phạm vi vừa được cấp

    # ---------------------------------------------------------------- hai nhóm, hai năm học
    def test_a_person_in_both_groups_has_two_sheets_and_hours_only_on_the_lecturer_one(self):
        self.approve_hours(self.emp_both)
        self.open_period()
        lecturer_sheet = self.sheet_of(self.emp_both, 'lecturer')
        staff_sheet = self.sheet_of(self.emp_both, 'staff')
        self.assertTrue(lecturer_sheet and staff_sheet and lecturer_sheet != staff_sheet)
        self.assertAlmostEqual(self.nckh(self.emp_both).research_value, 800)
        self.assertFalse(staff_sheet.line_ids.filtered(lambda line: line.source == 'research_hours'))
        self.period.action_generate_sheets()
        self.assertEqual(self.Sheet.with_user(self.admin).search_count(
            [('period_id', '=', self.period.id), ('employee_id', '=', self.emp_both.id)]), 2)

    def test_two_consecutive_years_keep_their_hours_apart(self):
        """Q6: giờ chỉ tính trong năm học của kỳ, không bảo lưu sang năm sau."""
        self.approve_hours(self.emp_a)                                                # 800 giờ năm 2026-2027
        self.open_period()
        self.assertAlmostEqual(self.nckh(self.emp_a).research_value, 800)
        self.lock_all()
        next_year = self._year(2027)
        next_period = self.Period.create({'year_id': next_year.id, 'name': 'Kỳ KPI năm sau'})
        next_period.action_open()
        self.assertAlmostEqual(self.nckh(self.emp_a, period=next_period).research_value, 0,
                               msg='không bảo lưu giờ từ năm học trước')
        self.approve_hours(self.emp_a, year=next_year, name='Công trình năm sau')
        self.assertAlmostEqual(self.nckh(self.emp_a, period=next_period).research_value, 800)
        # Phiếu của kỳ trước vẫn khóa với đúng giờ năm trước.
        self.assertAlmostEqual(self.nckh(self.emp_a).research_value, 800)
        self.assertEqual(self.sheet_of(self.emp_a).state, 'locked')

    # ---------------------------------------------------------------- ghi đè và hủy bản ghi đã tính
    def test_override_set_cleared_and_kept_after_locking(self):
        self.approve_hours(self.emp_a2, hours_activity=self.act_equal, name='Công trình 300 giờ')   # 300 giờ → 20/40 điểm
        self.open_period()
        sheet = self.sheet_of(self.emp_a2)
        line = self.nckh(self.emp_a2)
        self.assertAlmostEqual(line.self_points, 20.0)
        line.write({'override_value': 600, 'override_reason': 'Được miễn theo quyết định hiệu trưởng'})
        self.assertAlmostEqual(line.self_points, 40.0)
        line.write({'override_reason': False, 'override_value': 0})
        self.assertAlmostEqual(line.self_points, 20.0, msg='xóa ghi đè thì quay về giờ tự lấy')
        line.write({'override_value': 600, 'override_reason': 'Được miễn theo quyết định hiệu trưởng'})
        self.submit_flow(self.u_a2, self.emp_a2, GD=2, KL=1)
        self.assertEqual(self.evaluate(self.head_a, self.emp_a2, GD=2, KL=1)['state'], 'evaluated')
        self.lock_all()
        self.assertTrue(line.overridden)
        self.assertAlmostEqual(sheet.final_score, 100.0)
        self.assertEqual(len(line.research_line_ids), 1, 'vẫn chụp khoản giờ thật bên cạnh ghi đè')
        self.assertAlmostEqual(line.research_line_ids.hours, 300)

    def test_reopening_an_approved_record_takes_its_hours_off_the_open_sheet(self):
        record = self.approve_hours(self.emp_a)
        self.open_period()
        self.assertAlmostEqual(self.nckh(self.emp_a).research_value, 800)
        record._do_reopen('Công trình bị hủy kết quả')
        self.assertAlmostEqual(self.nckh(self.emp_a).research_value, 0)
        self.assertAlmostEqual(self.sheet_of(self.emp_a).self_score, 0.0)
        record.action_submit()
        record.action_approve()
        self.assertAlmostEqual(self.nckh(self.emp_a).research_value, 800)

    def test_the_record_cannot_be_reopened_while_the_year_is_locked(self):
        record = self.approve_hours(self.emp_a)
        self.open_period()
        self.lock_all()
        with self.assertRaises(UserError):
            record._do_reopen('Mở lại khi năm học còn khóa')
        self.assertEqual(record.state, 'approved')
        self.assertAlmostEqual(self.nckh(self.emp_a).research_value, 800)

    # ---------------------------------------------------------------- chạy lặp
    def test_repeated_generation_and_sync_change_nothing(self):
        self.approve_hours(self.emp_a)
        self.open_period()
        before = {(s.employee_id.id, s.staff_group): (s.id, tuple(s.line_ids.mapped('research_value')))
                  for s in self.Sheet.with_user(self.admin).search([('period_id', '=', self.period.id)])}
        for _ in range(3):
            self.period.action_generate_sheets()
            self.env['edu.hr.kpi.sheet']._sync_research(self.fixture, self.year)
        after = {(s.employee_id.id, s.staff_group): (s.id, tuple(s.line_ids.mapped('research_value')))
                 for s in self.Sheet.with_user(self.admin).search([('period_id', '=', self.period.id)])}
        self.assertEqual(before, after)
