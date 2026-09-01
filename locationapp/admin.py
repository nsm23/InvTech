from django.contrib import admin
from import_export.admin import ImportExportModelAdmin
from .models import Location

@admin.register(Location)
class LocationAdmin(ImportExportModelAdmin):
    list_display = ('city','street',
                    'building', 'floor',
                    'place')
    search_fields = ('city', 'building',
                     'floor', 'place')
    list_filter = ('city', 'building', 'floor')
    resource_class = None

# Register your models here.
