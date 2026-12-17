from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import InventorySessionViewSet, DeviceImportView

router = DefaultRouter()
router.register(r"sessions", InventorySessionViewSet, basename="inventory-session")

urlpatterns = [
    path("", include(router.urls)),
    path("import-devices/", DeviceImportView.as_view(), name="inventory-import"),
]