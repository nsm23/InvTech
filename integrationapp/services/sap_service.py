"""
SAP Service — заглушка для интеграции с SAP или другим внешним сервисом.

Когда появится реальный API (возможно на PHP), нужно будет реализовать
методы с реальными HTTP-запросами.
"""
import logging
from typing import Optional

logger = logging.getLogger("invtech.integrationapp")


class SAPService:
    """
    Сервис для получения данных из SAP.
    
    Сейчас это заглушка с mock-данными.
    Когда появится реальный API — заменить методы на HTTP-запросы.
    """
    
    def __init__(self, api_url: str = "", api_key: str = ""):
        self.api_url = api_url
        self.api_key = api_key
        logger.debug(f"SAPService инициализирован: url={api_url or 'не задан'}")
    
    def get_users(self) -> list[dict]:
        """
        Получить список пользователей из SAP.
        
        Returns:
            list[dict]: Список пользователей с полями:
                - tab_number: табельный номер
                - first_name: имя
                - last_name: фамилия
                - email: email
                - department: департамент
                - position: должность
                - location_name: название локации
        """
        # TODO: Реальный запрос к SAP API
        # Пример:
        # response = requests.get(
        #     f"{self.api_url}/users",
        #     headers={"Authorization": f"Bearer {self.api_key}"}
        # )
        # return response.json()
        
        logger.info("SAPService.get_users() — заглушка, возвращаю mock-данные")
        
        return [
            {
                "tab_number": "00000001",
                "first_name": "Иван",
                "last_name": "Иванов",
                "email": "ivanov@company.ru",
                "department": "IT отдел",
                "position": "Инженер",
                "location_name": "Офис Москва",
            },
            {
                "tab_number": "00000002",
                "first_name": "Петр",
                "last_name": "Петров",
                "email": "petrov@company.ru",
                "department": "Бухгалтерия",
                "position": "Бухгалтер",
                "location_name": "Офис Москва",
            },
            {
                "tab_number": "00000003",
                "first_name": "Сергей",
                "last_name": "Сергеев",
                "email": "sergeev@company.ru",
                "department": "IT отдел",
                "position": "Системный администратор",
                "location_name": "Офис Санкт-Петербург",
            },
        ]
    
    def get_user_by_tab_number(self, tab_number: str) -> Optional[dict]:
        """
        Получить пользователя по табельному номеру.
        
        Args:
            tab_number: Табельный номер
            
        Returns:
            dict | None: Данные пользователя или None
        """
        # TODO: Реальный запрос к SAP API
        users = self.get_users()
        return next((u for u in users if u["tab_number"] == tab_number), None)
    
    def get_devices(self) -> list[dict]:
        """
        Получить список оборудования из SAP.
        
        Returns:
            list[dict]: Список оборудования с полями:
                - inventory_number: инвентарный номер
                - serial_number: серийный номер
                - device_type: тип устройства (SYSTEM, MONITOR, LAPTOP, etc.)
                - name: наименование
                - arm: АРМ (автоматизированное рабочее место)
                - assigned_tab_number: табельный номер МОЛ
                - location_name: название локации
                - city, street, building, floor, place: адрес локации
        """
        # TODO: Реальный запрос к SAP API
        logger.info("SAPService.get_devices() — заглушка, возвращаю mock-данные")
        
        return [
            {
                "inventory_number": "INV-001",
                "serial_number": "SN-12345",
                "device_type": "SYSTEM",
                "name": "Системный блок Dell OptiPlex",
                "arm": "АРМ-001",
                "assigned_tab_number": "00000001",
                "location_name": "Офис Москва",
                "city": "Москва",
                "street": "Ленинский проспект",
                "building": "1",
                "floor": "3",
                "place": "Кабинет 301",
            },
            {
                "inventory_number": "INV-002",
                "serial_number": "SN-12346",
                "device_type": "MONITOR",
                "name": "Монитор Dell 24\"",
                "arm": "АРМ-001",
                "assigned_tab_number": "00000001",
                "location_name": "Офис Москва",
                "city": "Москва",
                "street": "Ленинский проспект",
                "building": "1",
                "floor": "3",
                "place": "Кабинет 301",
            },
            {
                "inventory_number": "INV-003",
                "serial_number": "SN-12347",
                "device_type": "LAPTOP",
                "name": "Ноутбук Lenovo ThinkPad",
                "arm": "",
                "assigned_tab_number": "00000002",
                "location_name": "Офис Москва",
                "city": "Москва",
                "street": "Ленинский проспект",
                "building": "1",
                "floor": "2",
                "place": "Кабинет 205",
            },
        ]
    
    def get_device_by_inventory_number(self, inv_number: str) -> Optional[dict]:
        """
        Получить оборудование по инвентарному номеру.
        
        Args:
            inv_number: Инвентарный номер
            
        Returns:
            dict | None: Данные оборудования или None
        """
        # TODO: Реальный запрос к SAP API
        devices = self.get_devices()
        return next((d for d in devices if d["inventory_number"] == inv_number), None)
    
    def get_locations(self) -> list[dict]:
        """
        Получить список локаций из SAP.
        
        Returns:
            list[dict]: Список локаций с полями:
                - city: город
                - street: улица
                - building: здание
                - floor: этаж
                - place: место
        """
        # TODO: Реальный запрос к SAP API
        logger.info("SAPService.get_locations() — заглушка, возвращаю mock-данные")
        
        return [
            {
                "city": "Москва",
                "street": "Ленинский проспект",
                "building": "1",
                "floor": "2",
                "place": "Кабинет 205",
            },
            {
                "city": "Москва",
                "street": "Ленинский проспект",
                "building": "1",
                "floor": "3",
                "place": "Кабинет 301",
            },
            {
                "city": "Санкт-Петербург",
                "street": "Невский проспект",
                "building": "10",
                "floor": "1",
                "place": "Опенспейс",
            },
        ]
