#!/usr/bin/env bash
set -euo pipefail

MODE=""
for arg in "$@"; do
  case "$arg" in
    --dry-run) MODE="dry-run" ;;
    --yes) MODE="apply" ;;
    --help|-h)
      cat <<'EOF'
Usage: ./scripts/upgrade-current-settlement.sh [--dry-run | --yes]

Upgrades an existing Refugee Registry database in-place for feature/current-settlement:
  1. Creates ref_settlement_location and seeds 150 Uganda region/district/settlement rows.
  2. Adds nullable current_region and current_settlement columns to live, history, and intake refugee tables.
  3. Re-applies updated metadata SQL (g2p_register_sections.sql, registry_languages.sql).
  4. Upserts REFUGEE_REGION (4 values) and REFUGEE_SETTLEMENT (149 values grouped by region)
     in Master Data DB and publishes new versions in g2p_list_versions / g2p_list_version_values.
EOF
      exit 0
      ;;
    *)
      echo "Unknown argument: $arg" >&2
      exit 1
      ;;
  esac
done

if [[ -z "$MODE" ]]; then
  echo "Specify --dry-run to inspect or --yes to apply the upgrade." >&2
  exit 1
fi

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
MDS_DB="${REFUGEE_MASTER_DATA_DB:-refugee_master_data_db}"

psql_reg() {
  docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U "$PG_USER" -d "$REG_DB" "$@"
}

psql_mds() {
  docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U "$PG_USER" -d "$MDS_DB" "$@"
}

if [[ "$MODE" == "dry-run" ]]; then
  echo "[upgrade][dry-run] Checking current state in $REG_DB and $MDS_DB..."
  psql_reg -c "SELECT to_regclass('ref_settlement_location') AS ref_settlement_location;"
  psql_reg -c "SELECT table_name, column_name FROM information_schema.columns WHERE table_name IN ('g2p_register_refugees','g2p_register_history_refugees','g2p_intake_form_refugees') AND column_name IN ('current_region','current_settlement') ORDER BY table_name, column_name;"
  psql_mds -c "SELECT attribute_id, current_version_no FROM g2p_attributes WHERE attribute_id IN ('REFUGEE_REGION','REFUGEE_SETTLEMENT') ORDER BY attribute_id;"
  echo "[upgrade][dry-run] No changes made. Re-run with --yes to apply."
  exit 0
fi

echo "[upgrade] 1/4 Creating and seeding ref_settlement_location..."
python3 - <<'PY' | psql_reg
import sys
sys.path.insert(0, "scripts")
from uganda_locations import build_location_rows

def q(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"

print("BEGIN;")
print("""
CREATE TABLE IF NOT EXISTS ref_settlement_location (
    option_code TEXT NOT NULL,
    option_label TEXT NOT NULL,
    option_type TEXT NOT NULL CHECK (option_type IN ('DISTRICT', 'SETTLEMENT')),
    district TEXT NOT NULL,
    region TEXT NOT NULL CHECK (region IN ('Central', 'Eastern', 'Northern', 'Western')),
    PRIMARY KEY (option_code, district)
);
CREATE INDEX IF NOT EXISTS idx_ref_settlement_location_region ON ref_settlement_location (region);
""")

rows = build_location_rows()
print("DELETE FROM ref_settlement_location;")
print("INSERT INTO ref_settlement_location (option_code, option_label, option_type, district, region) VALUES")
vals = []
for code, label, otype, district, region in rows:
    vals.append(f"  ({q(code)}, {q(label)}, {q(otype)}, {q(district)}, {q(region)})")
print(",\n".join(vals) + ";")
print("COMMIT;")
PY

echo "[upgrade] 2/4 Adding nullable current_region and current_settlement columns (if missing)..."
psql_reg <<'SQL'
DO $$
DECLARE
  tbl text;
BEGIN
  FOREACH tbl IN ARRAY ARRAY['g2p_register_refugees', 'g2p_register_history_refugees', 'g2p_intake_form_refugees']
  LOOP
    IF to_regclass(tbl) IS NOT NULL THEN
      EXECUTE format('ALTER TABLE %I ADD COLUMN IF NOT EXISTS current_region TEXT', tbl);
      EXECUTE format('ALTER TABLE %I ADD COLUMN IF NOT EXISTS current_settlement TEXT', tbl);
    END IF;
  END LOOP;
END $$;
SQL

echo "[upgrade] 3/4 Re-applying updated metadata SQL..."
META_DIR="refugee-extension/src/openg2p_registry_refugee_extension/meta_data"
for sql_file in \
  "$META_DIR/register-metadata/g2p_register_sections.sql" \
  "$META_DIR/registry-configurations/registry_languages.sql"
do
  echo "  -> $sql_file"
  psql_reg < "$sql_file"
done

echo "[upgrade] 4/4 Upserting REFUGEE_REGION and REFUGEE_SETTLEMENT in Master Data DB..."
python3 - <<'PY' | psql_mds
import sys
sys.path.insert(0, "scripts")
from uganda_locations import REGIONS, build_unique_settlement_options

def q(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"

print("BEGIN;")

# 1. REFUGEE_REGION
print("""
INSERT INTO g2p_attributes (attribute_id, attribute_code, attribute_display, is_hierarchical, display_i18n)
VALUES ('REFUGEE_REGION', 'REFUGEE_REGION', 'Current Region', false, '{}'::jsonb)
ON CONFLICT (attribute_id) DO UPDATE SET
  attribute_code = EXCLUDED.attribute_code,
  attribute_display = EXCLUDED.attribute_display,
  is_hierarchical = EXCLUDED.is_hierarchical;

DELETE FROM g2p_attribute_values
WHERE attribute_id = 'REFUGEE_REGION'
  AND value_code NOT IN ('CENTRAL', 'EASTERN', 'NORTHERN', 'WESTERN');

INSERT INTO g2p_attribute_values (value_id, attribute_id, value_code, value_display, sort_order)
VALUES
  ('CENTRAL', 'REFUGEE_REGION', 'CENTRAL', 'Central', 1),
  ('EASTERN', 'REFUGEE_REGION', 'EASTERN', 'Eastern', 2),
  ('NORTHERN', 'REFUGEE_REGION', 'NORTHERN', 'Northern', 3),
  ('WESTERN', 'REFUGEE_REGION', 'WESTERN', 'Western', 4)
ON CONFLICT (attribute_id, value_id) DO UPDATE SET
  value_code = EXCLUDED.value_code,
  value_display = EXCLUDED.value_display,
  sort_order = EXCLUDED.sort_order;
""")

# 2. REFUGEE_SETTLEMENT
opts = build_unique_settlement_options()
codes_sql = ", ".join(q(o[0]) for o in opts)
reg_name_to_code = {name: code for code, name in REGIONS}
print(f"""
INSERT INTO g2p_attributes (attribute_id, attribute_code, attribute_display, is_hierarchical, display_i18n)
VALUES ('REFUGEE_SETTLEMENT', 'REFUGEE_SETTLEMENT', 'Current Settlement', true, '{{}}'::jsonb)
ON CONFLICT (attribute_id) DO UPDATE SET
  attribute_code = EXCLUDED.attribute_code,
  attribute_display = EXCLUDED.attribute_display,
  is_hierarchical = EXCLUDED.is_hierarchical;

DELETE FROM g2p_attribute_values
WHERE attribute_id = 'REFUGEE_SETTLEMENT'
  AND value_code NOT IN ({codes_sql});

INSERT INTO g2p_attribute_values (value_id, attribute_id, value_code, value_display, parent_value_id, sort_order)
VALUES
""")
vals = []
for idx, (code, label, otype, region) in enumerate(opts, start=1):
    parent_code = reg_name_to_code[region]
    vals.append(f"  ({q(code)}, 'REFUGEE_SETTLEMENT', {q(code)}, {q(label)}, {q(parent_code)}, {idx})")
print(",\n".join(vals))
print("""
ON CONFLICT (attribute_id, value_id) DO UPDATE SET
  value_code = EXCLUDED.value_code,
  value_display = EXCLUDED.value_display,
  parent_value_id = EXCLUDED.parent_value_id,
  sort_order = EXCLUDED.sort_order;
""")

# Publish versions if changed
print("""
DO $$
DECLARE
  attr text;
  cur_ver integer;
  next_ver integer;
  mismatch_cnt integer;
BEGIN
  FOREACH attr IN ARRAY ARRAY['REFUGEE_REGION', 'REFUGEE_SETTLEMENT']
  LOOP
    SELECT current_version_no INTO cur_ver FROM g2p_attributes WHERE attribute_id = attr;
    IF cur_ver IS NOT NULL THEN
      SELECT COUNT(*) INTO mismatch_cnt
      FROM (
        SELECT value_id, value_code, value_display AS display, COALESCE(parent_value_id, '') AS parent_code, sort_order
        FROM g2p_attribute_values WHERE attribute_id = attr
        EXCEPT
        SELECT value_id, value_code, display, COALESCE(parent_value_code, '') AS parent_code, sort_order
        FROM g2p_list_version_values WHERE list_id = attr AND version_no = cur_ver
      ) diff1;
      IF mismatch_cnt = 0 THEN
        SELECT COUNT(*) INTO mismatch_cnt
        FROM (
          SELECT value_id, value_code, display, COALESCE(parent_value_code, '') AS parent_code, sort_order
          FROM g2p_list_version_values WHERE list_id = attr AND version_no = cur_ver
          EXCEPT
          SELECT value_id, value_code, value_display AS display, COALESCE(parent_value_id, '') AS parent_code, sort_order
          FROM g2p_attribute_values WHERE attribute_id = attr
        ) diff2;
      END IF;
    ELSE
      mismatch_cnt := 1;
    END IF;

    IF mismatch_cnt > 0 THEN
      SELECT COALESCE(MAX(version_no), 0) + 1 INTO next_ver
      FROM g2p_list_versions WHERE list_id = attr;

      INSERT INTO g2p_list_versions (list_id, version_no, list_code, display, display_i18n, is_hierarchical, status)
      SELECT attribute_id, next_ver, attribute_code, attribute_display,
             COALESCE(display_i18n, display_name_i18n), COALESCE(is_hierarchical, false), 'DRAFT'
      FROM g2p_attributes WHERE attribute_id = attr;

      INSERT INTO g2p_list_version_values (list_id, version_no, value_id, value_code, display, display_i18n, parent_value_code, sort_order, roles, status)
      SELECT av.attribute_id, next_ver, av.value_id, COALESCE(av.value_code, av.value_id), av.value_display,
             COALESCE(av.display_name_i18n, '{}'::jsonb), av.parent_value_id, av.sort_order, av.roles, 'ACTIVE'
      FROM g2p_attribute_values av WHERE av.attribute_id = attr;

      UPDATE g2p_list_versions
      SET status = 'PUBLISHED', effective_from = NOW(), published_at = NOW()
      WHERE list_id = attr AND version_no = next_ver;

      UPDATE g2p_attributes SET current_version_no = next_ver WHERE attribute_id = attr;
    END IF;
  END LOOP;
END $$;

COMMIT;
""")
PY

echo "[upgrade] Current settlement upgrade complete."
