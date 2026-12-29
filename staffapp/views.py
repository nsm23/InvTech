from django.db import models
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Employee


class EmployeeViewSet(viewsets.ReadOnlyModelViewSet):
    """Справочник сотрудников: поиск для выбора в формах."""

    queryset = Employee.objects.all()
    permission_classes = [IsAuthenticated]
    lookup_field = "tab_number"

    def get_queryset(self):
        qs = super().get_queryset()
        search = (self.request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(
                models.Q(tab_number__icontains=search)
                | models.Q(last_name__icontains=search)
                | models.Q(first_name__icontains=search)
            )
        return qs

    def get_serializer_class(self):
        from .serializers import EmployeeSerializer
        return EmployeeSerializer

    @action(detail=False, methods=["get"])
    def lookup(self, request):
        """Точный поиск по табельному для форм (закрепление оборудования)."""
        tab = (request.query_params.get("tab_number") or "").strip()
        if not tab:
            return Response({"error": "Укажите табельный номер"}, status=400)
        emp = Employee.objects.filter(tab_number=tab).first()
        if not emp:
            return Response({"error": f"Сотрудник с табельным {tab} не найден"}, status=404)
        return Response({
            "id": emp.id,
            "full_name": emp.full_name,
            "tab_number": emp.tab_number,
            "position": emp.position,
            "department": emp.department.name if emp.department else "",
        })
