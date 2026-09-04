from import_export import resources, fields
from import_export.widgets import ForeignKeyWidget, ManyToManyWidget
from .models import Device, DeviceType, DeviceStatus
from userapp.models import User
from locationapp.models import Location


class DeviceResource(resources.ModelResource):
    """Ресурс для импорта/экспорта устройств"""
    inventory_number = fields.Field(
        attribute='inventory_number',
        column_name='inventory_number',
        default=None
    )
    serial_number = fields.Field(
        attribute='serial_number',
        column_name='serial_number',
        default=None
    )
    device_type = fields.Field(
        attribute='device_type',
        column_name='device_type',
        widget=ForeignKeyWidget(Device, 'device_type')
    )
    status = fields.Field(
        attribute='status',
        column_name='status',
        default=DeviceStatus.NEW
    )
    name = fields.Field(
        attribute='name',
        column_name='name'
    )
    arm = fields.Field(
        attribute='arm',
        column_name='arm',
        default=''
    )
    specifications = fields.Field(
        attribute='specifications',
        column_name='specifications',
        default={}
    )
    mol = fields.Field(
        attribute='mol',
        column_name='mol',
        widget=ForeignKeyWidget(User, 'username'),
        default=None
    )
    assigned_to = fields.Field(
        attribute='assigned_to',
        column_name='assigned_to',
        widget=ForeignKeyWidget(User, 'username'),
        default=None
    )
    location = fields.Field(
        attribute='location',
        column_name='location',
        widget=ForeignKeyWidget(Location, 'city'),
        default=None
    )
    notes = fields.Field(
        attribute='notes',
        column_name='notes',
        default=''
    )
    is_active = fields.Field(
        attribute='is_active',
        column_name='is_active',
        default=True
    )
    created_by = fields.Field(
        attribute='created_by',
        column_name='created_by',
        widget=ForeignKeyWidget(User, 'username'),
        default=None
    )

    class Meta:
        model = Device
        fields = (
            'inventory_number',
            'serial_number',
            'device_type',
            'status',
            'name',
            'arm',
            'specifications',
            'mol',
            'assigned_to',
            'location',
            'notes',
            'is_active',
            'created_by',
        )
        import_id_fields = ('serial_number',)
        skip_unchanged = True
        report_skipped = True

    def before_import_row(self, row, **kwargs):
        """Обработка перед импортом строки"""
        # Если статус передан — использовать его, иначе оставить NEW
        if not row.get('status'):
            row['status'] = DeviceStatus.NEW

        # Приведение device_type к верхнему регистру если он в списке
        if row.get('device_type'):
            device_type_upper = row['device_type'].upper()
            if device_type_upper in dict(DeviceType.choices):
                row['device_type'] = device_type_upper

        # Приведение статуса к верхнему регистру
        if row.get('status'):
            status_upper = row['status'].upper()
            if status_upper in dict(DeviceStatus.choices):
                row['status'] = status_upper

        # Если mol указан как табельный номер — найти по tab_number
        if row.get('mol') and isinstance(row['mol'], str) and row['mol'].isdigit():
            try:
                user = User.objects.get(tab_number=row['mol'])
                row['mol'] = user.username
            except User.DoesNotExist:
                pass

        # Если assigned_to указан как табельный номер
        if row.get('assigned_to') and isinstance(row['assigned_to'], str) and row['assigned_to'].isdigit():
            try:
                user = User.objects.get(tab_number=row['assigned_to'])
                row['assigned_to'] = user.username
            except User.DoesNotExist:
                pass

        # Если location указан как строка "city,building,floor,place"
        if row.get('location') and isinstance(row['location'], str):
            parts = row['location'].split(',')
            if len(parts) >= 3:
                try:
                    location = Location.objects.get(
                        city=parts[0].strip(),
                        building=parts[1].strip(),
                        floor=parts[2].strip(),
                        place=parts[3].strip() if len(parts) > 3 else ''
                    )
                    row['location'] = str(location)
                except Location.DoesNotExist:
                    pass

    def before_save_instance(self, instance, using_transactions, dry_run):
        """Обработка перед сохранением экземпляра"""
        # Если нет created_by и импорт выполняется админом
        if not instance.created_by and hasattr(self, 'request_user'):
            instance.created_by = self.request_user

        # Установка значений по умолчанию
        if not instance.inventory_number:
            instance.inventory_number = None
        if not instance.arm:
            instance.arm = ''
        if not instance.notes:
            instance.notes = ''
        if not instance.specifications:
            instance.specifications = {}

    def import_resource(self, *args, **kwargs):
        """Переопределяем для передачи пользователя"""
        request = kwargs.get('request', None)
        if request and hasattr(request, 'user'):
            self.request_user = request.user
        return super().import_resource(*args, **kwargs)