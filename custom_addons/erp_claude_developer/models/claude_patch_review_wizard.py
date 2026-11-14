from odoo import api, fields, models, _
from odoo.exceptions import UserError, AccessError


class ClaudePatchReviewWizard(models.TransientModel):
    _name = "claude.developer.patch.review.wizard"
    _description = "Claude AI Patch Review Wizard"

    patch_id = fields.Many2one(
        "claude.developer.patch",
        string="AI Patch",
        required=True,
        readonly=True,
    )

    decision = fields.Selection(
        [
            ("approved", "Approve"),
            ("rejected", "Reject"),
        ],
        string="Decision",
        required=True,
        readonly=True,
    )

    reason = fields.Text(
        string="Review Reason",
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            patch_id = vals.get("patch_id")
            decision = vals.get("decision")

            if not patch_id or decision not in (
                "approved",
                "rejected",
            ):
                raise UserError(
                    _("Invalid patch review wizard data.")
                )

            patch = self.env[
                "claude.developer.patch"
            ].browse(patch_id).exists()

            if not patch:
                raise UserError(
                    _("AI Patch does not exist.")
                )

            patch._check_human_patch_reviewer_access()

            if patch.state != "validated":
                raise UserError(
                    _("Only validated patches can be reviewed.")
                )

        return super().create(vals_list)

    def write(self, vals):
        protected = {"patch_id", "decision"}

        if protected.intersection(vals):
            raise UserError(
                _("Patch and decision cannot be changed.")
            )

        for wizard in self:
            if wizard.create_uid.id != self.env.uid:
                raise AccessError(
                    _("Only the wizard creator can modify this review.")
                )

            patch = wizard.patch_id.exists()

            if not patch:
                raise UserError(
                    _("AI Patch does not exist.")
                )

            patch._check_human_patch_reviewer_access()

            if patch.state != "validated":
                raise UserError(
                    _("The patch is no longer pending review.")
                )

        return super().write(vals)

    def action_confirm(self):
        self.ensure_one()

        if self.create_uid.id != self.env.uid:
            raise AccessError(
                _("Only the wizard creator can confirm this review.")
            )

        patch = self.patch_id.exists()

        if not patch:
            raise UserError(
                _("AI Patch does not exist.")
            )

        patch._check_human_patch_reviewer_access()

        if patch.state != "validated":
            raise UserError(
                _("The patch is no longer pending review.")
            )

        if self.decision == "approved":
            patch.action_approve(
                review_note=(self.reason or "").strip() or None
            )

        elif self.decision == "rejected":
            reason = (self.reason or "").strip()

            if not reason:
                raise UserError(
                    _("Please enter a reason for rejecting this patch.")
                )

            patch.action_reject(
                review_note=reason
            )

        else:
            raise UserError(
                _("Invalid patch review decision.")
            )

        return {
            "type": "ir.actions.act_window_close"
        }