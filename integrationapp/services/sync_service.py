"""
Sync Service — синхронизация данных из внешних источников в наши модели.

Получает данные из SAPService (или другого внешнего сервиса) и создаёт/обновляет
записи в моделях User, Device, Location.
"""
import logging
from django.db import transaction
from django.utils import timezone

logger = logging.getLogger("invtech.integrationapp")


class SyncService:
    """
    Сервис для синхронизации данных из внешних источников.
    
    Usage:
        sap_service = SAPService(api_url="...", api_key="...")
        sync_service = SyncService(sap_service)
        
        result = sync_service.sync_users()
        # result = {"total": 100, "created": 5, "updated": 90, "errors": 5}
    """
    
    def __init__(self, external_service):
        """
        Args:
            external_service: Сервис для получения данных (SAPService или аналог)
        """
        self.external_service = external_service
    
    @transaction.atomic
    def sync_users(self) -> dict:
        """
        Синхронизация пользователей из внешнего источника.
        
        Создаёт новых пользователей или обновляет существующих по табельному номеру.
        
        Returns:
            dict: Результат синхронизации:
                - total: всего обработано
                - created: создано новых
                - updated: обновлено существующих
                - errors: количество ошибок
        """
        from userapp.models import User
        from locationapp.models import Location
        
        logger.info("Начало синхронизации пользователей")
        
        users_data = self.external_service.get_users()
        created = 0
        updated = 0
        errors = 0
        
        for data in users_data:
            try:
                tab_number = data.get("tab_number")
                if not tab_number:
                    logger.warning(f"Пропущена запись без tab_number: {data}")
                    errors += 1
                    continue
                
                # Найти или создать локацию
                location = None
                location_name = data.get("location_name")
                if location_name:
                    location, _ = Location.objects.get_or_create(
                        city=data.get("city", ""),
                        building=data.get("building", ""),
                        defaults={
                            "street": data.get("street", ""),
                            "floor": data.get("floor", ""),
                            "place": data.get("place", ""),
                        }
                    )
                
                # Создать или обновить пользователя
                user, is_new = User.objects.update_or_create(
                    tab_number=tab_number,
                    defaults={
                        "first_name": data.get("first_name", ""),
                        "last_name": data.get("last_name", ""),
                        "email": data.get("email", ""),
                        "department": data.get("department", ""),
                        "position": data.get("position", ""),
                        "role": User.Role.USER,  # По умолчанию — обычный пользователь
                    }
                )
                
                # Добавить локацию если есть
                if location and location not in user.locations.all():
                    user.locations.add(location)
                
                if is_new:
                    created += 1
                    logger.info(f"Создан пользователь: {user.get_full_name()} ({tab_number})")
                else:
                    updated += 1
                    logger.debug(f"Обновлён пользователь: {user.get_full_name()} ({tab_number})")
                    
            except Exception as e:
                errors += 1
                logger.error(f"Ошибка синхронизации пользователя {data.get('tab_number')}: {e}")
        
        result = {
            "total": len(users_data),
            "created": created,
            "updated": updated,
            "errors": errors,
        }
        
        logger.info(f"Синхронизация пользователей завершена: {result}")
        return result
    
    @transaction.atomic
    def sync_devices(self) -> dict:
        """
        Синхронизация оборудования из внешнего источника.
        
        Создаёт новое оборудование или обновляет существующее по серийному номеру.
        
        Returns:
            dict: Результат синхронизации
        """
        from devices.models import Device
        from locationapp.models import Location
        from userapp.models import User
        
        logger.info("Начало синхронизации оборудования")
        
        devices_data = self.external_service.get_devices()
        created = 0
        updated = 0
        errors = 0
        
        for data in devices_data:
            try:
                serial_number = data.get("serial_number")
                if not serial_number:
                    logger.warning(f"Пропущена запись без serial_number: {data}")
                    errors += 1
                    continue
                
                # Найти или создать локацию
                location = None
                if data.get("city") and data.get("building"):
                    location, _ = Location.objects.get_or_create(
                        city=data["city"],
                        building=data["building"],
                        defaults={
                            "street": data.get("street", ""),
                            "floor": data.get("floor", ""),
                            "place": data.get("place", ""),
                        }
                    )
                
                # Найти МОЛ по табельному номеру
                mol = None
                assigned_tab = data.get("assigned_tab_number")
                if assigned_tab:
                    mol = User.objects.filter(tab_number=assigned_tab).first()
                    if not mol:
                        logger.warning(f"МОЛ не найден по табельному номеру: {assigned_tab}")
                
                # Создать или обновить устройство
                device, is_new = Device.objects.update_or_create(
                    serial_number=serial_number,
                    defaults={
                        "inventory_number": data.get("inventory_number", ""),
                        "device_type": data.get("device_type", "OTHER"),
                        "name": data.get("name", ""),
                        "arm": data.get("arm", ""),
                        "mol": mol,
                        "location": location,
                        "status": Device.Status.PVH if is_new else None,  # Новое — на складе
                    }
                )
                
                # Если статус не задан (обновление), оставляем текущий
                if not is_new and device.status is None:
                    device.status = Device.Status.PVH
                    device.save(update_fields=["status"])
                
                if is_new:
                    created += 1
                    logger.info(f"Создано устройство: {device.name} ({serial_number})")
                else:
                    updated += 1
                    logger.debug(f"Обновлено устройство: {device.name} ({serial_number})")
                    
            except Exception as e:
                errors += 1
                logger.error(f"Ошибка синхронизации устройства {data.get('serial_number')}: {e}")
        
        result = {
            "total": len(devices_data),
            "created": created,
            "updated": updated,
            "errors": errors,
        }
        
        logger.info(f"Синхронизация оборудования завершена: {result}")
        return result
    
    @transaction.atomic
    def sync_locations(self) -> dict:
        """
        Синхронизация локаций из внешнего источника.
        
        Создаёт новые локации или обновляет существующие.
        
        Returns:
            dict: Результат синхронизации
        """
        from locationapp.models import Location
        
        logger.info("Начало синхронизации локаций")
        
        locations_data = self.external_service.get_locations()
        created = 0
        updated = 0
        errors = 0
        
        for data in locations_data:
            try:
                city = data.get("city")
                building = data.get("building")
                
                if not city or not building:
                    logger.warning(f"Пропущена запись без city/building: {data}")
                    errors += 1
                    continue
                
                location, is_new = Location.objects.update_or_create(
                    city=city,
                    street=data.get("street", ""),
                    building=building,
                    floor=data.get("floor", ""),
                    place=data.get("place", ""),
                    defaults={}
                )
                
                if is_new:
                    created += 1
                    logger.info(f"Создана локация: {location}")
                else:
                    updated += 1
                    logger.debug(f"Обновлена локация: {location}")
                    
            except Exception as e:
                errors += 1
                logger.error(f"Ошибка синхронизации локации: {e}")
        
        result = {
            "total": len(locations_data),
            "created": created,
            "updated": updated,
            "errors": errors,
        }
        
        logger.info(f"Синхронизация локаций завершена: {result}")
        return result
    
    def sync_all(self) -> dict:
        """
        Синхронизация всех данных (локации → пользователи → оборудование).
        
        Порядок важен:
        1. Локации (создаются первыми, нужны для пользователей и устройств)
        2. Пользователи (создаются вторыми, нужны для устройств как МОЛ)
        3. Оборудование (использует локации и пользователей)
        
        Returns:
            dict: Сводный результат по всем типам
        """
        logger.info("Начало полной синхронизации")
        
        results = {}
        
        # 1. Локации
        try:
            results["locations"] = self.sync_locations()
        except Exception as e:
            logger.error(f"Ошибка синхронизации локаций: {e}")
            results["locations"] = {"error": str(e)}
        
        # 2. Пользователи
        try:
            results["users"] = self.sync_users()
        except Exception as e:
            logger.error(f"Ошибка синхронизации пользователей: {e}")
            results["users"] = {"error": str(e)}
        
        # 3. Оборудование
        try:
            results["devices"] = self.sync_devices()
        except Exception as e:
            logger.error(f"Ошибка синхронизации оборудования: {e}")
            results["devices"] = {"error": str(e)}
        
        logger.info(f"Полная синхронизация завершена: {results}")
        return results
