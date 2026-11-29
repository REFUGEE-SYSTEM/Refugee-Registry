# Phase 0 Analysis: Household Details Section (Part A)

Branch: `feature/household-section` (branched from `feature/form-updates`, commit `c462935`).

## 1. Conditional Field Visibility & Radio Widgets
- **Yes/No radio widget**: Supported natively in `g2p_register_sections.sql` via:
  `"widget": "boolean"`, `"widget-data-format": {"allowUnset": false, "booleanControlType": "radio", "booleanRepresentation": "yes-no"}` (same pattern as `is_birth_date_estimated`).
- **Conditional visibility & requirement**: Supported natively by `@openg2p/registry-widgets` in `staff-ui` (`/app/.next/server/chunks/5885.js`, functions `bT`, `bU`, `bV`):
  - `widget-data-options.actions` accepts `{"action": "show"|"hide"|"require"|"enable"|"disable", "condition": {"field": "<widget-id>", "operator": "equals"|"notEquals"|..., "value": ...}}`.
  - Note from `bV`: `bV` iterates `actions` and overwrites `visible` on each `show`/`hide` action rather than AND-ing multiple `show` conditions. Therefore:
    - Fields shown when `has_household == true` use `{"action": "show", "condition": {"field": "has_household", "operator": "equals", "value": true}}` and `{"action": "require", ...}` where required.
    - `relationship_to_head` (shown only when `has_household == true` AND `is_head_of_household == false`) uses `{"action": "show", "condition": {"field": "is_head_of_household", "operator": "equals", "value": false}}` (safe because `is_head_of_household` is `NULL`/cleared whenever `has_household` is not `true`, and server-side validation clears all household fields when `has_household` is `false` or `None`).

## 2. Master Data List Loading
- New list `REFUGEE_HOUSEHOLD_RELATIONSHIP` (`SPOUSE`, `CHILD`, `PARENT`, `SIBLING`, `GRANDPARENT`, `OTHER_RELATIVE`, `NON_RELATIVE`; `value_id = value_code` uppercase; display names: `Spouse`, `Child`, `Parent`, `Sibling`, `Grandparent`, `Other relative`, `Non-relative`).
- Loaded into `refugee_master_data_db` (`g2p_attributes`, `g2p_attribute_values`, `g2p_list_versions`, `g2p_list_version_values`) via `data/codelists/refugee/household_relationship.json` (fresh seed) and `scripts/upgrade-household-section.sh` (in-place upgrade as a new `PUBLISHED` version).

## 3. Database Columns & Downstream Impact Check
- 9 new nullable columns on `G2PRefugee` mixin (`g2p_register_refugees`, `g2p_register_history_refugees`, `g2p_intake_form_refugees`):
  `has_household` (Boolean), `household_size` (Integer), `number_of_males` (Integer), `number_of_females` (Integer), `number_of_children_under_18` (Integer), `is_head_of_household` (Boolean), `relationship_to_head` (String), `household_phone` (String), `household_address` (String).
- **Impact check**:
  - `Superset-Dashboard/scripts/provision_dashboards.py` queries explicit columns on `g2p_register_refugees` (no `SELECT *`).
  - `Refugee-PBMS/odoo-addons/g2p_registry_type_refugee/models/register_refugees.py` maps explicit Odoo fields on `g2p_register_refugees`.
  - No breaking impact.

## 4. Exact Phase 3 Deployment Commands (Part A)
1. Backup `refugee_registry_db` and `refugee_master_data_db` to `~/backups`.
2. `./scripts/upgrade-household-section.sh --dry-run`
3. `./scripts/upgrade-household-section.sh --yes` (twice for idempotency).
4. `docker compose build staff-api celery-worker celery-beat && docker compose up -d --no-deps --force-recreate staff-api celery-worker celery-beat`
5. `docker compose restart master-data-api staff-ui`
6. Expected downtime: ~15–30 seconds for `staff-api`/`celery-*` recreate and `master-data-api`/`staff-ui` restart.
