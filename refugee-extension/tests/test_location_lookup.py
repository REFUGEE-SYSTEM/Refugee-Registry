"""Unit tests for Uganda region and settlement validation/lookup."""

from __future__ import annotations

import logging
import unittest

from openg2p_registry_core.errors import G2PRegistryException

from openg2p_registry_refugee_extension.register_domain.services.location_lookup import (
    SETTLEMENT_TO_REGION,
    VALID_REGION_CODES,
    validate_and_normalize_location,
)


class TestLocationLookup(unittest.TestCase):
    def test_settlement_catalog_counts(self) -> None:
        self.assertEqual(VALID_REGION_CODES, {"CENTRAL", "EASTERN", "NORTHERN", "WESTERN"})
        self.assertEqual(len(SETTLEMENT_TO_REGION), 149)
        self.assertEqual(SETTLEMENT_TO_REGION["NAKIVALE"], "WESTERN")
        self.assertEqual(SETTLEMENT_TO_REGION["BIDI_BIDI"], "NORTHERN")
        self.assertEqual(SETTLEMENT_TO_REGION["RHINO_CAMP"], "NORTHERN")
        self.assertEqual(SETTLEMENT_TO_REGION["ADJUMANI"], "NORTHERN")
        self.assertEqual(SETTLEMENT_TO_REGION["KIRYANDONGO"], "WESTERN")
        self.assertEqual(SETTLEMENT_TO_REGION["KAMPALA"], "CENTRAL")
        self.assertEqual(SETTLEMENT_TO_REGION["JINJA"], "EASTERN")

    def test_matching_region_and_settlement_normalizes(self) -> None:
        rec = {"current_region": "western", "current_settlement": "nakivale"}
        validate_and_normalize_location(rec, strict=True)
        self.assertEqual(rec, {"current_region": "WESTERN", "current_settlement": "NAKIVALE"})

    def test_settlement_without_region_autofills_region(self) -> None:
        rec = {"current_region": None, "current_settlement": "BIDI_BIDI"}
        validate_and_normalize_location(rec, strict=True)
        self.assertEqual(rec["current_region"], "NORTHERN")
        self.assertEqual(rec["current_settlement"], "BIDI_BIDI")

    def test_empty_values_are_allowed(self) -> None:
        rec = {"current_region": "", "current_settlement": None}
        validate_and_normalize_location(rec, strict=True)
        self.assertIsNone(rec["current_region"])
        self.assertIsNone(rec["current_settlement"])

    def test_mismatch_raises_in_strict_mode(self) -> None:
        rec = {"current_region": "CENTRAL", "current_settlement": "NAKIVALE"}
        with self.assertRaisesRegex(
            G2PRegistryException, "Settlement does not belong to the selected region"
        ):
            validate_and_normalize_location(rec, strict=True)

    def test_mismatch_does_not_raise_in_non_strict_mode(self) -> None:
        rec = {"current_region": "CENTRAL", "current_settlement": "NAKIVALE"}
        with self.assertLogs("g2p-register-domain-service", level=logging.WARNING) as cm:
            validate_and_normalize_location(rec, strict=False, submission_id="sub-123")
        self.assertTrue(any("sub-123" in msg for msg in cm.output))
        self.assertEqual(rec["current_region"], "CENTRAL")

    def test_unknown_settlement_raises_in_strict_mode(self) -> None:
        rec = {"current_region": "WESTERN", "current_settlement": "NOT_A_PLACE"}
        with self.assertRaisesRegex(G2PRegistryException, "Unknown current_settlement"):
            validate_and_normalize_location(rec, strict=True)

    def test_unknown_region_raises_in_strict_mode(self) -> None:
        rec = {"current_region": "SOUTHERN", "current_settlement": None}
        with self.assertRaisesRegex(
            G2PRegistryException, "current_region must be one of"
        ):
            validate_and_normalize_location(rec, strict=True)


if __name__ == "__main__":
    unittest.main()
