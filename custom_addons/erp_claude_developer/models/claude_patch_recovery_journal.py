
import hashlib
import json
import os
import secrets
import tempfile
from datetime import datetime, timezone
from pathlib import Path


BACKUP_ROOT = Path(r"D:\ERP_EDUCATION\patch_backups")


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _atomic_create(path, data):
    """
    Create a new file without overwriting an existing file.

    This function does not modify Odoo source files.
    """
    path = Path(path)

    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_BINARY
    fd = os.open(str(path), flags, 0o600)

    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def prepare_recovery_journal(
    patch_id,
    source_bytes,
    expected_sha256,
):
    """
    Prepare a backup and recovery journal.

    This function must only be called after the
    trusted Apply workflow has validated the patch,
    source path, permissions and source hash.

    It does not apply a patch.
    """
    if not isinstance(patch_id, int) or isinstance(patch_id, bool):
        raise ValueError("Invalid patch ID.")

    if patch_id <= 0:
        raise ValueError("Invalid patch ID.")

    if not isinstance(source_bytes, bytes):
        raise TypeError("Source must be raw bytes.")

    if not source_bytes:
        raise ValueError("Empty source is not supported.")

    source_hash = _sha256(source_bytes)

    if source_hash != expected_sha256:
        raise ValueError("Source SHA256 mismatch.")

    if not BACKUP_ROOT.is_dir():
        raise FileNotFoundError(
            "Backup directory does not exist."
        )

    execution_id = (
        f"patch_{patch_id}_"
        f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_"
        f"{secrets.token_hex(8)}"
    )

    backup_path = BACKUP_ROOT / f"{execution_id}.bak"
    journal_path = BACKUP_ROOT / f"{execution_id}.json"

    journal = {
        "schema_version": 1,
        "execution_id": execution_id,
        "patch_id": patch_id,
        "operation": "apply",
        "state": "prepared",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_sha256_before": source_hash,
        "backup_sha256": source_hash,
        "backup_filename": backup_path.name,
    }

    backup_created = False

    try:
        _atomic_create(backup_path, source_bytes)
        backup_created = True

        backup_hash = _sha256(backup_path.read_bytes())

        if backup_hash != source_hash:
            raise ValueError("Backup verification failed.")

        journal_bytes = (
            json.dumps(
                journal,
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            ).encode("utf-8")
            + b"\n"
        )

        _atomic_create(journal_path, journal_bytes)

    except BaseException:
        # If a backup was created but the journal was not,
        # retain the backup for investigation.
        if backup_created:
            pass
        raise

    return {
        "execution_id": execution_id,
        "backup_reference": str(backup_path),
        "journal_reference": str(journal_path),
        "source_sha256_before": source_hash,
        "backup_sha256": backup_hash,
        "state": "prepared",
    }
