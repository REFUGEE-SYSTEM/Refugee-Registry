# In-Place Upgrade Guide: `feature/form-updates`

This guide describes how to apply the `feature/form-updates` changes to an **existing** Refugee Registry deployment without wiping PostgreSQL volumes.

## What Changes
1. **Schema**: Adds nullable `consent_document_id VARCHAR` to `g2p_register_refugees`, `g2p_register_history_refugees`, and `g2p_intake_form_refugees` (`auth_result` is retained in DB/ORM and not exposed in UI).
2. **Metadata & Translations**:
   - Removes `refugee_distribution_auth_tab` and `refugee_distribution_auth_section_01` (detail view now has 8 contiguous tabs; intake form has 9 sections).
   - Adds `consent_document` (`Consent Document`, `widget: "file"`, `accept: ".pdf,image/jpeg,image/png"`) to `refugee_consent_section_01`.
   - Removes unused `auth_result`, `refugee_distribution_auth_tab`, and `refugee_distribution_auth` translation keys; adds `consent_document`.
3. **Existing Data Remapping**:
   - `country_of_origin` values outside `SSD, COD, SDN, ERI, SOM, OTHER` are mapped to `OTHER`.
   - `languages_known` legacy codes (`JUBA_ARABIC`/`ARABIC` -> `AR`, `KISWAHILI` -> `SW`, `LINGALA` -> `LN`, `SOMALI` -> `SO`) are mapped to the 13 ISO 639-1 codes (`AR, SW, HA, AM, YO, OM, IG, ZU, FF, LN, SO, SN, MG`), and unsupported legacy codes are pruned.
4. **Master Data Codelists**:
   - `LANGUAGE` is updated and pruned to the 13 ISO 639-1 values in both `g2p_attribute_values` and `g2p_list_version_values`.
   - `COUNTRY_OF_ORIGIN` is updated and pruned to the 6 values in both `g2p_attribute_values` and `g2p_list_version_values`.

## Usage

1. Preview what will change (read-only):
   ```bash
   ./scripts/upgrade-form-updates.sh --dry-run
   ```
2. Apply the SQL & codelist upgrade:
   ```bash
   ./scripts/upgrade-form-updates.sh --yes
   ```
3. Rebuild/restart `staff-api`, `celery-worker`, `celery-beat`, and `master-data-api` (when deploying the updated `refugee-extension` Python package):
   ```bash
   docker compose up -d --build staff-api celery-worker celery-beat
   docker compose restart master-data-api
   ```
