"""Ядро логики инвентаризации: скан, результаты, экспорт, импорт из Excel."""
import io

from django.db.models import Subquery, Q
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
    scanned = InventoryItem.objects.filter(session=session).values("serial_number")
    return (
        Device.objects.filter(is_active=True)
        .exclude(serial_number__in=Subquery(scanned))
        .select_related("mol", "location")
    )


def session_stats(session):
    """Счётчики панелей: зелёные / жёлтые / красные."""
    green = InventoryItem.objects.filter(session=session, found_in_db=True).count()
    yellow = InventoryItem.objects.filter(session=session, found_in_db=False).count()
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
        cell.fill = PatternFill("solid", start_color="D9E1F2", end_color="D9E1F2")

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


def import_devices_from_excel(uploaded_stream):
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
        vals = {f: row[i].value if i < len(row) else None for i, f in column_map.items()}
        serial = normalize_serial(vals.get("serial_number"))
        if not serial:
            report["skipped"] += 1
            continue

        device = Device.objects.filter(serial_number=serial).first()

        data = {"serial_number": serial}
        if vals.get("inventory_number"):
            data["inventory_number"] = str(vals["inventory_number"]).strip() or None
        if vals.get("name"):
            data["name"] = str(vals["name"]).strip()
        if vals.get("arm"):
            data["arm"] = str(vals["arm"]).strip()
        if vals.get("notes"):
            data["notes"] = str(vals["notes"]).strip()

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
        device = Device.objects.filter(inventory_number__iexact=inventory_number).first()
    key_serial = serial or (device.serial_number if device else inventory_number)

    duplicate = AuditResult.objects.filter(
        shift__commission=shift.commission,
        serial_number__iexact=key_serial,
    ).exclude(status=AuditResult.Status.DELETED).order_by('scanned_at').first()

    return AuditResult.objects.create(
        shift=shift,
        scanned_by=user,
        serial_number=key_serial,
        inventory_number=inventory_number or (device.inventory_number if device else ''),
        device=device,
        location=shift.location,
        status=AuditResult.Status.VERIFIED if device else AuditResult.Status.UNVERIFIED,
        is_duplicate=duplicate is not None,
        duplicate_of=(duplicate.duplicate_of or duplicate) if duplicate else None,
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
        cell.fill = PatternFill(start_color="0033A0", end_color="0033A0", fill_type="solid")
    for col, width in zip('ABCDEF', [35, 25, 25, 30, 30, 12]):
        ws.column_dimensions[col].width = width
    ws.append(["Ноутбук Lenovo ThinkPad", "SN-12345", "INV-001", "Иванов И.И.", "Петров П.П.", "00000123"])
    ws.append(["Монитор Dell 24", "SN-67890", "", "Иванов И.И.", "", ""])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def parse_ledger_file(ledger):
    """
    Парсит Excel ведомости (6 колонок) в AuditLedgerItem.
    Связывает позиции с Device (серийник/инвентарный) и Employee (табельный).
    Возвращает отчёт: {items, matched, not_matched}.
    """
    from staffapp.models import Employee
    from .models import AuditLedgerItem

    wb = load_workbook(ledger.file, data_only=True)
    ws = wb.active
    created, matched = 0, 0
    for row in ws.iter_rows(min_row=2, max_col=6, values_only=True):
        vals = [str(v).strip() if v is not None else '' for v in row]
        vals += [''] * (6 - len(vals))
        name, serial, inventory, mol, employee_name, tab = vals[:6]
        if not serial and not inventory and not name:
            continue

        device = None
        if serial:
            device = Device.objects.filter(serial_number__iexact=serial).first()
        if not device and inventory:
            device = Device.objects.filter(inventory_number__iexact=inventory).first()
        employee = Employee.objects.filter(tab_number=tab).first() if tab else None

        AuditLedgerItem.objects.create(
            ledger=ledger,
            device_name=name,
            serial_number=serial,
            inventory_number=inventory,
            mol_name=mol,
            employee_name=employee_name,
            employee_tab=tab,
            device=device,
            employee=employee,
        )
        created += 1
        if device:
            matched += 1
    return {'items': created, 'matched': matched, 'not_matched': created - matched}