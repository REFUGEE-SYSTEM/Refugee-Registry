INSERT INTO "public"."incoming_model_semantic_patterns" (
    "semantic_pattern_id", "data_model_id", "register_id", "intake_form_id", "section_id",
    "pattern_for_register", "pattern_for_intake_form", "pattern_for_section",
    "key_path_for_business_payload", "raw_payload_enricher_class"
) VALUES (
    'file_import_to_refugee_intake_pattern',
    'file_import_to_refugee_intake',
    'a0000000-0000-0000-0000-000000000002',
    'c0000000-0000-0000-0000-000000000002',
    NULL,
    '$.headers.sender_id=>^.+$',
    '$.headers.sender_id=>^NEVER_CLASSIFY$',
    NULL,
    '$.body',
    'G2PPassThroughEnricherService'
)
ON CONFLICT ("semantic_pattern_id") DO UPDATE SET
    "data_model_id" = EXCLUDED."data_model_id",
    "register_id" = EXCLUDED."register_id",
    "intake_form_id" = EXCLUDED."intake_form_id",
    "pattern_for_register" = EXCLUDED."pattern_for_register",
    "pattern_for_intake_form" = EXCLUDED."pattern_for_intake_form",
    "key_path_for_business_payload" = EXCLUDED."key_path_for_business_payload",
    "raw_payload_enricher_class" = EXCLUDED."raw_payload_enricher_class";
