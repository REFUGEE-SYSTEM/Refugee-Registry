from datetime import date

from openg2p_registry_core.models import (
    G2PGeo,
    G2PGeoHistory,
    G2PPerson,
    G2PPersonHistory,
    G2PRegister,
    G2PRegisterHistory,
)
from openg2p_registry_core.models.g2p_intake_form import G2PIntakeForm
from sqlalchemy import Boolean, Date, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from ..services import G2PRegisterDomainServiceRefugee
from .enums import (
    AuthResultEnum,
    HighestEducationLevelEnum,
    LegalStatusEnum,
    ReligionEnum,
    SecurityScreeningEnum,
    UnaccompaniedChildEnum,
    WashingtonGroupAnswerEnum,
)

# TODO: Biometrics (C01 facial photo, C02 fingerprints, C05 last biometric verification date)
# are out of scope for this demo build and deferred to a separate integration step.


class G2PRefugee:
    """Domain attributes for Refugee individual (Uganda mandatory model + preserved legacy columns)."""

    # Legacy columns (preserved, never dropped)
    country_of_origin: Mapped[str] = mapped_column(String, nullable=True)  # B08
    fathers_name: Mapped[str] = mapped_column(String, nullable=True)
    mothers_name: Mapped[str] = mapped_column(String, nullable=True)
    highest_education_level: Mapped[HighestEducationLevelEnum] = mapped_column(
        String, nullable=True
    )
    last_occupation: Mapped[str] = mapped_column(String, nullable=True)
    religion: Mapped[ReligionEnum] = mapped_column(String, nullable=True)
    languages_known: Mapped[list] = mapped_column(JSONB, nullable=True)  # B11
    place_of_birth: Mapped[str] = mapped_column(String, nullable=True)  # B07

    # Uganda Mandatory Individual attributes
    arrival_date: Mapped[date] = mapped_column(Date, nullable=True)  # A03
    current_region: Mapped[str] = mapped_column(String, nullable=True)
    current_settlement: Mapped[str] = mapped_column(String, nullable=True)
    is_birth_date_estimated: Mapped[bool] = mapped_column(Boolean, nullable=True)  # B06
    # Age in full years, derived from birth_date on every save (never entered by users).
    # Refresh stored values with scripts/upgrade-refugee-age.sh --yes.
    age: Mapped[int] = mapped_column(Integer, nullable=True)
    nationality: Mapped[str] = mapped_column(String, nullable=True)  # B09
    legal_status: Mapped[LegalStatusEnum] = mapped_column(String, nullable=True)  # E01
    rsd_application_date: Mapped[date] = mapped_column(Date, nullable=True)  # E03
    security_screening_status: Mapped[SecurityScreeningEnum] = mapped_column(
        String, nullable=True
    )  # E07
    unaccompanied_separated_status: Mapped[UnaccompaniedChildEnum] = mapped_column(
        String, nullable=True
    )  # I02
    # Only kept when unaccompanied_separated_status is UNACCOMPANIED or SEPARATED.
    child_count: Mapped[int] = mapped_column(Integer, nullable=True)
    wg_seeing: Mapped[WashingtonGroupAnswerEnum] = mapped_column(String, nullable=True)  # J01
    wg_hearing: Mapped[WashingtonGroupAnswerEnum] = mapped_column(String, nullable=True)  # J01
    wg_walking: Mapped[WashingtonGroupAnswerEnum] = mapped_column(String, nullable=True)  # J01
    wg_remembering: Mapped[WashingtonGroupAnswerEnum] = mapped_column(String, nullable=True)  # J01
    wg_self_care: Mapped[WashingtonGroupAnswerEnum] = mapped_column(String, nullable=True)  # J01
    wg_communicating: Mapped[WashingtonGroupAnswerEnum] = mapped_column(String, nullable=True)  # J01
    has_serious_medical_condition: Mapped[bool] = mapped_column(Boolean, nullable=True)  # J02
    # Targeting & Eligibility (M04/M05) lives in the ProgrammeEnrolment TABLE register.
    auth_result: Mapped[AuthResultEnum] = mapped_column(String, nullable=True)  # O02 (not exposed in UI)
    informed_consent_given: Mapped[bool] = mapped_column(Boolean, nullable=True)  # P01
    informed_consent_date: Mapped[date] = mapped_column(Date, nullable=True)  # P01
    partner_data_sharing_consent: Mapped[list] = mapped_column(JSONB, nullable=True)  # P02
    consent_document_id: Mapped[str] = mapped_column(String, nullable=True)  # P03

    # Household Details section (stored on refugee record; not a separate register)
    has_household: Mapped[bool] = mapped_column(Boolean, nullable=True)
    household_size: Mapped[int] = mapped_column(Integer, nullable=True)
    number_of_males: Mapped[int] = mapped_column(Integer, nullable=True)
    number_of_females: Mapped[int] = mapped_column(Integer, nullable=True)
    number_of_children_under_18: Mapped[int] = mapped_column(Integer, nullable=True)
    is_head_of_household: Mapped[bool] = mapped_column(Boolean, nullable=True)
    relationship_to_head: Mapped[str] = mapped_column(String, nullable=True)
    household_phone: Mapped[str] = mapped_column(String, nullable=True)
    household_address: Mapped[str] = mapped_column(String, nullable=True)


class G2PRegisterRefugee(G2PRegister, G2PPerson, G2PGeo, G2PRefugee):
    __tablename__ = "g2p_register_refugees"

    def get_record_name_fields(self) -> str:
        """Return refugee fields used to build record_name."""
        return G2PRegisterDomainServiceRefugee().construct_record_name(self.to_dict())

    def get_search_text_fields(self) -> str:
        """Return refugee fields used to build search_text."""
        return G2PRegisterDomainServiceRefugee().construct_search_text(self.to_dict())


class G2PRegisterHistoryRefugee(
    G2PRegisterHistory, G2PPersonHistory, G2PGeoHistory, G2PRefugee
):
    __tablename__ = "g2p_register_history_refugees"


class G2PIntakeFormRefugee(
    G2PIntakeForm, G2PRegister, G2PPerson, G2PGeo, G2PRefugee
):
    __tablename__ = "g2p_intake_form_refugees"

    def get_record_name_fields(self) -> str:
        """Return refugee fields used to build record_name."""
        return G2PRegisterDomainServiceRefugee().construct_record_name(self.to_dict())

    def get_search_text_fields(self) -> str:
        """Return refugee fields used to build search_text."""
        return G2PRegisterDomainServiceRefugee().construct_search_text(self.to_dict())
