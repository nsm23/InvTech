"""
Сервисы для работы с Excel — шаблоны и импорт.
"""
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from io import BytesIO


# Стили для шаблонов
HEADER_FONT = Font(name='Arial', size=11, bold=True, color='FFFFFF')
HEADER_FILL = PatternFill(start_color='0033A0',
                          end_color='0033A0', fill_type='solid')
HEADER_ALIGNMENT = Alignment(
    horizontal='center', vertical='center', wrap_text=True)
CELL_FONT = Font(name='Arial', size=10)
CELL_ALIGNMENT = Alignment(vertical='center', wrap_text=True)
THIN_BORDER = Border(
    left=Side(style='thin'),
    right=Side(style='thin'),
    top=Side(style='thin'),
    bottom=Side(style='thin')
)


def apply_header_style(ws, row=1):
    """Применяет стиль к заголовку"""
    for cell in ws[row]:
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = HEADER_ALIGNMENT
        cell.border = THIN_BORDER


def apply_cell_style(ws, start_row=2):
    """Применяет стиль к ячейкам"""
    for row in ws.iter_rows(min_row=start_row):
        for cell in row:
            cell.font = CELL_FONT
            cell.alignment = CELL_ALIGNMENT
            cell.border = THIN_BORDER


def set_column_widths(ws, widths):
    """Устанавливает ширину колонок"""
    for i, width in enumerate(widths, 1):
        ws.column_dimensions[chr(64 + i)].width = width


def create_organization_unit_template():
    """
    Создаёт шаблон Excel для импорта подразделений.

    Колонки:
    - Название
    - Тип (MANAGEMENT, DEPARTMENT, DIVISION)
    - Родитель (название)
    """
    wb = Workbook()
    ws = wb.active
    ws.title = "Подразделения"

    # Заголовок
    headers = ["Название", "Тип", "Родитель (название)"]
    ws.append(headers)

    # Примеры данных
    examples = [
        ["Управление IT", "MANAGEMENT", ""],
        ["Департамент Инфраструктура", "DEPARTMENT", "Управление IT"],
        ["Отдел Сеть и связь", "DIVISION", "Департамент Инфраструктура"],
    ]
    for row in examples:
        ws.append(row)

    # Стили
    apply_header_style(ws)
    apply_cell_style(ws, start_row=2)
    set_column_widths(ws, [35, 20, 35])

    # Сохраняем в BytesIO
    output = BytesIO()
    wb.save(output)
    output.seek(0)

    return output


def create_employee_template():
    """
    Создаёт шаблон Excel для импорта сотрудников.

    Колонки:
    - Табельный номер
    - Фамилия
    - Имя
    - Отчество
    - Управление
    - Департамент
    - Отдел
    - Должность
    - Email
    """
    wb = Workbook()
    ws = wb.active
    ws.title = "Сотрудники"

    # Заголовок
    headers = [
        "Табельный номер",
        "Фамилия",
        "Имя",
        "Отчество",
        "Управление",
        "Департамент",
        "Отдел",
        "Должность",
        "Email"
    ]
    ws.append(headers)

    # Примеры данных
    examples = [
        ["00000123", "Иванов", "Иван", "Иванович", "Управление IT",
            "Департамент Инфраструктура", "Отдел Сеть и связь", "Инженер", "ivanov@company.ru"],
        ["00000124", "Петров", "Петр", "Петрович", "Управление IT",
            "Департамент Разработка", "Отдел Backend", "Разработчик", "petrov@company.ru"],
    ]
    for row in examples:
        ws.append(row)

    # Стили
    apply_header_style(ws)
    apply_cell_style(ws, start_row=2)
    set_column_widths(ws, [18, 15, 15, 15, 25, 25, 25, 20, 25])

    # Сохраняем в BytesIO
    output = BytesIO()
    wb.save(output)
    output.seek(0)

    return output
