from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from devices.models import Device, DeviceStatus
from userapp.models import User


class DocumentType(models.TextChoices):
    ACT_TRANSFER = "ACT_TRANSFER", _("Акт приёма-передачи")
    ACT_WRITEOFF = "ACT_WRITEOFF", _("Акт списания")


class DocumentStatus(models.TextChoices):
    DRAFT = "DRAFT", _("Черновик")
    PENDING_USER = "PENDING_USER", _("Ожидает подписи пользователя")
    PENDING_MOL = "PENDING_MOL", _("Ожидает подписи МОЛ")
    COMPLETED = "COMPLETED", _("Подписан")
    MANUAL_SIGNED = "MANUAL_SIGNED", _("Подписан вручную")
    REJECTED = "REJECTED", _("Отклонён")


class Document(models.Model):
    """Документ (акт приёма-передачи или списания)"""

    device = models.ForeignKey(
        Device,
        on_delete=models.CASCADE,
        related_name="documents",
        verbose_name="Устройство",
    )
    doc_type = models.CharField(
        "Тип документа", max_length=20, choices=DocumentType.choices
    )
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=DocumentStatus.choices,
        default=DocumentStatus.DRAFT,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_documents",
        verbose_name="Кем создан",
    )
    scan = models.FileField(
        "Скан документа",
        upload_to="documents/scans/",
        blank=True,
        null=True,
    )
    manual_signed_at = models.DateTimeField(
        "Дата ручного подписания", null=True, blank=True
    )
    target_arm = models.CharField(
        "Перевести в АРМ", max_length=100, null=True, blank=True,
        help_text="Для комплектующих: после подписания акта устройство перейдёт в этот АРМ (пусто — отвязать)",
    )
    cancel_reason = models.TextField("Причина отмены", blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Документ"
        verbose_name_plural = "Документы"

    def __str__(self):
        return f"{self.get_doc_type_display()} — {self.device} — {self.get_status_display()}"

    def complete(self):
        """Завершить цепочку подписания и обновить статус устройства.

        Акт приёма-передачи → устройство закрепляется (ASSIGNED).
        Акт списания → устройство списывается (WRITTEN_OFF).
        """
        self.status = DocumentStatus.COMPLETED
        if self.doc_type == DocumentType.ACT_TRANSFER:
            self.device.status = DeviceStatus.ASSIGNED
        elif self.doc_type == DocumentType.ACT_WRITEOFF:
            self.device.status = DeviceStatus.WRITTEN_OFF
        self._apply_target_arm()
        self.device.save()
        self._sync_arm_components()
        self.save()

    def _apply_target_arm(self):
        """Акт с полем «Перевести в АРМ» меняет привязку комплектующего."""
        if self.doc_type == DocumentType.ACT_TRANSFER and self.target_arm is not None:
            self.device.arm = self.target_arm

    def _sync_arm_components(self):
        """Комплектующие следуют за системным блоком при передаче/списании."""
        from devices.models import Device, DeviceType, DeviceStatus
        d = self.device
        if d.device_type != DeviceType.SYSTEM or not d.arm:
            return
        comps = Device.objects.filter(arm=d.arm).exclude(pk=d.pk)
        if self.doc_type == DocumentType.ACT_TRANSFER:
            comps.update(
                assigned_to=d.assigned_to,
                status=DeviceStatus.ASSIGNED if d.assigned_to else DeviceStatus.PVH,
            )
        elif self.doc_type == DocumentType.ACT_WRITEOFF:
            comps.update(assigned_to=None, status=DeviceStatus.PVH, arm='')

    def complete_manual(self, change_status=True):
        """Завершить документ ручным подписанием (скан) — минуя согласования.

        Акт приёма-передачи → устройство закрепляется (ASSIGNED).
        Акт списания → устройство списывается (WRITTEN_OFF).
        Если change_status=False — статус устройства не трогаем.
        """
        self.status = DocumentStatus.MANUAL_SIGNED
        self.manual_signed_at = timezone.now()
        if change_status:
            if self.doc_type == DocumentType.ACT_TRANSFER:
                self.device.status = DeviceStatus.ASSIGNED
            elif self.doc_type == DocumentType.ACT_WRITEOFF:
                self.device.status = DeviceStatus.WRITTEN_OFF
            self._apply_target_arm()
            self.device.save()
            self._sync_arm_components()
        self.save()


class SigningToken(models.Model):
    """Одноразовый токен для подписания внешним пользователем"""

    token = models.CharField(max_length=64, unique=True, db_index=True)
    document = models.ForeignKey(
        Document, on_delete=models.CASCADE, related_name="signing_tokens"
    )
    user_email = models.EmailField("Email пользователя")
    role = models.CharField(
        max_length=10, choices=[("USER", "Пользователь"), ("MOL", "МОЛ")]
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used = models.BooleanField("Использован", default=False)

    class Meta:
        verbose_name = "Токен подписания"
        verbose_name_plural = "Токены подписания"

    def is_valid(self):
        return not self.used and self.expires_at > timezone.now()


class DocumentSigner(models.Model):
    """Подписант документа"""

    document = models.ForeignKey(
        Document, on_delete=models.CASCADE, related_name="signers"
    )
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="signed_documents",
        verbose_name="Подписавший",
    )
    employee = models.ForeignKey(
        "staffapp.Employee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="document_signings",
        verbose_name="Сотрудник (если нет учётной записи)",
    )
    role = models.CharField(
        "Роль", max_length=10, choices=[("USER", "Пользователь"), ("MOL", "МОЛ")]
    )
    signed_at = models.DateTimeField("Дата подписи", null=True, blank=True)
    signature_data = models.TextField("Данные подписи", blank=True)
    certificate_serial = models.CharField(
        "Серийный номер сертификата", max_length=300, blank=True
    )

    class Meta:
        verbose_name = "Подписант"
        verbose_name_plural = "Подписанты"

    def __str__(self):
        return f"{self.get_role_display()}: {self.user or self.document}"
