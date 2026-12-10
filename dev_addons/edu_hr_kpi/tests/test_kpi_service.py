from datetime import timedelta

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .sheet_common import SheetCase

REFUSED = (AccessError, UserError)


class ServiceCase(SheetCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.period.action_open()
        cls.sheet_a = cls.sheet_of(cls, cls.emp_a)
        cls.sheet_a2 = cls.sheet_of(cls, cls.emp_a2)
        cls.sheet_b = cls.sheet_of(cls, cls.emp_b)
        cls.sheet_head = cls.sheet_of(cls, cls.emp_head_a)

    def refused(self, user, method, *args):
        self.deny(self.call_kpi, user, method, *args, exc=REFUSED)

    def ids(self, user, state='submitted'):
        """Phiếu đã gửi trong phạm vi của `user` (state=None: mọi trạng thái)."""
        return {row['id'] for row in self.call_kpi(user, 'list_unit_sheets', self.period.id, state)['rows']}


@tagged('post_install', '-at_install', 'edu_hr_kpi')
class TestServiceOwner(ServiceCase):
    """Chủ phiếu: chỉ phiếu của mình; chỉ nhập tay; chỉ khi đang thực hiện hoặc bị trả lại."""

    def test_owner_sees_only_own_sheet(self):
        self.call_kpi(self.u_a, 'get_sheet', self.sheet_a.id)
        for sheet in (self.sheet_a2, self.sheet_b, self.sheet_head):
            self.refused(self.u_a, 'get_sheet', sheet.id)
        self.assertEqual({r['id'] for r in self.call_kpi(self.u_a, 'get_overview')['my_sheets']}, {self.sheet_a.id})

    def test_owner_cannot_use_the_unit_screens(self):
        self.refused(self.u_a, 'list_unit_sheets', self.period.id)
        self.refused(self.u_a, 'evaluate_sheet', self.sheet_a.id, [], '')
        self.refused(self.u_a, 'return_sheet', self.sheet_a.id, 'Tự trả lại phiếu')

    def test_owner_enters_values_only_on_manual_lines_of_own_sheet(self):
        detail = self.call_kpi(self.u_a, 'get_sheet', self.sheet_a.id)
        self.assertEqual({l['code'] for l in detail['lines'] if l['can_edit']}, {'GD', 'KL'})
        saved = self.call_kpi(self.u_a, 'save_self', self.sheet_a.id, self.values(detail, GD=1))
        self.assertAlmostEqual(next(l for l in saved['lines'] if l['code'] == 'GD')['self_value'], 1.0)
        research = next(l for l in detail['lines'] if l['code'] == 'NCKH')
        self.assertEqual(research['source'], 'research_hours')
        self.refused(self.u_a, 'save_self', self.sheet_a.id, [{'line_id': research['id'], 'value': 5}])
        other = self.call_kpi(self.u_a2, 'get_sheet', self.sheet_a2.id)
        self.refused(self.u_a, 'save_self', self.sheet_a.id, [{'line_id': other['lines'][0]['id'], 'value': 1}])
        self.refused(self.u_a, 'save_self', self.sheet_a2.id, self.values(other, GD=1))

    def test_payload_is_validated_strictly(self):
        detail = self.call_kpi(self.u_a, 'get_sheet', self.sheet_a.id)
        gd = self.values(detail, GD=1)[0]['line_id']
        for payload in ('x', None, {'line_id': gd, 'value': 1}, [1], [{'line_id': gd}], [{'line_id': gd, 'value': 1, 'x': 2}],
                        [{'line_id': gd, 'value': -1}], [{'line_id': gd, 'value': True}], [{'line_id': gd, 'value': 'abc'}],
                        [{'line_id': gd, 'value': float('nan')}], [{'line_id': gd, 'value': 1e12}],
                        [{'line_id': str(gd), 'value': 1}], [{'line_id': gd, 'value': 1}, {'line_id': gd, 'value': 2}],
                        [{'line_id': gd, 'value': 1}] * 101, [{'line_id': 0, 'value': 1}]):
            with self.subTest(payload=str(payload)[:60]):
                self.refused(self.u_a, 'save_self', self.sheet_a.id, payload)
        self.refused(self.u_a, 'get_sheet', 'x')
        self.refused(self.u_a, 'get_sheet', True)
        self.refused(self.u_a, 'get_sheet', 10 ** 12)

    def test_out_of_range_values_are_refused(self):
        staff = self.sheet_of(self.emp_c, 'staff')
        u_c = self._make_user('k_staff_c', self.staff_group_ids)
        self.emp_c.user_id = u_c
        detail = self.call_kpi(u_c, 'get_sheet', staff.id)
        self.refused(u_c, 'save_self', staff.id, self.values(detail, HT=150))
        self.refused(u_c, 'save_self', staff.id, self.values(detail, KL=0.5))

    def test_cannot_edit_after_submitting_and_cannot_submit_twice(self):
        detail = self.submit_flow(self.u_a, self.emp_a, GD=1, KL=1)
        self.assertFalse(detail['caps']['edit'] or detail['caps']['submit'])
        self.refused(self.u_a, 'save_self', self.sheet_a.id, self.values(detail, GD=2))
        self.refused(self.u_a, 'submit_sheet', self.sheet_a.id)

    def test_owner_cannot_evaluate_or_see_unit_results_before_the_lock(self):
        self.submit_flow(self.u_a, self.emp_a, GD=2, KL=1)
        detail = self.call_kpi(self.u_a, 'get_sheet', self.sheet_a.id)
        self.refused(self.u_a, 'evaluate_sheet', self.sheet_a.id, self.values(detail, GD=2, KL=1), '')
        self.assertFalse(detail['caps']['results'])
        row = self.call_kpi(self.u_a, 'get_overview')['my_sheets'][0]
        self.assertNotIn('final_score', row)

    def test_account_without_profile_or_role_is_refused(self):
        stranger = self._make_user('k_stranger', [self.env.ref('base.group_user').id])
        self.refused(stranger, 'get_overview')
        self.refused(stranger, 'get_sheet', self.sheet_a.id)


@tagged('post_install', '-at_install', 'edu_hr_kpi')
class TestServiceScope(ServiceCase):
    """Đơn vị đánh giá theo đơn vị chụp trên phiếu; vai quản lý và phiếu của chính mình do Admin đánh giá."""

    def submit_all(self):
        self.submit_flow(self.u_a, self.emp_a, GD=2, KL=1)
        self.submit_flow(self.u_a2, self.emp_a2, GD=2, KL=1)
        self.submit_flow(self.u_b, self.emp_b, GD=2, KL=1)

    def evaluate(self, user, sheet, **by_code):
        detail = self.call_kpi(user, 'get_sheet', sheet.id)
        return self.call_kpi(user, 'evaluate_sheet', sheet.id, self.values(detail, **by_code), 'Nhận xét')

    def test_faculty_head_sees_and_evaluates_the_faculty_only(self):
        self.submit_all()
        self.assertEqual(self.ids(self.head_a), {self.sheet_a.id, self.sheet_a2.id})    # không thấy phiếu của khoa B
        self.assertEqual(self.evaluate(self.head_a, self.sheet_a2, GD=2, KL=1)['state'], 'evaluated')
        self.refused(self.head_a, 'get_sheet', self.sheet_b.id)
        self.refused(self.head_a, 'return_sheet', self.sheet_b.id, 'Ngoài phạm vi khoa')
        self.assertEqual(self.ids(self.head_b), {self.sheet_b.id})

    def test_subject_deputy_is_limited_to_the_subject(self):
        self.submit_all()
        self.assertEqual(self.ids(self.deputy_sa), {self.sheet_a.id})
        self.assertEqual(self.evaluate(self.deputy_sa, self.sheet_a, GD=1, KL=1)['state'], 'evaluated')
        self.refused(self.deputy_sa, 'get_sheet', self.sheet_a2.id)

    def test_secretary_evaluates_in_the_faculty(self):
        self.make_secretary()
        self.submit_all()
        self.assertEqual(self.ids(self.secretary_user), {self.sheet_a.id, self.sheet_a2.id})
        self.assertEqual(self.evaluate(self.secretary_user, self.sheet_a, GD=2, KL=1)['state'], 'evaluated')

    def test_holders_sheet_is_for_the_admin_only(self):
        """Phiếu của Trưởng khoa (người giữ vai quyền) không ai trong phạm vi đánh giá; Phó bộ môn cũng vậy."""
        self.submit_flow(self.head_a, self.emp_head_a, GD=1, KL=1)
        self.submit_flow(self.deputy_sa, self.emp_dep, GD=1, KL=1)
        self.assertNotIn(self.sheet_head.id, self.ids(self.deputy_sa))
        self.refused(self.deputy_sa, 'get_sheet', self.sheet_head.id)
        # Trưởng khoa không đánh giá phiếu của chính mình hay của Phó bộ môn thuộc khoa mình.
        own = self.call_kpi(self.head_a, 'get_sheet', self.sheet_head.id)
        self.assertFalse(own['caps']['evaluate'])
        self.refused(self.head_a, 'evaluate_sheet', self.sheet_head.id, self.values(own, GD=1, KL=1), '')
        sheet_dep = self.sheet_of(self.emp_dep)
        self.assertNotIn(sheet_dep.id, self.ids(self.head_a))
        self.refused(self.head_a, 'get_sheet', sheet_dep.id)
        # Admin đánh giá được cả hai.
        for sheet in (self.sheet_head, sheet_dep):
            sheet.action_evaluate()
            self.assertEqual(sheet.state, 'evaluated')

    def test_admin_sees_every_sheet_and_may_evaluate_through_the_service(self):
        self.submit_all()
        admin_ids = self.ids(self.admin)
        self.assertTrue({self.sheet_a.id, self.sheet_a2.id, self.sheet_b.id} <= admin_ids)
        self.assertEqual(self.evaluate(self.admin, self.sheet_b, GD=2, KL=1)['state'], 'evaluated')

    def test_evaluation_needs_values_for_every_manual_line(self):
        self.submit_all()
        detail = self.call_kpi(self.head_a, 'get_sheet', self.sheet_a.id)
        self.refused(self.head_a, 'evaluate_sheet', self.sheet_a.id, self.values(detail, GD=1), '')
        self.refused(self.head_a, 'evaluate_sheet', self.sheet_a.id, [], '')
        self.refused(self.head_a, 'evaluate_sheet', self.sheet_a.id, self.values(detail, GD=1, KL=1), 'x' * 2001)
        self.assertEqual(self.sheet_a.state, 'submitted')

    def test_cannot_evaluate_a_sheet_that_was_not_submitted(self):
        detail = self.call_kpi(self.head_a, 'get_sheet', self.sheet_a.id)
        self.assertFalse(detail['caps']['evaluate'])
        self.refused(self.head_a, 'evaluate_sheet', self.sheet_a.id, self.values(detail, GD=1, KL=1), '')
        self.refused(self.head_a, 'return_sheet', self.sheet_a.id, 'Chưa gửi mà đã trả lại')

    def test_scope_follows_the_unit_snapshot_not_the_current_unit(self):
        self.submit_all()
        self.emp_a.with_user(self.admin).write({'department_id': self.subject_b.id})
        self.assertIn(self.sheet_a.id, self.ids(self.head_a))
        self.assertNotIn(self.sheet_a.id, self.ids(self.head_b))
        self.refused(self.head_b, 'get_sheet', self.sheet_a.id)
        self.assertEqual(self.evaluate(self.head_a, self.sheet_a, GD=2, KL=1)['state'], 'evaluated')

    def test_expired_grant_loses_the_scope(self):
        self.submit_all()
        self.grant_head_a.write({'date_from': self.today - timedelta(days=10), 'date_to': self.today - timedelta(days=1)})
        self.refused(self.head_a, 'list_unit_sheets', self.period.id)
        self.refused(self.head_a, 'get_sheet', self.sheet_a.id)

    def test_school_leaders_see_no_sheet_details(self):
        self.submit_all()
        overview = self.call_kpi(self.rector, 'get_overview')
        self.assertEqual((overview['my_sheets'], overview['can_evaluate']), ([], False))
        self.refused(self.rector, 'list_unit_sheets', self.period.id)
        self.refused(self.rector, 'get_sheet', self.sheet_a.id)
        self.refused(self.rector, 'return_sheet', self.sheet_a.id, 'Hiệu trưởng không đánh giá phiếu')

    def test_draft_periods_are_hidden_from_non_admins(self):
        draft = self.Period.create({'year_id': self._year(2050).id})
        names = {p['id'] for p in self.call_kpi(self.u_a, 'get_overview')['periods']}
        self.assertNotIn(draft.id, names)
        self.assertIn(draft.id, {p['id'] for p in self.call_kpi(self.admin, 'get_overview')['periods']})
        self.refused(self.u_a, 'get_overview', draft.id)

    def test_list_filters_by_state_and_rejects_bad_arguments(self):
        self.submit_all()
        rows = self.call_kpi(self.head_a, 'list_unit_sheets', self.period.id, 'submitted')['rows']
        self.assertEqual({r['id'] for r in rows}, {self.sheet_a.id, self.sheet_a2.id})
        self.refused(self.head_a, 'list_unit_sheets', self.period.id, 'bogus')
        self.refused(self.head_a, 'list_unit_sheets', self.period.id, None, 0)
        self.refused(self.head_a, 'list_unit_sheets', 'x')
