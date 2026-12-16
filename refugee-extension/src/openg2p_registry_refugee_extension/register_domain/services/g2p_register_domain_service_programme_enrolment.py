import logging
from datetime import date

from openg2p_registry_core.services import G2PRegisterDomainService

from .domain_validation_utils import (
    build_search_text,
    fallback_record_name,
    parse_date,
    validate_enum_values,
    validation_error,
)

_logger = logging.getLogger("g2p-register-domain-service")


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


def validate_enrolment_dates(record: dict, today: date) -> None:
    """Enrolment date not in the future; exit date not before enrolment date."""
    enrolment_date = parse_date(record.get("enrolment_date"))
    exit_date = parse_date(record.get("exit_date"))
    if enrolment_date is not None and (
        enrolment_date.year < 1906 or enrolment_date.year > today.year
    ):
        validation_error(f"enrolment_date year must be between 1906 and {today.year}")
    if enrolment_date is not None and enrolment_date > today:
        validation_error("enrolment_date must not be in the future")
    if exit_date is not None and exit_date.year < 1906:
        validation_error("exit_date year must be 1906 or later")
    if enrolment_date is not None and exit_date is not None and exit_date < enrolment_date:
        validation_error("exit_date must not be before enrolment_date")


class G2PRegisterDomainServiceProgrammeEnrolment(G2PRegisterDomainService):
    async def validate_domain_attributes(self, records: list[dict]):
        today = date.today()
        for record in records:
            validate_programme_present(record)
            validate_enum_values(record, _enum_fields())
            validate_enrolment_dates(record, today)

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
