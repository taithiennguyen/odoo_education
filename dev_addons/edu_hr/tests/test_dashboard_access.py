"""Đợt G: phân quyền dashboard — ai xem bản nào, không lộ dữ liệu ngoài phạm vi, không có kỷ luật ở bản đơn vị,
payload không có trường nhạy cảm, số truy vấn không tăng theo số hồ sơ."""
import json
from datetime import timedelta

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .dashboard_common import MONEY_WORDS, DashboardCase, period, walk

DENIED = (AccessError,)


@tagged('post_install', '-at_install', 'edu_hr')
class TestDashboardWhoMaySee(DashboardCase):

    def all_calls(self, user, grant_id=False):
        dash = self.dash(user)
        return (
            (dash.get_dashboard, None, grant_id),
            (dash.list_movements, None, 0, False, grant_id),
            (dash.list_decisions, 'reward', None, False, '', 0, grant_id),
        )

    def assertAllDenied(self, user, grant_id=False, msg=''):
        for call in self.all_calls(user, grant_id):
            with self.subTest(call=call[0].__name__, grant=grant_id, msg=msg):
                self.deny(*call)

    # ---------------------------------------------------------------- toàn trường
    def test_school_viewers_see_the_same_numbers(self):
        manager = self.dash(self.hr_admin).get_dashboard()
        admin = self.dash(self.env.ref('base.user_admin')).get_dashboard()
        rector = self.dash(self.rector).get_dashboard(None, self.grant_rector.id)
        self.assertEqual(manager, admin)
        # Cùng số liệu; chỉ khóa scope.manager khác nhau (Phụ trách = True, Hiệu trưởng theo vai = False)
        self.assertEqual((manager['scope']['manager'], rector['scope']['manager']), (True, False))
        rector['scope']['manager'] = True
        self.assertEqual(manager, rector)
        self.assertEqual(manager['totals']['active'], 11)
        for kind in ('reward', 'discipline'):
            self.assertEqual(self.dash(self.hr_admin).list_decisions(kind),
                             self.dash(self.rector).list_decisions(kind, None, False, '', 0, self.grant_rector.id))
        self.assertEqual(self.dash(self.hr_admin).list_movements(),
                         self.dash(self.rector).list_movements(None, 0, False, self.grant_rector.id))

    def test_manager_who_is_not_a_system_administrator_is_denied(self):
        """Đợt I3: Phụ trách nhân sự = quản trị kiêm nhóm Phụ trách; chỉ có nhóm thì không có dashboard."""
        self.assertFalse(self.manager._is_admin())
        self.assertFalse(self.manager.has_group('base.group_system'))
        self.assertTrue(self.manager.has_group('edu_hr.group_edu_hr_manager'))
        self.assertAllDenied(self.manager, False, 'chỉ có nhóm Phụ trách')
        self.assertAllDenied(self.manager, 0, 'chỉ có nhóm Phụ trách, grant_id = 0')
        self.assertEqual(self.dash(self.manager).get_entries(), [])

    def test_manager_who_is_a_system_administrator_sees_the_school_dashboard(self):
        self.assertTrue(self.hr_admin.has_group('base.group_system'))
        self.assertTrue(self.hr_admin.has_group('edu_hr.group_edu_hr_manager'))
        self.assertEqual(self.dash(self.hr_admin).get_dashboard()['scope']['kind'], 'school')
        self.assertEqual(self.dash(self.hr_admin).get_dashboard(None, 0)['scope']['kind'], 'school')

    def test_system_administrator_without_the_manager_group_is_denied(self):
        only_system = self._make_user('sys_only_dash', [self.env.ref('base.group_system').id])
        self.assertAllDenied(only_system, False, 'quản trị nhưng không có nhóm Phụ trách')
        self.assertEqual(self.dash(only_system).get_entries(), [])

    def test_manager_cannot_choose_a_unit_grant(self):
        for grant_id in (self.grant_head_a.id, self.grant_rector.id, 999999, True, '1'):
            with self.subTest(grant_id=grant_id):
                self.deny(self.dash(self.hr_admin).get_dashboard, None, grant_id)

    # ---------------------------------------------------------------- bị từ chối
    def test_secretary_plain_and_nobody_are_denied(self):
        grant = self.make_secretary()
        self.assertAllDenied(self.secretary_user, grant.id, 'thư ký')
        self.assertAllDenied(self.secretary_user, False, 'thư ký không chọn vai')
        self.assertAllDenied(self.plain, False, 'người thường')
        self.assertAllDenied(self.plain, self.grant_head_a.id, 'người thường mượn mã quyền')
        nobody = self._make_user('g_nobody', [self.env.ref('base.group_user').id])
        self.assertAllDenied(nobody, False, 'tài khoản nội bộ không quyền')

    def test_scoped_user_must_name_one_of_its_own_effective_grants(self):
        for grant_id in (False, None, 0, '1', True, 987654321, self.grant_head_b.id, self.grant_rector.id,
                         [self.grant_head_a.id]):
            with self.subTest(grant_id=grant_id):
                self.assertAllDenied(self.head_a, grant_id)
        self.assertTrue(self.dash(self.head_a).get_dashboard(None, self.grant_head_a.id))

    def test_expired_archived_or_suspended_grants_are_denied(self):
        self.assertTrue(self.dash(self.head_a).get_dashboard(None, self.grant_head_a.id))
        self.head_a.group_ids = [(4, self.env.ref('hr.group_hr_user').id)]            # quyền HR rộng: Tạm treo
        self.assertAllDenied(self.head_a, self.grant_head_a.id, 'tạm treo')
        self.head_a.group_ids = [(3, self.env.ref('hr.group_hr_user').id)]
        self.grant_head_a.write({'date_from': self.today - timedelta(days=4), 'date_to': self.today - timedelta(days=1)})
        self.assertAllDenied(self.head_a, self.grant_head_a.id, 'hết hạn')
        self.grant_head_a.write({'date_to': False})
        self.grant_head_a.active = False
        self.assertAllDenied(self.head_a, self.grant_head_a.id, 'lưu trữ')
        self.grant_head_a.active = True
        future = self.grants.create({
            'user_id': self.head_b.id, 'role': 'deputy_subject', 'department_id': self.subject_b.id,
            'date_from': self.today + timedelta(days=3)})
        self.assertAllDenied(self.head_b, future.id, 'chưa hiệu lực')

    def test_holder_of_both_school_and_unit_roles_gets_exactly_the_selected_scope(self):
        vice = self.grants.create({'user_id': self.deputy_sa.id, 'role': 'vice_rector'})
        school = self.dash(self.deputy_sa).get_dashboard(None, vice.id)
        unit = self.dash(self.deputy_sa).get_dashboard(None, self.grant_deputy_sa.id)
        self.assertEqual((school['scope']['kind'], school['totals']['active'], 'unassigned' in school['totals']),
                         ('school', 11, True))
        self.assertEqual((unit['scope']['kind'], unit['totals']['active'], 'unassigned' in unit['totals']),
                         ('unit', 3, False))
        self.assertNotEqual(school['totals'], unit['totals'])
        self.assertEqual(set(unit['scope']), {'kind', 'label', 'manager'})   # Đợt U: không còn khóa cờ kỷ luật; A7 thêm manager
        self.assertFalse(unit['scope']['manager'])
        self.deny(self.dash(self.deputy_sa).list_decisions, 'discipline', None, False, '', 0, self.grant_deputy_sa.id)
        self.assertEqual(self.dash(self.deputy_sa).list_decisions('discipline', None, False, '', 0, vice.id)['total'], 2)
        self.assertAllDenied(self.deputy_sa, False, 'không chọn vai thì không gộp quyền')

    def test_entries_list_exactly_what_the_user_may_open(self):
        def entries(user):
            return self.dash(user).get_entries()

        self.assertEqual([(e['grant_id'], e['scope']) for e in entries(self.hr_admin)], [(0, 'school')])
        self.assertEqual([(e['grant_id'], e['scope']) for e in entries(self.rector)],
                         [(self.grant_rector.id, 'school')])
        self.assertEqual([(e['grant_id'], e['scope']) for e in entries(self.head_a)],
                         [(self.grant_head_a.id, 'unit')])
        self.assertEqual(entries(self.head_a)[0]['label'], 'Khoa A')
        vice = self.grants.create({'user_id': self.deputy_sa.id, 'role': 'vice_rector'})
        self.assertEqual({e['grant_id'] for e in entries(self.deputy_sa)}, {vice.id, self.grant_deputy_sa.id})
        self.make_secretary()
        self.assertEqual(entries(self.secretary_user), [])
        self.assertEqual(entries(self.plain), [])
        self.grant_head_a.active = False
        self.assertEqual(entries(self.head_a), [])
        for entry in entries(self.hr_admin):
            self.assertEqual(set(entry), {'grant_id', 'scope', 'label'})
        self.assertEqual(entries(self.manager), [])          # Đợt I3: chỉ có nhóm Phụ trách thì không có mục dashboard

    def test_workspace_gives_managers_a_dashboard_only_role(self):
        profiles = self.env['edu.hr.scoped.profile']
        workspace = profiles.with_user(self.hr_admin).get_workspace()
        self.assertEqual([(item['id'], item['scope']) for item in workspace], [(0, 'manager')])
        self.assertEqual(workspace[0]['units'], [])
        self.deny(profiles.with_user(self.hr_admin).list_profiles)           # vẫn không đi vào danh sách hồ sơ theo phạm vi
        self.deny(profiles.with_user(self.hr_admin).school_dashboard, 0)
        self.deny(profiles.with_user(self.manager).get_workspace)           # Đợt I3: chỉ có nhóm thì không có vai dashboard
        head = profiles.with_user(self.head_a).get_workspace()
        self.assertEqual([item['scope'] for item in head], ['unit'])
        self.deny(profiles.with_user(self.plain).get_workspace)

    def test_school_dashboard_of_f1_is_unchanged(self):
        counts = self.env['edu.hr.scoped.profile'].with_user(self.rector).school_dashboard(self.grant_rector.id)
        self.assertEqual(set(counts), {'total', 'lecturers', 'staff', 'both'})
        self.deny(self.env['edu.hr.scoped.profile'].with_user(self.head_a).school_dashboard, self.grant_head_a.id)

    # ---------------------------------------------------------------- ORM trực tiếp, RPC, payload
    def test_direct_orm_and_export_stay_blocked_for_scoped_users(self):
        for model in ('edu.hr.status.log', 'edu.hr.transfer', 'edu.hr.departure', 'edu.hr.reward',
                      'edu.hr.discipline', 'edu.hr.audit.log'):
            with self.subTest(model=model):
                self.deny(self.env[model].with_user(self.head_a).search, [])
                self.deny(self.env[model].with_user(self.rector).search, [])
        self.deny(self.emp_a.with_user(self.head_a).export_data, ['name'], exc=UserError)
        self.deny(self.emp_a.with_user(self.rector).export_data, ['name'], exc=UserError)
        self.deny(self.emp_a.with_user(self.head_a).read, ['staff_code'])

    def test_only_the_four_dashboard_methods_are_public(self):
        from odoo.addons.edu_hr.models.dashboard import EduHrDashboard
        public = {name for name, value in vars(EduHrDashboard).items()
                  if not name.startswith('_') and callable(value)}
        self.assertEqual(public, {'get_entries', 'get_dashboard', 'list_movements', 'list_decisions'})

    def test_payloads_have_no_sensitive_keys_and_no_employee_ids(self):
        for user, grant in ((self.hr_admin, False), (self.rector, self.grant_rector.id),
                            (self.head_a, self.grant_head_a.id), (self.deputy_sa, self.grant_deputy_sa.id)):
            dash = self.dash(user)
            payloads = [dash.get_dashboard(None, grant), dash.list_movements(None, 0, False, grant),
                        dash.list_decisions('reward', None, False, '', 0, grant)]
            if user in (self.hr_admin, self.rector):
                payloads.append(dash.list_decisions('discipline', None, False, '', 0, grant))
            keys, values = walk(payloads)
            with self.subTest(user=user.login):
                for word in MONEY_WORDS:
                    self.assertFalse([key for key in keys if word in key.lower()], (word, keys))
                self.assertFalse({'employee_id', 'user_id', 'res_id', 'attachment_ids', 'raw', 'url'} & keys)
                self.assertNotIn('bí mật', ' '.join(values))
                json.dumps(payloads)                       # chỉ gồm kiểu dữ liệu JSON thuần


@tagged('post_install', '-at_install', 'edu_hr')
class TestDashboardUnitScope(DashboardCase):
    """Trưởng/phó thấy đúng đơn vị của mình, gồm đơn vị con, và không có kỷ luật."""

    def unit(self, user, grant):
        return self.dash(user).get_dashboard(None, grant.id)

    def pages(self, user, grant, kind, **kw):
        dash, rows, offset = self.dash(user), [], 0
        while True:
            if kind == 'movements':
                page = dash.list_movements(None, offset, False, grant.id)
            else:
                page = dash.list_decisions(kind, None, kw.get('unit', False), kw.get('search', ''), offset, grant.id)
            rows += page['rows']
            if not page['has_next']:
                return rows, page['total']
            offset += len(page['rows'])

    def everything(self, user, grant):
        rows_m, _ = self.pages(user, grant, 'movements')
        rows_r, _ = self.pages(user, grant, 'reward')
        return [self.unit(user, grant), rows_m, rows_r]

    # ---------------------------------------------------------------- số liệu đơn vị
    def test_faculty_head_sees_the_faculty_and_its_subjects(self):
        data = self.unit(self.head_a, self.grant_head_a)
        self.assertEqual(data['scope'], {'kind': 'unit', 'label': 'Khoa A', 'manager': False})
        self.assertEqual(data['totals'], {'active': 6, 'concurrent': 1})
        self.assertEqual(data['by_type'], {'lecturer': 3, 'staff': 1, 'both': 1, 'none': 1})
        self.assertEqual(data['by_status'], {'active': 5, 'on_leave': 1, 'resigned': 1, 'retired': 0})
        self.assertEqual(set(self.unit_rows(data)), {'Khoa A', 'Bộ môn A1', 'Bộ môn A2'})
        self.assertEqual(self.unit_rows(data)['Khoa A']['total'], 6)
        self.assertEqual({item['name'] for item in data['filters']['units']}, {'Khoa A', 'Bộ môn A1', 'Bộ môn A2'})
        self.assertEqual(data['movements']['counts'], {
            'new_profile': 3, 'transfer_unit': 0, 'promotion': 1, 'resigned': 1,
            'retired': 0, 'on_leave': 1, 'returned': 0})
        self.assertEqual(data['movements']['total'], 6)
        self.assertEqual(data['decisions'], {'reward': {'count': 1}})

    def test_other_faculty_gets_its_own_numbers(self):
        data = self.unit(self.head_b, self.grant_head_b)
        self.assertEqual(data['scope']['label'], 'Khoa B')
        self.assertEqual(data['totals'], {'active': 2, 'concurrent': 0})
        self.assertEqual(data['by_status'], {'active': 2, 'on_leave': 0, 'resigned': 0, 'retired': 1})
        self.assertEqual(set(self.unit_rows(data)), {'Khoa B', 'Bộ môn B1'})
        self.assertEqual(data['movements']['counts'], {
            'new_profile': 0, 'transfer_unit': 1, 'promotion': 0, 'resigned': 0,
            'retired': 1, 'on_leave': 0, 'returned': 1})
        self.assertEqual(data['decisions'], {'reward': {'count': 1}})

    def test_unit_totals_differ_from_the_school_and_from_each_other(self):
        school = self.dash(self.hr_admin).get_dashboard()
        a, b = self.unit(self.head_a, self.grant_head_a), self.unit(self.head_b, self.grant_head_b)
        self.assertNotEqual(a['totals'], school['totals'])
        self.assertNotEqual(a['totals'], b['totals'])
        self.assertLess(a['totals']['active'], school['totals']['active'])
        self.assertLess(a['totals']['active'] + b['totals']['active'], school['totals']['active'])

    def test_subject_head_sees_only_the_subject_not_the_parent_faculty_or_siblings(self):
        data = self.unit(self.deputy_sa, self.grant_deputy_sa)
        rows = self.unit_rows(data)
        self.assertEqual(set(rows), {'Bộ môn A1'})
        self.assertEqual((rows['Bộ môn A1']['depth'], rows['Bộ môn A1']['parent_id']), (0, None))
        self.assertEqual(data['totals'], {'active': 3, 'concurrent': 1})
        self.assertEqual({item['name'] for item in data['filters']['units']}, {'Bộ môn A1'})
        self.assertEqual(data['movements']['total'], 5)
        self.assertEqual(data['decisions'], {'reward': {'count': 1}})
        for unit in (self.faculty_a, self.subject_a2, self.faculty_b, self.center):
            with self.subTest(unit=unit.name):
                self.deny(self.dash(self.deputy_sa).list_decisions, 'reward', None, unit.id, '', 0,
                          self.grant_deputy_sa.id)

    def test_unit_filter_must_be_inside_the_scope(self):
        for unit in (self.faculty_b, self.subject_b, self.center):
            self.deny(self.dash(self.head_a).list_decisions, 'reward', None, unit.id, '', 0, self.grant_head_a.id)
        self.deny(self.dash(self.head_a).list_decisions, 'reward', None, 987654321, '', 0, self.grant_head_a.id)
        rows, total = self.pages(self.head_a, self.grant_head_a, 'reward', unit=self.subject_a.id)
        self.assertEqual((total, [row['decision_no'] for row in rows]), (1, ['KT-1']))

    # ---------------------------------------------------------------- không kỷ luật
    def test_unit_dashboards_have_no_discipline_in_any_form(self):
        for user, grant in ((self.head_a, self.grant_head_a), (self.head_b, self.grant_head_b),
                            (self.deputy_sa, self.grant_deputy_sa)):
            with self.subTest(user=user.login):
                payload = self.everything(user, grant)
                keys, values = walk(payload)
                # Đợt U: không còn khóa `show_discipline`; bản đơn vị không có khóa hay chữ liên quan ở bất kỳ đâu
                text = ' '.join(values) + ' ' + ' '.join(keys)
                for word in ('discipline', 'Kỷ luật', 'kỷ luật', 'KL-1', 'KL-2', 'Khiển trách', 'Cảnh cáo'):
                    self.assertNotIn(word, text)
                self.assertNotIn('discipline', payload[0]['decisions'])
                self.assertNotIn('show_discipline', payload[0]['scope'])
                self.assertNotIn('show_discipline', json.dumps(payload, ensure_ascii=False))
                self.deny(self.dash(user).list_decisions, 'discipline', None, False, '', 0, grant.id)

    # ---------------------------------------------------------------- không lộ ngoài phạm vi
    def test_nothing_outside_the_scope_appears_anywhere_for_faculty_a(self):
        text = json.dumps(self.everything(self.head_a, self.grant_head_a), ensure_ascii=False)
        outside = ('NS B1', 'F-B1', 'G B1 Chuyên viên', 'G-B1S', 'G B1 Nghỉ hưu', 'G-B1G', 'Khoa B', 'Bộ môn B1',
                   'Trung tâm C', 'NS C', 'F-C', 'G Chưa đơn vị', 'G-N1', 'G-N2', 'Chưa phân đơn vị', 'KT-2', 'KT-3',
                   'Lao động tiên tiến', 'Bằng khen')
        for word in outside:
            with self.subTest(word=word):
                self.assertNotIn(word, text)
        inside = ('NS A1', 'G A1 Cả hai', 'Khoa A', 'Bộ môn A1', 'Bộ môn A2', 'KT-1')
        for word in inside:
            self.assertIn(word, text)

    def test_nothing_outside_the_scope_appears_anywhere_for_faculty_b(self):
        text = json.dumps(self.everything(self.head_b, self.grant_head_b), ensure_ascii=False)
        for word in ('NS A1', 'F-A1', 'G A1 Cả hai', 'G A1 Tạm nghỉ', 'G A1 Nghỉ việc', 'Khoa A', 'Bộ môn A1',
                     'Bộ môn A2', 'NS A2', 'NS Khoa A', 'Trung tâm C', 'G Chưa đơn vị', 'Chưa phân đơn vị', 'KT-1', 'KT-3'):
            with self.subTest(word=word):
                self.assertNotIn(word, text)
        self.assertIn('Bộ môn B1', text)

    def test_transfer_detail_never_names_a_unit_outside_the_scope(self):
        rows, _ = self.pages(self.head_b, self.grant_head_b, 'movements')
        transfer = next(row for row in rows if row['kind'] == 'transfer_unit')
        self.assertEqual((transfer['unit'], transfer['detail']), ('Bộ môn B1', 'Bộ môn B1'))
        self.assertNotIn('Trung tâm C', json.dumps(rows, ensure_ascii=False))
        school = next(row for row in self.dash(self.hr_admin).list_movements()['rows'] if row['kind'] == 'transfer_unit')
        self.assertIn('Trung tâm C', school['detail'])                     # toàn trường thì được thấy

    def test_people_without_unit_or_with_outside_main_unit_are_never_listed_or_counted(self):
        # g_a1_both kiêm nhiệm tại B1 nhưng đơn vị chính ở A1: chỉ khoa A thấy, khoa B không đếm
        b_text = json.dumps(self.everything(self.head_b, self.grant_head_b), ensure_ascii=False)
        self.assertNotIn('G-A1B', b_text)
        self.assertEqual(self.unit(self.head_b, self.grant_head_b)['totals']['concurrent'], 0)
        for user, grant in ((self.head_a, self.grant_head_a), (self.head_b, self.grant_head_b)):
            data = self.unit(user, grant)
            self.assertNotIn('unassigned', data['totals'])
            rows, total = self.pages(user, grant, 'movements')
            self.assertFalse([row for row in rows if row['unit'] in ('Chưa phân đơn vị', '')])
            self.assertEqual(total, data['movements']['total'])

    def test_search_cannot_reach_people_outside_the_scope(self):
        dash = self.dash(self.head_a)
        for term in ('NS B', 'F-B1', 'G Chưa', 'G-N1', 'NS C', 'KT-2'):
            with self.subTest(term=term):
                page = dash.list_decisions('reward', None, False, term, 0, self.grant_head_a.id)
                self.assertEqual((page['total'], page['rows'], page['has_next']), (0, [], False))
        self.assertEqual(dash.list_decisions('reward', None, False, 'NS A', 0, self.grant_head_a.id)['total'], 1)

    def test_pagination_totals_match_the_rows_for_unit_scope(self):
        for index in range(30):
            self.env['edu.hr.reward'].create({
                'employee_id': self.emp_a.id, 'date': self.today - timedelta(days=1), 'reward_type': 'Phân trang',
                'decision_no': 'PTU-%02d' % index})
        for index in range(5):
            self.env['edu.hr.reward'].create({
                'employee_id': self.emp_b.id, 'date': self.today - timedelta(days=1), 'reward_type': 'Phân trang B',
                'decision_no': 'PTB-%02d' % index})
        rows, total = self.pages(self.head_a, self.grant_head_a, 'reward')
        self.assertEqual((total, len(rows)), (31, 31))
        self.assertFalse([row for row in rows if row['decision_no'].startswith('PTB')])
        self.assertEqual(len({row['id'] for row in rows}), 31)
        self.assertEqual(self.unit(self.head_a, self.grant_head_a)['decisions']['reward']['count'], 31)

    def test_a_departed_person_in_scope_shows_a_name_but_cannot_be_opened(self):
        rows, _ = self.pages(self.head_a, self.grant_head_a, 'movements')
        gone = next(row for row in rows if row['kind'] == 'resigned')
        self.assertEqual((gone['name'], gone['staff_code'], gone['unit']), ('G A1 Nghỉ việc', 'G-A1G', 'Bộ môn A1'))
        self.assertFalse({'employee_id', 'id', 'res_id'} & set(gone))
        self.deny(self.env['edu.hr.scoped.profile'].with_user(self.head_a).read_profile, self.g_a1_gone.id,
                  self.grant_head_a.id)                                   # hồ sơ lưu trữ vẫn không mở được (F1)


@tagged('post_install', '-at_install', 'edu_hr')
class TestDashboardPerformance(DashboardCase):

    def measure(self, user, grant_id=False):
        dash = self.dash(user)

        def run():
            dash.get_dashboard(None, grant_id)
            dash.list_movements(None, 0, False, grant_id)
            dash.list_decisions('reward', None, False, '', 0, grant_id)

        run()                                             # làm nóng bộ đệm quyền/nhóm
        self.env.flush_all()
        before = self.env.cr.sql_log_count
        run()
        return self.env.cr.sql_log_count - before

    def grow(self, count, prefix):
        units = (self.subject_a, self.subject_a2, self.subject_b, self.center)
        employees = self.env['hr.employee'].create([{
            'name': '%s %s' % (prefix, index), 'staff_code': '%s-%04d' % (prefix, index),
            'is_lecturer': index % 2 == 0, 'is_staff': index % 2 == 1 or index % 3 == 0,
            'department_id': units[index % 4].id,
        } for index in range(count)])
        self.env['edu.hr.reward'].create([{
            'employee_id': employee.id, 'date': self.today - timedelta(days=1), 'reward_type': 'Tải',
            'decision_no': 'TAI-%s' % employee.id} for employee in employees[::5]])
        self.env.flush_all()

    def test_query_count_does_not_grow_with_the_number_of_profiles(self):
        viewers = ((self.hr_admin, False), (self.head_a, self.grant_head_a.id), (self.deputy_sa, self.grant_deputy_sa.id),
                   (self.rector, self.grant_rector.id))
        before = [self.measure(user, grant) for user, grant in viewers]
        self.grow(30, 'PA')                                # khoảng 4 lần số hồ sơ ban đầu
        middle = [self.measure(user, grant) for user, grant in viewers]
        self.grow(300, 'PB')                               # hơn 10 lần số hồ sơ ban đầu
        after = [self.measure(user, grant) for user, grant in viewers]
        self.assertEqual(before, middle)
        self.assertEqual(before, after)
        self.assertLess(max(after), 60)                    # và là một số nhỏ cố định
        total = self.dash(self.hr_admin).get_dashboard()['totals']['active']
        self.assertGreater(total, 330)                     # dữ liệu thật sự đã lớn lên
