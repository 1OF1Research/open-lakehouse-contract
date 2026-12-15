"""``compliance.erasure`` on a contract (2026-12-15).

The domain already had ``erasure.subject_id_column``; a contract could not say which of its own
fields identifies the data subject, so access and erasure requests had no key to answer by.
"""

from __future__ import annotations

import unittest

from olc.models import load_strict


def contract(compliance: dict) -> dict:
    return {
        "version": "1.0.0",
        "info": {"title": "Tenancy", "table_name": "silver_housing_tenancy"},
        "model": {
            "fields": [
                {"name": "tenancy_id", "type": "string"},
                {"name": "resident_id", "type": "string"},
            ]
        },
        "compliance": compliance,
    }


class TestContractErasure(unittest.TestCase):
    def test_a_subject_column_that_is_a_field_validates(self) -> None:
        c = load_strict(
            contract(
                {"erasure": {"subject_id_column": "resident_id", "strategy": "nullify"}}
            )
        )
        self.assertEqual(c.compliance["erasure"]["subject_id_column"], "resident_id")

    def test_a_row_that_identifies_two_people_lists_both(self) -> None:
        c = load_strict(
            contract({"erasure": {"subject_id_column": ["resident_id", "tenancy_id"]}})
        )
        self.assertEqual(
            c.compliance["erasure"]["subject_id_column"], ["resident_id", "tenancy_id"]
        )

    def test_the_strategy_alone_still_validates(self) -> None:
        """Contracts already carry `erasure: {strategy: nullify}`."""
        load_strict(contract({"erasure": {"strategy": "nullify"}}))

    def test_a_subject_column_that_is_not_a_field_is_refused(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            load_strict(contract({"erasure": {"subject_id_column": "resident"}}))
        self.assertIn("not a field of this contract", str(ctx.exception))

    def test_a_misspelled_key_is_refused_not_ignored(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            load_strict(contract({"erasure": {"subject_column": "resident_id"}}))
        self.assertIn("subject_column", str(ctx.exception))

    def test_other_compliance_keys_stay_open(self) -> None:
        load_strict(
            contract(
                {
                    "right_to_erasure": True,
                    "erasure": {"subject_id_column": "resident_id"},
                }
            )
        )


if __name__ == "__main__":
    unittest.main()
