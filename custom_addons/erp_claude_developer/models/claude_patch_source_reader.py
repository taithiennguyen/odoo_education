import hashlib
import os
import stat

from odoo.exceptions import UserError

from .claude_patch_policy import get_allowed_patch_module_root
from .claude_patch_path_validator import validate_patch_file_path


MAX_SOURCE_BYTES = 256 * 1024


def read_patch_source(module_name, relative_path):
    """
    Read an existing source file for patch preflight.

    Returns:
        {
            "content": str,
            "sha256": str,
            "size": int,
        }

    Does not modify source files.
    """

    module_root = get_allowed_patch_module_root(module_name)

    validated_path = validate_patch_file_path(
        module_root,
        relative_path,
    )

    # Resolve the path returned by the validator.
    # Do not use an unchecked path supplied by Claude.
    if validated_path is None:
        raise UserError(
            "Path validator must return a verified file path."
        )

    try:
        # Capture metadata immediately before opening.
        before = os.stat(validated_path, follow_symlinks=False)

        if not stat.S_ISREG(before.st_mode):
            raise UserError("Source is not a regular file.")

        with open(validated_path, "rb") as source_file:

            # Inspect the actual opened file descriptor.
            opened = os.fstat(source_file.fileno())

            if not stat.S_ISREG(opened.st_mode):
                raise UserError("Opened source is not a regular file.")

            # Detect replacement between stat() and open().
            if (
                before.st_dev != opened.st_dev
                or before.st_ino != opened.st_ino
            ):
                raise UserError(
                    "Source file changed while opening."
                )

            raw = source_file.read(MAX_SOURCE_BYTES + 1)

            # Detect metadata changes while reading.
            after = os.fstat(source_file.fileno())

            if (
                opened.st_dev != after.st_dev
                or opened.st_ino != after.st_ino
                or opened.st_size != after.st_size
                or opened.st_mtime_ns != after.st_mtime_ns
            ):
                raise UserError(
                    "Source file changed while reading."
                )

    except OSError as exc:
        raise UserError(
            "Cannot read source file: %s" % exc
        ) from exc

    if len(raw) > MAX_SOURCE_BYTES:
        raise UserError("Source file exceeds size limit.")

    if raw.startswith(b"\xef\xbb\xbf"):
        raise UserError("UTF-8 BOM is not supported.")

    if b"\x00" in raw:
        raise UserError("Binary source files are not supported.")

        # Reject standalone CR and mixed newline styles.
    crlf_count = raw.count(b"\r\n")
    lf_count = raw.count(b"\n")
    cr_count = raw.count(b"\r")

    if cr_count != crlf_count:
        raise UserError(
            "Standalone CR line endings are not supported."
        )

    if crlf_count > 0 and lf_count != crlf_count:
        raise UserError(
            "Mixed LF and CRLF line endings are not supported."
        )

    newline_type = "CRLF" if crlf_count > 0 else "LF"

    if not raw.endswith(b"\n"):
        raise UserError(
            "Source file must end with a newline."
        )

    try:
        content = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise UserError(
            "Source file is not valid UTF-8."
        ) from exc

        # Normalize line endings only in memory.
    normalized_content = (
        content.replace("\r\n", "\n")
        if newline_type == "CRLF"
        else content
    )

    return {
        "content": normalized_content,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "size": len(raw),
        "newline_type": newline_type,
    }