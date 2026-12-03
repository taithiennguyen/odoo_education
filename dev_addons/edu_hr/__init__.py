from . import models
from . import wizard
from . import controllers


def post_init_hook(env):
    """Cài mới: tài khoản có sẵn (admin, OdooBot...) cần có trạng thái. Nâng cấp dùng migrations/."""
    env['hr.employee']._edu_migrate_soft_delete()
    env['res.users']._edu_migrate_account_states()
