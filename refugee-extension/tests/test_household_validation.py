import os
import sys
import unittest

sys.path.insert(
    0,
    os.path.join(
        os.path.dirname(__file__),
        "..",
        "src",
        "openg2p_registry_refugee_extension",
        "register_domain",
        "services",
    ),
)

# Import directly without requiring full FastAPI/SQLAlchemy package boot if deps absent
import importlib.util

_SERVICE_PATH = os.path.join(
    os.path.dirname(__file__),
    "..",
    "src",
    "openg2p_registry_refugee_extension",
    "register_domain",
    "services",
    "g2p_register_domain_service_refugee.py",
)


def _load_validate_fn():
    try:
        from openg2p_registry_refugee_extension.register_domain.services.g2p_register_domain_service_refugee import (
            validate_and_normalize_household,
        )

        return validate_and_normalize_household
    except ImportError:
        # Lightweight fallback when running unit tests outside container venv
        import types

        for mod_name in (
            "openg2p_registry_core",
            "openg2p_registry_core.errors",
            "openg2p_registry_core.services",
            "openg2p_registry_refugee_extension",
            "openg2p_registry_refugee_extension.register_domain",
            "openg2p_registry_refugee_extension.register_domain.models",
            "openg2p_registry_refugee_extension.register_domain.models.enums",
        ):
            if mod_name not in sys.modules:
                sys.modules[mod_name] = types.ModuleType(mod_name)
        class _DummyErrCodes:
            INVALID_REQUEST = "INVALID_REQUEST"
        class _DummyExc(Exception):
            def __init__(self, code=None, message=None):
                super().__init__(message or str(code))
        sys.modules["openg2p_registry_core.errors"].G2PRegistryErrorCodes = _DummyErrCodes
        sys.modules["openg2p_registry_core.errors"].G2PRegistryException = _DummyExc
        sys.modules["openg2p_registry_core.services"].G2PRegisterDomainService = object
        enums_mod = sys.modules["openg2p_registry_refugee_extension.register_domain.models.enums"]
        for cls_name in (
            "AuthResultEnum",
            "HighestEducationLevelEnum",
            "LegalStatusEnum",
            "ReligionEnum",
            "SecurityScreeningEnum",
            "UnaccompaniedChildEnum",
            "WashingtonGroupAnswerEnum",
        ):
            setattr(enums_mod, cls_name, object)

        pkg_dir = os.path.dirname(_SERVICE_PATH)
        for mod_name in (
            "openg2p_registry_refugee_extension.register_domain.services",
        ):
            m = types.ModuleType(mod_name)
            m.__path__ = [pkg_dir]
            sys.modules[mod_name] = m
        sys.modules["openg2p_registry_refugee_extension.register_domain"].__path__ = [
            os.path.dirname(pkg_dir)
        ]

        utils_spec = importlib.util.spec_from_file_location(
            "openg2p_registry_refugee_extension.register_domain.services.domain_validation_utils",
            os.path.join(pkg_dir, "domain_validation_utils.py"),
        )
        utils_mod = importlib.util.module_from_spec(utils_spec)
        sys.modules[utils_spec.name] = utils_mod
        utils_spec.loader.exec_module(utils_mod)

        spec = importlib.util.spec_from_file_location(
            "openg2p_registry_refugee_extension.register_domain.services.g2p_register_domain_service_refugee",
            _SERVICE_PATH,
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.validate_and_normalize_household


validate_and_normalize_household = _load_validate_fn()


class TestHouseholdValidation(unittest.TestCase):
    def test_valid_head_clears_relationship(self):
        rec = {
            "has_household": True,
            "household_size": 6,
            "number_of_males": 2,
            "number_of_females": 2,
            "number_of_children_under_18": 2,
            "is_head_of_household": True,
            "relationship_to_head": "SPOUSE",
            "household_phone": "+256771000001",
            "household_address": "Zone A, Nakivale",
        }
        validate_and_normalize_household(rec)
        self.assertIsNone(rec["relationship_to_head"])

    def test_valid_non_head_normalizes_relationship(self):
        rec = {
            "has_household": True,
            "household_size": 4,
            "number_of_males": 1,
            "number_of_females": 2,
            "number_of_children_under_18": 1,
            "is_head_of_household": False,
            "relationship_to_head": "spouse",
        }
        validate_and_normalize_household(rec)
        self.assertEqual(rec["relationship_to_head"], "SPOUSE")

    def test_yes_to_no_clears_all_household_fields(self):
        rec = {
            "has_household": False,
            "household_size": 4,
            "number_of_males": 2,
            "number_of_females": 2,
            "number_of_children_under_18": 1,
            "is_head_of_household": False,
            "relationship_to_head": "CHILD",
            "household_phone": "+256771000002",
            "household_address": "Block 2",
        }
        validate_and_normalize_household(rec)
        for f in (
            "household_size",
            "number_of_males",
            "number_of_females",
            "number_of_children_under_18",
            "is_head_of_household",
            "relationship_to_head",
            "household_phone",
            "household_address",
        ):
            self.assertIsNone(rec[f])

    def test_unanswered_clears_all_household_fields(self):
        rec = {"has_household": None, "household_size": 2}
        validate_and_normalize_household(rec)
        self.assertIsNone(rec["household_size"])

    def test_size_zero_raises(self):
        with self.assertRaises(Exception):
            validate_and_normalize_household({"has_household": True, "household_size": 0})

    def test_negative_counts_raise(self):
        for field in ("number_of_males", "number_of_females", "number_of_children_under_18"):
            with self.assertRaises(Exception):
                validate_and_normalize_household(
                    {"has_household": True, "household_size": 3, field: -1}
                )

    def test_males_plus_females_exceeds_size_raises(self):
        with self.assertRaises(Exception):
            validate_and_normalize_household(
                {
                    "has_household": True,
                    "household_size": 3,
                    "number_of_males": 2,
                    "number_of_females": 2,
                }
            )

    def test_children_exceeds_size_raises(self):
        with self.assertRaises(Exception):
            validate_and_normalize_household(
                {
                    "has_household": True,
                    "household_size": 2,
                    "number_of_children_under_18": 3,
                }
            )

    def test_total_members_exceeds_size_raises(self):
        with self.assertRaises(Exception):
            validate_and_normalize_household(
                {
                    "has_household": True,
                    "household_size": 3,
                    "number_of_males": 1,
                    "number_of_females": 1,
                    "number_of_children_under_18": 2,
                }
            )

    def test_total_members_less_than_size_raises(self):
        with self.assertRaises(Exception):
            validate_and_normalize_household(
                {
                    "has_household": True,
                    "household_size": 6,
                    "number_of_males": 2,
                    "number_of_females": 2,
                    "number_of_children_under_18": 1,
                }
            )

    def test_invalid_relationship_raises(self):
        with self.assertRaises(Exception):
            validate_and_normalize_household(
                {
                    "has_household": True,
                    "household_size": 2,
                    "number_of_males": 2,
                    "is_head_of_household": False,
                    "relationship_to_head": "COUSIN",
                }
            )


if __name__ == "__main__":
    unittest.main()
