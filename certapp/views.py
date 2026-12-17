from cryptography.hazmat.backends.openssl import backend
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken
from .backends import CertificateBackend


class CertificateLoginView(APIView):

    permission_classes = []
    # Исключаем из генерации схемы - нестандартный эндпоинт
    schema = None

    def post(self, request):
        certificate_serial = request.data.get("certificate_serial")

        if not certificate_serial:
            return Response(
                {"error": "Сертификат не обнаружен"}, status=status.HTTP_400_BAD_REQUEST
            )

        user = CertificateBackend().authenticate(
            request, certificate_serial=certificate_serial
        )

        if not user:
            return Response(
                {"error": "Пользователь с таким сертификатом не найден"},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        return _auth_response(user)


def _auth_response(user):
    """Единый формат ответа для входов по ЭЦП: токены + данные пользователя."""
    refresh = RefreshToken.for_user(user)
    locations = user.locations.all().values("city", "building", "floor", "place")

    return Response(
        {
            "refresh": str(refresh),
            "access": str(refresh.access_token),
            "user": {
                "full_name": user.get_full_name(),
                "tab_number": user.tab_number,
                "email": user.email,
                "is_admin": user.is_admin,
                "locations": list(locations),
            },
        }
    )
