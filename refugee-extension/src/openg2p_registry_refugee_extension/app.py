# ruff: noqa: E402
import asyncio
import logging

from .config import Settings

_config = Settings.get_config()

from openg2p_fastapi_common.app import Initializer as BaseInitializer
from openg2p_fastapi_common.context import dbengine
from openg2p_registry_core.app import Initializer as CoreInitializer
from sqlalchemy import text
from sqlalchemy.dialects import postgresql

from .photo_support import install_photo_support

from .register_domain.models import (
    G2PIntakeFormIdentityDocument,
    G2PIntakeFormProgrammeEnrolment,
    G2PIntakeFormRefugee,
    G2PIntakeFormSpecificNeeds,
    G2PIntakeFormUASCChild,
    G2PRegisterHistoryIdentityDocument,
    G2PRegisterHistoryProgrammeEnrolment,
    G2PRegisterHistoryRefugee,
    G2PRegisterHistorySpecificNeeds,
    G2PRegisterHistoryUASCChild,
    G2PRegisterIdentityDocument,
    G2PRegisterProgrammeEnrolment,
    G2PRegisterRefugee,
    G2PRegisterSpecificNeeds,
    G2PRegisterUASCChild,
)
from .register_domain.services import (
    G2PRegisterDomainServiceIdentityDocument,
    G2PRegisterDomainServiceProgrammeEnrolment,
    G2PRegisterDomainServiceRefugee,
    G2PRegisterDomainServiceSpecificNeeds,
    G2PRegisterDomainServiceUASCChild,
)

_logger = logging.getLogger(_config.logging_default_logger_name)


async def add_missing_columns(model) -> list[str]:
    """Add the model's columns that its existing table lacks; return their names."""
    table = model.__table__
    dialect = postgresql.dialect()
    async with dbengine.get().begin() as conn:
        existing = set(
            (
                await conn.execute(
                    text(
                        "SELECT column_name FROM information_schema.columns "
                        "WHERE table_schema = current_schema() AND table_name = :name"
                    ),
                    {"name": table.name},
                )
            ).scalars()
        )
        if not existing:
            return []
        added = []
        for column in table.columns:
            if column.name in existing:
                continue
            ddl = (
                f'ALTER TABLE "{table.name}" ADD COLUMN IF NOT EXISTS "{column.name}" '
                + column.type.compile(dialect=dialect)
            )
            default = column.server_default
            if default is not None:
                value = getattr(default.arg, "text", default.arg)
                ddl += f" DEFAULT {value}"
                if not column.nullable:
                    ddl += " NOT NULL"
            await conn.execute(text(ddl))
            added.append(column.name)
    if added:
        _logger.info("Added columns to %s: %s", table.name, added)
    return added


# Refugee columns retired from the domain model. Targeting & Eligibility moved to the
# ProgrammeEnrolment TABLE register; Record Lifecycle (Q01, Q03, Q04, F07) was removed.
RETIRED_TARGETING_COLUMNS = ("programmes_enrolled", "enrolment_date", "exit_date", "exit_reason")
RETIRED_LIFECYCLE_COLUMNS = (
    "lifecycle_status",
    "presence_status",
    "duplicate_check_result",
    "last_updated_at",
    "last_updated_by",
)
RETIRED_REFUGEE_COLUMNS = RETIRED_TARGETING_COLUMNS + RETIRED_LIFECYCLE_COLUMNS
REFUGEE_TABLES = (
    G2PRegisterRefugee.__tablename__,
    G2PRegisterHistoryRefugee.__tablename__,
    G2PIntakeFormRefugee.__tablename__,
)
MIGRATION_ACTOR = "targeting-migration"
_RETIRE_LOCK_KEY = "refugee-extension:retire-refugee-columns"


async def _table_columns(conn, table_name: str) -> set[str]:
    return set(
        (
            await conn.execute(
                text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema = current_schema() AND table_name = :name"
                ),
                {"name": table_name},
            )
        ).scalars()
    )


def _copy_targeting_sql(refugee_cols: set[str]) -> str:
    """One enrolment row per programme in programmes_enrolled (one programme-less row
    when only dates/exit reason were set). Row ids are derived from the refugee id and
    programme, so a rerun inserts nothing new."""

    def col(name: str, cast: str) -> str:
        return f"r.{name}" if name in refugee_cols else f"NULL::{cast}"

    progs = col("programmes_enrolled", "jsonb")
    enrol, exit_d, reason = col("enrolment_date", "date"), col("exit_date", "date"), col("exit_reason", "varchar")
    has_progs = f"COALESCE(jsonb_typeof({progs}) = 'array' AND jsonb_array_length({progs}) > 0, false)"
    target = G2PRegisterProgrammeEnrolment.__tablename__
    return f"""
        INSERT INTO "{target}" (
            internal_record_id, link_internal_record_id, record_name, search_text,
            record_status, created_by, created_at, last_approved_by, last_approved_at,
            programme, enrolment_date, exit_date, exit_reason
        )
        SELECT
            md5(r.internal_record_id || '|programme-enrolment|' || COALESCE(p.programme, ''))::uuid::text,
            r.internal_record_id,
            COALESCE(p.programme, 'ProgrammeEnrolment'),
            NULLIF(concat_ws(' ', p.programme, {reason}), ''),
            'ACTIVE',
            :actor,
            now() AT TIME ZONE 'utc',
            COALESCE(r.last_approved_by, :actor),
            COALESCE(r.last_approved_at, now() AT TIME ZONE 'utc'),
            p.programme,
            {enrol},
            {exit_d},
            {reason}
        FROM "{G2PRegisterRefugee.__tablename__}" r
        CROSS JOIN LATERAL (
            SELECT value AS programme
            FROM jsonb_array_elements_text(CASE WHEN {has_progs} THEN {progs} ELSE '[]'::jsonb END)
            UNION ALL
            SELECT NULL::text
            WHERE NOT {has_progs}
              AND ({enrol} IS NOT NULL OR {exit_d} IS NOT NULL OR {reason} IS NOT NULL)
        ) p
        ON CONFLICT (internal_record_id) DO NOTHING
    """


async def migrate_retired_refugee_columns() -> None:
    """Move legacy targeting values into ProgrammeEnrolment rows, then drop retired columns.

    Idempotent, and serialized with an advisory lock because every API worker runs the
    migration at start-up. Once the columns are gone this is a no-op.
    """
    async with dbengine.get().begin() as conn:
        await conn.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": _RETIRE_LOCK_KEY})
        refugee_cols = await _table_columns(conn, G2PRegisterRefugee.__tablename__)
        if refugee_cols & set(RETIRED_TARGETING_COLUMNS):
            result = await conn.execute(text(_copy_targeting_sql(refugee_cols)), {"actor": MIGRATION_ACTOR})
            _logger.info("Copied %s targeting values into programme enrolments", result.rowcount)
        for table_name in REFUGEE_TABLES:
            existing = await _table_columns(conn, table_name)
            dropped = [c for c in RETIRED_REFUGEE_COLUMNS if c in existing]
            for column in dropped:
                await conn.execute(text(f'ALTER TABLE "{table_name}" DROP COLUMN IF EXISTS "{column}"'))
            if dropped:
                _logger.info("Dropped retired columns from %s: %s", table_name, dropped)


# Tables of the five legacy TABLE registers (DisplacementHistory, Relative, Address,
# EducationRecord, OccupationSkill) removed from the domain model. Each is dropped only
# while empty, so a database that holds data in one keeps it (and logs a warning).
RETIRED_REGISTER_TABLES = tuple(
    f"g2p_{kind}_{name}"
    for name in (
        "displacement_histories",
        "relatives",
        "addresses",
        "education_records",
        "occupation_skills",
    )
    for kind in ("register", "register_history", "intake_form")
)
_DROP_LEGACY_LOCK_KEY = "refugee-extension:drop-retired-register-tables"


async def drop_retired_register_tables() -> None:
    async with dbengine.get().begin() as conn:
        await conn.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": _DROP_LEGACY_LOCK_KEY}
        )
        for table_name in RETIRED_REGISTER_TABLES:
            exists = (
                await conn.execute(text("SELECT to_regclass(:name) IS NOT NULL"), {"name": table_name})
            ).scalar()
            if not exists:
                continue
            has_rows = (await conn.execute(text(f'SELECT EXISTS (SELECT 1 FROM "{table_name}")'))).scalar()
            if has_rows:
                _logger.warning("Kept retired table %s: it still holds rows", table_name)
                continue
            await conn.execute(text(f'DROP TABLE "{table_name}"'))
            _logger.info("Dropped retired empty table %s", table_name)


class Initializer(BaseInitializer):
    def initialize(self, **kwargs):
        super().initialize()
        CoreInitializer().initialize()
        install_photo_support()

        G2PRegisterDomainServiceRefugee()
        G2PRegisterDomainServiceIdentityDocument()
        G2PRegisterDomainServiceSpecificNeeds()
        G2PRegisterDomainServiceProgrammeEnrolment()
        G2PRegisterDomainServiceUASCChild()

    def migrate_database(self, args):
        async def migrate():
            _logger.info("Migrating refugee extension database")

            for model in (
                G2PRegisterRefugee,
                G2PRegisterHistoryRefugee,
                G2PIntakeFormRefugee,
                G2PRegisterIdentityDocument,
                G2PRegisterHistoryIdentityDocument,
                G2PIntakeFormIdentityDocument,
                G2PRegisterSpecificNeeds,
                G2PRegisterHistorySpecificNeeds,
                G2PIntakeFormSpecificNeeds,
                G2PRegisterProgrammeEnrolment,
                G2PRegisterHistoryProgrammeEnrolment,
                G2PIntakeFormProgrammeEnrolment,
                G2PRegisterUASCChild,
                G2PRegisterHistoryUASCChild,
                G2PIntakeFormUASCChild,
            ):
                await model.create_migrate()
                await add_missing_columns(model)

            await migrate_retired_refugee_columns()
            await drop_retired_register_tables()

        asyncio.run(migrate())
