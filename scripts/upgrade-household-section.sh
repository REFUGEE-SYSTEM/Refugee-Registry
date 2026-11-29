#!/usr/bin/env bash
set -euo pipefail

MODE=""
for arg in "$@"; do
  case "$arg" in
    --dry-run) MODE="dry-run" ;;
    --yes) MODE="apply" ;;
    --help|-h)
      cat <<'EOF'
Usage: ./scripts/upgrade-household-section.sh [--dry-run | --yes]

Upgrades an existing Refugee Registry database in-place for feature/household-section:
  1. Adds 9 nullable household columns to live, history, and intake refugee tables.
  2. Re-applies updated metadata SQL (sections, intake/detail tab-sections, translations).
  3. Upserts REFUGEE_HOUSEHOLD_RELATIONSHIP (7 values) in Master Data DB and publishes
     a new version in g2p_list_versions / g2p_list_version_values if needed.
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
  psql_reg -c "SELECT table_name, COUNT(*) AS existing_hh_cols FROM information_schema.columns WHERE table_name IN ('g2p_register_refugees','g2p_register_history_refugees','g2p_intake_form_refugees') AND column_name IN ('has_household','household_size','number_of_males','number_of_females','number_of_children_under_18','is_head_of_household','relationship_to_head','household_phone','household_address') GROUP BY table_name ORDER BY table_name;"
  psql_reg -c "SELECT section_id FROM g2p_register_sections WHERE section_id = 'refugee_household_section_01';"
  psql_mds -c "SELECT attribute_id, current_version_no FROM g2p_attributes WHERE attribute_id = 'REFUGEE_HOUSEHOLD_RELATIONSHIP';"
  psql_mds -c "SELECT COUNT(*) AS hh_rel_values FROM g2p_attribute_values WHERE attribute_id = 'REFUGEE_HOUSEHOLD_RELATIONSHIP';"
  echo "[upgrade][dry-run] No changes made. Re-run with --yes to apply."
  exit 0
fi

echo "[upgrade] 1/3 Adding nullable household columns (if missing)..."
psql_reg <<'SQL'
DO $$
DECLARE
  tbl text;
BEGIN
  FOREACH tbl IN ARRAY ARRAY['g2p_register_refugees', 'g2p_register_history_refugees', 'g2p_intake_form_refugees']
  LOOP
    IF to_regclass(tbl) IS NOT NULL THEN
      EXECUTE format('ALTER TABLE %I ADD COLUMN IF NOT EXISTS has_household BOOLEAN', tbl);
      EXECUTE format('ALTER TABLE %I ADD COLUMN IF NOT EXISTS household_size INTEGER', tbl);
      EXECUTE format('ALTER TABLE %I ADD COLUMN IF NOT EXISTS number_of_males INTEGER', tbl);
      EXECUTE format('ALTER TABLE %I ADD COLUMN IF NOT EXISTS number_of_females INTEGER', tbl);
      EXECUTE format('ALTER TABLE %I ADD COLUMN IF NOT EXISTS number_of_children_under_18 INTEGER', tbl);
      EXECUTE format('ALTER TABLE %I ADD COLUMN IF NOT EXISTS is_head_of_household BOOLEAN', tbl);
      EXECUTE format('ALTER TABLE %I ADD COLUMN IF NOT EXISTS relationship_to_head VARCHAR', tbl);
      EXECUTE format('ALTER TABLE %I ADD COLUMN IF NOT EXISTS household_phone VARCHAR', tbl);
      EXECUTE format('ALTER TABLE %I ADD COLUMN IF NOT EXISTS household_address VARCHAR', tbl);
    END IF;
  END LOOP;
END $$;
SQL

echo "[upgrade] 2/3 Re-applying updated metadata SQL..."
META_DIR="refugee-extension/src/openg2p_registry_refugee_extension/meta_data"
for sql_file in \
  "$META_DIR/register-metadata/g2p_register_sections.sql" \
  "$META_DIR/register-metadata/g2p_register_ui_tab_sections.sql" \
  "$META_DIR/register-metadata/g2p_intake_form_ui_tab_sections.sql" \
  "$META_DIR/registry-configurations/registry_languages.sql"
do
  echo "  -> $sql_file"
  psql_reg < "$sql_file"
done

echo "[upgrade] 3/3 Upserting REFUGEE_HOUSEHOLD_RELATIONSHIP in Master Data DB..."
psql_mds <<'SQL'
BEGIN;

INSERT INTO g2p_attributes (attribute_id, attribute_code, attribute_display, is_hierarchical, display_i18n)
VALUES (
  'REFUGEE_HOUSEHOLD_RELATIONSHIP',
  'REFUGEE_HOUSEHOLD_RELATIONSHIP',
  'Relationship to Head of Household',
  false,
  '{}'::jsonb
)
ON CONFLICT (attribute_id) DO UPDATE SET
  attribute_code = EXCLUDED.attribute_code,
  attribute_display = EXCLUDED.attribute_display,
  is_hierarchical = EXCLUDED.is_hierarchical;

DELETE FROM g2p_attribute_values
WHERE attribute_id = 'REFUGEE_HOUSEHOLD_RELATIONSHIP'
  AND value_code NOT IN ('SPOUSE','CHILD','PARENT','SIBLING','GRANDPARENT','OTHER_RELATIVE','NON_RELATIVE');

INSERT INTO g2p_attribute_values (value_id, attribute_id, value_code, value_display, sort_order)
VALUES
  ('SPOUSE','REFUGEE_HOUSEHOLD_RELATIONSHIP','SPOUSE','Spouse',1),
  ('CHILD','REFUGEE_HOUSEHOLD_RELATIONSHIP','CHILD','Child',2),
  ('PARENT','REFUGEE_HOUSEHOLD_RELATIONSHIP','PARENT','Parent',3),
  ('SIBLING','REFUGEE_HOUSEHOLD_RELATIONSHIP','SIBLING','Sibling',4),
  ('GRANDPARENT','REFUGEE_HOUSEHOLD_RELATIONSHIP','GRANDPARENT','Grandparent',5),
  ('OTHER_RELATIVE','REFUGEE_HOUSEHOLD_RELATIONSHIP','OTHER_RELATIVE','Other relative',6),
  ('NON_RELATIVE','REFUGEE_HOUSEHOLD_RELATIONSHIP','NON_RELATIVE','Non-relative',7)
ON CONFLICT (attribute_id, value_id) DO UPDATE SET
  value_code = EXCLUDED.value_code,
  value_display = EXCLUDED.value_display,
  sort_order = EXCLUDED.sort_order;

DO $$
DECLARE
  attr text := 'REFUGEE_HOUSEHOLD_RELATIONSHIP';
  cur_ver integer;
  next_ver integer;
  mismatch_cnt integer;
BEGIN
  SELECT current_version_no INTO cur_ver FROM g2p_attributes WHERE attribute_id = attr;
  IF cur_ver IS NOT NULL THEN
    SELECT COUNT(*) INTO mismatch_cnt
    FROM (
      SELECT value_id, value_code, value_display AS display, sort_order
      FROM g2p_attribute_values WHERE attribute_id = attr
      EXCEPT
      SELECT value_id, value_code, display, sort_order
      FROM g2p_list_version_values WHERE list_id = attr AND version_no = cur_ver
    ) diff1;
    IF mismatch_cnt = 0 THEN
      SELECT COUNT(*) INTO mismatch_cnt
      FROM (
        SELECT value_id, value_code, display, sort_order
        FROM g2p_list_version_values WHERE list_id = attr AND version_no = cur_ver
        EXCEPT
        SELECT value_id, value_code, value_display AS display, sort_order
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
END $$;

COMMIT;
SQL

echo "[upgrade] Household section upgrade complete."
