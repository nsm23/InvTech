"""
API для локаций (справочник — чтение).
"""
from rest_framework import viewsets, serializers, permissions
from .models import Location


class LocationSerializer(serializers.ModelSerializer):
    full_address = serializers.CharField(read_only=True)

    class Meta:
        model = Location
        fields = ['id', 'region', 'city', 'street',
                  'building', 'floor', 'place', 'full_address']


class LocationViewSet(viewsets.ReadOnlyModelViewSet):
    """Справочник локаций — только чтение"""
    queryset = Location.objects.all().order_by(
        'city', 'building', 'floor', 'place')
    serializer_class = LocationSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None  # Справочник — отдаём все сразу для селектов

    def get_queryset(self):
        qs = super().get_queryset()
        # Фильтры для каскадного выбора: здание → этаж → место
        building = self.request.query_params.get('building')
        if building:
            qs = qs.filter(building=building)
        city = self.request.query_params.get('city')
        if city:
            qs = qs.filter(city=city)
        floor = self.request.query_params.get('floor')
        if floor:
            qs = qs.filter(floor=floor)
        return qs
