from openg2p_registry_core.models import G2PRegister, G2PRegisterHistory
from openg2p_registry_core.models.g2p_intake_form import G2PIntakeForm
from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from ..services import G2PRegisterDomainServiceUASCChild
from .enums import UnaccompaniedChildEnum


class G2PUASCChild:
    """Domain attributes for Refugee UASCChild TABLE register."""

    unaccompanied_separated_status: Mapped[UnaccompaniedChildEnum] = mapped_column(
        String, nullable=True
    )
    child_count: Mapped[int] = mapped_column(Integer, nullable=True)


class G2PRegisterUASCChild(G2PRegister, G2PUASCChild):
    __tablename__ = "g2p_register_uasc_childs"

    def get_search_text_fields(self) -> str:
        return G2PRegisterDomainServiceUASCChild().construct_search_text(
            self.to_dict()
        )

    def get_record_name_fields(self) -> str:
        return G2PRegisterDomainServiceUASCChild().construct_record_name(
            self.to_dict()
        )


class G2PRegisterHistoryUASCChild(G2PRegisterHistory, G2PUASCChild):
    __tablename__ = "g2p_register_history_uasc_childs"


class G2PIntakeFormUASCChild(G2PIntakeForm, G2PRegister, G2PUASCChild):
    __tablename__ = "g2p_intake_form_uasc_childs"

    def get_search_text_fields(self) -> str:
        return G2PRegisterDomainServiceUASCChild().construct_search_text(
            self.to_dict()
        )

    def get_record_name_fields(self) -> str:
        return G2PRegisterDomainServiceUASCChild().construct_record_name(
            self.to_dict()
        )
