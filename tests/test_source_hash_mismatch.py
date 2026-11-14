import json
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError


def run_test(env):
    print("=== SHA256 MISMATCH VALIDATION TEST ===")

    record = env(user=2)[
        "claude.developer.change.request"
    ].browse(1)

    original = {
        "module": "erp_claude_developer",
        "selected_files": ["models/example.py"],
        "source_context": "print('Original content')",
    }

    modified = {
        "module": "erp_claude_developer",
        "selected_files": ["models/example.py"],
        "source_context": "print('Modified content')",
    }

    metadata = {
        "source_file_list": json.dumps(original["selected_files"]),
        "source_content_hash": record._calculate_source_hash(original),
        "source_share_confirmed": True,
        "source_share_confirmed_by": 2,
        "source_share_confirmed_at": fields.Datetime.now(),
    }

    try:
        if not record.exists():
            raise RuntimeError("Test Change Request ID 1 does not exist.")

        if record.state != "draft" or record.requested_by.id != 2:
            raise RuntimeError("Test Change Request is not in expected state.")

        record._write_source_sharing_metadata(metadata)
        record.invalidate_recordset()

        print(
            "TEST METADATA CONFIRMED =",
            record.source_share_confirmed,
        )

        with patch.object(
            type(record),
            "_prepare_source_context",
            return_value=modified,
        ):
            try:
                record._validate_source_sharing_before_send()

            except UserError as exc:
                expected = "Source content has changed. Confirm again."

                print("ERROR =", str(exc))
                print("HASH MISMATCH BLOCKED =", str(exc) == expected)

            else:
                print("HASH MISMATCH BLOCKED = False")
                raise AssertionError("Modified source was accepted.")

    finally:
        env.cr.rollback()
        print("DATABASE ROLLBACK = EXECUTED")