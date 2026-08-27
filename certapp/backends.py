from django.contrib.auth.backends import BaseBackend
from django.contrib.auth import get_user_model


User = get_user_model()


class CertificateBackend(BaseBackend):

    def authenticate(self, request, certificate_serial=None):
        if not certificate_serial:
            return None

        try:
            user = User.objects.get(certificate_serial=certificate_serial,
                                    is_active=True)
            return user
        except User.DoesNotExist:
            return None

    def get_user(self, user_id):
        try:
            return User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None
