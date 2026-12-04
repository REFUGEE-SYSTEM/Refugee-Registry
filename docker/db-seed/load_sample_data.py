#!/usr/bin/env python3
"""Idempotent Uganda-context demo-data loader for Refugee Registry.

Inspects target columns from information_schema and upserts 100 refugees
(RF-DEMO-0001..0100) plus IdentityDocument, SpecificNeeds and ProgrammeEnrolment
rows tagged with created_by='demo-seeder' and record_status_reason='DEMO'.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import os
import random
import uuid
import psycopg2
from psycopg2.extras import Json

DEMO_TAG = "DEMO"
SEEDER = "demo-seeder"
NOW_TS = "2026-11-25 10:00:00"


def _uid(key: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"refugee-demo:{key}"))


def _enrolment_uid(refugee_id: str, programme: str) -> str:
    """Same id the refugee-extension startup migration gives a copied enrolment
    (md5(refugee id || '|programme-enrolment|' || programme)), so a database migrated
    from the old programmes_enrolled column gets no duplicate rows."""
    digest = hashlib.md5(f"{refugee_id}|programme-enrolment|{programme}".encode()).hexdigest()
    return str(uuid.UUID(digest))


# Demo child count for UNACCOMPANIED / SEPARATED children (the GATLUAK siblings).
UASC_CHILD_COUNT = {"RF-DEMO-0020": 3, "RF-DEMO-0021": 3, "RF-DEMO-0022": 3}


def _table_columns(cur, table: str) -> set[str]:
    cur.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = current_schema() AND table_name = %s",
        (table,),
    )
    return {r[0] for r in cur.fetchall()}


def _upsert_row(cur, table: str, cols_cache: dict[str, set[str]], row: dict) -> None:
    if table not in cols_cache:
        cols_cache[table] = _table_columns(cur, table)
    valid = cols_cache[table]
    filtered = {k: v for k, v in row.items() if k in valid}
    cols = list(filtered.keys())
    vals = [Json(v) if isinstance(v, (dict, list)) else v for v in filtered.values()]
    col_sql = ", ".join(f'"{c}"' for c in cols)
    ph_sql = ", ".join(["%s"] * len(cols))
    upd_sql = ", ".join(f'"{c}" = EXCLUDED."{c}"' for c in cols if c != "internal_record_id")
    sql = (
        f'INSERT INTO "{table}" ({col_sql}) VALUES ({ph_sql}) '
        f'ON CONFLICT ("internal_record_id") DO UPDATE SET {upd_sql}'
    )
    cur.execute(sql, vals)


# (func_id, given, surname, gender, dob, dob_est, pob, origin, nat, marital, langs,
#  arrival, reg_date, progs, presence, legal, rsd_dt, screen, uasc, med, wg_see, wg_walk)
# progs become ProgrammeEnrolment rows; presence is kept in the tuples but no longer stored
# (Record Lifecycle was removed).
REFUGEES = [
    ("RF-DEMO-0001", "Deng", "GARANG", "MALE", "1986-04-12", False, "Juba, South Sudan", "SSD", "SSD", "MARRIED", ["AR", "SW"], "2024-03-15", "2024-04-02", ["WFP_GFA", "OPM_NFI"], "PRESENT", "RECOGNISED_REFUGEE", "2024-04-02", "CLEARED", "NO", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),
    ("RF-DEMO-0002", "Nyabol", "GARANG", "FEMALE", "1990-09-21", False, "Bor, South Sudan", "SSD", "SSD", "MARRIED", ["AR"], "2024-03-15", "2024-04-02", ["WFP_GFA", "OPM_NFI"], "PRESENT", "RECOGNISED_REFUGEE", "2024-04-02", "CLEARED", "NO", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),
    ("RF-DEMO-0003", "Akech", "GARANG", "FEMALE", "2012-06-11", False, "Juba, South Sudan", "SSD", "SSD", "SINGLE", ["AR", "SW"], "2024-03-15", "2024-04-02", ["WFP_GFA", "OPM_NFI"], "PRESENT", "RECOGNISED_REFUGEE", None, "CLEARED", "NO", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),
    ("RF-DEMO-0004", "Lual", "GARANG", "MALE", "2016-02-03", True, "Yei, South Sudan", "SSD", "SSD", "SINGLE", ["AR"], "2024-03-15", "2024-04-02", ["WFP_GFA", "OPM_NFI"], "PRESENT", "RECOGNISED_REFUGEE", None, "CLEARED", "NO", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),

    ("RF-DEMO-0005", "Chantal", "MUKAMANA", "FEMALE", "1988-03-19", False, "Goma, North Kivu", "COD", "COD", "WIDOWED", ["SW", "LN"], "2025-01-10", "2025-01-22", ["UNHCR_CBI", "WFP_GFA"], "PRESENT", "ASYLUM_SEEKER_PENDING_INTERVIEW", "2025-01-22", "CLEARED", "NO", False, "NO_DIFFICULTY", "SOME_DIFFICULTY"),
    ("RF-DEMO-0006", "Patrick", "HABIMANA", "MALE", "2010-11-08", False, "Goma, North Kivu", "COD", "COD", "SINGLE", ["SW"], "2025-01-10", "2025-01-22", ["UNHCR_CBI", "WFP_GFA"], "PRESENT", "ASYLUM_SEEKER_PENDING_INTERVIEW", None, "CLEARED", "NO", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),
    ("RF-DEMO-0007", "Grace", "UWASE", "FEMALE", "2015-05-14", False, "Rutshuru, DRC", "COD", "COD", "SINGLE", ["SW"], "2025-01-10", "2025-01-22", ["UNHCR_CBI", "WFP_GFA"], "PRESENT", "ASYLUM_SEEKER_PENDING_INTERVIEW", None, "CLEARED", "NO", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),

    ("RF-DEMO-0008", "Jean-Baptiste", "NSENGIYUMVA", "MALE", "1983-07-25", False, "Bukavu, South Kivu", "COD", "COD", "MARRIED", ["SW", "LN"], "2023-08-20", "2023-09-05", ["WFP_GFA"], "PRESENT", "RECOGNISED_REFUGEE", "2023-09-05", "CLEARED", "NO", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),
    ("RF-DEMO-0009", "Esperance", "NSENGIYUMVA", "FEMALE", "1987-01-18", False, "Bukavu, South Kivu", "COD", "COD", "MARRIED", ["SW", "LN"], "2023-08-20", "2023-09-05", ["WFP_GFA"], "PRESENT", "RECOGNISED_REFUGEE", "2023-09-05", "CLEARED", "NO", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),
    ("RF-DEMO-0010", "Divine", "NSENGIYUMVA", "FEMALE", "2008-12-01", False, "Bukavu, South Kivu", "COD", "COD", "SINGLE", ["SW"], "2023-08-20", "2023-09-05", ["WFP_GFA"], "PRESENT", "RECOGNISED_REFUGEE", None, "CLEARED", "NO", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),
    ("RF-DEMO-0011", "Samuel", "NSENGIYUMVA", "MALE", "2014-08-17", False, "Kyangwali, Uganda", "COD", "COD", "SINGLE", ["SW"], "2023-08-20", "2023-09-05", ["WFP_GFA"], "PRESENT", "RECOGNISED_REFUGEE", None, "CLEARED", "NO", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),

    ("RF-DEMO-0012", "Claudine", "NDUWIMANA", "FEMALE", "1979-02-14", True, "Bujumbura, Burundi", "OTHER", "BDI", "SEPARATED", ["SW"], "2024-11-01", "2024-11-18", ["UNHCR_CBI", "PROTECTION_ASSISTANCE"], "PRESENT", "RECOGNISED_REFUGEE", "2024-11-18", "CLEARED", "NO", True, "SOME_DIFFICULTY", "A_LOT_OF_DIFFICULTY"),
    ("RF-DEMO-0013", "Eric", "NDUWIMANA", "MALE", "2006-05-30", False, "Gitega, Burundi", "OTHER", "BDI", "SINGLE", ["SW"], "2024-11-01", "2024-11-18", ["UNHCR_CBI", "PROTECTION_ASSISTANCE"], "TEMPORARILY_ABSENT", "RECOGNISED_REFUGEE", None, "CLEARED", "NO", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),
    ("RF-DEMO-0014", "Tharcisse", "NTIRANDEKURA", "MALE", "1952-10-10", True, "Ngozi, Burundi", "OTHER", "BDI", "WIDOWED", ["SW"], "2024-11-01", "2024-11-18", ["UNHCR_CBI", "PROTECTION_ASSISTANCE"], "PRESENT", "RECOGNISED_REFUGEE", "2024-11-18", "CLEARED", "NO", True, "A_LOT_OF_DIFFICULTY", "A_LOT_OF_DIFFICULTY"),

    ("RF-DEMO-0015", "Abdirahman", "HASSAN", "MALE", "1991-06-09", False, "Mogadishu, Somalia", "SOM", "SOM", "SINGLE", ["SO", "AR"], "2025-02-14", "2025-02-28", ["HEALTH_REFERRAL"], "PRESENT", "ASYLUM_SEEKER_LODGED", "2025-02-28", "PENDING", "NO", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),
    ("RF-DEMO-0016", "Hodan", "HASSAN", "FEMALE", "1996-09-22", False, "Mogadishu, Somalia", "SOM", "SOM", "SINGLE", ["SO"], "2025-02-14", "2025-02-28", ["HEALTH_REFERRAL"], "PRESENT", "ASYLUM_SEEKER_LODGED", "2025-02-28", "PENDING", "NO", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),

    ("RF-DEMO-0017", "Simon", "LOKU", "MALE", "1984-01-05", False, "Yei, South Sudan", "SSD", "SSD", "MARRIED", ["AR", "SW"], "2024-06-05", "2024-06-19", ["WFP_GFA", "EDUCATION_SUPPORT"], "PRESENT", "RECOGNISED_REFUGEE", "2024-06-19", "CLEARED", "NO", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),
    ("RF-DEMO-0018", "Rose", "LOKU", "FEMALE", "1989-11-28", False, "Yei, South Sudan", "SSD", "SSD", "MARRIED", ["AR"], "2024-06-05", "2024-06-19", ["WFP_GFA", "EDUCATION_SUPPORT"], "PRESENT", "RECOGNISED_REFUGEE", "2024-06-19", "CLEARED", "NO", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),
    ("RF-DEMO-0019", "Daniel", "LOKU", "MALE", "2013-03-19", False, "Yei, South Sudan", "SSD", "SSD", "SINGLE", ["AR"], "2024-06-05", "2024-06-19", ["WFP_GFA", "EDUCATION_SUPPORT"], "PRESENT", "RECOGNISED_REFUGEE", None, "CLEARED", "NO", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),

    ("RF-DEMO-0020", "Gideon", "GATLUAK", "MALE", "2010-08-14", True, "Malakal, South Sudan", "SSD", "SSD", "SINGLE", ["AR"], "2025-03-01", "2025-03-12", ["WFP_GFA", "PROTECTION_ASSISTANCE"], "PRESENT", "RECOGNISED_REFUGEE", "2025-03-12", "CLEARED", "UNACCOMPANIED", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),
    ("RF-DEMO-0021", "Nyakan", "GATLUAK", "FEMALE", "2013-04-02", True, "Malakal, South Sudan", "SSD", "SSD", "SINGLE", ["AR"], "2025-03-01", "2025-03-12", ["WFP_GFA", "PROTECTION_ASSISTANCE"], "PRESENT", "RECOGNISED_REFUGEE", None, "CLEARED", "SEPARATED", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),
    ("RF-DEMO-0022", "Koang", "GATLUAK", "MALE", "2017-01-19", True, "Malakal, South Sudan", "SSD", "SSD", "SINGLE", ["AR"], "2025-03-01", "2025-03-12", ["WFP_GFA", "PROTECTION_ASSISTANCE"], "PRESENT", "RECOGNISED_REFUGEE", None, "CLEARED", "SEPARATED", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),

    ("RF-DEMO-0023", "Halima", "FARAH", "FEMALE", "1982-07-11", False, "Hargeisa, Somalia", "SOM", "SOM", "DIVORCED", ["SO", "AR"], "2024-09-12", "2024-09-25", ["UNHCR_CBI"], "PRESENT", "RECOGNISED_REFUGEE", "2024-09-25", "CLEARED", "NO", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),
    ("RF-DEMO-0024", "Yasmin", "FARAH", "FEMALE", "2007-10-04", False, "Mogadishu, Somalia", "SOM", "SOM", "SINGLE", ["SO"], "2024-09-12", "2024-09-25", ["UNHCR_CBI"], "PRESENT", "RECOGNISED_REFUGEE", None, "CLEARED", "NO", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),
    ("RF-DEMO-0025", "Ibrahim", "FARAH", "MALE", "2011-12-27", False, "Mogadishu, Somalia", "SOM", "SOM", "SINGLE", ["SO"], "2024-09-12", "2024-09-25", ["UNHCR_CBI"], "PRESENT", "RECOGNISED_REFUGEE", None, "CLEARED", "NO", False, "NO_DIFFICULTY", "NO_DIFFICULTY"),
]

# 100 assignments: 85 in the 5 primary settlements, 15 across other districts/regions
SETTLEMENT_TO_REGION: dict[str, str] = {
    "NAKIVALE": "WESTERN",
    "BIDI_BIDI": "NORTHERN",
    "ADJUMANI": "NORTHERN",
    "RHINO_CAMP": "NORTHERN",
    "KIRYANDONGO": "WESTERN",
    "KAMPALA": "CENTRAL",
    "WAKISO": "CENTRAL",
    "MUKONO": "CENTRAL",
    "JINJA": "EASTERN",
    "MBALE": "EASTERN",
    "SOROTI": "EASTERN",
    "HOIMA": "WESTERN",
    "KYEGEGWA": "WESTERN",
    "ARUA_CITY": "NORTHERN",
    "OBONGI": "NORTHERN",
}

SETTLEMENT_PLAN: list[tuple[str, int]] = [
    ("NAKIVALE", 23),
    ("BIDI_BIDI", 20),
    ("ADJUMANI", 16),
    ("RHINO_CAMP", 14),
    ("KIRYANDONGO", 12),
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
    "Sarah", "Nadia", "Zainab", "Esther", "Rebecca", "Faduma", "Beatrice",
    "Miriam", "Rahel", "Selam", "Khadija", "Claire", "Joyce",
]
SURNAMES = [
    "Garang", "Mabior", "Kabila", "Mukendi", "Farah", "Mohamed", "Tesfay",
    "Gebre", "Osman", "Suliman", "Nkurunziza", "Habimana", "Lado", "Wani",
    "Kagame", "Bakari", "Oromo", "Duku", "Ndayisaba", "Kassim",
]


def _build_assignment_list() -> list[tuple[str, str, str]]:
    """Return 100 (func_id, region_code, settlement_code) tuples deterministically."""
    rng = random.Random(20250215)
    pool: list[str] = []
    for code, count in SETTLEMENT_PLAN:
        pool.extend([code] * count)
    assert len(pool) == 100
    rng.shuffle(pool)
    return [
        (f"RF-DEMO-{i:04d}", SETTLEMENT_TO_REGION[settle], settle)
        for i, settle in enumerate(pool, start=1)
    ]


def _build_generated_refugee(
    idx: int, func_id: str, reg: str, settle: str, rng: random.Random
) -> tuple[dict, list[str], str]:
    gender = "MALE" if idx % 2 == 0 else "FEMALE"
    given = (GIVEN_MALE if gender == "MALE" else GIVEN_FEMALE)[idx % 20].title()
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
    progs = ["WFP_GFA", "HEALTH_REFERRAL"] if idx % 2 == 0 else ["UNHCR_CBI"]
    row = {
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
    return row, progs, reg_dt.isoformat()


def main() -> None:
    conn = psycopg2.connect(
        host=os.environ.get("PGHOST", "localhost"),
        port=int(os.environ.get("PGPORT", "5432")),
        dbname=os.environ.get("PGDATABASE", "refugee_registry_db"),
        user=os.environ.get("PGUSER", "postgres"),
        password=os.environ.get("PGPASSWORD", "postgres"),
    )
    cols_cache: dict[str, set[str]] = {}
    ref_ids: list[str] = []
    enrolment_cnt = 0
    assignments = _build_assignment_list()
    rng = random.Random(20250216)

    try:
        with conn:
            with conn.cursor() as cur:
                # 1. Core 25 Refugees (RF-DEMO-0001..0025) with region & settlement
                for idx, r in enumerate(REFUGEES):
                    (
                        func_id, given, surname, gender, dob, dob_est, pob,
                        origin, nat, marital, langs, arrival, reg_date, progs,
                        _presence, legal, rsd_dt, screen, uasc, med, wg_see, wg_walk,
                    ) = r
                    _, reg_code, settle_code = assignments[idx]
                    has_hh = (idx % 5 != 0)  # 20 with household, 5 without
                    if has_hh:
                        hh_size = 2 + (idx % 5)
                        hh_males = 1 + (idx % 2)
                        hh_females = min(hh_size - hh_males, 1 + ((idx + 1) % 3))
                        hh_children = min(hh_size - 1, idx % 4)
                        is_head = (idx % 3 == 0)
                        rel_opts = ["SPOUSE", "CHILD", "PARENT", "SIBLING", "OTHER_RELATIVE"]
                        rel_head = None if is_head else rel_opts[idx % len(rel_opts)]
                        hh_phone = f"+25677{1000000 + idx:07d}"
                        hh_addr = f"Zone {chr(65 + (idx % 4))}, Block {(idx % 8) + 1}, {settle_code.replace('_', ' ').title()}"
                    else:
                        hh_size = hh_males = hh_females = hh_children = is_head = rel_head = hh_phone = hh_addr = None
                    ref_id = _uid(func_id)
                    ref_ids.append(ref_id)
                    rec_name = f"{given} {surname}"
                    search_txt = f"{func_id} {given} {surname} {gender} {origin} {nat} {legal} {' '.join(langs)} {pob} {reg_code} {settle_code} {DEMO_TAG}"
                    _upsert_row(
                        cur,
                        "g2p_register_refugees",
                        cols_cache,
                        {
                            "internal_record_id": ref_id,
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
                            "birth_date": dob,
                            "is_birth_date_estimated": dob_est,
                            "place_of_birth": pob,
                            "country_of_origin": origin,
                            "nationality": nat,
                            "marital_status": marital,
                            "languages_known": langs,
                            "arrival_date": arrival,
                            "current_region": reg_code,
                            "current_settlement": settle_code,
                            "legal_status": legal,
                            "rsd_application_date": rsd_dt,
                            "security_screening_status": screen,
                            "unaccompanied_separated_status": uasc,
                            "child_count": UASC_CHILD_COUNT.get(func_id)
                            if uasc in ("UNACCOMPANIED", "SEPARATED")
                            else None,
                            "has_serious_medical_condition": med,
                            "wg_seeing": wg_see,
                            "wg_hearing": "NO_DIFFICULTY",
                            "wg_walking": wg_walk,
                            "wg_remembering": "NO_DIFFICULTY",
                            "wg_self_care": "NO_DIFFICULTY",
                            "wg_communicating": "NO_DIFFICULTY",
                            "auth_result": "FINGERPRINT_OK",
                            "informed_consent_given": True,
                            "informed_consent_date": reg_date,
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
                        },
                    )

                    # Targeting & Eligibility: one ProgrammeEnrolment row per programme
                    for prog in progs:
                        _upsert_row(
                            cur,
                            "g2p_register_programme_enrolments",
                            cols_cache,
                            {
                                "internal_record_id": _enrolment_uid(ref_id, prog),
                                "link_internal_record_id": ref_id,
                                "record_name": prog,
                                "record_status": "ACTIVE",
                                "record_status_reason": DEMO_TAG,
                                "created_by": SEEDER,
                                "created_at": NOW_TS,
                                "last_approved_by": SEEDER,
                                "last_approved_at": NOW_TS,
                                "search_text": f"{prog} {DEMO_TAG}",
                                "programme": prog,
                                "enrolment_date": reg_date,
                            },
                        )
                        enrolment_cnt += 1

                # 1b. Additional 75 generated refugees (RF-DEMO-0026..0100) + enrolments
                for idx, (func_id, reg_code, settle_code) in enumerate(assignments[25:], start=26):
                    row, progs, reg_date = _build_generated_refugee(idx, func_id, reg_code, settle_code, rng)
                    ref_id = row["internal_record_id"]
                    ref_ids.append(ref_id)
                    _upsert_row(cur, "g2p_register_refugees", cols_cache, row)
                    for prog in progs:
                        _upsert_row(
                            cur,
                            "g2p_register_programme_enrolments",
                            cols_cache,
                            {
                                "internal_record_id": _enrolment_uid(ref_id, prog),
                                "link_internal_record_id": ref_id,
                                "record_name": prog,
                                "record_status": "ACTIVE",
                                "record_status_reason": DEMO_TAG,
                                "created_by": SEEDER,
                                "created_at": NOW_TS,
                                "last_approved_by": SEEDER,
                                "last_approved_at": NOW_TS,
                                "search_text": f"{prog} {DEMO_TAG}",
                                "programme": prog,
                                "enrolment_date": reg_date,
                            },
                        )
                        enrolment_cnt += 1

                # 2. IdentityDocument
                doc_types = [
                    "REFUGEE_ID_CARD",
                    "REFUGEE_FAMILY_ATTESTATION",
                    "ASYLUM_REGISTRATION_CARD",
                    "ASYLUM_SEEKER_CERTIFICATE",
                ]
                for idx, ref_id in enumerate(ref_ids[:18]):
                    doc_id = _uid(f"doc-{idx}-1")
                    doc_type = doc_types[idx % len(doc_types)]
                    doc_num = f"UG-DOC-2025-{idx + 1001}"
                    _upsert_row(
                        cur,
                        "g2p_register_identity_documents",
                        cols_cache,
                        {
                            "internal_record_id": doc_id,
                            "link_internal_record_id": ref_id,
                            "record_name": f"{doc_type} {doc_num}",
                            "record_status": "ACTIVE",
                            "record_status_reason": DEMO_TAG,
                            "created_by": SEEDER,
                            "created_at": NOW_TS,
                            "last_approved_by": SEEDER,
                            "last_approved_at": NOW_TS,
                            "search_text": f"{doc_type} {doc_num} {DEMO_TAG}",
                            "document_type": doc_type,
                            "document_number": doc_num,
                            "issue_date": "2024-05-01",
                            "expiry_date": "2029-05-01",
                        },
                    )

                # 3. SpecificNeeds
                needs_data = [
                    (11, "SERIOUS_MEDICAL_CONDITION", "Ongoing hypertension and diabetes care"),
                    (13, "OLDER_PERSON_AT_RISK", "Mobility assistance and priority distribution"),
                    (13, "DISABILITY", "Walking aid required"),
                    (19, "UNACCOMPANIED_OR_SEPARATED_CHILD", "Unaccompanied minor in foster care"),
                    (20, "CHILD_AT_RISK", "Separated child under sibling care"),
                    (22, "WOMAN_AT_RISK", "Single caregiver at risk"),
                ]
                for idx, (r_idx, cat, notes) in enumerate(needs_data):
                    _upsert_row(
                        cur,
                        "g2p_register_specific_needs",
                        cols_cache,
                        {
                            "internal_record_id": _uid(f"need-{idx}"),
                            "link_internal_record_id": ref_ids[r_idx],
                            "record_name": f"{cat}",
                            "record_status": "ACTIVE",
                            "record_status_reason": DEMO_TAG,
                            "created_by": SEEDER,
                            "created_at": NOW_TS,
                            "last_approved_by": SEEDER,
                            "last_approved_at": NOW_TS,
                            "search_text": f"{cat} {notes} {DEMO_TAG}",
                            "need_category": cat,
                            "date_identified": "2025-02-01",
                            "notes": notes,
                        },
                    )
    finally:
        conn.close()

    print(
        f"Seeded {len(ref_ids)} refugees, "
        f"18 identity documents, 6 specific needs, {enrolment_cnt} programme enrolments "
        f"(Uganda mandatory model)."
    )


if __name__ == "__main__":
    main()
