"""Photo upload and public presigned-URL support for Refugee Registry.

1. Re-signs MinIO presigned GET URLs with MINIO_PUBLIC_ENDPOINT (when set) so
   browsers can fetch objects from localhost:<REFUGEE_MINIO_PORT> instead of
   the Docker-internal `minio:9000` hostname.
2. Syncs section documents labeled `"photo"` to `record_image_document_id` on
   `g2p_intake_form_refugees` and `g2p_register_refugees` during intake save
   and approval, and falls back to `"photo"` in `documents` on record read.
"""

from __future__ import annotations

import logging
import os
from datetime import timedelta

from minio import Minio
from sqlalchemy import text

from .register_domain.constants import REGISTER_IDS
from .register_domain.services.location_lookup import validate_and_normalize_location

_logger = logging.getLogger(__name__)
_INSTALLED = False
_MINIO_PATCHED = False


def _patch_minio_public_url() -> None:
    global _MINIO_PATCHED
    if _MINIO_PATCHED:
        return
    _MINIO_PATCHED = True
    from openg2p_registry_core.helpers.document.minio_client import MinioClient

    orig_init = MinioClient.__init__
    orig_get_url = MinioClient.get_url

    def patched_init(
        self,
        endpoint: str,
        access_key: str,
        secret_key: str,
        secure: bool,
        read_access_key=None,
        read_secret_key=None,
    ):
        orig_init(
            self,
            endpoint=endpoint,
            access_key=access_key,
            secret_key=secret_key,
            secure=secure,
            read_access_key=read_access_key,
            read_secret_key=read_secret_key,
        )
        public_ep = os.environ.get("MINIO_PUBLIC_ENDPOINT", "").strip()
        if public_ep:
            public_ep = public_ep.removeprefix("http://").removeprefix("https://").rstrip("/")
            self._public_client = Minio(
                endpoint=public_ep,
                access_key=read_access_key or access_key,
                secret_key=read_secret_key or secret_key,
                secure=secure,
                region="us-east-1",
            )
        else:
            self._public_client = None

    def _get_public_client(self):
        client = getattr(self, "_public_client", None)
        if client is not None:
            return client
        public_ep = os.environ.get("MINIO_PUBLIC_ENDPOINT", "").strip()
        if not public_ep:
            return None
        public_ep = public_ep.removeprefix("http://").removeprefix("https://").rstrip("/")
        creds = self.readonly_client._provider.retrieve()
        secure = self.readonly_client._base_url.is_https
        client = Minio(
            endpoint=public_ep,
            access_key=creds.access_key,
            secret_key=creds.secret_key,
            secure=secure,
            region="us-east-1",
        )
        self._public_client = client
        return client

    def patched_get_url(
        self,
        document_store_id: str,
        bucket,
        expires: timedelta = timedelta(hours=1),
    ) -> str:
        client = _get_public_client(self)
        if client is not None:
            return client.presigned_get_object(
                bucket_name=bucket,
                object_name=document_store_id,
                expires=expires,
            )
        return orig_get_url(self, document_store_id, bucket, expires=expires)

    if getattr(MinioClient.get_url, "_refugee_photo_patched", False):
        return
    patched_get_url._refugee_photo_patched = True
    MinioClient.__init__ = patched_init
    MinioClient.get_url = patched_get_url


_SECTION_DOC_COLUMN_MAP = (
    ("photo", "record_image_document_id"),
    ("consent_document", "consent_document_id"),
)


def _extract_doc_ids_by_label(documents, target_label: str) -> list[str]:
    """Extract all document_ids matching target_label from objects, dicts, or (doc_id, label) tuples."""
    ids: list[str] = []
    for doc in documents or []:
        if isinstance(doc, (tuple, list)) and len(doc) >= 2:
            doc_id, label = doc[0], doc[1]
        else:
            label = getattr(doc, "label", None)
            if label is None and isinstance(doc, dict):
                label = doc.get("label")
            doc_id = getattr(doc, "document_id", None)
            if doc_id is None and isinstance(doc, dict):
                doc_id = doc.get("document_id")
        if label == target_label and doc_id:
            ids.append(str(doc_id))
    return ids


def _extract_doc_id_by_label(documents, target_label: str) -> str | None:
    ids = _extract_doc_ids_by_label(documents, target_label)
    return ids[-1] if ids else None


async def _pick_latest_doc_id(session, doc_ids: list[str]) -> str | None:
    if not doc_ids:
        return None
    if len(doc_ids) == 1:
        return doc_ids[0]
    row = (
        await session.execute(
            text(
                "SELECT document_id FROM g2p_registry_documents "
                "WHERE document_id = ANY(:ids) "
                "ORDER BY created_at DESC NULLS LAST LIMIT 1"
            ),
            {"ids": doc_ids},
        )
    ).first()
    return str(row[0]) if row else doc_ids[-1]


def _patch_intake_and_register_photo_sync() -> None:
    from openg2p_registry_core.services.g2p_register_service import G2PRegisterService
    from openg2p_registry_core.services.intake_form_data_service import G2PIntakeFormDataService

    refugee_reg_id = REGISTER_IDS["Refugee"]

    orig_upsert_sub_docs = G2PIntakeFormDataService._upsert_submission_section_documents
    orig_upsert_live_docs = G2PIntakeFormDataService._upsert_live_documents

    async def _sync_doc_columns(
        session, table_name: str, key_col: str, rec_id: str, documents
    ) -> None:
        if table_name not in ("g2p_intake_form_refugees", "g2p_register_refugees"):
            raise ValueError(f"Unsupported sync table: {table_name}")
        if key_col not in ("internal_record_id", "submission_id"):
            raise ValueError(f"Unsupported sync key column: {key_col}")
        for label, col_name in _SECTION_DOC_COLUMN_MAP:
            doc_ids = _extract_doc_ids_by_label(documents, label)
            doc_id = await _pick_latest_doc_id(session, doc_ids)
            if doc_id:
                await session.execute(
                    text(
                        f"UPDATE {table_name} "
                        f"SET {col_name} = :doc_id "
                        f"WHERE {key_col}::text = :rec_id"
                    ),
                    {"doc_id": doc_id, "rec_id": rec_id},
                )

    if not getattr(orig_upsert_sub_docs, "_refugee_photo_patched", False):
        async def patched_upsert_sub_docs(self, submission, section_id, documents, session):
            await orig_upsert_sub_docs(self, submission, section_id, documents, session)
            if getattr(submission, "register_id", None) == refugee_reg_id:
                await _sync_doc_columns(
                    session,
                    "g2p_intake_form_refugees",
                    "submission_id",
                    str(submission.submission_id),
                    documents,
                )

        patched_upsert_sub_docs._refugee_photo_patched = True
        G2PIntakeFormDataService._upsert_submission_section_documents = patched_upsert_sub_docs

    if not getattr(orig_upsert_live_docs, "_refugee_photo_patched", False):
        async def patched_upsert_live_docs(
            self, submission, section, internal_record_id, documents, session
        ):
            await orig_upsert_live_docs(
                self, submission, section, internal_record_id, documents, session
            )
            if getattr(submission, "register_id", None) == refugee_reg_id:
                await _sync_doc_columns(
                    session,
                    "g2p_register_refugees",
                    "internal_record_id",
                    str(internal_record_id),
                    documents,
                )
                row = (
                    await session.execute(
                        text(
                            "SELECT current_region, current_settlement "
                            "FROM g2p_register_refugees "
                            "WHERE internal_record_id = :rec_id"
                        ),
                        {"rec_id": str(internal_record_id)},
                    )
                ).mappings().first()
                if row:
                    loc = {
                        "current_region": row["current_region"],
                        "current_settlement": row["current_settlement"],
                    }
                    validate_and_normalize_location(
                        loc,
                        strict=False,
                        submission_id=str(getattr(submission, "submission_id", "")),
                    )
                    if (
                        loc["current_region"] != row["current_region"]
                        or loc["current_settlement"] != row["current_settlement"]
                    ):
                        await session.execute(
                            text(
                                "UPDATE g2p_register_refugees "
                                "SET current_region = :reg, current_settlement = :settle "
                                "WHERE internal_record_id = :rec_id"
                            ),
                            {
                                "reg": loc["current_region"],
                                "settle": loc["current_settlement"],
                                "rec_id": str(internal_record_id),
                            },
                        )

        patched_upsert_live_docs._refugee_photo_patched = True
        G2PIntakeFormDataService._upsert_live_documents = patched_upsert_live_docs

    if hasattr(G2PRegisterService, "get_record_data") and not getattr(
        G2PRegisterService.get_record_data, "_refugee_photo_patched", False
    ):
        orig_get_record_data = G2PRegisterService.get_record_data

        async def patched_get_record_data(self, *args, **kwargs):
            res = await orig_get_record_data(self, *args, **kwargs)
            if res is not None:
                docs = getattr(res, "documents", None) or []
                if not getattr(res, "record_image_document_id", None):
                    photo_id = _extract_doc_id_by_label(docs, "photo")
                    if photo_id:
                        res.record_image_document_id = photo_id
                        for doc in docs:
                            if getattr(doc, "document_id", None) == photo_id and getattr(
                                doc, "presigned_url", None
                            ):
                                res.record_image_url = doc.presigned_url
                                break
                if not getattr(res, "consent_document_id", None):
                    consent_id = _extract_doc_id_by_label(docs, "consent_document")
                    if consent_id:
                        res.consent_document_id = consent_id
            return res

        patched_get_record_data._refugee_photo_patched = True
        G2PRegisterService.get_record_data = patched_get_record_data


def install_photo_support() -> None:
    global _INSTALLED
    if _INSTALLED:
        return
    _INSTALLED = True
    _patch_minio_public_url()
    _patch_intake_and_register_photo_sync()
    _logger.info("Installed refugee photo upload and public MinIO URL support")
