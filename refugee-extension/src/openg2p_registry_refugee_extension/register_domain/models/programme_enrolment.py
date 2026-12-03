from datetime import date

from openg2p_registry_core.models import G2PRegister, G2PRegisterHistory
from openg2p_registry_core.models.g2p_intake_form import G2PIntakeForm
from sqlalchemy import Date, String
from sqlalchemy.orm import Mapped, mapped_column

from ..services import G2PRegisterDomainServiceProgrammeEnrolment
from .enums import ExitReasonEnum, ProgrammeEnum


class G2PProgrammeEnrolment:
    """Domain attributes for Refugee ProgrammeEnrolment TABLE register (Targeting & Eligibility, M04/M05).

    One row per programme a refugee is enrolled in.
    """

    programme: Mapped[ProgrammeEnum] = mapped_column(String, nullable=True)  # M04
    enrolment_date: Mapped[date] = mapped_column(Date, nullable=True)  # M05
    exit_date: Mapped[date] = mapped_column(Date, nullable=True)  # M05
    exit_reason: Mapped[ExitReasonEnum] = mapped_column(String, nullable=True)  # M05


class G2PRegisterProgrammeEnrolment(G2PRegister, G2PProgrammeEnrolment):
    __tablename__ = "g2p_register_programme_enrolments"

    def get_search_text_fields(self) -> str:
        return G2PRegisterDomainServiceProgrammeEnrolment().construct_search_text(
            self.to_dict()
        )

    def get_record_name_fields(self) -> str:
        return G2PRegisterDomainServiceProgrammeEnrolment().construct_record_name(
            self.to_dict()
        )


class G2PRegisterHistoryProgrammeEnrolment(G2PRegisterHistory, G2PProgrammeEnrolment):
    __tablename__ = "g2p_register_history_programme_enrolments"


class G2PIntakeFormProgrammeEnrolment(G2PIntakeForm, G2PRegister, G2PProgrammeEnrolment):
    __tablename__ = "g2p_intake_form_programme_enrolments"

    def get_search_text_fields(self) -> str:
        return G2PRegisterDomainServiceProgrammeEnrolment().construct_search_text(
            self.to_dict()
        )

    def get_record_name_fields(self) -> str:
        return G2PRegisterDomainServiceProgrammeEnrolment().construct_record_name(
            self.to_dict()
        )
