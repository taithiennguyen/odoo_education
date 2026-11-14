import ast
import logging
import re
from pathlib import Path

from odoo import models, _
from odoo.exceptions import AccessError, UserError

_logger = logging.getLogger(__name__)

ALLOWED_ROOTS = [
    Path(r"D:\ERP_EDUCATION\custom_addons"),
    Path(
        r"C:\Program Files\Odoo 19.0.20261102"
        r"\server\odoo\addons"
    ),
]

MODULE_NAME_PATTERN = re.compile(r"^[a-zA-Z0-9_]+$")

EXCLUDED_DIRS = {
    "__pycache__",
    ".git",
    ".venv",
    "venv",
    "node_modules",
}

MAX_FILES = 500
MAX_DEPTH = 8
MAX_FILE_SIZE = 100 * 1024

ALLOWED_EXTENSIONS = {".py", ".xml", ".scss"}


class ClaudeCodeReader(models.Model):
    _inherit = "claude.developer.dashboard"

    def _check_code_reader_access(self):
        self.ensure_one()

        if not self.user_id or self.user_id != self.env.user:
            raise AccessError(
                _("Bạn không có quyền đọc mã nguồn từ cuộc trò chuyện này.")
            )

        if not self.env.user.has_group("base.group_system"):
            raise AccessError(
                _("Chỉ quản trị viên được sử dụng công cụ đọc mã nguồn.")
            )

    def _find_allowed_module(self, module_name):
        if (
            not isinstance(module_name, str)
            or not MODULE_NAME_PATTERN.fullmatch(module_name)
        ):
            raise UserError(_("Tên module không hợp lệ."))

        for configured_root in ALLOWED_ROOTS:
            root = configured_root.resolve(strict=False)

            if not root.is_dir():
                continue

            candidate = root / module_name

            if not candidate.is_dir() or candidate.is_symlink():
                continue

            resolved_candidate = candidate.resolve()

            if not resolved_candidate.is_relative_to(root):
                continue

            manifest = candidate / "__manifest__.py"

            if not manifest.is_file() or manifest.is_symlink():
                continue

            if not manifest.resolve().is_relative_to(
                resolved_candidate
            ):
                continue

            return resolved_candidate

        raise UserError(
            _("Không tìm thấy module trong thư mục được phép.")
        )

    def action_list_odoo_modules(self):
        self._check_code_reader_access()

        result = []

        for configured_root in ALLOWED_ROOTS:
            root = configured_root.resolve(strict=False)

            if not root.is_dir():
                _logger.warning(
                    "Claude code reader: folder not found: %s",
                    root,
                )
                continue

            for module_dir in sorted(root.iterdir()):
                if not module_dir.is_dir():
                    continue

                if module_dir.is_symlink():
                    continue

                if not module_dir.resolve().is_relative_to(root):
                    continue

                manifest = module_dir / "__manifest__.py"

                if not manifest.is_file() or manifest.is_symlink():
                    continue

                if not manifest.resolve().is_relative_to(root):
                    continue

                try:
                    manifest_data = ast.literal_eval(
                        manifest.read_text(encoding="utf-8-sig")
                    )

                    if not isinstance(manifest_data, dict):
                        continue

                    result.append({
                        "module": module_dir.name,
                        "name": str(
                            manifest_data.get("name", module_dir.name)
                        ),
                        "version": str(
                            manifest_data.get("version", "")
                        ),
                        "depends": manifest_data.get("depends", []),
                        "source": (
                            "custom_addons"
                            if root.name == "custom_addons"
                            else "odoo_addons"
                        ),
                    })

                except (
                    OSError,
                    UnicodeError,
                    SyntaxError,
                    ValueError,
                    TypeError,
                    MemoryError,
                    RecursionError,
                ) as error:
                    _logger.warning(
                        "Cannot read module manifest %s: %s",
                        module_dir.name,
                        error,
                    )

        return result

    def action_list_module_files(self, module_name):
        self._check_code_reader_access()

        module_dir = self._find_allowed_module(module_name)

        files = []
        pending_dirs = [(module_dir, 0)]
        truncated = False
        file_limit_reached = False

        while pending_dirs:
            current_dir, depth = pending_dirs.pop()

            try:
                entries = sorted(
                    current_dir.iterdir(),
                    key=lambda path: path.name,
                )
            except OSError as error:
                _logger.warning(
                    "Cannot list directory %s: %s",
                    current_dir,
                    error,
                )
                continue

            for entry in entries:
                try:
                    if entry.is_symlink():
                        continue

                    resolved_entry = entry.resolve()

                    if not resolved_entry.is_relative_to(module_dir):
                        continue

                    if entry.is_dir():
                        if entry.name in EXCLUDED_DIRS:
                            continue

                        if depth < MAX_DEPTH:
                            pending_dirs.append(
                                (resolved_entry, depth + 1)
                            )
                        else:
                            truncated = True

                    elif entry.is_file():
                        if len(files) >= MAX_FILES:
                            truncated = True
                            file_limit_reached = True
                            break

                        files.append(
                            entry.relative_to(module_dir).as_posix()
                        )

                except (OSError, RuntimeError) as error:
                    _logger.warning(
                        "Cannot inspect path %s: %s",
                        entry,
                        error,
                    )

            if file_limit_reached:
                break

        return {
            "module": module_name,
            "files": sorted(files),
            "count": len(files),
            "truncated": truncated,
        }

    def action_read_module_file(self, module_name, file_path):
        self._check_code_reader_access()

        module_dir = self._find_allowed_module(module_name)

        if not isinstance(file_path, str) or not file_path:
            raise UserError(_("Đường dẫn file không hợp lệ."))

        if (
            "\\" in file_path
            or "\x00" in file_path
            or file_path.startswith("/")
            or ":" in file_path
        ):
            raise UserError(_("Đường dẫn file không được phép."))

        parts = file_path.split("/")

        if any(part in ("", ".", "..") for part in parts):
            raise UserError(_("Đường dẫn file không được phép."))

        if Path(file_path).suffix.lower() not in ALLOWED_EXTENSIONS:
            raise UserError(
                _("Chỉ cho phép đọc file Python, XML hoặc SCSS.")
            )

        current = module_dir

        for part in parts:
            current = current / part

            if current.is_symlink():
                raise UserError(
                    _("Không cho phép đọc qua liên kết thư mục hoặc file.")
                )

            if not current.resolve(
                strict=False
            ).is_relative_to(module_dir):
                raise UserError(
                    _("Đường dẫn nằm ngoài phạm vi module.")
                )

        target_file = module_dir.joinpath(*parts)

        if not target_file.is_file():
            raise UserError(_("Không tìm thấy file cần đọc."))

        try:
            if target_file.stat().st_size > MAX_FILE_SIZE:
                raise UserError(
                    _("File vượt quá giới hạn 100 KB.")
                )

            with target_file.open("rb") as file_handle:
                raw_content = file_handle.read(MAX_FILE_SIZE + 1)

            if len(raw_content) > MAX_FILE_SIZE:
                raise UserError(
                    _("File vượt quá giới hạn 100 KB.")
                )

            content = raw_content.decode("utf-8-sig")

        except UnicodeError:
            raise UserError(
                _("File không sử dụng mã hóa UTF-8 hợp lệ.")
            )

        except OSError as error:
            _logger.warning(
                "Cannot read module file %s: %s",
                target_file,
                error,
            )
            raise UserError(
                _("Không thể đọc file được yêu cầu.")
            )

        return {
            "module": module_name,
            "file_path": file_path,
            "size": len(raw_content),
            "content": content,
        }

    def action_analyze_odoo_module(self, module_name):
        """Tổng hợp cấu trúc module bằng các công cụ chỉ đọc hiện có."""
        self._check_code_reader_access()

        # Dùng lại kiểm tra tên module, root và symbolic link.
        manifest_result = self.action_read_module_file(
            module_name, "__manifest__.py"
        )
        try:
            manifest_data = ast.literal_eval(manifest_result["content"])
        except (
            SyntaxError, ValueError, TypeError, MemoryError, RecursionError
        ) as error:
            _logger.warning("Invalid manifest for module %s: %s", module_name, error)
            raise UserError(_("Không thể phân tích manifest của module.")) from error

        if not isinstance(manifest_data, dict):
            raise UserError(_("Manifest của module không phải dictionary hợp lệ."))

        listing = self.action_list_module_files(module_name)
        files = listing["files"]
        categories = {
            "models": [],
            "views": [],
            "security": [],
            "wizard": [],
            "report": [],
            "controllers": [],
            "static": [],
            "other": [],
        }
        extensions = {"python": 0, "xml": 0, "other": 0}
        for file_path in files:
            top_dir = file_path.split("/", 1)[0]
            category = top_dir if top_dir in categories and top_dir != "other" else "other"
            categories[category].append(file_path)
            suffix = Path(file_path).suffix.lower()
            if suffix == ".py":
                extensions["python"] += 1
            elif suffix == ".xml":
                extensions["xml"] += 1
            else:
                extensions["other"] += 1

        # Trả về metadata đơn giản, không trả toàn bộ manifest hoặc nội dung file.
        def safe_string(key):
            value = manifest_data.get(key, "")
            return value if isinstance(value, str) else str(value)

        def safe_string_list(key):
            value = manifest_data.get(key, [])
            return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []

        assets = manifest_data.get("assets", {})
        asset_summary = {}
        if isinstance(assets, dict):
            for bundle, paths in assets.items():
                if isinstance(bundle, str) and isinstance(paths, list):
                    asset_summary[bundle] = len(paths)

        return {
            "module": module_name,
            "name": safe_string("name"),
            "version": safe_string("version"),
            "summary": safe_string("summary"),
            "license": safe_string("license"),
            "depends": safe_string_list("depends"),
            "data_files": safe_string_list("data"),
            "demo_files": safe_string_list("demo"),
            "asset_bundles": asset_summary,
            "file_count": listing["count"],
            "truncated": listing["truncated"],
            "extension_counts": extensions,
            "categories": categories,
        }
