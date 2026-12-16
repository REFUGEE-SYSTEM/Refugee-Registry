import logging
import re
from datetime import date

from openg2p_registry_core.services import G2PRegisterDomainService

from .domain_validation_utils import (
    build_search_text,
    fallback_record_name,
    parse_date,
    validate_enum_values,
    validation_error,
)
from .location_lookup import validate_and_normalize_location

_logger = logging.getLogger("g2p-register-domain-service")


def _enum_fields() -> dict:
    from ..models.enums import (
        AuthResultEnum,
        HighestEducationLevelEnum,
        LegalStatusEnum,
        RefugeeGenderEnum,
        RefugeeMaritalStatusEnum,
        ReligionEnum,
        SecurityScreeningEnum,
        UnaccompaniedChildEnum,
        WashingtonGroupAnswerEnum,
    )

    return {
        "gender": RefugeeGenderEnum,
        "marital_status": RefugeeMaritalStatusEnum,
        "highest_education_level": HighestEducationLevelEnum,
        "religion": ReligionEnum,
        "legal_status": LegalStatusEnum,
        "security_screening_status": SecurityScreeningEnum,
        "unaccompanied_separated_status": UnaccompaniedChildEnum,
        "wg_seeing": WashingtonGroupAnswerEnum,
        "wg_hearing": WashingtonGroupAnswerEnum,
        "wg_walking": WashingtonGroupAnswerEnum,
        "wg_remembering": WashingtonGroupAnswerEnum,
        "wg_self_care": WashingtonGroupAnswerEnum,
        "wg_communicating": WashingtonGroupAnswerEnum,
        "auth_result": AuthResultEnum,
    }


UASC_CHILD_COUNT_STATUSES = {"UNACCOMPANIED", "SEPARATED"}


def validate_and_normalize_child_count(record: dict) -> None:
    """Keep child_count only for unaccompanied/separated children; reject negatives.

    When the status is sent and is not UNACCOMPANIED/SEPARATED, child_count is
    cleared so no stale count survives a change to "No". A partial update that
    does not carry the status leaves child_count as sent (stored status unknown here).
    """
    if "unaccompanied_separated_status" in record:
        status = str(record.get("unaccompanied_separated_status") or "").strip().upper()
        if status not in UASC_CHILD_COUNT_STATUSES:
            record["child_count"] = None
            return
    count = record.get("child_count")
    if count is None or count == "":
        return
    # The UI number box sends the value as text (e.g. "3").
    if isinstance(count, bool) or (isinstance(count, float) and not count.is_integer()):
        validation_error("child_count must be a whole number")
    try:
        count = int(str(count).strip()) if isinstance(count, str) else int(count)
    except (TypeError, ValueError):
        validation_error("child_count must be a whole number")
    if count < 0:
        validation_error("child_count must not be negative")
    record["child_count"] = count


HOUSEHOLD_FIELDS = (
    "household_size",
    "number_of_males",
    "number_of_females",
    "number_of_children_under_18",
    "is_head_of_household",
    "relationship_to_head",
    "household_phone",
    "household_address",
)

HOUSEHOLD_RELATIONSHIP_CODES = {
    "SPOUSE",
    "CHILD",
    "PARENT",
    "SIBLING",
    "GRANDPARENT",
    "OTHER_RELATIVE",
    "NON_RELATIVE",
}

MOBILE_PHONE_RE = re.compile(r"^(?:\+256|0)?7\d{8}$")


def validate_and_normalize_household(record: dict) -> None:
    """Validate household fields and clear stale values when has_household is false/unset."""
    has_hh = record.get("has_household")
    if not has_hh:
        for field in HOUSEHOLD_FIELDS:
            if field in record or record.get(field) is not None:
                record[field] = None
        return

    size = record.get("household_size")
    males = record.get("number_of_males")
    females = record.get("number_of_females")
    children = record.get("number_of_children_under_18")

    if size is not None and size < 1:
        validation_error("household_size must be at least 1")
    for count_field, val in (
        ("number_of_males", males),
        ("number_of_females", females),
        ("number_of_children_under_18", children),
    ):
        if val is not None and val < 0:
            validation_error(f"{count_field} must not be negative")

    if size is not None:
        if (males or 0) + (females or 0) + (children or 0) > size:
            validation_error(
                "number_of_males + number_of_females + number_of_children_under_18 must not exceed household_size"
            )

    if record.get("is_head_of_household") is True:
        record["relationship_to_head"] = None
    else:
        rel = record.get("relationship_to_head")
        if rel is not None and str(rel).strip() != "":
            norm_rel = str(rel).strip().upper()
            if norm_rel not in HOUSEHOLD_RELATIONSHIP_CODES:
                validation_error(
                    f"relationship_to_head must be one of {sorted(HOUSEHOLD_RELATIONSHIP_CODES)}"
                )
            record["relationship_to_head"] = norm_rel

    phone = record.get("household_phone")
    if phone is not None and str(phone).strip() != "":
        cleaned_phone = str(phone).strip()
        if not MOBILE_PHONE_RE.match(cleaned_phone):
            validation_error(
                "household_phone must be a valid Uganda mobile number (e.g. +256701234567, 0701234567, or 701234567)"
            )
        record["household_phone"] = cleaned_phone


def age_in_years(birth_date: date | None, today: date | None = None) -> int | None:
    """Full years between birth_date and today; None if unknown or in the future."""
    if birth_date is None:
        return None
    today = today or date.today()
    years = today.year - birth_date.year
    if (today.month, today.day) < (birth_date.month, birth_date.day):
        years -= 1
    return years if years >= 0 else None


def set_age_from_birth_date(record: dict) -> None:
    """Derive the stored age from birth_date.

    Age is never taken from the client. It is only (re)computed when the record
    carries birth_date, so partial updates that leave birth_date untouched keep
    the stored age as is.
    """
    record.pop("age", None)
    if "birth_date" in record:
        record["age"] = age_in_years(parse_date(record.get("birth_date")))


class G2PRegisterDomainServiceRefugee(G2PRegisterDomainService):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Ensure photo patches are active in celery-worker as well as staff-api.
        from ...photo_support import install_photo_support

        install_photo_support()

    async def validate_domain_attributes(self, records: list[dict]):
        for record in records:
            validate_enum_values(record, _enum_fields())
            self._validate_dates(record)
            self._validate_list_fields(record)
            validate_and_normalize_household(record)
            validate_and_normalize_child_count(record)
            validate_and_normalize_location(record, strict=True)
            self._normalize(record)
            set_age_from_birth_date(record)

    def _validate_dates(self, record: dict) -> None:
        today = date.today()
        for field in (
            "birth_date",
            "arrival_date",
            "rsd_application_date",
            "informed_consent_date",
        ):
            d = parse_date(record.get(field))
            if d is None:
                continue
            if d.year < 1906 or d.year > today.year:
                validation_error(f"{field} year must be between 1906 and {today.year}.")
            if d > today:
                if field == "arrival_date":
                    validation_error("Arrival date cannot be in the future.")
                validation_error(f"{field} must not be in the future")

        dob = parse_date(record.get("birth_date"))
        arrival = parse_date(record.get("arrival_date"))
        if arrival is not None:
            if "birth_date" in record and dob is None:
                validation_error("Please enter date of birth first.")
            if dob is not None:
                if arrival < dob:
                    validation_error("Arrival date cannot be before date of birth.")
                current_age = age_in_years(dob, today)
                age_at_arrival = age_in_years(dob, arrival)
                length_of_stay = age_in_years(arrival, today)
                if (
                    current_age is not None
                    and age_at_arrival is not None
                    and (age_at_arrival < 0 or age_at_arrival > current_age)
                ):
                    validation_error("Arrival date cannot be before date of birth.")
                if (
                    current_age is not None
                    and length_of_stay is not None
                    and length_of_stay > current_age
                ):
                    validation_error("Arrival date cannot be before date of birth.")

    def _validate_list_fields(self, record: dict) -> None:
        for field in ("languages_known", "partner_data_sharing_consent"):
            vals = record.get(field)
            if vals is None:
                continue
            if not isinstance(vals, list):
                validation_error(f"{field} must be a list of codes")
            cleaned = [str(item).strip() for item in vals if item is not None and str(item).strip()]
            if len(cleaned) != len(vals):
                validation_error(f"{field} must not contain empty values")

    def _normalize(self, record: dict) -> None:
        if record.get("last_name"):
            record["last_name"] = str(record["last_name"]).strip().upper()
        if "informed_consent_given" in record:
            if not record.get("informed_consent_given"):
                for field in (
                    "informed_consent_date",
                    "partner_data_sharing_consent",
                    "consent_document_id",
                ):
                    if field in record or record.get(field) is not None:
                        record[field] = None
            else:
                doc_id = record.get("consent_document_id")
                if doc_id is None or (isinstance(doc_id, str) and not doc_id.strip()):
                    validation_error(
                        "consent_document_id is required when informed_consent_given is True"
                    )

    def construct_search_text(self, payload: dict, extra: list[str] = None) -> str:
        _logger.info("Constructing search text for refugee")
        keys = [
            "functional_record_id",
            "foundational_id",
            "first_name",
            "middle_name",
            "last_name",
            "given_name",
            "gender",
            "birth_date",
            "place_of_birth",
            "country_of_origin",
            "nationality",
            "marital_status",
            "legal_status",
            "security_screening_status",
            "languages_known",
            "current_region",
            "current_settlement",
        ]
        return build_search_text(payload, keys, extra)

    def construct_record_name(self, payload: dict, extra: list[str] = None) -> str:
        _logger.info("Constructing record name for refugee")
        parts = []
        if extra:
            parts.extend(str(item).strip() for item in extra if str(item).strip())
        for key in ("given_name", "first_name", "middle_name", "last_name"):
            val = str(payload.get(key) or "").strip()
            if val and val not in parts:
                parts.append(val)
        return " ".join(parts).strip() or fallback_record_name(payload, "Refugee")

    def construct_intake_record_name(
        self, payload: dict, extra: list[str] = None
    ) -> str:
        name = self.construct_record_name(payload, extra)
        app_ref = str(payload.get("application_reference") or "").strip()
        if app_ref and app_ref not in name:
            return f"{name} ({app_ref})".strip()
        return name
