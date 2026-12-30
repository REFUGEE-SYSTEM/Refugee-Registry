-- Refugee Registry Documents (idempotent)
INSERT INTO "public"."g2p_registry_documents" (
    "document_id", "document_store_id", "bucket", "source_filename", "created_by", "created_at"
) VALUES (
    'file_import_to_refugee_intake_document',
    'refugee_file_import_intake.j2',
    'templates',
    'refugee_file_import_intake.j2',
    'seeder',
    now()
)
ON CONFLICT ("document_id") DO UPDATE SET
    "document_store_id" = EXCLUDED."document_store_id",
    "bucket" = EXCLUDED."bucket",
    "source_filename" = EXCLUDED."source_filename",
    "created_by" = EXCLUDED."created_by";
