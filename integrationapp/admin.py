"""
Admin interface для интеграции с внешними системами.

Включает:
- Настройки интеграции (IntegrationSettings)
- Логи синхронизации (SyncLog)
- Dashboard с кнопками запуска синхронизации
"""
import logging
from django.contrib import admin
from django.urls import path
from django.shortcuts import render, redirect
from django.contrib import messages
from django.utils import timezone
from django.http import HttpResponseRedirect
from django.urls import reverse

from .models import IntegrationSettings, SyncLog
from .services.sap_service import SAPService
from .services.sync_service import SyncService

logger = logging.getLogger("invtech.integrationapp")


@admin.register(IntegrationSettings)
class IntegrationSettingsAdmin(admin.ModelAdmin):
    """Админка для настроек интеграции"""
    
    fieldsets = (
        ("SAP интеграция", {
            "fields": ("sap_enabled", "sap_api_url", "sap_api_key", "sap_last_sync_at"),
            "description": "Настройки подключения к SAP или другому внешнему сервису",
        }),
        ("Общие настройки", {
            "fields": ("status", "auto_sync_enabled"),
        }),
    )
    readonly_fields = ("sap_last_sync_at", "created_at", "updated_at")
    
    def has_delete_permission(self, request, obj=None):
        """Запретить удаление настроек"""
        return False


@admin.register(SyncLog)
class SyncLogAdmin(admin.ModelAdmin):
    """Админка для логов синхронизации + dashboard"""
    
    list_display = (
        "sync_type",
        "status",
        "started_at",
        "finished_at",
        "duration_display",
        "total_count",
        "created_count",
        "updated_count",
        "error_count",
    )
    list_filter = ("sync_type", "status", "started_at")
    search_fields = ("error_message",)
    readonly_fields = (
        "sync_type",
        "started_at",
        "finished_at",
        "status",
        "total_count",
        "created_count",
        "updated_count",
        "error_count",
        "error_message",
    )
    date_hierarchy = "started_at"
    ordering = ("-started_at",)
    
    def duration_display(self, obj):
        """Отображение длительности синхронизации"""
        if obj.duration_seconds is not None:
            return f"{obj.duration_seconds:.1f}s"
        return "—"
    duration_display.short_description = "Длительность"
    
    def has_add_permission(self, request):
        """Запретить ручное создание логов"""
        return False
    
    def has_change_permission(self, request, obj=None):
        """Запретить редактирование логов"""
        return False
    
    def get_urls(self):
        """Добавляем кастомные URL для dashboard"""
        urls = [
            path(
                "sync-dashboard/",
                self.admin_site.admin_view(self.sync_dashboard),
                name="integration_sync_dashboard",
            ),
            path(
                "sync-users/",
                self.admin_site.admin_view(self.sync_users),
                name="integration_sync_users",
            ),
            path(
                "sync-devices/",
                self.admin_site.admin_view(self.sync_devices),
                name="integration_sync_devices",
            ),
            path(
                "sync-locations/",
                self.admin_site.admin_view(self.sync_locations),
                name="integration_sync_locations",
            ),
            path(
                "sync-all/",
                self.admin_site.admin_view(self.sync_all),
                name="integration_sync_all",
            ),
        ]
        return urls + super().get_urls()
    
    def sync_dashboard(self, request):
        """Страница dashboard синхронизации"""
        # Получить последние логи
        recent_logs = SyncLog.objects.order_by("-started_at")[:20]
        
        # Получить настройки
        try:
            settings = IntegrationSettings.get_settings()
        except Exception:
            settings = None
        
        context = {
            "title": "Синхронизация с внешней системой",
            "recent_logs": recent_logs,
            "settings": settings,
            "opts": self.model._meta,  # Для breadcrumbs
        }
        return render(request, "admin/integrationapp/sync_dashboard.html", context)
    
    def _run_sync(self, request, sync_type: str, sync_func, log_type: str) -> HttpResponseRedirect:
        """
        Общий метод для запуска синхронизации.
        
        Args:
            request: HTTP request
            sync_type: Тип синхронизации (для сообщений)
            sync_func: Функция синхронизации
            log_type: Тип для SyncLog
        """
        started_at = timezone.now()
        
        try:
            # Получить настройки
            settings = IntegrationSettings.get_settings()
            
            # Проверить что интеграция включена
            if settings.status != IntegrationSettings.Status.ENABLED:
                messages.warning(request, "Интеграция отключена. Включите её в настройках.")
                return HttpResponseRedirect(reverse("admin:integration_sync_dashboard"))
            
            # Создать сервис с настройками
            service = SAPService(
                api_url=settings.sap_api_url,
                api_key=settings.sap_api_key,
            )
            sync_service = SyncService(service)
            
            # Запустить синхронизацию
            result = sync_func(sync_service)
            
            # Создать лог
            SyncLog.objects.create(
                sync_type=log_type,
                started_at=started_at,
                finished_at=timezone.now(),
                status=SyncLog.Status.SUCCESS if result.get("errors", 0) == 0 else SyncLog.Status.PARTIAL,
                total_count=result.get("total", 0),
                created_count=result.get("created", 0),
                updated_count=result.get("updated", 0),
                error_count=result.get("errors", 0),
            )
            
            # Обновить last_sync_at в настройках
            if log_type == SyncLog.SyncType.USERS:
                settings.sap_last_sync_at = timezone.now()
                settings.save(update_fields=["sap_last_sync_at"])
            
            # Сообщение пользователю
            msg = f"Синхронизация завершена: всего {result.get('total', 0)}, создано {result.get('created', 0)}, обновлено {result.get('updated', 0)}"
            if result.get("errors", 0) > 0:
                msg += f", ошибок {result.get('errors', 0)}"
                messages.warning(request, msg)
            else:
                messages.success(request, msg)
            
        except Exception as e:
            logger.error(f"Ошибка синхронизации {sync_type}: {e}")
            
            # Создать лог с ошибкой
            SyncLog.objects.create(
                sync_type=log_type,
                started_at=started_at,
                finished_at=timezone.now(),
                status=SyncLog.Status.FAILED,
                error_message=str(e),
            )
            
            messages.error(request, f"Ошибка синхронизации: {e}")
        
        return HttpResponseRedirect(reverse("admin:integration_sync_dashboard"))
    
    def sync_users(self, request):
        """Синхронизация пользователей"""
        return self._run_sync(
            request,
            "пользователей",
            lambda service: service.sync_users(),
            SyncLog.SyncType.USERS,
        )
    
    def sync_devices(self, request):
        """Синхронизация оборудования"""
        return self._run_sync(
            request,
            "оборудования",
            lambda service: service.sync_devices(),
            SyncLog.SyncType.DEVICES,
        )
    
    def sync_locations(self, request):
        """Синхронизация локаций"""
        return self._run_sync(
            request,
            "локаций",
            lambda service: service.sync_locations(),
            SyncLog.SyncType.LOCATIONS,
        )
    
    def sync_all(self, request):
        """Синхронизация всего"""
        started_at = timezone.now()
        
        try:
            settings = IntegrationSettings.get_settings()
            
            if settings.status != IntegrationSettings.Status.ENABLED:
                messages.warning(request, "Интеграция отключена. Включите её в настройках.")
                return HttpResponseRedirect(reverse("admin:integration_sync_dashboard"))
            
            service = SAPService(
                api_url=settings.sap_api_url,
                api_key=settings.sap_api_key,
            )
            sync_service = SyncService(service)
            
            # Запустить полную синхронизацию
            results = sync_service.sync_all()
            
            # Подсчитать итоги
            total = sum(r.get("total", 0) for r in results.values() if isinstance(r, dict))
            created = sum(r.get("created", 0) for r in results.values() if isinstance(r, dict))
            updated = sum(r.get("updated", 0) for r in results.values() if isinstance(r, dict))
            errors = sum(r.get("errors", 0) for r in results.values() if isinstance(r, dict))
            
            # Создать лог
            SyncLog.objects.create(
                sync_type=SyncLog.SyncType.ALL,
                started_at=started_at,
                finished_at=timezone.now(),
                status=SyncLog.Status.SUCCESS if errors == 0 else SyncLog.Status.PARTIAL,
                total_count=total,
                created_count=created,
                updated_count=updated,
                error_count=errors,
            )
            
            # Обновить last_sync_at
            settings.sap_last_sync_at = timezone.now()
            settings.save(update_fields=["sap_last_sync_at"])
            
            msg = f"Полная синхронизация завершена: всего {total}, создано {created}, обновлено {updated}"
            if errors > 0:
                msg += f", ошибок {errors}"
                messages.warning(request, msg)
            else:
                messages.success(request, msg)
            
        except Exception as e:
            logger.error(f"Ошибка полной синхронизации: {e}")
            
            SyncLog.objects.create(
                sync_type=SyncLog.SyncType.ALL,
                started_at=started_at,
                finished_at=timezone.now(),
                status=SyncLog.Status.FAILED,
                error_message=str(e),
            )
            
            messages.error(request, f"Ошибка синхронизации: {e}")
        
        return HttpResponseRedirect(reverse("admin:integration_sync_dashboard"))
