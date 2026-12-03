#!/usr/bin/env python3
"""Deterministic generator for 95 demo refugee records (RF-DEMO-0001..0095).

- RF-DEMO-0001..0025: existing records; only updates current_region & current_settlement
  when they differ.
- RF-DEMO-0026..0095: 70 new coherent fictional refugee records inserted idempotently,
  each with its Targeting & Eligibility rows in the ProgrammeEnrolment register.
- Manual records are never touched.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import random
import sys
import uuid
from collections import Counter

from uganda_locations import REGIONS, build_unique_settlement_options

_REGION_NAME_TO_CODE = {name: code for code, name in REGIONS}
SETTLEMENT_TO_REGION = {
    code: _REGION_NAME_TO_CODE[region]
    for code, _label, _otype, region in build_unique_settlement_options()
}

DEMO_TAG = "DEMO_SEED_V2"
SEEDER = "demo_seeder"
NOW_TS = "2025-02-15T10:00:00Z"

# 95 assignments: 80 in the 5 primary settlements, 15 across other districts/regions
SETTLEMENT_PLAN: list[tuple[str, int]] = [
    ("NAKIVALE", 22),
    ("BIDI_BIDI", 19),
    ("ADJUMANI", 15),
    ("RHINO_CAMP", 13),
    ("KIRYANDONGO", 11),
    ("KAMPALA", 3),
    ("WAKISO", 2),
    ("MUKONO", 1),
    ("JINJA", 2),
    ("MBALE", 2),
    ("SOROTI", 1),
    ("HOIMA", 1),
    ("KYEGEGWA", 1),
    ("ARUA_CITY", 1),
    ("OBONGI", 1),
]

PROFILES_BY_ORIGIN = [
    ("SSD", "SSD", ["AR", "SW"], ["Juba", "Yei", "Torit", "Malakal", "Wau"]),
    ("COD", "COD", ["SW", "LN"], ["Goma", "Bukavu", "Bunia", "Beni", "Uvira"]),
    ("SOM", "SOM", ["SO", "AR"], ["Mogadishu", "Kismayo", "Baidoa", "Hargeisa"]),
    ("ERI", "ERI", ["AR", "AM"], ["Asmara", "Keren", "Massawa"]),
    ("SDN", "SDN", ["AR"], ["Khartoum", "Nyala", "El Fasher", "Port Sudan"]),
    ("OTHER", "BDI", ["SW"], ["Bujumbura", "Gitega", "Ngozi"]),
    ("OTHER", "RWA", ["SW"], ["Kigali", "Gisenyi", "Huye"]),
]

GIVEN_MALE = [
    "Deng", "Emmanuel", "Joseph", "Abdi", "Hassan", "Jean", "Patrick",
    "Samuel", "Yusuf", "Ibrahim", "Moses", "Daniel", "Omar", "David",
    "Peter", "Simon", "Dawit", "Bereket", "Tariq", "Kofi",
]
GIVEN_FEMALE = [
    "Amina", "Grace", "Mary", "Halima", "Fatuma", "Chantal", "Esperance",
    "Sarah", "Nadia", "Zainab", "Esther", "Rebecca", "Faduma", "beatrice",
    "Miriam", "Rahel", "Selam", "Khadija", "claire", "Joyce",
]
SURNAMES = [
    "Garang", "Mabior", "Kabila", "Mukendi", "Farah", "Mohamed", "Tesfay",
    "Gebre", "Osman", "Suliman", "Nkurunziza", "Habimana", "Lado", "Wani",
    "Kagame", "Bakari", "Oromo", "Duku", "Ndayisaba", "Kassim",
]


def _uid(key: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"refugee-demo:{key}"))


def _enrolment_uid(refugee_id: str, programme: str) -> str:
    """Same id the refugee-extension startup migration gives a copied enrolment."""
    digest = hashlib.md5(f"{refugee_id}|programme-enrolment|{programme}".encode()).hexdigest()
    return str(uuid.UUID(digest))


def programmes_for(idx: int) -> list[str]:
    """Valid PROGRAMME codes: two programmes for even records, one for odd."""
    return ["WFP_GFA", "HEALTH_REFERRAL"] if idx % 2 == 0 else ["UNHCR_CBI"]


def build_enrolment_rows(idx: int, refugee: dict[str, object]) -> list[dict[str, object]]:
    rows = []
    for prog in programmes_for(idx):
        rows.append(
            {
                "internal_record_id": _enrolment_uid(str(refugee["internal_record_id"]), prog),
                "link_internal_record_id": refugee["internal_record_id"],
                "record_name": prog,
                "record_status": "ACTIVE",
                "record_status_reason": DEMO_TAG,
                "created_by": SEEDER,
                "created_at": NOW_TS,
                "last_approved_by": SEEDER,
                "last_approved_at": NOW_TS,
                "search_text": f"{prog} {DEMO_TAG}",
                "programme": prog,
                # Registration date (refugee informed_consent_date is the same date).
                "enrolment_date": refugee["informed_consent_date"],
            }
        )
    return rows


def _q(val: object) -> str:
    if val is None:
        return "NULL"
    if isinstance(val, bool):
        return "TRUE" if val else "FALSE"
    if isinstance(val, int):
        return str(val)
    if isinstance(val, list):
        return "'" + json.dumps(val).replace("'", "''") + "'::jsonb"
    return "'" + str(val).replace("'", "''") + "'"


def build_assignment_list() -> list[tuple[str, str, str]]:
    """Return 95 (func_id, region_code, settlement_code) tuples deterministically."""
    rng = random.Random(20250215)
    pool: list[str] = []
    for code, count in SETTLEMENT_PLAN:
        pool.extend([code] * count)
    assert len(pool) == 95
    rng.shuffle(pool)
    out: list[tuple[str, str, str]] = []
    for i, settle in enumerate(pool, start=1):
        func_id = f"RF-DEMO-{i:04d}"
        reg = SETTLEMENT_TO_REGION[settle]
        out.append((func_id, reg, settle))
    return out


def build_new_record(idx: int, func_id: str, reg: str, settle: str, rng: random.Random) -> dict[str, object]:
    gender = "MALE" if idx % 2 == 0 else "FEMALE"
    if gender == "MALE":
        given = GIVEN_MALE[idx % len(GIVEN_MALE)].title()
    else:
        given = GIVEN_FEMALE[idx % len(GIVEN_FEMALE)].title()
    surname = SURNAMES[(idx * 3 + rng.randint(0, 5)) % len(SURNAMES)].title()

    origin, nat, langs, pobs = PROFILES_BY_ORIGIN[idx % len(PROFILES_BY_ORIGIN)]
    pob = pobs[idx % len(pobs)]

    age_years = 18 + (idx * 7) % 50
    dob_dt = dt.date(2025, 1, 1) - dt.timedelta(days=age_years * 365 + (idx * 19) % 300)
    arrival_dt = dt.date(2021, 1, 15) + dt.timedelta(days=(idx * 31) % 1400)
    reg_dt = arrival_dt + dt.timedelta(days=14)
    rsd_dt = arrival_dt + dt.timedelta(days=7)

    legal = (
        "RECOGNISED_REFUGEE"
        if idx % 4 != 0
        else ("ASYLUM_SEEKER_LODGED" if idx % 8 == 0 else "ASYLUM_SEEKER_PENDING_INTERVIEW")
    )
    marital = ["SINGLE", "MARRIED", "MARRIED", "WIDOWED", "DIVORCED"][idx % 5]
    has_hh = idx % 5 != 0
    if has_hh:
        hh_size = 2 + (idx % 6)
        hh_males = max(1, hh_size // 2)
        hh_females = hh_size - hh_males
        hh_children = max(0, hh_size - 2)
        is_head = idx % 2 == 0
        rel_head = None if is_head else ("SPOUSE" if idx % 3 == 0 else "CHILD")
        hh_phone = f"+25677{2000000 + idx:07d}"
        hh_addr = f"{settle.replace('_', ' ').title()} Zone {(idx % 5) + 1}"
    else:
        hh_size = hh_males = hh_females = hh_children = is_head = rel_head = hh_phone = hh_addr = None

    rec_name = f"{given} {surname}"
    search_txt = (
        f"{func_id} {given} {surname} {gender} {origin} {nat} {legal} "
        f"{' '.join(langs)} {pob} {reg} {settle} {DEMO_TAG}"
    )

    return {
        "internal_record_id": _uid(func_id),
        "functional_record_id": func_id,
        "record_name": rec_name,
        "record_status": "ACTIVE",
        "record_status_reason": DEMO_TAG,
        "created_by": SEEDER,
        "created_at": NOW_TS,
        "last_approved_by": SEEDER,
        "last_approved_at": NOW_TS,
        "search_text": search_txt,
        "first_name": given,
        "given_name": given,
        "last_name": surname,
        "gender": gender,
        "birth_date": dob_dt.isoformat(),
        "is_birth_date_estimated": idx % 7 == 0,
        "place_of_birth": pob,
        "country_of_origin": origin,
        "nationality": nat,
        "marital_status": marital,
        "languages_known": langs,
        "arrival_date": arrival_dt.isoformat(),
        "current_region": reg,
        "current_settlement": settle,
        "legal_status": legal,
        "rsd_application_date": rsd_dt.isoformat(),
        "security_screening_status": "CLEARED" if idx % 6 != 0 else "PENDING",
        "unaccompanied_separated_status": "NO",
        "has_serious_medical_condition": idx % 13 == 0,
        "wg_seeing": "NO_DIFFICULTY",
        "wg_hearing": "NO_DIFFICULTY",
        "wg_walking": "NO_DIFFICULTY" if idx % 9 != 0 else "SOME_DIFFICULTY",
        "wg_remembering": "NO_DIFFICULTY",
        "wg_self_care": "NO_DIFFICULTY",
        "wg_communicating": "NO_DIFFICULTY",
        "auth_result": "FINGERPRINT_OK",
        "informed_consent_given": True,
        "informed_consent_date": reg_dt.isoformat(),
        "partner_data_sharing_consent": ["OPM", "UNHCR", "WFP"],
        "has_household": has_hh,
        "household_size": hh_size,
        "number_of_males": hh_males,
        "number_of_females": hh_females,
        "number_of_children_under_18": hh_children,
        "is_head_of_household": is_head,
        "relationship_to_head": rel_head,
        "household_phone": hh_phone,
        "household_address": hh_addr,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--emit-sql", action="store_true")
    args = parser.parse_args()

    assignments = build_assignment_list()
    rng = random.Random(20250216)

    if args.dry_run:
        by_reg = Counter(r for _, r, _ in assignments)
        by_settle = Counter(s for _, _, s in assignments)
        print("=== Dry-run distribution across 95 demo records (RF-DEMO-0001..0095) ===")
        print("By Region:")
        for r, cnt in sorted(by_reg.items()):
            print(f"  {r:<10} {cnt}")
        print("By Settlement/District:")
        for s, cnt in sorted(by_settle.items(), key=lambda x: (-x[1], x[0])):
            print(f"  {s:<15} ({SETTLEMENT_TO_REGION[s]:<8}) {cnt}")
        print("Existing RF-DEMO-0001..0025: will update current_region & current_settlement if different.")
        print("New RF-DEMO-0026..0095: 70 records will be inserted if absent.")
        enrol_cnt = sum(len(programmes_for(i)) for i in range(26, 96))
        print(f"Programme enrolments for the new records: {enrol_cnt} rows inserted if absent.")
        print("Manual records: untouched.")
        return

    if not args.emit_sql:
        print("Specify --dry-run or --emit-sql", file=sys.stderr)
        sys.exit(1)

    print("BEGIN;")
    # 1. Update RF-DEMO-0001..0025 only if region or settlement differs
    for func_id, reg, settle in assignments[:25]:
        print(
            "UPDATE g2p_register_refugees "
            f"SET current_region = {_q(reg)}, current_settlement = {_q(settle)} "
            f"WHERE functional_record_id = {_q(func_id)} "
            f"AND (current_region IS DISTINCT FROM {_q(reg)} OR current_settlement IS DISTINCT FROM {_q(settle)});"
        )

    # 2. Insert RF-DEMO-0026..0095 idempotently
    enrolments: list[dict[str, object]] = []
    for idx, (func_id, reg, settle) in enumerate(assignments[25:], start=26):
        row = build_new_record(idx, func_id, reg, settle, rng)
        enrolments.extend(build_enrolment_rows(idx, row))
        cols = ", ".join(row.keys())
        vals = ", ".join(_q(v) for v in row.values())
        print(
            f"INSERT INTO g2p_register_refugees ({cols}) VALUES ({vals}) "
            "ON CONFLICT (internal_record_id) DO NOTHING;"
        )

    # 3. Targeting & Eligibility rows, in one statement. It is a WITH ... SELECT (not a bare
    # INSERT) so seed-demo-refugees.sh keeps counting only refugee rows as "inserted".
    cols = ", ".join(enrolments[0].keys())
    values = ",\n  ".join("(" + ", ".join(_q(v) for v in e.values()) + ")" for e in enrolments)
    print(
        f"WITH ins AS (INSERT INTO g2p_register_programme_enrolments ({cols}) VALUES\n  {values}\n"
        "  ON CONFLICT (internal_record_id) DO NOTHING RETURNING 1)\n"
        "SELECT COUNT(*) AS programme_enrolments_inserted FROM ins;"
    )
    print("COMMIT;")


if __name__ == "__main__":
    main()
