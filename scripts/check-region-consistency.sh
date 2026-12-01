#!/usr/bin/env bash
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

MISMATCHES="$(docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U "$PG_USER" -d "$REG_DB" -Atc "
SELECT COUNT(*)
FROM g2p_register_refugees r
LEFT JOIN (
  SELECT DISTINCT option_code, UPPER(region) AS region_code
  FROM ref_settlement_location
) l ON l.option_code = UPPER(r.current_settlement)
WHERE (
  r.current_settlement IS NOT NULL AND BTRIM(r.current_settlement) <> ''
  AND (
    l.option_code IS NULL
    OR r.current_region IS NULL
    OR UPPER(r.current_region) <> l.region_code
  )
) OR (
  r.current_region IS NOT NULL AND BTRIM(r.current_region) <> ''
  AND UPPER(r.current_region) NOT IN ('CENTRAL', 'EASTERN', 'NORTHERN', 'WESTERN')
);
")"

echo "Region/settlement consistency mismatches: $MISMATCHES"
if [[ "$MISMATCHES" -ne 0 ]]; then
  docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U "$PG_USER" -d "$REG_DB" -c "
  SELECT r.functional_record_id, r.current_region, r.current_settlement, l.region_code AS expected_region
  FROM g2p_register_refugees r
  LEFT JOIN (
    SELECT DISTINCT option_code, UPPER(region) AS region_code
    FROM ref_settlement_location
  ) l ON l.option_code = UPPER(r.current_settlement)
  WHERE (
    r.current_settlement IS NOT NULL AND BTRIM(r.current_settlement) <> ''
    AND (l.option_code IS NULL OR r.current_region IS NULL OR UPPER(r.current_region) <> l.region_code)
  ) OR (
    r.current_region IS NOT NULL AND BTRIM(r.current_region) <> ''
    AND UPPER(r.current_region) NOT IN ('CENTRAL', 'EASTERN', 'NORTHERN', 'WESTERN')
  );
  "
  exit 1
fi
