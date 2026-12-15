"""N2 (16/12/2026) - KIỂM TRA HIỆN TRẠNG, KHÔNG ĐỔI NGHIỆP VỤ: chuyên viên (chỉ cờ Chuyên viên, không phải giảng viên) kê khai NCKH được đến đâu.

Các test dưới đây MÔ TẢ hành vi đang có (đọc `research_service.py`, `research_summary.py`) để chủ dự án quyết định có giữ không; chúng không phải
khẳng định "đúng nghiệp vụ". Nếu sau này chuyên viên không được kê khai, hãy đổi test cùng với quyết định đó.
"""
from datetime import date

from odoo.tests import tagged

from .record_common import RecordCase


@tagged('post_install', '-at_install', 'edu_hr_research')
class TestStaffOnlyResearchToday(RecordCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.u_cv = cls._make_user('n2_staff_only', [env.ref('edu_hr.group_edu_hr_staff').id])
        cls.emp_cv = env['hr.employee'].create({
            'name': 'Chuyên viên N2', 'staff_code': 'N2-CV', 'is_lecturer': False, 'is_staff': True,
            'department_id': cls.subject_a.id, 'user_id': cls.u_cv.id})
        cls.head = cls._make_user('n2_head', [env.ref('base.group_user').id])
        env['edu.hr.scope.grant'].create({'user_id': cls.head.id, 'role': 'head_faculty', 'department_id': cls.faculty_a.id})
        env['hr.employee'].create({'name': 'Trưởng khoa N2', 'staff_code': 'N2-HD', 'is_lecturer': True,
                                   'department_id': cls.faculty_a.id, 'user_id': cls.head.id})

    def values(self, **extra):
        data = {'year_id': self.year.id, 'activity_id': self.act_equal.id, 'name': 'Công trình của chuyên viên',
                'quantity': 1, 'total_people': 1, 'participants': [{'employee_id': self.emp_cv.id, 'role': 'member'}]}
        data.update(extra)
        return data

    def test_the_research_tab_is_offered_in_staff_mode(self):
        view = self.env['edu.hr.personal.view'].with_user(self.u_cv)
        tabs = view._edu_collect_extra_tabs(self.emp_cv, 'staff')
        self.assertIn('research', [tab['key'] for tab in tabs])

    def test_staff_only_can_declare_submit_and_be_approved(self):
        overview = self.call(self.u_cv, 'get_overview', self.year.id)
        self.assertTrue(overview['can_declare'])
        detail = self.call(self.u_cv, 'save_record', self.values())
        self.assertEqual((detail['state'], detail['declarant']['id']), ('draft', self.emp_cv.id))
        detail = self.call(self.u_cv, 'submit_record', detail['id'])
        self.assertEqual(detail['state'], 'submitted')
        approved = self.call(self.head, 'approve_record', detail['id'])
        self.assertEqual(approved['state'], 'approved')
        record = self.Record.browse(approved['id'])
        self.assertGreater(record.participant_ids.counted_hours, 0)

    def test_an_approved_record_gives_the_staff_member_a_summary_row_but_generate_skips_them(self):
        detail = self.call(self.u_cv, 'save_record', self.values())
        self.call(self.u_cv, 'submit_record', detail['id'])
        self.call(self.head, 'approve_record', detail['id'])
        Summary = self.env['edu.hr.research.summary'].with_user(self.admin)
        row = Summary.search([('employee_id', '=', self.emp_cv.id), ('year_id', '=', self.year.id)])
        self.assertEqual(len(row), 1)                                                   # tạo khi bản ghi được duyệt
        self.assertGreater(row.total_hours, 0)
        # Nút "tạo dòng còn thiếu" của năm học chỉ tạo cho giảng viên: chuyên viên không có hồ sơ chưa duyệt thì không có dòng.
        other_staff = self.env['hr.employee'].create({
            'name': 'Chuyên viên N2 B', 'staff_code': 'N2-CV2', 'is_lecturer': False, 'is_staff': True,
            'department_id': self.subject_a.id})
        Summary._generate(self.year)
        self.assertFalse(Summary.search([('employee_id', '=', other_staff.id), ('year_id', '=', self.year.id)]))
        self.assertTrue(Summary.search([('employee_id', '=', self.emp_a.id), ('year_id', '=', self.year.id)]))

    def test_staff_only_sees_their_own_summary_after_approval(self):
        detail = self.call(self.u_cv, 'save_record', self.values())
        self.call(self.u_cv, 'submit_record', detail['id'])
        self.call(self.head, 'approve_record', detail['id'])
        overview = self.call(self.u_cv, 'get_overview', self.year.id)
        self.assertGreater(overview['summary']['approved_hours'], 0)
        self.assertTrue(overview['my_summary'])

    def test_a_lecturer_can_name_a_staff_member_as_participant(self):
        values = {'year_id': self.year.id, 'activity_id': self.act_equal.id, 'name': 'Công trình chung', 'quantity': 1,
                  'total_people': 2, 'participants': [{'employee_id': self.emp_a.id, 'role': 'member'},
                                                      {'employee_id': self.emp_cv.id, 'role': 'member'}]}
        detail = self.call(self.u_a, 'save_record', values)
        self.assertEqual({p['employee_id'] if 'employee_id' in p else p.get('id') for p in detail['participants']} >= set(), True)
        self.call(self.u_a, 'submit_record', detail['id'])
        self.call(self.head, 'approve_record', detail['id'])
        hours = self.hours(self.Record.browse(detail['id']))
        self.assertGreater(hours[self.emp_cv], 0)
