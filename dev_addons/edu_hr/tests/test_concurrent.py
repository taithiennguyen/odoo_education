from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import EduHrCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestConcurrentAndTimeline(EduHrCase):
    """Kiêm nhiệm + tổng hợp quá trình công tác (không nhân đôi dữ liệu)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.main = env['hr.department'].create({'name': 'ĐV Chính', 'unit_code': 'CNC_MAIN'})
        cls.side = env['hr.department'].create({'name': 'ĐV Kiêm Nhiệm', 'unit_code': 'CNC_SIDE'})
        cls.emp = env['hr.employee'].create({
            'name': 'Người Kiêm Nhiệm', 'staff_code': '9800', 'work_email': 'kn@t.vn',
            'is_lecturer': True, 'is_staff': True, 'department_id': cls.main.id,
        })
        cls.pos = env['edu.hr.position'].create({'name': 'Phụ trách trung tâm'})

    def test_create_concurrent_post(self):
        post = self.env['edu.hr.concurrent.post'].create({
            'employee_id': self.emp.id, 'department_id': self.side.id, 'decision_no': 'QĐ-KN',
            'position_id': self.pos.id, 'date_from': '2024-01-01'})
        self.assertEqual(post.state, 'running')
        self.assertEqual(post.staff_code, '9800')

    def test_concurrent_cannot_duplicate_main_department(self):
        with self.assertRaises(ValidationError):
            self.env['edu.hr.concurrent.post'].create({
                'employee_id': self.emp.id, 'department_id': self.main.id, 'decision_no': 'QĐ-KN',
                'position_id': self.pos.id, 'date_from': '2024-01-01'})

    def test_concurrent_overlap_rejected(self):
        self.env['edu.hr.concurrent.post'].create({
            'employee_id': self.emp.id, 'department_id': self.side.id, 'decision_no': 'QĐ-KN',
            'position_id': self.pos.id, 'date_from': '2024-01-01', 'date_to': '2024-12-31'})
        with self.assertRaises(ValidationError):
            self.env['edu.hr.concurrent.post'].create({
                'employee_id': self.emp.id, 'department_id': self.side.id, 'decision_no': 'QĐ-KN',
                'position_id': self.pos.id, 'date_from': '2024-06-01', 'date_to': '2025-06-30'})

    def test_timeline_merges_sources_without_duplicates(self):
        """Công tác tại trường dựng từ hr.version; nhập tay chỉ là giai đoạn trước đó."""
        self.env['edu.hr.work.history'].create({
            'employee_id': self.emp.id, 'date_from': '2010-01-01', 'date_to': '2015-12-31',
            'content': 'Công tác tại trường Y'})
        self.env['edu.hr.concurrent.post'].create({
            'employee_id': self.emp.id, 'department_id': self.side.id, 'decision_no': 'QĐ-KN',
            'position_id': self.pos.id, 'date_from': '2024-01-01'})
        self.emp.write({'user_id': self.manager.id})
        rows = self.env['edu.hr.work.timeline'].with_user(self.manager).get_work_timeline()
        types = [r['type'] for r in rows]
        self.assertIn('prior', types)
        self.assertIn('main', types)
        self.assertIn('concurrent', types)
        # Chỉ một dòng công tác chính: lấy từ hr.version, không nhập lại
        self.assertEqual(types.count('main'), 1)

    def test_timeline_denied_without_employee(self):
        from odoo.exceptions import AccessError
        with self.assertRaises(AccessError):
            self.env['edu.hr.work.timeline'].with_user(self.plain).get_work_timeline()
