import hashlib

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError

from .claude_patch_validator import validate_patch_content
from .claude_patch_path_validator import validate_patch_file_path
from .claude_patch_policy import get_allowed_patch_module_root
from .claude_patch_protected_files import (
    validate_patch_target_not_protected,
)
from .claude_patch_source_reader import (
    read_patch_source,
)
from .claude_patch_preflight import (
    validate_patch_preflight,
)


class ClaudeDeveloperPatch(models.Model):
    _name = "claude.developer.patch"
    _description = "Claude AI Generated Patch"
    _order = "create_date desc, id desc"

    name = fields.Char(
        string="Patch Name",
        required=True,
        readonly=True,
    )

    change_request_id = fields.Many2one(
        "claude.developer.change.request",
        string="Change Request",
        required=True,
        readonly=True,
        ondelete="restrict",
        index=True,
    )

    target_module = fields.Char(
        string="Target Module",
        required=True,
        readonly=True,
    )

    patch_content = fields.Text(
        string="Patch Content",
        required=True,
        readonly=True,
        copy=False,
    )

    patch_hash = fields.Char(
        string="Patch SHA256",
        readonly=True,
        copy=False,
        index=True,
    )

    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("validated", "Validated"),
            ("approved", "Approved"),
            ("rejected", "Rejected"),
        ],
        default="draft",
        required=True,
        readonly=True,
        copy=False,
    )

    created_by = fields.Many2one(
        "res.users",
        string="Created By",
        default=lambda self: self.env.user,
        required=True,
        readonly=True,
    )
    reviewed_by = fields.Many2one(
        "res.users",
        string="Reviewed By",
        readonly=True,
        copy=False,
    )

    reviewed_at = fields.Datetime(
        string="Reviewed At",
        readonly=True,
        copy=False,
    )

    review_note = fields.Text(
        string="Review Note",
        readonly=True,
        copy=False,
    )

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.user.has_group("base.group_system"):
            raise AccessError(
                _("Only administrators can create AI patches.")
            )

        for vals in vals_list:
            raise UserError(
                _(
                    "Direct patch creation is disabled. "
                    "Use the controlled Patch Generator."
                )
            )

        return super().create(vals_list)
    

    def _check_human_patch_reviewer_access(self):
        """Require an independent human system administrator."""

        if not self.env.user.has_group("base.group_system"):
            raise AccessError(
                _("Only system administrators can review AI patches.")
            )

        if self.env.uid == 1 or self.env.user.login == "__system__":
            raise AccessError(
                _("The Odoo system account cannot review AI patches.")
            )

        for patch in self:
            if patch.created_by.id == self.env.uid:
                raise AccessError(
                    _("The patch creator cannot approve or reject their own patch.")
                )

            if patch.change_request_id.requested_by.id == self.env.uid:
                raise AccessError(
                    _("The change request creator cannot approve or reject this patch.")
                )

    def write(self, vals):
        raise UserError(
            _("AI patches are immutable after creation.")
        )

    def unlink(self):
        raise UserError(
            _("AI patches cannot be deleted directly.")
        )
    
    def action_open_approve_wizard(self):
        """Open the independent patch approval wizard."""
        self.ensure_one()

        self._check_human_patch_reviewer_access()

        if self.state != "validated":
            raise UserError(
                _("Only validated patches can be reviewed.")
            )

        return {
            "type": "ir.actions.act_window",
            "name": _("Approve AI Patch"),
            "res_model": "claude.developer.patch.review.wizard",
            "view_mode": "form",
            "views": [
                (
                    self.env.ref(
                        "erp_claude_developer."
                        "view_claude_patch_review_wizard_form"
                    ).id,
                    "form",
                )
            ],
            "target": "new",
            "context": {
                "default_patch_id": self.id,
                "default_decision": "approved",
            },
        }

    def action_open_reject_wizard(self):
        """Open the independent patch rejection wizard."""
        self.ensure_one()

        self._check_human_patch_reviewer_access()

        if self.state != "validated":
            raise UserError(
                _("Only validated patches can be reviewed.")
            )

        return {
            "type": "ir.actions.act_window",
            "name": _("Reject AI Patch"),
            "res_model": "claude.developer.patch.review.wizard",
            "view_mode": "form",
            "views": [
                (
                    self.env.ref(
                        "erp_claude_developer."
                        "view_claude_patch_review_wizard_form"
                    ).id,
                    "form",
                )
            ],
            "target": "new",
            "context": {
                "default_patch_id": self.id,
                "default_decision": "rejected",
            },
        }


    def action_approve(self, review_note=None):
        """Approve a validated patch by an independent reviewer."""
        self.ensure_one()

        self._check_human_patch_reviewer_access()

        if self.state != "validated":
            raise UserError(
                _("Only validated patches can be approved.")
            )

        # Recheck the stored patch fingerprint.
        actual_hash = hashlib.sha256(
            self.patch_content.encode("utf-8")
        ).hexdigest()

        if not self.patch_hash or actual_hash != self.patch_hash:
            raise UserError(
                _("Patch SHA256 verification failed.")
            )

        # Recheck current source before approval.
        module_root = get_allowed_patch_module_root(
            self.target_module
        )

        validate_patch_content(
            self.patch_content,
            self.target_module,
        )

        first_line = self.patch_content.split("\n", 1)[0]
        relative_path = first_line[len("--- a/"):]

        relative_path = validate_patch_target_not_protected(
            relative_path
        )

        validate_patch_file_path(
            module_root,
            relative_path,
        )

        source_data = read_patch_source(
            self.target_module,
            relative_path,
        )

        patched_content = validate_patch_preflight(
            self.patch_content,
            source_data["content"],
        )

        if patched_content == source_data["content"]:
            raise UserError(
                _("Patch does not change the source content.")
            )

        return super(
            ClaudeDeveloperPatch,
            self.sudo(),
        ).write({
            "state": "approved",
            "reviewed_by": self.env.uid,
            "reviewed_at": fields.Datetime.now(),
            "review_note": (
                (review_note or "").strip()
                or "Approved by independent reviewer."
            ),
        })

    def action_reject(self, review_note=None):
        """Reject a validated patch by an independent reviewer."""
        self.ensure_one()

        self._check_human_patch_reviewer_access()

        if self.state != "validated":
            raise UserError(
                _("Only validated patches can be rejected.")
            )
        if review_note is not None:
            if not isinstance(review_note, str) or not review_note.strip():
                raise UserError(
                    _("Please enter a valid reason for rejecting this patch.")
                )

        return super(
            ClaudeDeveloperPatch,
            self.sudo(),
        ).write({
            "state": "rejected",
            "reviewed_by": self.env.uid,
            "reviewed_at": fields.Datetime.now(),
            "review_note": (
                review_note.strip()
                if review_note is not None
                else "Rejected by independent reviewer."
            ),
        })

    def action_validate(self):
        """Validate a draft patch without modifying source files."""
        self.ensure_one()

        if not self.env.user.has_group("base.group_system"):
            raise AccessError(
                _("Only system administrators can validate AI patches.")
            )

        if self.state != "draft":
            raise UserError(
                _("Only draft patches can be validated.")
            )

        patch_content = self.patch_content
        target_module = self.target_module

        # 1. Verify immutable patch fingerprint.
        actual_hash = hashlib.sha256(
            patch_content.encode("utf-8")
        ).hexdigest()

        if not self.patch_hash or actual_hash != self.patch_hash:
            raise UserError(
                _("Patch SHA256 verification failed.")
            )

        # 2. Validate the target module.
        module_root = get_allowed_patch_module_root(
            target_module
        )

        # 3. Validate Unified Diff structure.
        validate_patch_content(
            patch_content,
            target_module,
        )

        # 4. Extract the validated relative path.
        first_line = patch_content.split("\n", 1)[0]
        relative_path = first_line[len("--- a/"):]

        # 5. Enforce protected-file policy.
        relative_path = validate_patch_target_not_protected(
            relative_path
        )

        # 6. Validate file path.
        validate_patch_file_path(
            module_root,
            relative_path,
        )

        # 7. Read current source without modifying it.
        source_data = read_patch_source(
            target_module,
            relative_path,
        )

        # 8. Verify patch against current source in memory.
        patched_content = validate_patch_preflight(
            patch_content,
            source_data["content"],
        )

        if patched_content == source_data["content"]:
            raise UserError(
                _("Patch does not change the source content.")
            )

        # 9. Transition Draft -> Validated through the model's
        # controlled internal write path.
        return super(
            ClaudeDeveloperPatch,
            self.sudo(),
        ).write({
            "state": "validated",
        })

    def _create_generated_patch(self, change_request, patch_content):
        """Create an immutable draft patch after structural validation."""

        if not self.env.user.has_group("base.group_system"):
            raise AccessError(
                _("Only administrators can generate AI patches.")
            )

        change_request.ensure_one()

        if change_request.env.uid != self.env.uid:
            raise AccessError(
                _("Invalid change request environment.")
            )

        if change_request.state != "draft":
            raise UserError(
                _("Patches can only be generated for draft requests.")
            )

        if change_request.requested_by.id != self.env.uid:
            raise AccessError(
                _("Only the request creator can generate its patch.")
            )

        if not isinstance(patch_content, str) or not patch_content.strip():
            raise UserError(
                _("Patch content cannot be empty.")
            )
        module_root = get_allowed_patch_module_root(
            change_request.target_module
        )

        # 2. Validate the exact Unified Diff content.
        validate_patch_content(
            patch_content,
            change_request.target_module,
        )

        # 3. Extract the relative file path from the validated diff.
                # 3. Extract the relative file path from the validated diff.
                # 3. Extract the relative file path from the validated diff.
        first_line = patch_content.split("\n", 1)[0]
        relative_path = first_line[len("--- a/"):]

        # 4. Reject protected and noncanonical patch targets.
        relative_path = validate_patch_target_not_protected(
            relative_path
        )

        # 5. Verify the target is an existing regular file
        #    inside the trusted module, without symlinks.
                # 5. Verify the target is an existing regular file
        #    inside the trusted module, without symlinks.
        validate_patch_file_path(
            module_root,
            relative_path,
        )

        # 6. Read the current source without modifying it.
        source_data = read_patch_source(
            change_request.target_module,
            relative_path,
        )

        # 7. Verify the patch against the actual source
        #    entirely in memory.
        patched_content = validate_patch_preflight(
            patch_content,
            source_data["content"],
        )

        # 8. Reject patches that do not change the source.
        if patched_content == source_data["content"]:
            raise UserError(
                _("Patch does not change the source content.")
            )

        # 9. Calculate the immutable patch fingerprint.
        patch_hash = hashlib.sha256(
            patch_content.encode("utf-8")
        ).hexdigest()

        return super(
            ClaudeDeveloperPatch,
            self.sudo(),
        ).create({
            "name": "Patch - %s" % change_request.name,
            "change_request_id": change_request.id,
            "target_module": change_request.target_module,
            "patch_content": patch_content,
            "patch_hash": patch_hash,
            "state": "draft",
            "created_by": self.env.uid,
        })
    