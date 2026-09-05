"""
URL маршруты для документации API
"""

from django.urls import path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)
from rest_framework.permissions import AllowAny


# Обёртка для Swagger с открытым доступом
class PublicSpectacularSwaggerView(SpectacularSwaggerView):
    """Swagger UI без авторизации"""

    permission_classes = [AllowAny]


# Обёртка для ReDoc с открытым доступом
class PublicSpectacularRedocView(SpectacularRedocView):
    """ReDoc без авторизации"""

    permission_classes = [AllowAny]


# Обёртка для schema с открытым доступом
class PublicSpectacularAPIView(SpectacularAPIView):
    """OpenAPI schema без авторизации"""

    permission_classes = [AllowAny]


urlpatterns = [
    # OpenAPI schema (YAML/JSON)
    path("api/schema/", PublicSpectacularAPIView.as_view(), name="schema"),
    # Swagger UI
    path(
        "api/docs/swagger/",
        PublicSpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    # ReDoc
    path(
        "api/docs/redoc/",
        PublicSpectacularRedocView.as_view(url_name="schema"),
        name="redoc",
    ),
]
