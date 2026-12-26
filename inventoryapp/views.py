from django.db import models, transaction
from django.db.models import Count
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser

from devices.permissions import IsAdminOrMOL
from .permissions import IsAuditorOrAdmin
from rest_framework.pagination import PageNumberPagination

from .models import (
    InventoryCampaign,
    Commission, Shift, AuditResult,
    SelfAuditLink, SelfAuditResult,
    AuditLedger, AuditLedgerItem,
)
from .serializers import (
    InventoryCampaignSerializer,
    CommissionSerializer, ShiftSerializer, AuditResultSerializer,
    SelfAuditLinkSerializer, SelfAuditResultSerializer,
    AuditLedgerSerializer, AuditLedgerItemSerializer,
)
from .services import (
    import_devices_from_excel,
    create_scan_result,
    build_ledger_template,
)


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
        report = import_devices_from_excel(file_obj, request.user)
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
    headers = ["Серийный номер", "Инвентарный номер",
               "Наименование", "МОЛ", "Пользователь"]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="0033A0",
                                end_color="0033A0", fill_type="solid")
    for col, width in zip('ABCDE', [25, 25, 35, 30, 30]):
        ws.column_dimensions[col].width = width
    # Примеры
    ws.append(["SN-12345", "INV-001", "Ноутбук Lenovo ThinkPad",
              "Иванов И.И.", "Петров П.П."])
    ws.append(["SN-67890", "", "Монитор Dell 24", "Иванов И.И.", ""])

    output = io.BytesIO()
    wb.save(output)
    return output.getvalue()


class InventoryCampaignViewSet(viewsets.ModelViewSet):
    """Кампании инвентаризации: начать (даты), список, завершить → архив"""
    queryset = InventoryCampaign.objects.annotate(
        commissions_count_ann=Count('commissions'))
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
        from taskapp.tasks import generate_reconciliation_task
        generate_reconciliation_task.delay(campaign.id)
        return Response({
            'status': 'completed',
            'commissions_archived': campaign.commissions.count(),
        })

    @action(detail=True, methods=['get'])
    def stats(self, request, pk=None):
        """Аналитика инвентаризации: все разрезы (кэш 10 мин)."""
        from .services import inventory_stats
        data = inventory_stats(
            pk, department=request.query_params.get('department'))
        if data is None:
            return Response({'error': 'Кампания не найдена'}, status=status.HTTP_404_NOT_FOUND)
        return Response(data)

    @action(detail=True, methods=['get'])
    def stats_users(self, request, pk=None):
        """Не предъявили: без поиска — счётчики (люди/устройства), с поиском — плоский список."""
        from .services import inventory_missing_summary, inventory_missing_items
        department = request.query_params.get('department')
        search = (request.query_params.get('search') or '').strip()
        if search:
            data = inventory_missing_items(
                pk, department=department, search=search,
                page=int(request.query_params.get('page', 1)),
            )
        else:
            data = inventory_missing_summary(pk, department=department)
        if data is None:
            return Response({'error': 'Кампания не найдена'}, status=status.HTTP_404_NOT_FOUND)
        return Response(data)

    @action(detail=True, methods=['get'])
    def stats_export(self, request, pk=None):
        """Excel со всеми разрезами аналитики инвентаризации."""
        from .services import inventory_stats, inventory_missing_items, build_inventory_stats_xlsx
        department = request.query_params.get('department')
        data = inventory_stats(pk, department=department)
        if data is None:
            return Response({'error': 'Кампания не найдена'}, status=status.HTTP_404_NOT_FOUND)
        data['missing_items'] = inventory_missing_items(
            pk, department=department, page_size=None)['results']
        response = HttpResponse(
            build_inventory_stats_xlsx(data),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        response['Content-Disposition'] = f'attachment; filename="inventory_stats_{pk}.xlsx"'
        return response

    @action(detail=True, methods=['get'])
    def reconciliation(self, request, pk=None):
        """Сличительная ведомость по ненайденному оборудованию (недостача + излишки)."""
        campaign = self.get_object()
        if not campaign.reconciliation_file:
            from .services import build_reconciliation
            build_reconciliation(campaign)
        response = HttpResponse(
            campaign.reconciliation_file.read(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        response['Content-Disposition'] = f'attachment; filename="reconciliation_{campaign.id}.xlsx"'
        return response

    @action(detail=True, methods=['get'])
    def export(self, request, pk=None):
        """
        Выгрузка для аудитора: Excel с двумя листами —
        «Сканы» (все смены комиссий кампании) и «Самоинвентаризация»
        (результаты, отправленные в период кампании).
        """
        campaign = self.get_object()
        user = request.user
        if not (user.has_role('ADMIN') or user.has_role('AUDITOR') or user.is_superuser or user.is_staff):
            return Response({'error': 'Выгрузка доступна только аудитору'}, status=status.HTTP_403_FORBIDDEN)

        import io
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill

        wb = Workbook()
        header_font = Font(bold=True, color='FFFFFF')
        header_fill = PatternFill(
            start_color='0033A0', end_color='0033A0', fill_type='solid')

        ws = wb.active
        ws.title = 'Сканы'
        ws.append(['Комиссия', 'Проверяющий', 'Время', 'Серийный номер', 'Инвентарный номер',
                   'Наименование', 'Статус', 'Источник', 'Дубликат', 'Локация'])
        for cell in ws[1]:
            cell.font = header_font
            cell.fill = header_fill
        status_labels = dict(AuditResult.Status.choices)
        source_labels = dict(AuditResult.Source.choices)
        scans = AuditResult.objects.filter(
            shift__commission__campaign=campaign
        ).select_related('shift__commission', 'scanned_by', 'device', 'location').order_by('scanned_at')
        for r in scans:
            ws.append([
                r.shift.commission.name,
                r.scanned_by.get_full_name() if r.scanned_by else '',
                r.scanned_at.strftime('%d.%m.%Y %H:%M'),
                r.serial_number,
                r.inventory_number,
                r.device.name if r.device else (r.declared_name or ''),
                status_labels.get(r.status, r.status),
                source_labels.get(r.scan_source, r.scan_source),
                'Да' if r.is_duplicate else '',
                r.location.full_address if r.location else '',
            ])

        ws2 = wb.create_sheet('Самоинвентаризация')
        ws2.append(['Сотрудник', 'Табельный', 'Серийный номер', 'Инвентарный номер', 'Наименование',
                    'Статус', 'Отправлено', 'Проверил', 'Причина отклонения', 'Фото'])
        for cell in ws2[1]:
            cell.font = header_font
            cell.fill = header_fill
        sa_labels = dict(SelfAuditResult.Status.choices)
        self_audits = SelfAuditResult.objects.filter(
            submitted_at__date__range=(campaign.start_date, campaign.end_date)
        ).select_related('employee', 'device', 'verified_by').prefetch_related('photos')
        for r in self_audits:
            ws2.append([
                r.employee.full_name,
                r.employee.tab_number,
                r.device.serial_number,
                r.device.inventory_number,
                r.device.name,
                sa_labels.get(r.status, r.status),
                r.submitted_at.strftime('%d.%m.%Y %H:%M'),
                r.verified_by.get_full_name() if r.verified_by else '',
                r.rejection_reason or '',
                r.photos.count(),
            ])

        buf = io.BytesIO()
        wb.save(buf)
        response = HttpResponse(
            buf.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        response['Content-Disposition'] = f'attachment; filename="campaign_{campaign.id}_audit.xlsx"'
        return response


class CommissionViewSet(viewsets.ModelViewSet):
    """ViewSet для управления комиссиями"""
    queryset = Commission.objects.select_related('chairman', 'created_by').prefetch_related('members').annotate(
        members_count_ann=Count('members', distinct=True)
    )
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

        created, found = 0, 0
        with transaction.atomic():
            shift = self._get_or_create_shift(commission, request.user)
            for serial, inventory, name, mol, user in rows_data:
                result = create_scan_result(
                    shift, request.user, serial, source,
                    inventory_number=inventory,
                    declared_name=name, declared_mol=mol, declared_user=user,
                )
                created += 1
                if result.device:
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
    queryset = Shift.objects.select_related('commission', 'opened_by').annotate(
        scan_count_ann=Count('audit_results')
    )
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
        chaired = Commission.objects.filter(
            chairman=user).values_list('id', flat=True)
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
        commissions = Commission.objects.filter(
            is_active=True).prefetch_related('members')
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
        header_fill = PatternFill(
            start_color="0033A0", end_color="0033A0", fill_type="solid")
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

        result = create_scan_result(shift, request.user, serial)
        device = result.device
        duplicate = result.duplicate_of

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
        with transaction.atomic():
            for raw in serials:
                serial = str(raw).strip()
                if not serial:
                    continue
                result = create_scan_result(
                    shift, request.user, serial, AuditResult.Source.BULK)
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
        ws["A1"].fill = PatternFill(
            start_color="0033A0", end_color="0033A0", fill_type="solid")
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
        with transaction.atomic():
            for row in ws.iter_rows(min_row=2, max_col=1, values_only=True):
                serial = str(row[0]).strip() if row[0] else ''
                if not serial:
                    skipped += 1
                    continue
                result = create_scan_result(
                    shift, request.user, serial, AuditResult.Source.EXCEL)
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
    queryset = AuditResult.objects.select_related(
        'shift', 'scanned_by', 'device')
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
            chaired = Commission.objects.filter(
                chairman=user).values_list('id', flat=True)
            if chaired:
                qs = qs.filter(
                    models.Q(shift__commission_id__in=chaired) | models.Q(
                        scanned_by=user)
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

        if result.status == AuditResult.Status.DELETED:
            return Response({'error': 'Скан уже удалён'}, status=status.HTTP_400_BAD_REQUEST)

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


def _notify_self_audit(result, verified):
    """
    Отбивка сотруднику на почту: учтено / не учтено.
    Работает, когда подключён почтовый ящик (EMAIL_HOST_USER в env);
    пока ящик не подключён или у сотрудника нет email — тихо пропускаем.
    """
    from django.conf import settings
    email = result.employee.email
    if not email or not getattr(settings, 'EMAIL_HOST_USER', ''):
        return
    from taskapp.tasks import send_email_task
    device = result.device
    if verified:
        subject = '✅ Самоинвентаризация учтена'
        body = (
            f'Здравствуйте, {result.employee.full_name}!\n\n'
            f'Оборудование «{device.name}» (серийный номер {device.serial_number}) '
            f'подтверждено комиссией и учтено.\n\n'
            f'С уважением,\nУПП ДППСИС — система учёта оборудования'
        )
    else:
        subject = '❌ Самоинвентаризация не учтена'
        body = (
            f'Здравствуйте, {result.employee.full_name}!\n\n'
            f'Оборудование «{device.name}» (серийный номер {device.serial_number}) '
            f'не учтено комиссией.\n'
            f'Причина: {result.rejection_reason or "не указана"}.\n'
            f'Вы можете отправить фото заново по вашей ссылке самоинвентаризации.\n\n'
            f'С уважением,\nУПП ДППСИС — система учёта оборудования'
        )
    send_email_task.delay(subject, body, [email])


class SelfAuditResultViewSet(viewsets.ModelViewSet):
    """ViewSet для результатов самоинвентаризации"""
    queryset = SelfAuditResult.objects.select_related(
        'link', 'employee', 'device', 'verified_by').prefetch_related('photos')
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
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                models.Q(device__name__icontains=search)
                | models.Q(device__serial_number__icontains=search)
                | models.Q(device__inventory_number__icontains=search)
                | models.Q(employee__last_name__icontains=search)
                | models.Q(employee__first_name__icontains=search)
                | models.Q(employee__tab_number__icontains=search)
            )
        return qs

    def create(self, request, *args, **kwargs):
        return Response(
            {'error': 'Создание через публичную самоинвентаризацию'},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def update(self, request, *args, **kwargs):
        return Response({'error': 'Изменение только через verify/reject'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def partial_update(self, request, *args, **kwargs):
        return Response({'error': 'Изменение только через verify/reject'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def destroy(self, request, *args, **kwargs):
        return Response({'error': 'Удаление запрещено'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def _can_verify(self, user):
        """Проверять может VERIFIER, AUDITOR, ADMIN"""
        return (
            user.has_role('VERIFIER') or user.has_role(
                'AUDITOR') or user.has_role('ADMIN')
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
        _notify_self_audit(result, verified=True)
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
        result.save(update_fields=[
                    'status', 'verified_at', 'verified_by', 'rejection_reason'])
        _notify_self_audit(result, verified=False)
        return Response({'status': 'rejected'})


class LedgerItemsPagination(PageNumberPagination):
    page_size = 50
    page_size_query_param = 'page_size'
    max_page_size = 200


class AuditLedgerViewSet(viewsets.ModelViewSet):
    """
    Ведомость кампании: загрузка (ADMIN/AUDITOR), фоновый парсинг (Celery),
    сверка со сканами кампании (недостача/излишки/не в базе), пагинация.
    """
    queryset = AuditLedger.objects.select_related('campaign', 'uploaded_by')
    serializer_class = AuditLedgerSerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        if self.action in ('create', 'update', 'partial_update', 'destroy'):
            return [IsAuthenticated(), IsAuditorOrAdmin()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        campaign_id = self.request.query_params.get('campaign')
        if campaign_id:
            qs = qs.filter(campaign_id=campaign_id)
        return qs

    def create(self, request, *args, **kwargs):
        """Загрузка ведомости: файл обязателен, парсинг уходит в Celery."""
        if not request.FILES.get('file'):
            return Response({'error': 'Файл не передан'}, status=status.HTTP_400_BAD_REQUEST)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ledger = serializer.save(uploaded_by=request.user)
        from taskapp.tasks import parse_ledger_task
        parse_ledger_task.delay(ledger.id)
        return Response(self.get_serializer(ledger).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['get'])
    def ledger_template(self, request):
        """Шаблон ведомости: наименование, серийник, инвентарный, МОЛ, пользователь, таб. номер"""
        response = HttpResponse(
            build_ledger_template(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="ledger_template.xlsx"'
        return response

    def _scan_exists(self, ledger):
        """Exists-подзапрос: позиция отсканирована в любой смене кампании."""
        return AuditResult.objects.filter(
            serial_number=models.OuterRef('serial_number'),
            shift__commission__campaign=ledger.campaign,
        ).exclude(status=AuditResult.Status.DELETED)

    @action(detail=True, methods=['get'])
    def summary(self, request, pk=None):
        """Сводка сверки: всего/в базе/отсканировано/недостача/излишки."""
        ledger = self.get_object()
        total = ledger.items.count()
        scanned = ledger.items.filter(
            models.Exists(self._scan_exists(ledger))).count()
        not_in_db = ledger.items.filter(device__isnull=True).count()
        item_exists = AuditLedgerItem.objects.filter(
            ledger=ledger, serial_number=models.OuterRef('serial_number')
        )
        extra = AuditResult.objects.filter(
            shift__commission__campaign=ledger.campaign,
        ).exclude(status=AuditResult.Status.DELETED).exclude(models.Exists(item_exists)).count()
        return Response({
            'status': ledger.status,
            'error': ledger.error,
            'total': total,
            'matched_in_db': ledger.matched_count,
            'not_in_db': not_in_db,
            'scanned': scanned,
            'missing': total - scanned,
            'extra': extra,
        })

    @action(detail=True, methods=['get'])
    def items(self, request, pk=None):
        """Позиции ведомости (пагинация 50/стр) с фильтрами сверки."""
        ledger = self.get_object()
        flt = request.query_params.get('filter', '')
        paginator = LedgerItemsPagination()

        if flt == 'extra':
            # Излишки: сканы кампании, которых нет в ведомости
            item_exists = AuditLedgerItem.objects.filter(
                ledger=ledger, serial_number=models.OuterRef('serial_number')
            )
            qs = AuditResult.objects.filter(
                shift__commission__campaign=ledger.campaign,
            ).exclude(status=AuditResult.Status.DELETED).exclude(
                models.Exists(item_exists)
            ).select_related('device', 'scanned_by').order_by('scanned_at')
            page = paginator.paginate_queryset(qs, request)
            return paginator.get_paginated_response(AuditResultSerializer(page, many=True).data)

        qs = ledger.items.select_related('device', 'employee').annotate(
            scanned=models.Exists(self._scan_exists(ledger))
        )
        if flt == 'missing':
            qs = qs.filter(scanned=False)
        elif flt == 'scanned':
            qs = qs.filter(scanned=True)
        elif flt == 'not_in_db':
            qs = qs.filter(device__isnull=True)
        qs = qs.order_by('id')
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(AuditLedgerItemSerializer(page, many=True).data)
