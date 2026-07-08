from django.contrib import admin
from import_export.admin import ImportExportModelAdmin
from .models import Location

@admin.register(Location)
class LocationAdmin(ImportExportModelAdmin):
    list_display = ('building', 'floor', 'place')
    search_fields = ('building', 'floor', 'place')
    list_filter = ('building', 'floor')
    resource_class = None

# Register your models here.
