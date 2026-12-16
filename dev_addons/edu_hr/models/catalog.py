import logging
import unicodedata
from collections import Counter, defaultdict

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class EduHrCatalogMixin(models.AbstractModel):
    """Danh mục đơn giản dùng chung: tên duy nhất (không phân biệt hoa/thường)."""
    _name = 'edu.hr.catalog.mixin'
    _description = 'Danh mục dùng chung (mixin)'
    _order = 'sequence, name'

    name = fields.Char('Tên', required=True, index=True)
    sequence = fields.Integer('Thứ tự', default=10)
    active = fields.Boolean('Đang dùng', default=True)

    @staticmethod
    def _clean_name(value):
        # NFC: một chữ tiếng Việt chỉ có MỘT dạng mã hóa (Excel của macOS ghi dạng tổ hợp NFD).
        return ' '.join(unicodedata.normalize('NFC', value or '').split())

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name'):
                vals['name'] = self._clean_name(vals['name'])
        return super().create(vals_list)

    def write(self, vals):
        if vals.get('name'):
            vals = dict(vals, name=self._clean_name(vals['name']))
        return super().write(vals)

    @api.constrains('name')
    def _check_name_unique(self):
        for rec in self:
            others = self.with_context(active_test=False).search([('id', '!=', rec.id)])
            if any(self._clean_name(o.name).casefold() == self._clean_name(rec.name).casefold() for o in others):
                raise ValidationError(_('"%s" đã tồn tại trong danh mục.', rec.name))

    @api.model
    def _edu_find(self, name):
        """Tìm theo tên, không phân biệt hoa/thường, kể cả bản ghi đã lưu trữ."""
        key = self._clean_name(name).casefold()
        if not key:
            return self.browse()
        for rec in self.with_context(active_test=False).search([]):
            if self._clean_name(rec.name).casefold() == key:
                return rec
        return self.browse()


# Phụ lục B (doc 21): loại đơn vị -> (chức vụ Trưởng, chức vụ Phó), tức mã QL của Phụ lục I. Khóa là xml_id của loại
# đơn vị, giá trị là xml_id của chức vụ (đã gắn mã QL ở `edu_hr_vtvl.xml`). Trường (gốc) và Thư viện không có trong
# Phụ lục I nên KHÔNG có ánh xạ; không tự tạo mã cho vai ngoài 56 mã.
UNIT_TYPE_MANAGER_POSITIONS = {
    'unit_type_bgh': ('position_hieu_truong', 'position_pho_hieu_truong'),                       # QL10 / QL20
    'unit_type_khoa': ('position_truong_khoa', 'position_pho_khoa'),                             # QL31 / QL41
    'unit_type_vien': ('position_vien_truong', 'position_vien_pho'),                             # QL32 / QL42
    'unit_type_phong': ('position_truong_phong', 'position_pho_phong'),                          # QL33 / QL43
    'unit_type_ban': ('position_truong_ban', 'position_pho_truong_ban'),                         # QL34 / QL44
    'unit_type_tram_y_te': ('position_truong_tram_y_te', 'position_pho_truong_tram_y_te'),       # QL35 / QL45
    'unit_type_trung_tam': ('position_giam_doc_trung_tam', 'position_pho_giam_doc_trung_tam'),   # QL36 / QL46
    'unit_type_phan_hieu': ('position_giam_doc_phan_hieu', 'position_pho_giam_doc_phan_hieu'),   # QL37 / QL47
    'unit_type_tap_chi': ('position_tong_bien_tap', 'position_pho_tong_bien_tap'),               # QL39 / QL49
    'unit_type_bo_mon': ('position_truong_bo_mon', 'position_pho_bo_mon'),                       # QL50 / QL60
}
# Ngoại lệ mức đơn vị (theo mã đơn vị đã chuẩn hóa): Văn phòng Đảng ủy là loại Phòng nhưng dùng QL38 / QL48.
UNIT_CODE_MANAGER_POSITIONS = {
    'VP-DANGUY': ('position_chanh_van_phong_dang_uy', 'position_pho_chanh_van_phong_dang_uy'),   # QL38 / QL48
}


def check_manager_positions(records):
    """Chức danh Trưởng/Phó của đơn vị hoặc loại đơn vị phải là chức vụ đã gắn mã QL và hai chức danh phải khác nhau."""
    for rec in records:
        head, deputy = rec.head_position_id, rec.deputy_position_id
        for position in (head, deputy):
            if position and not position.sudo().vtvl_id:
                raise ValidationError(_('Chức vụ "%s" chưa gắn mã VTVL quản lý (QL) nên không dùng làm chức danh Trưởng/Phó.',
                                        position.name))
        if head and head == deputy:
            raise ValidationError(_('Chức danh Trưởng và chức danh Phó phải khác nhau.'))


class EduHrUnitType(models.Model):
    _name = 'edu.hr.unit.type'
    _inherit = ['edu.hr.catalog.mixin']
    _description = 'Loại đơn vị'

    is_faculty = fields.Boolean(
        'Cấp khoa/viện',
        help='Đơn vị thuộc loại này được coi là Khoa/Viện khi suy ra khoa của bộ môn hoặc nhân sự.')
    head_position_id = fields.Many2one(
        'edu.hr.position', 'Chức danh Trưởng đơn vị', ondelete='restrict',
        domain="[('vtvl_id', '!=', False)]",
        help='Chức vụ (mã QL) của người đứng đầu đơn vị thuộc loại này theo Phụ lục I. Chỉ là nhãn và mã hiển thị, '
             'không tự cấp quyền. Trống = loại này không có trong Phụ lục I (Trường, Thư viện).')
    deputy_position_id = fields.Many2one(
        'edu.hr.position', 'Chức danh Phó đơn vị', ondelete='restrict',
        domain="[('vtvl_id', '!=', False)]",
        help='Chức vụ (mã QL) của cấp phó đơn vị thuộc loại này theo Phụ lục I. Chỉ là nhãn và mã hiển thị.')

    @api.constrains('head_position_id', 'deputy_position_id')
    def _check_manager_positions(self):
        check_manager_positions(self)

    @api.model
    def _edu_apply_manager_position_defaults(self):
        """Điền chức danh Trưởng/Phó theo Phụ lục B cho loại đơn vị CÒN TRỐNG (không ghi đè chỉnh tay).

        Chạy khi cài mới (`data/edu_hr_unit_position.xml`) và khi nâng cấp từ bản trước (`migrations/19.0.2.15.0`),
        vì dữ liệu nền `noupdate` không cập nhật bản ghi đã có. Chạy lặp không đổi gì thêm.
        """
        for type_xmlid, (head_xmlid, deputy_xmlid) in UNIT_TYPE_MANAGER_POSITIONS.items():
            unit_type = self.env.ref('edu_hr.%s' % type_xmlid, raise_if_not_found=False)
            if not unit_type:
                continue
            unit_type = unit_type.sudo()
            vals = {}
            for field, xmlid in (('head_position_id', head_xmlid), ('deputy_position_id', deputy_xmlid)):
                position = self.env.ref('edu_hr.%s' % xmlid, raise_if_not_found=False)
                if position and not unit_type[field]:
                    vals[field] = position.id
            if vals:
                unit_type.write(vals)
        return True


class EduHrDisplayGroup(models.Model):
    _name = 'edu.hr.display.group'
    _inherit = ['edu.hr.catalog.mixin']
    _description = 'Nhóm hiển thị đơn vị'


class EduHrEthnicity(models.Model):
    _name = 'edu.hr.ethnicity'
    _inherit = ['edu.hr.catalog.mixin']
    _description = 'Dân tộc'


class EduHrReligion(models.Model):
    _name = 'edu.hr.religion'
    _inherit = ['edu.hr.catalog.mixin']
    _description = 'Tôn giáo'


class EduHrDegree(models.Model):
    _name = 'edu.hr.degree'
    _inherit = ['edu.hr.catalog.mixin']
    _description = 'Học vị'


class EduHrAcademicRank(models.Model):
    _name = 'edu.hr.academic.rank'
    _inherit = ['edu.hr.catalog.mixin']
    _description = 'Học hàm'


class EduHrLecturerType(models.Model):
    _name = 'edu.hr.lecturer.type'
    _inherit = ['edu.hr.catalog.mixin']
    _description = 'Loại giảng viên'


PERMISSION_HINTS = [
    ('ban_giam_hieu', 'Ban Giám hiệu'),
    ('truong_don_vi', 'Trưởng đơn vị'),
    ('pho_don_vi', 'Phó đơn vị'),
    ('thu_ky', 'Thư ký'),
    ('khac', 'Khác'),
]


class EduHrPosition(models.Model):
    """Chức vụ (CHUC_VU trong thiết kế). Nhóm quyền chỉ là GỢI Ý vai trò khi bổ nhiệm.

    Quyền thật nằm ở `edu.hr.scope.grant` (phân quyền theo phạm vi). Từ Đợt I4, khi quyết định điều chuyển
    "Lên chức vụ" được áp dụng, hệ thống tự cấp vai tương ứng (xem `edu.hr.scope.auto`); chức vụ không đổi
    nhóm quyền của tài khoản. Gợi ý "Khác" không cấp gì.
    """
    _name = 'edu.hr.position'
    _inherit = ['edu.hr.catalog.mixin']
    _description = 'Chức vụ'

    permission_hint = fields.Selection(
        PERMISSION_HINTS, 'Nhóm quyền gợi ý', required=True, default='khac',
        help='Gợi ý vai trò. Khi quyết định điều chuyển "Lên chức vụ" được áp dụng, hệ thống tự cấp vai tương ứng ở '
             'Quyền truy cập hồ sơ (Ban Giám hiệu, Trưởng/Phó đơn vị, Thư ký); "Khác" không cấp gì.')
    vtvl_id = fields.Many2one(
        'edu.hr.vtvl', 'VTVL quản lý (mã QL)', index=True, ondelete='restrict',
        domain="[('vtvl_group', '=', 'QL')]",
        help='Mã vị trí việc làm quản lý (QL) của chức danh này theo Phụ lục I. Mỗi mã QL chỉ gắn với một chức vụ; '
             'Thư ký khoa không thuộc Phụ lục I nên để trống.')

    @api.constrains('vtvl_id')
    def _check_vtvl(self):
        for rec in self.filtered('vtvl_id'):
            if rec.vtvl_id.vtvl_group != 'QL':
                raise ValidationError(_('Chức vụ "%s" chỉ gắn được với VTVL quản lý (mã QL).', rec.name))
            others = self.with_context(active_test=False).search_count([('vtvl_id', '=', rec.vtvl_id.id), ('id', '!=', rec.id)])
            if others:
                raise ValidationError(_('Mã %s đã gắn với một chức vụ khác.', rec.vtvl_id.code))

    def _edu_is_management(self):
        """Chức vụ quản lý: có mã QL hoặc nhóm quyền gợi ý khác "Khác" (kể cả Thư ký khoa). Chỉ ghi nhận qua vai quản lý
        (Ma trận, điều chuyển "Lên chức vụ", dòng Vai của Excel), không qua kiêm nhiệm."""
        self.ensure_one()
        return bool(self.sudo().vtvl_id) or self.permission_hint != 'khac'

    @api.model
    def _edu_sync_title(self, vals):
        """Đồng bộ `position_id` <-> `position_title` trong `vals` (sửa tại chỗ rồi trả về).

        Danh mục là nguồn chính: có `position_id` thì chữ lấy từ danh mục. Chỉ ghi chữ thì thử khớp danh
        mục (không phân biệt hoa/thường); không khớp thì bỏ liên kết, giữ chữ.
        """
        Position = self.sudo()
        if vals.get('position_id'):
            vals['position_title'] = Position.browse(vals['position_id']).name
        elif 'position_id' in vals:
            vals['position_title'] = False
        elif 'position_title' in vals:
            title = self._clean_name(vals['position_title'])
            vals['position_title'] = title or False
            vals['position_id'] = Position._edu_find(title).id if title else False
        return vals

    # ------------------------------------------------------------------
    # Di chuyển dữ liệu cũ (gọi từ migrations/19.0.2.9.0/post-migrate.py)
    # ------------------------------------------------------------------
    @api.model
    def _migrate_from_titles(self):
        """Tạo danh mục từ các chữ `position_title` đang có và gán `position_id`.

        - Gộp theo tên chuẩn hóa (bỏ khoảng trắng thừa, không phân biệt hoa/thường); tên hiển thị là
          cách viết gặp nhiều nhất.
        - Nhóm quyền gợi ý luôn là "khác": KHÔNG tự suy từ chữ.
        - Chỉ gán cho dòng chưa có `position_id`; giữ nguyên chữ gốc; ghi bằng SQL nên không sinh nhật ký
          sửa hồ sơ hàng loạt. Chạy lặp không đổi kết quả.
        - Không sửa dữ liệu sai: chỉ ghi log và trả về danh sách.
        """
        cr = self.env.cr
        sources = {
            'employees': 'hr_employee',
            'concurrent_posts': 'edu_hr_concurrent_post',
            'appointments': 'edu_hr_appointment',
        }
        rows = {}
        spelling = defaultdict(Counter)
        for key, table in sources.items():
            cr.execute(
                'SELECT id, position_title FROM "%s" '
                "WHERE position_id IS NULL AND position_title IS NOT NULL AND btrim(position_title) <> ''" % table)
            rows[key] = cr.fetchall()
            for _rid, title in rows[key]:
                clean = self._clean_name(title)
                spelling[clean.casefold()][clean] += 1
        existing = {
            rec.name.casefold(): rec
            for rec in self.with_context(active_test=False).search([])
        }
        created = 0
        for norm, counter in sorted(spelling.items()):
            if norm in existing:
                continue
            best = sorted(counter.items(), key=lambda item: (-item[1], item[0]))[0][0]
            existing[norm] = self.create({'name': best, 'permission_hint': 'khac'})
            created += 1
        stats = {'created_positions': created}
        for key, table in sources.items():
            updates = [
                (existing[self._clean_name(title).casefold()].id, rid) for rid, title in rows[key]
            ]
            for position_id, rid in updates:
                cr.execute('UPDATE "%s" SET position_id = %%s WHERE id = %%s' % table, [position_id, rid])
            stats[key] = len(updates)
        self.env['hr.employee'].invalidate_model(['position_id'])
        self.env['edu.hr.concurrent.post'].invalidate_model(['position_id'])
        self.env['edu.hr.appointment'].invalidate_model(['position_id'])
        stats.update(self._report_bad_legacy_data())
        _logger.info(
            'edu_hr Đợt B: tạo %(created_positions)s chức vụ; gán cho %(employees)s hồ sơ, '
            '%(concurrent_posts)s kiêm nhiệm, %(appointments)s bổ nhiệm.', stats)
        return stats

    @api.model
    def _report_bad_legacy_data(self):
        """Liệt kê (không sửa) dữ liệu cũ vi phạm ràng buộc mới của Đợt B."""
        Dept = self.env['hr.department'].with_context(active_test=False)
        subject_type = self.env.ref('edu_hr.unit_type_bo_mon', raise_if_not_found=False)
        bad_subjects = []
        if subject_type:
            for dep in Dept.search([('unit_type_id', '=', subject_type.id)]):
                if not dep.parent_id or not dep.parent_id.unit_type_id.is_faculty:
                    bad_subjects.append({
                        'id': dep.id, 'name': dep.name, 'unit_code': dep.unit_code or '',
                        'parent': dep.parent_id.display_name or ''})
        cr = self.env.cr
        cr.execute(
            """SELECT lower(btrim(v.identification_id)), array_agg(DISTINCT e.id ORDER BY e.id)
                 FROM hr_version v JOIN hr_employee e ON e.id = v.employee_id
                WHERE btrim(coalesce(v.identification_id, '')) <> ''
                GROUP BY 1 HAVING count(DISTINCT e.id) > 1""")
        # Không ghi số CCCD đầy đủ vào log: chỉ id hồ sơ.
        dup_cccd = [{'employee_ids': ids} for _key, ids in cr.fetchall()]
        cr.execute(
            """SELECT lower(btrim(work_email)), array_agg(id ORDER BY id) FROM hr_employee
                WHERE btrim(coalesce(work_email, '')) <> ''
                GROUP BY 1 HAVING count(*) > 1""")
        dup_email = [{'employee_ids': ids} for _key, ids in cr.fetchall()]
        for label, data in (('bộ môn sai cha', bad_subjects), ('CCCD trùng', dup_cccd), ('email trùng', dup_email)):
            if data:
                _logger.warning('edu_hr Đợt B: %d mục %s (không tự sửa): %s', len(data), label, data)
        return {
            'bad_subject_parent': bad_subjects,
            'duplicate_identification': dup_cccd,
            'duplicate_email': dup_email,
        }
