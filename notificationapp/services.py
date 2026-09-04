"""
Сервис для создания уведомлений
"""
from .models import Notification, NotificationType


def create_notification(
    recipient,
    notification_type: str,
    title: str,
    message: str,
    link: str = '',
    device_serial: str = '',
    document_id: int = None,
    related_user_tab: str = '',
    send_email: bool = False
):
    """
    Создать уведомление

    Args:
        recipient: получатель (User)
        notification_type: тип из NotificationType
        title: заголовок
        message: текст
        link: ссылка (опционально)
        device_serial: серийный номер (опционально)
        document_id: ID документа (опционально)
        related_user_tab: табельный номер (опционально)
        send_email: отправить email (опционально)
    """
    notification = Notification.objects.create(
        recipient=recipient,
        notification_type=notification_type,
        title=title,
        message=message,
        link=link,
        device_serial=device_serial,
        document_id=document_id,
        related_user_tab=related_user_tab
    )

    # Отправка email асинхронно через Celery
    # Ленивый импорт, чтобы избежать циклической зависимости
    # (taskapp.tasks тоже импортирует notificationapp.services)
    if send_email and recipient.email:
        try:
            from taskapp.tasks import send_email_task
            send_email_task.delay(
                subject=title,
                message=message,
                recipient_list=[recipient.email],
            )
        except Exception:
            pass  # Не критично — уведомление в приложении уже создано

    return notification


def notify_document_signing_required(document, user):
    """Уведомление: требуется подписание"""
    create_notification(
        recipient=user,
        notification_type=NotificationType.DOCUMENT_SIGNING_REQUIRED,
        title='Требуется подписание документа',
        message=f'Документ {document.get_doc_type_display()} '
                f'на устройство {document.device.name} требует подписания.',
        link=f'/documents/{document.id}/',
        device_serial=document.device.serial_number,
        document_id=document.id,
        related_user_tab=user.tab_number,
        send_email=True
    )


def notify_document_signing_soon(document, user):
    """Уведомление: скоро истекает срок подписания"""
    create_notification(
        recipient=user,
        notification_type=NotificationType.DOCUMENT_SIGNING_SOON,
        title='Скоро истекает срок подписания',
        message=f'Срок подписания документа {document.get_doc_type_display()} '
                f'на устройство {document.device.name} истекает. Пожалуйста, подпишите документ.',
        link=f'/documents/{document.id}/',
        device_serial=document.device.serial_number,
        document_id=document.id,
        send_email=True
    )


def notify_document_signing_expired(document, user):
    """Уведомление: срок подписания истёк"""
    create_notification(
        recipient=user,
        notification_type=NotificationType.DOCUMENT_SIGNING_EXPIRED,
        title='Срок подписания истёк',
        message=f'Срок подписания документа {document.get_doc_type_display()} '
                f'на устройство {document.device.name} истёк.',
        link=f'/documents/{document.id}/',
        device_serial=document.device.serial_number,
        document_id=document.id
    )


def notify_document_signed(document, user):
    """Уведомление: документ подписан"""
    create_notification(
        recipient=user,
        notification_type=NotificationType.DOCUMENT_SIGNED,
        title='Документ подписан',
        message=f'Документ {document.get_doc_type_display()} '
                f'на устройство {document.device.name} успешно подписан.',
        link=f'/documents/{document.id}/',
        device_serial=document.device.serial_number,
        document_id=document.id,
        send_email=True
    )


def notify_new_equipment(device, user):
    """Уведомление: новое оборудование"""
    create_notification(
        recipient=user,
        notification_type=NotificationType.NEW_EQUIPMENT,
        title='Новое оборудование',
        message=f'За вами закреплено новое оборудование: {device.name}',
        link=f'/devices/{device.serial_number}/',
        device_serial=device.serial_number,
        send_email=True
    )


def notify_equipment_status_changed(device, user, old_status, new_status):
    """Уведомление: изменение статуса оборудования"""
    create_notification(
        recipient=user,
        notification_type=NotificationType.EQUIPMENT_STATUS_CHANGED,
        title='Изменён статус оборудования',
        message=f'Оборудование {device.name} изменило статус: '
                f'{old_status} → {new_status}',
        link=f'/devices/{device.serial_number}/',
        device_serial=device.serial_number
    )


def notify_equipment_to_repair(device, user):
    """Уведомление: оборудование ушло в ремонт"""
    create_notification(
        recipient=user,
        notification_type=NotificationType.EQUIPMENT_TO_REPAIR,
        title='Оборудование в ремонте',
        message=f'Оборудование {device.name} передано в ремонт.',
        link=f'/devices/{device.serial_number}/',
        device_serial=device.serial_number,
        send_email=True
    )


def notify_equipment_from_repair(device, user):
    """Уведомление: оборудование вернулось из ремонта"""
    create_notification(
        recipient=user,
        notification_type=NotificationType.EQUIPMENT_FROM_REPAIR,
        title='Оборудование вернулось из ремонта',
        message=f'Оборудование {device.name} вернулось из ремонта.',
        link=f'/devices/{device.serial_number}/',
        device_serial=device.serial_number,
        send_email=True
    )


def notify_equipment_writeoff(device, user):
    """Уведомление: оборудование на списании"""
    create_notification(
        recipient=user,
        notification_type=NotificationType.EQUIPMENT_WRITEOFF,
        title='Оборудование на списании',
        message=f'Оборудование {device.name} находится на списании.',
        link=f'/devices/{device.serial_number}/',
        device_serial=device.serial_number,
        send_email=True
    )


def notify_password_expiring(user, days_left: int):
    """Уведомление: срок пароля истекает"""
    create_notification(
        recipient=user,
        notification_type=NotificationType.PASSWORD_EXPIRING,
        title='Срок пароля истекает',
        message=f'Срок действия пароля истекает через {days_left} дней. '
                f'Пожалуйста, смените пароль.',
        link='/profile/'
    )


def notify_new_user(admin, new_user):
    """Уведомление: новый пользователь в системе"""
    create_notification(
        recipient=admin,
        notification_type=NotificationType.NEW_USER,
        title='Новый пользователь',
        message=f'В системе зарегистрирован новый пользователь: '
                f'{new_user.get_full_name()} ({new_user.tab_number})',
        related_user_tab=new_user.tab_number
    )