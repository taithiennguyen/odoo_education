from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .record_common import RecordCase


@tagged('post_install', '-at_install', 'edu_hr_research')
class TestHours(RecordCase):
    """Công thức chia giờ (tài liệu 15 mục 4.2, tài liệu 18 mục 3)."""

    def assertHours(self, record, expected):
        """`expected`: {nhân sự: giờ} (so với giờ được tính, sai số 1e-6)."""
        actual = self.hours(record)
        self.assertEqual(set(actual), set(expected))
        for employee, value in expected.items():
            self.assertAlmostEqual(actual[employee], value, places=3, msg=employee.name)

    def test_main_shared_example_from_excel_rule(self):
        """H=800, C=1, N=3, p=0,3: vai chính 30%·800 + 70%·800/3; thành viên 70%·800/3 (tài liệu 18)."""
        record = self.make_record(parts=[(self.emp_a, 'main'), (self.emp_a2, 'member'), (self.emp_b, 'member')])
        member = 0.7 * 800 / 3
        self.assertHours(record, {self.emp_a: 0.3 * 800 + member, self.emp_a2: member, self.emp_b: member})
        self.assertAlmostEqual(sum(self.hours(record).values()), 800, places=3)

    def test_one_person_gets_everything(self):
        record = self.make_record(parts=[(self.emp_a, 'main')], people=1)
        self.assertHours(record, {self.emp_a: 800})

    def test_everyone_main_splits_evenly(self):
        record = self.make_record(parts=[(self.emp_a, 'main'), (self.emp_a2, 'main'), (self.emp_b, 'main')])
        self.assertHours(record, {self.emp_a: 800 / 3, self.emp_a2: 800 / 3, self.emp_b: 800 / 3})

    def test_ratio_zero_and_one(self):
        act0 = self._activity('p=0', 600, 'main_shared', ratio=0.0, main_label='CN')
        record = self.make_record(act0, parts=[(self.emp_a, 'main'), (self.emp_a2, 'member')])
        self.assertHours(record, {self.emp_a: 300, self.emp_a2: 300})
        act1 = self._activity('p=1', 600, 'main_shared', ratio=1.0, main_label='CN')
        record = self.make_record(act1, parts=[(self.emp_a, 'main'), (self.emp_a2, 'member')])
        self.assertHours(record, {self.emp_a: 600, self.emp_a2: 0})

    def test_two_main_roles_share_the_main_part(self):
        record = self.make_record(parts=[(self.emp_a, 'main'), (self.emp_a2, 'main'), (self.emp_b, 'member')])
        shared = 0.7 * 800 / 3
        self.assertHours(record, {
            self.emp_a: 0.3 * 800 / 2 + shared, self.emp_a2: 0.3 * 800 / 2 + shared, self.emp_b: shared})

    def test_external_people_take_their_share_out_of_the_total(self):
        """N tính cả người ngoài trường: 5 người, chỉ 2 người trong trường nhận giờ (phần còn lại không ai trong trường nhận)."""
        record = self.make_record(parts=[(self.emp_a, 'main'), (self.emp_a2, 'member')], people=5)
        member = 0.7 * 800 / 5
        self.assertHours(record, {self.emp_a: 0.3 * 800 + member, self.emp_a2: member})

    def test_equal_split_uses_total_people_and_quantity(self):
        record = self.make_record(self.act_equal, parts=[(self.emp_a, 'member'), (self.emp_a2, 'member')],
                                  people=4, quantity=2)
        self.assertHours(record, {self.emp_a: 300 * 2 / 4, self.emp_a2: 300 * 2 / 4})

    def test_each_full_with_fractional_quantity(self):
        record = self.make_record(self.act_full, parts=[(self.emp_a, 'member'), (self.emp_a2, 'member')],
                                  people=2, quantity=2.5)
        self.assertHours(record, {self.emp_a: 250, self.emp_a2: 250})

    def test_changing_quantity_or_roles_recomputes(self):
        record = self.make_record(self.act_equal, parts=[(self.emp_a, 'member'), (self.emp_a2, 'member')])
        self.assertHours(record, {self.emp_a: 150, self.emp_a2: 150})
        record.quantity = 2
        self.assertHours(record, {self.emp_a: 300, self.emp_a2: 300})
        record.write({'total_people': 3})
        self.assertHours(record, {self.emp_a: 200, self.emp_a2: 200})
        record.participant_ids = [Command.create({'employee_id': self.emp_b.id, 'role': 'member'})]
        self.assertHours(record, {self.emp_a: 200, self.emp_a2: 200, self.emp_b: 200})

    def test_main_role_change_recomputes_everyone(self):
        record = self.make_record(parts=[(self.emp_a, 'member'), (self.emp_a2, 'member')])
        member = 0.7 * 800 / 2
        self.assertHours(record, {self.emp_a: member, self.emp_a2: member})
        record.participant_ids.filtered(lambda p: p.employee_id == self.emp_a).role = 'main'
        self.assertHours(record, {self.emp_a: 0.3 * 800 + member, self.emp_a2: member})

    def test_missing_standard_hours_is_not_zero_but_needs_adjustment(self):
        record = self.make_record(self.act_unset, parts=[(self.emp_a, 'member')])
        self.assertTrue(record.participant_ids.needs_adjustment)
        self.assertIn('Thiếu cấu hình', record.hours_issue)
        self.assertTrue(record._problems(approval=True))
        self.assertFalse(record._problems(approval=False))

    def test_manual_activity_needs_adjusted_hours(self):
        record = self.make_record(self.act_manual, parts=[(self.emp_a, 'member')])
        part = record.participant_ids
        self.assertTrue(part.needs_adjustment)
        part.write({'adjusted_hours': 120, 'adjust_reason': 'BGH phê duyệt 120 giờ'})
        self.assertFalse(part.needs_adjustment)
        self.assertEqual(part.counted_hours, 120)
        self.assertFalse(record._problems(approval=True))

    def test_adjustment_overrides_computed_hours_and_zero_is_allowed_with_reason(self):
        record = self.make_record(self.act_equal, parts=[(self.emp_a, 'member'), (self.emp_a2, 'member')])
        first, second = record.participant_ids
        first.write({'adjusted_hours': 40, 'adjust_reason': 'Đóng góp ít hơn'})
        second.write({'adjusted_hours': 0, 'adjust_reason': 'Không tham gia thực tế'})
        self.assertEqual((first.counted_hours, second.counted_hours), (40, 0))
        self.assertEqual(first.computed_hours, 150)       # giờ tính theo bảng vẫn giữ để đối chiếu
        first.write({'adjusted_hours': False, 'adjust_reason': False})
        self.assertEqual(first.counted_hours, 150)

    def test_adjustment_needs_reason_and_cannot_be_negative(self):
        record = self.make_record(self.act_equal, parts=[(self.emp_a, 'member')])
        part = record.participant_ids
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            part.write({'adjusted_hours': 10})
        with self.assertRaises(Exception), self.env.cr.savepoint():
            part.write({'adjusted_hours': -5, 'adjust_reason': 'Âm'})

    def test_total_people_cannot_be_less_than_listed_people(self):
        with self.assertRaises(ValidationError):
            self.make_record(parts=[(self.emp_a, 'main'), (self.emp_a2, 'member'), (self.emp_b, 'member')], people=2)
        record = self.make_record(parts=[(self.emp_a, 'main'), (self.emp_a2, 'member')])
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            record.total_people = 1
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            record.participant_ids = [Command.create({'employee_id': self.emp_b.id, 'role': 'member'})]

    def test_same_person_only_once_in_a_record(self):
        record = self.make_record(parts=[(self.emp_a, 'main')], people=3)
        with self.assertRaises(Exception), self.env.cr.savepoint():
            record.participant_ids = [Command.create({'employee_id': self.emp_a.id, 'role': 'member'})]

    def test_quantity_must_be_positive(self):
        with self.assertRaises(Exception), self.env.cr.savepoint():
            self.make_record(quantity=0)
