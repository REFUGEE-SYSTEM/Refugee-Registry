#!/usr/bin/env bash
set -euo pipefail

MODE=""
for arg in "$@"; do
  case "$arg" in
    --dry-run) MODE="dry-run" ;;
    --yes) MODE="apply" ;;
    --help|-h)
      cat <<'EOF'
Usage: ./scripts/upgrade-form-updates.sh [--dry-run | --yes]

Upgrades an existing Refugee Registry database in-place for feature/form-updates:
  1. Adds nullable consent_document_id column to live, history, and intake refugee tables.
  2. Re-applies updated metadata SQL (tabs, sections, intake form order, translations).
  3. Remaps legacy country_of_origin and languages_known values on existing records.
  4. Upserts and prunes LANGUAGE (13) and COUNTRY_OF_ORIGIN (6) values in Master Data DB
     (both g2p_attribute_values and g2p_list_version_values).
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
  psql_reg -c "SELECT table_name, column_name FROM information_schema.columns WHERE table_name IN ('g2p_register_refugees','g2p_register_history_refugees','g2p_intake_form_refugees') AND column_name = 'consent_document_id';"
  psql_reg -c "SELECT COUNT(*) AS active_tabs FROM g2p_register_ui_tabs WHERE is_active = true;"
  psql_reg -c "SELECT COUNT(*) AS non_target_origins FROM g2p_register_refugees WHERE country_of_origin IS NOT NULL AND country_of_origin <> '' AND country_of_origin NOT IN ('SSD','COD','SDN','ERI','SOM','OTHER');"
  psql_mds -c "SELECT attribute_id, COUNT(*) FROM g2p_attribute_values WHERE attribute_id IN ('LANGUAGE','COUNTRY_OF_ORIGIN') GROUP BY attribute_id ORDER BY attribute_id;"
  echo "[upgrade][dry-run] No changes made. Re-run with --yes to apply."
  exit 0
fi

echo "[upgrade] 1/4 Adding consent_document_id column (if missing)..."
psql_reg <<'SQL'
ALTER TABLE IF EXISTS g2p_register_refugees ADD COLUMN IF NOT EXISTS consent_document_id VARCHAR;
ALTER TABLE IF EXISTS g2p_register_history_refugees ADD COLUMN IF NOT EXISTS consent_document_id VARCHAR;
ALTER TABLE IF EXISTS g2p_intake_form_refugees ADD COLUMN IF NOT EXISTS consent_document_id VARCHAR;
SQL

echo "[upgrade] 2/4 Re-applying updated metadata SQL..."
META_DIR="refugee-extension/src/openg2p_registry_refugee_extension/meta_data"
for sql_file in \
  "$META_DIR/register-metadata/g2p_register_sections.sql" \
  "$META_DIR/register-metadata/g2p_register_ui_tabs.sql" \
  "$META_DIR/register-metadata/g2p_register_ui_tab_sections.sql" \
  "$META_DIR/register-metadata/g2p_intake_form_ui_tab_sections.sql" \
  "$META_DIR/registry-configurations/registry_languages.sql"
do
  echo "  -> $sql_file"
  psql_reg < "$sql_file"
done

echo "[upgrade] 3/4 Remapping legacy country_of_origin and languages_known values..."
psql_reg <<'SQL'
DO $$
DECLARE
  tbl text;
BEGIN
  FOREACH tbl IN ARRAY ARRAY['g2p_register_refugees', 'g2p_register_history_refugees', 'g2p_intake_form_refugees']
  LOOP
    IF to_regclass(tbl) IS NOT NULL THEN
      EXECUTE format(
        'UPDATE %I SET country_of_origin = ''OTHER''
         WHERE country_of_origin IS NOT NULL
           AND country_of_origin <> ''''
           AND country_of_origin NOT IN (''SSD'',''COD'',''SDN'',''ERI'',''SOM'',''OTHER'')',
        tbl
      );
      EXECUTE format(
        'UPDATE %I SET languages_known = (
           SELECT COALESCE(jsonb_agg(DISTINCT mapped ORDER BY mapped), ''[]''::jsonb) FROM (
             SELECT CASE elem
               WHEN ''JUBA_ARABIC'' THEN ''AR''
               WHEN ''ARABIC'' THEN ''AR''
               WHEN ''KISWAHILI'' THEN ''SW''
               WHEN ''LINGALA'' THEN ''LN''
               WHEN ''SOMALI'' THEN ''SO''
               ELSE elem
             END AS mapped
             FROM jsonb_array_elements_text(languages_known) AS elem
           ) s
           WHERE mapped IN (''AR'',''SW'',''HA'',''AM'',''YO'',''OM'',''IG'',''ZU'',''FF'',''LN'',''SO'',''SN'',''MG'')
         )
         WHERE languages_known IS NOT NULL AND jsonb_typeof(languages_known) = ''array''',
        tbl
      );
    END IF;
  END LOOP;
END $$;
SQL

echo "[upgrade] 4/4 Updating and pruning LANGUAGE & COUNTRY_OF_ORIGIN in Master Data DB..."
psql_mds <<'SQL'
BEGIN;

DELETE FROM g2p_attribute_values
WHERE attribute_id = 'LANGUAGE'
  AND value_code NOT IN ('AR','SW','HA','AM','YO','OM','IG','ZU','FF','LN','SO','SN','MG');

INSERT INTO g2p_attribute_values (value_id, attribute_id, value_code, value_display, sort_order)
VALUES
  ('AR','LANGUAGE','AR','Arabic',1),
  ('SW','LANGUAGE','SW','Swahili',2),
  ('HA','LANGUAGE','HA','Hausa',3),
  ('AM','LANGUAGE','AM','Amharic',4),
  ('YO','LANGUAGE','YO','Yoruba',5),
  ('OM','LANGUAGE','OM','Oromo',6),
  ('IG','LANGUAGE','IG','Igbo',7),
  ('ZU','LANGUAGE','ZU','Zulu',8),
  ('FF','LANGUAGE','FF','Fulani',9),
  ('LN','LANGUAGE','LN','Lingala',10),
  ('SO','LANGUAGE','SO','Somali',11),
  ('SN','LANGUAGE','SN','Shona',12),
  ('MG','LANGUAGE','MG','Malagasy',13)
ON CONFLICT (attribute_id, value_id) DO UPDATE SET
  value_code = EXCLUDED.value_code,
  value_display = EXCLUDED.value_display,
  sort_order = EXCLUDED.sort_order;

DELETE FROM g2p_attribute_values
WHERE attribute_id = 'COUNTRY_OF_ORIGIN'
  AND value_code NOT IN ('SSD','COD','SDN','ERI','SOM','OTHER');

INSERT INTO g2p_attribute_values (value_id, attribute_id, value_code, value_display, sort_order)
VALUES
  ('SSD','COUNTRY_OF_ORIGIN','SSD','South Sudan',1),
  ('COD','COUNTRY_OF_ORIGIN','COD','DR Congo',2),
  ('SDN','COUNTRY_OF_ORIGIN','SDN','Sudan',3),
  ('ERI','COUNTRY_OF_ORIGIN','ERI','Eritrea',4),
  ('SOM','COUNTRY_OF_ORIGIN','SOM','Somalia',5),
  ('OTHER','COUNTRY_OF_ORIGIN','OTHER','Other origins',6)
ON CONFLICT (attribute_id, value_id) DO UPDATE SET
  value_code = EXCLUDED.value_code,
  value_display = EXCLUDED.value_display,
  sort_order = EXCLUDED.sort_order;

DO $$
DECLARE
  attr text;
  cur_ver integer;
  next_ver integer;
  mismatch_cnt integer;
BEGIN
  FOREACH attr IN ARRAY ARRAY['LANGUAGE', 'COUNTRY_OF_ORIGIN']
  LOOP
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
  END LOOP;
END $$;

COMMIT;
SQL

echo "[upgrade] Upgrade complete. Restart staff-api and master-data-api if running with pre-change images/caches."
