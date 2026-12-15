"""B4 – Lịch sử vai trò trên từng dòng của Ma trận phân quyền (`get_history`): chỉ đọc, chỉ Admin kiêm Phụ trách.

Phải hiện cả vai đang chạy, đã kết thúc (có số QĐ miễn nhiệm), đã hủy nhập nhầm (lưu trữ + lý do), bị thu hồi do quy tắc một vai
quản lý mỗi đơn vị (ghi rõ vai và lý do) và vai cấp tay (chỉ đọc). Mỗi test kiểm trạng thái thật, không chỉ hình dạng dữ liệu.
"""
from odoo.exceptions import UserError
from odoo.tests import tagged

from .test_role_assignment import D10
from .test_role_matrix_write import WriteCase
from .test_role_one_per_unit import START


class HistoryCase(WriteCase):

    def history(self, employee, user=None):
        return self.Matrix.with_user(user or self.admin2).get_history(employee.id)

    def item(self, data, **match):
        found = [i for i in data['items'] if all(i.get(k) == v for k, v in match.items())]
        self.assertEqual(len(found), 1, (match, data['items']))
        return found[0]


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleHistory(HistoryCase):

    def test_a_person_without_roles_has_an_empty_history(self):
        data = self.history(self._person(self.faculty))
        self.assertEqual((data['items'], data['total']), ([], 0))

    def test_a_running_role_shows_unit_dates_decision_and_source(self):
        person = self._person(self.faculty)
        record = self.assign(person, 'head_faculty', date_from=START)
        item = self.item(self.history(person), kind='assignment', id=record.id)
        self.assertEqual((item['outcome'], item['unit'], item['date_from'], item['source']),
                         ('running', self.faculty.name, str(START), 'matrix'))
        self.assertEqual(item['decision_no'], record.decision_no)
        self.assertTrue(item['events'])                                         # có dòng nhật ký "cấp"
        self.assertEqual(item['events'][0]['user'], self.admin2.name)

    def test_an_ended_role_keeps_both_decision_numbers(self):
        person = self._person(self.faculty)
        record = self.assign(person, 'deputy_faculty', date_from=START)
        self.confirm_end_of(record)
        item = self.item(self.history(person), id=record.id)
        self.assertEqual((item['outcome'], item['end_decision_no'], item['archived']), ('ended', 'QĐ-HẾT-H', False))

    def confirm_end_of(self, record):
        self.Matrix.with_user(self.admin2).confirm_end(record.id, str(D10), 'QĐ-HẾT-H')

    def test_a_cancelled_role_is_listed_with_its_reason_though_archived(self):
        person = self._person(self.faculty)
        record = self.assign(person, 'head_faculty')
        self.Matrix.with_user(self.admin2).confirm_cancel(record.id, 'Chọn nhầm người')
        self.assertFalse(record.active)
        item = self.item(self.history(person), id=record.id)
        self.assertEqual((item['outcome'], item['archived']), ('cancelled', True))
        self.assertIn('Chọn nhầm người', item['reason'])
        self.assertFalse([c for c in self.row_of(person)['chips'] if c['kind'] == 'assignment' and c['id'] == record.id])

    def test_a_role_revoked_by_the_one_role_per_unit_rule_names_the_role_and_the_reason(self):
        person = self._person(self.faculty)
        deputy = self.assign(person, 'deputy_faculty', date_from=START)
        result = self.confirm(self.values(person, 'head_unit', decision_no='QĐ-TRƯỞNG'))
        data = self.history(person)
        old = self.item(data, id=deputy.id)
        self.assertEqual(old['outcome'], 'revoked')
        self.assertEqual((old['title'], old['unit'], old['end_decision_no']), ('Phó Trưởng khoa · QL41', self.faculty.name, 'QĐ-TRƯỞNG'))
        self.assertIn('QĐ-TRƯỞNG', old['reason'])
        self.assertEqual(self.item(data, id=result['assignment_id'])['outcome'], 'running')

    def test_a_revoked_hand_grant_is_listed_read_only(self):
        person = self._person(self.faculty)
        manual = self.Grant.create({'user_id': person.user_id.id, 'role': 'deputy_faculty',
                                    'department_id': self.faculty.id, 'date_from': START})
        self.confirm(self.values(person, 'head_unit', decision_no='QĐ-CẤP-TAY'))
        item = self.item(self.history(person), kind='grant', id=manual.id)
        self.assertEqual((item['outcome'], item['source']), ('revoked', 'grant'))
        self.assertIn('QĐ-CẤP-TAY', item['reason'])

    def test_a_role_linked_to_a_hand_grant_is_not_listed_twice(self):
        person = self._person(self.faculty)
        self.Grant.create({'user_id': person.user_id.id, 'role': 'deputy_faculty',
                           'department_id': self.faculty.id, 'date_from': START})
        linked = self.assign(person, 'deputy_faculty', date_from=START)
        data = self.history(person)
        self.assertEqual([(i['kind'], i['id']) for i in data['items']], [('assignment', linked.id)])

    def test_newest_first_and_other_peoples_roles_never_appear(self):
        person, other = self._person(self.faculty), self._person(self.faculty)
        first = self.assign(person, 'deputy_faculty', date_from=START)
        self.assign(other, 'head_faculty', date_from=START)
        second = self.assign(person, 'head_center', unit=self.center, date_from=D10)
        ids = [i['id'] for i in self.history(person)['items']]
        self.assertEqual(ids, [second.id, first.id])

    def test_reading_the_history_changes_nothing(self):
        person = self._person(self.faculty)
        self.assign(person, 'deputy_faculty', date_from=START)
        self.confirm(self.values(person, 'head_unit'))
        before = (self.count(), self.env['edu.hr.audit.log'].sudo().search_count([]))
        self.history(person)
        self.assertEqual((self.count(), self.env['edu.hr.audit.log'].sudo().search_count([])), before)


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleHistoryAccess(HistoryCase):

    def test_only_the_hr_admin_may_read_it(self):
        person = self._person(self.faculty)
        self.assign(person, 'head_faculty')
        for user in (self.head_person.user_id, self.rector_person.user_id, self.manager, self.plain, self.system_only):
            with self.subTest(user=user.login):
                self.denied(lambda: self.history(person, user))

    def test_a_forged_employee_is_rejected(self):
        for bad in (10 ** 9, -1, 0, 'x', True, None, [1]):
            with self.subTest(employee=bad):
                self.denied(lambda: self.Matrix.with_user(self.admin2).get_history(bad), UserError)
