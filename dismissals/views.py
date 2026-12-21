"""
API endpoints для приложения увольнений.
"""
import logging
from django.utils import timezone
from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from django.shortcuts import get_object_or_404

from staffapp.models import Employee
from .models import Dismissal, DismissalStatus
from .serializers import (
    DismissalListSerializer,
    DismissalDetailSerializer,
    DismissalCreateSerializer,
    DismissalFromEmailSerializer,
)

logger = logging.getLogger("invtech.dismissals")


class DismissalViewSet(viewsets.ModelViewSet):
    """
    ViewSet для управления увольнениями.
    
    list: Список увольнений (с фильтрами)
    create: Создать увольнение
    retrieve: Детали увольнения
    update: Обновить увольнение
    destroy: Удалить увольнение
    """
    queryset = Dismissal.objects.select_related('employee', 'mol', 'created_by', 'updated_by')
    permission_classes = [permissions.IsAuthenticated]
    
    def get_serializer_class(self):
        if self.action == 'list':
            return DismissalListSerializer
        elif self.action == 'create':
            return DismissalCreateSerializer
        return DismissalDetailSerializer
    
    def get_queryset(self):
        """Фильтрация по статусу, дате, МОЛ, локации"""
        qs = super().get_queryset()
        
        # Фильтр по статусу
        status_filter = self.request.query_params.get('status')
        if status_filter:
            qs = qs.filter(status=status_filter)
        
        # Фильтр по локации
        location_filter = self.request.query_params.get('location')
        if location_filter:
            qs = qs.filter(location__id=location_filter)
        
        # Фильтр по МОЛ
        mol_filter = self.request.query_params.get('mol')
        if mol_filter:
            qs = qs.filter(mol__id=mol_filter)
        
        # Фильтр по дате (сегодня, просрочено, будущие)
        date_filter = self.request.query_params.get('date_filter')
        today = timezone.now().date()
        
        if date_filter == 'today':
            qs = qs.filter(dismissal_date=today)
        elif date_filter == 'overdue':
            qs = qs.filter(dismissal_date__lt=today)
        elif date_filter == 'upcoming':
            qs = qs.filter(dismissal_date__gt=today)
        elif date_filter == 'week':
            from datetime import timedelta
            week_later = today + timedelta(days=7)
            qs = qs.filter(dismissal_date__range=[today, week_later])
        
        return qs
    
    def perform_create(self, serializer):
        """Автоматически заполняем created_by и локацию из профиля сотрудника"""
        employee = serializer.validated_data.get('employee')
        location = serializer.validated_data.get('location')
        
        # Если локация не указана — берём из профиля сотрудника
        if not location and employee:
            location = employee.get_location()
        
        serializer.save(created_by=self.request.user, location=location)
    
    def perform_update(self, serializer):
        """Автоматически заполняем updated_by"""
        serializer.save(updated_by=self.request.user)
    
    @action(detail=True, methods=['post'])
    def change_status(self, request, pk=None):
        """Изменить статус увольнения"""
        dismissal = self.get_object()
        new_status = request.data.get('status')
        
        if not new_status:
            return Response(
                {'error': 'Не указан статус'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if new_status not in DismissalStatus.values:
            return Response(
                {'error': f'Недопустимый статус. Доступны: {list(DismissalStatus.values)}'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        old_status = dismissal.status
        dismissal.status = new_status
        dismissal.save(update_fields=['status', 'updated_at'])
        
        logger.info(
            f"Статус увольнения {dismissal.employee.full_name} изменён: "
            f"{old_status} → {new_status} (пользователь: {request.user})"
        )
        
        return Response({
            'status': 'success',
            'message': f'Статус изменён на {dismissal.get_status_display()}',
            'old_status': old_status,
            'new_status': new_status,
        })
    
    @action(detail=True, methods=['get'])
    def equipment(self, request, pk=None):
        """Получить список оборудования за сотрудником"""
        dismissal = self.get_object()
        equipment = dismissal.get_equipment_list()
        
        from devices.serializers import DeviceListSerializer
        serializer = DeviceListSerializer(equipment, many=True)
        
        return Response({
            'employee': dismissal.employee.full_name,
            'equipment': serializer.data,
            'count': equipment.count(),
        })


@api_view(['POST'])
@permission_classes([permissions.AllowAny])  # Внешняя система может не иметь JWT
def create_from_email(request):
    """
    Создать увольнение из данных внешней системы (письма).
    
    POST /api/dismissals/from-email/
    {
        "tab_number": "00000123",
        "dismissal_date": "2026-12-25",
        "application_number": "12345",
        "application_link": "https://..."
    }
    """
    serializer = DismissalFromEmailSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    
    data = serializer.validated_data
    employee = Employee.objects.get(tab_number=data['tab_number'])
    
    # Создаём запись
    dismissal = Dismissal.objects.create(
        employee=employee,
        dismissal_date=data['dismissal_date'],
        application_number=data.get('application_number', ''),
        application_link=data.get('application_link', ''),
        status=DismissalStatus.PENDING,
    )
    
    logger.info(f"Создано увольнение из внешней системы: {employee.full_name} ({data['tab_number']})")
    
    # TODO: Отправить уведомление МОЛ
    
    return Response({
        'status': 'success',
        'message': f'Увольнение создано для {employee.full_name}',
        'dismissal_id': dismissal.id,
    }, status=status.HTTP_201_CREATED)
