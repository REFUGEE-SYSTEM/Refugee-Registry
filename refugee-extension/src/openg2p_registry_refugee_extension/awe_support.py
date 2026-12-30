"""Patch G2PAweIntegrationService so background intake ingestion resolves a service bearer token."""

from __future__ import annotations

import logging

_logger = logging.getLogger(__name__)
_AWE_PATCHED = False


def _patch_awe_intake_service_token() -> None:
    """Allow start_intake_submission_workflow to fall back to _resolve_service_bearer_token when bearer_token is omitted (e.g. Celery ingestion)."""
    global _AWE_PATCHED
    if _AWE_PATCHED:
        return
    try:
        from openg2p_registry_core.services.g2p_awe_integration_service import (
            G2PAweIntegrationService,
        )
    except ImportError:
        return

    orig_start_intake = G2PAweIntegrationService.start_intake_submission_workflow
    if getattr(orig_start_intake, "_refugee_service_token_patched", False):
        _AWE_PATCHED = True
        return

    async def patched_start_intake_submission_workflow(
        self,
        session,
        submission,
        *,
        bearer_token: str | None,
        requester: str | None,
        record_name: str | None = None,
        register_mnemonic: str | None = None,
        intake_form_mnemonic: str | None = None,
        source_data: list[dict] | None = None,
    ) -> None:
        token = (bearer_token or "").strip()
        if not token and self._awe_enabled():
            resolved = await self._resolve_service_bearer_token()
            if resolved:
                bearer_token = resolved
        return await orig_start_intake(
            self,
            session,
            submission,
            bearer_token=bearer_token,
            requester=requester,
            record_name=record_name,
            register_mnemonic=register_mnemonic,
            intake_form_mnemonic=intake_form_mnemonic,
            source_data=source_data,
        )

    patched_start_intake_submission_workflow._refugee_service_token_patched = True
    G2PAweIntegrationService.start_intake_submission_workflow = (
        patched_start_intake_submission_workflow
    )
    _AWE_PATCHED = True
    _logger.info(
        "Patched G2PAweIntegrationService.start_intake_submission_workflow with service bearer token fallback"
    )
