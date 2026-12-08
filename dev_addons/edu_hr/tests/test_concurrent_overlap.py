"""Đợt I1 – điểm 6.1: kiểm chồng lấn kiêm nhiệm cùng đơn vị bằng MỘT phép so khoảng ngày (báo cáo 14, mục 6.1).

Lỗi cũ: phép tìm thứ nhất lấy mọi kiêm nhiệm mở (`date_to` trống) của cùng nhân sự + đơn vị mà không so ngày bắt đầu, nên
nhập thêm một giai đoạn cũ đã kết thúc (không giao nhau) bị báo "chồng lấn". Khoảng ngày tính hai đầu (ngày đầu và ngày cuối
đều thuộc khoảng); `date_to` trống là không có ngày kết thúc.
"""
from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import EduHrCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestConcurrentOverlap(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.Post = env['edu.hr.concurrent.post']
        cls.main = env['hr.department'].create({'name': 'Chồng lấn – chính', 'unit_code': 'OVL_MAIN'})
        cls.side = env['hr.department'].create({'name': 'Chồng lấn – kiêm nhiệm', 'unit_code': 'OVL_SIDE'})
        cls.other = env['hr.department'].create({'name': 'Chồng lấn – đơn vị khác', 'unit_code': 'OVL_OTHER'})
        cls.emp = env['hr.employee'].create({
            'name': 'Người chồng lấn', 'staff_code': 'OVL-1', 'work_email': 'ovl1@t.vn',
            'is_lecturer': True, 'department_id': cls.main.id})
        cls.emp2 = env['hr.employee'].create({
            'name': 'Người khác', 'staff_code': 'OVL-2', 'work_email': 'ovl2@t.vn',
            'is_lecturer': True, 'department_id': cls.main.id})
        cls.pos = env['edu.hr.position'].create({'name': 'Chức vụ chồng lấn'})

    def post(self, date_from, date_to=False, department=None, employee=None):
        return self.Post.create({
            'employee_id': (employee or self.emp).id, 'department_id': (department or self.side).id,
            'decision_no': 'QĐ-CL', 'position_id': self.pos.id, 'date_from': date_from, 'date_to': date_to})

    def assertOverlap(self, date_from, date_to=False, **kwargs):
        with self.assertRaises(ValidationError) as caught, self.env.cr.savepoint():
            self.post(date_from, date_to, **kwargs)
        self.assertIn('đã có kiêm nhiệm ở đơn vị', str(caught.exception))

    def assertAllowed(self, date_from, date_to=False, **kwargs):
        with self.env.cr.savepoint():
            record = self.post(date_from, date_to, **kwargs)
        self.assertTrue(record.exists())

    # ---- ca báo sai của lỗi cũ ----
    def test_an_old_ended_stint_is_allowed_next_to_a_later_open_post(self):
        self.post('2030-01-01')                               # kiêm nhiệm mở bắt đầu về sau
        self.post('2020-01-01', '2020-12-31')                 # giai đoạn cũ đã kết thúc, không giao nhau

    def test_an_old_ended_stint_is_allowed_next_to_the_current_open_post(self):
        self.post('2025-01-01')
        self.post('2020-01-01', '2020-12-31')
        self.post('2021-06-01', '2022-05-31')

    def test_the_order_of_entry_does_not_matter(self):
        self.post('2020-01-01', '2020-12-31')
        self.post('2030-01-01')

    # ---- ca biên ----
    def test_adjacent_ranges_are_allowed(self):
        self.post('2024-01-01', '2024-03-31')
        self.assertAllowed('2024-04-01', '2024-06-30')       # liền kề: hôm sau ngày kết thúc
        self.assertAllowed('2023-10-01', '2023-12-31')       # liền kề phía trước

    def test_sharing_exactly_one_day_is_rejected(self):
        self.post('2024-01-01', '2024-03-31')
        self.assertOverlap('2024-03-31', '2024-06-30')       # trùng ngày cuối
        self.assertOverlap('2023-10-01', '2024-01-01')       # trùng ngày đầu

    def test_a_one_day_range_inside_another_is_rejected(self):
        self.post('2024-01-01', '2024-12-31')
        self.assertOverlap('2024-05-05', '2024-05-05')

    def test_a_range_that_contains_another_is_rejected(self):
        self.post('2024-05-01', '2024-05-31')
        self.assertOverlap('2024-01-01', '2024-12-31')

    def test_partial_overlap_is_rejected_on_either_side(self):
        self.post('2024-03-01', '2024-06-30')
        self.assertOverlap('2024-01-01', '2024-03-15')
        self.assertOverlap('2024-06-15', '2024-09-30')

    # ---- một bên mở ----
    def test_an_open_post_conflicts_with_a_later_closed_range(self):
        self.post('2024-05-01')
        self.assertOverlap('2024-06-01', '2024-06-30')
        self.assertOverlap('2024-04-01', '2024-05-01')       # chạm đúng ngày bắt đầu của bản mở

    def test_an_open_post_does_not_conflict_with_a_range_that_ended_before_it_started(self):
        self.post('2024-05-01')
        self.assertAllowed('2024-01-01', '2024-04-30')

    def test_a_new_open_post_conflicts_with_an_existing_closed_range_after_its_start(self):
        self.post('2024-05-01', '2024-05-31')
        self.assertOverlap('2024-01-01')
        self.assertAllowed('2024-06-01')

    def test_two_open_posts_always_conflict(self):
        self.post('2030-01-01')
        self.assertOverlap('2020-01-01')
        self.assertOverlap('2040-01-01')

    # ---- phạm vi so sánh ----
    def test_other_units_and_other_people_are_not_compared(self):
        self.post('2024-01-01', '2024-12-31')
        self.assertAllowed('2024-03-01', '2024-06-30', department=self.other)
        self.assertAllowed('2024-03-01', '2024-06-30', employee=self.emp2)

    def test_the_main_unit_is_still_rejected(self):
        with self.assertRaises(ValidationError) as caught, self.env.cr.savepoint():
            self.post('2024-01-01', '2024-02-01', department=self.main)
        self.assertIn('trùng đơn vị công tác chính', str(caught.exception))

    # ---- sửa bản ghi đã có ----
    def test_editing_a_post_does_not_conflict_with_itself(self):
        record = self.post('2024-01-01', '2024-03-31')
        record.write({'date_to': '2024-04-30'})
        record.write({'date_from': '2023-12-01'})
        self.assertEqual(record.date_to.isoformat(), '2024-04-30')

    def test_editing_into_an_overlap_is_rejected(self):
        self.post('2024-01-01', '2024-03-31')
        later = self.post('2024-05-01', '2024-06-30')
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            later.write({'date_from': '2024-03-31'})
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            later.write({'date_from': '2024-02-01'})
        later.write({'date_from': '2024-04-01'})              # liền kề thì được
        self.assertEqual(later.date_from.isoformat(), '2024-04-01')

    def test_reopening_a_post_into_a_later_one_is_rejected(self):
        first = self.post('2024-01-01', '2024-03-31')
        self.post('2024-06-01')
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            first.write({'date_to': False})
        first.write({'date_to': '2024-05-31'})
