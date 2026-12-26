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
            fail_silently=True,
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
                created_at__date=now.date(),
            ).exists()

            if not already:
                notify_password_expiring(user, days_left)
                sent += 1

    return f"Проверено паролей, отправлено уведомлений: {sent}"


@shared_task
def check_campaign_deadlines():
    """
    Ежедневно: автозавершение кампаний инвентаризации у которых
    прошла дата окончания. Комиссии деактивируются, смены закрываются.
    """
    from inventoryapp.models import InventoryCampaign

    today = timezone.now().date()
    expired = InventoryCampaign.objects.filter(
        status=InventoryCampaign.Status.ACTIVE,
        end_date__lt=today,
    )

    closed = 0
    for campaign in expired:
        campaign.finish(campaign.created_by)
        from inventoryapp.services import build_reconciliation
        build_reconciliation(campaign)
        closed += 1

    return f"Автозавершено кампаний инвентаризации: {closed}"


@shared_task
def cleanup_self_audit_photos():
    """
    Ежедневно: удаление фото самоинвентаризации старше срока хранения
    (SELF_AUDIT_PHOTO_RETENTION_MONTHS, по умолчанию 24 мес).
    Удаляются файлы с диска и записи SelfAuditPhoto.
    """
    from django.conf import settings
    from inventoryapp.models import SelfAuditPhoto

    months = getattr(settings, "SELF_AUDIT_PHOTO_RETENTION_MONTHS", 24)
    cutoff = timezone.now() - timedelta(days=months * 30)

    old_photos = SelfAuditPhoto.objects.filter(uploaded_at__lt=cutoff)
    deleted = 0
    for photo in old_photos:
        try:
            if photo.photo:
                photo.photo.delete(save=False)  # удаляем файл с диска
            photo.delete()
            deleted += 1
        except Exception:
            continue

    return f"Удалено фото самоинвентаризации старше {months} мес: {deleted}"


@shared_task
def parse_ledger_task(ledger_id):
    """Фоновый парсинг большой ведомости инвентаризации (140-150к строк)."""
    from inventoryapp.services import parse_ledger
    return parse_ledger(ledger_id)


@shared_task
def generate_reconciliation_task(campaign_id):
    """После завершения кампании: сличительная ведомость по ненайденному оборудованию."""
    from inventoryapp.models import InventoryCampaign
    from inventoryapp.services import build_reconciliation
    campaign = InventoryCampaign.objects.filter(pk=campaign_id).first()
    if not campaign:
        return 'campaign not found'
    rows = build_reconciliation(campaign)
    return f'reconciliation rows: {rows}'
