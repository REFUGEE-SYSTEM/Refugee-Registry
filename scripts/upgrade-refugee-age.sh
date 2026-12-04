#!/usr/bin/env bash
set -euo pipefail

MODE=""
for arg in "$@"; do
  case "$arg" in
    --dry-run) MODE="dry-run" ;;
    --yes) MODE="apply" ;;
    --help|-h)
      cat <<'EOF'
Usage: ./scripts/upgrade-refugee-age.sh [--dry-run | --yes]

Adds and refreshes the stored refugee age (full years, derived from birth_date):
  1. Adds a nullable integer "age" column to the live, history and intake refugee tables
     (if missing).
  2. Recalculates age from birth_date on the live and intake tables. History rows are only
     filled where age is still empty, so past versions keep the age they had.

New saves set age automatically. Ages go out of date as birthdays pass, so re-run this
script with --yes regularly (for example from a daily cron job) to keep them current.
It is safe to run any number of times.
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

psql_reg() {
  docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U "$PG_USER" -d "$REG_DB" "$@"
}

if [[ "$MODE" == "dry-run" ]]; then
  echo "[age][dry-run] Checking current state in $REG_DB..."
  psql_reg -c "SELECT table_name, column_name FROM information_schema.columns WHERE table_name IN ('g2p_register_refugees','g2p_register_history_refugees','g2p_intake_form_refugees') AND column_name = 'age' ORDER BY table_name;"
  echo "[age][dry-run] No changes made. Re-run with --yes to apply."
  exit 0
fi

echo "[age] 1/2 Adding nullable age column (if missing)..."
psql_reg <<'SQL'
DO $$
DECLARE
  tbl text;
BEGIN
  FOREACH tbl IN ARRAY ARRAY['g2p_register_refugees', 'g2p_register_history_refugees', 'g2p_intake_form_refugees']
  LOOP
    IF to_regclass(tbl) IS NOT NULL THEN
      EXECUTE format('ALTER TABLE %I ADD COLUMN IF NOT EXISTS age INTEGER', tbl);
    END IF;
  END LOOP;
END $$;
SQL

echo "[age] 2/2 Recalculating age from birth_date..."
psql_reg <<'SQL'
DO $$
DECLARE
  tbl text;
  n integer;
BEGIN
  FOREACH tbl IN ARRAY ARRAY['g2p_register_refugees', 'g2p_intake_form_refugees']
  LOOP
    IF to_regclass(tbl) IS NOT NULL THEN
      EXECUTE format(
        'UPDATE %I SET age = CASE WHEN birth_date IS NULL OR birth_date > CURRENT_DATE THEN NULL
                                  ELSE date_part(''year'', age(CURRENT_DATE, birth_date))::int END
          WHERE age IS DISTINCT FROM CASE WHEN birth_date IS NULL OR birth_date > CURRENT_DATE THEN NULL
                                          ELSE date_part(''year'', age(CURRENT_DATE, birth_date))::int END',
        tbl);
      GET DIAGNOSTICS n = ROW_COUNT;
      RAISE NOTICE '% rows updated in %', n, tbl;
    END IF;
  END LOOP;
  IF to_regclass('g2p_register_history_refugees') IS NOT NULL THEN
    UPDATE g2p_register_history_refugees
       SET age = date_part('year', age(CURRENT_DATE, birth_date))::int
     WHERE age IS NULL AND birth_date IS NOT NULL AND birth_date <= CURRENT_DATE;
    GET DIAGNOSTICS n = ROW_COUNT;
    RAISE NOTICE '% rows filled in g2p_register_history_refugees', n;
  END IF;
END $$;
SQL

echo "[age] Refugee age upgrade complete."
