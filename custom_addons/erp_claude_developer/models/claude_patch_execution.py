from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError


class ClaudeDeveloperPatchExecution(models.Model):
    _name = "claude.developer.patch.execution"
    _description = "Claude AI Patch Execution History"
    _order = "create_date desc, id desc"

    patch_id = fields.Many2one(
        "claude.developer.patch",
        string="Patch",
        required=True,
        readonly=True,
        ondelete="restrict",
        index=True,
    )

    operation = fields.Selection(
        [
            ("apply", "Apply"),
            ("rollback", "Rollback"),
        ],
        string="Operation",
        required=True,
        readonly=True,
    )

    state = fields.Selection(
        [
            ("prepared", "Prepared"),
            ("applying", "Applying"),
            ("rolling_back", "Rolling Back"),
            ("succeeded", "Succeeded"),
            ("failed", "Failed"),
            ("recovery_required", "Recovery Required"),
        ],
        string="Execution State",
        default="prepared",
        required=True,
        readonly=True,
        index=True,
    )

    source_sha256_before = fields.Char(
        string="Source SHA256 Before",
        readonly=True,
        copy=False,
    )

    source_sha256_after = fields.Char(
        string="Source SHA256 After",
        readonly=True,
        copy=False,
    )

    backup_sha256 = fields.Char(
        string="Backup SHA256",
        readonly=True,
        copy=False,
    )

    backup_reference = fields.Char(
        string="Backup Reference",
        readonly=True,
        copy=False,
    )

    executed_by = fields.Many2one(
        "res.users",
        string="Executed By",
        readonly=True,
        copy=False,
    )

    executed_at = fields.Datetime(
        string="Executed At",
        readonly=True,
        copy=False,
    )

    error_message = fields.Text(
        string="Error Message",
        readonly=True,
        copy=False,
    )

    @api.model_create_multi
    def create(self, vals_list):
        raise AccessError(
            _(
                "Direct patch execution creation is disabled."
            )
        )

    def write(self, vals):
        raise AccessError(
            _(
                "Patch execution history cannot be edited directly."
            )
        )

    def unlink(self):
        raise AccessError(
            _(
                "Patch execution history cannot be deleted."
            )
        )
