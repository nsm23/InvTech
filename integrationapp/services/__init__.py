"""
Services для интеграции с внешними системами.
"""
from .sap_service import SAPService
from .sync_service import SyncService

__all__ = ["SAPService", "SyncService"]
