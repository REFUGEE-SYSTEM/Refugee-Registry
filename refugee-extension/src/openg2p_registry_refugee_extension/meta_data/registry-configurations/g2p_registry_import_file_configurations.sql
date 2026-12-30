INSERT INTO "public"."g2p_registry_import_file_configurations" (
    "import_file_configuration_id", "register_id", "form_id", "data_model_id",
    "import_file_template_mnemonic", "import_file_template_description"
) VALUES (
    'f1000000-0000-4000-8000-000000000001',
    'a0000000-0000-0000-0000-000000000002',
    'c0000000-0000-0000-0000-000000000002',
    'file_import_to_refugee_intake',
    'file_import_to_refugee_intake',
    'Import Refugee intakes from a CSV or Excel file, one row per intake'
)
ON CONFLICT ("import_file_configuration_id") DO UPDATE SET
    "register_id" = EXCLUDED."register_id",
    "form_id" = EXCLUDED."form_id",
    "data_model_id" = EXCLUDED."data_model_id",
    "import_file_template_mnemonic" = EXCLUDED."import_file_template_mnemonic",
    "import_file_template_description" = EXCLUDED."import_file_template_description";
