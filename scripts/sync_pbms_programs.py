#!/usr/bin/env python3
"""Sync active PBMS programs into Refugee Registry master data (PROGRAMME codelist)."""

import json
import logging
import os
import signal
import sys
import time
import urllib.error
import urllib.request
from typing import List, Tuple

import psycopg2

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("pbms_program_sync")

_running = True


def _handle_signal(signum, _frame):
    global _running
    logger.info("Received signal %s, shutting down...", signum)
    _running = False


def fetch_pbms_programs(url: str) -> List[Tuple[str, str, int, object, object, str]]:
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    programs = data.get("programs", [])
    return [
        (
            p["value_id"],
            p["program_mnemonic"].strip(),
            int(p["sort_order"]),
            p.get("create_date") or None,
            p.get("closing_date") or None,
            p.get("program_status") or "ACTIVE",
        )
        for p in programs
        if p.get("value_id") and p.get("program_mnemonic")
    ]


def sync_once(pbms_url: str, mds_params: dict) -> bool:
    desired = fetch_pbms_programs(pbms_url)
    desired_map = {
        vid: (mnemonic, sort_order, create_date, closing_date, prog_status)
        for vid, mnemonic, sort_order, create_date, closing_date, prog_status in desired
    }

    with psycopg2.connect(**mds_params) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT value_id, value_code, value_display, sort_order,
                       valid_from::text, valid_to::text
                FROM g2p_attribute_values
                WHERE attribute_id = 'PROGRAMME'
                ORDER BY sort_order ASC NULLS LAST, value_id ASC
                """
            )
            existing_map = {
                vid: (vcode, vdisp, sort_order, v_from, v_to)
                for vid, vcode, vdisp, sort_order, v_from, v_to in cur.fetchall()
            }

            expected_state = {
                vid: (mnemonic, mnemonic, sort_order, create_date, closing_date)
                for vid, (mnemonic, sort_order, create_date, closing_date, _) in desired_map.items()
            }
            if existing_map == expected_state:
                return False

            if desired_map:
                cur.execute(
                    """
                    DELETE FROM g2p_attribute_values
                    WHERE attribute_id = 'PROGRAMME'
                      AND value_id <> ALL(%s)
                    """,
                    (list(desired_map.keys()),),
                )
            else:
                cur.execute(
                    "DELETE FROM g2p_attribute_values WHERE attribute_id = 'PROGRAMME'"
                )

            for vid, mnemonic, sort_order, create_date, closing_date, prog_status in desired:
                attrs_json = json.dumps({
                    "create_date": create_date,
                    "closing_date": closing_date,
                    "program_status": prog_status,
                })
                cur.execute(
                    """
                    INSERT INTO g2p_attribute_values (
                        value_id, attribute_id, value_code, value_display,
                        sort_order, display_name_i18n, valid_from, valid_to, attributes
                    )
                    VALUES (%s, 'PROGRAMME', %s, %s, %s, '{}'::jsonb, %s::date, %s::date, %s::jsonb)
                    ON CONFLICT (value_id, attribute_id) DO UPDATE SET
                        value_code = EXCLUDED.value_code,
                        value_display = EXCLUDED.value_display,
                        sort_order = EXCLUDED.sort_order,
                        valid_from = EXCLUDED.valid_from,
                        valid_to = EXCLUDED.valid_to,
                        attributes = EXCLUDED.attributes
                    """,
                    (vid, mnemonic, mnemonic, sort_order, create_date, closing_date, attrs_json),
                )
        conn.commit()

    logger.info(
        "Synced %d PBMS program(s) to Registry PROGRAMME codelist: %s",
        len(desired),
        [m for _, m, _, _, _, _ in desired],
    )
    return True


def main():
    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    pbms_url = os.getenv(
        "PBMS_PROGRAMS_URL", "http://host.docker.internal:8350/programs"
    )
    interval = int(os.getenv("SYNC_INTERVAL", "5"))
    mds_params = {
        "host": os.getenv("MD_PGHOST", "postgres"),
        "port": int(os.getenv("MD_PGPORT", "5432")),
        "dbname": os.getenv("MD_PGDATABASE", "refugee_master_data_db"),
        "user": os.getenv("MD_PGUSER", "postgres"),
        "password": os.environ["MD_PGPASSWORD"],
    }

    logger.info(
        "Starting PBMS-to-Registry program sync (url=%s, interval=%ss)...",
        pbms_url,
        interval,
    )
    last_err_log = 0.0
    while _running:
        try:
            sync_once(pbms_url, mds_params)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            now = time.monotonic()
            if now - last_err_log >= 60:
                logger.warning("Waiting for PBMS API (%s): %s", pbms_url, exc)
                last_err_log = now
        except Exception as exc:
            logger.error("Sync error: %s", exc)

        for _ in range(interval):
            if not _running:
                break
            time.sleep(1)

    logger.info("PBMS-to-Registry program sync stopped.")


if __name__ == "__main__":
    main()
