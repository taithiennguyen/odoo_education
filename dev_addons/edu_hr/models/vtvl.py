import re
import unicodedata

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

CODE_RE = re.compile(r'^(QL|CM|HT)\d{2,3}$')
URL_RE = re.compile(r'^https?://\S+$')

VTVL_GROUPS = [
    ('QL', 'Quản lý'),
    ('CM', 'Chuyên môn, nghiệp vụ'),
    ('HT', 'Hỗ trợ'),
]
# own: có bậc riêng; none: vị trí quản lý, không quy định bậc riêng (áp dụng bậc của VTVL gắn kèm);
# inherit: giữ bậc của vị trí chuyên môn, nghiệp vụ hoặc hỗ trợ đang giữ (Kế toán trưởng, HT55).
GRADE_MODES = [
    ('own', 'Có bậc riêng'),
    ('none', 'Không có bậc riêng'),
    ('inherit', 'Giữ bậc của vị trí đang giữ'),
]


class EduHrGrade(models.Model):
    """Bậc nghề nghiệp của viên chức (Bậc 1..5 trong Phụ lục I). Không phải bậc lương, học hàm, học vị hay chức vụ."""
    _name = 'edu.hr.grade'
    _inherit = ['edu.hr.catalog.mixin']
    _description = 'Bậc nghề nghiệp'
    _order = 'level'

    level = fields.Integer('Bậc', required=True, index=True, help='Số thứ tự của bậc nghề nghiệp (1, 2, 3...).')

    @api.constrains('level')
    def _check_level(self):
        for rec in self:
            if rec.level < 1:
                raise ValidationError(_('Bậc nghề nghiệp phải là số nguyên từ 1 trở lên.'))
            if self.with_context(active_test=False).search_count([('level', '=', rec.level), ('id', '!=', rec.id)]):
                raise ValidationError(_('Đã có bậc nghề nghiệp số %s.', rec.level))


class EduHrVtvl(models.Model):
    """Vị trí việc làm (VTVL) theo Phụ lục I (dự thảo): 22 quản lý (QL), 8 chuyên môn, nghiệp vụ (CM), 26 hỗ trợ (HT).

    Cột "Tên VTVL" của Phụ lục I là `name`; "Chức danh tại Trường" là `title`. Với QL31..QL39 và QL41..QL49 `name` là một
    câu chung còn `title` mới là tên riêng, nên cần cả hai. 22 mã QL nối với 22 chức vụ (`edu.hr.position.vtvl_id`);
    VTVL quản lý không có bậc riêng, người giữ chức vụ quản lý dùng bậc của VTVL chuyên môn hoặc hỗ trợ của chính họ.
    """
    _name = 'edu.hr.vtvl'
    _description = 'Vị trí việc làm'
    _order = 'sequence, code'

    code = fields.Char('Mã VTVL', required=True, index=True, copy=False,
                       help='Mã quản lý nội bộ, ví dụ QL31, CM76, HT46 (QL: quản lý, CM: chuyên môn nghiệp vụ, HT: hỗ trợ).')
    vtvl_group = fields.Selection(VTVL_GROUPS, 'Nhóm VTVL', required=True, index=True)
    name = fields.Char('Tên VTVL', required=True, help='Cột "Tên VTVL" của Phụ lục I.')
    title = fields.Char('Chức danh tại Trường', required=True, help='Cột "Chức danh tại Trường" của Phụ lục I và file Link.')
    grade_mode = fields.Selection(GRADE_MODES, 'Cách áp dụng bậc', required=True, default='own')
    grade_ids = fields.Many2many('edu.hr.grade', 'edu_hr_vtvl_grade_rel', 'vtvl_id', 'grade_id',
                                 string='Bậc nghề nghiệp được dùng')
    description_url = fields.Char('Link bản mô tả khung', help='Bản mô tả công việc khung cấp Trường; mỗi đơn vị tự cụ thể hóa.')
    special_rule = fields.Text('Quy tắc đặc biệt')
    sequence = fields.Integer('Thứ tự', default=10)
    active = fields.Boolean('Đang dùng', default=True)
    position_ids = fields.One2many('edu.hr.position', 'vtvl_id', string='Chức vụ gắn với mã QL', readonly=True)

    @staticmethod
    def _clean_code(value):
        return unicodedata.normalize('NFC', value or '').strip().upper() or False

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('code'):
                vals['code'] = self._clean_code(vals['code'])
        return super().create(vals_list)

    def write(self, vals):
        if vals.get('code'):
            vals = dict(vals, code=self._clean_code(vals['code']))
        return super().write(vals)

    @api.depends('code', 'title', 'name')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s – %s' % (rec.code or '', rec.title or rec.name or '')

    @api.constrains('code', 'vtvl_group')
    def _check_code(self):
        for rec in self:
            if not CODE_RE.match(rec.code or ''):
                raise ValidationError(_('Mã VTVL "%s" không hợp lệ (dạng QL31, CM76 hoặc HT46).', rec.code or ''))
            if rec.code[:2] != rec.vtvl_group:
                raise ValidationError(_('Mã VTVL %(code)s không thuộc nhóm %(group)s.', code=rec.code, group=rec.vtvl_group))
            if self.with_context(active_test=False).search_count([('code', '=', rec.code), ('id', '!=', rec.id)]):
                raise ValidationError(_('Mã VTVL %s đã tồn tại.', rec.code))

    @api.constrains('vtvl_group', 'grade_mode', 'grade_ids')
    def _check_grades(self):
        for rec in self:
            if rec.vtvl_group == 'QL':
                if rec.grade_mode != 'none' or rec.grade_ids:
                    raise ValidationError(_('VTVL quản lý (%s) không có bậc riêng.', rec.code))
            elif rec.grade_mode == 'none':
                raise ValidationError(_('VTVL %s phải có bậc riêng hoặc giữ bậc đang giữ.', rec.code))
            elif rec.grade_mode == 'own' and not rec.grade_ids:
                raise ValidationError(_('VTVL %s phải chọn ít nhất một bậc nghề nghiệp.', rec.code))
            elif rec.grade_mode == 'inherit' and rec.grade_ids:
                raise ValidationError(_('VTVL %s giữ bậc đang giữ nên không chọn bậc riêng.', rec.code))

    @api.constrains('description_url')
    def _check_url(self):
        for rec in self.filtered('description_url'):
            if not URL_RE.match(rec.description_url):
                raise ValidationError(_('Link bản mô tả của %s phải bắt đầu bằng http:// hoặc https://.', rec.code))
