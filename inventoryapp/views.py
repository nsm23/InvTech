from django.db import models
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser

from devices.permissions import IsAdminOrMOL
from devices.serializers import DeviceListSerializer
from .permissions import IsAuditorOrAdmin, IsVerifierOrAbove
from .models import (
    InventorySession, InventoryItem, InventoryStatus,
    InventoryCampaign,
    Commission, Shift, AuditResult,
    SelfAuditLink, SelfAuditResult,
    AuditLedger, AuditLedgerItem,
)
from .serializers import (
    InventorySessionSerializer, InventoryItemSerializer,
    InventoryCampaignSerializer,
    CommissionSerializer, ShiftSerializer, AuditResultSerializer,
    SelfAuditLinkSerializer, SelfAuditResultSerializer,
    AuditLedgerSerializer,
)
from .services import (
    scan_session,
    session_stats,
    unscanned_devices,
    export_session_xlsx,
    import_devices_from_excel,
)


class InventorySessionViewSet(viewsets.ModelViewSet):
    """
    Инвентаризации: создание сессии, скан, завершение, результаты, экспорт.
    """

    queryset = InventorySession.objects.select_related("started_by")
    lookup_field = "id"
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        return InventorySessionSerializer

    def get_permissions(self):
        if self.action in ("create", "destroy", "finish", "scan"):
            return [IsAuthenticated(), IsAdminOrMOL()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        serializer.save(started_by=self.request.user)

    def _active_session(self):
        session = self.get_object()
        if session.status != InventoryStatus.ACTIVE:
            return None, Response(
                {"error": "Инвентаризация уже завершена"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return session, None

    # ==================== СКАН ====================

    @action(detail=True, methods=["post"])
    def scan(self, request, id=None):
        """Ввод серийного номера со сканера."""
        session, error = self._active_session()
        if error:
            return error

        serial = request.data.get("serial")
        try:
            result = scan_session(session, serial)
        except ValueError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        result["counts"] = session_stats(session)
        return Response(result)

    # ==================== ЗАВЕРШЕНИЕ ====================

    @action(detail=True, methods=["post"])
    def finish(self, request, id=None):
        """Завершить инвентаризацию."""
        session, error = self._active_session()
        if error:
            return error

        session.status = InventoryStatus.FINISHED
        session.finished_at = timezone.now()
        session.save(update_fields=["status", "finished_at"])

        return Response(
            {
                "id": session.id,
                "name": session.name,
                "status": session.status,
                "finished_at": session.finished_at,
                "counts": session_stats(session),
            }
        )

    # ==================== РЕЗУЛЬТАТЫ ====================

    @action(detail=True, methods=["get"])
    def results(self, request, id=None):
        """Три панели: зелёные (в базе), жёлтые (не в базе), красные (не найдены)."""
        session = self.get_object()

        green_qs = InventoryItem.objects.filter(
            session=session, found_in_db=True
        ).select_related("device__mol", "device__location")
        yellow_qs = InventoryItem.objects.filter(session=session, found_in_db=False)
        red_qs = unscanned_devices(session)

        return Response(
            {
                "session": InventorySessionSerializer(session).data,
                "counts": session_stats(session),
                "green": {
                    "items": InventoryItemSerializer(green_qs, many=True).data,
                },
                "yellow": {
                    "items": InventoryItemSerializer(yellow_qs, many=True).data,
                },
                "red": {
                    "devices": DeviceListSerializer(red_qs, many=True).data,
                },
            }
        )

    # ==================== ЭКСПОРТ ====================

    @action(detail=True, methods=["get"])
    def export(self, request, id=None):
        """Экспорт отчёта инвентаризации в .xlsx."""
        session = self.get_object()
        data = export_session_xlsx(session)
        filename = f"inventory_{session.id}_{timezone.now():%Y-%m-%d}.xlsx"
        response = HttpResponse(
            data,
            content_type=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
        )
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


class DeviceImportView(APIView):
    """Загрузка оборудования из Excel в базу (поля — как в модели Device)."""

    permission_classes = [IsAuthenticated, IsAdminOrMOL]
    parser_classes = [MultiPartParser]

    def post(self, request):
        file_obj = request.FILES.get("file")
        if not file_obj:
            return Response(
                {"error": "Файл не передан"}, status=status.HTTP_400_BAD_REQUEST
            )
        report = import_devices_from_excel(file_obj)
        http_status = status.HTTP_400_BAD_REQUEST if report["errors"] else status.HTTP_200_OK
        return Response(report, status=http_status)


# =============================================================================
# Комиссии
# =============================================================================

def _build_scan_template():
    """Полный шаблон Excel: серийник, инвентарный, наименование, МОЛ, пользователь"""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    import io

    wb = Workbook()
    ws = wb.active
    ws.title = "Сканы"
    headers = ["Серийный номер", "Инвентарный номер", "Наименование", "МОЛ", "Пользователь"]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="0033A0", end_color="0033A0", fill_type="solid")
    for col, width in zip('ABCDE', [25, 25, 35, 30, 30]):
        ws.column_dimensions[col].width = width
    # Примеры
    ws.append(["SN-12345", "INV-001", "Ноутбук Lenovo ThinkPad", "Иванов И.И.", "Петров П.П."])
    ws.append(["SN-67890", "", "Монитор Dell 24", "Иванов И.И.", ""])

    output = io.BytesIO()
    wb.save(output)
    return output.getvalue()


class InventoryCampaignViewSet(viewsets.ModelViewSet):
    """Кампании инвентаризации: начать (даты), список, завершить → архив"""
    queryset = InventoryCampaign.objects.all()
    serializer_class = InventoryCampaignSerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        if self.action in ('create', 'update', 'partial_update', 'destroy', 'finish'):
            return [IsAuthenticated(), IsAuditorOrAdmin()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=True, methods=['post'])
    def finish(self, request, pk=None):
        """
        Закончить инвентаризацию: комиссии деактивируются, смены закрываются,
        данные уходят в архив/историю. Только AUDITOR/ADMIN.
        """
        campaign = self.get_object()
        user = request.user
        if not (user.has_role('ADMIN') or user.has_role('AUDITOR') or user.is_superuser or user.is_staff):
            return Response(
                {'error': 'Завершить инвентаризацию может только аудитор'},
                status=status.HTTP_403_FORBIDDEN
            )
        if campaign.status == InventoryCampaign.Status.COMPLETED:
            return Response({'error': 'Инвентаризация уже завершена'}, status=status.HTTP_400_BAD_REQUEST)
        campaign.finish(user)
        return Response({
            'status': 'completed',
            'commissions_archived': campaign.commissions.count(),
        })


class CommissionViewSet(viewsets.ModelViewSet):
    """ViewSet для управления комиссиями"""
    queryset = Commission.objects.select_related('chairman', 'created_by').prefetch_related('members')
    serializer_class = CommissionSerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        # Write-действия — только AUDITOR/ADMIN
        if self.action in ('create', 'update', 'partial_update', 'destroy'):
            return [IsAuthenticated(), IsAuditorOrAdmin()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def _can_bulk(self, user, commission):
        """Массовая загрузка — председатель, AUDITOR, ADMIN"""
        return (
            user.has_role('ADMIN') or user.has_role('AUDITOR')
            or user.is_superuser or user.is_staff
            or commission.chairman_id == user.id
        )

    def _get_or_create_shift(self, commission, user):
        """Найти активную смену пользователя в комиссии или создать новую"""
        shift = Shift.objects.filter(
            commission=commission,
            opened_by=user,
            status__in=[Shift.Status.ACTIVE, Shift.Status.PAUSED],
        ).first()
        if not shift:
            shift = Shift.objects.create(commission=commission, opened_by=user)
        elif shift.status == Shift.Status.PAUSED:
            shift.status = Shift.Status.ACTIVE
            shift.save(update_fields=['status'])
        return shift

    @action(detail=True, methods=['get'])
    def scan_template(self, request, pk=None):
        """Шаблон Excel для массовой загрузки: серийник, инвентарный, наименование, МОЛ, пользователь"""
        response = HttpResponse(
            _build_scan_template(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="scan_template.xlsx"'
        return response

    @action(detail=True, methods=['post'], parser_classes=[MultiPartParser])
    def bulk_upload(self, request, pk=None):
        """
        Массовая загрузка сканов в комиссию (председатель/AUDITOR/ADMIN).
        
        Варианты:
        - serials: JSON-строка со списком ["SN-1","SN-2"] или текст (строки/запятые)
        - file: Excel с колонкой "Серийный номер"
        
        Смена создаётся автоматически от имени текущего пользователя.
        """
        commission = self.get_object()
        if not self._can_bulk(request.user, commission):
            return Response(
                {'error': 'Массовая загрузка доступна только председателю комиссии или аудитору'},
                status=status.HTTP_403_FORBIDDEN
            )
        if not commission.is_active:
            return Response({'error': 'Комиссия не активна'}, status=status.HTTP_400_BAD_REQUEST)

        serials = []
        rows_data = []  # (serial, inventory, name, mol, user)
        source = AuditResult.Source.BULK

        file_obj = request.FILES.get('file')
        if file_obj:
            # Excel: 5 колонок — серийник, инвентарный, наименование, МОЛ, пользователь
            from openpyxl import load_workbook
            try:
                wb = load_workbook(file_obj, data_only=True)
            except Exception:
                return Response({'error': 'Не удалось прочитать Excel'}, status=status.HTTP_400_BAD_REQUEST)
            ws = wb.active
            for row in ws.iter_rows(min_row=2, max_col=5, values_only=True):
                vals = [str(v).strip() if v is not None else '' for v in row]
                vals += [''] * (5 - len(vals))
                serial, inventory, name, mol, user = vals[:5]
                if not serial and not inventory:
                    continue
                rows_data.append((serial, inventory, name, mol, user))
            source = AuditResult.Source.EXCEL
        else:
            # Массив: JSON-список или текст
            import json
            raw = request.data.get('serials', '')
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    serials = [str(s).strip() for s in parsed]
            except (json.JSONDecodeError, TypeError):
                import re
                serials = [s.strip() for s in re.split(r'[\n,;]+', raw)]
            rows_data = [(s, '', '', '', '') for s in serials]

        rows_data = [r for r in rows_data if r[0] or r[1]]
        if not rows_data:
            return Response({'error': 'Не переданы серийники'}, status=status.HTTP_400_BAD_REQUEST)
        if len(rows_data) > 1000:
            return Response({'error': 'Максимум 1000 строк за раз'}, status=status.HTTP_400_BAD_REQUEST)

        shift = self._get_or_create_shift(commission, request.user)

        from devices.models import Device
        created, found = 0, 0
        for serial, inventory, name, mol, user in rows_data:
            # Поиск: сначала по серийнику, потом по инвентарному
            device = None
            if serial:
                device = Device.objects.filter(serial_number__iexact=serial).first()
            if not device and inventory:
                device = Device.objects.filter(inventory_number__iexact=inventory).first()

            key_serial = serial or (device.serial_number if device else inventory)
            duplicate = AuditResult.objects.filter(
                shift__commission=commission, serial_number__iexact=key_serial,
            ).exclude(status=AuditResult.Status.DELETED).first()
            AuditResult.objects.create(
                shift=shift,
                scanned_by=request.user,
                serial_number=key_serial,
                inventory_number=inventory or (device.inventory_number if device else ''),
                device=device,
                location=shift.location,
                status=AuditResult.Status.VERIFIED if device else AuditResult.Status.UNVERIFIED,
                is_duplicate=duplicate is not None,
                duplicate_of=duplicate,
                scan_source=source,
                declared_name=name,
                declared_mol=mol,
                declared_user=user,
            )
            created += 1
            if device:
                found += 1

        return Response({
            'shift_id': shift.id,
            'created': created,
            'found_in_db': found,
            'not_found': created - found,
            'source': source,
        }, status=status.HTTP_201_CREATED)


class ShiftViewSet(viewsets.ModelViewSet):
    """ViewSet для управления сменами"""
    queryset = Shift.objects.select_related('commission', 'opened_by')
    serializer_class = ShiftSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """
        Видимость смен:
        - ADMIN / AUDITOR — все смены
        - Председатель комиссии — все смены своих комиссий
        - Проверяющий (участник) — только свои смены
        """
        qs = super().get_queryset()
        user = self.request.user

        # Главные видят всё
        if user.has_role('ADMIN') or user.has_role('AUDITOR') or user.is_superuser or user.is_staff:
            return qs

        # Председатель — смены своих комиссий + свои
        chaired = Commission.objects.filter(chairman=user).values_list('id', flat=True)
        if chaired:
            return qs.filter(
                models.Q(commission_id__in=chaired) | models.Q(opened_by=user)
            )

        # Обычный проверяющий — только свои смены
        return qs.filter(opened_by=user)

    def list(self, request, *args, **kwargs):
        qs = self.get_queryset()
        # Фильтр по комиссии (для архива)
        commission_id = request.query_params.get('commission')
        if commission_id:
            qs = qs.filter(commission_id=commission_id)
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)

    def perform_create(self, serializer):
        serializer.save(opened_by=self.request.user)

    @action(detail=False, methods=['get'])
    def inspectors(self, request):
        """
        Список проверяющих (участников активных комиссий).
        Каждый участник + его комиссия — для выбора при открытии смены.
        """
        commissions = Commission.objects.filter(is_active=True).prefetch_related('members')
        inspectors = []
        for commission in commissions:
            # Председатель тоже может сканировать
            users = list(commission.members.all())
            if commission.chairman and commission.chairman not in users:
                users.append(commission.chairman)
            for user in users:
                inspectors.append({
                    'user_id': user.id,
                    'full_name': user.get_full_name() or user.username,
                    'tab_number': user.tab_number,
                    'commission_id': commission.id,
                    'commission_name': commission.name,
                })
        return Response(inspectors)

    @action(detail=False, methods=['post'])
    def open_for(self, request):
        """
        Открыть смену за проверяющего.
        Комиссия определяется автоматически по членству проверяющего.
        
        POST {"inspector_id": 5}
        """
        inspector_id = request.data.get('inspector_id')
        if not inspector_id:
            return Response(
                {'error': 'Не указан проверяющий'},
                status=status.HTTP_400_BAD_REQUEST
            )

        from userapp.models import User
        inspector = User.objects.filter(id=inspector_id).first()
        if not inspector:
            return Response(
                {'error': 'Проверяющий не найден'},
                status=status.HTTP_404_NOT_FOUND
            )

        # Находим активную комиссию где он участник или председатель
        commission = Commission.objects.filter(is_active=True).filter(
            models.Q(members=inspector) | models.Q(chairman=inspector)
        ).first()
        if not commission:
            return Response(
                {'error': 'Проверяющий не состоит ни в одной активной комиссии'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Проверяем — нет ли уже открытой смены у этого проверяющего
        existing = Shift.objects.filter(
            opened_by=inspector,
            status__in=[Shift.Status.ACTIVE, Shift.Status.PAUSED],
        ).first()
        if existing:
            return Response(
                ShiftSerializer(existing).data,
                status=status.HTTP_200_OK
            )

        shift = Shift.objects.create(
            commission=commission,
            opened_by=inspector,
        )
        return Response(ShiftSerializer(shift).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def close(self, request, pk=None):
        """Закрыть смену"""
        shift = self.get_object()
        shift.close()
        return Response({'status': 'shift closed'})

    @action(detail=True, methods=['get'])
    def export(self, request, pk=None):
        """Выгрузка результатов смены в Excel"""
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill

        shift = self.get_object()
        results = shift.audit_results.select_related(
            'scanned_by', 'device', 'device__mol', 'device__assigned_to', 'location'
        ).order_by('scanned_at')

        wb = Workbook()
        ws = wb.active
        ws.title = "Результаты смены"

        # Шапка
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="0033A0", end_color="0033A0", fill_type="solid")
        headers = [
            "№", "Время скана", "Серийный номер", "Инвентарный номер",
            "Наименование", "Статус", "МОЛ", "Таб. МОЛ",
            "Пользователь", "Таб. пользователя", "Местоположение",
            "Кто сканировал", "Дубликат", "Причина удаления",
        ]
        ws.append(headers)
        for cell in ws[1]:
            cell.font = header_font
            cell.fill = header_fill

        # Строки
        status_labels = dict(AuditResult.Status.choices)
        for idx, r in enumerate(results, 1):
            ws.append([
                idx,
                r.scanned_at.strftime("%d.%m.%Y %H:%M:%S"),
                r.serial_number,
                r.inventory_number or "",
                r.device.name if r.device else "",
                status_labels.get(r.status, r.status),
                r.device.mol.get_full_name() if r.device and r.device.mol else "",
                r.device.mol.tab_number if r.device and r.device.mol else "",
                r.device.assigned_to.full_name if r.device and r.device.assigned_to else "",
                r.device.assigned_to.tab_number if r.device and r.device.assigned_to else "",
                r.location.full_address if r.location else "",
                r.scanned_by.get_full_name() if r.scanned_by else "",
                "Да" if r.is_duplicate else "",
                r.deletion_reason or "",
            ])

        # Ширины колонок
        widths = [5, 20, 20, 20, 30, 15, 25, 12, 25, 15, 40, 25, 10, 30]
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[chr(64 + i)].width = w

        import io
        output = io.BytesIO()
        wb.save(output)
        output.seek(0)

        filename = f"shift_{shift.id}_{shift.opened_at:%Y-%m-%d}.xlsx"
        response = HttpResponse(
            output.read(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response
    
    @action(detail=True, methods=['post'])
    def pause(self, request, pk=None):
        """Поставить на паузу"""
        shift = self.get_object()
        shift.status = Shift.Status.PAUSED
        shift.save(update_fields=['status'])
        return Response({'status': 'shift paused'})

    @action(detail=True, methods=['post'])
    def resume(self, request, pk=None):
        """Возобновить смену"""
        shift = self.get_object()
        shift.status = Shift.Status.ACTIVE
        shift.save(update_fields=['status'])
        return Response({'status': 'shift resumed'})

    @action(detail=True, methods=['post'])
    def set_location(self, request, pk=None):
        """
        Установить/сменить локацию сканирования (этаж, кабинет).
        POST {"location_id": 5} или {"location_id": null} чтобы сбросить.
        Новые сканы будут с этой локацией.
        """
        shift = self.get_object()
        location_id = request.data.get('location_id')

        if location_id:
            from locationapp.models import Location
            location = Location.objects.filter(id=location_id).first()
            if not location:
                return Response({'error': 'Локация не найдена'}, status=status.HTTP_404_NOT_FOUND)
            shift.location = location
        else:
            shift.location = None

        shift.save(update_fields=['location'])
        return Response({
            'status': 'location set',
            'location_id': shift.location_id,
            'location': shift.location.full_address if shift.location else None,
        })

    @action(detail=True, methods=['post'])
    def scan(self, request, pk=None):
        """
        Сканирование серийного номера в смене.
        
        Логика:
        - Смена должна быть активна
        - Ищем устройство по серийнику в БД
        - Проверяем дубликаты (уже сканировали в этой смене?)
        - Создаём AuditResult: VERIFIED (найдено) / UNVERIFIED (не найдено)
        - Повторное сканирование засчитываем всегда с пометкой дубликат
        """
        shift = self.get_object()
        
        if shift.status != Shift.Status.ACTIVE:
            return Response(
                {'error': 'Смена не активна. Возобновите или откройте новую смену.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        serial = (request.data.get('serial') or '').strip()
        if not serial:
            return Response(
                {'error': 'Не указан серийный номер'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Ищем устройство в базе
        from devices.models import Device
        device = Device.objects.filter(serial_number__iexact=serial).first()
        
        # Проверяем дубликаты в этой смене (не удалённые)
        duplicate = AuditResult.objects.filter(
            shift=shift,
            serial_number__iexact=serial,
        ).exclude(status=AuditResult.Status.DELETED).first()
        
        # Создаём результат
        result = AuditResult.objects.create(
            shift=shift,
            scanned_by=request.user,
            serial_number=serial,
            inventory_number=device.inventory_number if device else '',
            device=device,
            location=shift.location,
            status=AuditResult.Status.VERIFIED if device else AuditResult.Status.UNVERIFIED,
            is_duplicate=duplicate is not None,
            duplicate_of=duplicate,
        )
        
        response_data = {
            'result': AuditResultSerializer(result).data,
            'found_in_db': device is not None,
            'scan_count': shift.audit_results.exclude(status=AuditResult.Status.DELETED).count(),
        }
        
        # Информация об устройстве
        if device:
            response_data['device_info'] = {
                'name': device.name,
                'type': device.get_device_type_display(),
                'mol': device.mol.get_full_name() if device.mol else None,
                'mol_tab': device.mol.tab_number if device.mol else None,
                'assigned_to': device.assigned_to.full_name if device.assigned_to else None,
                'assigned_tab': device.assigned_to.tab_number if device.assigned_to else None,
                'location': device.location.full_address if device.location else None,
            }
        
        # Информация о дубликате — кто/когда сканировал ранее
        if duplicate:
            response_data['duplicate_info'] = {
                'scanned_by': duplicate.scanned_by.get_full_name() if duplicate.scanned_by else '—',
                'scanned_at': duplicate.scanned_at,
            }
        
        return Response(response_data, status=status.HTTP_201_CREATED)

    def _can_bulk(self, user, shift):
        """Массовое внесение — председатель комиссии, AUDITOR или ADMIN"""
        return (
            user.has_role('ADMIN') or user.has_role('AUDITOR')
            or user.is_superuser or user.is_staff
            or shift.commission.chairman_id == user.id
        )

    def _create_scan(self, shift, serial, user, source):
        """Создать результат скана (общая логика для сканера/массива/Excel)"""
        from devices.models import Device
        device = Device.objects.filter(serial_number__iexact=serial).first()
        duplicate = AuditResult.objects.filter(
            shift=shift, serial_number__iexact=serial,
        ).exclude(status=AuditResult.Status.DELETED).first()
        return AuditResult.objects.create(
            shift=shift,
            scanned_by=user,
            serial_number=serial,
            inventory_number=device.inventory_number if device else '',
            device=device,
            location=shift.location,
            status=AuditResult.Status.VERIFIED if device else AuditResult.Status.UNVERIFIED,
            is_duplicate=duplicate is not None,
            duplicate_of=duplicate,
            scan_source=source,
        )

    @action(detail=True, methods=['post'])
    def bulk_scan(self, request, pk=None):
        """
        Массовое внесение серийников списком (председатель/AUDITOR/ADMIN).
        POST {"serials": ["SN-1", "SN-2", ...]}
        """
        shift = self.get_object()
        if not self._can_bulk(request.user, shift):
            return Response(
                {'error': 'Массовое внесение доступно только председателю комиссии или аудитору'},
                status=status.HTTP_403_FORBIDDEN
            )
        if shift.status != Shift.Status.ACTIVE:
            return Response({'error': 'Смена не активна'}, status=status.HTTP_400_BAD_REQUEST)

        serials = request.data.get('serials', [])
        if not serials or not isinstance(serials, list):
            return Response({'error': 'Передайте список серийников'}, status=status.HTTP_400_BAD_REQUEST)
        if len(serials) > 500:
            return Response({'error': 'Максимум 500 серийников за раз'}, status=status.HTTP_400_BAD_REQUEST)

        created, found = 0, 0
        for raw in serials:
            serial = str(raw).strip()
            if not serial:
                continue
            result = self._create_scan(shift, serial, request.user, AuditResult.Source.BULK)
            created += 1
            if result.device:
                found += 1

        return Response({
            'created': created,
            'found_in_db': found,
            'not_found': created - found,
            'scan_count': shift.audit_results.exclude(status=AuditResult.Status.DELETED).count(),
        }, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['get'])
    def scan_template(self, request, pk=None):
        """Скачать шаблон Excel для загрузки сканов (одна колонка — Серийный номер)"""
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        import io

        wb = Workbook()
        ws = wb.active
        ws.title = "Сканы"
        ws.append(["Серийный номер"])
        ws["A1"].font = Font(bold=True, color="FFFFFF")
        ws["A1"].fill = PatternFill(start_color="0033A0", end_color="0033A0", fill_type="solid")
        ws.column_dimensions['A'].width = 30
        # Примеры
        ws.append(["SN-12345"])
        ws.append(["SN-67890"])

        output = io.BytesIO()
        wb.save(output)
        output.seek(0)
        response = HttpResponse(
            output.read(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="scan_template.xlsx"'
        return response

    @action(detail=True, methods=['post'], parser_classes=[MultiPartParser])
    def upload_scans(self, request, pk=None):
        """
        Загрузка сканов из Excel (председатель/AUDITOR/ADMIN).
        Файл: одна колонка "Серийный номер" (первая строка — заголовок).
        """
        shift = self.get_object()
        if not self._can_bulk(request.user, shift):
            return Response(
                {'error': 'Загрузка доступна только председателю комиссии или аудитору'},
                status=status.HTTP_403_FORBIDDEN
            )
        if shift.status != Shift.Status.ACTIVE:
            return Response({'error': 'Смена не активна'}, status=status.HTTP_400_BAD_REQUEST)

        file_obj = request.FILES.get('file')
        if not file_obj:
            return Response({'error': 'Файл не передан'}, status=status.HTTP_400_BAD_REQUEST)

        from openpyxl import load_workbook
        try:
            wb = load_workbook(file_obj, data_only=True)
        except Exception:
            return Response({'error': 'Не удалось прочитать Excel файл'}, status=status.HTTP_400_BAD_REQUEST)

        ws = wb.active
        created, found, skipped = 0, 0, 0
        for row in ws.iter_rows(min_row=2, max_col=1, values_only=True):
            serial = str(row[0]).strip() if row[0] else ''
            if not serial:
                skipped += 1
                continue
            result = self._create_scan(shift, serial, request.user, AuditResult.Source.EXCEL)
            created += 1
            if result.device:
                found += 1

        return Response({
            'created': created,
            'found_in_db': found,
            'not_found': created - found,
            'skipped_empty': skipped,
            'scan_count': shift.audit_results.exclude(status=AuditResult.Status.DELETED).count(),
        }, status=status.HTTP_201_CREATED)


class AuditResultViewSet(viewsets.ModelViewSet):
    """ViewSet для результатов сканирования (изменения только через actions)"""
    queryset = AuditResult.objects.select_related('shift', 'scanned_by', 'device')
    serializer_class = AuditResultSerializer
    permission_classes = [IsAuthenticated]

    def create(self, request, *args, **kwargs):
        return Response({'error': 'Создание только через scan/bulk_upload'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def update(self, request, *args, **kwargs):
        return Response({'error': 'Изменение только через actions'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def partial_update(self, request, *args, **kwargs):
        return Response({'error': 'Изменение только через actions'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def destroy(self, request, *args, **kwargs):
        return Response({'error': 'Удаление только через soft_delete'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user

        # Видимость: ADMIN/AUDITOR — всё; председатель — свои комиссии; участник — свои сканы
        if not (user.has_role('ADMIN') or user.has_role('AUDITOR') or user.is_superuser or user.is_staff):
            chaired = Commission.objects.filter(chairman=user).values_list('id', flat=True)
            if chaired:
                qs = qs.filter(
                    models.Q(shift__commission_id__in=chaired) | models.Q(scanned_by=user)
                )
            else:
                qs = qs.filter(scanned_by=user)

        # Фильтр по смене
        shift_id = self.request.query_params.get('shift')
        if shift_id:
            qs = qs.filter(shift_id=shift_id)
        # Фильтр "только мои"
        mine = self.request.query_params.get('mine')
        if mine == 'true':
            qs = qs.filter(scanned_by=user)
        return qs

    def perform_create(self, serializer):
        serializer.save(scanned_by=self.request.user)

    @action(detail=True, methods=['post'])
    def soft_delete(self, request, pk=None):
        """Мягкое удаление — причина обязательна, удаляет только тот кто сканировал"""
        result = self.get_object()

        # Удалять может только тот кто сканировал
        if result.scanned_by != request.user:
            return Response(
                {'error': 'Удалять может только тот, кто сканировал'},
                status=status.HTTP_403_FORBIDDEN
            )

        reason = (request.data.get('reason') or '').strip()
        if not reason:
            return Response(
                {'error': 'Укажите причину удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        result.soft_delete(request.user, reason)
        return Response({'status': 'deleted', 'reason': reason})


class SelfAuditLinkViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet для ссылок самоинвентаризации (только чтение, свои ссылки)"""
    queryset = SelfAuditLink.objects.select_related('created_by')
    serializer_class = SelfAuditLinkSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        # AUDITOR/ADMIN видят все, остальные — только свои
        if user.has_role('ADMIN') or user.has_role('AUDITOR') or user.is_superuser or user.is_staff:
            return super().get_queryset()
        return super().get_queryset().filter(created_by=user)


class SelfAuditResultViewSet(viewsets.ModelViewSet):
    """ViewSet для результатов самоинвентаризации"""
    queryset = SelfAuditResult.objects.select_related('link', 'employee', 'device', 'verified_by')
    serializer_class = SelfAuditResultSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        # VERIFIER/AUDITOR/ADMIN видят все, остальные — только свои результаты
        if not (user.has_role('VERIFIER') or user.has_role('AUDITOR') or user.has_role('ADMIN')
                or user.is_superuser or user.is_staff):
            qs = qs.filter(employee__user=user)
        status_filter = self.request.query_params.get('status')
        if status_filter:
            qs = qs.filter(status=status_filter)
        return qs

    def create(self, request, *args, **kwargs):
        return Response({'error': 'Создание через публичную самоинвентаризацию'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def update(self, request, *args, **kwargs):
        return Response({'error': 'Изменение только через verify/reject'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def partial_update(self, request, *args, **kwargs):
        return Response({'error': 'Изменение только через verify/reject'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def destroy(self, request, *args, **kwargs):
        return Response({'error': 'Удаление запрещено'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def _can_verify(self, user):
        """Проверять может VERIFIER, AUDITOR, ADMIN"""
        return (
            user.has_role('VERIFIER') or user.has_role('AUDITOR') or user.has_role('ADMIN')
            or user.is_superuser or user.is_staff
        )

    @action(detail=True, methods=['post'])
    def verify(self, request, pk=None):
        """Подтвердить результат"""
        if not self._can_verify(request.user):
            return Response({'error': 'Нет прав на проверку'}, status=status.HTTP_403_FORBIDDEN)
        result = self.get_object()
        result.status = SelfAuditResult.Status.VERIFIED
        result.verified_at = timezone.now()
        result.verified_by = request.user
        result.save(update_fields=['status', 'verified_at', 'verified_by'])
        return Response({'status': 'verified'})
    
    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        """Отклонить результат"""
        if not self._can_verify(request.user):
            return Response({'error': 'Нет прав на проверку'}, status=status.HTTP_403_FORBIDDEN)
        result = self.get_object()
        result.status = SelfAuditResult.Status.REJECTED
        result.verified_at = timezone.now()
        result.verified_by = request.user
        result.rejection_reason = request.data.get('reason', '')
        result.save(update_fields=['status', 'verified_at', 'verified_by', 'rejection_reason'])
        return Response({'status': 'rejected'})


class AuditLedgerViewSet(viewsets.ModelViewSet):
    """ViewSet для ведомостей"""
    queryset = AuditLedger.objects.select_related('commission', 'uploaded_by')
    serializer_class = AuditLedgerSerializer
    permission_classes = [IsAuthenticated]
    
    def perform_create(self, serializer):
        serializer.save(uploaded_by=self.request.user)