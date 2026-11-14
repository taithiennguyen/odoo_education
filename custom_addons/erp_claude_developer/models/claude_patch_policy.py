from pathlib import Path

from odoo.exceptions import UserError
from odoo.modules.module import get_module_path


# Server-side allowlist.
# Claude must not control or modify this list.
ALLOWED_PATCH_MODULES = frozenset({
    "erp_claude_developer",
})

# Trusted directory containing custom addons.
TRUSTED_ADDONS_ROOT = Path(
    r"D:\ERP_EDUCATION\custom_addons"
)


def get_allowed_patch_module_root(module_name):
    """
    Resolve an explicitly allowed module.

    Returns its verified root directory.
    Does not read, create, or modify source files.
    """

    if not isinstance(module_name, str):
        raise UserError("Invalid target module.")

    if module_name not in ALLOWED_PATCH_MODULES:
        raise UserError(
            "This module is not allowed for AI patch generation."
        )

    module_path = get_module_path(module_name)

    if not module_path:
        raise UserError("Target module was not found.")

    root = Path(module_path)

    if not root.is_absolute():
        raise UserError("Module path must be absolute.")

    # Reject symlinks in the root and its ancestors.
    for component in (root, *root.parents):
        if component.is_symlink():
            raise UserError("Symlink module root is not allowed.")

    trusted_root = TRUSTED_ADDONS_ROOT.resolve(strict=True)
    resolved_root = root.resolve(strict=True)

    try:
        resolved_root.relative_to(trusted_root)
    except ValueError:
        raise UserError(
            "Target module is outside the trusted addons directory."
        )

    if resolved_root == trusted_root:
        raise UserError("Target must be a module directory.")

    if resolved_root.name.lower() != module_name.lower():
        raise UserError("Module directory name mismatch.")

    if not resolved_root.is_dir():
        raise UserError("Module directory does not exist.")

    if not (resolved_root / "__manifest__.py").is_file():
        raise UserError("Module manifest was not found.")

    return resolved_root
