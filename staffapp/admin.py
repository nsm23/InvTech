"""
Admin interface для staffapp — справочник сотрудников и подразделений.
"""
import logging
from django.contrib import admin
from django.utils.html import format_html
from django.http import HttpResponse
from django.urls import path
from .models import OrganizationUnit, Employee
from .services import create_organization_unit_template, create_employee_template

logger = logging.getLogger("invtech.staffapp")


class EmployeeWithEquipmentFilter(admin.SimpleListFilter):
    """Фильтр: сотрудники с оборудованием"""
    
    title = "оборудование"
    parameter_name = "has_equipment"
    
    def lookups(self, request, model_admin):
        return (
            ("yes", "С оборудованием"),
            ("no", "Без оборудования"),
            ("inactive_with", "⚠️ Неактивные с оборудованием"),
        )
    
    def queryset(self, request, queryset):
        if self.value() == "yes":
            return queryset.with_equipment()
        if self.value() == "no":
            return queryset.without_equipment()
        if self.value() == "inactive_with":
            return queryset.inactive_with_equipment()
        return queryset


@admin.register(OrganizationUnit)
class OrganizationUnitAdmin(admin.ModelAdmin):
    """Админка для подразделений организации"""
    
    list_display = (
        "name",
        "unit_type",
        "code",
        "parent",
        "children_count",
        "employees_count",
    )
    list_filter = ("unit_type", "parent")
    search_fields = ("name", "code")
    readonly_fields = ("get_full_path", "children_count", "employees_count")
    actions = ["download_template"]
    
    fieldsets = (
        (None, {
            "fields": ("name", "unit_type", "code", "parent"),
        }),
        ("Информация", {
            "fields": ("get_full_path", "children_count", "employees_count"),
        }),
    )
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                'download-template/',
                self.admin_site.admin_view(self.download_template_view),
                name='staffapp_organizationunit_download_template',
            ),
        ]
        return custom_urls + urls
    
    def download_template_view(self, request):
        """Скачать шаблон Excel для подразделений"""
        output = create_organization_unit_template()
        response = HttpResponse(
            output.read(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = 'attachment; filename="organization_units_template.xlsx"'
        return response
    
    def download_template(self, request, queryset):
        """Action для скачивания шаблона"""
        return self.download_template_view(request)
    download_template.short_description = "📥 Скачать шаблон Excel"
    
    def get_full_path(self, obj):
        """Полный путь подразделения"""
        return obj.get_full_path()
    get_full_path.short_description = "Полный путь"
    
    def children_count(self, obj):
        """Количество дочерних подразделений"""
        return obj.children.count()
    children_count.short_description = "Дочерних"
    
    def employees_count(self, obj):
        """Количество сотрудников в подразделении"""
        return (
            Employee.objects.filter(management=obj).count()
            + Employee.objects.filter(department=obj).count()
            + Employee.objects.filter(division=obj).count()
        )
    employees_count.short_description = "Сотрудников"


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    """Админка для сотрудников"""
    
    list_display = (
        "tab_number",
        "short_name",
        "position",
        "management",
        "department",
        "division",
        "is_active",
        "has_equipment_display",
        "devices_count",
        "has_user",
    )
    list_filter = (
        "is_active",
        "management",
        "department",
        "division",
        EmployeeWithEquipmentFilter,
    )
    search_fields = (
        "tab_number",
        "last_name",
        "first_name",
        "middle_name",
        "email",
        "position",
    )
    readonly_fields = (
        "full_name",
        "organization_path",
        "devices_count",
        "has_user",
        "photo_preview",
        "created_at",
        "updated_at",
    )
    actions = ["download_template"]
    
    fieldsets = (
        ("Основные данные", {
            "fields": (
                "tab_number",
                "last_name",
                "first_name",
                "middle_name",
                "photo",
                "photo_preview",
            ),
        }),
        ("Организационная структура", {
            "fields": (
                "management",
                "department",
                "division",
                "position",
                "organization_path",
            ),
        }),
        ("Контакты", {
            "fields": ("email", "phone"),
            "classes": ("collapse",),
        }),
        ("Системная информация", {
            "fields": (
                "user",
                "has_user",
                "is_active",
                "devices_count",
                "created_at",
                "updated_at",
            ),
        }),
    )
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                'download-template/',
                self.admin_site.admin_view(self.download_template_view),
                name='staffapp_employee_download_template',
            ),
        ]
        return custom_urls + urls
    
    def download_template_view(self, request):
        """Скачать шаблон Excel для сотрудников"""
        output = create_employee_template()
        response = HttpResponse(
            output.read(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = 'attachment; filename="employees_template.xlsx"'
        return response
    
    def download_template(self, request, queryset):
        """Action для скачивания шаблона"""
        return self.download_template_view(request)
    download_template.short_description = "📥 Скачать шаблон Excel"
    
    def short_name(self, obj):
        """Краткое имя (Фамилия И.О.)"""
        return obj.short_name
    short_name.short_description = "ФИО"
    
    def full_name(self, obj):
        """Полное имя"""
        return obj.full_name
    full_name.short_description = "Полное имя"
    
    def organization_path(self, obj):
        """Путь подразделения"""
        return obj.organization_path
    organization_path.short_description = "Подразделение"

    def has_equipment_display(self, obj):
        """Индикатор наличия оборудования"""
        if obj.has_equipment:
            if not obj.is_active:
                return format_html('<span style="color: #dc3545;">⚠️ Да</span>')
            return format_html('<span style="color: #28a745;">✅ Да</span>')
        return "—"
    has_equipment_display.short_description = "Оборудование"

    def devices_count(self, obj):
        """Количество закреплённого оборудования"""
        count = obj.get_devices_count()
        if count > 0:
            return format_html(
                '<a href="/admin/devices/device/?assigned_to__id__exact={}">{}</a>',
                obj.id,
                count
            )
        return 0
    devices_count.short_description = "Кол-во"
    
    def has_user(self, obj):
        """Есть ли связь с системным пользователем"""
        if obj.user:
            return format_html(
                '<a href="/admin/userapp/user/{}/change/">✅ {}</a>',
                obj.user.id,
                obj.user.username
            )
        return "—"
    has_user.short_description = "Системный пользователь"
    
    def photo_preview(self, obj):
        """Превью фотографии"""
        if obj.photo:
            return format_html(
                '<img src="{}" style="max-width: 200px; max-height: 200px; border-radius: 8px;" />',
                obj.photo.url
            )
        return "Нет фото"
    photo_preview.short_description = "Фото"
