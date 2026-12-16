# -*- coding: utf-8 -*-
"""8 nhóm quá trình công tác của nhân sự (Đợt 3).

Mỗi quá trình là một model riêng với đúng các trường đã thống nhất trong WF02;
mixin chỉ chứa phần thực sự dùng chung (nhân sự, công ty, ghi chú, đính kèm).
Từ Đợt D (19.0.2.11.0) Lịch sử bản thân và Đào tạo dùng NGÀY kèm cờ `date_approx` (ngày ước lượng,
thay cho năm cũ); Bổ nhiệm/Khen thưởng/Kỷ luật bắt buộc số quyết định và có tệp đính kèm tùy chọn.
"""
from contextlib import contextmanager
from contextvars import ContextVar

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

HR_GROUP = 'hr.group_hr_user'

# Cổng "thao tác hệ thống" (cron áp dụng quyết định, tự đánh dấu bị thay thế, đóng bổ nhiệm cũ...): bỏ qua
# việc bắt buộc số quyết định/chức vụ vốn chỉ dành cho người dùng tạo hoặc sửa. Dùng ContextVar gắn với
# cursor (giống soft_delete_approved) chứ KHÔNG dùng context ORM, vì context do máy khách gửi lên được.
_SYSTEM_OPERATION = ContextVar('edu_hr_system_operation', default=None)


@contextmanager
def system_operation(env):
    """Chỉ mã máy chủ (cron, hàm áp dụng quyết định) được dùng; không có đường nào từ máy khách."""
    token = _SYSTEM_OPERATION.set(env.cr)
    try:
        yield
    finally:
        _SYSTEM_OPERATION.reset(token)


def in_system_operation(env):
    return _SYSTEM_OPERATION.get() is env.cr


class EduHrProcessMixin(models.AbstractModel):
    """Phần dùng chung của 9 quá trình (8 quá trình đợt 3 và Xếp bậc, thêm ở A5)."""
    _name = 'edu.hr.process.mixin'
    _description = 'Quá trình công tác (phần chung)'

    employee_id = fields.Many2one(
        'hr.employee', 'Nhân sự', required=True, index=True, ondelete='cascade')
    staff_code = fields.Char('Mã nhân sự', related='employee_id.staff_code', store=True)
    company_id = fields.Many2one(
        'res.company', 'Công ty', default=lambda self: self.env.company, required=True)
    note = fields.Text('Ghi chú')

    @api.depends('employee_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s – %s' % (
                rec.employee_id.name or '', rec._description or '')

    def _edu_check_period(self, start_field, end_field):
        """Ngày kết thúc không được nhỏ hơn ngày bắt đầu (bỏ trống một đầu là hợp lệ)."""
        for rec in self:
            start, end = rec[start_field], rec[end_field]
            if start and end and end < start:
                raise ValidationError(
                    'Ngày kết thúc không được nhỏ hơn ngày bắt đầu (nhân sự %s).'
                    % (rec.staff_code or rec.employee_id.name or ''))


class EduHrDecisionMixin(models.AbstractModel):
    """Quyết định có số quyết định BẮT BUỘC khi tạo mới hoặc sửa.

    Dòng cũ thiếu số quyết định vẫn đọc/tìm được và không bị chặn bởi migration hay tính lại trường
    lưu của Odoo (các việc đó không đi qua `write`); chỉ khi người dùng sửa dòng đó mới buộc bổ sung.
    """
    _name = 'edu.hr.decision.mixin'
    _description = 'Quyết định có số quyết định bắt buộc'

    decision_no = fields.Char('Số quyết định')

    @api.model
    def _edu_clean_decision_no(self, vals):
        if isinstance(vals.get('decision_no'), str):
            vals['decision_no'] = vals['decision_no'].strip()
        return vals

    def _edu_require_decision_no(self):
        if in_system_operation(self.env):
            return
        for rec in self:
            if not (rec.decision_no or '').strip():
                raise ValidationError(
                    'Số quyết định là bắt buộc (%s – nhân sự %s).'
                    % (rec._description, rec.staff_code or rec.employee_id.name or ''))

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create([self._edu_clean_decision_no(dict(vals)) for vals in vals_list])
        records._edu_require_decision_no()
        return records

    def write(self, vals):
        result = super().write(self._edu_clean_decision_no(dict(vals)))
        self._edu_require_decision_no()
        return result


class EduHrSalaryHistory(models.Model):
    _name = 'edu.hr.salary.history'
    _inherit = ['edu.hr.process.mixin']
    _description = 'Diễn biến lương'
    _order = 'date_from desc, id desc'

    date_from = fields.Date('Từ ngày', required=True)
    salary_grade_code = fields.Char('Mã ngạch')
    coefficient = fields.Float('Hệ số lương', digits=(6, 2))


class EduHrPersonalHistory(models.Model):
    _name = 'edu.hr.personal.history'
    _inherit = ['edu.hr.process.mixin']
    _description = 'Lịch sử bản thân'
    _order = 'date_from desc nulls last, id desc'

    date_from = fields.Date('Từ ngày')
    date_to = fields.Date('Đến ngày')
    date_approx = fields.Boolean(
        'Ngày ước lượng', help='Chỉ biết năm (hoặc ngày chưa chắc chắn): ngày hiển thị là ước lượng.')
    content = fields.Text('Nội dung')
    # Cột năm CŨ (trước 19.0.2.11.0): giữ 1 phiên bản để đối chiếu. PHẢI còn khai báo: Odoo xóa cột của
    # trường không còn khai báo khi nâng cấp module. Không hiện trên màn hình; xóa ở một đợt sau.
    year_from = fields.Integer('Từ năm (cũ)', readonly=True, copy=False)
    year_to = fields.Integer('Đến năm (cũ)', readonly=True, copy=False)

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        self._edu_check_period('date_from', 'date_to')


class EduHrWorkHistory(models.Model):
    """Quá trình công tác TRƯỚC KHI vào trường (nhập tay).

    Phần công tác TẠI TRƯỜNG không nhập ở đây: lấy từ hr.version + kiêm nhiệm
    (xem `EduHrPersonalView.get_personal_page` và màn hình tổng hợp Đợt 3).
    """
    _name = 'edu.hr.work.history'
    _inherit = ['edu.hr.process.mixin']
    _description = 'Quá trình công tác (trước khi vào trường)'
    _order = 'date_from desc, id desc'

    date_from = fields.Date('Từ ngày')
    date_to = fields.Date('Đến ngày')
    content = fields.Text('Nội dung công tác')

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        self._edu_check_period('date_from', 'date_to')


class EduHrTraining(models.Model):
    _name = 'edu.hr.training'
    _inherit = ['edu.hr.process.mixin']
    _description = 'Đào tạo'
    _order = 'date_start desc nulls last, id desc'

    date_start = fields.Date('Ngày nhập học')
    date_end = fields.Date('Ngày tốt nghiệp')
    date_approx = fields.Boolean(
        'Ngày ước lượng', help='Chỉ biết năm (hoặc ngày chưa chắc chắn): ngày hiển thị là ước lượng.')
    training_level = fields.Char('Trình độ')
    # Cột năm CŨ (trước 19.0.2.11.0): xem ghi chú ở Lịch sử bản thân.
    year_start = fields.Integer('Năm nhập học (cũ)', readonly=True, copy=False)
    year_end = fields.Integer('Năm tốt nghiệp (cũ)', readonly=True, copy=False)

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        self._edu_check_period('date_start', 'date_end')


class EduHrRefresher(models.Model):
    _name = 'edu.hr.refresher'
    _inherit = ['edu.hr.process.mixin']
    _description = 'Bồi dưỡng'
    _order = 'date_from desc, id desc'

    date_from = fields.Date('Từ ngày')
    date_to = fields.Date('Đến ngày')
    content = fields.Char('Nội dung')
    place = fields.Char('Nơi bồi dưỡng')
    certificate = fields.Char('Chứng chỉ được cấp')

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        self._edu_check_period('date_from', 'date_to')


class EduHrAppointment(models.Model):
    _name = 'edu.hr.appointment'
    _inherit = ['edu.hr.process.mixin', 'edu.hr.decision.mixin', 'edu.hr.attachment.mixin']
    _description = 'Bổ nhiệm'
    _order = 'date_from desc nulls last, date desc nulls last, id desc'

    date = fields.Date('Ngày quyết định')
    date_from = fields.Date('Từ ngày')
    date_to = fields.Date('Đến ngày')
    department_id = fields.Many2one('hr.department', 'Đơn vị', index=True)
    position_id = fields.Many2one('edu.hr.position', 'Chức vụ', index=True)
    position_title = fields.Char('Chức vụ (chữ, cũ)', help='Trường chữ cũ; đồng bộ theo danh mục Chức vụ.')
    allowance_coefficient = fields.Float('Hệ số phụ cấp chức vụ', digits=(6, 2))
    date_enjoyed = fields.Date('Ngày hưởng')
    assignment_id = fields.Many2one(
        'edu.hr.role.assignment', 'Vai trò nhân sự', readonly=True, copy=False, index=True, ondelete='set null',
        help='Dòng Bổ nhiệm sinh từ Ma trận phân quyền (B1) CHỈ ĐỌC: sửa ở Vai trò nhân sự. Dòng Bổ nhiệm nhập tay '
             '(không có liên kết này) chỉ ghi nhận quyết định, KHÔNG BAO GIỜ đổi quyền của ai.')

    # NULL được coi là khác nhau trong SQL: ràng buộc chỉ chặn trùng khi đủ nhân sự, đơn vị, chức vụ, từ ngày.
    _appointment_unique = models.Constraint(
        'unique (employee_id, department_id, position_id, date_from)',
        'Nhân sự đã có bổ nhiệm cùng đơn vị, chức vụ và ngày bắt đầu này.',
    )

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        self._edu_check_period('date_from', 'date_to')

    @api.model_create_multi
    def create(self, vals_list):
        if not in_system_operation(self.env) and any(vals.get('assignment_id') for vals in vals_list):
            raise UserError('Liên kết với Vai trò nhân sự chỉ do hệ thống ghi.')
        for vals in vals_list:
            self.env['edu.hr.position']._edu_sync_title(vals)
        return super().create(vals_list)

    def write(self, vals):
        self._edu_forbid_assignment_rows(vals)
        return super().write(self.env['edu.hr.position']._edu_sync_title(dict(vals)))

    def unlink(self):
        self._edu_forbid_assignment_rows()
        return super().unlink()

    def _edu_forbid_assignment_rows(self, vals=None):
        """Dòng sinh từ vai trò chỉ đọc: chỉ mã máy chủ (đồng bộ vai trò, áp dụng điều chuyển) mới được ghi."""
        if in_system_operation(self.env):
            return
        if vals and 'assignment_id' in vals:
            raise UserError('Liên kết với Vai trò nhân sự chỉ do hệ thống ghi.')
        if self.sudo().filtered('assignment_id'):
            raise UserError('Dòng Bổ nhiệm này sinh từ Ma trận phân quyền nên chỉ đọc; hãy sửa ở Vai trò nhân sự.')


class EduHrReward(models.Model):
    _name = 'edu.hr.reward'
    _inherit = ['edu.hr.process.mixin', 'edu.hr.decision.mixin', 'edu.hr.attachment.mixin']
    _description = 'Khen thưởng'
    _order = 'date desc, id desc'

    date = fields.Date('Ngày quyết định')
    reward_type = fields.Char('Hình thức')
    reason = fields.Text('Lý do')


class EduHrDiscipline(models.Model):
    _name = 'edu.hr.discipline'
    _inherit = ['edu.hr.process.mixin', 'edu.hr.decision.mixin', 'edu.hr.attachment.mixin']
    _description = 'Kỷ luật'
    _order = 'date desc, id desc'

    date = fields.Date('Ngày quyết định')
    discipline_type = fields.Char('Hình thức')
    reason = fields.Text('Lý do')


class EduHrGradeDecision(models.Model):
    """Xếp bậc nghề nghiệp (khối thứ 9 của quá trình, A5): quyết định xếp một nhân sự vào một bậc của một VTVL chuyên môn/hỗ trợ.

    Chỉ GHI NHẬN quyết định (số quyết định bắt buộc, như Bổ nhiệm nhập tay); KHÔNG tự đổi VTVL/bậc trên hồ sơ và ngược lại,
    để tránh hai nguồn tự ghi đè nhau: bậc đang hiệu lực vẫn là `vtvl_id`/`grade_id` trên hồ sơ (có nhật ký thay đổi).
    Dữ liệu nhạy cảm như Diễn biến lương: chỉ bản thân và Phụ trách nhân sự; vai theo phạm vi không xem.
    """
    _name = 'edu.hr.grade.decision'
    _inherit = ['edu.hr.process.mixin', 'edu.hr.decision.mixin']
    _description = 'Xếp bậc'
    _order = 'date_from desc, id desc'

    date = fields.Date('Ngày quyết định')
    date_from = fields.Date('Hiệu lực từ ngày', required=True)
    vtvl_id = fields.Many2one('edu.hr.vtvl', 'VTVL', required=True, index=True, ondelete='restrict',
                              domain="[('vtvl_group', 'in', ('CM', 'HT'))]")
    grade_id = fields.Many2one('edu.hr.grade', 'Bậc', required=True, index=True, ondelete='restrict')

    _grade_decision_unique = models.Constraint(
        'unique (employee_id, vtvl_id, grade_id, date_from)',
        'Nhân sự đã có quyết định xếp bậc này (cùng VTVL, bậc và ngày hiệu lực).')

    @api.constrains('vtvl_id', 'grade_id')
    def _check_grade_of_vtvl(self):
        for rec in self:
            vtvl, grade = rec.vtvl_id, rec.grade_id
            if vtvl.vtvl_group == 'QL':
                raise ValidationError('VTVL quản lý (%s) không có bậc riêng: hãy chọn VTVL chuyên môn hoặc hỗ trợ.' % vtvl.code)
            if grade not in vtvl.grade_ids:
                raise ValidationError('Bậc %s không thuộc các bậc hợp lệ của VTVL %s (%s).' % (
                    grade.level, vtvl.code, ', '.join(str(g.level) for g in vtvl.grade_ids.sorted('level')) or 'không có'))

