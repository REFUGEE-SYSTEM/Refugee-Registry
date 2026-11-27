# Pre-Upgrade Snapshot (`feature/form-updates`)

- **Captured at**: `2026-11-27 15:57 IST`
- **Branch / Commit**: `feature/form-updates` (`0843a97`)
- **Available Resources**: `9.3Gi` RAM available; `31G` free on `/` (`/home`)

## 1. Registry Database Counts (`refugee_registry_db`)

| Metric | BEFORE Value |
|---|---|
| `g2p_register_refugees` rows | `27` |
| `g2p_register_history_refugees` rows | `18` |
| `g2p_intake_form_refugees` rows | `2` |
| Active UI tabs (`g2p_register_ui_tabs`) | `9` |

## 2. Master Data Counts (`refugee_master_data_db`)

| List (`attribute_id` / `list_id`) | Version | Status | `g2p_attribute_values` | `g2p_list_version_values` |
|---|---|---|---|---|
| `LANGUAGE` | `1` | `PUBLISHED` | `12` | `12` |
| `COUNTRY_OF_ORIGIN` | `1` | `PUBLISHED` | `14` | `14` |

## 3. Running Containers (All Projects — 43 Total)

- `refugee-registry-*` (12 containers, up 26–28 hours, all healthy)
- `refugee-pbms-*` (6 containers, up 5–22 hours)
- `refugee-spar-*` (3 containers, up 6 hours)
- `refugee-g2p-bridge-*` (8 containers, up 6 hours)
- `superset-dashboard-*` (2 containers, up 6 hours)
- `mds-standalone-*` (4 containers, up 4 days)
- `central-*` (8 containers, up 5 days)

## 4. Pre-Upgrade Smoke Check

- HTTP/health checks passed for Staff UI (`3150`), Staff API (`8271`), Master Data (`8249`), IAM (`8220`), AWE (`8230`), IDGen (`8240`), Keycloak OIDC (`8280`).
- Keycloak password grant for `staff` using `.env` `REFUGEE_DEMO_USER_PASSWORD` returned `invalid_grant` (live demo user password differs from `.env`).
