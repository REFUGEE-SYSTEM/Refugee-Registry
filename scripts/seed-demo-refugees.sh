#!/usr/bin/env bash
set -euo pipefail

MODE=""
for arg in "$@"; do
  case "$arg" in
    --dry-run) MODE="dry-run" ;;
    --apply) MODE="apply" ;;
    --help|-h)
      cat <<'EOF'
Usage: ./scripts/seed-demo-refugees.sh [--dry-run | --apply]

Deterministically seeds 95 demo refugee records (RF-DEMO-0001..0095) with coherent
Uganda regions and settlements, bringing total records to 100 while leaving the
5 manually created records untouched.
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
  echo "Specify --dry-run or --apply." >&2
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

if [[ "$MODE" == "dry-run" ]]; then
  python3 scripts/seed_demo_refugees.py --dry-run
  echo ""
  echo "Current DB count:"
  docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U "$PG_USER" -d "$REG_DB" -c \
    "SELECT COUNT(*) AS total_records FROM g2p_register_refugees;"
  exit 0
fi

OUT="$(python3 scripts/seed_demo_refugees.py --emit-sql | docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U "$PG_USER" -d "$REG_DB")"
UPD_CNT="$(printf '%s\n' "$OUT" | awk '/^UPDATE / {sum += $2} END {print sum+0}')"
INS_CNT="$(printf '%s\n' "$OUT" | awk '/^INSERT / {sum += $3} END {print sum+0}')"
echo "Applied demo seed: updated=$UPD_CNT, inserted=$INS_CNT"
docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U "$PG_USER" -d "$REG_DB" -c \
  "SELECT COUNT(*) AS total_records FROM g2p_register_refugees;"
