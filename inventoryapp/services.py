"""Ядро логики инвентаризации: скан, результаты, экспорт, импорт из Excel."""
import io
from datetime import date, datetime

from django.db.models import Subquery, Q, Exists, OuterRef, Count
from django.utils import timezone
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill

from devices.models import Device, DeviceType, DeviceStatus
from userapp.models import User
from locationapp.models import Location
from .models import InventoryItem


def normalize_serial(raw):
    """Нормализация серийного номера из сканера/Excel."""
    if raw is None:
        return ""
    return str(raw).strip().upper()


def scan_session(session, raw_serial):
    """
    Обрабатывает скан серийного номера в рамках сессии.
    Возвращает: {id, serial, status: "green"|"yellow", device: {...}|None}
    """
    serial = normalize_serial(raw_serial)
    if not serial:
        raise ValueError("Пустой серийный номер")

    device = (
        Device.objects.filter(serial_number=serial)
        .select_related("mol", "location")
        .first()
    )

    item, created = InventoryItem.objects.get_or_create(
        session=session,
        serial_number=serial,
        defaults={"device": device, "found_in_db": device is not None},
    )
    if not created:
        # Повторный скан — уточняем привязку к оборудованию.
        if device and not item.device:
            item.device = device
            item.found_in_db = True
            item.save(update_fields=["device", "found_in_db"])

    if device:
        return {
            "id": item.id,
            "serial": item.serial_number,
            "status": InventoryItem.GREEN,
            "device": {
                "inventory_number": device.inventory_number,
                "serial_number": device.serial_number,
                "name": device.name,
                "device_type": device.get_device_type_display(),
                "status": device.get_status_display(),
                "mol": device.mol.get_full_name() if device.mol else None,
                "location": str(device.location) if device.location else None,
            },
        }
    return {
        "id": item.id,
        "serial": item.serial_number,
        "status": InventoryItem.YELLOW,
        "device": None,
    }


def unscanned_devices(session):
    """Активные устройства из базы, не отсканированные в этой сессии (красные)."""
    scanned = InventoryItem.objects.filter(
        session=session).values("serial_number")
    return (
        Device.objects.filter(is_active=True)
        .exclude(serial_number__in=Subquery(scanned))
        .select_related("mol", "location")
    )


def session_stats(session):
    """Счётчики панелей: зелёные / жёлтые / красные."""
    green = InventoryItem.objects.filter(
        session=session, found_in_db=True).count()
    yellow = InventoryItem.objects.filter(
        session=session, found_in_db=False).count()
    red = unscanned_devices(session).count()
    return {"green": green, "yellow": yellow, "red": red}


# ============================ ЭКСПОРТ ============================

EXPORT_HEADERS = [
    "№",
    "Результат",
    "Серийный номер",
    "Инвентарный номер",
    "Наименование",
    "Тип устройства",
    "Статус",
    "МОЛ",
    "Локация",
    "Время скана",
]

RESULT_LABELS = {
    InventoryItem.GREEN: "В базе, отсканирован",
    InventoryItem.YELLOW: "Не числится в базе",
    "red": "Не обнаружен при инвентаризации",
}

RESULT_FILLS = {
    InventoryItem.GREEN: "C6EFCE",
    InventoryItem.YELLOW: "FFEB9C",
    "red": "FFC7CE",
}


def build_export_rows(session):
    """Строки отчёта: зелёные -> жёлтые -> красные. Возвращает (rows, counts)."""
    rows = []
    n = 0
    counts = {"green": 0, "yellow": 0, "red": 0}

    green = InventoryItem.objects.filter(
        session=session, found_in_db=True
    ).select_related("device__mol", "device__location")

    for item in green:
        n += 1
        d = item.device
        rows.append([
            n,
            RESULT_LABELS[InventoryItem.GREEN],
            d.serial_number,
            d.inventory_number,
            d.name,
            d.get_device_type_display(),
            d.get_status_display(),
            d.mol.get_full_name() if d.mol else None,
            str(d.location) if d.location else None,
            item.scanned_at,
        ])
        counts["green"] += 1

    yellow = InventoryItem.objects.filter(session=session, found_in_db=False)
    for item in yellow:
        n += 1
        rows.append([
            n,
            RESULT_LABELS[InventoryItem.YELLOW],
            item.serial_number,
            None, None, None, None, None, None,
            item.scanned_at,
        ])
        counts["yellow"] += 1

    for d in unscanned_devices(session):
        n += 1
        rows.append([
            n,
            RESULT_LABELS["red"],
            d.serial_number,
            d.inventory_number,
            d.name,
            d.get_device_type_display(),
            d.get_status_display(),
            d.mol.get_full_name() if d.mol else None,
            str(d.location) if d.location else None,
            None,
        ])
        counts["red"] += 1

    return rows, counts


def export_session_xlsx(session):
    """Отчёт по сессии в виде .xlsx (bytes)."""
    rows, counts = build_export_rows(session)

    wb = Workbook()
    ws = wb.active
    ws.title = "Результат"
    ws.append(EXPORT_HEADERS)

    for row in rows:
        ws.append(row)

    ws.append([])
    ws.append(["ИТОГО", ""])
    ws.append(["В базе, отсканирован", counts["green"]])
    ws.append(["Не числится в базе", counts["yellow"]])
    ws.append(["Не обнаружен при инвентаризации", counts["red"]])
    ws.append(["Всего строк", len(rows)])

    # Шапка жирная
    for col in range(1, len(EXPORT_HEADERS) + 1):
        cell = ws.cell(row=1, column=col)
        cell.font = Font(bold=True)
        cell.fill = PatternFill(
            "solid", start_color="D9E1F2", end_color="D9E1F2")

    # Подсветка строк по результату
    for row in ws.iter_rows(min_row=2, min_col=2, max_col=2):
        cell = row[0]
        color = RESULT_FILLS.get(
            {v: k for k, v in RESULT_LABELS.items()}.get(cell.value)
        )
        if color:
            fill = PatternFill("solid", start_color=color, end_color=color)
            for c in ws[cell.row]:
                c.fill = fill

    for col, width in {"C": 22, "D": 18, "E": 32, "H": 30, "I": 30}.items():
        ws.column_dimensions[col].width = width

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue()


# ============================ ИМПОРТ ============================


def _norm_header(text):
    """Нормализация заголовка колонки Excel для сопоставления с полями."""
    return "".join(str(text).lower().replace("ё", "е").split())


HEADER_TO_FIELD = {
    "инвентарныйномер": "inventory_number",
    "инвентарный": "inventory_number",
    "инв.номер": "inventory_number",
    "инвентарный№": "inventory_number",
    "серийныйномер": "serial_number",
    "серийный": "serial_number",
    "серийный№": "serial_number",
    "типустройства": "device_type",
    "тип": "device_type",
    "статус": "status",
    "наименование": "name",
    "наименованиеоборудования": "name",
    "название": "name",
    "арм": "arm",
    "апм": "arm",
    "примечания": "notes",
    "примечание": "notes",
    "мол": "mol",
    "материальноответственноелицо": "mol",
    "фио": "mol",
    "локация": "location",
    "местонахождение": "location",
    "датапокупки": "purchase_date",
    "датаввода": "purchase_date",
    "датавводавэксплуатацию": "purchase_date",
    "срокслужбы": "useful_life_years",
    "срокслужбылет": "useful_life_years",
}


def _match_choice(text, choices):
    """Сопоставляет русское отображаемое значение с кодом choice (без учёта регистра)."""
    needle = "".join(str(text).lower().replace("ё", "е").split())
    if not needle:
        return None
    for value, label in choices:
        if needle == "".join(str(label).lower().replace("ё", "е").split()):
            return value
    return None


def _find_mol(name):
    """Ищет пользователя по ФИО (фамилия + имя, без отчества)."""
    words = str(name).split()
    if not words:
        return None
    q = Q(last_name__iexact=words[0])
    if len(words) > 1:
        q &= Q(first_name__iexact=words[1])
    return User.objects.filter(q).first()


def _find_location(value):
    if not value:
        return None
    return Location.objects.filter(building__iexact=str(value).strip()).first()


def import_devices_from_excel(uploaded_stream, user=None):
    """
    Импорт устройств из Excel по полям Device (маппинг по шапке).
    Возвращает отчёт: {created, updated, skipped, errors: [str]}.
    Строки с пустым серийником пропускаются; МОЛ ищется по ФИО.
    """
    report = {"created": 0, "updated": 0, "skipped": 0, "errors": []}

    wb = load_workbook(uploaded_stream, data_only=True)
    ws = wb.active

    rows_iter = ws.iter_rows()
    header = next(rows_iter, None)
    if header is None:
        report["errors"].append("Файл пуст: нет строк")
        return report

    column_map = {}
    for idx, cell in enumerate(header):
        field = HEADER_TO_FIELD.get(_norm_header(cell.value))
        if field:
            column_map[idx] = field

    if "serial_number" not in column_map.values():
        report["errors"].append(
            "Не найдена колонка «Серийный номер». Проверьте шапку файла."
        )
        return report

    for row_idx, row in enumerate(rows_iter, start=2):
        vals = {f: row[i].value if i < len(
            row) else None for i, f in column_map.items()}
        serial = normalize_serial(vals.get("serial_number"))
        if not serial:
            report["skipped"] += 1
            continue

        device = Device.objects.filter(serial_number=serial).first()

        data = {"serial_number": serial}
        if vals.get("inventory_number"):
            data["inventory_number"] = str(
                vals["inventory_number"]).strip() or None
        if vals.get("name"):
            data["name"] = str(vals["name"]).strip()
        if vals.get("arm"):
            data["arm"] = str(vals["arm"]).strip()
        if vals.get("notes"):
            data["notes"] = str(vals["notes"]).strip()

        pd = vals.get("purchase_date")
        if pd:
            if isinstance(pd, datetime):
                data["purchase_date"] = pd.date()
            elif isinstance(pd, date):
                data["purchase_date"] = pd
            else:
                try:
                    data["purchase_date"] = datetime.strptime(
                        str(pd).strip(), "%d.%m.%Y").date()
                except ValueError:
                    report["errors"].append(
                        f"Строка {row_idx}: не разобрана дата покупки «{pd}»")
                    continue
        if vals.get("useful_life_years"):
            try:
                data["useful_life_years"] = int(
                    str(vals["useful_life_years"]).strip())
            except (TypeError, ValueError):
                report["errors"].append(
                    f"Строка {row_idx}: не разобран срок службы «{vals['useful_life_years']}»")
                continue

        dtype = _match_choice(vals.get("device_type"), DeviceType.choices)
        if dtype:
            data["device_type"] = dtype

        st = _match_choice(vals.get("status"), DeviceStatus.choices)
        if st:
            data["status"] = st

        mol = _find_mol(vals.get("mol"))
        if vals.get("mol") and not mol:
            report["errors"].append(
                f'Строка {row_idx}: МОЛ «{vals["mol"]}» не найден, позиция {serial}'
            )
            continue
        if mol:
            data["mol"] = mol

        location = _find_location(vals.get("location"))
        if location:
            data["location"] = location

        try:
            if device:
                for key, value in data.items():
                    setattr(device, key, value)
                device.save()
                report["updated"] += 1
            else:
                data.setdefault("name", "Без наименования")
                data.setdefault("device_type", DeviceType.OTHER)
                if user:
                    data.setdefault("created_by", user)
                Device.objects.create(**data)
                report["created"] += 1
        except Exception as exc:  # noqa: BLE001 — ошибка валидации строки
            report["errors"].append(f"Строка {row_idx} ({serial}): {exc}")

    return report


# ============================ СКАН (единая точка) ============================


def create_scan_result(shift, user, serial, source=None,
                       inventory_number='', declared_name='', declared_mol='', declared_user=''):
    """
    Единая точка создания результата скана (сканер / массив / Excel).
    Дубликат ищется в рамках комиссии; duplicate_of указывает на оригинал.
    """
    from .models import AuditResult
    if source is None:
        source = AuditResult.Source.SCANNER
    serial = (serial or '').strip()
    inventory_number = (inventory_number or '').strip()

    device = None
    if serial:
        device = Device.objects.filter(serial_number__iexact=serial).first()
    if not device and inventory_number:
        device = Device.objects.filter(
            inventory_number__iexact=inventory_number).first()
    key_serial = serial or (
        device.serial_number if device else inventory_number)

    duplicate = AuditResult.objects.filter(
        shift__commission=shift.commission,
        serial_number__iexact=key_serial,
    ).exclude(status=AuditResult.Status.DELETED).order_by('scanned_at').first()

    return AuditResult.objects.create(
        shift=shift,
        scanned_by=user,
        serial_number=key_serial,
        inventory_number=inventory_number or (
            device.inventory_number if device else ''),
        device=device,
        location=shift.location,
        status=AuditResult.Status.VERIFIED if device else AuditResult.Status.UNVERIFIED,
        is_duplicate=duplicate is not None,
        duplicate_of=(
            duplicate.duplicate_of or duplicate) if duplicate else None,
        scan_source=source,
        declared_name=declared_name,
        declared_mol=declared_mol,
        declared_user=declared_user,
    )


# ============================ ВЕДОМОСТЬ ============================

LEDGER_HEADERS = [
    "Наименование", "Серийный номер", "Инвентарный номер",
    "МОЛ", "Пользователь", "Таб. номер",
]


def build_ledger_template():
    """Шаблон ведомости: 6 колонок + примеры."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Ведомость"
    ws.append(LEDGER_HEADERS)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="0033A0",
                                end_color="0033A0", fill_type="solid")
    for col, width in zip('ABCDEF', [35, 25, 25, 30, 30, 12]):
        ws.column_dimensions[col].width = width
    ws.append(["Ноутбук Lenovo ThinkPad", "SN-12345", "INV-001",
              "Иванов И.И.", "Петров П.П.", "00000123"])
    ws.append(["Монитор Dell 24", "SN-67890", "", "Иванов И.И.", "", ""])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def parse_ledger(ledger_id):
    """
    Фоновый парсинг ведомости (Celery): потоковое чтение Excel,
    bulk-вставка пачками по 5000, сверка с базой через словари (2 запроса, не 150к).
    """
    from staffapp.models import Employee
    from .models import AuditLedger, AuditLedgerItem

    ledger = AuditLedger.objects.filter(pk=ledger_id).first()
    if not ledger:
        return 'ledger not found'
    ledger.status = AuditLedger.Status.PARSING
    ledger.error = ''
    ledger.save(update_fields=['status', 'error'])

    try:
        wb = load_workbook(ledger.file, read_only=True, data_only=True)
        ws = wb.active
        rows = ws.iter_rows(values_only=True)
        header = next(rows, None)
        if header is None:
            raise ValueError('Файл пуст')

        cols = {}
        for idx, cell in enumerate(header):
            h = _norm_header(cell)
            if h in ('серийныйномер', 'серийный'):
                cols['serial'] = idx
            elif h in ('инвентарныйномер', 'инвентарный'):
                cols['inventory'] = idx
            elif h in ('наименование', 'название'):
                cols['name'] = idx
            elif h == 'мол':
                cols['mol'] = idx
            elif h == 'пользователь':
                cols['user'] = idx
            elif h in ('табномер', 'табельныйномер', 'табельный'):
                cols['tab'] = idx
        if 'serial' not in cols and 'inventory' not in cols:
            raise ValueError(
                'Не найдены колонки «Серийный номер» / «Инвентарный номер»')

        def val(row, key):
            i = cols.get(key)
            return row[i] if i is not None and i < len(row) else None

        def s(v):
            return str(v).strip() if v is not None else ''

        dev_by_serial = {}
        dev_by_inv = {}
        for pk, serial, inv in Device.objects.values_list('id', 'serial_number', 'inventory_number'):
            if serial:
                dev_by_serial[serial.lower()] = pk
            if inv:
                dev_by_inv[inv.lower()] = pk
        emp_by_tab = {t: pk for t, pk in Employee.objects.values_list(
            'tab_number', 'id') if t}

        batch = []
        created = matched = 0
        for row in rows:
            serial = s(val(row, 'serial'))
            inventory = s(val(row, 'inventory'))
            name = s(val(row, 'name'))
            if not serial and not inventory and not name:
                continue
            device_id = dev_by_serial.get(
                serial.lower()) or dev_by_inv.get(inventory.lower())
            tab = s(val(row, 'tab'))
            batch.append(AuditLedgerItem(
                ledger=ledger,
                device_name=name,
                serial_number=serial,
                inventory_number=inventory,
                mol_name=s(val(row, 'mol')),
                employee_name=s(val(row, 'user')),
                employee_tab=tab,
                device_id=device_id,
                employee_id=emp_by_tab.get(tab),
            ))
            created += 1
            if device_id:
                matched += 1
            if len(batch) >= 5000:
                AuditLedgerItem.objects.bulk_create(batch, batch_size=5000)
                batch = []
        if batch:
            AuditLedgerItem.objects.bulk_create(batch, batch_size=5000)
        wb.close()

        ledger.status = AuditLedger.Status.READY
        ledger.items_count = created
        ledger.matched_count = matched
        ledger.save(update_fields=['status', 'items_count', 'matched_count'])
        return f'parsed {created} items, matched {matched}'
    except Exception as exc:  # noqa: BLE001 — статус ERROR увидит пользователь в UI
        ledger.status = AuditLedger.Status.ERROR
        ledger.error = str(exc)[:500]
        ledger.save(update_fields=['status', 'error'])
        return f'error: {exc}'


def build_reconciliation(campaign):
    """
    Сличительная ведомость по итогам кампании:
    недостача (есть в ведомости, но не отсканировано) + излишки (сканы вне ведомости).
    """
    import io
    from openpyxl import Workbook
    from django.core.files.base import ContentFile
    from .models import AuditLedger, AuditLedgerItem, AuditResult

    ledger = campaign.ledgers.filter(
        status=AuditLedger.Status.READY).order_by('-uploaded_at').first()
    wb = Workbook(write_only=True)
    ws = wb.create_sheet('Сличительная ведомость')
    ws.append(['№', 'Тип', 'Наименование', 'Серийный номер', 'Инвентарный номер',
               'МОЛ', 'Пользователь', 'Табельный', 'Локация', 'Кто сканировал', 'Время скана'])
    n = 0
    if ledger:
        scan_exists = AuditResult.objects.filter(
            serial_number=OuterRef('serial_number'),
            shift__commission__campaign=campaign,
        ).exclude(status=AuditResult.Status.DELETED)
        missing = ledger.items.filter(
            ~Exists(scan_exists)).select_related('device', 'employee')
        for item in missing:
            n += 1
            ws.append([
                n, 'Недостача', item.device_name, item.serial_number, item.inventory_number,
                item.mol_name, item.employee_name, item.employee_tab,
                item.device.location.full_address if item.device and item.device.location else '',
                '', '',
            ])
        item_exists = AuditLedgerItem.objects.filter(
            ledger=ledger, serial_number=OuterRef('serial_number')
        )
        extra = AuditResult.objects.filter(
            shift__commission__campaign=campaign,
        ).exclude(status=AuditResult.Status.DELETED).exclude(
            Exists(item_exists)
        ).select_related('device', 'scanned_by')
        for r in extra:
            n += 1
            ws.append([
                n, 'Излишек', r.device.name if r.device else (
                    r.declared_name or ''),
                r.serial_number, r.inventory_number, '',
                r.scanned_by.get_full_name() if r.scanned_by else '', '',
                r.device.location.full_address if r.device and r.device.location else '',
                r.scanned_by.get_full_name() if r.scanned_by else '',
                r.scanned_at.strftime('%d.%m.%Y %H:%M'),
            ])
    buf = io.BytesIO()
    wb.save(buf)
    campaign.reconciliation_file.save(
        f'reconciliation_{campaign.id}.xlsx', ContentFile(buf.getvalue()), save=True,
    )
    return n


# ============================ АНАЛИТИКА ИНВЕНТАРИЗАЦИИ ============================

def inventory_stats(campaign_id, department=None):
    """
    Сводная аналитика кампании: общая, по дням/локациям/комиссиям/МОЛ/типам,
    по управлениям/департаментам/отделам/пользователям (не предъявлено).
    Агрегаты на стороне БД, кэш 10 минут.
    """
    from django.core.cache import cache
    from .models import InventoryCampaign, AuditLedger, AuditLedgerItem, AuditResult

    cache_key = f'inventory_stats_{campaign_id}_{department or ""}'
    cached = cache.get(cache_key)
    if cached:
        return cached

    campaign = InventoryCampaign.objects.filter(pk=campaign_id).first()
    if not campaign:
        return None
    ledger = campaign.ledgers.filter(
        status=AuditLedger.Status.READY).order_by('-uploaded_at').first()

    scan_qs = AuditResult.objects.filter(
        shift__commission__campaign=campaign
    ).exclude(status=AuditResult.Status.DELETED)
    in_ledger = Exists(AuditLedgerItem.objects.filter(
        ledger=ledger, serial_number=OuterRef('serial_number')
    )) if ledger else None
    presented = Exists(AuditResult.objects.filter(
        serial_number=OuterRef('serial_number'),
        shift__commission__campaign=campaign,
    ).exclude(status=AuditResult.Status.DELETED))
    items = AuditLedgerItem.objects.filter(ledger=ledger).annotate(
        presented=presented) if ledger else AuditLedgerItem.objects.none()
    if department:
        items = items.filter(device__assigned_to__department__name=department)

    today = timezone.now().date()
    overall = {
        'ledger_total': ledger.items_count if ledger else 0,
        'ledger_matched': ledger.matched_count if ledger else 0,
        'scanned_total': scan_qs.count(),
        'scanned_today': scan_qs.filter(scanned_at__date=today).count(),
        'found_db': scan_qs.filter(device__isnull=False).count(),
        'in_ledger': scan_qs.filter(in_ledger).count() if ledger else 0,
        'missing': items.filter(presented=False).count(),
        'extra': scan_qs.exclude(in_ledger).count() if ledger else scan_qs.count(),
    }

    by_day = [
        {'date': r['scanned_at__date'].isoformat(
        ), 'scanned': r['scanned'], 'found': r['found']}
        for r in scan_qs.values('scanned_at__date').annotate(
            scanned=Count('id'), found=Count('id', filter=Q(device__isnull=False))
        ).order_by('scanned_at__date')
    ]

    loc_rows = list(scan_qs.values('location__id').annotate(
        scanned=Count('id'), found=Count('id', filter=Q(device__isnull=False))
    ).order_by('-scanned'))
    loc_names = {loc.id: loc.full_address for loc in Location.objects.filter(
        id__in=[r['location__id'] for r in loc_rows if r['location__id']]
    )}
    by_location = [
        {'location': loc_names.get(
            r['location__id'], 'Не указана'), 'scanned': r['scanned'], 'found': r['found']}
        for r in loc_rows
    ]

    comm_agg = {'scanned': Count('id'), 'found': Count(
        'id', filter=Q(device__isnull=False))}
    if ledger:
        comm_agg['in_ledger'] = Count('id', filter=Q(in_ledger))
    by_commission = [
        {'commission': r['shift__commission__name'], 'scanned': r['scanned'],
         'found': r['found'], 'in_ledger': r.get('in_ledger', 0)}
        for r in scan_qs.values('shift__commission__name').annotate(**comm_agg).order_by('-scanned')
    ]

    def ledger_breakup(qs, group_fields, name_fn):
        rows = qs.values(*group_fields).annotate(
            total=Count('id'), presented=Count('id', filter=Q(presented=True))
        ).order_by('-total')
        return [name_fn(r) for r in rows]

    def with_missing(r, name):
        return {'name': name, 'total': r['total'], 'presented': r['presented'],
                'missing': r['total'] - r['presented']}

    by_mol = ledger_breakup(
        items,
        ('device__mol__last_name', 'device__mol__first_name', 'device__mol__tab_number'),
        lambda r: with_missing(r, f"{r['device__mol__last_name'] or ''} {r['device__mol__first_name'] or ''}".strip()
                               or 'Не указан') | {'tab': r['device__mol__tab_number'] or ''},
    )
    type_labels = {code: str(label) for code, label in DeviceType.choices}
    by_type = ledger_breakup(
        items, ('device__device_type',),
        lambda r: with_missing(r, type_labels.get(
            r['device__device_type'], 'Не в базе')),
    )
    by_management = ledger_breakup(
        items, ('device__assigned_to__management__name',),
        lambda r: with_missing(
            r, r['device__assigned_to__management__name'] or 'Не указано'),
    )
    by_department = ledger_breakup(
        items, ('device__assigned_to__department__name',
                'device__assigned_to__management__name'),
        lambda r: with_missing(
            r, r['device__assigned_to__department__name'] or 'Не указано')
        | {'management': r['device__assigned_to__management__name'] or ''},
    )
    by_division = ledger_breakup(
        items, ('device__assigned_to__division__name',
                'device__assigned_to__department__name'),
        lambda r: with_missing(
            r, r['device__assigned_to__division__name'] or 'Не указано')
        | {'department': r['device__assigned_to__department__name'] or ''},
    )
    data = {
        'campaign': campaign.name,
        'overall': overall,
        'by_day': by_day,
        'by_location': by_location,
        'by_commission': by_commission,
        'by_mol': by_mol,
        'by_type': by_type,
        'by_management': by_management,
        'by_department': by_department,
        'by_division': by_division,
    }
    cache.set(cache_key, data, 600)
    return data


def _missing_qs(campaign_id, department=None):
    """Позиции ведомости, не предъявленные к инвентаризации (не отсканированы)."""
    from .models import InventoryCampaign, AuditLedger, AuditLedgerItem, AuditResult

    campaign = InventoryCampaign.objects.filter(pk=campaign_id).first()
    if not campaign:
        return None
    ledger = campaign.ledgers.filter(
        status=AuditLedger.Status.READY).order_by('-uploaded_at').first()
    if not ledger:
        return AuditLedgerItem.objects.none()
    scan_exists = Exists(AuditResult.objects.filter(
        serial_number=OuterRef('serial_number'),
        shift__commission__campaign=campaign,
    ).exclude(status=AuditResult.Status.DELETED))
    qs = AuditLedgerItem.objects.filter(ledger=ledger).exclude(scan_exists)
    if department:
        qs = qs.filter(device__assigned_to__department__name=department)
    return qs


def inventory_missing_summary(campaign_id, department=None):
    """Сколько человек и устройств не предъявили."""
    qs = _missing_qs(campaign_id, department)
    if qs is None:
        return None
    return {
        'users': qs.values('device__assigned_to').distinct().count(),
        'devices': qs.count(),
    }


def inventory_missing_items(campaign_id, department=None, search='', page=1, page_size=50):
    """
    Плоский список непредъявленного оборудования (для поиска и Excel-сводной):
    серийник, инвентарный, наименование, пользователь, табельный, МОЛ,
    управление, департамент, отдел. page_size=None — всё (Excel).
    """
    from django.core.paginator import Paginator

    qs = _missing_qs(campaign_id, department)
    if qs is None:
        return None
    if search:
        qs = qs.filter(
            Q(employee_name__icontains=search)
            | Q(employee_tab__icontains=search)
            | Q(device__assigned_to__last_name__icontains=search)
            | Q(device__assigned_to__first_name__icontains=search)
            | Q(device__assigned_to__tab_number__icontains=search)
        )
    qs = qs.select_related(
        'device__mol', 'device__assigned_to__management',
        'device__assigned_to__department', 'device__assigned_to__division',
    ).order_by('id')

    def row(i):
        emp = i.device.assigned_to if i.device else None
        mol = i.device.mol if i.device else None
        return {
            'serial': i.serial_number,
            'inventory': i.inventory_number,
            'name': i.device_name or (i.device.name if i.device else ''),
            'user': i.employee_name or (emp.full_name if emp else ''),
            'tab': i.employee_tab or (emp.tab_number if emp else ''),
            'mol': i.mol_name or (mol.get_full_name() if mol else ''),
            'management': emp.management.name if emp and emp.management else '',
            'department': emp.department.name if emp and emp.department else '',
            'division': emp.division.name if emp and emp.division else '',
        }

    if page_size is None:
        return {'count': qs.count(), 'results': [row(i) for i in qs]}
    paginator = Paginator(qs, page_size)
    p = paginator.get_page(page)
    return {'count': paginator.count, 'page': p.number, 'pages': paginator.num_pages,
            'results': [row(i) for i in p.object_list]}


def build_inventory_stats_xlsx(stats):
    """Excel со всеми разрезами аналитики инвентаризации (лист на разрез)."""
    import io
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Font, PatternFill

    wb = Workbook(write_only=True)
    header_font = Font(bold=True, color='FFFFFF')
    header_fill = PatternFill(start_color='0033A0',
                              end_color='0033A0', fill_type='solid')

    def sheet(title, headers, rows):
        ws = wb.create_sheet(title)
        styled = []
        for h in headers:
            cell = WriteOnlyCell(ws, value=h)
            cell.font = header_font
            cell.fill = header_fill
            styled.append(cell)
        ws.append(styled)
        for row in rows:
            ws.append(row)
        return ws

    o = stats['overall']
    sheet('Общая', ['Показатель', 'Значение'], [
        ['Кампания', stats['campaign']],
        ['Всего в ведомости', o['ledger_total']],
        ['Найдено в базе (ведомость)', o['ledger_matched']],
        ['Отсканировано всего', o['scanned_total']],
        ['Отсканировано за сегодня', o['scanned_today']],
        ['Найдено в базе (сканы)', o['found_db']],
        ['Сканы, совпавшие с ведомостью', o['in_ledger']],
        ['Не предъявлено (недостача)', o['missing']],
        ['Излишки (сканы вне ведомости)', o['extra']],
    ])
    sheet('По дням', ['Дата', 'Отсканировано', 'Найдено в базе'],
          [[r['date'], r['scanned'], r['found']] for r in stats['by_day']])
    sheet('По локациям', ['Локация', 'Отсканировано', 'Найдено'],
          [[r['location'], r['scanned'], r['found']] for r in stats['by_location']])
    sheet('По комиссиям', ['Комиссия', 'Отсканировано', 'Найдено', 'В ведомости'],
          [[r['commission'], r['scanned'], r['found'], r['in_ledger']] for r in stats['by_commission']])
    sheet('По МОЛ', ['МОЛ', 'Табельный', 'Числится', 'Предъявлено', 'Не предъявлено'],
          [[r['name'], r['tab'], r['total'], r['presented'], r['missing']] for r in stats['by_mol']])
    sheet('По типам', ['Тип', 'Числится', 'Предъявлено', 'Не предъявлено'],
          [[r['name'], r['total'], r['presented'], r['missing']] for r in stats['by_type']])
    sheet('По управлениям', ['Управление', 'Числится', 'Предъявлено', 'Не предъявлено'],
          [[r['name'], r['total'], r['presented'], r['missing']] for r in stats['by_management']])
    sheet('По департаментам', ['Департамент', 'Управление', 'Числится', 'Предъявлено', 'Не предъявлено'],
          [[r['name'], r['management'], r['total'], r['presented'], r['missing']] for r in stats['by_department']])
    sheet('По отделам', ['Отдел', 'Департамент', 'Числится', 'Предъявлено', 'Не предъявлено'],
          [[r['name'], r['department'], r['total'], r['presented'], r['missing']] for r in stats['by_division']])
    sheet('Не предъявлено (оборудование)',
          ['Серийный номер', 'Инвентарный номер', 'Наименование', 'Пользователь', 'Табельный',
           'МОЛ', 'Управление', 'Департамент', 'Отдел'],
          [[r['serial'], r['inventory'], r['name'], r['user'], r['tab'],
            r['mol'], r['management'], r['department'], r['division']] for r in stats.get('missing_items', [])])

    # стилизация шапок (write_only: проходим по готовым листам нельзя — стили задаём при append)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
