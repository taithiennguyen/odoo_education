"""Điểm mở rộng tab của Trang cá nhân (G1, 10/12/2026): `_edu_extra_tabs` và khóa `extra_tabs`."""
from datetime import date
from unittest.mock import patch

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tools import mute_logger

from odoo.addons.edu_hr.models.personal_view import PersonalView

from .common import EduHrCase

OLD_KEYS = {'mode', 'modes', 'dual', 'employee', 'groups', 'payslip', 'processes', 'decisions',
            'decision_files', 'work_timeline'}
PERSONAL_VIEW = 'edu.hr.personal.view'


@tagged('post_install', '-at_install', 'edu_hr')
class TestPersonalExtension(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.employee = cls.env['hr.employee'].with_user(cls.manager).create({
            'name': 'Người mở rộng tab', 'staff_code': '9600', 'work_email': 'tab@t.vn',
            'is_lecturer': True, 'is_staff': True,
        })
        cls.employee.write({'user_id': cls.manager.id})

    def _page(self, user=None, mode=None):
        return self.env[PERSONAL_VIEW].with_user(user or self.manager).get_personal_page(mode)

    def _patch(self, tabs):
        """Thay điểm mở rộng bằng hàm giả (giống một module khác ghi đè `_edu_extra_tabs`)."""
        if callable(tabs):
            return patch.object(self.registry[PERSONAL_VIEW], '_edu_extra_tabs', tabs)
        return patch.object(self.registry[PERSONAL_VIEW], '_edu_extra_tabs', lambda self, emp, mode: tabs)

    def test_without_any_extension_the_page_is_unchanged_plus_an_empty_list(self):
        # Dùng hàm gốc của edu_hr, không phụ thuộc module mở rộng nào đang cài (vd. edu_hr_research).
        with self._patch(lambda view, emp, mode: PersonalView._edu_extra_tabs(view, emp, mode)):
            page = self._page()
        self.assertEqual(page['extra_tabs'], [])
        self.assertTrue(OLD_KEYS <= set(page))
        self.assertEqual(set(page) - OLD_KEYS, {'extra_tabs'})
        self.assertEqual(page['employee']['staff_code'], '9600')

    def test_default_hook_returns_nothing(self):
        view = self.env[PERSONAL_VIEW]
        self.assertEqual(PersonalView._edu_extra_tabs(view, self.employee, 'lecturer'), [])

    def test_extension_tab_is_returned_sorted_and_cleaned(self):
        tabs = [
            {'key': 'kpi', 'label': ' KPIs ', 'icon': 'fa fa-line-chart', 'sequence': 30, 'data': {'a': [1, 2]},
             'secret': 'không được lọt ra'},
            {'key': 'research', 'label': 'Nghiên cứu khoa học', 'sequence': 20, 'data': None},
            {'key': 'aaa', 'label': 'Cùng thứ tự', 'icon': 'javascript:alert(1)', 'sequence': 20, 'data': {'d': date(2026, 12, 10)}},
        ]
        with self._patch(tabs):
            result = self._page()['extra_tabs']
        self.assertEqual([tab['key'] for tab in result], ['aaa', 'research', 'kpi'])
        self.assertEqual(result[0]['icon'], 'fa fa-puzzle-piece')          # biểu tượng lạ bị thay bằng mặc định
        self.assertEqual(result[1]['icon'], 'fa fa-puzzle-piece')
        self.assertEqual(result[2]['icon'], 'fa fa-line-chart')
        self.assertEqual(result[2]['label'], 'KPIs')
        self.assertEqual(set(result[2]), {'key', 'label', 'icon', 'sequence', 'data'})   # khóa lạ bị bỏ
        self.assertEqual(result[2]['data'], {'a': [1, 2]})

    def test_core_keys_duplicates_and_malformed_tabs_are_dropped(self):
        tabs = [
            {'key': 'profile', 'label': 'Giả hồ sơ'}, {'key': 'history', 'label': 'Giả quá trình'},
            {'key': 'payslip', 'label': 'Giả lương'},
            {'key': 'Bad Key', 'label': 'x'}, {'key': '1abc', 'label': 'x'}, {'key': 'a' * 41, 'label': 'x'},
            {'key': 'nolabel'}, {'key': 'blank', 'label': '   '}, {'key': 'numlabel', 'label': 5},
            {'key': 123, 'label': 'x'}, 'không phải dict', None,
            {'key': 'ok', 'label': 'Hợp lệ', 'sequence': True},
            {'key': 'ok', 'label': 'Trùng khóa'},
        ]
        with self._patch(tabs):
            result = self._page()['extra_tabs']
        self.assertEqual([(tab['key'], tab['label'], tab['sequence']) for tab in result], [('ok', 'Hợp lệ', 100)])

    def test_non_list_result_is_ignored(self):
        for value in (None, 'text', {'key': 'x', 'label': 'x'}, 5):
            with self._patch(value):
                self.assertEqual(self._page()['extra_tabs'], [])

    def test_non_serialisable_data_drops_only_that_tab(self):
        tabs = [{'key': 'bad', 'label': 'Hỏng', 'data': {'x': object()}},
                {'key': 'good', 'label': 'Tốt', 'data': {'x': 1}}]
        with self._patch(tabs), mute_logger('odoo.addons.edu_hr.models.personal_view'):
            result = self._page()['extra_tabs']
        self.assertEqual([tab['key'] for tab in result], ['good'])

    def test_failing_extension_does_not_break_the_page(self):
        def boom(self, emp, mode):
            raise ValueError('lỗi của module mở rộng')
        with self._patch(boom), self.assertLogs('odoo.addons.edu_hr.models.personal_view', 'ERROR'):
            page = self._page()
        self.assertEqual(page['extra_tabs'], [])
        self.assertEqual(page['employee']['name'], 'Người mở rộng tab')
        self.assertTrue(page['groups'])

    def test_failing_sql_inside_extension_does_not_poison_the_transaction(self):
        def bad_sql(self, emp, mode):
            self.env.cr.execute('SELECT * FROM bang_khong_ton_tai')
        with self._patch(bad_sql), mute_logger('odoo.sql_db'), self.assertLogs('odoo.addons.edu_hr.models.personal_view', 'ERROR'):
            page = self._page()
        self.assertEqual(page['extra_tabs'], [])
        self.assertEqual(self.env['hr.employee'].sudo().search_count([('staff_code', '=', '9600')]), 1)

    def test_hook_receives_the_session_users_own_profile_and_the_resolved_mode(self):
        seen = []

        def spy(self, emp, mode):
            seen.append((emp.id, emp.staff_code, mode, emp.env.user.id))
            return []
        other = self.env['hr.employee'].with_user(self.manager).create({
            'name': 'Người khác', 'staff_code': '9601', 'is_staff': True})
        other_user = self._make_user('extension_other', [self.env.ref('edu_hr.group_edu_hr_staff').id])
        other.write({'user_id': other_user.id})
        with self._patch(spy):
            self._page(self.manager, 'staff')
            self._page(other_user)
        self.assertEqual(seen[0][1:3], ('9600', 'staff'))
        self.assertEqual(seen[1][1:3], ('9601', 'staff'))
        self.assertEqual(seen[0][3], self.manager.id)
        self.assertEqual(seen[1][3], other_user.id)

    def test_the_rpc_still_takes_no_employee_parameter(self):
        """Máy khách không có đường nào chỉ định hồ sơ khác: chỉ nhận `view_mode`."""
        with self.assertRaises(TypeError):
            self.env[PERSONAL_VIEW].with_user(self.manager).get_personal_page(None, employee_id=self.employee.id)
        with self.assertRaises(AccessError):
            self.env[PERSONAL_VIEW].with_user(self.plain).get_personal_page()   # không có hồ sơ liên kết

    def test_page_rejects_extension_tabs_from_a_user_without_profile(self):
        called = []
        with self._patch(lambda self, emp, mode: called.append(1) or [{'key': 'x', 'label': 'x'}]):
            with self.assertRaises(AccessError):
                self._page(self.plain)
        self.assertFalse(called)

    def test_logging_of_a_failing_extension_names_no_personal_data(self):
        def boom(self, emp, mode):
            raise ValueError('lỗi')
        with self._patch(boom), self.assertLogs('odoo.addons.edu_hr.models.personal_view', 'ERROR') as logs:
            self._page()
        text = '\n'.join(logs.output)
        self.assertNotIn('9600', text)
        self.assertNotIn('tab@t.vn', text)
