# Refugee Registry (OpenG2P Domain Extension)

A domain registry for individual refugee registration and case management, built as an extension of the **OpenG2P Registry Platform** (`openg2p-registry-core`). It models the individual non-biometric Mandatory attributes of the Uganda Refugee Data Attributes specification (plus a photo upload in Personal Identity and a Consent Document upload in Consent & Data Protection) across an 8-tab Staff Portal UI.

---

## Registers & ID Prefixes

| Register | Purpose | Parent | Functional ID Prefix | Fixed UUID |
|---|---|---|---|---|
| `Refugee` | `REGISTER` | — | `RF-` (12-digit) | `a0000000-0000-0000-0000-000000000002` |
| `IdentityDocument` | `TABLE` | `Refugee` | — | `a0000000-0000-0000-0000-000000000003` |
| `SpecificNeeds` | `TABLE` | `Refugee` | — | `a0000000-0000-0000-0000-000000000005` |
| `DisplacementHistory` | `TABLE` | `Refugee` | — | `a0000000-0000-0000-0000-000000000004` |
| `Relative` | `TABLE` | `Refugee` | — | `a0000000-0000-0000-0000-000000000006` |
| `Address` | `TABLE` | `Refugee` | — | `a0000000-0000-0000-0000-000000000007` |
| `EducationRecord` | `TABLE` | `Refugee` | — | `a0000000-0000-0000-0000-000000000008` |
| `OccupationSkill` | `TABLE` | `Refugee` | — | `a0000000-0000-0000-0000-000000000009` |

*(Only `Refugee`, `IdentityDocument`, and `SpecificNeeds` are active in the UI; the remaining 5 legacy sub-registers are preserved in PostgreSQL and hidden from the UI.)*

---

## Architecture & Prerequisites

- **Pinned Platform Version (`RP_VERSION`)**: `0.0.0-develop.716` (configured in `docker/*/Dockerfile` and `.env.example`).
- **Measured Footprint & Startup**:
  - **Cold-start time-to-ready** (`./scripts/up.sh` including image build, healthchecks, and all bootstrap/seed jobs): **~106.5 s** (~1.8 min, with base images cached).
  - **Total steady-state memory** (`docker stats --no-stream` across all 12 running containers): **~3.0 GiB** (`3,059 MiB`; largest consumers: `celery-worker` `654.9 MiB`, `keycloak` `642.7 MiB`, `celery-beat` `518.8 MiB`, `staff-api` `445.4 MiB`, `master-data-api` `199.0 MiB`, `iam-staff-api` `161.7 MiB`, `awe` `149.2 MiB`, `postgres` `118.5 MiB`, `id-generator` `57.8 MiB`, `minio` `57.0 MiB`, `staff-ui` `49.6 MiB`, `redis` `4.0 MiB`).
- **Standalone Stack**: Self-contained root `docker-compose.yml` runs PostgreSQL, Redis, MinIO, Keycloak (realm `refugee`), IAM Staff Portal API, AWE, ID Generator, Master Data API, Refugee Staff API, Celery Worker & Beat, and Staff UI — with zero dependency on external workspaces. (Optional migration notes: [docs/migration-from-developer-stack.md](docs/migration-from-developer-stack.md).)
- See [docs/standalone/ARCHITECTURE.md](docs/standalone/ARCHITECTURE.md), [docs/standalone/DEPENDENCY_AUDIT.md](docs/standalone/DEPENDENCY_AUDIT.md), and [docs/standalone/TROUBLESHOOTING.md](docs/standalone/TROUBLESHOOTING.md) for details.

---

## Quick Start (Standalone)

Requires only **Docker** (with Compose v2) and **git**.

1. **Generate `.env` with random secrets**:
   ```bash
   ./scripts/init-env.sh
   ```
2. **Start, bootstrap, and seed the full stack** (set `LOAD_SAMPLE_DATA=false` in `.env` to skip demo records):
   ```bash
   ./scripts/up.sh
   ```
3. **Verify everything is healthy**:
   ```bash
   ./scripts/smoke-test.sh
   ```
   - Staff Portal UI: `http://localhost:3150/en` (demo login: `staff`, password in `.env` `REFUGEE_DEMO_USER_PASSWORD`)
   - Staff API OpenAPI: `http://localhost:8271/docs`
   - Master Data API OpenAPI: `http://localhost:8249/docs`
   - Keycloak Admin: `http://localhost:8280`
4. **Stop or reset**:
   - `./scripts/down.sh` — stop containers (keeps data volumes)
   - `./scripts/reset.sh --yes` — wipe volumes and re-seed from scratch
   - `./scripts/status.sh` / `./scripts/logs.sh [service]` — inspect status and logs
   - **Local demo only** users: `staff` (registrar), `alex.carter` (approver), `nina.patel` (registrar).
5. **PBMS Programme Sync (`program-sync`)**:
   - Starts automatically with `./scripts/up.sh` (no manual config or script needed).
   - Polls `REFUGEE_PBMS` (`http://host.docker.internal:8350/programs` by default) every 5 seconds and syncs active programs into the Registry `PROGRAMME` dropdown (`g2p_attribute_values`).
   - After pulling updates in both repos, run `./scripts/up.sh` in `REFUGEE_PBMS` and `Refugee-Registry` to rebuild and start.

---

## Data Model & Codelists

- **Tab-by-Tab Data Model**: See [docs/DATA_MODEL.md](docs/DATA_MODEL.md) (9 Refugee category tabs).
- **Codelists**: 23 JSON codelists in [data/codelists/refugee/](data/codelists/refugee/). Regenerate via:
  ```bash
  python3 scripts/convert_uganda_codelists.py
  ```

---

## Tests and Continuous Integration

Run the focused Python extension checks locally:

```bash
python3 -m compileall -q refugee-extension/src
bash -n scripts/*.sh
```

The GitHub Actions workflow at [`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs:

- **Python validation** on pushes and pull requests targeting `develop`: builds/installs the extension package, compiles its source, checks shell-script syntax, and validates the Compose configuration.
- **Platform-aware extension tests**: runs the metadata/model consistency test suite inside the built `staff-api` container. This is intentional because the extension imports `openg2p_registry_core`, which is supplied by the pinned OpenG2P Registry Platform runtime image rather than declared as a standalone PyPI dependency.
- **Standalone integration**: builds and starts the complete Docker Compose environment, runs the metadata/model consistency tests and repository end-to-end smoke checks (service health, Keycloak authentication, ID generation, database metadata, codelists, and demo records), and uploads diagnostic logs if the job fails.
- **Manual and scheduled runs**: supports `workflow_dispatch` and a weekly scheduled integration run.

The integration job requires a GitHub-hosted Ubuntu runner with Docker Compose and enough time/resources for the full stack. It uses generated test credentials and removes its Compose containers and volumes after each run. It does not deploy to any environment.

---

## Known Limitations & Roadmap

- See [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) for demo scope notes (biometrics `C01`/`C02`/`C05` out of scope, read-only security screening, plain consent fields, illustrative settlement/site lists).
- **Roadmap**: Helm chart packaging, cross-repository compatibility and integration checks, biometric integration, Consent Manager / `data_scopes.json` enforcement, and Superset reporting views.

---

## Licence & Attribution

- Licensed under the **Mozilla Public License Version 2.0 (MPL-2.0)** — see [LICENSE](LICENSE).
- Built on the **OpenG2P Registry Platform**.
- Demo codelists under `data/codelists/refugee/` are illustrative and aligned to the Uganda demo model; they are **not** official UNHCR-approved reference tables.

- **Household Details**: Individual-level `Household Details` section (`refugee_household_section_01`) with conditional visibility (`has_household`, `is_head_of_household`), server-side validation, and Master Data list `REFUGEE_HOUSEHOLD_RELATIONSHIP` (in-place DB upgrade via `scripts/upgrade-household-section.sh`).
