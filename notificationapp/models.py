"""
Модели уведомлений
"""
from django.db import models
from django.utils.translation import gettext_lazy as _
from userapp.models import User


class NotificationType(models.TextChoices):
    # Подписание документов
    DOCUMENT_SIGNING_REQUIRED = ('DOCUMENT_SIGNING_REQUIRED',
                                 _('Требуется подписание документа'))
    DOCUMENT_SIGNING_SOON = ('DOCUMENT_SIGNING_SOON',
                             _('Истекает срок подписания'))
    DOCUMENT_SIGNING_EXPIRED = ('DOCUMENT_SIGNING_EXPIRED',
                                _('Срок подписания истёк'))
    DOCUMENT_SIGNED = ('DOCUMENT_SIGNED',
                       _('Документ подписан'))

    # Оборудование
    NEW_EQUIPMENT = 'NEW_EQUIPMENT', _('Новое оборудование')
    EQUIPMENT_STATUS_CHANGED = ('EQUIPMENT_STATUS_CHANGED',
                                _('Изменелся статуса оборудования'))
    EQUIPMENT_TO_REPAIR = ('EQUIPMENT_TO_REPAIR',
                           _('Оборудование в ремонте'))
    EQUIPMENT_FROM_REPAIR = ('EQUIPMENT_FROM_REPAIR',
                             _('Оборудование вернулось из ремонта'))
    EQUIPMENT_WRITEOFF = ('EQUIPMENT_WRITEOFF',
                          _('Оборудование на списании'))

    # Безопасность
    PASSWORD_EXPIRING = 'PASSWORD_EXPIRING', _('Срок пароля истекает')

    # Пользователи
    NEW_USER = 'NEW_USER', _('Новый пользователь в системе')


class Notification(models.Model):
    """Уведомление"""

    recipient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='notifications',
        verbose_name='Получатель'
    )
    notification_type = models.CharField(
        'Тип уведомления',
        max_length=40,
        choices=NotificationType.choices
    )
    title = models.CharField('Заголовок',
                             max_length=200)
    message = models.TextField('Сообщение')
    link = models.CharField('Ссылка',
                            max_length=500,
                            blank=True)

    # Связанные объекты (используем серийный номер и табельный номер)
    device_serial = models.CharField('Серийный номер устройства',
                                     max_length=30,
                                     blank=True,
                                     db_index=True)
    document_id = models.IntegerField('ID документа',
                                      null=True,
                                      blank=True)
    related_user_tab = models.CharField('Табельный номер',
                                        max_length=8,
                                        blank=True,
                                        db_index=True)

    is_read = models.BooleanField('Прочитано', default=False)
    read_at = models.DateTimeField('Дата прочтения',
                                   null=True,
                                   blank=True)

    created_at = models.DateTimeField('Создано', auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Уведомление'
        verbose_name_plural = 'Уведомления'
        indexes = [
            models.Index(fields=['recipient', 'is_read']),
            models.Index(fields=['created_at']),
        ]

    def __str__(self):
        return f"{self.recipient} - {self.title}"


class NotificationSettings(models.Model):
    """Настройки уведомлений пользователя"""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='notification_settings',
        verbose_name='Пользователь'
    )
    email_enabled = models.BooleanField('Email уведомления',
                                        default=True)
    in_app_enabled = models.BooleanField('В приложении',
                                         default=True)

    # Типы уведомлений
    document_signing = models.BooleanField('Подписание документов',
                                           default=True)
    equipment_changes = models.BooleanField('Изменения оборудования',
                                            default=True)
    password_expiring = models.BooleanField('Срок пароля',
                                            default=True)
    new_users = models.BooleanField('Новые пользователи',
                                    default=True)

    class Meta:
        verbose_name = 'Настройка уведомления'
        verbose_name_plural = 'Настройки уведомлений'

    def __str__(self):
        return f"Настройки уведомлений: {self.user}"