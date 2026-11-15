# -*- coding: utf-8 -*-
"""Chặn res.users tự ghi các trường hồ sơ nhân sự edu_hr."""
from odoo import models

# Các trường edu_hr thêm vào hr.employee mà Odoo cho user tự ghi qua HR_WRITABLE_FIELDS
# (hr/models/res_users.py). Ta loại chúng ra để nhân sự không tự sửa qua Odoo Account.
_EDU_BLOCKED = frozenset([
    'work_email',           # đổi login phải đi qua quy trình riêng
    'private_street',
    'private_street2',
    'private_city',
    'private_state_id',
    'private_zip',
    'private_country_id',
    'private_phone',
    'private_email',
    'km_home_work',
    'employee_bank_account_ids',
    'barcode',
    'pin',
])


class ResUserEduHr(models.Model):
    _inherit = 'res.users'

    def _self_accessible_fields(self):
        """Ghi đè: loại bỏ trường edu_hr blocked khỏi SELF_WRITEABLE_FIELDS."""
        readable, writeable = super()._self_accessible_fields()
        writeable = frozenset(f for f in writeable if f not in _EDU_BLOCKED)
        return readable, writeable
