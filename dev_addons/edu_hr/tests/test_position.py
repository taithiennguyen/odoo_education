from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import EduHrCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestPosition(EduHrCase):
    """Danh mục Chức vụ (Đợt B): tên duy nhất, nhóm quyền chỉ là gợi ý, di chuyển dữ liệu cũ."""

    def _emp(self, code, **extra):
        vals = {'name': 'NV %s' % code, 'staff_code': code, 'work_email': '%s@t.vn' % code,
                'is_lecturer': True}
        vals.update(extra)
        return self.env['hr.employee'].with_user(self.manager).create(vals)

    def _server_emp(self, code, **extra):
        """B1/P3: chức vụ trên hồ sơ chỉ do mã máy chủ ghi (vai trò/điều chuyển); test dựng dữ liệu bằng sudo."""
        vals = {'name': 'NV %s' % code, 'staff_code': code, 'work_email': '%s@t.vn' % code, 'is_lecturer': True}
        vals.update(extra)
        return self.env['hr.employee'].sudo().create(vals)

    def test_default_hint_is_other_and_name_cleaned(self):
        pos = self.env['edu.hr.position'].create({'name': '  Thư ký   ban '})      # tên chưa có trong dữ liệu nền
        self.assertEqual(pos.name, 'Thư ký ban')
        self.assertEqual(pos.permission_hint, 'khac')

    def test_hint_values(self):
        values = [key for key, _label in self.env['edu.hr.position']._fields['permission_hint'].selection]
        self.assertEqual(values, ['ban_giam_hieu', 'truong_don_vi', 'pho_don_vi', 'thu_ky', 'khac'])

    def test_name_unique_case_insensitive(self):
        # 'Phó Trưởng khoa' đã có trong dữ liệu nền (edu_hr.position_pho_khoa): tên trùng khác hoa/thường/khoảng trắng bị chặn.
        with self.assertRaises(ValidationError):
            self.env['edu.hr.position'].create({'name': ' PHÓ  TRƯỞNG  KHOA'})

    def test_only_manager_manages_catalog(self):
        self.env['edu.hr.position'].with_user(self.manager).create({'name': 'Thư ký bộ môn'})
        with self.assertRaises(AccessError):
            self.env['edu.hr.position'].with_user(self.plain).search([])
        with self.assertRaises(AccessError):
            self.env['edu.hr.position'].with_user(self.plain).create({'name': 'X'})

    def test_hint_grants_nothing(self):
        """Nhóm quyền của chức vụ chỉ gợi ý: gán chức vụ không đổi nhóm quyền, không tạo phân quyền."""
        pos = self.env.ref('edu_hr.position_hieu_truong')      # dữ liệu nền, gợi ý ban_giam_hieu
        emp = self._emp('9101')
        emp.sudo().user_id = self.plain
        with self.assertRaises(UserError):                       # B1/P3: người phụ trách không ghi chức vụ trực tiếp
            emp.with_user(self.manager).write({'position_id': pos.id})
        groups_before = self.plain.group_ids
        grants_before = self.env['edu.hr.scope.grant'].search_count([])
        emp.sudo().write({'position_id': pos.id})
        self.assertEqual(emp.position_id, pos)
        self.assertEqual(self.plain.group_ids, groups_before)
        self.assertEqual(self.env['edu.hr.scope.grant'].search_count([]), grants_before)

    def test_position_id_syncs_legacy_title(self):
        pos = self.env.ref('edu_hr.position_truong_bo_mon')
        emp = self._server_emp('9102', position_id=pos.id)
        self.assertEqual(emp.position_title, 'Trưởng bộ môn')
        emp.write({'position_id': False})
        self.assertFalse(emp.position_title)

    def test_legacy_title_resolves_to_catalog_or_clears(self):
        pos = self.env.ref('edu_hr.position_truong_phong')
        emp = self._server_emp('9103', position_title=' trưởng  PHÒNG ')
        self.assertEqual(emp.position_id, pos)
        emp.write({'position_title': 'Chức vụ không có trong danh mục'})
        self.assertFalse(emp.position_id)
        self.assertEqual(emp.position_title, 'Chức vụ không có trong danh mục')

    def test_position_on_concurrent_and_appointment(self):
        pos = self.env['edu.hr.position'].create({'name': 'Phó chánh thanh tra'})
        emp = self._emp('9104')
        dept = self.env['hr.department'].create({'name': 'Phòng thử'})
        post = self.env['edu.hr.concurrent.post'].with_user(self.manager).create({
            'employee_id': emp.id, 'department_id': dept.id, 'position_id': pos.id,
            'decision_no': 'QD-KN', 'date_from': '2024-01-01'})
        self.assertEqual(post.position_title, 'Phó chánh thanh tra')
        appointment = self.env['edu.hr.appointment'].with_user(self.manager).create({
            'employee_id': emp.id, 'position_id': pos.id, 'decision_no': 'QD-1'})
        self.assertEqual(appointment.position_title, 'Phó chánh thanh tra')

    def test_org_chart_group_uses_permission_hint(self):
        """B4: sơ đồ nhận nhóm từ danh mục chức vụ (gợi ý quyền), không đọc chữ của tên chức vụ."""
        model = self.env['edu.hr.organization.chart']
        Position = self.env['edu.hr.position']
        lecturer, staff = self._emp('9201'), self._emp('9202', is_lecturer=False, is_staff=True)
        pos_head = Position.create({'name': 'Chủ trì đơn vị', 'permission_hint': 'truong_don_vi'})
        pos_deputy = Position.create({'name': 'Người hỗ trợ chủ trì', 'permission_hint': 'pho_don_vi'})
        pos_secretary = Position.create({'name': 'Người ghi biên bản', 'permission_hint': 'thu_ky'})
        self.assertEqual(model._member_group(lecturer, pos_head), 'head')
        self.assertEqual(model._member_group(lecturer, pos_deputy), 'deputy')       # gợi ý Phó nay phân biệt được với Trưởng
        self.assertEqual(model._member_group(lecturer, pos_secretary), 'secretary')
        # Tên "Phó trưởng khoa" mà không có gợi ý, không có mã VTVL: KHÔNG còn nhận ra theo chữ, dùng cờ.
        pos_other = Position.create({'name': 'Phó trưởng khoa (thử)'})
        self.assertEqual(model._member_group(lecturer, pos_other), 'lecturer')
        self.assertEqual(model._member_group(staff, pos_other), 'staff')
        self.assertEqual(model._member_group(lecturer), 'lecturer')
        self.assertEqual(model._member_group(staff), 'staff')

    def test_org_chart_vtvl_code_beats_the_hint(self):
        """Mã VTVL quản lý của chức vụ quyết định trước gợi ý quyền (gợi ý chỉ là dự phòng)."""
        model = self.env['edu.hr.organization.chart']
        person = self._emp('9203')
        deputy = self.env.ref('edu_hr.position_pho_khoa')
        self.assertEqual(deputy.vtvl_id.code, 'QL41')
        deputy.sudo().permission_hint = 'truong_don_vi'                              # gợi ý sai cố ý
        self.assertEqual(model._member_group(person, deputy), 'deputy')
        for xmlid, expected in (('position_truong_bo_mon', 'head'), ('position_pho_bo_mon', 'deputy'),
                                ('position_hieu_truong', 'head'), ('position_pho_hieu_truong', 'deputy')):
            position = self.env.ref('edu_hr.' + xmlid)
            position.sudo().permission_hint = 'khac'                                  # không còn gợi ý: chỉ còn mã VTVL
            self.assertEqual(model._member_group(person, position), expected, xmlid)

    # ------------------------------------------------------------------
    # Di chuyển dữ liệu cũ: position_title -> edu.hr.position (idempotent, không tự suy nhóm quyền)
    # ------------------------------------------------------------------
    def test_migration_builds_catalog_once_and_never_infers_hint(self):
        Emp = self.env['hr.employee']
        a = self._emp('9111')
        b = self._emp('9112')
        c = self._emp('9113')
        d = self._emp('9114')
        # Dữ liệu cũ: chỉ có chữ (ghi thẳng SQL để giả lập trước migration)
        self.env.cr.execute(
            "UPDATE hr_employee SET position_title = %s WHERE id = %s", ['Chánh thanh tra', a.id])
        self.env.cr.execute(
            "UPDATE hr_employee SET position_title = %s WHERE id = %s", ['chánh  THANH tra ', b.id])
        self.env.cr.execute(
            "UPDATE hr_employee SET position_title = %s WHERE id = %s", ['Thư ký hội đồng', c.id])
        Emp.invalidate_model(['position_title', 'position_id'])
        before_audit = self.env['edu.hr.audit.log'].search_count([])
        Position = self.env['edu.hr.position']
        before_positions = Position.search_count([])
        stats = Position._migrate_from_titles()
        after_positions = Position.search_count([])
        self.assertEqual(after_positions - before_positions, 2)
        self.assertEqual(a.position_id, b.position_id)
        self.assertNotEqual(a.position_id, c.position_id)
        self.assertFalse(d.position_id)
        # Không tự suy nhóm quyền
        self.assertEqual(set((a.position_id | c.position_id).mapped('permission_hint')), {'khac'})
        # Giữ nguyên chữ gốc, không ghi nhật ký sửa hồ sơ hàng loạt
        self.assertEqual(b.position_title, 'chánh  THANH tra ')
        self.assertEqual(self.env['edu.hr.audit.log'].search_count([]), before_audit)
        self.assertEqual(stats['employees'], 3)
        # Chạy lần 2: không đổi gì
        stats2 = Position._migrate_from_titles()
        self.assertEqual(Position.search_count([]), after_positions)
        self.assertEqual(stats2['employees'], 0)
        self.assertEqual(stats2['created_positions'], 0)

    def test_migration_reports_bad_legacy_data_without_fixing(self):
        Dept = self.env['hr.department']
        khoa = Dept.create({'name': 'Khoa A', 'unit_type_id': self.env.ref('edu_hr.unit_type_khoa').id})
        bm = Dept.create({
            'name': 'BM A', 'parent_id': khoa.id,
            'unit_type_id': self.env.ref('edu_hr.unit_type_bo_mon').id})
        # Dữ liệu sai cũ: bộ môn nằm dưới phòng (ghi SQL vì ràng buộc mới chặn ORM)
        phong = Dept.create({'name': 'Phòng A', 'unit_type_id': self.env.ref('edu_hr.unit_type_phong').id})
        self.env.cr.execute("UPDATE hr_department SET parent_id = %s WHERE id = %s", [phong.id, bm.id])
        Dept.invalidate_model(['parent_id'])
        stats = self.env['edu.hr.position']._migrate_from_titles()
        self.assertIn(bm.id, [row['id'] for row in stats['bad_subject_parent']])
        self.assertEqual(bm.parent_id, phong)    # không tự sửa
