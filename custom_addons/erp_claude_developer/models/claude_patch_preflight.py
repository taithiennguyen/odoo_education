import re

from odoo.exceptions import UserError


HUNK_RE = re.compile(
    r"^@@ -(\d+)(?:,(\d+))? "
    r"\+(\d+)(?:,(\d+))? @@(?: .*)?$"
)

def _validate_strict_hunk_coordinates(patch_lines):
    """
    Validate old/new hunk coordinates for a restricted
    line-replacement Unified Diff.

    Insert-only and delete-only hunks are not supported yet.
    """

    index = 2
    old_cursor = 0
    new_cursor = 0

    while index < len(patch_lines):
        match = HUNK_RE.fullmatch(patch_lines[index])

        if not match:
            raise UserError("Invalid hunk header.")

        old_start = int(match.group(1))
        old_count = int(match.group(2) or 1)
        new_start = int(match.group(3))
        new_count = int(match.group(4) or 1)

        if old_count <= 0 or new_count <= 0:
            raise UserError(
                "Zero-count hunks are not supported yet."
            )

        old_gap = old_start - 1 - old_cursor
        new_gap = new_start - 1 - new_cursor

        if old_gap < 0 or new_gap < 0:
            raise UserError("Overlapping or invalid hunks.")

        if old_gap != new_gap:
            raise UserError(
                "New hunk coordinates do not match."
            )

        old_cursor = old_start - 1
        new_cursor = new_start - 1

        index += 1
        old_seen = 0
        new_seen = 0

        while old_seen < old_count or new_seen < new_count:
            if index >= len(patch_lines):
                raise UserError("Truncated hunk.")

            line = patch_lines[index]

            if not line:
                raise UserError("Invalid diff line.")

            prefix = line[0]

            if prefix == " ":
                old_seen += 1
                new_seen += 1
            elif prefix == "-":
                old_seen += 1
            elif prefix == "+":
                new_seen += 1
            else:
                raise UserError("Invalid diff prefix.")

            if old_seen > old_count or new_seen > new_count:
                raise UserError("Hunk line count exceeded.")

            index += 1

        old_cursor += old_count
        new_cursor += new_count


def validate_patch_preflight(patch_content, source_content):
    """
    Verify that a structurally valid unified diff matches
    the current source text.

    Does not modify any source file.
    """

    if not isinstance(patch_content, str):
        raise UserError("Invalid patch content.")

    if not isinstance(source_content, str):
        raise UserError("Invalid source content.")

    if "\r" in source_content:
        raise UserError("CRLF source files are not supported yet.")

    if not source_content.endswith("\n"):
        raise UserError(
            "Source without final newline is not supported yet."
        )

    if not patch_content.endswith("\n"):
        raise UserError(
            "Patch without final newline is not supported."
        )

    source_lines = source_content.splitlines()
    patch_lines = patch_content.splitlines()

    _validate_strict_hunk_coordinates(patch_lines)

    if len(patch_lines) < 4:
        raise UserError("Invalid patch.")

    index = 2
    source_position = 0
    result_lines = []
    hunk_count = 0

    while index < len(patch_lines):
        match = HUNK_RE.fullmatch(patch_lines[index])

        if not match:
            raise UserError("Invalid hunk header.")

        old_start = int(match.group(1))
        old_count = int(match.group(2) or 1)
        new_count = int(match.group(4) or 1)

        target_position = old_start - 1

        if target_position < source_position:
            raise UserError("Overlapping hunks.")

        if target_position >= len(source_lines):
            raise UserError("Hunk starts outside source file.")

        result_lines.extend(
            source_lines[source_position:target_position]
        )

        source_position = target_position
        index += 1

        old_seen = 0
        new_seen = 0

        while old_seen < old_count or new_seen < new_count:
            if index >= len(patch_lines):
                raise UserError("Truncated hunk.")

            line = patch_lines[index]

            if not line:
                raise UserError("Invalid diff line.")

            prefix = line[0]
            content = line[1:]

            if prefix == " ":
                if (
                    source_position >= len(source_lines)
                    or source_lines[source_position] != content
                ):
                    raise UserError("Context line mismatch.")

                result_lines.append(content)
                source_position += 1
                old_seen += 1
                new_seen += 1

            elif prefix == "-":
                if (
                    source_position >= len(source_lines)
                    or source_lines[source_position] != content
                ):
                    raise UserError("Removed line mismatch.")

                source_position += 1
                old_seen += 1

            elif prefix == "+":
                result_lines.append(content)
                new_seen += 1

            else:
                raise UserError("Invalid diff prefix.")

            if old_seen > old_count or new_seen > new_count:
                raise UserError("Hunk line count exceeded.")

            index += 1

        hunk_count += 1

    if hunk_count == 0:
        raise UserError("No hunks found.")

    result_lines.extend(source_lines[source_position:])

    return "\n".join(result_lines) + (
        "\n" if source_content.endswith("\n") else ""
    )
