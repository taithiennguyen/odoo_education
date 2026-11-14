from pathlib import Path

from odoo.exceptions import UserError


def validate_patch_file_path(
    module_root,
    relative_path,
):
    """
    Validate an existing regular file inside a trusted module root.

    Does not read or modify file contents.
    """

    if not isinstance(module_root, (str, Path)):
        raise UserError("Invalid module root.")

    if not isinstance(relative_path, str):
        raise UserError("Invalid relative path.")

    if not relative_path:
        raise UserError("Relative path cannot be empty.")

    if "\\" in relative_path or ":" in relative_path:
        raise UserError("Invalid path separator or drive.")

    if relative_path.startswith("/"):
        raise UserError("Absolute paths are not allowed.")

    parts = relative_path.split("/")

    if any(part in {"", ".", ".."} for part in parts):
        raise UserError("Unsafe relative path.")

    root = Path(module_root)

    if not root.is_absolute():
        raise UserError("Module root must be absolute.")

    if not root.is_dir():
        raise UserError("Module root does not exist.")

    # Reject symlinks in the module root and its ancestors.
    for component in (root, *root.parents):
        if component.is_symlink():
            raise UserError("Symlink module root is not allowed.")

    resolved_root = root.resolve(strict=True)
    candidate = root.joinpath(*parts)

    # Reject symlinks in every component of the relative path.
    current = root

    for part in parts:
        current = current / part

        if current.is_symlink():
            raise UserError("Symlink path is not allowed.")

    try:
        resolved_file = candidate.resolve(strict=True)
        resolved_file.relative_to(resolved_root)
    except (OSError, RuntimeError, ValueError):
        raise UserError("File is outside module or does not exist.")

    if not resolved_file.is_file():
        raise UserError("Patch target must be a regular file.")

    return resolved_file
