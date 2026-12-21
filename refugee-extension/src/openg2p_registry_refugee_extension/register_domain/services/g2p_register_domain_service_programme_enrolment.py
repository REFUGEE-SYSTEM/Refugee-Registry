import asyncio
import json
import logging
import os
import urllib.request
from datetime import date
from typing import Dict, Optional, Tuple

from openg2p_registry_core.services import G2PRegisterDomainService

from .domain_validation_utils import (
    build_search_text,
    fallback_record_name,
    is_blank,
    parse_date,
    validate_enum_values,
    validation_error,
)

_logger = logging.getLogger("g2p-register-domain-service")


def _fetch_pbms_program_dates_sync() -> Dict[str, Tuple[Optional[date], Optional[date], Optional[str]]]:
    """Fetch {programme_key_lower: (create_date, closing_date, program_status)} from PBMS /programs."""
    url = os.getenv("PBMS_PROGRAMS_URL", "http://host.docker.internal:8350/programs")
    mapping: Dict[str, Tuple[Optional[date], Optional[date], Optional[str]]] = {}
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for p in data.get("programs") or []:
            c_dt = parse_date(p.get("create_date"))
            cl_dt = parse_date(p.get("closing_date"))
            status = str(p.get("program_status") or "").strip().upper() or None
            for key in (p.get("program_mnemonic"), p.get("value_id")):
                if key:
                    mapping[str(key).strip().lower()] = (c_dt, cl_dt, status)
    except Exception as exc:
        _logger.warning("Could not fetch PBMS program dates from %s: %s", url, exc)
    return mapping


def _enum_fields() -> dict:
    from ..models.enums import ExitReasonEnum

    return {
        "exit_reason": ExitReasonEnum,
    }


def validate_programme_present(record: dict) -> None:
    """Programme is mandatory. The UI does not mark it required (a required field's
    asterisk breaks the dialog layout), so it is enforced here. An UPDATE that does not
    touch programme keeps the stored value."""
    if record.get("edit_action") == "UPDATE" and "programme" not in record:
        return
    if not str(record.get("programme") or "").strip():
        validation_error("programme is required")


def validate_programme_active(record: dict, programme_status: Optional[str]) -> None:
    """Reject selecting an inactive PBMS programme."""
    if record.get("edit_action") == "DELETE":
        return
    if record.get("edit_action") == "UPDATE" and "programme" not in record:
        return
    if programme_status and programme_status.strip().upper() != "ACTIVE":
        validation_error(
            f"Programme '{record.get('programme')}' is not active ({programme_status.strip().upper()}) and cannot be selected"
        )


def validate_enrolment_dates(
    record: dict,
    today: date,
    programme_dates: Optional[Tuple[Optional[date], Optional[date]]] = None,
) -> None:
    """Enrolment date valid & within PBMS programme bounds; exit date valid & later than enrolment date."""
    if record.get("edit_action") == "DELETE":
        return
    raw_enrolment = record.get("enrolment_date")
    enrolment_date = parse_date(raw_enrolment)
    if not is_blank(raw_enrolment) and enrolment_date is None:
        validation_error("Enrolment Date must be a valid date")
    raw_exit = record.get("exit_date")
    exit_date = parse_date(raw_exit)
    if not is_blank(raw_exit) and exit_date is None:
        validation_error("Exit Date must be a valid date")
    if enrolment_date is not None and (
        enrolment_date.year < 1906 or enrolment_date.year > today.year
    ):
        validation_error(f"enrolment_date year must be between 1906 and {today.year}")
    if enrolment_date is not None and enrolment_date > today:
        validation_error("enrolment_date must not be in the future")
    if enrolment_date is not None and programme_dates is not None:
        create_dt, closing_dt = programme_dates
        if create_dt is not None and enrolment_date < create_dt:
            validation_error(
                f"Enrolment Date cannot be earlier than the programme Created On date ({create_dt.isoformat()})"
            )
        if closing_dt is not None and enrolment_date > closing_dt:
            validation_error(
                f"Enrolment Date cannot be after the programme closing date ({closing_dt.isoformat()})"
            )
    if exit_date is not None and exit_date.year < 1906:
        validation_error("exit_date year must be 1906 or later")
    if exit_date is not None and enrolment_date is None and (
        record.get("edit_action") != "UPDATE" or "enrolment_date" in record
    ):
        validation_error("Enrolment Date is required when Exit Date is set")
    if enrolment_date is not None and exit_date is not None and exit_date <= enrolment_date:
        validation_error("Exit Date must be later than Enrolment Date")


class G2PRegisterDomainServiceProgrammeEnrolment(G2PRegisterDomainService):
    async def validate_domain_attributes(self, records: list[dict]):
        today = date.today()
        pbms_info_map = await asyncio.to_thread(_fetch_pbms_program_dates_sync)
        for record in records:
            validate_programme_present(record)
            validate_enum_values(record, _enum_fields())
            prog_key = str(record.get("programme") or "").strip().lower()
            prog_info = pbms_info_map.get(prog_key) if prog_key else None
            prog_status = prog_info[2] if prog_info else None
            validate_programme_active(record, prog_status)
            prog_dates = (prog_info[0], prog_info[1]) if prog_info else None
            validate_enrolment_dates(record, today, programme_dates=prog_dates)

    def construct_search_text(self, payload: dict, extra: list[str] = None) -> str:
        _logger.info("Constructing search text for programme enrolment")
        keys = ["programme", "exit_reason"]
        return build_search_text(payload, keys, extra)

    def construct_record_name(self, payload: dict, extra: list[str] = None) -> str:
        _logger.info("Constructing record name for programme enrolment")
        parts = []
        if extra:
            parts.extend(str(item).strip() for item in extra if str(item).strip())
        val = str(payload.get("programme") or "").strip()
        if val:
            parts.append(val)
        return " ".join(parts).strip() or fallback_record_name(
            payload, "ProgrammeEnrolment"
        )
