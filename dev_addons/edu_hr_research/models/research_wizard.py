"""Hộp thoại nhập lý do (trả lại, mở lại) cho giao diện quản trị của Admin."""
from odoo import _, fields, models
from odoo.exceptions import UserError


class EduHrResearchReasonWizard(models.TransientModel):
    _name = 'edu.hr.research.reason.wizard'
    _description = 'Lý do trả lại / mở lại bản ghi NCKH'

    record_id = fields.Many2one('edu.hr.research.record', 'Bản ghi', required=True, ondelete='cascade')
    kind = fields.Selection([('return', 'Trả lại'), ('reopen', 'Mở lại')], required=True)
    reason = fields.Text('Lý do', required=True)

    def action_confirm(self):
        self.ensure_one()
        record = self.record_id
        record._check_actor()
        if self.kind == 'return':
            record._do_return(self.reason)
        elif self.kind == 'reopen':
            record._do_reopen(self.reason)
        else:
            raise UserError(_('Thao tác không hợp lệ.'))
        return {'type': 'ir.actions.act_window_close'}
