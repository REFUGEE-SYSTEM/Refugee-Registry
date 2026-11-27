# Change Analysis: Refugee Registry Form Updates (`feature/form-updates`)

## 1. Files to Touch per Change
1. **Remove Distribution (Authentication) from intake & detail view**:
   - `refugee-extension/src/openg2p_registry_refugee_extension/meta_data/register-metadata/g2p_register_ui_tabs.sql`: remove `refugee_distribution_auth_tab`, renumber `refugee_consent_tab` (`tab_order = 7`) and `refugee_lifecycle_tab` (`tab_order = 8`), and delete `refugee_distribution_auth_tab` idempotently.
   - `refugee-extension/src/openg2p_registry_refugee_extension/meta_data/register-metadata/g2p_register_ui_tab_sections.sql`: remove `b0000000-0000-0000-0000-000000000025` (`refugee_distribution_auth_tab` -> `refugee_distribution_auth_section_01`).
   - `refugee-extension/src/openg2p_registry_refugee_extension/meta_data/register-metadata/g2p_intake_form_ui_tab_sections.sql`: remove `e0000000-0000-0000-0000-000000000025` (`refugee_distribution_auth_section_01`), keep contiguous `section_order` (`90` -> `80`, `100` -> `90` or `10..90`).
   - `refugee-extension/src/openg2p_registry_refugee_extension/meta_data/register-metadata/g2p_register_sections.sql`: remove `refugee_distribution_auth_section_01` (`rf_rf_auth`).
   - `refugee-extension/src/openg2p_registry_refugee_extension/meta_data/registry-configurations/g2p_registry_languages.sql` & `registry_languages.sql`: remove unused translation keys (`refugee_distribution_auth_tab`, `refugee_distribution_auth`, `auth_result`).
   - `refugee-extension/src/openg2p_registry_refugee_extension/register_domain/models/refugee.py`: keep `auth_result` column and `AuthResultEnum` (mark as not exposed in UI; no DB column dropped).
2. **Preferred Language(s) (`languages_known`) 13-value ISO 639-1 list**:
   - `data/codelists/refugee/language.json` & `scripts/convert_uganda_codelists.py`: replace values with the exact 13 ISO 639-1 uppercase codes (`AR`, `SW`, `HA`, `AM`, `YO`, `OM`, `IG`, `ZU`, `FF`, `LN`, `SO`, `SN`, `MG`), `value_id = value_code`, `sort_order` 1..13.
   - `docker/db-seed/load_sample_data.py`: remap demo `languages_known` to values from the 13.
3. **Country of Origin (`country_of_origin`) 6-value list**:
   - `data/codelists/refugee/country_of_origin.json` & `scripts/convert_uganda_codelists.py`: replace values with the exact 6 codes (`SSD`, `COD`, `SDN`, `ERI`, `SOM`, `OTHER`), `sort_order` 1..6.
   - `docker/db-seed/load_sample_data.py`: remap demo `country_of_origin` values not in the 6 (e.g., `BDI`) to `OTHER`.
4. **Consent Document upload (`consent_document_id`) in Consent & Data Protection**:
   - `refugee-extension/src/openg2p_registry_refugee_extension/register_domain/models/refugee.py`: add `consent_document_id: Mapped[str] = mapped_column(String, nullable=True)` on `G2PRefugee` mixin (shared by `G2PRegisterRefugee`, `G2PRegisterHistoryRefugee`, `G2PIntakeFormRefugee`).
   - `refugee-extension/src/openg2p_registry_refugee_extension/register_domain/schemas/refugee.py`: add `consent_document_id: Optional[str] = None` on `G2PRefugeeSchema`.
   - `refugee-extension/src/openg2p_registry_refugee_extension/meta_data/register-metadata/g2p_register_sections.sql`: add `{"widget": "file", "widget-id": "consent_document_id", "widget-type": "input", "widget-label": "consent_document", "widget-readonly": false, "widget-required": false, "widget-data-path": "a0000000-0000-0000-0000-000000000002.consent_document_id", "widget-data-options": {"accept": ".pdf,image/jpeg,image/png"}}` inside `refugee_consent_section_01` (shared by intake form and detail Consent tab).
   - `refugee-extension/src/openg2p_registry_refugee_extension/photo_support.py`: generalize document sync to handle both `("photo", "record_image_document_id")` and `("consent_document", "consent_document_id")` on intake save, approval, and record read.
   - `refugee-extension/src/openg2p_registry_refugee_extension/meta_data/registry-configurations/g2p_registry_languages.sql` & `registry_languages.sql`: add `"consent_document": "Consent Document"`.
5. **Tests, Smoke Test, Docs, Upgrade**:
   - `refugee-extension/tests/test_metadata_consistency.py`, `scripts/smoke-test.sh`, `README.md`, `docs/DATA_MODEL.md`, `docs/DEMO_SCRIPT.md`, `docs/KNOWN_LIMITATIONS.md`, `docs/standalone/UPGRADE_form-updates.md`, `scripts/upgrade-form-updates.sh`.

## 2. Attribute ID Binding & Sharing Check
- `languages_known` binds to `attribute_id = "LANGUAGE"`. No other field in `g2p_register_sections.sql` uses `LANGUAGE`.
- `country_of_origin` binds to `attribute_id = "COUNTRY_OF_ORIGIN"`. No other field uses `COUNTRY_OF_ORIGIN` (`nationality` uses `NATIONALITY`, address `country` uses `COUNTRY`).
- Therefore `NATIONALITY` and `COUNTRY` remain untouched.

## 3. Document Storage & `"file"` Widget Behaviour
- The UI uploads files to `staff-api` `POST /upload_documents` (`G2PDocumentService.upload_documents`), which validates against `FileValidationProfile` for `DocumentBucket.DOCUMENTS` (`settings.document_upload_allowed_mime_types`, `allowed_extensions`, `max_bytes`) and stores the binary in MinIO, returning a `document_id`.
- `g2p_register_sections.sql` configures `"widget": "file"` with `"widget-data-options": {"accept": "..."}`.
- `photo_support.py` patches `MinioClient.get_url` to re-sign presigned GET URLs with `MINIO_PUBLIC_ENDPOINT` (e.g., `localhost:9100`, never `minio:9000`) and syncs section document labels to the corresponding column on `g2p_intake_form_refugees` and `g2p_register_refugees`.

## 4. Schema & Master Data Seed Behaviour on Existing Databases
- `staff-api` runs SQLAlchemy `create_all` at startup, which **creates missing tables** but does **not** `ALTER TABLE ... ADD COLUMN` on existing tables.
- `docker/mds-seed/load_geo_pack.py` (`seed_codelists`) only performs `INSERT INTO g2p_attribute_values ... ON CONFLICT (attribute_id, value_id) DO UPDATE`, and `docker/mds-seed/entrypoint.sh` only inserts `g2p_list_version_values` `WHERE NOT EXISTS (...)`. Removed codelist values **survive** on an existing database unless explicitly pruned (handled in `scripts/upgrade-form-updates.sh`).

## 5. Impact on `Refugee-PBMS` and `Superset-Dashboard` (Read-Only Grep)
- `auth_result` and `languages_known`: **0 references** in `Refugee-PBMS` and `Superset-Dashboard`.
- `country_of_origin`: read as a plain string column in `Refugee-PBMS` (`register_refugees.py`, `register_refugee.py`) and `Superset-Dashboard` (`provision_dashboards.py`); `OTHER` and the 5 ISO3 codes work without code changes.
