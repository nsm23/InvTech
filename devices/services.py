"""Единый шаблон и импорт устройств из Excel (devices + inventoryapp)."""
import io
from datetime import date, datetime

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill

from userapp.models import User
from staffapp.models import Employee
from locationapp.models import Location
from .models import Device, DeviceType, DeviceStatus

TEMPLATE_HEADERS = [
    'Инвентарный номер', 'Серийный номер', 'Тип', 'Статус', 'Наименование',
    'АРМ', 'МОЛ (табельный)', 'Закреплён за (табельный)',
    'Город', 'Здание', 'Этаж', 'Место', 'Примечания',
    'Дата покупки', 'Срок службы',
]


def build_device_template():
    wb = Workbook()
    ws = wb.active
    ws.title = 'Устройства'
    ws.append(TEMPLATE_HEADERS)
    for cell in ws[1]:
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = PatternFill(start_color='0033A0', end_color='0033A0', fill_type='solid')
    for col, width in zip('ABCDEFGHIJKLMNO',
                          [18, 20, 18, 16, 35, 14, 16, 20, 14, 14, 8, 14, 30, 14, 12]):
        ws.column_dimensions[col].width = width
    ws.append(['INV-001', 'SN-12345', 'Системный блок', 'НОВЫЙ', 'HP ProDesk 400',
               'MSK-115499', '00000001', '', 'Москва', 'К1', '3', '305', '', '15.03.2024', '5'])
    ws.append(['', 'SN-MON-1', 'Монитор', 'НОВЫЙ', 'Dell 24', 'MSK-115499', '00000001', '',
               'Москва', 'К1', '3', '305', '', '', '7'])
    ws.append(['', 'SN-RAM-1', 'ОЗУ', 'НОВЫЙ', 'Kingston 8GB DDR4', 'MSK-115499', '', '',
               '', '', '', '', 'не в учёте SAP', '', ''])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _norm(text):
    return ''.join(str(text).lower().replace('ё', 'е').split())


def _match_choice(text, choices):
    needle = _norm(text)
    if not needle:
        return None
    for value, label in choices:
        if needle == _norm(label):
            return value
    return None


def _parse_date(value):
    if not value:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.strptime(str(value).strip(), '%d.%m.%Y').date()


def import_devices(file_obj, user):
    """
    Импорт устройств по единому шаблону. МОЛ/закреплённый — по табельному,
    локация создаётся при отсутствии. Отчёт: created/updated/skipped/errors.
    """
    report = {'created': 0, 'updated': 0, 'skipped': 0, 'errors': []}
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
        if h in ('инвентарныйномер', 'инвентарный'):
            cols['inventory'] = idx
        elif h in ('серийныйномер', 'серийный'):
            cols['serial'] = idx
        elif h == 'тип':
            cols['type'] = idx
        elif h == 'статус':
            cols['status'] = idx
        elif h in ('наименование', 'название'):
            cols['name'] = idx
        elif h == 'арм':
            cols['arm'] = idx
        elif h.startswith('мол'):
            cols['mol'] = idx
        elif h.startswith('закреплен'):
            cols['assigned'] = idx
        elif h == 'город':
            cols['city'] = idx
        elif h == 'здание':
            cols['building'] = idx
        elif h == 'этаж':
            cols['floor'] = idx
        elif h == 'место':
            cols['place'] = idx
        elif h in ('примечания', 'примечание'):
            cols['notes'] = idx
        elif h.startswith('датапокупки'):
            cols['purchase'] = idx
        elif h.startswith('срокслужбы'):
            cols['life'] = idx
    if 'serial' not in cols:
        report['errors'].append('Не найдена колонка «Серийный номер»')
        return report

    def val(row, key):
        i = cols.get(key)
        return row[i].value if i is not None and i < len(row) else None

    def s(v):
        return str(v).strip() if v is not None else ''

    for row_idx, row in enumerate(rows, start=2):
        serial = s(val(row, 'serial'))
        if not serial:
            report['skipped'] += 1
            continue
        try:
            device = Device.objects.filter(serial_number__iexact=serial).first()
            created = device is None
            if created:
                device = Device(serial_number=serial, created_by=user)

            inv = s(val(row, 'inventory'))
            if inv:
                device.inventory_number = inv
            name = s(val(row, 'name'))
            if name:
                device.name = name
            elif created:
                device.name = 'Без наименования'
            t = _match_choice(val(row, 'type'), DeviceType.choices)
            if t:
                device.device_type = t
            elif created:
                device.device_type = DeviceType.OTHER
            st = _match_choice(val(row, 'status'), DeviceStatus.choices)
            if st:
                device.status = st
            arm = s(val(row, 'arm'))
            if arm and device.device_type in (
                DeviceType.SYSTEM, DeviceType.MONITOR, DeviceType.RAM,
                DeviceType.SSD, DeviceType.OTHER,
            ):
                device.arm = arm
            notes = s(val(row, 'notes'))
            if notes:
                device.notes = notes

            mol_tab = s(val(row, 'mol'))
            if mol_tab:
                mol = User.objects.filter(tab_number=mol_tab).first()
                if not mol:
                    report['errors'].append(f'Строка {row_idx}: МОЛ с табельным {mol_tab} не найден')
                    continue
                device.mol = mol
            assigned_tab = s(val(row, 'assigned'))
            if assigned_tab:
                emp = Employee.objects.filter(tab_number=assigned_tab).first()
                if not emp:
                    report['errors'].append(f'Строка {row_idx}: сотрудник {assigned_tab} не найден')
                    continue
                device.assigned_to = emp
                device.status = DeviceStatus.ASSIGNED

            city, building = s(val(row, 'city')), s(val(row, 'building'))
            floor, place = s(val(row, 'floor')), s(val(row, 'place'))
            if city or building or place:
                location, _ = Location.objects.get_or_create(
                    city=city, building=building, floor=floor, place=place,
                )
                device.location = location

            purchase = _parse_date(val(row, 'purchase'))
            if purchase:
                device.purchase_date = purchase
            life = s(val(row, 'life'))
            if life:
                device.useful_life_years = int(life)

            device.save()
            report['created' if created else 'updated'] += 1
        except Exception as exc:  # noqa: BLE001 — ошибка строки не валит весь импорт
            report['errors'].append(f'Строка {row_idx} ({serial}): {exc}')
    return report
