from django.db import models
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.crypto import get_random_string
from datetime import timedelta

from devices.models import Device, DeviceStatus
from devices.permissions import IsAdminUser, IsAdminOrMOL
from locationapp.models import Location
from notificationapp.services import (
    notify_document_signing_required,
    notify_document_signed,
)
from taskapp.tasks import send_email_task
from .models import Document, DocumentType, DocumentStatus, SigningToken, DocumentSigner
from .serializers import (
    DocumentListSerializer,
    DocumentDetailSerializer,
    DocumentCreateSerializer,
)


class DocumentViewSet(viewsets.ModelViewSet):
    """ViewSet для работы с документами"""

    queryset = Document.objects.all().order_by("-created_at")
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = super().get_queryset()
        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)
        search = (self.request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(
                models.Q(device__serial_number__icontains=search)
                | models.Q(device__name__icontains=search)
            )
        device_serial = (self.request.query_params.get("device_serial") or "").strip()
        if device_serial:
            qs = qs.filter(device__serial_number__iexact=device_serial)
        return qs

    def get_serializer_class(self):
        if self.action == "list":
            return DocumentListSerializer
        if self.action in ("create",):
            return DocumentCreateSerializer
        return DocumentDetailSerializer

    def get_permissions(self):
        # Внешние ссылки на подписание — доступны без авторизации
        if self.action in ("sign_by_token", "confirm_sign_by_token"):
            return [AllowAny()]
        if self.action in ("create", "upload_scan"):
            return [IsAdminOrMOL()]
        if self.action in ("destroy",):
            return [IsAdminUser()]
        if self.action in ("send_to_user", "sign"):
            return [IsAdminOrMOL()]
        return [IsAuthenticated()]

    def create(self, request, *args, **kwargs):
        serializer = DocumentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        device_serial = serializer.validated_data["device_serial"]
        doc_type = serializer.validated_data["doc_type"]
        manual = serializer.validated_data.get("manual", False)

        try:
            device = Device.objects.get(serial_number=device_serial)
        except Device.DoesNotExist:
            return Response(
                {"error": "Устройство не найдено"}, status=status.HTTP_404_NOT_FOUND
            )

        # Проверка: для акта списания устройство должно быть в статусе WRITE_OFF или WRITTEN_OFF
        if doc_type == DocumentType.ACT_WRITEOFF:
            if device.status not in (DeviceStatus.WRITE_OFF, DeviceStatus.WRITTEN_OFF):
                return Response(
                    {
                        "error": 'Устройство должно быть в статусе "На списании" или "Списан"'
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # Проверка: для акта передачи человеку устройство должно быть закреплено;
        # для перемещения комплектующего между АРМ (target_arm) — не обязательно
        if doc_type == DocumentType.ACT_TRANSFER:
            if not device.assigned_to and serializer.validated_data.get("target_arm") is None:
                return Response(
                    {"error": "Устройство должно быть закреплено за пользователем"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # Ручное подписание: создаём черновик без согласований и уведомлений —
        # МОЛ распечатает акт, подпишет с пользователем и загрузит скан (upload_scan)
        document = Document.objects.create(
            device=device,
            doc_type=doc_type,
            status=DocumentStatus.DRAFT if manual else DocumentStatus.PENDING_USER,
            created_by=request.user if request.user.is_authenticated else None,
            target_arm=serializer.validated_data.get("target_arm"),
        )

        if not manual:
            # Подписант-пользователь: сотрудник может быть без учётной записи
            DocumentSigner.objects.create(
                document=document,
                user=device.assigned_to.user if device.assigned_to else None,
                employee=device.assigned_to,
                role="USER",
            )

            # Если есть МОЛ — добавляем его
            if device.mol:
                DocumentSigner.objects.create(
                    document=document, user=device.mol, role="MOL"
                )

            # Уведомляем пользователя, если у него есть учётная запись
            if device.assigned_to and device.assigned_to.user:
                notify_document_signing_required(document, device.assigned_to.user)

        return Response(
            DocumentDetailSerializer(
                document).data, status=status.HTTP_201_CREATED
        )

    @action(detail=True, methods=["post"], url_path="send-to-user")
    def send_to_user(self, request, pk=None):
        """Отправить ссылку на подписание пользователю"""
        document = self.get_object()

        if document.status != DocumentStatus.PENDING_USER:
            return Response(
                {"error": "Документ не в статусе ожидания подписи пользователя"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = document.device.assigned_to
        if not user or not user.email:
            return Response(
                {"error": "У пользователя нет email"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Создаём токен
        token_str = get_random_string(64)
        expires = timezone.now() + timedelta(days=7)

        SigningToken.objects.create(
            token=token_str,
            document=document,
            user_email=user.email,
            role="USER",
            expires_at=expires,
        )

        # Ссылка ведёт на страницу фронтенда (не на JSON API)
        from django.conf import settings
        sign_url = f"{settings.FRONTEND_URL.rstrip('/')}/sign/{token_str}"

        # Отправляем email асинхронно через Celery
        message = f"""Здравствуйте, {user.get_full_name()}!

Вам необходимо подписать документ: {document.get_doc_type_display()}
Устройство: {document.device.name}
Серийный номер: {document.device.serial_number}

Перейдите по ссылке для подписания:
{sign_url}

Ссылка действительна в течение 7 дней."""
        send_email_task.delay(
            subject=f"Документ на подписание: {document.get_doc_type_display()}",
            message=message,
            recipient_list=[user.email],
        )

        return Response({"message": "Ссылка отправлена на email", "token": token_str})

    @action(detail=True, methods=["post"])
    def sign(self, request, pk=None):
        """Подписать документ (для авторизованного МОЛ)"""
        document = self.get_object()
        user = request.user

        if not (user.has_role("MOL") or user.has_role("ADMIN")
                or user.is_superuser or user.is_staff):
            return Response(
                {"error": "Подписывать могут только МОЛ или админ"},
                status=status.HTTP_403_FORBIDDEN,
            )

        if document.status != DocumentStatus.PENDING_MOL:
            return Response(
                {"error": "Документ не в статусе ожидания подписи МОЛ"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Находим подписанта-МОЛ
        signer = document.signers.filter(role="MOL").first()
        if not signer:
            return Response(
                {"error": "Подписант МОЛ не найден"}, status=status.HTTP_400_BAD_REQUEST
            )

        # Подписываем
        signer.signed_at = timezone.now()
        signer.signature_data = request.data.get(
            "signature_data", "signed_via_api")
        signer.certificate_serial = user.certificate_serial or ""
        signer.save()

        # Завершаем документ и обновляем статус устройства
        document.complete()

        # Уведомляем пользователя, если у него есть учётная запись
        emp = document.device.assigned_to
        if emp and emp.user:
            notify_document_signed(document, emp.user)

        return Response(DocumentDetailSerializer(document).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        """Отменить неподписанный акт с обязательной причиной."""
        document = self.get_object()
        if document.status not in (
            DocumentStatus.DRAFT, DocumentStatus.PENDING_USER, DocumentStatus.PENDING_MOL,
        ):
            return Response(
                {"error": "Нельзя отменить подписанный акт"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        reason = (request.data.get("reason") or "").strip()
        if not reason:
            return Response(
                {"error": "Укажите причину отмены"}, status=status.HTTP_400_BAD_REQUEST
            )
        document.status = DocumentStatus.REJECTED
        document.cancel_reason = reason
        document.save()
        return Response(DocumentDetailSerializer(document).data)

    @action(
        detail=True,
        methods=["post"],
        url_path="upload-scan",
        parser_classes=[MultiPartParser, FormParser, JSONParser],
    )
    def upload_scan(self, request, pk=None):
        """Ручное подписание: загрузить скан подписанного акта (минуя согласования).

        МОЛ распечатывает акт, подписывает вместе с пользователем, сканирует
        и загружает скан. Документ помечается подписанным вручную, статус
        устройства обновляется (если change_status == true), локация может
        быть переопределена через location_id.
        """
        document = self.get_object()

        if document.status != DocumentStatus.DRAFT:
            return Response(
                {"error": "Документ не в статусе черновика"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        scan_file = request.FILES.get("scan")
        if not scan_file:
            return Response(
                {"error": "Не передан файл скана"}, status=status.HTTP_400_BAD_REQUEST
            )

        # Документы храним в PDF: картинки конвертируем, PDF принимаем как есть
        lower_name = scan_file.name.lower()
        if scan_file.content_type.startswith("image/") or lower_name.endswith(
            (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp")
        ):
            import io as _io
            from PIL import Image
            from django.core.files.base import ContentFile
            try:
                img = Image.open(scan_file)
                if img.mode != "RGB":
                    img = img.convert("RGB")
                buf = _io.BytesIO()
                img.save(buf, "PDF")
                base = scan_file.name.rsplit(".", 1)[0]
                scan_file = ContentFile(buf.getvalue(), name=f"{base}.pdf")
            except Exception:
                return Response(
                    {"error": "Не удалось прочитать изображение"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        elif not lower_name.endswith(".pdf"):
            return Response(
                {"error": "Скан должен быть PDF или изображением"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Статус устройства: обновлять или оставить прежним
        change_status = str(request.data.get("change_status", "true")).lower() not in (
            "false",
            "0",
            "no",
        )

        document.scan = scan_file
        document.complete_manual(change_status=change_status)

        # Локация «при необходимости»: явное переопределение в обход Device.save(),
        # который иначе пересчитал бы её из assigned_to/mol (devices/models.py)
        location_id = request.data.get("location_id")
        if location_id:
            try:
                location = Location.objects.get(pk=location_id)
            except Location.DoesNotExist:
                return Response(
                    {"error": "Локация не найдена"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            Device.objects.filter(
                pk=document.device.pk).update(location=location)

        # Уведомляем пользователя, если у него есть учётная запись
        emp = document.device.assigned_to
        if emp and emp.user:
            notify_document_signed(document, emp.user)

        return Response(DocumentDetailSerializer(document).data)

    @action(detail=True, methods=["get"], url_path="print")
    def print_view(self, request, pk=None):
        """Печатная форма акта (HTML для печати через браузер)."""
        document = self.get_object()

        if document.doc_type == DocumentType.ACT_TRANSFER:
            template_name = "docapp/act_transfer.html"
        elif document.doc_type == DocumentType.ACT_WRITEOFF:
            template_name = "docapp/act_writeoff.html"
        else:
            return Response(
                {"error": "Неизвестный тип документа"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        context = {
            "document": document,
            "device": document.device,
            "mol": document.device.mol,
            "assigned_to": document.device.assigned_to,
            "location": document.device.location,
        }
        html = render_to_string(template_name, context, request=request)
        return HttpResponse(html, content_type="text/html; charset=utf-8")

    @action(detail=False, methods=["get"], url_path=r"sign/(?P<token>[^/.]+)")
    def sign_by_token(self, request, token=None):
        """Страница подписания по токену (для внешнего пользователя)"""
        try:
            token_obj = SigningToken.objects.select_related(
                "document", "document__device"
            ).get(token=token)
        except SigningToken.DoesNotExist:
            return Response(
                {"error": "Неверный токен"}, status=status.HTTP_404_NOT_FOUND
            )

        if not token_obj.is_valid():
            return Response(
                {"error": "Токен истёк или уже использован"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        document = token_obj.document
        serializer = DocumentDetailSerializer(document)
        return Response(
            {"document": serializer.data, "token": token, "role": token_obj.role}
        )

    @action(detail=False, methods=["post"], url_path=r"sign/(?P<token>[^/.]+)/confirm")
    def confirm_sign_by_token(self, request, token=None):
        """Подтверждение подписания по токену"""
        try:
            token_obj = SigningToken.objects.select_related(
                "document").get(token=token)
        except SigningToken.DoesNotExist:
            return Response(
                {"error": "Неверный токен"}, status=status.HTTP_404_NOT_FOUND
            )

        if not token_obj.is_valid():
            return Response(
                {"error": "Токен истёк или уже использован"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        document = token_obj.document

        # Проверяем роль
        if token_obj.role == "USER":
            if document.status != DocumentStatus.PENDING_USER:
                return Response(
                    {"error": "Документ уже подписан или ожидает другого подписанта"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Подписываем от имени пользователя
            signer = document.signers.filter(role="USER").first()
            if signer:
                signer.signed_at = timezone.now()
                signer.signature_data = request.data.get(
                    "signature_data", "signed_via_token"
                )
                signer.certificate_serial = request.data.get(
                    "certificate_serial", "")
                signer.save()

            # Меняем статус на ожидание МОЛ
            document.status = DocumentStatus.PENDING_MOL
            document.save()

            # Помечаем токен как использованный
            token_obj.used = True
            token_obj.save()

            # Уведомляем МОЛ о необходимости подписания
            mol = document.device.mol
            if mol:
                notify_document_signing_required(document, mol)

            # Отправляем уведомление МОЛ асинхронно через Celery
            mol = document.device.mol
            if mol and mol.email:
                from django.conf import settings
                sign_url = f"{settings.FRONTEND_URL.rstrip('/')}/documents"

                mol_message = f"""Здравствуйте, {mol.get_full_name()}!

Пользователь подписал документ: {document.get_doc_type_display()}
Устройство: {document.device.name}

Теперь необходимо подписать документ вам.
Перейдите по ссылке:
{sign_url}"""
                send_email_task.delay(
                    subject=f"Документ на подписание: {document.get_doc_type_display()}",
                    message=mol_message,
                    recipient_list=[mol.email],
                )

            return Response(
                {
                    "message": "Документ подписан. Ожидается подпись МОЛ.",
                    "document": DocumentDetailSerializer(document).data,
                }
            )

        elif token_obj.role == "MOL":
            if document.status != DocumentStatus.PENDING_MOL:
                return Response(
                    {"error": "Документ не в статусе ожидания подписи МОЛ"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            signer = document.signers.filter(role="MOL").first()
            if signer:
                signer.signed_at = timezone.now()
                signer.signature_data = request.data.get(
                    "signature_data", "signed_via_token"
                )
                signer.certificate_serial = request.data.get(
                    "certificate_serial", "")
                signer.save()

            # Завершаем документ и обновляем статус устройства
            document.complete()

            token_obj.used = True
            token_obj.save()

            # Уведомляем пользователя, если у него есть учётная запись
            emp = document.device.assigned_to
            if emp and emp.user:
                notify_document_signed(document, emp.user)

            return Response(
                {
                    "message": "Документ полностью подписан.",
                    "document": DocumentDetailSerializer(document).data,
                }
            )

        return Response(
            {"error": "Неизвестная роль"}, status=status.HTTP_400_BAD_REQUEST
        )

    def destroy(self, request, *args, **kwargs):
        """Удаление документов запрещено"""
        return Response(
            {"error": "Удаление документов запрещено"}, status=status.HTTP_403_FORBIDDEN
        )
