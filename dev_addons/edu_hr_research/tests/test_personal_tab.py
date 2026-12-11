from odoo.tests import tagged

from .record_common import RecordCase


@tagged('post_install', '-at_install', 'edu_hr_research')
class TestPersonalTab(RecordCase):
    """Điểm mở rộng của edu_hr: tab Nghiên cứu khoa học hiện trên Trang cá nhân cho mọi nhân sự có tài khoản."""

    def page(self, user, mode=False):
        return self.env['edu.hr.personal.view'].with_user(user).get_personal_page(mode)

    def test_tab_is_offered_in_both_modes_and_keeps_core_data(self):
        dual = self.env['hr.employee'].create({
            'name': 'Hai vai', 'staff_code': 'F-DUAL', 'is_lecturer': True, 'is_staff': True,
            'department_id': self.subject_a.id})
        user = self._make_user('r_dual', self.staff_group_ids)
        dual.user_id = user
        for mode in ('lecturer', 'staff'):
            data = self.page(user, mode)
            tabs = [tab for tab in data['extra_tabs'] if tab['key'] == 'research']
            self.assertEqual(len(tabs), 1, mode)
            self.assertEqual((tabs[0]['label'], tabs[0]['icon'], tabs[0]['data']),
                             ('Nghiên cứu khoa học', 'fa fa-flask', {}))
            self.assertEqual(data['mode'], mode)
            self.assertTrue(data['groups'])                       # dữ liệu cũ của Trang cá nhân không đổi

    def test_tab_is_offered_to_a_lecturer(self):
        data = self.page(self.u_a)
        # Module khác (ví dụ edu_hr_kpi) có thể thêm tab của mình; ở đây chỉ kiểm tab NCKH có đúng một lần.
        self.assertEqual([tab['key'] for tab in data['extra_tabs']].count('research'), 1)
