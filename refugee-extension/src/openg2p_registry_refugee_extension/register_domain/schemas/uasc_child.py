from typing import Optional

from openg2p_registry_core.schemas import (
    G2PIntakeFormSchemaBase,
    G2PRegisterBaseSchema,
    G2PRegisterHistorySchema,
)

from ..models.enums import UnaccompaniedChildEnum


class G2PSchemaUASCChild:
    unaccompanied_separated_status: Optional[UnaccompaniedChildEnum] = None
    child_count: Optional[int] = None


class G2PRegisterSchemaUASCChild(G2PRegisterBaseSchema, G2PSchemaUASCChild):
    """Schema for UASCChild register."""


class G2PRegisterHistorySchemaUASCChild(
    G2PRegisterHistorySchema, G2PSchemaUASCChild
):
    """Schema for UASCChild history."""


class G2PIntakeFormSchemaUASCChild(
    G2PIntakeFormSchemaBase, G2PRegisterBaseSchema, G2PSchemaUASCChild
):
    """Schema for UASCChild intake form."""
