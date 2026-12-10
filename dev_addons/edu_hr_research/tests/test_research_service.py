from datetime import timedelta

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .record_common import RecordCase


class ServiceCase(RecordCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        # Người giữ vai quản lý cũng là nhân sự (có hồ sơ): Trưởng khoa A và Phó bộ môn A1.
        cls.emp_head_a = env['hr.employee'].create({
            'name': 'Trưởng khoa A', 'staff_code': 'F-HA', 'is_lecturer': True, 'department_id': cls.faculty_a.id})
        cls.emp_head_a.user_id = cls.head_a
        cls.emp_dep = env['hr.employee'].create({
            'name': 'Phó bộ môn A1', 'staff_code': 'F-DA', 'is_lecturer': True, 'department_id': cls.subject_a.id})
        cls.emp_dep.user_id = cls.deputy_sa
        cls.grant_secretary = cls.make_secretary(cls)

    def values(self, **extra):
        data = {
            'year_id': self.year.id, 'activity_id': self.act_main.id, 'name': 'Bài báo qua dịch vụ',
            'quantity': 1, 'total_people': 2,
            'participants': [{'employee_id': self.emp_a.id, 'role': 'main'},
                             {'employee_id': self.emp_a2.id, 'role': 'member'}],
        }
        data.update(extra)
        return data

    def staff_record(self, **extra):
        """Bản ghi nháp do nhân sự A1 tự kê khai qua dịch vụ."""
        return self.call(self.u_a, 'save_record', self.values(**extra))

    def submitted(self, **extra):
        detail = self.staff_record(**extra)
        return self.call(self.u_a, 'submit_record', detail['id'])


@tagged('post_install', '-at_install', 'edu_hr_research')
class TestServiceSelf(ServiceCase):
    """Nhân sự tự kê khai, xem bản ghi có tên mình."""

    def test_staff_declares_own_record_as_draft(self):
        detail = self.staff_record()
        self.assertEqual((detail['state'], detail['declarant']['id']), ('draft', self.emp_a.id))
        self.assertTrue(detail['caps']['edit'] and detail['caps']['delete'])
        self.assertFalse(detail['caps']['approve'] or detail['caps']['adjust'])
        self.assertEqual(len(detail['participants']), 2)
        record = self.Record.browse(detail['id'])
        self.assertEqual(record.create_uid, self.u_a)
        self.assertFalse(detail['on_behalf'])

    def test_declarant_defaults_to_me_and_cannot_be_someone_else_for_plain_staff(self):
        self.denied(self.u_a, 'save_record', self.values(declarant_id=self.emp_a2.id))
        self.assertEqual(self.staff_record(declarant_id=self.emp_a.id)['declarant']['id'], self.emp_a.id)

    def test_submit_and_lock_for_the_declarant(self):
        detail = self.submitted()
        self.assertEqual(detail['state'], 'submitted')
        self.assertFalse(detail['caps']['edit'] or detail['caps']['delete'])
        self.denied(self.u_a, 'save_record', self.values(name='Sửa khi chờ duyệt'), detail['id'])
        self.denied(self.u_a, 'delete_record', detail['id'])
        self.denied(self.u_a, 'submit_record', detail['id'], exc=(AccessError, UserError))

    def test_owner_deletes_own_draft_and_returned_record(self):
        detail = self.staff_record()
        self.assertTrue(self.call(self.u_a, 'delete_record', detail['id']))
        self.assertFalse(self.Record.search([('id', '=', detail['id'])]))

    def test_participant_sees_but_cannot_change_and_stranger_sees_nothing(self):
        detail = self.staff_record()
        seen = self.call(self.u_a2, 'get_record', detail['id'])
        self.assertTrue(seen['name'])
        self.assertFalse(seen['caps']['edit'] or seen['caps']['delete'] or seen['caps']['approve'])
        self.denied(self.u_a2, 'save_record', self.values(name='Người tham gia sửa'), detail['id'])
        self.denied(self.u_a2, 'delete_record', detail['id'])
        self.denied(self.u_a2, 'submit_record', detail['id'])
        self.denied(self.u_b, 'get_record', detail['id'])
        self.denied(self.u_b, 'submit_record', detail['id'])
        rows = self.call(self.u_b, 'list_records', self.year.id, 'mine')['rows']
        self.assertFalse([row for row in rows if row['id'] == detail['id']])
        mine_a2 = self.call(self.u_a2, 'list_records', self.year.id, 'mine')['rows']
        self.assertIn(detail['id'], [row['id'] for row in mine_a2])
        self.assertEqual([row['my_role'] for row in mine_a2 if row['id'] == detail['id']], ['member'])

    def test_overview_sums_only_my_hours_of_hcmute_records(self):
        approved = self.submitted(name='Đã duyệt A')
        self.call(self.admin, 'approve_record', approved['id'])
        pending = self.submitted(name='Chờ duyệt A', activity_id=self.act_equal.id)
        outside = self.submitted(name='Không ghi danh', hcmute_affiliated=False)
        self.call(self.admin, 'approve_record', outside['id'])
        overview = self.call(self.u_a, 'get_overview', self.year.id)
        main_hours = 0.3 * 800 + 0.7 * 800 / 2
        self.assertAlmostEqual(overview['summary']['approved_hours'], round(main_hours, 2), places=2)
        self.assertAlmostEqual(overview['summary']['pending_hours'], 150.0, places=2)
        self.assertEqual(overview['summary']['record_count'], 3)
        self.assertEqual(pending['state'], 'submitted')
        other = self.call(self.u_a2, 'get_overview', self.year.id)
        self.assertAlmostEqual(other['summary']['approved_hours'], round(0.7 * 800 / 2, 2), places=2)
        self.assertFalse(overview['is_approver'])

    def test_overview_defaults_to_the_current_year_and_lists_options(self):
        overview = self.call(self.u_a, 'get_overview')
        self.assertEqual(overview['year_id'], self.year.id)
        self.assertEqual(overview['year_state'], 'open')
        self.assertTrue(overview['can_declare'])
        options = self.call(self.u_a, 'get_options', self.year.id)
        names = {activity['name'] for group in options for activity in group['activities']}
        self.assertIn(self.act_main.name, names)
        self.denied(self.u_a, 'get_overview', 999999)

    def test_values_whitelist_and_types(self):
        for bad in (
            self.values(state='approved'), self.values(approved_by=1), self.values(company_id=1),
            self.values(total_people=True), self.values(total_people='2'), self.values(quantity='abc'),
            self.values(hcmute_affiliated='yes'), self.values(name=['x']), self.values(name='   '),
            self.values(participants='x'), self.values(participants=[{'employee_id': self.emp_a.id, 'x': 1}]),
            self.values(participants=[{'employee_id': self.emp_a.id, 'role': 'boss'}]),
            self.values(participants=[{'employee_id': True, 'role': 'main'}]),
            self.values(participants=[{'employee_id': self.emp_a.id, 'role': 'main'},
                                      {'employee_id': self.emp_a.id, 'role': 'member'}]),
            self.values(participants=[{'employee_id': self.emp_a.id}] * 61),
            self.values(quantity=0), self.values(quantity=float('nan')), self.values(total_people=0),
            self.values(name='x' * 501), self.values(year_id=self.year.id + 9999),
            self.values(activity_id=self.act_main.id + 9999),
        ):
            self.deny(self.call, self.u_a, 'save_record', bad, exc=UserError)
        self.deny(self.call, self.u_a, 'save_record', 'not a dict', exc=UserError)
        self.assertFalse(self.Record.search([('name', 'ilike', 'x' * 20)]))

    def test_participants_must_exist_be_active_and_in_company(self):
        gone = self.env['hr.employee'].create({'name': 'Nghỉ', 'staff_code': 'F-G2', 'is_staff': True})
        gone.active = False
        for employee_id in (gone.id, self.emp_a.id + 99999):
            self.deny(self.call, self.u_a, 'save_record', self.values(participants=[
                {'employee_id': self.emp_a.id, 'role': 'main'}, {'employee_id': employee_id, 'role': 'member'}]),
                exc=UserError)

    def test_total_people_below_listed_people_is_rejected(self):
        self.deny(self.call, self.u_a, 'save_record', self.values(total_people=1), exc=UserError)

    def test_update_replaces_participants_and_recomputes_hours(self):
        detail = self.staff_record()
        updated = self.call(self.u_a, 'save_record', self.values(
            activity_id=self.act_equal.id, total_people=3,
            participants=[{'employee_id': self.emp_a.id, 'role': 'member'}, {'employee_id': self.emp_b.id, 'role': 'member'}]),
            detail['id'])
        self.assertEqual({p['employee_id'] for p in updated['participants']}, {self.emp_a.id, self.emp_b.id})
        self.assertEqual([p['counted_hours'] for p in updated['participants']], [100.0, 100.0])
        self.denied(self.u_a, 'save_record', self.values(declarant_id=self.emp_a2.id), detail['id'])

    def test_returned_record_can_be_edited_and_resubmitted_by_owner(self):
        detail = self.submitted()
        self.call(self.admin, 'return_record', detail['id'], 'Thiếu minh bạch thông tin')
        back = self.call(self.u_a, 'get_record', detail['id'])
        self.assertEqual((back['state'], back['return_reason']), ('returned', 'Thiếu minh bạch thông tin'))
        self.assertTrue(back['caps']['edit'])
        self.call(self.u_a, 'save_record', self.values(publication_info='Tạp chí Y'), detail['id'])
        self.assertEqual(self.call(self.u_a, 'submit_record', detail['id'])['state'], 'submitted')

    def test_locked_year_blocks_staff(self):
        self.old_year.with_user(self.admin).action_lock()
        self.deny(self.call, self.u_a, 'save_record', self.values(year_id=self.old_year.id), exc=UserError)
        overview = self.call(self.u_a, 'get_overview', self.old_year.id)
        self.assertFalse(overview['can_declare'])

    def test_search_employees_hides_codes_from_plain_staff(self):
        rows = self.call(self.u_a, 'search_employees', 'NS A')
        self.assertTrue(rows)
        self.assertTrue(all(not row['staff_code'] for row in rows))
        self.assertTrue(all('department' in row for row in rows))
        self.assertEqual(self.call(self.u_a, 'search_employees', 'N'), [])
        coded = self.call(self.admin, 'search_employees', 'F-A1')
        self.assertTrue(any(row['staff_code'] == 'F-A1' for row in coded))
        self.assertEqual(self.call(self.u_a, 'search_employees', 'NS A', True), [])
        self.deny(self.call, self.u_a, 'search_employees', 'NS A', 'yes', exc=UserError)

    def test_account_without_profile_or_role_is_refused(self):
        lonely = self._make_user('r_lonely', self.staff_group_ids)
        self.denied(lonely, 'get_overview')
        # Hiệu trưởng (GĐ4) chỉ có quyền xem thống kê; không có hồ sơ nên không có bản ghi nào của mình.
        overview = self.call(self.rector, 'get_overview')
        self.assertEqual((overview['me'], overview['can_declare'], overview['is_approver']), (False, False, False))
        self.assertEqual(self.call(self.rector, 'list_records', self.year.id, 'mine')['rows'], [])


@tagged('post_install', '-at_install', 'edu_hr_research')
class TestServiceScope(ServiceCase):
    """Trưởng/Phó đơn vị, Thư ký khoa và Admin: nhập hộ, duyệt, trả lại, điều chỉnh giờ, xóa."""

    def test_head_sees_pending_in_scope_only(self):
        mine = self.submitted()
        far = self.call(self.u_b, 'save_record', self.values(
            participants=[{'employee_id': self.emp_b.id, 'role': 'main'}], total_people=1))
        far = self.call(self.u_b, 'submit_record', far['id'])
        pending_a = {row['id'] for row in self.call(self.head_a, 'list_records', self.year.id, 'pending')['rows']}
        self.assertEqual(pending_a, {mine['id']})
        pending_b = {row['id'] for row in self.call(self.head_b, 'list_records', self.year.id, 'pending')['rows']}
        self.assertEqual(pending_b, {far['id']})
        pending_dep = {row['id'] for row in self.call(self.deputy_sa, 'list_records', self.year.id, 'pending')['rows']}
        self.assertEqual(pending_dep, {mine['id']})                    # bộ môn A1 chứa người kê khai
        self.assertEqual(self.call(self.head_a, 'get_overview', self.year.id)['pending_count'], 1)
        everything = {row['id'] for row in self.call(self.admin, 'list_records', self.year.id, 'pending')['rows']}
        self.assertEqual(everything, {mine['id'], far['id']})

    def test_unit_view_includes_records_where_only_a_participant_is_in_scope(self):
        outside = self.call(self.u_b, 'save_record', self.values(participants=[
            {'employee_id': self.emp_b.id, 'role': 'main'}, {'employee_id': self.emp_a.id, 'role': 'member'}]))
        unit = {row['id'] for row in self.call(self.head_a, 'list_records', self.year.id, 'unit')['rows']}
        self.assertIn(outside['id'], unit)
        seen = self.call(self.head_a, 'get_record', outside['id'])
        self.assertFalse(seen['caps']['approve'] or seen['caps']['edit'] or seen['caps']['delete'])
        self.call(self.u_b, 'submit_record', outside['id'])
        self.denied(self.head_a, 'approve_record', outside['id'])
        pending = {row['id'] for row in self.call(self.head_a, 'list_records', self.year.id, 'pending')['rows']}
        self.assertNotIn(outside['id'], pending)

    def test_plain_staff_cannot_list_unit_or_pending(self):
        self.denied(self.u_a, 'list_records', self.year.id, 'pending')
        self.denied(self.u_a, 'list_records', self.year.id, 'unit')
        self.deny(self.call, self.u_a, 'list_records', self.year.id, 'everything', exc=UserError)
        self.deny(self.call, self.u_a, 'list_records', self.year.id, 'mine', -1, exc=UserError)

    def test_head_approves_in_scope_and_cannot_outside(self):
        detail = self.submitted()
        self.denied(self.head_b, 'approve_record', detail['id'])
        self.denied(self.u_a2, 'approve_record', detail['id'])
        self.denied(self.u_a, 'approve_record', detail['id'])
        approved = self.call(self.head_a, 'approve_record', detail['id'])
        self.assertEqual(approved['state'], 'approved')
        self.assertEqual(self.Record.browse(detail['id']).approved_by, self.head_a)
        self.denied(self.head_a, 'approve_record', detail['id'])        # đã duyệt
        self.denied(self.head_a, 'return_record', detail['id'], 'Trả lại sau khi duyệt')

    def test_nobody_approves_a_record_that_names_them_except_admin(self):
        named = self.call(self.u_a, 'save_record', self.values(participants=[
            {'employee_id': self.emp_a.id, 'role': 'main'}, {'employee_id': self.emp_head_a.id, 'role': 'member'}]))
        self.call(self.u_a, 'submit_record', named['id'])
        self.denied(self.head_a, 'approve_record', named['id'])
        self.denied(self.head_a, 'return_record', named['id'], 'Có tên mình')
        self.assertEqual(self.call(self.admin, 'approve_record', named['id'])['state'], 'approved')

    def test_admin_approving_own_record_is_allowed_but_logged(self):
        admin_emp = self.admin.employee_id
        self.assertTrue(admin_emp)
        own = self.call(self.admin, 'save_record', self.values(participants=[
            {'employee_id': admin_emp.id, 'role': 'main'}]))
        self.call(self.admin, 'submit_record', own['id'])
        other = self.call(self.u_a, 'save_record', self.values(participants=[{'employee_id': self.emp_a.id, 'role': 'main'}]))
        self.call(self.u_a, 'submit_record', other['id'])
        logs = self.env['edu.hr.audit.log'].search([('source', '=', 'research'), ('field_label', 'ilike', 'tự duyệt')])
        self.assertFalse(logs)
        self.assertEqual(self.call(self.admin, 'approve_record', other['id'])['state'], 'approved')
        self.assertFalse(self.env['edu.hr.audit.log'].search([('source', '=', 'research'), ('field_label', 'ilike', 'tự duyệt')]))
        self.assertEqual(self.call(self.admin, 'approve_record', own['id'])['state'], 'approved')
        logs = self.env['edu.hr.audit.log'].search([('source', '=', 'research'), ('field_label', 'ilike', 'tự duyệt')])
        self.assertEqual(len(logs), 1)
        self.assertEqual((logs.user_id, logs.employee_id), (self.admin, admin_emp))
        record = self.env['edu.hr.research.record'].browse(own['id'])
        self.assertIn('tự duyệt', ' '.join(str(body) for body in record.message_ids.mapped('body')))

    def test_records_declared_by_role_holders_need_admin(self):
        holder = self.call(self.deputy_sa, 'save_record', self.values(participants=[
            {'employee_id': self.emp_dep.id, 'role': 'main'}], total_people=1))
        self.call(self.deputy_sa, 'submit_record', holder['id'])
        self.denied(self.head_a, 'approve_record', holder['id'])
        detail = self.call(self.head_a, 'get_record', holder['id'])
        self.assertTrue(detail['caps']['admin_only'])
        self.assertEqual(self.call(self.admin, 'approve_record', holder['id'])['state'], 'approved')

    def test_return_requires_reason_and_owner_can_fix(self):
        detail = self.submitted()
        for reason in ('', '   ', None, 5, 'x' * 1001):
            self.deny(self.call, self.head_a, 'return_record', detail['id'], reason, exc=UserError)
        returned = self.call(self.head_a, 'return_record', detail['id'], 'Cần bổ sung thông tin xuất bản')
        self.assertEqual((returned['state'], returned['return_reason']), ('returned', 'Cần bổ sung thông tin xuất bản'))
        self.assertTrue(self.call(self.u_a, 'get_record', detail['id'])['caps']['edit'])

    def test_adjust_hours_by_approver_needs_reason_and_valid_numbers(self):
        detail = self.submitted()
        part = detail['participants'][0]
        self.denied(self.u_a, 'adjust_hours', detail['id'], [{'participant_id': part['id'], 'hours': 10, 'reason': 'Tự sửa'}])
        self.denied(self.head_b, 'adjust_hours', detail['id'], [{'participant_id': part['id'], 'hours': 10, 'reason': 'Khoa khác'}])
        for bad in (
            [{'participant_id': part['id'], 'hours': 10, 'reason': ''}],
            [{'participant_id': part['id'], 'hours': -1, 'reason': 'Âm'}],
            [{'participant_id': part['id'], 'hours': float('inf'), 'reason': 'Vô hạn'}],
            [{'participant_id': part['id'], 'hours': True, 'reason': 'Bool'}],
            [{'participant_id': part['id'], 'hours': 10, 'reason': 'x' * 201}],
            [{'participant_id': part['id'], 'hours': 10, 'reason': 'Ok', 'x': 1}],
            [{'participant_id': 999999, 'hours': 10, 'reason': 'Không thuộc bản ghi'}],
            [], 'x',
        ):
            self.deny(self.call, self.head_a, 'adjust_hours', detail['id'], bad, exc=UserError)
        adjusted = self.call(self.head_a, 'adjust_hours', detail['id'], [
            {'participant_id': part['id'], 'hours': 123.5, 'reason': 'Theo biên bản họp'}])
        row = [p for p in adjusted['participants'] if p['id'] == part['id']][0]
        self.assertEqual((row['adjusted_hours'], row['counted_hours'], row['adjust_reason']),
                         (123.5, 123.5, 'Theo biên bản họp'))
        cleared = self.call(self.head_a, 'adjust_hours', detail['id'], [
            {'participant_id': part['id'], 'hours': None, 'reason': ''}])
        self.assertEqual([p['adjusted_hours'] for p in cleared['participants']], [False, False])
        logs = self.env['edu.hr.audit.log'].search([('source', '=', 'research'), ('field_label', 'ilike', 'điều chỉnh giờ')])
        self.assertTrue(logs)

    def test_cannot_adjust_after_approval(self):
        detail = self.submitted()
        self.call(self.head_a, 'approve_record', detail['id'])
        part = detail['participants'][0]
        self.denied(self.head_a, 'adjust_hours', detail['id'], [{'participant_id': part['id'], 'hours': 1, 'reason': 'Sau duyệt'}])
        self.denied(self.admin, 'adjust_hours', detail['id'], [{'participant_id': part['id'], 'hours': 1, 'reason': 'Admin sau duyệt'}])

    def test_manual_activity_is_approved_only_after_adjustments(self):
        detail = self.call(self.u_a, 'save_record', self.values(
            activity_id=self.act_manual.id, participants=[{'employee_id': self.emp_a.id, 'role': 'member'}],
            total_people=1))
        self.assertTrue(detail['participants'][0]['needs_adjustment'])
        self.call(self.u_a, 'submit_record', detail['id'])
        self.deny(self.call, self.head_a, 'approve_record', detail['id'], exc=UserError)
        self.call(self.head_a, 'adjust_hours', detail['id'], [
            {'participant_id': detail['participants'][0]['id'], 'hours': 90, 'reason': 'BGH duyệt'}])
        self.assertEqual(self.call(self.head_a, 'approve_record', detail['id'])['participants'][0]['counted_hours'], 90)

    def test_head_enters_on_behalf_inside_scope_only(self):
        detail = self.call(self.head_a, 'save_record', self.values(declarant_id=self.emp_a.id))
        self.assertTrue(detail['on_behalf'])
        self.assertEqual(detail['entered_by'], self.head_a.name)
        self.assertEqual(detail['declarant']['id'], self.emp_a.id)
        self.assertTrue(detail['caps']['edit'])
        self.assertEqual(self.call(self.head_a, 'submit_record', detail['id'])['state'], 'submitted')
        self.denied(self.head_a, 'save_record', self.values(declarant_id=self.emp_b.id))
        self.denied(self.deputy_sa, 'save_record', self.values(declarant_id=self.emp_a2.id))   # A2 ngoài bộ môn A1
        self.assertEqual(self.call(self.deputy_sa, 'save_record', self.values(declarant_id=self.emp_a.id))['state'], 'draft')
        self.assertEqual(self.call(self.admin, 'save_record', self.values(declarant_id=self.emp_b.id))['state'], 'draft')
        self.deny(self.call, self.head_a, 'save_record', self.values(declarant_id=-5), exc=UserError)
        scope = self.call(self.head_a, 'search_employees', 'NS', True)
        self.assertTrue({'NS A1', 'NS A2'} <= {row['name'] for row in scope})
        self.assertNotIn('NS B1', {row['name'] for row in scope})

    def test_on_behalf_for_an_account_less_employee_inside_scope(self):
        stranger = self.env['hr.employee'].create({
            'name': 'Chưa có tài khoản', 'staff_code': 'F-NA', 'is_lecturer': True, 'department_id': self.subject_a2.id})
        detail = self.call(self.head_a, 'save_record', self.values(
            declarant_id=stranger.id, participants=[{'employee_id': stranger.id, 'role': 'main'}], total_people=1))
        self.assertEqual(detail['declarant']['id'], stranger.id)
        self.assertEqual(self.call(self.head_a, 'submit_record', detail['id'])['state'], 'submitted')
        self.assertEqual(self.call(self.admin, 'approve_record', detail['id'])['state'], 'approved')

    def test_delete_rights(self):
        by_head = self.submitted(name='Xóa bởi trưởng khoa')
        self.denied(self.head_b, 'delete_record', by_head['id'])
        self.denied(self.u_a2, 'delete_record', by_head['id'])
        self.assertTrue(self.call(self.head_a, 'delete_record', by_head['id']))
        by_admin = self.submitted(name='Xóa bởi admin')
        self.assertTrue(self.call(self.admin, 'delete_record', by_admin['id']))
        approved = self.submitted(name='Đã duyệt không xóa')
        self.call(self.admin, 'approve_record', approved['id'])
        self.denied(self.head_a, 'delete_record', approved['id'])
        self.denied(self.admin, 'delete_record', approved['id'])
        self.assertTrue(self.Record.search([('id', '=', approved['id'])]))

    def test_secretary_works_like_head_but_cannot_delete(self):
        detail = self.submitted()
        self.assertEqual(self.call(self.secretary_user, 'list_records', self.year.id, 'pending')['rows'][0]['id'], detail['id'])
        self.denied(self.secretary_user, 'delete_record', detail['id'])
        self.assertEqual(self.call(self.secretary_user, 'approve_record', detail['id'])['state'], 'approved')
        entered = self.call(self.secretary_user, 'save_record', self.values(declarant_id=self.emp_a2.id))
        self.assertTrue(entered['on_behalf'])
        self.denied(self.secretary_user, 'delete_record', entered['id'])

    def test_rector_has_no_detail_access(self):
        detail = self.submitted()
        for method, args in (('get_record', (detail['id'],)), ('list_records', (self.year.id, 'unit')),
                             ('list_records', (self.year.id, 'pending')), ('approve_record', (detail['id'],)),
                             ('return_record', (detail['id'], 'Không có quyền'))):
            self.denied(self.rector, method, *args)
        overview = self.call(self.rector, 'get_overview')                    # chỉ mở được tổng quan để xem thống kê
        self.assertTrue(overview['can_report'])
        self.assertEqual(overview['pending_count'], 0)
        self.assertEqual(overview['summary']['record_count'], 0)

    def test_expired_scope_grant_loses_the_rights(self):
        detail = self.submitted()
        self.grant_head_a.write({'date_from': self.today - timedelta(days=10), 'date_to': self.today - timedelta(days=1)})
        self.denied(self.head_a, 'approve_record', detail['id'])
        self.denied(self.head_a, 'list_records', self.year.id, 'pending')

    def test_moving_the_declarant_to_another_unit_changes_who_approves(self):
        detail = self.submitted()
        self.emp_a.with_user(self.admin).write({'department_id': self.subject_b.id})
        self.denied(self.head_a, 'approve_record', detail['id'])
        self.assertEqual(self.call(self.head_b, 'approve_record', detail['id'])['state'], 'approved')

    def test_locked_year_blocks_approval_through_the_service(self):
        detail = self.submitted()
        self.year.with_user(self.admin).action_lock()
        self.denied(self.head_a, 'approve_record', detail['id'])
        self.denied(self.admin, 'approve_record', detail['id'])
        self.denied(self.head_a, 'return_record', detail['id'], 'Khi khóa')
        self.assertFalse(self.call(self.head_a, 'get_record', detail['id'])['caps']['approve'])

    def test_admin_without_profile_can_use_the_service(self):
        overview = self.call(self.admin, 'get_overview', self.year.id)
        self.assertTrue(overview['is_admin'] and overview['is_approver'])
        detail = self.call(self.admin, 'save_record', self.values(declarant_id=self.emp_a.id))
        self.assertEqual(self.call(self.admin, 'submit_record', detail['id'])['state'], 'submitted')

    def test_non_admin_hr_group_member_gets_no_extra_rights_in_the_service(self):
        detail = self.submitted()
        self.denied(self.manager, 'approve_record', detail['id'])
        self.denied(self.manager, 'get_record', detail['id'])
