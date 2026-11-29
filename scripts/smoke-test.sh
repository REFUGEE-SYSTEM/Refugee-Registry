#!/usr/bin/env bash
set -euo pipefail

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
  cat <<'EOF'
Usage: ./scripts/smoke-test.sh

Verifies that every standalone Refugee Registry service is healthy, seeded,
and functional (HTTP health, Keycloak OIDC token for staff, IAM registration,
MDS geo + Uganda codelists, ID Generator allocation, Staff API registers,
Staff UI rendering, and demo data counts when LOAD_SAMPLE_DATA=true).
EOF
  exit 0
fi

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -f .env ]]; then
  echo "[smoke] Missing .env. Run ./scripts/init-env.sh first." >&2
  exit 1
fi

set -a
# shellcheck disable=SC1091
source .env
set +a

pass() { echo "[PASS] $*"; }
fail() { echo "[FAIL] $*" >&2; exit 1; }

check_http() {
  local name="$1" url="$2"
  local code
  code="$(curl -s -o /dev/null -w '%{http_code}' "$url" || true)"
  if [[ "$code" == "200" ]]; then
    pass "$name -> HTTP $code ($url)"
  else
    fail "$name -> HTTP $code ($url)"
  fi
}

check_http "Staff UI" "http://localhost:${REFUGEE_UI_PORT:-3150}/en"
check_http "Staff API /ping" "http://localhost:${REFUGEE_STAFF_API_PORT:-8271}/ping"
check_http "Master Data /ping" "http://localhost:${REFUGEE_MDS_API_PORT:-8249}/ping"
check_http "IAM /ping" "http://localhost:${REFUGEE_IAM_PORT:-8220}/ping"
check_http "AWE /v1/awe/health" "http://localhost:${REFUGEE_AWE_PORT:-8230}/v1/awe/health"
check_http "IDGen /v1/idgenerator/health" "http://localhost:${REFUGEE_IDGEN_PORT:-8240}/v1/idgenerator/health"
check_http "Keycloak OIDC" "http://localhost:${REFUGEE_KEYCLOAK_PORT:-8280}/realms/${REFUGEE_KEYCLOAK_REALM:-refugee}/.well-known/openid-configuration"

# 1. Keycloak OIDC password grant for demo user 'staff'
token_resp="$(curl -s -X POST \
  "http://localhost:${REFUGEE_KEYCLOAK_PORT:-8280}/realms/${REFUGEE_KEYCLOAK_REALM:-refugee}/protocol/openid-connect/token" \
  -d "grant_type=password" \
  -d "client_id=${REFUGEE_KEYCLOAK_CLIENT_ID:-refugee-registry-staff-portal}" \
  -d "username=staff" \
  -d "password=${REFUGEE_DEMO_USER_PASSWORD}")"
staff_token="$(echo "$token_resp" | python3 -c "import sys,json; print(json.load(sys.stdin).get('access_token',''))" 2>/dev/null || true)"
if [[ -n "$staff_token" ]]; then
  pass "Keycloak token issued for 'staff'"
else
  fail "Keycloak token failed for 'staff': $token_resp"
fi

# 2. ID Generator allocation test
rf_id="$(curl -s -X POST "http://localhost:${REFUGEE_IDGEN_PORT:-8240}/v1/idgenerator/refugee/id" | python3 -c "import sys,json; d=json.load(sys.stdin); print((d.get('response') or {}).get('id') or d.get('id',''))" 2>/dev/null || true)"
[[ ${#rf_id} -eq 12 ]] && pass "IDGen refugee ID allocated: $rf_id" || fail "IDGen refugee ID invalid: '$rf_id'"

# 3. DB verification (IAM, MDS, Registry)
docker compose exec -T postgres psql -U "${POSTGRES_USER:-postgres}" -d iam_staff -tAc \
  "SELECT COUNT(*) FROM staff_portal_applications WHERE application_mnemonic = 'refugee-registry-staff-portal'" | grep -qx "1" \
  && pass "IAM registered refugee-registry-staff-portal" || fail "IAM app missing"

geo_cnt="$(docker compose exec -T postgres psql -U "${POSTGRES_USER:-postgres}" -d "${REFUGEE_MASTER_DATA_DB:-refugee_master_data_db}" -tAc "SELECT COUNT(*) FROM g2p_geo_levels")"
[[ "${geo_cnt:-0}" -gt 0 ]] && pass "MDS g2p_geo_levels count=$geo_cnt" || fail "MDS geo levels empty"

hh_reg_cnt="$(docker compose exec -T postgres psql -U "${POSTGRES_USER:-postgres}" -d "${REFUGEE_REGISTRY_DB:-refugee_registry_db}" -tAc "SELECT COUNT(*) FROM g2p_register_definitions WHERE LOWER(register_mnemonic) = 'household'")"
[[ "${hh_reg_cnt:-1}" -eq 0 ]] && pass "No Household register in g2p_register_definitions" || fail "Unexpected Household register count=$hh_reg_cnt"

tab_cnt="$(docker compose exec -T postgres psql -U "${POSTGRES_USER:-postgres}" -d "${REFUGEE_REGISTRY_DB:-refugee_registry_db}" -tAc "SELECT COUNT(*) FROM g2p_register_ui_tabs WHERE is_active = true")"
[[ "${tab_cnt:-0}" -eq 8 ]] && pass "Registry active UI tabs count=$tab_cnt" || fail "Registry UI tabs unexpected: $tab_cnt"

consent_col_cnt="$(docker compose exec -T postgres psql -U "${POSTGRES_USER:-postgres}" -d "${REFUGEE_REGISTRY_DB:-refugee_registry_db}" -tAc "SELECT COUNT(*) FROM information_schema.columns WHERE table_name = 'g2p_register_refugees' AND column_name = 'consent_document_id'")"
[[ "${consent_col_cnt:-0}" -eq 1 ]] && pass "Column consent_document_id exists on g2p_register_refugees" || fail "Missing consent_document_id column"

hh_sec_cnt="$(docker compose exec -T postgres psql -U "${POSTGRES_USER:-postgres}" -d "${REFUGEE_REGISTRY_DB:-refugee_registry_db}" -tAc "SELECT COUNT(*) FROM g2p_register_sections WHERE section_id = 'refugee_household_section_01'")"
[[ "${hh_sec_cnt:-0}" -eq 1 ]] && pass "Section refugee_household_section_01 exists" || fail "Missing refugee_household_section_01"

hh_cols_cnt="$(docker compose exec -T postgres psql -U "${POSTGRES_USER:-postgres}" -d "${REFUGEE_REGISTRY_DB:-refugee_registry_db}" -tAc "SELECT COUNT(*) FROM information_schema.columns WHERE table_name IN ('g2p_register_refugees','g2p_register_history_refugees','g2p_intake_form_refugees') AND column_name IN ('has_household','household_size','number_of_males','number_of_females','number_of_children_under_18','is_head_of_household','relationship_to_head','household_phone','household_address')")"
[[ "${hh_cols_cnt:-0}" -eq 27 ]] && pass "All 9 household columns exist across live, history, and intake tables (27/27)" || fail "Household columns count unexpected: $hh_cols_cnt (expected 27)"

lang_codes="$(curl -s -X POST "http://localhost:${REFUGEE_MDS_API_PORT:-8249}/attributes/get_attribute_values" \
  -H "Authorization: Bearer ${staff_token}" -H "Content-Type: application/json" \
  -d '{"request_header":{"sender_app_mnemonic":"REGISTRY","sender_app_url":"","request_id":"1","request_timestamp":"2026-01-01T00:00:00Z","instance_id":"1"},"request_body":{"request_payload":{"attribute_id":"LANGUAGE"}}}' \
  | python3 -c "import sys,json; d=json.load(sys.stdin); vals=((d.get('response_body') or {}).get('response_payload') or {}).get('attribute_values') or []; print(','.join(v['value_code'] for v in sorted(vals, key=lambda x: x.get('sort_order',0))))" 2>/dev/null || true)"
[[ "$lang_codes" == "AR,SW,HA,AM,YO,OM,IG,ZU,FF,LN,SO,SN,MG" ]] && pass "MDS LANGUAGE values verified (13): $lang_codes" || fail "MDS LANGUAGE values unexpected: '$lang_codes'"

origin_codes="$(curl -s -X POST "http://localhost:${REFUGEE_MDS_API_PORT:-8249}/attributes/get_attribute_values" \
  -H "Authorization: Bearer ${staff_token}" -H "Content-Type: application/json" \
  -d '{"request_header":{"sender_app_mnemonic":"REGISTRY","sender_app_url":"","request_id":"1","request_timestamp":"2026-01-01T00:00:00Z","instance_id":"1"},"request_body":{"request_payload":{"attribute_id":"COUNTRY_OF_ORIGIN"}}}' \
  | python3 -c "import sys,json; d=json.load(sys.stdin); vals=((d.get('response_body') or {}).get('response_payload') or {}).get('attribute_values') or []; print(','.join(v['value_code'] for v in sorted(vals, key=lambda x: x.get('sort_order',0))))" 2>/dev/null || true)"
[[ "$origin_codes" == "SSD,COD,SDN,ERI,SOM,OTHER" ]] && pass "MDS COUNTRY_OF_ORIGIN values verified (6): $origin_codes" || fail "MDS COUNTRY_OF_ORIGIN values unexpected: '$origin_codes'"

hh_rel_codes="$(curl -s -X POST "http://localhost:${REFUGEE_MDS_API_PORT:-8249}/attributes/get_attribute_values" \
  -H "Authorization: Bearer ${staff_token}" -H "Content-Type: application/json" \
  -d '{"request_header":{"sender_app_mnemonic":"REGISTRY","sender_app_url":"","request_id":"1","request_timestamp":"2026-01-01T00:00:00Z","instance_id":"1"},"request_body":{"request_payload":{"attribute_id":"REFUGEE_HOUSEHOLD_RELATIONSHIP"}}}' \
  | python3 -c "import sys,json; d=json.load(sys.stdin); vals=((d.get('response_body') or {}).get('response_payload') or {}).get('attribute_values') or []; print(','.join(v['value_code'] for v in sorted(vals, key=lambda x: x.get('sort_order',0))))" 2>/dev/null || true)"
[[ "$hh_rel_codes" == "SPOUSE,CHILD,PARENT,SIBLING,GRANDPARENT,OTHER_RELATIVE,NON_RELATIVE" ]] && pass "MDS REFUGEE_HOUSEHOLD_RELATIONSHIP values verified (7): $hh_rel_codes" || fail "MDS REFUGEE_HOUSEHOLD_RELATIONSHIP values unexpected: '$hh_rel_codes'"

if [[ "${LOAD_SAMPLE_DATA:-true}" == "true" ]]; then
  rf_cnt="$(docker compose exec -T postgres psql -U "${POSTGRES_USER:-postgres}" -d "${REFUGEE_REGISTRY_DB:-refugee_registry_db}" -tAc "SELECT COUNT(*) FROM g2p_register_refugees")"
  [[ "${rf_cnt:-0}" -ge 25 ]] && pass "Demo refugees count=$rf_cnt" || fail "Demo refugees missing: $rf_cnt"
fi

echo "[smoke] All standalone smoke checks PASSED."
