from datetime import date
from typing import Optional

from openg2p_registry_core.schemas import (
    G2PGeoHistorySchema,
    G2PGeoSchema,
    G2PIntakeFormSchemaBase,
    G2PPersonHistorySchema,
    G2PPersonSchema,
    G2PRegisterBaseSchema,
    G2PRegisterHistorySchema,
)

from ..models.enums import (
    AuthResultEnum,
    HighestEducationLevelEnum,
    LegalStatusEnum,
    ReligionEnum,
    SecurityScreeningEnum,
    UnaccompaniedChildEnum,
    WashingtonGroupAnswerEnum,
)
from .geo_address_lines import G2PGeoAddressLinesSchema


class G2PSchemaRefugee:
    country_of_origin: Optional[str] = None
    fathers_name: Optional[str] = None
    mothers_name: Optional[str] = None
    highest_education_level: Optional[HighestEducationLevelEnum] = None
    last_occupation: Optional[str] = None
    religion: Optional[ReligionEnum] = None
    languages_known: Optional[list[str]] = None
    place_of_birth: Optional[str] = None

    arrival_date: Optional[date] = None
    current_region: Optional[str] = None
    current_settlement: Optional[str] = None
    is_birth_date_estimated: Optional[bool] = None
    age: Optional[int] = None
    nationality: Optional[str] = None
    legal_status: Optional[LegalStatusEnum] = None
    rsd_application_date: Optional[date] = None
    security_screening_status: Optional[SecurityScreeningEnum] = None
    unaccompanied_separated_status: Optional[UnaccompaniedChildEnum] = None
    child_count: Optional[int] = None
    wg_seeing: Optional[WashingtonGroupAnswerEnum] = None
    wg_hearing: Optional[WashingtonGroupAnswerEnum] = None
    wg_walking: Optional[WashingtonGroupAnswerEnum] = None
    wg_remembering: Optional[WashingtonGroupAnswerEnum] = None
    wg_self_care: Optional[WashingtonGroupAnswerEnum] = None
    wg_communicating: Optional[WashingtonGroupAnswerEnum] = None
    has_serious_medical_condition: Optional[bool] = None
    auth_result: Optional[AuthResultEnum] = None
    informed_consent_given: Optional[bool] = None
    informed_consent_date: Optional[date] = None
    partner_data_sharing_consent: Optional[list[str]] = None
    consent_document_id: Optional[str] = None

    # Household Details section
    has_household: Optional[bool] = None
    household_size: Optional[int] = None
    number_of_males: Optional[int] = None
    number_of_females: Optional[int] = None
    number_of_children_under_18: Optional[int] = None
    is_head_of_household: Optional[bool] = None
    relationship_to_head: Optional[str] = None
    household_phone: Optional[str] = None
    household_address: Optional[str] = None


class G2PRegisterSchemaRefugee(
    G2PRegisterBaseSchema,
    G2PPersonSchema,
    G2PGeoSchema,
    G2PGeoAddressLinesSchema,
    G2PSchemaRefugee,
):
    """Schema for Refugee register."""


class G2PRegisterHistorySchemaRefugee(
    G2PRegisterHistorySchema, G2PPersonHistorySchema, G2PGeoHistorySchema, G2PSchemaRefugee
):
    """Schema for Refugee history."""


class G2PIntakeFormSchemaRefugee(
    G2PIntakeFormSchemaBase,
    G2PRegisterBaseSchema,
    G2PPersonSchema,
    G2PGeoSchema,
    G2PGeoAddressLinesSchema,
    G2PSchemaRefugee,
):
    """Schema for Refugee intake form."""
