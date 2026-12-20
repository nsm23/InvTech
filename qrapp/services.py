"""
Сервисы для qrapp — генерация QR-кодов и CSV для наклеек.
"""
import csv
import io
import logging
from typing import List

logger = logging.getLogger("invtech.qrapp")


def generate_labels_csv(devices) -> str:
    """
    Генерирует CSV файл для печати наклеек на Brother P900W.
    
    Формат этикетки 30×36 мм:
    - Серийный номер (текстом)
    - QR-код серийного номера
    - Инвентарный номер (текстом)
    - QR-код инвентарного номера
    
    Args:
        devices: QuerySet или список устройств (Device)
    
    Returns:
        CSV строка для скачивания
    """
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Заголовки (для Brother P-touch Editor)
    writer.writerow([
        'SerialNumber',
        'QR_Serial',
        'InventoryNumber',
        'QR_Inventory'
    ])
    
    # Данные
    for device in devices:
        serial = device.serial_number or ''
        inventory = device.inventory_number or ''
        
        writer.writerow([
            serial,
            serial,  # QR содержит тот же текст
            inventory,
            inventory  # QR содержит тот же текст
        ])
    
    logger.info(f"Сгенерирован CSV для {devices.count() if hasattr(devices, 'count') else len(devices)} наклеек")
    
    return output.getvalue()


def generate_labels_csv_response(devices, filename="labels.csv"):
    """
    Создаёт HttpResponse с CSV файлом для скачивания.
    
    Args:
        devices: QuerySet устройств
        filename: Имя файла
    
    Returns:
        HttpResponse с CSV
    """
    from django.http import HttpResponse
    
    csv_content = generate_labels_csv(devices)
    
    response = HttpResponse(csv_content, content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    
    return response
