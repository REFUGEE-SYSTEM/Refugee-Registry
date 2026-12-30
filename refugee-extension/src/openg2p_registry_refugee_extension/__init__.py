__version__ = "1.0.0"
__variant__ = "refugee"

try:
    from .photo_support import _patch_minio_public_url

    _patch_minio_public_url()
except ImportError:
    pass

try:
    from .awe_support import _patch_awe_intake_service_token

    _patch_awe_intake_service_token()
except ImportError:
    pass
