from django.core.cache import cache
from django.http import HttpResponse
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .services import overview, insights, build_history_template, import_history


class OverviewView(APIView):
    """Сводные показатели аналитики."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(overview())


class InsightsView(APIView):
    """«Умный аналитик»: инсайты-правила по данным базы."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(insights())


class HistoryTemplateView(APIView):
    """Шаблон Excel для загрузки исторических данных."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        response = HttpResponse(
            build_history_template(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="history_template.xlsx"'
        return response


class HistoryUploadView(APIView):
    """Загрузка истории (ввод в эксплуатацию, списания, ремонты) — только ADMIN."""
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]

    def post(self, request):
        u = request.user
        if not (u.has_role('ADMIN') or u.is_superuser or u.is_staff):
            return Response({'error': 'Загрузка истории доступна только администратору'}, status=403)
        file_obj = request.FILES.get('file')
        if not file_obj:
            return Response({'error': 'Файл не передан'}, status=400)
        report = import_history(file_obj, request.user)
        cache.delete('analytics_overview')
        return Response(report)
