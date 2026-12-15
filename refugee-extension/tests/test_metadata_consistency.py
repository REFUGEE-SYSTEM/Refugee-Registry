import glob
import importlib.util
import json
import os
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

TABLE_WIDGETS = ("table", "dialog-table")

if importlib.util.find_spec("openg2p_fastapi_common.crypto") is None:
    sys.modules["openg2p_fastapi_common.crypto"] = MagicMock()

from openg2p_registry_refugee_extension.register_domain import models, schemas, services
from openg2p_registry_refugee_extension.register_domain.constants import REGISTER_IDS
from openg2p_registry_refugee_extension.register_domain.id_generator.g2p_id_generator_service import (
    G2PIdGeneratorService,
)
from openg2p_registry_refugee_extension.register_domain.models.enums import (
    AuthResultEnum,
    DocumentTypeEnum,
    ExitReasonEnum,
    HighestEducationLevelEnum,
    IssuerTypeEnum,
    LegalStatusEnum,
    NeedCategoryEnum,
    NeedSeverityEnum,
    ProgrammeEnum,
    RefugeeGenderEnum,
    RefugeeMaritalStatusEnum,
    ReligionEnum,
    SecurityScreeningEnum,
    UnaccompaniedChildEnum,
    WashingtonGroupAnswerEnum,
)

EXT_ROOT = Path(__file__).resolve().parents[1]
PKG_ROOT = EXT_ROOT / "src" / "openg2p_registry_refugee_extension"
META_DIR = PKG_ROOT / "meta_data" / "register-metadata"
REFUGEE_CODELISTS_DIR = EXT_ROOT.parent / "data" / "codelists" / "refugee"
_env_eth = os.environ.get("OPENG2P_DATA_ETH_PACK")
_candidate_eth = Path(_env_eth) if _env_eth else None
CORE_CODELISTS_DIR = (_candidate_eth / "codelists") if (_candidate_eth and (_candidate_eth / "codelists").is_dir()) else None


def _load_codelists() -> dict[str, dict]:
    codelists: dict[str, dict] = {}
    folders = [REFUGEE_CODELISTS_DIR]
    if CORE_CODELISTS_DIR is not None:
        folders.insert(0, CORE_CODELISTS_DIR)
    for folder in folders:
        for path in sorted(glob.glob(str(folder / "*.json"))):
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            codelists[data["attribute_id"]] = data
    return codelists


def _codes(data: dict) -> set[str]:
    return {entry["value_code"] for entry in data.get("values", [])}


def _parse_section_schemas() -> list[tuple[str, str, dict]]:
    sql = (META_DIR / "g2p_register_sections.sql").read_text(encoding="utf-8")
    pattern = re.compile(
        r"\('([a-f0-9-]+)','([^']+)','([a-f0-9-]+)','[^']+','[^']+','[^']*',[^,]+,\d+,[^,]+,\d+,'(\{.*?\})'",
        re.DOTALL,
    )
    rows = []
    for _reg_id, section_id, section_reg_id, raw_json in pattern.findall(sql):
        rows.append((section_id, section_reg_id, json.loads(raw_json.replace("''", "'"))))
    return rows


def _iter_widgets(obj):
    if isinstance(obj, dict):
        if "widget" in obj:
            yield obj
            if obj.get("widget") in TABLE_WIDGETS:
                return
        for val in obj.values():
            yield from _iter_widgets(val)
    elif isinstance(obj, list):
        for item in obj:
            yield from _iter_widgets(item)


class MetadataConsistencyTests(unittest.TestCase):
    def test_every_register_has_models_schemas_and_service(self):
        self.assertNotIn("Household", REGISTER_IDS)
        for name, reg_id in REGISTER_IDS.items():
            self.assertTrue(hasattr(models, f"G2PRegister{name}"), f"Missing model G2PRegister{name}")
            self.assertTrue(hasattr(models, f"G2PRegisterHistory{name}"))
            self.assertTrue(hasattr(models, f"G2PIntakeForm{name}"))
            self.assertTrue(hasattr(schemas, f"G2PRegisterSchema{name}"))
            self.assertTrue(hasattr(services, f"G2PRegisterDomainService{name}"))
            self.assertTrue(reg_id.startswith("a0000000-"))

    def test_every_widget_path_resolves_to_orm_column(self):
        reg_to_orm = {
            reg_id: getattr(models, f"G2PRegister{name}")
            for name, reg_id in REGISTER_IDS.items()
        }
        sections = _parse_section_schemas()
        self.assertGreaterEqual(len(sections), 10)
        for section_id, section_reg_id, ui_schema in sections:
            orm_cls = reg_to_orm[section_reg_id]
            columns = {c.name for c in orm_cls.__table__.columns}
            for widget in _iter_widgets(ui_schema):
                if widget.get("widget") in TABLE_WIDGETS:
                    for col in widget.get("widget-data-columns", []):
                        col_path = col.get("widget-data-path")
                        if isinstance(col_path, str):
                            self.assertIn(
                                col_path,
                                columns,
                                f"{section_id}: table column '{col_path}' not on {orm_cls.__name__}",
                            )
                    continue
                path_val = widget.get("widget-data-path")
                paths = (
                    list(path_val.values())
                    if isinstance(path_val, dict)
                    else ([path_val] if isinstance(path_val, str) else [])
                )
                for p in paths:
                    self.assertIn(".", p, f"{section_id}: widget-data-path '{p}' missing register prefix")
                    reg_prefix, field = p.split(".", 1)
                    self.assertEqual(reg_prefix, section_reg_id)
                    if widget.get("widget") == "header-section" and field == "record_image_url":
                        continue
                    self.assertIn(
                        field,
                        columns,
                        f"{section_id}: field '{field}' not on {orm_cls.__name__}",
                    )

    def test_every_attribute_id_exists_in_core_or_refugee_domain(self):
        codelists = _load_codelists()
        sections = _parse_section_schemas()
        for section_id, _reg_id, ui_schema in sections:
            for widget in _iter_widgets(ui_schema):
                if widget.get("widget") in TABLE_WIDGETS:
                    for col in widget.get("widget-data-columns", []):
                        ds = col.get("widget-data-source") or {}
                        attr_id = (ds.get("params") or {}).get("attribute_id")
                        if attr_id:
                            if CORE_CODELISTS_DIR is None and attr_id not in codelists:
                                continue
                            self.assertIn(
                                attr_id,
                                codelists,
                                f"{section_id}: attribute_id '{attr_id}' missing from ETH core/refugee packs",
                            )
                ds = widget.get("widget-data-source") or {}
                attr_id = (ds.get("params") or {}).get("attribute_id")
                if attr_id:
                    if CORE_CODELISTS_DIR is None and attr_id not in codelists:
                        continue
                    self.assertIn(
                        attr_id,
                        codelists,
                        f"{section_id}: attribute_id '{attr_id}' missing from ETH core/refugee packs",
                    )

    def test_every_enum_matches_bound_codelist_codes(self):
        codelists = _load_codelists()
        bindings = {
            "LEGAL_STATUS": LegalStatusEnum,
            "REFUGEE_GENDER": RefugeeGenderEnum,
            "REFUGEE_MARITAL_STATUS": RefugeeMaritalStatusEnum,
            "EDUCATION_LEVEL": HighestEducationLevelEnum,
            "RELIGION": ReligionEnum,
            "IDENTITY_DOCUMENT_TYPE": DocumentTypeEnum,
            "DOCUMENT_ISSUER_TYPE": IssuerTypeEnum,
            "SPECIFIC_NEED_CATEGORY": NeedCategoryEnum,
            "SPECIFIC_NEED_SEVERITY": NeedSeverityEnum,
            "SECURITY_SCREENING": SecurityScreeningEnum,
            "UNACCOMPANIED_CHILD": UnaccompaniedChildEnum,
            "WASHINGTON_GROUP_ANSWER": WashingtonGroupAnswerEnum,
            "AUTH_RESULT": AuthResultEnum,
            "EXIT_REASON": ExitReasonEnum,
            "PROGRAMME": ProgrammeEnum,
        }
        for attr_id, enum_cls in bindings.items():
            if CORE_CODELISTS_DIR is None and attr_id not in codelists:
                continue
            self.assertEqual(
                {e.value for e in enum_cls},
                _codes(codelists[attr_id]),
                f"Enum {enum_cls.__name__} does not match codelist {attr_id}",
            )

    def test_refugee_codelists_integrity(self):
        codelists = _load_codelists()
        for attr_id, data in codelists.items():
            seen_ids: set[str] = set()
            for entry in data.get("values", []):
                vid = entry["value_id"]
                vcode = entry["value_code"]
                self.assertEqual(vid, vcode, f"{attr_id}: value_id {vid!r} != value_code {vcode!r}")
                self.assertNotIn(vid, seen_ids, f"{attr_id}: duplicate value_id {vid!r}")
                seen_ids.add(vid)

        lang_values = [v["value_code"] for v in codelists["LANGUAGE"]["values"]]
        self.assertEqual(
            lang_values,
            ["AR", "SW", "HA", "AM", "YO", "OM", "IG", "ZU", "FF", "LN", "SO", "SN", "MG"],
        )
        origin_values = [v["value_code"] for v in codelists["COUNTRY_OF_ORIGIN"]["values"]]
        self.assertEqual(origin_values, ["SSD", "COD", "SDN", "ERI", "SOM", "OTHER"])
        self.assertIn("BDI", _codes(codelists["COUNTRY"]))
        self.assertIn("STATELESS", _codes(codelists["NATIONALITY"]))

    def test_negative_broken_binding_fails(self):
        codelists = _load_codelists()
        self.assertNotIn("NON_EXISTENT_UGANDA_CODELIST", codelists)
        rf_cols = {c.name for c in models.G2PRegisterRefugee.__table__.columns}
        self.assertNotIn("non_existent_column_xyz", rf_cols)
        self.assertNotIn("relationship_to_group", rf_cols)
        self.assertIn("record_image_document_id", rf_cols)
        self.assertIn("consent_document_id", rf_cols)
        self.assertIn("auth_result", rf_cols)

    def test_photo_and_consent_document_widgets(self):
        sections = dict((sid, schema) for sid, _reg, schema in _parse_section_schemas())
        self.assertNotIn("refugee_distribution_auth_section_01", sections)

        pi = sections["refugee_personal_info_section_01"]
        photo_widgets = [
            w for w in _iter_widgets(pi)
            if w.get("widget-data-path") == f"{REGISTER_IDS['Refugee']}.record_image_document_id"
        ]
        self.assertEqual(len(photo_widgets), 1)
        self.assertEqual(photo_widgets[0]["widget"], "file")
        self.assertEqual(photo_widgets[0]["widget-label"], "photo")

        consent = sections["refugee_consent_section_01"]
        consent_doc_widgets = [
            w for w in _iter_widgets(consent)
            if w.get("widget-data-path") == f"{REGISTER_IDS['Refugee']}.consent_document_id"
        ]
        self.assertEqual(len(consent_doc_widgets), 1)
        self.assertEqual(consent_doc_widgets[0]["widget"], "file")
        self.assertEqual(consent_doc_widgets[0]["widget-label"], "consent_document")
        self.assertEqual(
            consent_doc_widgets[0]["widget-data-options"],
            {
                "accept": ".doc,.docx,.docm,.dot,.dotx,.pdf,.odt,.rtf,.txt,.pages,.wps",
                "actions": [
                    {
                        "action": "show",
                        "condition": {"field": "informed_consent_given", "operator": "equals", "value": True},
                    },
                    {
                        "action": "require",
                        "condition": {"field": "informed_consent_given", "operator": "equals", "value": True},
                    },
                ],
            },
        )

    def test_every_metadata_insert_has_on_conflict(self):
        sql_files = sorted(META_DIR.glob("*.sql"))
        self.assertGreater(len(sql_files), 0)
        for sql_file in sql_files:
            content = sql_file.read_text(encoding="utf-8")
            if "INSERT INTO" in content.upper():
                self.assertIn(
                    "ON CONFLICT",
                    content.upper(),
                    f"{sql_file.name} is missing ON CONFLICT",
                )

    def test_household_section_and_codelist(self):
        sections = dict((sid, schema) for sid, _reg, schema in _parse_section_schemas())
        self.assertIn("refugee_household_section_01", sections)
        hh = sections["refugee_household_section_01"]
        widgets = {w["widget-id"]: w for w in _iter_widgets(hh)}
        expected_ids = {
            "has_household",
            "household_size",
            "number_of_males",
            "number_of_females",
            "number_of_children_under_18",
            "is_head_of_household",
            "relationship_to_head",
            "household_phone",
            "household_address",
        }
        self.assertEqual(set(widgets.keys()), expected_ids)
        self.assertEqual(
            widgets["relationship_to_head"]["widget-data-options"]["actions"][0]["condition"],
            {"field": "is_head_of_household", "operator": "equals", "value": False},
        )

    def test_list_sections_open_records_in_dialogs(self):
        sections = {sid: (reg, schema) for sid, reg, schema in _parse_section_schemas()}
        expected = {
            "refugee_identity_document_section_01": ("IdentityDocument", "edit_identity_document"),
            "refugee_specific_needs_section_01": ("SpecificNeeds", "edit_specific_need"),
            "refugee_targeting_section_01": ("ProgrammeEnrolment", "edit_programme_enrolment"),
        }
        for section_id, (register, edit_title) in expected.items():
            reg_id, schema = sections[section_id]
            self.assertEqual(reg_id, REGISTER_IDS[register])
            tables = [w for w in _iter_widgets(schema) if w.get("widget") in TABLE_WIDGETS]
            self.assertEqual(len(tables), 1, section_id)
            self.assertEqual(tables[0]["widget"], "dialog-table", section_id)
            self.assertEqual(tables[0]["widget-data-path"], f"{REGISTER_IDS[register]}.records")
            self.assertEqual(tables[0]["widget-data-dialog-title-edit"], edit_title)
            self.assertTrue(tables[0]["widget-data-operations"]["add"])

    def test_targeting_programme_is_single_select(self):
        sections = {sid: schema for sid, _reg, schema in _parse_section_schemas()}
        table = next(
            w for w in _iter_widgets(sections["refugee_targeting_section_01"])
            if w.get("widget") == "dialog-table"
        )
        cols = {c["column-key"]: c for c in table["widget-data-columns"]}
        self.assertEqual(list(cols), ["programme", "enrolment_date", "exit_date", "exit_reason"])
        self.assertEqual(cols["programme"]["widget"], "select")
        # Not client-required: the dialog CSS breaks a required label's asterisk onto
        # its own line. The domain service enforces it instead.
        self.assertNotIn("widget-required", cols["programme"])
        self.assertNotIn("widget-data-validation", cols["programme"])
        self.assertEqual(cols["programme"]["widget-data-source"]["params"]["attribute_id"], "PROGRAMME")
        rf_cols = {c.name for c in models.G2PRegisterRefugee.__table__.columns}
        self.assertFalse(rf_cols & {"programmes_enrolled", "enrolment_date", "exit_date", "exit_reason"})

    def test_child_count_shown_only_for_unaccompanied_or_separated(self):
        sections = {sid: schema for sid, _reg, schema in _parse_section_schemas()}
        widgets = {w["widget-id"]: w for w in _iter_widgets(sections["refugee_protection_uasc_section_01"])}
        self.assertEqual(list(widgets), ["uasc_child_table"])
        table = widgets["uasc_child_table"]
        self.assertEqual(table["widget"], "dialog-table")
        self.assertEqual(table["widget-data-path"], f"{REGISTER_IDS['UASCChild']}.records")
        cols = {c["column-key"]: c for c in table["widget-data-columns"]}
        self.assertEqual(list(cols), ["unaccompanied_separated_status", "child_count"])
        self.assertEqual(
            cols["unaccompanied_separated_status"]["widget-data-source"]["params"]["attribute_id"],
            "UNACCOMPANIED_CHILD",
        )
        self.assertEqual({e.value for e in UnaccompaniedChildEnum}, {"UNACCOMPANIED", "SEPARATED", "NO"})
        child = cols["child_count"]
        self.assertEqual(child["widget"], "number")
        self.assertEqual(child["widget-data-format"], {"numericType": "integer"})
        self.assertEqual(child["widget-data-validation"], {"min": 1})

    def test_record_lifecycle_removed_everywhere(self):
        sections = {sid for sid, _reg, _schema in _parse_section_schemas()}
        self.assertNotIn("refugee_lifecycle_section_01", sections)
        # Each file inserts no lifecycle row and deletes the one earlier seeds created.
        for sql_name, deleted_id in (
            ("g2p_register_ui_tabs.sql", "'refugee_lifecycle_tab'"),
            ("g2p_register_ui_tab_sections.sql", "'b0000000-0000-0000-0000-000000000027'"),
            ("g2p_intake_form_ui_tab_sections.sql", "'e0000000-0000-0000-0000-000000000027'"),
            ("g2p_register_sections.sql", "'refugee_lifecycle_section_01'"),
        ):
            sql = (META_DIR / sql_name).read_text(encoding="utf-8")
            split = sql.upper().index("INSERT INTO")
            self.assertIn(deleted_id, sql[:split], sql_name)
            self.assertNotIn("lifecycle", sql[split:], sql_name)
        rf_cols = {c.name for c in models.G2PRegisterRefugee.__table__.columns}
        for col in ("lifecycle_status", "presence_status", "duplicate_check_result", "last_updated_at", "last_updated_by"):
            self.assertNotIn(col, rf_cols)

    def test_health_labels_drop_washington_group(self):
        sql = (PKG_ROOT / "meta_data" / "registry-configurations" / "registry_languages.sql").read_text(encoding="utf-8")
        domain = json.loads(re.findall(r"'(\{.*?\})'", sql, re.DOTALL)[-1])
        self.assertEqual(domain["refugee_health_disability"], "Health & Disability")
        for key in ("wg_seeing", "wg_hearing", "wg_walking", "wg_remembering", "wg_self_care", "wg_communicating"):
            self.assertNotIn("Washington", domain[key])
        for key in ("child_count", "programme_enrolled", "programme_enrolments", "edit_identity_document", "edit_specific_need"):
            self.assertIn(key, domain)
        for key in ("refugee_lifecycle", "lifecycle_status", "programmes_enrolled"):
            self.assertNotIn(key, domain)

    def test_legacy_registers_removed(self):
        legacy = ("DisplacementHistory", "Relative", "Address", "EducationRecord", "OccupationSkill")
        self.assertEqual(
            set(REGISTER_IDS),
            {"Refugee", "IdentityDocument", "SpecificNeeds", "ProgrammeEnrolment", "UASCChild"},
        )
        for name in legacy:
            self.assertFalse(hasattr(models, f"G2PRegister{name}"), name)
            self.assertFalse(hasattr(schemas, f"G2PRegisterSchema{name}"), name)
            self.assertFalse(hasattr(services, f"G2PRegisterDomainService{name}"), name)
        legacy_ids = [f"a0000000-0000-0000-0000-00000000000{n}" for n in (4, 6, 7, 8, 9)]
        for sql_name in ("g2p_register_definitions.sql", "g2p_register_schemas.sql"):
            sql = (META_DIR / sql_name).read_text(encoding="utf-8")
            split = sql.upper().index("INSERT INTO")
            for reg_id in legacy_ids:
                self.assertIn(reg_id, sql[:split], f"{sql_name} should delete {reg_id}")
                self.assertNotIn(reg_id, sql[split:], f"{sql_name} still inserts {reg_id}")
        section_regs = {reg for _sid, reg, _schema in _parse_section_schemas()}
        self.assertEqual(section_regs, set(REGISTER_IDS.values()))

    def test_id_generator_branches_on_lowercase_refugee(self):
        gen = G2PIdGeneratorService()
        dummy_reg = MagicMock()
        self.assertEqual(gen.generate_prefix_suffix(dummy_reg, "Refugee").prefix, "RF-")
        self.assertEqual(gen.generate_prefix_suffix(dummy_reg, "refugee").prefix, "RF-")
        self.assertEqual(gen.generate_prefix_suffix(dummy_reg, "Address").prefix, "DEFAULT-")


if __name__ == "__main__":
    unittest.main()
