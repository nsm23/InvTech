"""
URL configuration for core project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from userapp.views import UserViewSet
from staffapp.views import EmployeeViewSet
from certapp.views import CertificateLoginView
from devices.views import DeviceViewSet
from docapp.views import DocumentViewSet
from notificationapp.views import NotificationViewSet, NotificationSettingsViewSet
from dismissals.views import DismissalViewSet, create_from_email
from locationapp.views import LocationViewSet
from inventoryapp.views import (
    InventoryCampaignViewSet,
    CommissionViewSet,
    ShiftViewSet, AuditResultViewSet, SelfAuditLinkViewSet,
    SelfAuditResultViewSet, AuditLedgerViewSet,
)
from inventoryapp.self_audit_views import start_self_audit, self_audit_session, submit_self_audit

router = DefaultRouter()
router.register(r"users", UserViewSet, basename="user")
router.register(r"employees", EmployeeViewSet, basename="employee")
router.register(r"devices", DeviceViewSet, basename="device")
router.register(r"documents", DocumentViewSet, basename="document")
router.register(r"notifications", NotificationViewSet, basename="notification")
router.register(
    r"notification-settings",
    NotificationSettingsViewSet,
    basename="notification-settings",
)
router.register(r"dismissals", DismissalViewSet, basename="dismissal")
router.register(r"locations", LocationViewSet, basename="location")
router.register(r"inventory/campaigns",
                InventoryCampaignViewSet, basename="campaign")
router.register(r"inventory/commissions",
                CommissionViewSet, basename="commission")
router.register(r"inventory/shifts", ShiftViewSet, basename="shift")
router.register(r"inventory/audit-results",
                AuditResultViewSet, basename="audit-result")
router.register(r"inventory/self-audit-links",
                SelfAuditLinkViewSet, basename="self-audit-link")
router.register(r"inventory/self-audit-results",
                SelfAuditResultViewSet, basename="self-audit-result")
router.register(r"inventory/ledgers", AuditLedgerViewSet,
                basename="audit-ledger")

urlpatterns = [
    path("admin/", admin.site.urls),
    # JWT
    path("api/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    # API
    path("api/", include(router.urls)),
    # Аналитика + умный аналитик
    path("api/analytics/", include("analyticsapp.urls")),
    # Увольнения из внешней системы
    path("api/dismissals/from-email/",
         create_from_email, name="dismissal_from_email"),
    # Самоинвентаризация (публичные, по токену)
    path("api/self-audit/start/", start_self_audit, name="self_audit_start"),
    path("api/self-audit/<uuid:token>/",
         self_audit_session, name="self_audit_session"),
    path("api/self-audit/<uuid:token>/submit/",
         submit_self_audit, name="self_audit_submit"),
    # ЭЦП
    path("api/auth/cert/", CertificateLoginView.as_view(), name="cert_login"),
    # Инвентаризация
    path("api/inventory/", include("inventoryapp.api_urls")),
    path("inventory/", include("inventoryapp.urls")),
    # Аутентификация сессионная (страницы инвентаризации)
    path("accounts/", include("django.contrib.auth.urls")),
    # Документация
    path("", include("documentationapp.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL,
                          document_root=settings.MEDIA_ROOT)
