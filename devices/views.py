from django.db import models
from django.http import HttpResponse
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import Device, DeviceStatus, DeviceType
from .serializers import (
    DeviceSerializer,
    DeviceListSerializer,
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


def _detach_from_arm(device):
    """
    Устройство уходит из состава АРМ (ПВХ/новый/списан).
    Системный блок при этом расформировывает АРМ: комплектующие на ПВХ.
    """
    old_arm = device.arm
    if not old_arm:
        return
    device.arm = ''
    device.save(update_fields=['arm'])
    if device.device_type == DeviceType.SYSTEM:
        Device.objects.filter(arm=old_arm).exclude(pk=device.pk).update(
            arm='', status=DeviceStatus.PVH, assigned_to=None,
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
        if self.action in ("create", "import_excel"):
            return [IsAuthenticated(), IsAdminOrMOL()]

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
        qs = self.queryset
        if not (user.has_role("ADMIN") or user.has_role("MOL")
                or user.is_superuser or user.is_staff):
            qs = qs.filter(assigned_to__user=user)

        params = self.request.query_params
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("device_type"):
            qs = qs.filter(device_type=params["device_type"])
        if params.get("arm"):
            qs = qs.filter(arm__iexact=params["arm"])
        if params.get("mol_tab"):
            qs = qs.filter(mol__tab_number=params["mol_tab"])
        search = (params.get("search") or "").strip()
        if search:
            qs = qs.filter(
                models.Q(serial_number__icontains=search)
                | models.Q(name__icontains=search)
                | models.Q(arm__icontains=search)
            )
        return qs

    @action(detail=True, methods=["post"])
    def set_arm(self, request, serial_number=None):
        """
        Привязка комплектующих к АРМ без акта: ОЗУ/ССД/периферия/монитор (первично).
        Ноутбуки/планшеты/телефоны — отдельные рабочие места, не компоненты.
        Перемещение монитора между АРМ и отвязка — через акт ПП (target_arm).
        """
        device = self.get_object()
        new_arm = (request.data.get("arm") or "").strip()
        if device.device_type not in (
            DeviceType.SYSTEM, DeviceType.MONITOR, DeviceType.RAM,
            DeviceType.SSD, DeviceType.OTHER,
        ):
            return Response(
                {"error": "Это отдельное рабочее место, его нельзя сделать компонентом АРМ"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if device.device_type == DeviceType.MONITOR and device.arm and device.arm != new_arm:
            return Response(
                {"error": "Перемещение монитора между АРМ и отвязка — через акт приёма-передачи"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        device.arm = new_arm
        device.save(update_fields=["arm"])
        return Response({"serial_number": device.serial_number, "arm": device.arm})

    @action(detail=False, methods=["get"])
    def import_template(self, request):
        """Единый шаблон Excel для импорта устройств."""
        from .services import build_device_template
        response = HttpResponse(
            build_device_template(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="devices_template.xlsx"'
        return response

    @action(detail=False, methods=["post"], parser_classes=[MultiPartParser])
    def import_excel(self, request):
        """Импорт устройств из Excel по единому шаблону."""
        from .services import import_devices
        file_obj = request.FILES.get("file")
        if not file_obj:
            return Response({"error": "Файл не передан"}, status=status.HTTP_400_BAD_REQUEST)
        report = import_devices(file_obj, request.user)
        http_status = status.HTTP_400_BAD_REQUEST if report["errors"] else status.HTTP_200_OK
        return Response(report, status=http_status)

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

        # Комплектующие не в учёте SAP — возвращаются на ПВХ без МОЛ/локации
        if device.device_type not in (DeviceType.RAM, DeviceType.SSD, DeviceType.OTHER):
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
        previous_user = device.assigned_to.user if device.assigned_to else None
        old_status = device.get_status_display()
        device.return_to_pvh()
        _detach_from_arm(device)
        if previous_user:
            notify_equipment_status_changed(
                device, previous_user, old_status, "ПВХ")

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
            DeviceStatus.ASSIGNED: [
                DeviceStatus.REPAIR, DeviceStatus.PVH, DeviceStatus.WRITE_OFF, DeviceStatus.RESERVED,
            ],
            DeviceStatus.REPAIR: [DeviceStatus.ASSIGNED, DeviceStatus.PVH, DeviceStatus.WRITE_OFF],
            DeviceStatus.WRITE_OFF: [DeviceStatus.WRITTEN_OFF, DeviceStatus.ASSIGNED],
            DeviceStatus.WRITTEN_OFF: [],  # Конечный статус
            DeviceStatus.RESERVED: [DeviceStatus.PVH, DeviceStatus.ASSIGNED],
        }

        allowed_transitions = VALID_TRANSITIONS.get(device.status, [])
        if new_status not in allowed_transitions:
            return Response(
                {
                    "error": (
                        f"Нельзя перевести из '{device.get_status_display()}' "
                        f"в '{dict(DeviceStatus.choices)[new_status]}'. "
                        f"Разрешённые переходы: {[dict(DeviceStatus.choices)[s] for s in allowed_transitions]}"
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if new_status == DeviceStatus.ASSIGNED:
            tab = (request.data.get("assigned_tab") or "").strip()
            if tab:
                from staffapp.models import Employee
                emp = Employee.objects.filter(tab_number=tab).first()
                if not emp:
                    return Response(
                        {"error": f"Сотрудник с табельным {tab} не найден"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                device.assigned_to = emp
            if not device.assigned_to:
                return Response(
                    {"error": 'Нельзя перевести в "Закреплен" без указания пользователя'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        reason = (request.data.get("reason") or "").strip()
        if reason and new_status in (
            DeviceStatus.WRITE_OFF, DeviceStatus.WRITTEN_OFF, DeviceStatus.REPAIR,
        ):
            device.notes = f"{device.notes} | {reason}" if device.notes else reason

        if new_status in [DeviceStatus.WRITE_OFF, DeviceStatus.WRITTEN_OFF]:
            if not (request.user.has_role("ADMIN") or request.user.is_superuser
                    or request.user.is_staff):
                return Response(
                    {"error": "Только администратор может списывать оборудование"},
                    status=status.HTTP_403_FORBIDDEN,
                )

        if new_status == DeviceStatus.WRITTEN_OFF:
            device.mol = None
            device.assigned_to = None
            device.location = None
        else:
            # assigned_to — Employee (без локации); локацию берём от МОЛ
            if new_status == DeviceStatus.ASSIGNED and device.assigned_to:
                if device.mol and device.mol.get_location():
                    device.location = device.mol.get_location()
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

        # На складе/списано — не часть АРМ
        if new_status in (DeviceStatus.PVH, DeviceStatus.NEW, DeviceStatus.WRITTEN_OFF):
            _detach_from_arm(device)

        # Уведомляем о смене статуса
        recipient = (device.assigned_to.user if device.assigned_to else None) or device.mol
        if recipient:
            old_display = dict(DeviceStatus.choices).get(
                old_status, old_status)
            new_display = device.get_status_display()
            notify_equipment_status_changed(
                device, recipient, old_display, new_display)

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
        documents = Document.objects.filter(
            device=device).order_by("-created_at")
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
        inventory_items = InventoryItem.objects.filter(
            device=device).select_related("session").order_by("-scanned_at")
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
