from datetime import date
from typing import Optional

from openg2p_registry_core.schemas import (
    G2PIntakeFormSchemaBase,
    G2PRegisterBaseSchema,
    G2PRegisterHistorySchema,
)

from ..models.enums import ExitReasonEnum, ProgrammeEnum


class G2PSchemaProgrammeEnrolment:
    programme: Optional[ProgrammeEnum] = None
    enrolment_date: Optional[date] = None
    exit_date: Optional[date] = None
    exit_reason: Optional[ExitReasonEnum] = None


class G2PRegisterSchemaProgrammeEnrolment(G2PRegisterBaseSchema, G2PSchemaProgrammeEnrolment):
    """Schema for ProgrammeEnrolment register."""


class G2PRegisterHistorySchemaProgrammeEnrolment(
    G2PRegisterHistorySchema, G2PSchemaProgrammeEnrolment
):
    """Schema for ProgrammeEnrolment history."""


class G2PIntakeFormSchemaProgrammeEnrolment(
    G2PIntakeFormSchemaBase, G2PRegisterBaseSchema, G2PSchemaProgrammeEnrolment
):
    """Schema for ProgrammeEnrolment intake form."""
