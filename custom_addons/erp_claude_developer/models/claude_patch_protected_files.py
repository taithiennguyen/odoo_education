from pathlib import PurePosixPath

from odoo.exceptions import UserError


PROTECTED_EXACT_FILES = frozenset({
    "__manifest__.py",
    "__init__.py",
    "models/__init__.py",
    "models/claude_patch.py",
    "models/claude_patch_validator.py",
    "models/claude_patch_path_validator.py",
    "models/claude_patch_policy.py",
    "models/claude_patch_preflight.py",
    "models/claude_patch_source_reader.py",
    "models/claude_patch_protected_files.py",
    "models/claude_api.py",
})


PROTECTED_DIRECTORIES = (
    "security/",
    "controllers/",
    "wizard/",
)


WINDOWS_INVALID_CHARS = frozenset('<>:"|?*\\')


WINDOWS_RESERVED_NAMES = frozenset({
    "CON", "PRN", "AUX", "NUL",
    "CONIN$", "CONOUT$",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
    "COM¹", "COM²", "COM³",
    "LPT¹", "LPT²", "LPT³",
})


def validate_patch_target_not_protected(relative_path):
    """
    Reject protected and noncanonical patch targets.

    This function does not access the filesystem.
    It must be combined with module allowlist and
    real-path validation.
    """

    if not isinstance(relative_path, str):
        raise UserError("Patch target path must be a string.")

    if not relative_path:
        raise UserError("Patch target path cannot be empty.")

    # Reject Windows-invalid characters.
    if any(char in WINDOWS_INVALID_CHARS for char in relative_path):
        raise UserError(
            "Patch target contains invalid Windows characters."
        )

    # Reject ASCII control characters and DEL.
    if any(ord(char) < 32 or ord(char) == 127 for char in relative_path):
        raise UserError(
            "Control characters are not allowed."
        )

    # Reject surrounding whitespace.
    if relative_path != relative_path.strip():
        raise UserError(
            "Patch target cannot have surrounding whitespace."
        )

    parts = relative_path.split("/")

    # Reject empty, dot, and parent components.
    if any(part in ("", ".", "..") for part in parts):
        raise UserError(
            "Patch target contains invalid path components."
        )

    for part in parts:

        # Windows strips or interprets trailing dots/spaces.
        if part.endswith((".", " ")):
            raise UserError(
                "Path components cannot end with dots or spaces."
            )

        # Reserved device names remain reserved with extensions.
        device_name = part.split(".", 1)[0].upper()

        if device_name in WINDOWS_RESERVED_NAMES:
            raise UserError(
                "Reserved Windows device name is not allowed."
            )

    path = PurePosixPath(relative_path)

    if path.is_absolute():
        raise UserError(
            "Absolute patch target paths are not allowed."
        )

    normalized = path.as_posix()

    if normalized != relative_path:
        raise UserError(
            "Patch target path must be canonical."
        )

        # Windows paths are normally case-insensitive.
    # Use casefold() for protection checks, but preserve
    # the original canonical path for downstream validators.
    normalized_casefold = normalized.casefold()

    protected_files_casefold = {
        path.casefold()
        for path in PROTECTED_EXACT_FILES
    }

    if normalized_casefold in protected_files_casefold:
        raise UserError(
            "Patch target is a protected system file."
        )

    for directory in PROTECTED_DIRECTORIES:
        if normalized_casefold.startswith(directory.casefold()):
            raise UserError(
                "Patch target is inside a protected directory."
            )

    if (
        normalized_casefold.startswith("models/")
        and normalized_casefold.endswith(".py")
    ):
        raise UserError(
            "Python model files are protected at this stage."
        )

    return normalized