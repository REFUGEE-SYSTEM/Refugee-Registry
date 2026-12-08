-- Refugee Registry Register Schemas (idempotent)
DELETE FROM "public"."g2p_register_schemas"
WHERE "register_id" IN (
    'a0000000-0000-0000-0000-000000000004',
    'a0000000-0000-0000-0000-000000000006',
    'a0000000-0000-0000-0000-000000000007',
    'a0000000-0000-0000-0000-000000000008',
    'a0000000-0000-0000-0000-000000000009'
);

INSERT INTO "public"."g2p_register_schemas" ("register_id","deduplicate_schema","search_result_schema","filter_schema") VALUES
('a0000000-0000-0000-0000-000000000002','[{"field_name": "given_name", "match_type": "fuzzy", "weight": 0.35}, {"field_name": "last_name", "match_type": "fuzzy", "weight": 0.35}, {"field_name": "birth_date", "match_type": "exact", "weight": 0.3}]','[{"field_name": "functional_record_id", "display_label": "Individual Registration No.", "order": 1}, {"field_name": "given_name", "display_label": "Given Name(s)", "order": 2}, {"field_name": "last_name", "display_label": "Surname", "order": 3}, {"field_name": "gender", "display_label": "Gender", "order": 4}, {"field_name": "birth_date", "display_label": "Date of Birth", "order": 5}, {"field_name": "country_of_origin", "display_label": "Country of Origin", "order": 6}, {"field_name": "legal_status", "display_label": "Legal Status", "order": 7}]','[{"field_name": "given_name", "display_label": "Given Name(s)", "filter_type": "text", "order": 1, "allowed_operators": ["eq", "contains"]}, {"field_name": "last_name", "display_label": "Surname", "filter_type": "text", "order": 2, "allowed_operators": ["eq", "contains"]}, {"field_name": "gender", "display_label": "Gender", "filter_type": "dropdown", "order": 3, "allowed_operators": ["eq", "in"], "options_source": [{"value": "MALE", "label": "Male"}, {"value": "FEMALE", "label": "Female"}]}, {"field_name": "birth_date", "display_label": "Date of Birth", "filter_type": "date_range", "order": 4, "allowed_operators": ["eq", "gt", "gte", "lt", "lte", "between"]}]'),
('a0000000-0000-0000-0000-000000000003','[{"field_name": "document_number", "match_type": "exact", "weight": 0.7}, {"field_name": "document_type", "match_type": "exact", "weight": 0.3}]','[{"field_name": "document_type", "display_label": "Document Type", "order": 1}, {"field_name": "document_number", "display_label": "Document Number", "order": 2}, {"field_name": "issue_date", "display_label": "Issue Date", "order": 3}]','[{"field_name": "document_type", "display_label": "Document Type", "filter_type": "text", "order": 1, "allowed_operators": ["eq"]}]'),
('a0000000-0000-0000-0000-000000000005','null','[{"field_name": "need_category", "display_label": "Specific Needs Category", "order": 1}, {"field_name": "date_identified", "display_label": "Date Identified", "order": 2}, {"field_name": "notes", "display_label": "Notes", "order": 3}]','[{"field_name": "need_category", "display_label": "Specific Needs Category", "filter_type": "text", "order": 1, "allowed_operators": ["eq"]}]'),
('a0000000-0000-0000-0000-000000000010','null','[{"field_name": "programme", "display_label": "Programme Enrolled", "order": 1}, {"field_name": "enrolment_date", "display_label": "Enrolment Date", "order": 2}, {"field_name": "exit_date", "display_label": "Exit Date", "order": 3}]','[{"field_name": "programme", "display_label": "Programme Enrolled", "filter_type": "text", "order": 1, "allowed_operators": ["eq"]}]'),
('a0000000-0000-0000-0000-000000000011','null','[{"field_name": "unaccompanied_separated_status", "display_label": "Unaccompanied or Separated Child", "order": 1}, {"field_name": "child_count", "display_label": "Child Count", "order": 2}]','[{"field_name": "unaccompanied_separated_status", "display_label": "Unaccompanied or Separated Child", "filter_type": "text", "order": 1, "allowed_operators": ["eq"]}]')
ON CONFLICT ("register_id") DO UPDATE SET
    "deduplicate_schema" = EXCLUDED."deduplicate_schema",
    "search_result_schema" = EXCLUDED."search_result_schema",
    "filter_schema" = EXCLUDED."filter_schema";
