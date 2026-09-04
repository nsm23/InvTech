"""
Фоновые задачи (Celery)
"""
from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from datetime import timedelta

from userapp.models import User
from notificationapp.models import Notification, NotificationType
from notificationapp.services import (
    notify_password_expiring,
    notify_document_signing_soon,
    notify_document_signing_expired,
)


@shared_task
def send_email_task(subject, message, recipient_list):
    """
    Асинхронная отправка письма.

    Args:
        subject: тема письма
        message: текст письма
        recipient_list: список получателей
    """
    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=recipient_list,
            fail_silently=True
        )
    except Exception:
        # Ошибка отправки не должна валить задачу повторно бесконечно
        pass


@shared_task
def check_password_expiry():
    """
    Периодическая проверка сроков действия паролей.

    Уведомляет пользователей за 14, 7, 3 и 1 день до истечения
    и в день истечения, если ещё не было уведомления.
    """
    now = timezone.now()
    sent = 0

    for user in User.objects.filter(is_active=True):
        # Если пароль не менялся — пропускаем
        if not user.password_changed_at:
            continue

        # Дата истечения = дата последней смены + 90 дней
        expiry_date = user.password_changed_at + timedelta(days=90)
        days_left = (expiry_date - now).days

        # Уведомляем в ключевые дни (включая 0 = в день истечения)
        if days_left in (14, 7, 3, 1, 0):
            already = Notification.objects.filter(
                recipient=user,
                notification_type=NotificationType.PASSWORD_EXPIRING,
                created_at__date=now.date()
            ).exists()

            if not already:
                notify_password_expiring(user, days_left)
                sent += 1

    return f'Проверено паролей, отправлено уведомлений: {sent}'


@shared_task
def check_document_signing_deadlines():
    """
    Периодическая проверка сроков подписания документов.

    Уведомляет о приближающемся истечении (за 2 дня до) и
    об истёкшем сроке подписания.
    """
    from docapp.models import SigningToken, DocumentStatus

    now = timezone.now()
    soon_sent = 0
    expired_sent = 0

    # Действующие токены (не использованные и не истёкшие)
    active_tokens = SigningToken.objects.filter(
        used=False,
        expires_at__gt=now
    ).select_related('document', 'document__device')

    for token in active_tokens:
        doc = token.document

        # Пропускаем уже подписанные документы
        if doc.status == DocumentStatus.COMPLETED:
            continue

        time_left = token.expires_at - now

        # За 2 дня до истечения — предупреждаем
        if timedelta(days=1) < time_left <= timedelta(days=2):
            # Получаем подписанта, кому адресован токен
            signer = doc.signers.filter(role=token.role).first()
            if signer and signer.user:
                existing = Notification.objects.filter(
                    recipient=signer.user,
                    notification_type=NotificationType.DOCUMENT_SIGNING_SOON,
                    document_id=doc.id,
                    created_at__date=now.date()
                ).exists()
                if not existing:
                    notify_document_signing_soon(doc, signer.user)
                    soon_sent += 1

    # Истёкшие токены — документы, чей срок подписания прошёл
    expired_tokens = SigningToken.objects.filter(
        used=False,
        expires_at__lte=now
    ).select_related('document', 'document__device')

    for token in expired_tokens:
        doc = token.document
        if doc.status == DocumentStatus.COMPLETED:
            continue

        signer = doc.signers.filter(role=token.role).first()
        if signer and signer.user:
            existing = Notification.objects.filter(
                recipient=signer.user,
                notification_type=NotificationType.DOCUMENT_SIGNING_EXPIRED,
                document_id=doc.id,
                created_at__date=now.date()
            ).exists()
            if not existing:
                notify_document_signing_expired(doc, signer.user)
                expired_sent += 1

    return f'Скоро: {soon_sent}, просрочено: {expired_sent}'