
import hashlib
import os
from pathlib import Path

from odoo import _, models
from odoo.exceptions import UserError

from .claude_code_reader import ALLOWED_EXTENSIONS


MAX_CHUNK_BYTES = 8 * 1024
MAX_CHUNK_FILE_BYTES = 2 * 1024 * 1024


class ClaudeCodeChunkReader(models.Model):
    _inherit = "claude.developer.dashboard"

    def action_read_module_file_chunk(
        self, module_name, file_path, offset=0, limit=8192
    ):
        """Read a bounded UTF-8 source chunk without sending it externally."""
        self.ensure_one()
        self._check_code_reader_access()

        if type(offset) is not int or offset < 0:
            raise UserError(_("Invalid chunk offset."))

        if type(limit) is not int or not 1 <= limit <= MAX_CHUNK_BYTES:
            raise UserError(_("Chunk limit must be between 1 and 8192 bytes."))

        module_dir = self._find_allowed_module(module_name)

        if not isinstance(file_path, str) or not file_path:
            raise UserError(_("Invalid source file path."))

        if (
            "\\" in file_path
            or "\x00" in file_path
            or file_path.startswith("/")
            or ":" in file_path
        ):
            raise UserError(_("Source file path is not allowed."))

        parts = file_path.split("/")

        if any(part in ("", ".", "..") for part in parts):
            raise UserError(_("Source file path is not allowed."))

        if any(part in ("__pycache__", ".git", ".venv", "venv", "node_modules") for part in parts):
            raise UserError(_("Excluded directory is not allowed."))

        if Path(file_path).suffix.lower() not in ALLOWED_EXTENSIONS:
            raise UserError(_("Only Python and XML files are supported."))

        current = module_dir

        for part in parts:
            current = current / part

            if current.is_symlink():
                raise UserError(_("Symbolic links are not allowed."))

            if not current.resolve(strict=False).is_relative_to(module_dir):
                raise UserError(_("Source path is outside the module."))

        target_file = module_dir.joinpath(*parts)

        if not target_file.is_file():
            raise UserError(_("Source file does not exist."))

        try:
            with target_file.open("rb") as handle:
                stat = os.fstat(handle.fileno())
                size = stat.st_size

                if size > MAX_CHUNK_FILE_BYTES:
                    raise UserError(_("Source file exceeds the 2 MiB limit."))

                if offset > size:
                    raise UserError(_("Chunk offset exceeds file size."))

                                # Offset must start at a UTF-8 character boundary.
                if offset > 0 and offset < size:
                    handle.seek(offset)
                    first_byte = handle.read(1)

                    if first_byte and 0x80 <= first_byte[0] <= 0xBF:
                        raise UserError(
                            _("Chunk offset splits a UTF-8 character.")
                        )

                handle.seek(offset)
                raw = handle.read(min(limit, size - offset))

                # Avoid splitting a UTF-8 code point at the end.
                if offset + len(raw) < size:
                    while raw:
                        try:
                            raw.decode("utf-8-sig" if offset == 0 else "utf-8")
                            break
                        except UnicodeDecodeError as error:
                            if error.reason != "unexpected end of data":
                                raise UserError(_("Invalid UTF-8 source file."))
                            raw = raw[:-1]

                content = raw.decode(
                    "utf-8-sig" if offset == 0 else "utf-8"
                )

                next_offset = offset + len(raw)

                # File identity is checked using metadata only here.
                                # Hash the complete file using bounded reads.
                hasher = hashlib.sha256()
                handle.seek(0)

                while True:
                    block = handle.read(64 * 1024)
                    if not block:
                        break
                    hasher.update(block)

                file_hash = hasher.hexdigest()

        except UnicodeDecodeError:
            raise UserError(_("Invalid UTF-8 source file."))
        except OSError:
            raise UserError(_("Unable to read source file."))

        return {
            "module": module_name,
            "file_path": file_path,
            "offset": offset,
            "next_offset": next_offset,
            "has_more": next_offset < size,
            "total_bytes": size,
            "content": content,
            "file_version": file_hash,
        }
