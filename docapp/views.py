from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.utils import timezone
from django.utils.crypto import get_random_string
from django.core.mail import send_mail
from django.conf import settings
from datetime import timedelta

from devices.models import Device, DeviceStatus
from userapp.models import User
from notificationapp.services import (
    notify_document_signing_required,
    notify_document_signed,
)
from .models import Document, DocumentType, DocumentStatus, SigningToken, DocumentSigner
from .serializers import (
    DocumentListSerializer,
    DocumentDetailSerializer,
    DocumentCreateSerializer,
    SigningTokenSerializer,
    DocumentSignSerializer
)


class IsAdminUser(IsAuthenticated):
    """Разрешить только админам"""

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_admin)


class IsAdminOrMOL(IsAuthenticated):
    """Разрешить админам и МОЛ"""

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and (request.user.is_admin or request.user.is_mol))


class DocumentViewSet(viewsets.ModelViewSet):
    """ViewSet для работы с документами"""
    queryset = Document.objects.all().order_by('-created_at')
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        if self.action == 'list':
            return DocumentListSerializer
        if self.action in ('create',):
            return DocumentCreateSerializer
        return DocumentDetailSerializer

    def get_permissions(self):
        if self.action in ('sign', 'sign_by_token'):
            return [AllowAny()]
        if self.action in ('create', 'destroy'):
            return [IsAdminUser()]
        if self.action in ('send_to_user',):
            return [IsAdminOrMOL()]
        return [IsAuthenticated()]

    def create(self, request, *args, **kwargs):
        serializer = DocumentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        device_id = serializer.validated_data['device_id']
        doc_type = serializer.validated_data['doc_type']

        try:
            device = Device.objects.get(pk=device_id)
        except Device.DoesNotExist:
            return Response(
                {'error': 'Устройство не найдено'},
                status=status.HTTP_404_NOT_FOUND
            )

        # Проверка: для акта списания устройство должно быть в статусе WRITE_OFF или WRITTEN_OFF
        if doc_type == DocumentType.ACT_WRITEOFF:
            if device.status not in (DeviceStatus.WRITE_OFF, DeviceStatus.WRITTEN_OFF):
                return Response(
                    {'error': 'Устройство должно быть в статусе "На списании" или "Списан"'},
                    status=status.HTTP_400_BAD_REQUEST
                )

        # Проверка: для акта передачи устройство должно иметь assigned_to
        if doc_type == DocumentType.ACT_TRANSFER:
            if not device.assigned_to:
                return Response(
                    {'error': 'Устройство должно быть закреплено за пользователем'},
                    status=status.HTTP_400_BAD_REQUEST
                )

        document = Document.objects.create(
            device=device,
            doc_type=doc_type,
            status=DocumentStatus.PENDING_USER,
            created_by=request.user if request.user.is_authenticated else None
        )

        # Создаём запись подписанта (пользователь)
        DocumentSigner.objects.create(
            document=document,
            user=device.assigned_to,
            role='USER'
        )

        # Если есть МОЛ — добавляем его
        if device.mol:
            DocumentSigner.objects.create(
                document=document,
                user=device.mol,
                role='MOL'
            )

        # Уведомляем пользователя о необходимости подписания
        if device.assigned_to:
            notify_document_signing_required(document, device.assigned_to)

        return Response(
            DocumentDetailSerializer(document).data,
            status=status.HTTP_201_CREATED
        )

    @action(detail=True, methods=['post'], url_path='send-to-user')
    def send_to_user(self, request, pk=None):
        """Отправить ссылку на подписание пользователю"""
        document = self.get_object()

        if document.status != DocumentStatus.PENDING_USER:
            return Response(
                {'error': 'Документ не в статусе ожидания подписи пользователя'},
                status=status.HTTP_400_BAD_REQUEST
            )

        user = document.device.assigned_to
        if not user or not user.email:
            return Response(
                {'error': 'У пользователя нет email'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Создаём токен
        token_str = get_random_string(64)
        expires = timezone.now() + timedelta(days=7)

        SigningToken.objects.create(
            token=token_str,
            document=document,
            user_email=user.email,
            role='USER',
            expires_at=expires
        )

        # Формируем ссылку
        base_url = request.build_absolute_uri('/').rstrip('/')
        sign_url = f"{base_url}/api/documents/sign/{token_str}/"

        # Отправляем email
        try:
            send_mail(
                subject=f'Документ на подписание: {document.get_doc_type_display()}',
                message=f'''Здравствуйте, {user.get_full_name()}!

Вам необходимо подписать документ: {document.get_doc_type_display()}
Устройство: {document.device.name}
Серийный номер: {document.device.serial_number}

Перейдите по ссылке для подписания:
{sign_url}

Ссылка действительна в течение 7 дней.''',
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=False
            )
        except Exception as e:
            return Response(
                {'error': f'Ошибка отправки email: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        return Response({'message': 'Ссылка отправлена на email', 'token': token_str})

    @action(detail=True, methods=['post'])
    def sign(self, request, pk=None):
        """Подписать документ (для авторизованного МОЛ)"""
        document = self.get_object()
        user = request.user

        if not user.is_mol and not user.is_admin:
            return Response(
                {'error': 'Подписывать могут только МОЛ или админ'},
                status=status.HTTP_403_FORBIDDEN
            )

        if document.status != DocumentStatus.PENDING_MOL:
            return Response(
                {'error': 'Документ не в статусе ожидания подписи МОЛ'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Находим подписанта-МОЛ
        signer = document.signers.filter(role='MOL').first()
        if not signer:
            return Response(
                {'error': 'Подписант МОЛ не найден'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Подписываем
        signer.signed_at = timezone.now()
        signer.signature_data = request.data.get('signature_data', 'signed_via_api')
        signer.certificate_serial = user.certificate_serial or ''
        signer.save()

        # Меняем статус документа
        document.status = DocumentStatus.COMPLETED
        document.save()

        # Уведомляем пользователя о полном подписании документа
        if document.device.assigned_to:
            notify_document_signed(document, document.device.assigned_to)

        return Response(DocumentDetailSerializer(document).data)

    @action(detail=False, methods=['get'], url_path=r'sign/(?P<token>[^/.]+)/')
    def sign_by_token(self, request, token=None):
        """Страница подписания по токену (для внешнего пользователя)"""
        try:
            token_obj = SigningToken.objects.select_related('document', 'document__device').get(token=token)
        except SigningToken.DoesNotExist:
            return Response(
                {'error': 'Неверный токен'},
                status=status.HTTP_404_NOT_FOUND
            )

        if not token_obj.is_valid():
            return Response(
                {'error': 'Токен истёк или уже использован'},
                status=status.HTTP_400_BAD_REQUEST
            )

        document = token_obj.document
        serializer = DocumentDetailSerializer(document)
        return Response({
            'document': serializer.data,
            'token': token,
            'role': token_obj.role
        })

    @action(detail=False, methods=['post'], url_path=r'sign/(?P<token>[^/.]+)/confirm')
    def confirm_sign_by_token(self, request, token=None):
        """Подтверждение подписания по токену"""
        try:
            token_obj = SigningToken.objects.select_related('document').get(token=token)
        except SigningToken.DoesNotExist:
            return Response(
                {'error': 'Неверный токен'},
                status=status.HTTP_404_NOT_FOUND
            )

        if not token_obj.is_valid():
            return Response(
                {'error': 'Токен истёк или уже использован'},
                status=status.HTTP_400_BAD_REQUEST
            )

        document = token_obj.document

        # Проверяем роль
        if token_obj.role == 'USER':
            if document.status != DocumentStatus.PENDING_USER:
                return Response(
                    {'error': 'Документ уже подписан или ожидает другого подписанта'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Подписываем от имени пользователя
            signer = document.signers.filter(role='USER').first()
            if signer:
                signer.signed_at = timezone.now()
                signer.signature_data = request.data.get('signature_data', 'signed_via_token')
                signer.certificate_serial = request.data.get('certificate_serial', '')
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

            # Отправляем уведомление МОЛ
            mol = document.device.mol
            if mol and mol.email:
                base_url = request.build_absolute_uri('/').rstrip('/')
                sign_url = f"{base_url}/api/documents/{document.id}/sign/"

                try:
                    send_mail(
                        subject=f'Документ на подписание: {document.get_doc_type_display()}',
                        message=f'''Здравствуйте, {mol.get_full_name()}!

Пользователь подписал документ: {document.get_doc_type_display()}
Устройство: {document.device.name}

Теперь необходимо подписать документ вам.
Перейдите по ссылке:
{sign_url}''',
                        from_email=settings.DEFAULT_FROM_EMAIL,
                        recipient_list=[mol.email],
                        fail_silently=False
                    )
                except Exception:
                    pass  # Не критично

            return Response({
                'message': 'Документ подписан. Ожидается подпись МОЛ.',
                'document': DocumentDetailSerializer(document).data
            })

        elif token_obj.role == 'MOL':
            if document.status != DocumentStatus.PENDING_MOL:
                return Response(
                    {'error': 'Документ не в статусе ожидания подписи МОЛ'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            signer = document.signers.filter(role='MOL').first()
            if signer:
                signer.signed_at = timezone.now()
                signer.signature_data = request.data.get('signature_data', 'signed_via_token')
                signer.certificate_serial = request.data.get('certificate_serial', '')
                signer.save()

            document.status = DocumentStatus.COMPLETED
            document.save()

            token_obj.used = True
            token_obj.save()

            # Уведомляем пользователя о полном подписании документа
            if document.device.assigned_to:
                notify_document_signed(document, document.device.assigned_to)

            return Response({
                'message': 'Документ полностью подписан.',
                'document': DocumentDetailSerializer(document).data
            })

        return Response(
            {'error': 'Неизвестная роль'},
            status=status.HTTP_400_BAD_REQUEST
        )

    def destroy(self, request, *args, **kwargs):
        """Удаление документов запрещено"""
        return Response(
            {'error': 'Удаление документов запрещено'},
            status=status.HTTP_403_FORBIDDEN
        )