"""A5 – Xếp bậc: khối thứ 9 của quá trình, có số quyết định bắt buộc; chỉ ghi nhận quyết định, không đổi hồ sơ; chỉ bản thân và Phụ trách xem."""
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged

from .test_vtvl_profile import VtvlCase


class GradeDecisionCase(VtvlCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Decision = cls.env['edu.hr.grade.decision']
        cls.owner_user = cls._make_user('a5_owner', [cls.env.ref('edu_hr.group_edu_hr_lecturer').id])
        cls.owner = cls.person(user_id=cls.owner_user.id)
        cls.other_user = cls._make_user('a5_other', [cls.env.ref('edu_hr.group_edu_hr_lecturer').id])
        cls.other = cls.person(user_id=cls.other_user.id)

    def vals(self, **extra):
        return {'employee_id': self.owner.id, 'date_from': '2025-01-01', 'decision_no': 'QĐ-XB-01',
                'vtvl_id': self.cm76.id, 'grade_id': self.g[4].id, **extra}


@tagged('post_install', '-at_install', 'edu_hr')
class TestGradeDecisionRules(GradeDecisionCase):

    def test_a_valid_decision_is_recorded_with_its_number(self):
        decision = self.Decision.create(self.vals(date='2024-12-20'))
        self.assertEqual((decision.vtvl_id, decision.grade_id, decision.decision_no), (self.cm76, self.g[4], 'QĐ-XB-01'))
        self.assertEqual(decision.staff_code, self.owner.staff_code)

    def test_the_decision_number_is_required_on_create_and_on_edit(self):
        for blank in ('', '   ', False):
            with self.assertRaises(ValidationError), self.env.cr.savepoint():
                self.Decision.create(self.vals(decision_no=blank))
        decision = self.Decision.create(self.vals())
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            decision.write({'decision_no': ' '})

    def test_the_grade_must_belong_to_the_vtvl_and_a_management_vtvl_is_refused(self):
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.Decision.create(self.vals(grade_id=self.g[2].id))                       # CM76 chỉ có bậc 3, 4, 5
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.Decision.create(self.vals(vtvl_id=self.ql31.id))
        with self.assertRaises(Exception), self.env.cr.savepoint():
            self.Decision.create(self.vals(grade_id=False))                              # bậc bắt buộc

    def test_the_effective_date_is_required_and_a_duplicate_is_refused(self):
        with self.assertRaises(Exception), self.env.cr.savepoint():
            self.Decision.create(self.vals(date_from=False))
        self.Decision.create(self.vals())
        with self.assertRaises(Exception), self.env.cr.savepoint():
            self.Decision.create(self.vals(decision_no='QĐ-KHÁC'))                       # cùng nhân sự, VTVL, bậc, ngày
        self.Decision.create(self.vals(date_from='2026-01-01', decision_no='QĐ-XB-02'))   # ngày khác: hợp lệ

    def test_the_record_is_only_a_decision_and_never_changes_the_profile(self):
        self.owner.write({'vtvl_id': self.cm76.id, 'grade_id': self.g[3].id})
        self.Decision.create(self.vals())                                                 # quyết định lên bậc 4
        self.assertEqual(self.owner.grade_id, self.g[3])                                  # hồ sơ không tự đổi
        self.owner.write({'grade_id': self.g[5].id})
        self.assertEqual(self.Decision.search_count([('employee_id', '=', self.owner.id)]), 1)   # và ngược lại


@tagged('post_install', '-at_install', 'edu_hr')
class TestGradeDecisionVisibility(GradeDecisionCase):

    def test_the_owner_sees_only_his_own_decisions_on_the_personal_page(self):
        self.Decision.create(self.vals())
        self.Decision.create(self.vals(employee_id=self.other.id, decision_no='QĐ-NGƯỜI-KHÁC'))
        page = self.env['edu.hr.personal.view'].with_user(self.owner_user).get_personal_page()
        block = next(item for item in page['processes'] if item['title'] == 'Xếp bậc')
        self.assertEqual(len(block['rows']), 1)
        self.assertEqual(block['rows'][0], {'period': '2025-01-01', 'content': 'CM76 – Bậc 4 – QĐ số QĐ-XB-01'})
        self.assertNotIn('QĐ-NGƯỜI-KHÁC', str(page))
        self.assertEqual(page['processes'][-1]['title'], 'Xếp bậc')                        # khối thứ 9: cuối cùng
        others = self.env['edu.hr.personal.view'].with_user(self.other_user).get_personal_page()
        self.assertEqual(next(item for item in others['processes'] if item['title'] == 'Xếp bậc')['rows'][0]['content'],
                         'CM76 – Bậc 4 – QĐ số QĐ-NGƯỜI-KHÁC')

    def test_a_profile_without_decisions_has_an_empty_block(self):
        page = self.env['edu.hr.personal.view'].with_user(self.owner_user).get_personal_page()
        self.assertEqual(next(item for item in page['processes'] if item['title'] == 'Xếp bậc')['rows'], [])

    def test_ordinary_accounts_cannot_read_or_write_the_decisions_through_the_orm(self):
        decision = self.Decision.create(self.vals())
        for user in (self.owner_user, self.other_user, self.plain):
            for call in (lambda: self.Decision.with_user(user).search([]),
                         lambda: decision.with_user(user).read(['decision_no']),
                         lambda: self.Decision.with_user(user).create(self.vals(decision_no='QĐ-TỰ-NHẬP')),
                         lambda: decision.with_user(user).write({'note': 'tự sửa'})):
                with self.assertRaises(AccessError), self.env.cr.savepoint():
                    call()

    def test_the_hr_manager_group_has_full_access_by_acl(self):
        decision = self.Decision.with_user(self.manager).create(self.vals())
        decision.write({'note': 'Phụ trách sửa'})
        self.assertEqual(decision.note, 'Phụ trách sửa')
        decision.unlink()
        self.assertFalse(decision.exists())
