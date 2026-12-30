INSERT INTO "public"."incoming_templates" (
    "template_id", "register_id", "data_model_id", "template_document_id",
    "jsonld_expansion_required", "created_at"
) VALUES (
    'file_import_to_refugee_intake_template',
    'a0000000-0000-0000-0000-000000000002',
    'file_import_to_refugee_intake',
    'file_import_to_refugee_intake_document',
    FALSE,
    now()
)
ON CONFLICT ("template_id") DO UPDATE SET
    "register_id" = EXCLUDED."register_id",
    "data_model_id" = EXCLUDED."data_model_id",
    "template_document_id" = EXCLUDED."template_document_id",
    "jsonld_expansion_required" = EXCLUDED."jsonld_expansion_required";
