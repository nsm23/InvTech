from django.urls import path
from .views import DeviceImportView

urlpatterns = [
    path("import-devices/", DeviceImportView.as_view(), name="inventory-import"),
]
