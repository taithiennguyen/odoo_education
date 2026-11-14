import hashlib
import json
import re

from odoo import _, fields, models
from odoo.exceptions import UserError
from .claude_token_budget import MAX_SOURCE_TOKENS


class ClaudeDeveloperSourceSharing(models.Model):
    _inherit = "claude.developer.change.request"

    def _get_code_reader_dashboard(self):
        """Get a code-reader dashboard owned by the current user."""
        self.ensure_one()
        self._check_admin_access()

        dashboard = self.env["claude.developer.dashboard"].search(
            [
                ("user_id", "=", self.env.uid),
                ("active", "=", True),
            ],
            order="id desc",
            limit=1,
        )

        if not dashboard:
            raise UserError(
                _(
                    "No active Claude Developer dashboard was found "
                    "for the current user."
                )
            )

        dashboard._check_code_reader_access()

        return dashboard

    def _get_target_module_analysis(self):
        """Read target module structure using the authorized code reader."""
        self.ensure_one()

        dashboard = self._get_code_reader_dashboard()

        module_name = (self.target_module or "").strip()

        if not module_name:
            raise UserError(
                _("Please specify the target Odoo module.")
            )

        analysis = dashboard.action_analyze_odoo_module(
            module_name
        )

        return analysis

    def _get_target_module_source_files(self):
        """Get eligible source file paths from the target module."""
        self.ensure_one()

        analysis = self._get_target_module_analysis()
        categories = analysis.get("categories", {})

        allowed_extensions = (".py", ".xml")
        excluded_names = ("__pycache__", ".git", ".venv")

        source_files = []

        for files in categories.values():
            for file_path in files:
                if not isinstance(file_path, str):
                    continue

                if not file_path.lower().endswith(allowed_extensions):
                    continue

                parts = file_path.replace("\\", "/").split("/")

                if any(part in excluded_names for part in parts):
                    continue

                if file_path not in source_files:
                    source_files.append(file_path)

        return sorted(source_files)

    
    def _read_target_source_files(self, file_paths):
        """Read up to 10 allowed source files, bounded to 256 KiB."""
        self.ensure_one()
        self._check_admin_access()

        max_files = 10
        max_total_bytes = 256 * 1024

        if not isinstance(file_paths, (list, tuple)):
            raise UserError(
                _("Source file paths must be provided as a list.")
            )

        if not file_paths or len(file_paths) > max_files:
            raise UserError(
                _("Please select between 1 and 10 source files.")
            )

        if (
            not all(isinstance(path, str) and path for path in file_paths)
            or len(file_paths) != len(set(file_paths))
        ):
            raise UserError(
                _("Invalid or duplicate source file paths.")
            )

        allowed_files = set(
            self._get_target_module_source_files()
        )

        dashboard = self._get_code_reader_dashboard()
        module_name = (self.target_module or "").strip()

        results = []
        total_bytes = 0

        for file_path in file_paths:
            if file_path not in allowed_files:
                raise UserError(
                    _("Source file is not in the allowed file list.")
                )

            result = dashboard.action_read_module_file(
                module_name,
                file_path,
            )

            file_size = result.get("size")

            if (
                not isinstance(file_size, int)
                or isinstance(file_size, bool)
                or file_size < 0
                or not isinstance(result.get("content"), str)
            ):
                raise UserError(
                    _("Invalid source file response.")
                )

            total_bytes += max(
                file_size,
                len(result["content"].encode("utf-8")),
            )

            if total_bytes > max_total_bytes:
                raise UserError(
                    _("Selected source files exceed the 256 KiB limit.")
                )

            results.append(result)

        return results


    
    def _suggest_target_source_files(self):
        """Suggest relevant files within the source budget."""
        self.ensure_one()
        self._check_admin_access()

        request_text = (self.request_text or "").lower()
        allowed_files = set(
            self._get_target_module_source_files()
        )

        keyword_rules = [
            (
                ("change request", "phê duyệt", "xem xét"),
                [
                    "models/claude_change_request.py",
                    "models/claude_source_sharing.py",
                ],
            ),
            (
                ("dashboard", "cuộc trò chuyện"),
                [
                    "models/claude_dashboard.py",
                    "views/claude_dashboard_views.xml",
                ],
            ),
            (
                ("api", "anthropic", "sonnet"),
                [
                    "models/claude_api.py",
                ],
            ),
        ]

        candidates = []

        for keywords, paths in keyword_rules:
            if any(word in request_text for word in keywords):
                for path in paths:
                    if path in allowed_files and path not in candidates:
                        candidates.append(path)

        if not candidates:
            return []

        # Read each candidate using the existing secured
        # Chunk Reader. Do not truncate file contents.
        dashboard = self._get_code_reader_dashboard()

        max_files = 10
        max_bytes = 256 * 1024
        max_estimated_tokens = MAX_SOURCE_TOKENS

        selected = []
        total_bytes = 0
        total_estimated_tokens = 0

        for path in candidates:
            if len(selected) >= max_files:
                break

            offset = 0
            chunks = []
            file_size = None
            file_version = None

            while True:
                result = dashboard.action_read_module_file_chunk(
                    self.target_module,
                    path,
                    offset=offset,
                    limit=8192,
                )

                if file_size is None:
                    file_size = result["total_bytes"]
                    file_version = result["file_version"]
                elif (
                    file_size != result["total_bytes"]
                    or file_version != result["file_version"]
                ):
                    raise UserError(
                        _("Source file changed during reading: %s")
                        % path
                    )

                chunks.append(result["content"])

                next_offset = result["next_offset"]

                if next_offset <= offset and result["has_more"]:
                    raise UserError(
                        _("Invalid source chunk offset: %s") % path
                    )

                offset = next_offset

                if not result["has_more"]:
                    break

            content = "".join(chunks)

            # Use the same estimation policy as the
            # current Token Budget Manager.
            size_bytes = len(content.encode("utf-8"))
            estimated_tokens = size_bytes

            if (
                total_bytes + size_bytes > max_bytes
                or total_estimated_tokens + estimated_tokens
                > max_estimated_tokens
            ):
                continue

            selected.append(path)
            total_bytes += size_bytes
            total_estimated_tokens += estimated_tokens

        return selected


    def _check_source_content_safety(self, source_results):
        """Reject source files containing recognizable secret patterns."""
        self.ensure_one()
        self._check_admin_access()

        patterns = {
            "PRIVATE KEY": (
                r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
            ),
            "ANTHROPIC API KEY": (
                r"sk-ant-[A-Za-z0-9_-]+"
            ),
            "OPENAI API KEY": (
                r"sk-proj-[A-Za-z0-9_-]+"
            ),
            "PASSWORD ASSIGNMENT": (
                r"""(?i)\bpassword\s*=\s*['"][^'"]+['"]"""
            ),
            "SECRET ASSIGNMENT": (
                r"""(?i)\b(?:api_key|secret_key|access_token)\s*=\s*['"][^'"]+['"]"""
            ),
        }

        if not isinstance(source_results, (list, tuple)):
            raise UserError(
                _("Source results must be a list.")
            )

        if not source_results:
            raise UserError(
                _("No source files were provided for safety checking.")
            )

        for item in source_results:
            if not isinstance(item, dict):
                raise UserError(
                    _("Invalid source file result.")
                )

            content = item.get("content")

            if not isinstance(content, str):
                raise UserError(
                    _("Source file content must be text.")
                )

            for pattern_name, pattern in patterns.items():
                if re.search(pattern, content):
                    raise UserError(
                        _(
                            "Potential sensitive data detected. "
                            "Source content cannot be sent for AI analysis."
                        )
                    )

        return True

    
    def _prepare_source_context(self):
        """Prepare verified, budgeted source locally. No API call."""
        self.ensure_one()
        self._check_admin_access()

        if self.state != "draft":
            raise UserError(
                _("Source context can only be prepared in Draft.")
            )

        selected_files = self._suggest_target_source_files()

        if not selected_files:
            raise UserError(
                _("No relevant source files were identified.")
            )

        collected = self._collect_source_chunks(selected_files)
        source_results = collected["source_results"]
        budget = collected["budget"]

        context_parts = []

        for item in source_results:
            file_path = item["file_path"]
            content = item["content"]

            context_parts.append(
                f"FILE: {file_path}\n"
                f"```text\n{content}\n```"
            )

        source_context = "\n\n".join(context_parts)

        return {
            "module": collected["module"],
            "selected_files": selected_files,
            "total_bytes": budget["total_bytes"],
            "estimated_source_tokens": budget[
                "estimated_source_tokens"
            ],
            "source_token_budget": budget["source_token_budget"],
            "source_context": source_context,
        }


    def _calculate_source_hash(self, context_data):
        """Calculate SHA256 of the selected source context."""
        self.ensure_one()
        self._check_admin_access()
        

        if not isinstance(context_data, dict):
            raise UserError(
                _("Invalid source context data.")
            )

        module = context_data.get("module")
        selected_files = context_data.get("selected_files")
        source_context = context_data.get("source_context")

        if module != self.target_module:
            raise UserError(
                _("Source context module does not match.")
            )

        if (
            not isinstance(selected_files, list)
            or not selected_files
            or not all(
                isinstance(path, str) and path
                for path in selected_files
            )
            or len(selected_files) != len(set(selected_files))
        ):
            raise UserError(
                _("Invalid selected source files.")
            )

        if not isinstance(source_context, str) or not source_context:
            raise UserError(
                _("Source context is empty or invalid.")
            )

        payload = {
            "module": module,
            "selected_files": selected_files,
            "source_context": source_context,
        }

        serialized = json.dumps(
            payload,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )

        return hashlib.sha256(
            serialized.encode("utf-8")
        ).hexdigest()

    
    
    
    def action_open_source_preview(self):
        """Open a server-created source preview session."""
        self.ensure_one()
        self._check_admin_access()

        if self.requested_by.id != self.env.uid:
            raise UserError(
                _("Only the request owner can open source preview.")
            )

        Preview = self.env["claude.developer.source.preview"]

        wizard = Preview._create_server_preview(self)

        return {
            "type": "ir.actions.act_window",
            "name": _("Source Sharing Preview"),
            "res_model": "claude.developer.source.preview",
            "res_id": wizard.id,
            "view_mode": "form",
            "target": "new",
        }

    def action_preview_source_sharing(self):
        """Preview the exact prepared source without sending it."""
        self.ensure_one()
        self._check_admin_access()

        if self.state != "draft":
            raise UserError(
                _("Source preview is only available in Draft.")
            )

        if self.requested_by.id != self.env.uid:
            raise UserError(
                _("Only the request owner can preview source sharing.")
            )

        if not self.source_file_list or not self.source_content_hash:
            raise UserError(
                _("Prepare source sharing before previewing.")
            )

        try:
            stored_files = json.loads(self.source_file_list)
        except (TypeError, ValueError):
            raise UserError(
                _("Invalid stored source file list.")
            )

        context_data = self._prepare_source_context()

        if stored_files != context_data["selected_files"]:
            raise UserError(
                _("Selected source files have changed. Prepare again.")
            )

        current_hash = self._calculate_source_hash(context_data)

        if current_hash != self.source_content_hash:
            raise UserError(
                _("Source content has changed. Prepare again.")
            )

        return {
            "module": context_data["module"],
            "selected_files": context_data["selected_files"],
            "total_bytes": context_data["total_bytes"],
            "source_content_hash": current_hash,
            "source_context": context_data["source_context"],
            "destination": "Anthropic API",
        }

    def action_prepare_source_sharing(self):
        """Prepare source metadata for administrator review."""
        self.ensure_one()
        self._check_admin_access()

        if self.state != "draft":
            raise UserError(
                _("Source sharing can only be prepared in Draft.")
            )

        context_data = self._prepare_source_context()

        source_hash = self._calculate_source_hash(
            context_data
        )

        selected_files = context_data["selected_files"]

        self._write_source_sharing_metadata({
            "source_file_list": json.dumps(
                selected_files,
                ensure_ascii=False,
            ),
            "source_content_hash": source_hash,
            "source_share_confirmed": False,
            "source_share_confirmed_by": False,
            "source_share_confirmed_at": False,
        })

        return True

    
    def action_confirm_source_sharing(self):
        """Disallow direct confirmation on the Change Request."""
        self.ensure_one()
        self._check_admin_access()

        raise UserError(
            _(
                "Direct source sharing confirmation is disabled. "
                "Please confirm through the Source Preview wizard."
            )
        )

    def _confirm_source_sharing_from_preview(self, preview_data):
        """Internal confirmation after verifying the source preview."""
        self.ensure_one()
        self._check_admin_access()

        if self.state != "draft":
            raise UserError(
                _("Source sharing can only be confirmed in Draft.")
            )

        if self.requested_by.id != self.env.uid:
            raise UserError(
                _("Only the request owner can confirm source sharing.")
            )

        if not self.source_file_list or not self.source_content_hash:
            raise UserError(
                _("Prepare source sharing before confirming.")
            )

        current = self.action_preview_source_sharing()

        if not isinstance(preview_data, dict):
            raise UserError(_("Invalid source preview data."))

        keys = (
            "module",
            "selected_files",
            "total_bytes",
            "source_content_hash",
            "source_context",
            "destination",
        )

        if any(preview_data.get(key) != current.get(key) for key in keys):
            raise UserError(
                _("Source content has changed. Reopen the preview.")
            )

        self._write_source_sharing_metadata({
            "source_share_confirmed": True,
            "source_share_confirmed_by": self.env.uid,
            "source_share_confirmed_at": fields.Datetime.now(),
        })

        return True


    def _validate_source_sharing_before_send(self):
        """Validate confirmed source and return the verified context."""
        self.ensure_one()
        self._check_admin_access()

        if self.state != "draft":
            raise UserError(
                _("Source sharing is only allowed in Draft.")
            )

        if self.requested_by.id != self.env.uid:
            raise UserError(
                _("Only the request owner can share source code.")
            )

        if not self.source_share_confirmed:
            raise UserError(
                _("Source sharing has not been confirmed.")
            )

        if self.source_share_confirmed_by.id != self.env.uid:
            raise UserError(
                _("Source sharing was confirmed by another user.")
            )

        if not self.source_share_confirmed_at:
            raise UserError(
                _("Source sharing confirmation timestamp is missing.")
            )

        if not self.source_file_list or not self.source_content_hash:
            raise UserError(
                _("Source sharing metadata is incomplete.")
            )

        try:
            stored_files = json.loads(self.source_file_list)
        except (TypeError, ValueError):
            raise UserError(
                _("Invalid stored source file list.")
            )

        if (
            not isinstance(stored_files, list)
            or not stored_files
            or not all(isinstance(path, str) for path in stored_files)
        ):
            raise UserError(
                _("Stored source file list is invalid.")
            )

        context_data = self._prepare_source_context()

        if stored_files != context_data["selected_files"]:
            raise UserError(
                _("Selected source files have changed. Confirm again.")
            )

        current_hash = self._calculate_source_hash(
            context_data
        )

        if current_hash != self.source_content_hash:
            raise UserError(
                _("Source content has changed. Confirm again.")
            )

        return context_data

