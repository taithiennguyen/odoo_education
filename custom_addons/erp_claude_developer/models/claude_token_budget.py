
import math
import hashlib

from odoo import _, models
from odoo.exceptions import UserError


MAX_SOURCE_FILES = 10
MAX_SOURCE_BYTES = 256 * 1024
MAX_SOURCE_TOKENS = 24_000
MAX_OUTPUT_TOKENS = 4_000


class ClaudeTokenBudget(models.Model):
    _inherit = "claude.developer.change.request"

    def _estimate_source_tokens(self, content):
        """Conservative local estimate, not an API token count."""
        if not isinstance(content, str):
            raise UserError(_("Source content must be text."))

        raw_bytes = len(content.encode("utf-8"))

        # Conservative estimate for mixed source code and Unicode.
        return raw_bytes

    
    def _collect_source_chunks(self, file_paths):
        """Collect and verify selected source files locally."""
        self.ensure_one()
        self._check_admin_access()

        if self.state != "draft":
            raise UserError(_("Source collection is only allowed in Draft."))

        if (
            not isinstance(file_paths, (list, tuple))
            or not 1 <= len(file_paths) <= MAX_SOURCE_FILES
            or any(not isinstance(path, str) or not path for path in file_paths)
            or len(file_paths) != len(set(file_paths))
        ):
            raise UserError(_("Select between 1 and 10 unique source files."))

        allowed = set(self._get_target_module_source_files())
        if any(path not in allowed for path in file_paths):
            raise UserError(_("Source file is not in the allowed list."))

        dashboard = self._get_code_reader_dashboard()
        module_name = (self.target_module or "").strip()

        source_results = []
        total_bytes = 0

        for file_path in file_paths:
            chunks = []
            offset = 0
            expected_hash = None
            expected_size = None

            while True:
                part = dashboard.action_read_module_file_chunk(
                    module_name, file_path, offset, 8192
                )

                if expected_hash is None:
                    expected_hash = part["file_version"]
                    expected_size = part["total_bytes"]

                    if total_bytes + expected_size > MAX_SOURCE_BYTES:
                        raise UserError(
                            _("Selected source files exceed 256 KiB.")
                        )

                if (
                    part["file_version"] != expected_hash
                    or part["total_bytes"] != expected_size
                    or part["offset"] != offset
                ):
                    raise UserError(
                        _("Source file changed during collection.")
                    )

                chunks.append(part["content"])

                if not part["has_more"]:
                    break

                next_offset = part["next_offset"]
                if next_offset <= offset:
                    raise UserError(_("Chunk reader did not advance."))

                offset = next_offset

            content = "".join(chunks)
            raw_content = content.encode("utf-8")

            # UTF-8 BOM is removed by utf-8-sig in the first chunk.
            # Restore the original bytes when the source file has a BOM.
            if (
                expected_size == len(raw_content) + 3
                and hashlib.sha256(
                    b"\xef\xbb\xbf" + raw_content
                ).hexdigest() == expected_hash
            ):
                raw_content = b"\xef\xbb\xbf" + raw_content

            # Check reconstructed content against the original file hash.
            # UTF-8 BOM files require byte-preserving reconstruction.
            if hashlib.sha256(raw_content).hexdigest() != expected_hash:
                raise UserError(
                    _("Reconstructed source content hash mismatch.")
                )

            if len(raw_content) != expected_size:
                raise UserError(
                    _("Reconstructed source size mismatch.")
                )

            source_results.append({
                "file_path": file_path,
                "content": content,
                "size": len(raw_content),
                "sha256": expected_hash,
            })
            total_bytes += len(raw_content)

        self._check_source_content_safety(source_results)
        budget = self._build_source_token_budget(source_results)

        return {
            "module": module_name,
            "source_results": source_results,
            "budget": budget,
        }


    def _build_source_token_budget(self, source_results):
        """Validate a source selection before any external API call."""
        self.ensure_one()
        self._check_admin_access()

        if not isinstance(source_results, (list, tuple)):
            raise UserError(_("Source results must be a list."))

        if not source_results or len(source_results) > MAX_SOURCE_FILES:
            raise UserError(_("Select between 1 and 10 source files."))

        total_bytes = 0
        total_estimated_tokens = 0
        items = []
        seen_paths = set()

        for result in source_results:
            if not isinstance(result, dict):
                raise UserError(_("Invalid source result."))

            file_path = result.get("file_path")
            content = result.get("content")

            if (
                not isinstance(file_path, str)
                or not file_path
                or file_path in seen_paths
            ):
                raise UserError(_("Invalid or duplicate source file."))

            if not isinstance(content, str):
                raise UserError(_("Invalid source content."))

            seen_paths.add(file_path)

            size_bytes = len(content.encode("utf-8"))
            estimated_tokens = self._estimate_source_tokens(content)

            total_bytes += size_bytes
            total_estimated_tokens += estimated_tokens

            if total_bytes > MAX_SOURCE_BYTES:
                raise UserError(
                    _("Source selection exceeds the 256 KiB limit.")
                )

            if total_estimated_tokens > MAX_SOURCE_TOKENS:
                raise UserError(
                    _("Source selection exceeds the 20,000-token estimate budget.")
                )

            items.append({
                "file_path": file_path,
                "size_bytes": size_bytes,
                "estimated_tokens": estimated_tokens,
            })

        return {
            "file_count": len(items),
            "total_bytes": total_bytes,
            "estimated_source_tokens": total_estimated_tokens,
            "source_token_budget": MAX_SOURCE_TOKENS,
            "output_token_budget": MAX_OUTPUT_TOKENS,
            "remaining_source_tokens": (
                MAX_SOURCE_TOKENS - total_estimated_tokens
            ),
            "items": items,
            "estimation_method": "utf8_bytes_upper_bound",
        }
