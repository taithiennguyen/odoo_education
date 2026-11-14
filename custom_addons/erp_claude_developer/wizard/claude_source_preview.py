
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class ClaudeSourcePreview(models.TransientModel):
    _name = "claude.developer.source.preview"
    _description = "Claude Source Sharing Preview"

    change_request_id = fields.Many2one(
        "claude.developer.change.request",
        required=True,
        readonly=True,
        ondelete="cascade",
    )

    destination = fields.Char(readonly=True)
    module_name = fields.Char(readonly=True)
    selected_files = fields.Text(readonly=True)
    source_content_hash = fields.Char(readonly=True)
    source_total_bytes = fields.Integer(readonly=True)

    preview_opened_at = fields.Datetime(
        readonly=True,
        copy=False,
    )

    approval_used = fields.Boolean(
        default=False,
        readonly=True,
        copy=False,
    )

    source_content = fields.Text(
        compute="_compute_source_content",
        store=False,
        readonly=True,
    )

    @api.model_create_multi
    def create(self, vals_list):
        raise UserError(
            _("Preview sessions must be created by the server.")
        )

    
    @api.model
    def _create_server_preview(self, change_request):
        """Create a preview session from verified server data."""
        change_request.ensure_one()
        change_request._check_admin_access()

        if change_request.requested_by.id != self.env.uid:
            raise UserError(
                _("Only the request owner can open a preview.")
            )

        preview_data = change_request.action_preview_source_sharing()

        values = {
            "change_request_id": change_request.id,
            "destination": preview_data["destination"],
            "module_name": preview_data["module"],
            "selected_files": "\n".join(
                preview_data["selected_files"]
            ),
            "source_content_hash": preview_data["source_content_hash"],
            "source_total_bytes": preview_data["total_bytes"],
            "preview_opened_at": fields.Datetime.now(),
            "approval_used": False,
        }

        # Invoke the next ORM create implementation
        # after ClaudeSourcePreview in the model MRO.
        wizard = super(ClaudeSourcePreview, self).create([values])

        return wizard


    def write(self, vals):
        raise UserError(
            _("Preview sessions cannot be modified directly.")
        )

    def unlink(self):
        raise UserError(
            _("Preview sessions cannot be deleted directly.")
        )

    def _check_source_preview_access(self):
        self.ensure_one()

        if not self.env.user.has_group("base.group_system"):
            raise UserError(_("Administrator access required."))

        if not self.exists():
            raise UserError(_("Preview session not found."))

        if self.create_uid.id != self.env.uid:
            raise UserError(_("Preview session owner mismatch."))

        request = self.change_request_id

        if (
            not request.exists()
            or request.requested_by.id != self.env.uid
            or request.state != "draft"
        ):
            raise UserError(_("Invalid Change Request access."))

        if not self.preview_opened_at:
            raise UserError(_("Preview timestamp missing."))

        now = fields.Datetime.now()

        if (
            self.preview_opened_at > now
            or now - self.preview_opened_at > timedelta(minutes=10)
        ):
            raise UserError(_("Preview expired. Reopen it."))

        return request

    @api.depends("change_request_id")
    def _compute_source_content(self):
        for wizard in self:
            wizard.source_content = False

            if not wizard.change_request_id:
                continue

            request = wizard._check_source_preview_access()
            current = request.action_preview_source_sharing()

            if not wizard._matches_preview(current):
                raise UserError(
                    _("Source changed. Reopen the preview.")
                )

            wizard.source_content = current["source_context"]

    def _matches_preview(self, data):
        self.ensure_one()

        return (
            self.source_content_hash == data["source_content_hash"]
            and self.module_name == data["module"]
            and self.destination == data["destination"]
            and self.selected_files == "\n".join(
                data["selected_files"]
            )
            and self.source_total_bytes == data["total_bytes"]
        )

    def action_load_source_preview(self):
        self.ensure_one()

        request = self._check_source_preview_access()
        current = request.action_preview_source_sharing()

        if not self._matches_preview(current):
            raise UserError(
                _("Source changed. Reopen the preview.")
            )

        return True

    def action_confirm_source_sharing(self):
        self.ensure_one()

        request = self._check_source_preview_access()

        if self.approval_used:
            raise UserError(
                _("This preview has already been confirmed.")
            )

        # Serialize confirmation attempts for this session.
        self.env.cr.execute(
            "SELECT id FROM claude_developer_source_preview "
            "WHERE id = %s FOR UPDATE",
            (self.id,),
        )

        self.invalidate_recordset(["approval_used"])

        if self.approval_used:
            raise UserError(
                _("This preview has already been confirmed.")
            )

        current = request.action_preview_source_sharing()

        if not self._matches_preview(current):
            raise UserError(
                _("Source changed. Reopen the preview.")
            )

        request._confirm_source_sharing_from_preview(current)

        # Internal ORM write; public write() remains blocked.
        super(ClaudeSourcePreview, self).write({
            "approval_used": True,
        })

        return {"type": "ir.actions.act_window_close"}
