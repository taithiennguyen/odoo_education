from odoo import fields, models, _
from odoo.exceptions import UserError
from odoo import api, fields, models, _


class ClaudeReviewWizard(models.TransientModel):
    _name = "claude.developer.review.wizard"
    _description = "Claude AI Proposal Review Wizard"

    change_request_id = fields.Many2one(
        "claude.developer.change.request",
        string="Change Request",
        required=True,
        readonly=True,
    )

    decision = fields.Selection(
        [
            ("approved", "Approve"),
            ("rejected", "Reject"),
        ],
        required=True,
        readonly=True,
    )

    reason = fields.Text(
        string="Review Reason",
    )
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            request_id = vals.get("change_request_id")
            decision = vals.get("decision")

            if not request_id or decision not in ("approved", "rejected"):
                raise UserError(_("Invalid review wizard data."))

            request = self.env[
                "claude.developer.change.request"
            ].browse(request_id).exists()

            if not request:
                raise UserError(_("Change request does not exist."))

            request._check_human_reviewer_access()

            if request.state != "review":
                raise UserError(
                    _("Only pending proposals can be reviewed.")
                )

        return super().create(vals_list)
    def write(self, vals):
        protected = {"change_request_id", "decision"}

        if protected.intersection(vals):
            raise UserError(
                _("Review target and decision cannot be changed.")
            )

        for wizard in self:
            wizard.change_request_id._check_human_reviewer_access()

            if wizard.change_request_id.state != "review":
                raise UserError(
                    _("The proposal is no longer pending review.")
                )

        return super().write(vals)

    def action_confirm(self):
        self.ensure_one()

        request = self.change_request_id.exists()

        if not request:
            raise UserError(_("Change request does not exist."))

        request._check_human_reviewer_access()

        if self.decision not in ("approved", "rejected"):
            raise UserError(_("Invalid review decision."))

        if request.state != "review":
            raise UserError(
                _("The proposal is no longer pending review.")
            )

        if self.decision == "rejected" and not (self.reason or "").strip():
            raise UserError(
                _("Please enter a reason for rejecting this proposal.")
            )

        request._finalize_review(
            self.decision,
            self.reason,
        )

        return {"type": "ir.actions.act_window_close"}