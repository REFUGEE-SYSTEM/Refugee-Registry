INSERT INTO "public"."data_models" ("data_model_id","data_model_mnemonic","pattern_for_data_model","response_template_document_id","is_active") VALUES
('d0000000-0000-4000-8000-000000000001','DCI','*',NULL,'TRUE'),
('file_import_to_refugee_intake','FILE_IMPORT_TO_REFUGEE_INTAKE','$.headers.sender_id=>^Staff Portal$',NULL,TRUE)
ON CONFLICT ("data_model_id") DO UPDATE SET
    "data_model_mnemonic" = EXCLUDED."data_model_mnemonic",
    "pattern_for_data_model" = EXCLUDED."pattern_for_data_model",
    "response_template_document_id" = EXCLUDED."response_template_document_id",
    "is_active" = EXCLUDED."is_active";
