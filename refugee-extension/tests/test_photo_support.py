import os
import sys
import types
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

# Stub minimal minio/sqlalchemy/openg2p_registry_core symbols if running on bare host
if "minio" not in sys.modules:
    sys.modules["minio"] = types.SimpleNamespace(Minio=object)
if "sqlalchemy" not in sys.modules:
    sys.modules["sqlalchemy"] = types.SimpleNamespace(text=lambda s: s)

from openg2p_registry_refugee_extension.photo_support import (  # noqa: E402
    _extract_doc_id_by_label,
    _extract_doc_ids_by_label,
)


class TestPhotoSupport(unittest.TestCase):
    def test_extract_doc_ids_from_objects_dicts_and_tuples(self):
        docs = [
            SimpleNamespace(document_id="doc-1", label="photo"),
            {"document_id": "doc-2", "label": "consent_document"},
            ("doc-3", "photo"),
            ("doc-4", "other"),
        ]
        self.assertEqual(_extract_doc_ids_by_label(docs, "photo"), ["doc-1", "doc-3"])
        self.assertEqual(_extract_doc_id_by_label(docs, "photo"), "doc-3")
        self.assertEqual(_extract_doc_id_by_label(docs, "consent_document"), "doc-2")
        self.assertIsNone(_extract_doc_id_by_label(docs, "missing"))


if __name__ == "__main__":
    unittest.main()
