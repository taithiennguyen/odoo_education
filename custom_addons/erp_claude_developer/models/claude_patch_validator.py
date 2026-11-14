import re

from odoo.exceptions import UserError


MAX_PATCH_BYTES = 256 * 1024
MAX_PATCH_LINES = 10000

MODULE_NAME_RE = re.compile(
    r"^[A-Za-z_][A-Za-z0-9_]*$"
)

HUNK_RE = re.compile(
    r"^@@ -(\d+)(?:,(\d+))? "
    r"\+(\d+)(?:,(\d+))? @@(?: .*)?$"
)

ALLOWED_EXTENSIONS = {
    ".py", ".xml", ".csv",
    ".js", ".scss", ".css",
}


def _validate_path(path):
    if not path:
        raise UserError("Patch path cannot be empty.")

    if any(ord(char) < 32 or ord(char) == 127 for char in path):
        raise UserError("Control characters are not allowed in paths.")

    if "\\" in path or ":" in path:
        raise UserError("Invalid path separator or drive.")

    if path.startswith("/"):
        raise UserError("Absolute paths are not allowed.")

    parts = path.split("/")

    if any(part in {"", ".", ".."} for part in parts):
        raise UserError("Invalid or traversing path.")

    if any(part.endswith((" ", ".")) for part in parts):
        raise UserError("Invalid trailing character in path.")

    if not re.fullmatch(r"[A-Za-z0-9_./-]+", path):
        raise UserError("Unsupported characters in path.")

    if "." + parts[-1].rsplit(".", 1)[-1] not in ALLOWED_EXTENSIONS:
        raise UserError("File extension is not allowed.")


def validate_patch_content(patch_content, target_module):
    """Validate a restricted single-file unified diff."""

    if not isinstance(patch_content, str):
        raise UserError("Patch content must be text.")

    if (
        not isinstance(target_module, str)
        or not MODULE_NAME_RE.fullmatch(target_module)
    ):
        raise UserError("Invalid target module name.")

    if not patch_content.strip():
        raise UserError("Patch content cannot be empty.")

    if len(patch_content.encode("utf-8")) > MAX_PATCH_BYTES:
        raise UserError("Patch exceeds maximum allowed size.")

    if "\x00" in patch_content:
        raise UserError("Null bytes are not allowed.")

    if "\r" in patch_content:
        raise UserError("Only LF line endings are supported.")

    if not patch_content.endswith("\n"):
        raise UserError("Patch must end with a newline.")

    lines = patch_content.splitlines()

    if len(lines) > MAX_PATCH_LINES:
        raise UserError("Patch exceeds maximum line count.")

    if len(lines) < 5:
        raise UserError("Patch is too short.")

    if not lines[0].startswith("--- a/"):
        raise UserError("Missing old-file header.")

    if not lines[1].startswith("+++ b/"):
        raise UserError("Missing new-file header.")

    old_path = lines[0][6:]
    new_path = lines[1][6:]

    if old_path != new_path:
        raise UserError("File renaming is not supported.")

    _validate_path(old_path)

    index = 2
    hunk_count = 0

    previous_old_end = 0
    previous_new_end = 0

    while index < len(lines):
        header = lines[index]
        match = HUNK_RE.fullmatch(header)

        if not match:
            raise UserError("Invalid unified diff hunk header.")

        old_start = int(match.group(1))
        old_count = int(match.group(2) or 1)
        new_start = int(match.group(3))
        new_count = int(match.group(4) or 1)

        if old_start < 1 or new_start < 1:
            raise UserError("Invalid hunk line number.")

        if old_count <= 0 or new_count <= 0:
            raise UserError("Zero-length hunks are not supported.")

        if hunk_count:
            if old_start <= previous_old_end:
                raise UserError(
                    "Overlapping or unordered old-file hunks."
                )

            if new_start <= previous_new_end:
                raise UserError(
                    "Overlapping or unordered new-file hunks."
                )

            old_gap = old_start - previous_old_end - 1
            new_gap = new_start - previous_new_end - 1

            if old_gap != new_gap:
                raise UserError(
                    "Inconsistent positions between hunks."
                )

        index += 1

        old_seen = 0
        new_seen = 0
        changed = False

        while old_seen < old_count or new_seen < new_count:
            if index >= len(lines):
                raise UserError("Truncated unified diff hunk.")

            line = lines[index]

            if not line:
                raise UserError("Invalid empty diff line.")

            prefix = line[0]

            if prefix == " ":
                old_seen += 1
                new_seen += 1

            elif prefix == "-":
                old_seen += 1
                changed = True

            elif prefix == "+":
                new_seen += 1
                changed = True

            else:
                raise UserError("Invalid diff line prefix.")

            if old_seen > old_count or new_seen > new_count:
                raise UserError("Hunk contains too many lines.")

            index += 1

        if not changed:
            raise UserError("Hunk contains no changes.")

        previous_old_end = old_start + old_count - 1
        previous_new_end = new_start + new_count - 1

        hunk_count += 1

    if hunk_count == 0:
        raise UserError("Patch must contain at least one hunk.")

    return 