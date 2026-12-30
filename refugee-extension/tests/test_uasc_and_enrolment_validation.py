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
    validate_programme_active,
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

    def test_exit_before_or_equal_enrolment_rejected(self):
        with self.assertRaises(Exception):
            validate_enrolment_dates({"enrolment_date": "2025-06-01", "exit_date": "2025-01-01"}, self.TODAY)
        with self.assertRaises(Exception):
            validate_enrolment_dates({"enrolment_date": "2025-06-01", "exit_date": "2025-06-01"}, self.TODAY)

    def test_invalid_enrolment_or_exit_date_rejected(self):
        for bad in ("2026-02-31", "not-a-date"):
            with self.assertRaises(Exception):
                validate_enrolment_dates({"enrolment_date": bad}, self.TODAY)
            with self.assertRaises(Exception):
                validate_enrolment_dates({"enrolment_date": "2025-01-01", "exit_date": bad}, self.TODAY)

    def test_exit_without_enrolment_rejected(self):
        with self.assertRaises(Exception):
            validate_enrolment_dates({"exit_date": "2025-06-01"}, self.TODAY)

    def test_inactive_programme_rejected(self):
        for status in ("PAUSED", "CLOSED", "DRAFT", "INACTIVE", "SUSPENDED"):
            with self.assertRaises(Exception):
                validate_programme_active({"programme": "aaaa", "edit_action": "ADD"}, status)
        validate_programme_active({"programme": "aaaaa", "edit_action": "ADD"}, "ACTIVE")
        validate_programme_active({"edit_action": "UPDATE", "exit_date": "2026-12-17"}, "PAUSED")
        validate_programme_active({"programme": "aaaa", "edit_action": "DELETE"}, "PAUSED")

    def test_before_programme_create_date_rejected(self):
        with self.assertRaises(Exception):
            validate_enrolment_dates(
                {"enrolment_date": "2026-12-01"},
                self.TODAY,
                programme_dates=(date(2026, 12, 2), None),
            )

    def test_after_programme_closing_date_rejected(self):
        with self.assertRaises(Exception):
            validate_enrolment_dates(
                {"enrolment_date": "2026-12-02"},
                self.TODAY,
                programme_dates=(date(2026, 11, 1), date(2026, 12, 1)),
            )

    def test_within_programme_dates_and_no_closing_date_accepted(self):
        validate_enrolment_dates(
            {"enrolment_date": "2026-11-15"},
            self.TODAY,
            programme_dates=(date(2026, 11, 1), date(2026, 12, 1)),
        )
        validate_enrolment_dates(
            {"enrolment_date": "2026-12-02"},
            self.TODAY,
            programme_dates=(date(2026, 11, 1), None),
        )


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


class ArrivalAndExpiryValidationTests(unittest.IsolatedAsyncioTestCase):
    async def test_uasc_child_count_requires_status_and_clears_no(self):
        from openg2p_registry_refugee_extension.register_domain.services.g2p_register_domain_service_uasc_child import (
            G2PRegisterDomainServiceUASCChild,
        )

        svc = G2PRegisterDomainServiceUASCChild()
        with self.assertRaises(Exception):
            await svc.validate_domain_attributes([{"child_count": 2}])
        rec = {"unaccompanied_separated_status": "NO", "child_count": 2}
        await svc.validate_domain_attributes([rec])
        self.assertIsNone(rec["child_count"])

    async def test_identity_document_expiry_year_limit(self):
        from openg2p_registry_refugee_extension.register_domain.services.g2p_register_domain_service_identity_document import (
            G2PRegisterDomainServiceIdentityDocument,
        )

        svc = G2PRegisterDomainServiceIdentityDocument()
        with self.assertRaises(Exception):
            await svc.validate_domain_attributes([{"expiry_date": "8989-12-10"}])
        await svc.validate_domain_attributes([{"expiry_date": "2035-12-31"}])

    def test_arrival_date_vs_dob_and_year_bounds(self):
        from openg2p_registry_refugee_extension.register_domain.services.g2p_register_domain_service_refugee import (
            G2PRegisterDomainServiceRefugee,
        )

        svc = G2PRegisterDomainServiceRefugee.__new__(G2PRegisterDomainServiceRefugee)
        with self.assertRaises(Exception):
            svc._validate_dates({"birth_date": "2025-12-12", "arrival_date": "2020-10-10"})
        with self.assertRaises(Exception):
            svc._validate_dates({"birth_date": "2025-12-12", "arrival_date": "1010-12-12"})
        with self.assertRaises(Exception):
            svc._validate_dates({"arrival_date": "2025-12-12", "birth_date": None})
        svc._validate_dates({"birth_date": "2025-12-12", "arrival_date": "2026-03-05"})
        svc._validate_dates({"birth_date": "2025-12-12", "arrival_date": "2025-12-12"})

    def test_consent_document_required_when_consent_given(self):
        from openg2p_registry_refugee_extension.register_domain.services.g2p_register_domain_service_refugee import (
            G2PRegisterDomainServiceRefugee,
        )

        svc = G2PRegisterDomainServiceRefugee.__new__(G2PRegisterDomainServiceRefugee)
        with self.assertRaises(Exception):
            svc._normalize({"informed_consent_given": True})
        rec_yes = {"informed_consent_given": True, "consent_document_id": "doc-123"}
        svc._normalize(rec_yes)
        self.assertEqual(rec_yes["consent_document_id"], "doc-123")
        rec_no = {
            "informed_consent_given": False,
            "informed_consent_date": "2026-01-01",
            "consent_document_id": "doc-123",
        }
        svc._normalize(rec_no)
        self.assertIsNone(rec_no["consent_document_id"])
        self.assertIsNone(rec_no["informed_consent_date"])


if __name__ == "__main__":
    unittest.main()
