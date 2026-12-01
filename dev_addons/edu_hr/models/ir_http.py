from odoo import models


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    def session_info(self):
        info = super().session_info()
        if info.get('uid') and info.get('is_internal_user'):
            xmlid = self.env.user._edu_hr_home_action()
            if xmlid:
                action = self.env.ref(xmlid, raise_if_not_found=False)
                if action:
                    info['home_action_id'] = action.id
        return info
