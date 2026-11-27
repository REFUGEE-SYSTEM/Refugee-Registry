# Post-Upgrade Report (`feature/form-updates`)

- **Applied at**: `2026-11-27 16:00 IST`
- **Branch / Commit**: `feature/form-updates` (`0843a97`)
- **Backups**: `~/backups/{refugee_registry_db,refugee_master_data_db,iam_staff,awe}.20261127_155816.sql` and `~/backups/refugee-registry-env.20261127_155816`
- **Rollback Recipe**: [ROLLBACK_form-updates.md](ROLLBACK_form-updates.md)

## 1. BEFORE vs AFTER

| Metric | BEFORE | AFTER |
|---|---|---|
| `g2p_register_refugees` total rows | `27` | `27` |
| `g2p_register_history_refugees` total rows | `18` | `18` |
| `g2p_intake_form_refugees` total rows | `2` | `2` |
| Active UI tabs (`g2p_register_ui_tabs`) | `9` | `8` (`tab_order` 1–8 contiguous) |
| Intake form sections (`g2p_intake_form_ui_tab_sections`) | `10` | `9` (`section_order` 10–90) |
| `consent_document_id` column (live / history / intake) | Absent | Present (`VARCHAR`, nullable; `0` non-null) |
| `LANGUAGE` (`g2p_attribute_values` & active published version) | `12` (`v1`) | `13` (`v2`, `PUBLISHED`) |
| `COUNTRY_OF_ORIGIN` (`g2p_attribute_values` & active published version) | `14` (`v1`) | `6` (`v2`, `PUBLISHED`) |
| Invalid `country_of_origin` / `languages_known` after remap | `4` live origins; legacy languages | `0` across live/history/intake |

## 2. Commands Executed

1. `./scripts/upgrade-form-updates.sh --dry-run`
2. `./scripts/upgrade-form-updates.sh --yes` (run twice; second run confirmed idempotency with `DELETE 0` and `NOTICE: column "consent_document_id" ... already exists, skipping`)
3. `docker compose up -d --build staff-api celery-worker celery-beat`
4. `docker compose restart master-data-api`
5. `./scripts/smoke-test.sh` (all 7 HTTP/OIDC endpoints `HTTP 200`; `staff` password grant returned `invalid_grant` because live Keycloak password differs from `.env`)

## 3. Other Projects

- All 31 containers belonging to `central-*`, `mds-standalone-*`, `refugee-g2p-bridge-*`, `refugee-pbms-*`, `refugee-spar-*`, and `superset-dashboard-*` remained running with unchanged uptimes.
- `Refugee-PBMS` Odoo `/web/login` (`http://localhost:8369/web/login`) returned `HTTP 200` with `0` new worker errors; Superset registry SQL (`country_of_origin` breakdown) returned `SSD=10, COD=8, SOM=5, OTHER=4` (`27` total).
