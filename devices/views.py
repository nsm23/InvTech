from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from datetime import timedelta
from .models import Device, DeviceStatus
from .serializers import (
    DeviceSerializer,
    DeviceListSerializer,
    DeviceHistorySerializer,
)
from .permissions import (
    IsAdminUser,
    IsAdminOrMOL,
    IsAdminOrMOLOrOwner,
    CanAssignDevice,
    DeleteDevice,
)
from userapp.models import User
from notificationapp.services import (
    notify_equipment_status_changed,
)


class DeviceViewSet(viewsets.ModelViewSet):
    """
    ViewSet для управления оборудованием.
    """

    queryset = Device.objects.all().select_related(
        "mol", "assigned_to", "location", "created_by"
    )
    lookup_field = "serial_number"

    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        if self.action == "list":
            return DeviceListSerializer
        return DeviceSerializer

    def get_permissions(self):
        if self.action == "create":
            return [IsAuthenticated(), IsAdminUser()]

        if self.action == "destroy":
            return [IsAuthenticated(), DeleteDevice()]

        if self.action in ["assign_to_user", "return_to_pvh"]:
            return [IsAuthenticated(), CanAssignDevice()]

        if self.action in ["update", "partial_update", "change_status"]:
            return [IsAuthenticated(), IsAdminOrMOL()]

        if self.action in ["list", "retrieve"]:
            return [IsAuthenticated(), IsAdminOrMOLOrOwner()]

        return [IsAuthenticated(), IsAdminOrMOL()]

    def get_queryset(self):
        user = self.request.user

        if user.is_admin or user.is_mol:
            return self.queryset

        return self.queryset.filter(assigned_to=user)

    # ==================== ОСНОВНЫЕ ДЕЙСТВИЯ ====================

    @action(detail=True, methods=["post"])
    def assign_to_user(self, request, serial_number=None):
        """
        Выдать оборудование пользователю.
        """
        device = self.get_object()

        if device.status == DeviceStatus.WRITTEN_OFF:
            return Response(
                {"error": "Оборудование списано."}, status=status.HTTP_400_BAD_REQUEST
            )

        tab_number = request.data.get("tab_number")
        if not tab_number:
            return Response(
                {"error": "Не указан табельный номер"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = User.objects.get(tab_number=tab_number)
        except User.DoesNotExist:
            return Response(
                {"error": f"Пользователь с табельным номером {tab_number} не найден"},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not user.get_location():
            return Response(
                {"error": "Не указана локация"}, status=status.HTTP_400_BAD_REQUEST
            )

        device.assign_to_user(user)

        # Уведомляем пользователя о закреплении оборудования
        notify_equipment_status_changed(device, user, "NEW", device.status)

        return Response(
            {
                "status": "success",
                "message": f"Оборудование выдано пользователю {user.get_full_name()} ({user.tab_number})",
                "device_serial": device.serial_number,
                "assigned_to": user.tab_number,
                "assigned_to_full_name": user.get_full_name(),
                "new_status": device.status,
            }
        )

    @action(detail=True, methods=["post"])
    def return_to_pvh(self, request, serial_number=None):
        """
        Вернуть оборудование на ПВХ.
        """
        device = self.get_object()

        if device.status == DeviceStatus.WRITTEN_OFF:
            return Response(
                {"error": "Оборудование списано."}, status=status.HTTP_400_BAD_REQUEST
            )

        if not device.mol:
            return Response(
                {"error": "Не указан МОЛ, невозможно вернуть на ПВХ"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not device.mol.get_location():
            return Response(
                {"error": f"У МОЛ {device.mol.get_full_name()} не указана локация"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Уведомляем пользователя о возврате на ПВХ
        previous_user = device.assigned_to
        old_status = device.get_status_display()
        device.return_to_pvh()
        if previous_user:
            notify_equipment_status_changed(device, previous_user, old_status, "ПВХ")

        return Response(
            {
                "status": "success",
                "message": "Оборудование возвращено на ПВХ",
                "device_serial": device.serial_number,
                "mol": device.mol.tab_number if device.mol else None,
                "mol_full_name": device.mol.get_full_name() if device.mol else None,
                "location": str(device.location) if device.location else None,
                "new_status": device.status,
            }
        )

    @action(detail=True, methods=["post"])
    def change_status(self, request, serial_number=None):
        """
        Сменить статус оборудования.
        """
        device = self.get_object()
        new_status = request.data.get("status")

        if not new_status:
            return Response(
                {"error": "Не указан статус"}, status=status.HTTP_400_BAD_REQUEST
            )

        if new_status not in DeviceStatus.values:
            return Response(
                {
                    "error": f"Недопустимый статус. Доступны: {list(DeviceStatus.values)}"
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if device.status == new_status:
            return Response(
                {
                    "warning": f"Оборудование уже в статусе {device.get_status_display()}",
                    "device_serial": device.serial_number,
                    "current_status": device.status,
                }
            )

        # Проверка разрешённых переходов
        VALID_TRANSITIONS = {
            DeviceStatus.NEW: [DeviceStatus.PVH, DeviceStatus.RESERVED],
            DeviceStatus.PVH: [DeviceStatus.ASSIGNED, DeviceStatus.RESERVED, DeviceStatus.WRITE_OFF],
            DeviceStatus.ASSIGNED: [DeviceStatus.REPAIR, DeviceStatus.PVH, DeviceStatus.WRITE_OFF, DeviceStatus.RESERVED],
            DeviceStatus.REPAIR: [DeviceStatus.ASSIGNED, DeviceStatus.PVH, DeviceStatus.WRITE_OFF],
            DeviceStatus.WRITE_OFF: [DeviceStatus.WRITTEN_OFF, DeviceStatus.ASSIGNED],
            DeviceStatus.WRITTEN_OFF: [],  # Конечный статус
            DeviceStatus.RESERVED: [DeviceStatus.PVH, DeviceStatus.ASSIGNED],
        }

        allowed_transitions = VALID_TRANSITIONS.get(device.status, [])
        if new_status not in allowed_transitions:
            return Response(
                {
                    "error": f"Нельзя перевести из '{device.get_status_display()}' в '{dict(DeviceStatus.choices)[new_status]}'. "
                             f"Разрешённые переходы: {[dict(DeviceStatus.choices)[s] for s in allowed_transitions]}"
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if new_status == DeviceStatus.ASSIGNED and not device.assigned_to:
            return Response(
                {"error": 'Нельзя перевести в "Закреплен" без указания пользователя'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if new_status in [DeviceStatus.WRITE_OFF, DeviceStatus.WRITTEN_OFF]:
            if not request.user.is_admin:
                return Response(
                    {"error": "Только администратор может списывать оборудование"},
                    status=status.HTTP_403_FORBIDDEN,
                )

        if new_status == DeviceStatus.WRITTEN_OFF:
            device.mol = None
            device.assigned_to = None
            device.location = None
        else:
            if new_status == DeviceStatus.ASSIGNED and device.assigned_to:
                user_location = device.assigned_to.get_location()
                if user_location:
                    device.location = user_location
            elif new_status in [
                DeviceStatus.PVH,
                DeviceStatus.REPAIR,
                DeviceStatus.RESERVED,
            ]:
                if device.mol:
                    mol_location = device.mol.get_location()
                    if mol_location:
                        device.location = mol_location

        old_status = device.status
        device.status = new_status
        device.save()

        # Уведомляем о смене статуса
        recipient = device.assigned_to or device.mol
        if recipient:
            old_display = dict(DeviceStatus.choices).get(old_status, old_status)
            new_display = device.get_status_display()
            notify_equipment_status_changed(device, recipient, old_display, new_display)

        return Response(
            {
                "status": "success",
                "message": f"Статус изменен на {device.get_status_display()}",
                "device_serial": device.serial_number,
                "new_status": device.status,
                "location": str(device.location) if device.location else None,
            }
        )

    @action(detail=False, methods=["get"])
    def my_devices(self, request):
        """
        Получить список оборудования, закрепленного за текущим пользователем.
        """
        user = request.user
        devices = (
            Device.objects.filter(assigned_to=user, is_active=True)
            .exclude(status=DeviceStatus.WRITTEN_OFF)
            .select_related("mol", "location")
        )

        serializer = DeviceListSerializer(devices, many=True)

        return Response({"count": devices.count(), "results": serializer.data})

    @action(detail=True, methods=["get"])
    def history(self, request, serial_number=None):
        """
        История изменений оборудования (simple_history).
        """
        device = self.get_object()
        history_records = device.history.all().order_by("-history_date")

        data = []
        for record in history_records:
            changes = None
            if record.prev_record:
                diff = record.diff_against(record.prev_record)
                changes = {
                    "changed_fields": diff.changed_fields,
                    "old_values": diff.old_record.__dict__ if diff.old_record else None,
                    "new_values": diff.new_record.__dict__ if diff.new_record else None,
                }

            data.append(
                {
                    "date": record.history_date,
                    "user": (
                        record.history_user.get_full_name()
                        if record.history_user
                        else "Система"
                    ),
                    "user_tab": (
                        record.history_user.tab_number if record.history_user else None
                    ),
                    "type": record.get_history_type_display(),
                    "changes": changes,
                }
            )

        return Response(data)

    @action(detail=True, methods=["get"])
    def full_history(self, request, serial_number=None):
        """
        Полная история устройства: simple_history + документы + инвентаризация.
        """
        from docapp.models import Document
        from inventoryapp.models import InventoryItem
        
        device = self.get_object()
        
        # 1. Simple History (изменения модели)
        history_records = device.history.all().order_by("-history_date")
        events = []
        
        for record in history_records:
            event_type = "change"
            if "status" in str(record.changed_fields):
                event_type = "status"
            elif "assigned_to" in str(record.changed_fields):
                event_type = "owner"
            elif "location" in str(record.changed_fields):
                event_type = "location"
            
            events.append({
                "date": record.history_date,
                "type": event_type,
                "user": record.history_user.get_full_name() if record.history_user else "Система",
                "user_tab": record.history_user.tab_number if record.history_user else None,
                "description": f"Изменение: {', '.join(record.changed_fields)}",
                "changes": {
                    "changed_fields": list(record.changed_fields),
                } if hasattr(record, 'changed_fields') else None,
            })
        
        # 2. Документы
        documents = Document.objects.filter(device=device).order_by("-created_at")
        for doc in documents:
            events.append({
                "date": doc.created_at,
                "type": "document",
                "user": doc.created_by.get_full_name() if doc.created_by else "Система",
                "user_tab": doc.created_by.tab_number if doc.created_by else None,
                "description": f"Документ: {doc.get_doc_type_display()} - {doc.get_status_display()}",
                "document_id": doc.id,
            })
        
        # 3. Инвентаризация
        inventory_items = InventoryItem.objects.filter(device=device).select_related("session").order_by("-scanned_at")
        for item in inventory_items:
            events.append({
                "date": item.scanned_at,
                "type": "inventory",
                "user": item.session.started_by.get_full_name() if item.session.started_by else "Система",
                "user_tab": item.session.started_by.tab_number if item.session.started_by else None,
                "description": f"Инвентаризация: {item.session.name} - {'Найден' if item.found_in_db else 'Не найден'}",
                "session_id": item.session.id,
            })
        
        # Сортируем по дате (новые сверху)
        events.sort(key=lambda x: x["date"], reverse=True)

        return Response(events)

    @action(detail=False, methods=["post"])
    def mass_search(self, request):
        """
        Массовый поиск по списку значений.
        Принимает JSON: {"values": ["SN-123", "SN-456", ...], "type": "serial|tab|arm"}
        """
        values = request.data.get("values", [])
        search_type = request.data.get("type", "serial")
        
        if not values:
            return Response(
                {"error": "Не переданы значения для поиска"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        
        # Ограничение на количество
        if len(values) > 100:
            return Response(
                {"error": "Максимум 100 значений за один запрос"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        
        devices = []
        
        if search_type == "serial":
            # Частичный поиск по серийному номеру
            for value in values:
                found = Device.objects.filter(
                    serial_number__icontains=value.strip(),
                    is_active=True
                )
                devices.extend(found)
        
        elif search_type == "tab":
            # Точный поиск по табельному номеру
            for value in values:
                found = Device.objects.filter(
                    assigned_to__tab_number=value.strip(),
                    is_active=True
                )
                devices.extend(found)
        
        elif search_type == "arm":
            # Частичный поиск по АРМ
            for value in values:
                found = Device.objects.filter(
                    arm__icontains=value.strip(),
                    is_active=True
                )
                devices.extend(found)
        
        # Убираем дубликаты
        unique_devices = list({d.id: d for d in devices}.values())
        
        serializer = DeviceListSerializer(unique_devices, many=True)
        return Response({
            "count": len(unique_devices),
            "searched": len(values),
            "results": serializer.data,
        })

    # ==================== ТОЧНЫЙ ПОИСК ====================

    @action(detail=False, methods=["get"])
    def by_serial(self, request):
        """
        Частичный поиск по серийному номеру (contains)
        """
        serial = request.query_params.get("serial")
        if not serial:
            return Response(
                {"error": "Не указан серийный номер"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        devices = Device.objects.filter(
            serial_number__icontains=serial, is_active=True
        )
        
        if not devices.exists():
            return Response(
                {"error": f"Оборудование с серийным номером '{serial}' не найдено"},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Если найдено одно устройство — возвращаем детали
        if devices.count() == 1:
            serializer = self.get_serializer(devices.first())
            return Response(serializer.data)
        
        # Если несколько — возвращаем список
        serializer = DeviceListSerializer(devices, many=True)
        return Response({"count": devices.count(), "results": serializer.data})

    @action(detail=False, methods=["get"])
    def by_inventory(self, request):
        """
        Точный поиск по инвентарному номеру.
        """
        inventory = request.query_params.get("inventory")
        if not inventory:
            return Response(
                {"error": "Не указан инвентарный номер"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            device = Device.objects.get(inventory_number=inventory)
            serializer = self.get_serializer(device)
            return Response(serializer.data)
        except Device.DoesNotExist:
            return Response(
                {"error": f"Оборудование с инвентарным номером {inventory} не найдено"},
                status=status.HTTP_404_NOT_FOUND,
            )

    # ==================== ЧАСТИЧНЫЙ ПОИСК ====================

    @action(detail=False, methods=["get"])
    def by_serial_contains(self, request):
        """
        Частичный поиск по серийному номеру. Поддерживает:
        - 1234 -> содержит 1234
        - 1234*-> начинается с 1234
        - *1234-> заканчивается на 1234
        - *1234* -> содержит 1234
        """
        query = request.query_params.get("q", "").strip()
        if not query:
            return Response(
                {"error": "Не указан поисковый запрос (q)"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Определяем тип поиска
        if query.startswith("*") and query.endswith("*"):
            # *1234* -> содержит
            clean_query = query.strip("*")
            devices = Device.objects.filter(
                serial_number__icontains=clean_query, is_active=True
            )
        elif query.startswith("*"):
            # *1234 -> заканчивается на
            clean_query = query.lstrip("*")
            devices = Device.objects.filter(
                serial_number__endswith=clean_query, is_active=True
            )
        elif query.endswith("*"):
            # 1234* -> начинается с
            clean_query = query.rstrip("*")
            devices = Device.objects.filter(
                serial_number__startswith=clean_query, is_active=True
            )
        else:
            # 1234 -> содержит (как самый частый вариант)
            devices = Device.objects.filter(
                serial_number__icontains=query, is_active=True
            )

        if not devices.exists():
            return Response(
                {
                    "count": 0,
                    "results": [],
                    "message": f'По запросу "{query}" ничего не найдено',
                }
            )

        serializer = DeviceListSerializer(devices, many=True)
        return Response(
            {"count": devices.count(), "query": query, "results": serializer.data}
        )

    @action(detail=False, methods=["get"])
    def by_inventory_contains(self, request):
        """
        Частичный поиск по инвентарному номеру. Поддерживает:
        - INV-12 -> содержит INV-12
        - INV-12* -> начинается с INV-12
        - *12 -> заканчивается на 12
        - *12* -> содержит 12
        """
        query = request.query_params.get("q", "").strip()
        if not query:
            return Response(
                {"error": "Не указан поисковый запрос (q)"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Определяем тип поиска
        if query.startswith("*") and query.endswith("*"):
            clean_query = query.strip("*")
            devices = Device.objects.filter(
                inventory_number__icontains=clean_query, is_active=True
            )
        elif query.startswith("*"):
            clean_query = query.lstrip("*")
            devices = Device.objects.filter(
                inventory_number__endswith=clean_query, is_active=True
            )
        elif query.endswith("*"):
            clean_query = query.rstrip("*")
            devices = Device.objects.filter(
                inventory_number__startswith=clean_query, is_active=True
            )
        else:
            devices = Device.objects.filter(
                inventory_number__icontains=query, is_active=True
            )

        if not devices.exists():
            return Response(
                {
                    "count": 0,
                    "results": [],
                    "message": f'По запросу "{query}" ничего не найдено',
                }
            )

        serializer = DeviceListSerializer(devices, many=True)
        return Response(
            {"count": devices.count(), "query": query, "results": serializer.data}
        )

    # ==================== ПОИСК ПО АРМ И ПОЛЬЗОВАТЕЛЮ ====================

    @action(detail=False, methods=["get"])
    def by_arm(self, request):
        """
        Поиск оборудования по АРМ (частичное совпадение)
        """
        arm = request.query_params.get("arm")
        if not arm:
            return Response(
                {"error": "Не указан АРМ"}, status=status.HTTP_400_BAD_REQUEST
            )

        devices = Device.objects.filter(arm__icontains=arm, is_active=True)
        if not devices.exists():
            return Response(
                {
                    "count": 0,
                    "results": [],
                    "message": f'По АРМ "{arm}" ничего не найдено',
                }
            )

        serializer = DeviceListSerializer(devices, many=True)
        return Response({"count": devices.count(), "results": serializer.data})

    @action(detail=False, methods=["get"])
    def by_user(self, request):
        """
        Поиск оборудования по табельному номеру пользователя.
        """
        tab_number = request.query_params.get("tab_number")
        if not tab_number:
            return Response(
                {"error": "Не указан табельный номер"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = User.objects.get(tab_number=tab_number)
            devices = Device.objects.filter(assigned_to=user, is_active=True)

            serializer = DeviceListSerializer(devices, many=True)
            return Response(
                {
                    "user": {
                        "tab_number": user.tab_number,
                        "full_name": user.get_full_name(),
                        "email": user.email,
                    },
                    "count": devices.count(),
                    "results": serializer.data,
                }
            )
        except User.DoesNotExist:
            return Response(
                {"error": f"Пользователь с табельным номером {tab_number} не найден"},
                status=status.HTTP_404_NOT_FOUND,
            )


# =============================================================================
# Dashboard статистика (с кэшированием)
# =============================================================================

from django.core.cache import cache
from django.conf import settings

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def dashboard_stats(request):
    """
    Статистика для dashboard (с кэшированием на 10 минут).
    
    Показывает:
    - Оборудование (всего, закреплённого, на складе, у неактивных)
    - Документы (всего, на подписании, подписанные, просроченные)
    - По типам оборудования
    - По локациям (Топ-10)
    """
    cache_key = 'dashboard_stats'
    stats = cache.get(cache_key)
    
    if stats is None:
        from django.db.models import Count, Q
        from datetime import timedelta
        from docapp.models import Document, DocumentStatus
        
        # Оборудование
        devices_total = Device.objects.count()
        devices_assigned = Device.objects.filter(
            assigned_to__isnull=False
        ).count()
        devices_at_inactive = Device.objects.filter(
            assigned_to__is_active=False
        ).count()
        devices_in_stock = Device.objects.filter(
            assigned_to__isnull=True,
            status__in=['NEW', 'PVH', 'RESERVED']
        ).count()
        
        # Документы
        docs_total = Document.objects.count()
        docs_pending = Document.objects.filter(
            status__in=[DocumentStatus.DRAFT, DocumentStatus.PENDING_USER, DocumentStatus.PENDING_MOL]
        ).count()
        docs_completed = Document.objects.filter(
            status=DocumentStatus.COMPLETED
        ).count()
        docs_overdue = Document.objects.filter(
            status__in=[DocumentStatus.PENDING_USER, DocumentStatus.PENDING_MOL],
            updated_at__lt=timezone.now() - timedelta(days=7)
        ).count()
        
        # Оборудование по типам
        devices_by_type = list(Device.objects.values('device_type').annotate(
            count=Count('id')
        ).order_by('-count'))
        
        # Оборудование по локациям (Топ-10)
        devices_by_location = list(Device.objects.filter(
            location__isnull=False
        ).values(
            'location__region',
            'location__city',
            'location__building'
        ).annotate(
            count=Count('id')
        ).order_by('-count')[:10])
        
        # Оборудование по периодам
        now = timezone.now()
        devices_this_month = Device.objects.filter(
            created_at__gte=now - timedelta(days=30)
        ).count()
        devices_this_year = Device.objects.filter(
            created_at__gte=now - timedelta(days=365)
        ).count()
        
        # Топ МОЛов
        top_mols = list(Device.objects.filter(
            mol__isnull=False
        ).values(
            'mol__tab_number',
            'mol__last_name',
            'mol__first_name'
        ).annotate(
            count=Count('id')
        ).order_by('-count')[:10])
        
        stats = {
            'devices': {
                'total': devices_total,
                'assigned': devices_assigned,
                'at_inactive_employees': devices_at_inactive,
                'in_stock': devices_in_stock,
                'this_month': devices_this_month,
                'this_year': devices_this_year,
            },
            'documents': {
                'total': docs_total,
                'pending': docs_pending,
                'completed': docs_completed,
                'overdue': docs_overdue,
            },
            'devices_by_type': devices_by_type,
            'devices_by_location': devices_by_location,
            'top_mols': top_mols,
        }
        
        # Сохраняем в кэш на 10 минут
        cache.set(cache_key, stats, timeout=settings.DASHBOARD_CACHE_TIMEOUT)
    
    return Response(stats)
