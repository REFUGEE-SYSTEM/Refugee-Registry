import logging

from openg2p_registry_core.services import G2PRegisterDomainService

from .domain_validation_utils import (
    build_search_text,
    fallback_record_name,
    validate_enum_values,
    validation_error,
)

_logger = logging.getLogger("g2p-register-domain-service")


def _enum_fields() -> dict:
    from ..models.enums import UnaccompaniedChildEnum

    return {
        "unaccompanied_separated_status": UnaccompaniedChildEnum,
    }


class G2PRegisterDomainServiceUASCChild(G2PRegisterDomainService):
    async def validate_domain_attributes(self, records: list[dict]):
        for record in records:
            validate_enum_values(record, _enum_fields())
            status = str(record.get("unaccompanied_separated_status") or "").strip().upper()
            raw_count = record.get("child_count")
            has_count = raw_count is not None and raw_count != ""
            if not status and has_count:
                validation_error(
                    "Please select a value in Unaccompanied or Separated Child before entering Child Count."
                )
            if status == "NO":
                record["child_count"] = None
                continue
            if has_count:
                try:
                    count = int(raw_count)
                except (TypeError, ValueError):
                    validation_error("child_count must be an integer")
                if count < 1:
                    validation_error("child_count must be at least 1")
                record["child_count"] = count

    def construct_search_text(self, payload: dict, extra: list[str] = None) -> str:
        _logger.info("Constructing search text for UASC child")
        return build_search_text(
            payload, ["unaccompanied_separated_status", "child_count"], extra
        )

    def construct_record_name(self, payload: dict, extra: list[str] = None) -> str:
        _logger.info("Constructing record name for UASC child")
        parts = []
        if extra:
            parts.extend(str(item).strip() for item in extra if str(item).strip())
        status = str(payload.get("unaccompanied_separated_status") or "").strip()
        if status:
            parts.append(status)
        if payload.get("child_count") is not None:
            parts.append(str(payload["child_count"]))
        return " ".join(parts).strip() or fallback_record_name(payload, "UASCChild")
