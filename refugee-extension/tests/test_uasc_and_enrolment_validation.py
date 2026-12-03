import sys
import unittest
from datetime import date
from unittest.mock import MagicMock
import importlib.util

if importlib.util.find_spec("openg2p_fastapi_common.crypto") is None:
    sys.modules["openg2p_fastapi_common.crypto"] = MagicMock()

from openg2p_registry_refugee_extension.app import (
    RETIRED_REFUGEE_COLUMNS,
    _copy_targeting_sql,
)
from openg2p_registry_refugee_extension.register_domain.services.g2p_register_domain_service_programme_enrolment import (
    validate_enrolment_dates,
    validate_programme_present,
)
from openg2p_registry_refugee_extension.register_domain.services.g2p_register_domain_service_refugee import (
    validate_and_normalize_child_count,
)


class ChildCountValidationTests(unittest.TestCase):
    def test_kept_for_unaccompanied_and_separated(self):
        for status in ("UNACCOMPANIED", "SEPARATED"):
            rec = {"unaccompanied_separated_status": status, "child_count": "3"}
            validate_and_normalize_child_count(rec)
            self.assertEqual(rec["child_count"], 3)

    def test_cleared_for_no_or_blank_status(self):
        for status in ("NO", None, ""):
            rec = {"unaccompanied_separated_status": status, "child_count": 2}
            validate_and_normalize_child_count(rec)
            self.assertIsNone(rec["child_count"])
        rec = {"unaccompanied_separated_status": "NO"}
        validate_and_normalize_child_count(rec)
        self.assertIsNone(rec["child_count"])

    def test_negative_or_non_numeric_rejected(self):
        for bad in (-1, "-1", "abc", "2.5", 2.5, True):
            with self.assertRaises(Exception):
                validate_and_normalize_child_count(
                    {"unaccompanied_separated_status": "SEPARATED", "child_count": bad}
                )

    def test_partial_update_without_status_untouched(self):
        rec = {"child_count": 4}
        validate_and_normalize_child_count(rec)
        self.assertEqual(rec["child_count"], 4)


class ProgrammeRequiredTests(unittest.TestCase):
    def test_missing_or_blank_programme_rejected(self):
        for rec in ({"edit_action": "ADD"}, {"programme": ""}, {"programme": None, "edit_action": "UPDATE"}):
            with self.assertRaises(Exception):
                validate_programme_present(rec)

    def test_present_or_untouched_programme_ok(self):
        validate_programme_present({"programme": "WFP_GFA", "edit_action": "ADD"})
        validate_programme_present({"edit_action": "UPDATE", "exit_reason": "RESETTLED"})


class EnrolmentDateValidationTests(unittest.TestCase):
    TODAY = date(2026, 12, 2)

    def test_valid_dates(self):
        validate_enrolment_dates({"enrolment_date": "2025-01-01", "exit_date": "2025-06-01"}, self.TODAY)
        validate_enrolment_dates({}, self.TODAY)

    def test_future_enrolment_rejected(self):
        with self.assertRaises(Exception):
            validate_enrolment_dates({"enrolment_date": "2027-01-01"}, self.TODAY)

    def test_exit_before_enrolment_rejected(self):
        with self.assertRaises(Exception):
            validate_enrolment_dates({"enrolment_date": "2025-06-01", "exit_date": "2025-01-01"}, self.TODAY)


class RetiredColumnMigrationSqlTests(unittest.TestCase):
    def test_retired_columns(self):
        self.assertEqual(
            set(RETIRED_REFUGEE_COLUMNS),
            {
                "programmes_enrolled", "enrolment_date", "exit_date", "exit_reason",
                "lifecycle_status", "presence_status", "duplicate_check_result",
                "last_updated_at", "last_updated_by",
            },
        )

    def test_copy_sql_uses_present_columns_and_nulls_for_missing(self):
        sql = _copy_targeting_sql({"programmes_enrolled", "enrolment_date"})
        self.assertIn("r.programmes_enrolled", sql)
        self.assertIn("r.enrolment_date", sql)
        self.assertIn("NULL::date", sql)
        self.assertIn("NULL::varchar", sql)
        self.assertIn("ON CONFLICT (internal_record_id) DO NOTHING", sql)
        self.assertIn('"g2p_register_programme_enrolments"', sql)


if __name__ == "__main__":
    unittest.main()
