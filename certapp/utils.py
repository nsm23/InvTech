import OpenSSL.crypto as crypto
from django.core.exceptions import ValidationError


def extract_serial_from_certificate(cert_file):
    """
    Извлекаем серийный номер
    """
    try:
        if hasattr(cert_file, "seek"):
            cert_file.seek(0)

        cert_data = cert_file.read()
        try:
            cert = crypto.load_certificate(crypto.FILETYPE_ASN1, cert_data)
            return str(cert.get_serial_number())
        except crypto.Error:
            # Если не получилось - пробуем как PEM
            try:
                cert = crypto.load_certificate(crypto.FILETYPE_PEM, cert_data)
                return str(cert.get_serial_number())
            except crypto.Error:
                raise ValidationError(
                    "Не удалось загрузить сертификат. "
                    "Проверьте формат файла (должен быть .cer в формате DER или PEM)."
                )

    except ValidationError:
        raise
    except crypto.Error as e:
        raise ValidationError(f"Ошибка чтения сертификата: {str(e)}")
    except Exception as e:
        raise ValidationError(f"Неожиданная ошибка: {str(e)}")


def validate_certificate_file(cert_file):
    """
    Проверяет что cертификат является валидным
    """
    try:
        extract_serial_from_certificate(cert_file)
        return True
    except ValidationError:
        return False
