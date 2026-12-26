"""
Аналитика: сводные показатели и «умный аналитик».
Инсайты — прозрачные правила по данным базы (без внешних ИИ):
каждое заключение проверяемо, позиции кликабельны на фронте.
"""
from datetime import date, datetime, timedelta

from django.conf import settings
from django.core.cache import cache
from django.db.models import Count
from django.utils import timezone

from devices.models import Device, DeviceStatus, DeviceType
from docapp.models import Document, DocumentStatus
from inventoryapp.models import AuditResult, SelfAuditResult

# Пороги инсайтов — настраиваются в core/settings.py
LIFE_WARNING_DAYS = getattr(settings, 'ANALYTICS_LIFE_WARNING_DAYS', 365)
LONG_REPAIR_DAYS = getattr(settings, 'ANALYTICS_LONG_REPAIR_DAYS', 90)
DOC_OVERDUE_DAYS = getattr(settings, 'ANALYTICS_DOC_OVERDUE_DAYS', 7)
SELF_AUDIT_STALE_DAYS = getattr(settings, 'ANALYTICS_SELF_AUDIT_STALE_DAYS', 3)

STATUS_LABELS = dict(DeviceStatus.choices)
TYPE_LABELS = dict(DeviceType.choices)
DOC_LABELS = dict(DocumentStatus.choices)

SEVERITY_ORDER = {'critical': 0, 'warning': 1, 'info': 2}


def _device_item(d, extra=''):
    return {'id': d.id, 'name': d.name, 'serial_number': d.serial_number, 'extra': extra}


def _insight(code, severity, title, recommendation, items, count=None):
    return {
        'code': code,
        'severity': severity,
        'title': title,
        'recommendation': recommendation,
        'count': count if count is not None else len(items),
        'items': items[:10],
    }


def overview():
    """Сводка для страницы аналитики (кэш 10 минут)."""
    cached = cache.get('analytics_overview')
    if cached:
        return cached

    devices = Device.objects.filter(is_active=True)
    by_status = [
        {'code': r['status'], 'label': STATUS_LABELS.get(
            r['status'], r['status']), 'count': r['count']}
        for r in devices.values('status').annotate(count=Count('id')).order_by('-count')
    ]
    by_type = [
        {'code': r['device_type'], 'label': TYPE_LABELS.get(
            r['device_type'], r['device_type']), 'count': r['count']}
        for r in devices.values('device_type').annotate(count=Count('id')).order_by('-count')
    ]
    by_region = [
        {'label': r['location__region'] or 'Не указан', 'count': r['count']}
        for r in devices.values('location__region').annotate(count=Count('id')).order_by('-count')
    ]
    top_mol = [
        {
            'id': r['mol__id'],
            'full_name': f"{r['mol__last_name']} {r['mol__first_name']}".strip() or r['mol__tab_number'],
            'tab_number': r['mol__tab_number'],
            'count': r['count'],
        }
        for r in devices.filter(mol__isnull=False)
        .values('mol__id', 'mol__first_name', 'mol__last_name', 'mol__tab_number')
        .annotate(count=Count('id')).order_by('-count')[:10]
    ]
    docs = Document.objects.all()
    docs_by_status = [
        {'code': r['status'], 'label': DOC_LABELS.get(
            r['status'], r['status']), 'count': r['count']}
        for r in docs.values('status').annotate(count=Count('id')).order_by('-count')
    ]
    data = {
        'devices_total': devices.count(),
        'by_status': by_status,
        'by_type': by_type,
        'by_region': by_region,
        'top_mol': top_mol,
        'documents_total': docs.count(),
        'docs_by_status': docs_by_status,
    }
    cache.set('analytics_overview', data, 600)
    return data


def insights():
    """«Умный аналитик»: правила-инсайты, отсортированные по важности."""
    today = timezone.now().date()
    now = timezone.now()
    out = []

    active = Device.objects.filter(is_active=True).exclude(
        status=DeviceStatus.WRITTEN_OFF)

    # --- Срок эксплуатации ---
    expired, expiring = [], []
    life_qs = active.exclude(purchase_date=None).only(
        'id', 'name', 'serial_number', 'purchase_date', 'useful_life_years', 'device_type'
    )
    for d in life_qs:
        left = (d.end_of_life - today).days
        if left < 0:
            expired.append(_device_item(d, f'просрочен на {-left} дн.'))
        elif left <= LIFE_WARNING_DAYS:
            expiring.append(_device_item(d, f'осталось {left} дн.'))
    if expired:
        out.append(_insight(
            'LIFE_EXPIRED', 'critical', 'Срок эксплуатации истёк',
            'Планируйте списание или замену оборудования.', expired,
        ))
    if expiring:
        out.append(_insight(
            'LIFE_EXPIRING', 'warning', 'Заканчивается срок эксплуатации (≤ 12 мес.)',
            'Заложите бюджет на замену в ближайшем году.', expiring,
        ))

    # --- Долгие ремонты ---
    repair_qs = active.filter(
        status=DeviceStatus.REPAIR, updated_at__lt=now -
        timedelta(days=LONG_REPAIR_DAYS)
    )
    if repair_qs.exists():
        items = [
            _device_item(d, f'в ремонте {(now - d.updated_at).days} дн.')
            for d in repair_qs.only('id', 'name', 'serial_number', 'updated_at')[:10]
        ]
        out.append(_insight(
            'LONG_REPAIR', 'warning', f'Долгий ремонт (> {LONG_REPAIR_DAYS} дн.)',
            'Уточните статус у сервисной компании или верните оборудование на ПВХ.',
            items, count=repair_qs.count(),
        ))

    # --- Уволенные сотрудники с оборудованием ---
    inactive_qs = active.filter(
        assigned_to__is_active=False).select_related('assigned_to')
    if inactive_qs.exists():
        items = [
            _device_item(d, f'числится за {d.assigned_to.full_name}')
            for d in inactive_qs[:10]
        ]
        out.append(_insight(
            'INACTIVE_HOLDER', 'critical', 'Оборудование за уволенными сотрудниками',
            'Оформите возврат на ПВХ или переназначение.', items, count=inactive_qs.count(),
        ))

    # --- Без МОЛ ---
    no_mol_qs = active.filter(mol__isnull=True, status__in=[
                              DeviceStatus.ASSIGNED, DeviceStatus.PVH])
    if no_mol_qs.exists():
        items = [_device_item(d, STATUS_LABELS.get(d.status, d.status))
                 for d in no_mol_qs.only('id', 'name', 'serial_number', 'status')[:10]]
        out.append(_insight(
            'NO_MOL', 'warning', 'Оборудование без МОЛ',
            'Назначьте материально ответственное лицо.', items, count=no_mol_qs.count(),
        ))

    # --- Без локации ---
    no_loc_qs = active.filter(location__isnull=True)
    if no_loc_qs.exists():
        items = [_device_item(d) for d in no_loc_qs.only(
            'id', 'name', 'serial_number')[:10]]
        out.append(_insight(
            'NO_LOCATION', 'info', 'Оборудование без локации',
            'Укажите местоположение — поможет при инвентаризации.', items, count=no_loc_qs.count(),
        ))

    # --- Просроченные документы на подписании ---
    doc_qs = Document.objects.filter(
        status__in=[DocumentStatus.PENDING_USER, DocumentStatus.PENDING_MOL],
        created_at__lt=now - timedelta(days=DOC_OVERDUE_DAYS),
    ).select_related('device')
    if doc_qs.exists():
        items = [
            {'id': doc.id, 'name': str(doc), 'serial_number': doc.device.serial_number,
             'extra': f'{(now - doc.created_at).days} дн. на подписании'}
            for doc in doc_qs[:10]
        ]
        out.append(_insight(
            'DOC_OVERDUE', 'warning', f'Документы на подписании > {DOC_OVERDUE_DAYS} дн.',
            'Напомните подписантам или подпишите вручную со сканом.', items, count=doc_qs.count(),
        ))

    # --- Зависшие самоинвентаризации ---
    stale_qs = SelfAuditResult.objects.filter(
        status=SelfAuditResult.Status.PENDING,
        submitted_at__lt=now - timedelta(days=SELF_AUDIT_STALE_DAYS),
    ).select_related('device', 'employee')
    if stale_qs.exists():
        items = [
            _device_item(r.device, f'от {r.employee.full_name}')
            for r in stale_qs[:10]
        ]
        out.append(_insight(
            'SELF_AUDIT_STALE', 'warning', 'Самоинвентаризации ждут проверки > 3 дн.',
            'Комиссии стоит проверить фото и подтвердить/отклонить.', items, count=stale_qs.count(),
        ))

    # --- Неопознанные сканы ---
    unv_qs = AuditResult.objects.filter(status=AuditResult.Status.UNVERIFIED)
    if unv_qs.exists():
        items = [
            {'id': r.id, 'name': r.serial_number,
                'serial_number': r.serial_number, 'extra': 'не найдено в базе'}
            for r in unv_qs.only('id', 'serial_number')[:10]
        ]
        out.append(_insight(
            'UNVERIFIED_SCANS', 'info', 'Неопознанные сканы инвентаризации',
            'Проверьте серийники: возможно, оборудование не заведено в базу.', items, count=unv_qs.count(),
        ))

    out.sort(key=lambda i: SEVERITY_ORDER[i['severity']])
    return out


# ============================ ЗАГРУЗКА ИСТОРИИ ============================

HISTORY_HEADERS = [
    "Серийный номер", "Инвентарный номер", "Наименование", "Тип",
    "Дата ввода в эксплуатацию", "Дата списания", "Ремонт с", "Ремонт по",
]


def build_history_template():
    """Шаблон исторических данных для аналитики и будущего обучения."""
    import io
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "История"
    ws.append(HISTORY_HEADERS)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="0033A0",
                                end_color="0033A0", fill_type="solid")
    for col, width in zip('ABCDEFGH', [22, 22, 35, 18, 26, 16, 16, 16]):
        ws.column_dimensions[col].width = width
    ws.append(["SN-12345", "INV-001", "Ноутбук Lenovo ThinkPad",
              "Ноутбук", "15.03.2019", "", "10.01.2023", "25.01.2023"])
    ws.append(["SN-67890", "", "Монитор Dell 24", "Монитор",
              "01.09.2016", "20.05.2024", "", ""])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _norm(text):
    return "".join(str(text).lower().replace("ё", "е").split())


def _parse_date(value):
    if not value:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.strptime(str(value).strip(), "%d.%m.%Y").date()


def _as_dt(d):
    """Дата → aware-datetime в текущей TZ (чтобы день не съезжал при хранении в UTC)."""
    if not d:
        return None
    return datetime.combine(d, datetime.min.time(), tzinfo=timezone.get_current_timezone())


def import_history(file_obj, user):
    """
    Загрузка исторических данных: устройства (ввод в эксплуатацию, списание)
    + ремонты. Аналитик сразу учитывает их в рисках; позже на этих же
    данных обучается ML-модель.
    """
    from openpyxl import load_workbook
    from logisticsapp.models import RepairShipment, RepairShipmentStatus

    report = {'devices_created': 0, 'devices_updated': 0,
              'repairs_created': 0, 'skipped': 0, 'errors': []}
    wb = load_workbook(file_obj, data_only=True)
    ws = wb.active
    rows = ws.iter_rows()
    header = next(rows, None)
    if header is None:
        report['errors'].append('Файл пуст')
        return report

    cols = {}
    for idx, cell in enumerate(header):
        h = _norm(cell.value)
        if h in ('серийныйномер', 'серийный'):
            cols['serial'] = idx
        elif h in ('инвентарныйномер', 'инвентарный'):
            cols['inventory'] = idx
        elif h in ('наименование', 'название'):
            cols['name'] = idx
        elif h == 'тип':
            cols['type'] = idx
        elif h.startswith('датаввода'):
            cols['purchase'] = idx
        elif h.startswith('датасписан'):
            cols['writeoff'] = idx
        elif h.startswith('ремонтс'):
            cols['repair_from'] = idx
        elif h.startswith('ремонтпо'):
            cols['repair_to'] = idx
    if 'serial' not in cols:
        report['errors'].append('Не найдена колонка «Серийный номер»')
        return report

    def val(row, key):
        i = cols.get(key)
        return row[i].value if i is not None and i < len(row) else None

    type_labels = {_norm(label): code for code, label in DeviceType.choices}

    for row_idx, row in enumerate(rows, start=2):
        serial = str(val(row, 'serial') or '').strip()
        if not serial:
            report['skipped'] += 1
            continue
        try:
            purchase = _parse_date(val(row, 'purchase'))
            writeoff = _parse_date(val(row, 'writeoff'))
            repair_from = _parse_date(val(row, 'repair_from'))
            repair_to = _parse_date(val(row, 'repair_to'))
        except ValueError:
            report['errors'].append(
                f'Строка {row_idx}: не разобрана дата (формат ДД.ММ.ГГГГ)')
            continue

        device = Device.objects.filter(serial_number__iexact=serial).first()
        created = device is None
        if created:
            device = Device(
                serial_number=serial,
                name=str(val(row, 'name') or '').strip() or 'Без наименования',
                device_type=DeviceType.OTHER,
                created_by=user,
            )
        inv = str(val(row, 'inventory') or '').strip()
        if inv:
            device.inventory_number = inv
        name = str(val(row, 'name') or '').strip()
        if name:
            device.name = name
        t = type_labels.get(_norm(val(row, 'type')))
        if t:
            device.device_type = t
        if purchase:
            device.purchase_date = purchase
        if writeoff:
            device.status = DeviceStatus.WRITTEN_OFF
            device.is_active = False
        try:
            device.save()
        except Exception as exc:  # noqa: BLE001 — дубли инвентарных и пр.
            report['errors'].append(f'Строка {row_idx} ({serial}): {exc}')
            continue
        report['devices_created' if created else 'devices_updated'] += 1

        if repair_from:
            shipment = RepairShipment.objects.create(
                sent_by=user,
                repair_company='История (загрузка данных)',
                status=RepairShipmentStatus.RETURNED if repair_to else RepairShipmentStatus.IN_REPAIR,
                notes='Исторические данные для аналитики',
            )
            shipment.devices.add(device)
            # sent_at — auto_now_add, историческую дату проставляем update'ом
            RepairShipment.objects.filter(pk=shipment.pk).update(
                sent_at=_as_dt(repair_from), returned_at=_as_dt(repair_to),
            )
            report['repairs_created'] += 1

    return report
