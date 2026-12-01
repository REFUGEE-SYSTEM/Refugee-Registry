#!/usr/bin/env bash
# Prepared read-only grant script for downstream consumers (dashboard_ro, pbms_reader).
# NOT executed automatically; run manually when ready to expose ref_settlement_location.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

PG_USER="${POSTGRES_USER:-postgres}"
REG_DB="${REFUGEE_REGISTRY_DB:-refugee_registry_db}"

docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U "$PG_USER" -d "$REG_DB" <<'SQL'
GRANT SELECT ON TABLE ref_settlement_location TO dashboard_ro;
GRANT SELECT ON TABLE ref_settlement_location TO pbms_reader;
SQL
