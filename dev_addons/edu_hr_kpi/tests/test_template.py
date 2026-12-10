"""Bộ tiêu chí KPI: trọng số, ban hành, khóa sau ban hành, thang xếp loại không chồng."""
from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import KpiCase


@tagged('post_install', '-at_install', 'edu_hr_kpi')
class TestTemplate(KpiCase):

    def publish(self, template):
        template.with_user(self.admin).action_publish()
        return template

    # ---------------------------------------------------------------- ban hành
    def test_publish_needs_total_weight_100(self):
        for weights in ((40, 30), (40, 30, 31), (60, 60)):
            template = self.make_template('Bộ sai %s' % (weights,), weights=weights)
            with self.assertRaises(UserError) as ctx:
                template.with_user(self.admin).action_publish()
            self.assertIn('phải bằng 100', str(ctx.exception))
            self.assertEqual(template.state, 'draft')
        ok = self.publish(self.make_template('Bộ đúng', weights=(33.33, 33.33, 33.34)))
        self.assertEqual(ok.state, 'published')
        self.assertEqual((ok.published_by, bool(ok.published_at)), (self.admin, True))

    def test_publish_needs_at_least_one_criterion(self):
        empty = self.Template.create({'name': 'Bộ rỗng', 'staff_group': 'staff'})
        with self.assertRaises(UserError):
            empty.with_user(self.admin).action_publish()

    def test_one_published_template_per_group_until_the_old_one_retires(self):
        first = self.publish(self.make_template('Giảng viên 2026', 'lecturer', (50, 50)))
        second = self.make_template('Giảng viên 2027', 'lecturer', (100,))
        with self.assertRaises(UserError) as ctx:
            second.with_user(self.admin).action_publish()
        self.assertIn('đang ban hành', str(ctx.exception))
        other_group = self.publish(self.make_template('Chuyên viên 2026', 'staff', (100,)))
        self.assertEqual(other_group.state, 'published')                 # nhóm khác không bị ảnh hưởng
        first.with_user(self.admin).action_retire()
        self.assertEqual(first.state, 'retired')
        self.assertEqual(self.publish(second).state, 'published')

    def test_only_hr_administrator_publishes_and_retires(self):
        template = self.make_template('Bộ quyền')
        for user in (self.manager, self.plain):                          # nhóm Phụ trách thường cũng không được
            with self.assertRaises(AccessError):
                template.with_user(user).action_publish()
        self.publish(template)
        with self.assertRaises(AccessError):
            template.with_user(self.manager).action_retire()
        with self.assertRaises(UserError):                               # Nháp thì chưa ngừng dùng được
            self.make_template('Bộ nháp').with_user(self.admin).action_retire()

    def test_state_cannot_be_written_directly(self):
        template = self.make_template('Bộ ghi trạng thái')
        with self.assertRaises(UserError):
            template.write({'state': 'published'})
        with self.assertRaises(UserError):
            self.Template.create({'name': 'Tạo sẵn đã ban hành', 'staff_group': 'staff', 'state': 'published'})
        self.assertEqual(template.state, 'draft')

    # ---------------------------------------------------------------- khóa sau ban hành
    def test_published_template_freezes_criteria_ratings_name_and_group(self):
        template = self.publish(self.make_template('Bộ khóa', weights=(100,)))
        with self.assertRaises(UserError):
            template.criterion_ids.write({'weight': 90})
        with self.assertRaises(UserError):
            template.criterion_ids.unlink()
        with self.assertRaises(UserError):
            template.write({'criterion_ids': [Command.create({'code': 'X', 'name': 'Thêm', 'weight': 5, 'target': 1})]})
        with self.assertRaises(UserError):
            template.write({'band_ids': [Command.create({'name': 'Tốt', 'score_from': 80, 'score_to': 100})]})
        with self.assertRaises(UserError):
            template.write({'name': 'Tên khác'})
        with self.assertRaises(UserError):
            template.write({'staff_group': 'staff'})
        with self.assertRaises(UserError):
            template.unlink()
        template.write({'note': 'Ghi chú vẫn sửa được'})
        template.with_user(self.admin).action_retire()
        with self.assertRaises(UserError):                               # ngừng dùng vẫn khóa
            template.criterion_ids.write({'weight': 90})

    def test_copy_gives_an_editable_draft_with_same_criteria(self):
        template = self.publish(self.make_template('Bộ gốc', weights=(60, 40)))
        copy = template.copy()
        self.assertEqual((copy.state, copy.staff_group), ('draft', 'lecturer'))
        self.assertEqual(copy.name, 'Bộ gốc (bản sao)')
        self.assertEqual(sorted(copy.criterion_ids.mapped('weight')), [40, 60])
        self.assertNotEqual(copy.criterion_ids, template.criterion_ids)
        copy.criterion_ids[0].write({'weight': 70})
        self.assertAlmostEqual(copy.total_weight, 110)

    def test_only_draft_templates_can_be_deleted(self):
        draft = self.make_template('Bộ xóa được')
        draft.unlink()
        self.assertFalse(draft.exists())

    # ---------------------------------------------------------------- tiêu chí
    def test_criterion_rules(self):
        template = self.make_template('Bộ tiêu chí', weights=(100,))
        Criterion = self.env['edu.hr.kpi.criterion']
        base = {'template_id': template.id, 'code': 'N1', 'name': 'Tiêu chí mới', 'weight': 10, 'target': 3}
        for bad in ({'weight': 0}, {'weight': -5}, {'weight': 101}, {'target': 0}, {'target': -1},
                    {'code': 'T1'},                                        # trùng mã trong bộ
                    {'source': 'research_hours', 'measure': 'count'}):      # nguồn giờ NCKH phải đo bằng giờ
            with self.assertRaises(Exception, msg=str(bad)):
                with self.env.cr.savepoint():
                    Criterion.create(dict(base, **bad))
        Criterion.create(dict(base, code='PF', measure='pass_fail', target=0))            # Đạt/Không đạt không cần chỉ tiêu
        Criterion.create(dict(base, code='NC', measure='hours', source='research_hours', target=600))
        self.assertEqual(len(template.criterion_ids), 3)
        # Cùng mã ở bộ khác thì được.
        other = self.make_template('Bộ khác', weights=(100,))
        self.assertTrue(other.criterion_ids.filtered(lambda c: c.code == 'T1'))

    def test_codes_and_names_are_normalised(self):
        template = self.make_template('Bộ chuẩn hóa', weights=(100,))
        criterion = self.env['edu.hr.kpi.criterion'].create({
            'template_id': template.id, 'code': '  A   1 ', 'name': '  Tên   có  khoảng ', 'weight': 1, 'target': 1})
        self.assertEqual((criterion.code, criterion.name), ('A 1', 'Tên có khoảng'))

    # ---------------------------------------------------------------- thang xếp loại
    def test_ratings_must_not_overlap_and_stay_within_0_100(self):
        template = self.make_template('Bộ thang')
        Rating = self.env['edu.hr.kpi.rating']
        Rating.create({'template_id': template.id, 'name': 'Xuất sắc', 'score_from': 90, 'score_to': 100})
        Rating.create({'template_id': template.id, 'name': 'Tốt', 'score_from': 80, 'score_to': 89.99})
        with self.assertRaises(ValidationError):
            Rating.create({'template_id': template.id, 'name': 'Khá', 'score_from': 85, 'score_to': 95})
        with self.assertRaises(ValidationError):
            Rating.create({'template_id': template.id, 'name': 'Chạm biên', 'score_from': 100, 'score_to': 100})
        for bad in ({'score_from': 60, 'score_to': 50}, {'score_from': -1, 'score_to': 10}, {'score_from': 0, 'score_to': 101}):
            with self.assertRaises(Exception):
                with self.env.cr.savepoint():
                    Rating.create(dict({'template_id': template.id, 'name': 'Sai %s' % bad['score_from']}, **bad))
        with self.assertRaises(Exception):                                # trùng tên trong bộ
            with self.env.cr.savepoint():
                Rating.create({'template_id': template.id, 'name': 'Tốt', 'score_from': 0, 'score_to': 10})
        other = self.make_template('Bộ thang khác')
        Rating.create({'template_id': other.id, 'name': 'Tốt', 'score_from': 80, 'score_to': 100})   # bộ khác thì được
        self.assertEqual(len(template.band_ids), 2)

    def test_template_without_ratings_can_be_published(self):
        self.assertFalse(self.make_template('Bộ không thang', weights=(100,)).band_ids)
        self.assertEqual(self.publish(self.Template.search([('name', '=', 'Bộ không thang')])).state, 'published')
