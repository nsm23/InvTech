"""
Публичные endpoints самоинвентаризации (без авторизации, по токену ссылки).
"""
from datetime import timedelta
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes, parser_classes
from rest_framework.permissions import AllowAny
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from staffapp.models import Employee
from devices.models import Device
from .models import SelfAuditLink, SelfAuditResult, SelfAuditPhoto


def _employee_data(employee):
    """Данные сотрудника + закреплённое оборудование"""
    devices = Device.objects.filter(assigned_to=employee, is_active=True)
    return {
        'employee': {
            'full_name': employee.full_name,
            'tab_number': employee.tab_number,
            'position': employee.position,
            'organization': employee.organization_path,
        },
        'devices': [
            {
                'id': d.id,
                'name': d.name,
                'serial_number': d.serial_number,
                'inventory_number': d.inventory_number,
                'type': d.get_device_type_display(),
            }
            for d in devices
        ],
    }


def _client_ip(request):
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    return xff.split(',')[0].strip() if xff else request.META.get('REMOTE_ADDR', '')


@api_view(['POST'])
@permission_classes([AllowAny])
def start_self_audit(request):
    """
    Ввод табельного → генерация ссылки (24ч).
    НЕ возвращает данные сотрудника (защита от перебора табельных).
    Данные отдаются только по токену в self_audit_session.
    Анонимно: 1 ссылка в сутки с одного IP (повторный ввод своего табельного
    возвращает ту же действующую ссылку). Авторизованные — без лимита.
    """
    tab_number = (request.data.get('tab_number') or '').strip()
    if not tab_number:
        return Response({'error': 'Укажите табельный номер'}, status=400)

    is_anon = not request.user.is_authenticated
    ip_key = f'selfaudit_start_ip:{_client_ip(request)}'
    if is_anon:
        cached_token = cache.get(ip_key)
        if cached_token:
            existing = SelfAuditLink.objects.filter(
                token=cached_token).select_related('used_by').first()
            if (existing and existing.expires_at > timezone.now()
                    and existing.used_by and existing.used_by.tab_number == tab_number):
                return Response({
                    'token': str(existing.token),
                    'url': f'/self-audit/{existing.token}/',
                    'expires_at': existing.expires_at,
                }, status=200)
            return Response({
                'error': 'С одного IP можно получить только одну ссылку в сутки. '
                         'Используйте ранее полученную ссылку или попробуйте завтра.',
            }, status=429)

    employee = Employee.objects.filter(
        tab_number=tab_number, is_active=True).first()
    if not employee:
        return Response({'error': 'Сотрудник не найден или не активен'}, status=404)

    ttl = getattr(settings, 'SELF_AUDIT_LINK_TTL_HOURS', 24)
    link = SelfAuditLink.objects.create(
        created_by=request.user if request.user.is_authenticated else None,
        expires_at=timezone.now() + timedelta(hours=ttl),
        used_by=employee,  # привязываем сразу к сотруднику
        max_uses=100,
    )

    if is_anon:
        cache.set(ip_key, str(link.token), getattr(
            settings, 'SELF_AUDIT_LINK_TTL_HOURS', 24) * 3600)

    return Response({
        'token': str(link.token),
        'url': f'/self-audit/{link.token}/',
        'expires_at': link.expires_at,
    }, status=201)


@api_view(['GET'])
@permission_classes([AllowAny])
def self_audit_session(request, token):
    """
    Данные по ссылке: сотрудник + оборудование + уже отправленные результаты.
    Ссылка привязана к сотруднику при создании.
    """
    link = SelfAuditLink.objects.filter(
        token=token).select_related('used_by').first()
    if not link:
        return Response({'error': 'Ссылка не найдена'}, status=404)
    if link.expires_at <= timezone.now():
        return Response({'error': 'Ссылка истекла (действует 24 часа)'}, status=410)

    employee = link.used_by
    if not employee:
        return Response({'error': 'Ссылка не привязана к сотруднику'}, status=400)

    data = _employee_data(employee)
    results = SelfAuditResult.objects.filter(
        link=link).select_related('device')
    data.update({
        'valid': True,
        'expires_at': link.expires_at,
        'results': [
            {
                'device_id': r.device_id,
                'status': r.status,
                'photos_count': r.photos.count(),
                'rejection_reason': r.rejection_reason,
            }
            for r in results
        ],
    })
    return Response(data)


@api_view(['POST'])
@permission_classes([AllowAny])
@parser_classes([MultiPartParser])
def submit_self_audit(request, token):
    """
    Отправка фото по устройству: device_id + photos[] (2-3 фото).
    Создаёт SelfAuditResult со статусом PENDING.
    """
    link = SelfAuditLink.objects.filter(token=token).first()
    if not link:
        return Response({'error': 'Ссылка не найдена'}, status=404)
    if link.expires_at <= timezone.now():
        return Response({'error': 'Ссылка истекла'}, status=410)

    device_id = request.data.get('device_id')
    photos = request.FILES.getlist('photos')

    min_photos = getattr(settings, 'SELF_AUDIT_MIN_PHOTOS', 2)
    max_photos = getattr(settings, 'SELF_AUDIT_MAX_PHOTOS', 3)
    if len(photos) < min_photos:
        return Response({'error': f'Минимум {min_photos} фото'}, status=400)
    if len(photos) > max_photos:
        return Response({'error': f'Максимум {max_photos} фото'}, status=400)
    max_mb = getattr(settings, 'SELF_AUDIT_MAX_PHOTO_MB', 5)
    for f in photos:
        if f.size > max_mb * 1024 * 1024:
            return Response({'error': f'Фото «{f.name}» больше {max_mb} МБ'}, status=400)

    # Сотрудник привязан к ссылке при создании
    employee = link.used_by
    if not employee:
        return Response({'error': 'Ссылка не привязана к сотруднику'}, status=400)

    device = Device.objects.filter(id=device_id, assigned_to=employee).first()
    if not device:
        return Response({'error': 'Устройство не закреплено за этим сотрудником'}, status=400)

    from django.db import transaction
    from django.db.models import F

    with transaction.atomic():
        result, created = SelfAuditResult.objects.get_or_create(
            link=link, device=device,
            defaults={'employee': employee,
                      'status': SelfAuditResult.Status.PENDING},
        )
        if not created and result.status == SelfAuditResult.Status.VERIFIED:
            return Response({'error': 'Устройство уже учтено комиссией'}, status=400)
        # REJECTED — разрешаем повторную отправку, сбрасываем в PENDING
        if not created and result.status == SelfAuditResult.Status.REJECTED:
            result.status = SelfAuditResult.Status.PENDING
            result.rejection_reason = ''
            result.save(update_fields=['status', 'rejection_reason'])

        # Загружаем фото (заменяем если повторная отправка)
        if not created:
            for old in result.photos.all():
                old.photo.delete(save=False)
                old.delete()
        # Имя фото = серийный номер устройства (+ индекс, т.к. фото 2-3)
        import os
        import re
        from django.core.files.base import ContentFile
        safe_serial = re.sub(r'[^A-Za-z0-9_-]', '_', device.serial_number)
        for idx, f in enumerate(photos, 1):
            ext = os.path.splitext(f.name)[1].lower() or '.jpg'
            photo = SelfAuditPhoto()
            photo.photo.save(f'{safe_serial}_{idx}{ext}',
                             ContentFile(f.read()), save=False)
            photo.save()
            result.photos.add(photo)

        SelfAuditLink.objects.filter(pk=link.pk).update(
            uses_count=F('uses_count') + 1,
            used=True,
            used_at=timezone.now(),
        )

    return Response({
        'status': 'submitted',
        'device_id': device.id,
        'photos_count': result.photos.count(),
    }, status=201)
