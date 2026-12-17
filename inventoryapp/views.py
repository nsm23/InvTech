from django.http import HttpResponse
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser

from devices.permissions import IsAdminOrMOL
from devices.serializers import DeviceListSerializer
from .models import InventorySession, InventoryItem, InventoryStatus
from .serializers import InventorySessionSerializer, InventoryItemSerializer
from .services import (
    scan_session,
    session_stats,
    unscanned_devices,
    export_session_xlsx,
    import_devices_from_excel,
)


class InventorySessionViewSet(viewsets.ModelViewSet):
    """
    Инвентаризации: создание сессии, скан, завершение, результаты, экспорт.
    """

    queryset = InventorySession.objects.select_related("started_by")
    lookup_field = "id"
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        return InventorySessionSerializer

    def get_permissions(self):
        if self.action in ("create", "destroy", "finish", "scan"):
            return [IsAuthenticated(), IsAdminOrMOL()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        serializer.save(started_by=self.request.user)

    def _active_session(self):
        session = self.get_object()
        if session.status != InventoryStatus.ACTIVE:
            return None, Response(
                {"error": "Инвентаризация уже завершена"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return session, None

    # ==================== СКАН ====================

    @action(detail=True, methods=["post"])
    def scan(self, request, id=None):
        """Ввод серийного номера со сканера."""
        session, error = self._active_session()
        if error:
            return error

        serial = request.data.get("serial")
        try:
            result = scan_session(session, serial)
        except ValueError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        result["counts"] = session_stats(session)
        return Response(result)

    # ==================== ЗАВЕРШЕНИЕ ====================

    @action(detail=True, methods=["post"])
    def finish(self, request, id=None):
        """Завершить инвентаризацию."""
        session, error = self._active_session()
        if error:
            return error

        session.status = InventoryStatus.FINISHED
        session.finished_at = timezone.now()
        session.save(update_fields=["status", "finished_at"])

        return Response(
            {
                "id": session.id,
                "name": session.name,
                "status": session.status,
                "finished_at": session.finished_at,
                "counts": session_stats(session),
            }
        )

    # ==================== РЕЗУЛЬТАТЫ ====================

    @action(detail=True, methods=["get"])
    def results(self, request, id=None):
        """Три панели: зелёные (в базе), жёлтые (не в базе), красные (не найдены)."""
        session = self.get_object()

        green_qs = InventoryItem.objects.filter(
            session=session, found_in_db=True
        ).select_related("device__mol", "device__location")
        yellow_qs = InventoryItem.objects.filter(session=session, found_in_db=False)
        red_qs = unscanned_devices(session)

        return Response(
            {
                "session": InventorySessionSerializer(session).data,
                "counts": session_stats(session),
                "green": {
                    "items": InventoryItemSerializer(green_qs, many=True).data,
                },
                "yellow": {
                    "items": InventoryItemSerializer(yellow_qs, many=True).data,
                },
                "red": {
                    "devices": DeviceListSerializer(red_qs, many=True).data,
                },
            }
        )

    # ==================== ЭКСПОРТ ====================

    @action(detail=True, methods=["get"])
    def export(self, request, id=None):
        """Экспорт отчёта инвентаризации в .xlsx."""
        session = self.get_object()
        data = export_session_xlsx(session)
        filename = f"inventory_{session.id}_{timezone.now():%Y-%m-%d}.xlsx"
        response = HttpResponse(
            data,
            content_type=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
        )
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


class DeviceImportView(APIView):
    """Загрузка оборудования из Excel в базу (поля — как в модели Device)."""

    permission_classes = [IsAuthenticated, IsAdminOrMOL]
    parser_classes = [MultiPartParser]

    def post(self, request):
        file_obj = request.FILES.get("file")
        if not file_obj:
            return Response(
                {"error": "Файл не передан"}, status=status.HTTP_400_BAD_REQUEST
            )
        report = import_devices_from_excel(file_obj)
        http_status = status.HTTP_400_BAD_REQUEST if report["errors"] else status.HTTP_200_OK
        return Response(report, status=http_status)