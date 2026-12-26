"""Страницы инвентаризации (Django templates + session auth) — для работы со сканером в браузере."""
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_POST
from django.utils import timezone

from .models import InventorySession, InventoryItem, InventoryStatus
from .services import (
    scan_session,
    session_stats,
    unscanned_devices,
    export_session_xlsx,
    import_devices_from_excel,
)


@login_required
def index(request):
    """Список инвентаризаций + создание новой + импорт устройств из Excel."""
    context = {
        "sessions": InventorySession.objects.select_related("started_by").all(),
    }

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "create":
            name = (request.POST.get("name") or "").strip()
            if not name:
                name = f"Инвентаризация от {timezone.now():%d.%m.%Y %H:%M}"
            session = InventorySession.objects.create(
                name=name, started_by=request.user
            )
            return redirect("inventory_scan", id=session.id)

        if action == "import":
            # Импорт устройств — только ADMIN/MOL/AUDITOR
            user = request.user
            if not (user.has_role('ADMIN') or user.has_role('MOL') or user.has_role('AUDITOR')
                    or user.is_superuser or user.is_staff):
                context["import_report"] = {"errors": [
                    "Недостаточно прав для импорта устройств"]}
            else:
                file_obj = request.FILES.get("file")
                if file_obj:
                    context["import_report"] = import_devices_from_excel(
                        file_obj, request.user)

    return render(request, "inventory/index.html", context)


@login_required
def scan_page(request, id):
    """Экран сканирования: крупное поле, подсветка, счётчики."""
    session = get_object_or_404(InventorySession, id=id)
    return render(
        request,
        "inventory/scan.html",
        {"session": session, "stats": session_stats(session)},
    )


@login_required
@require_POST
def scan_ajax(request, id):
    """Приём серийного номера от сканера (fetch POST с CSRF)."""
    session = get_object_or_404(InventorySession, id=id)
    if session.status != InventoryStatus.ACTIVE:
        return JsonResponse({"error": "Инвентаризация завершена"}, status=400)

    serial = request.POST.get("serial")
    try:
        result = scan_session(session, serial)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    result["counts"] = session_stats(session)
    return JsonResponse(result)


@login_required
@require_POST
def finish_page(request, id):
    """Завершение инвентаризации (пересчёт красных)."""
    session = get_object_or_404(InventorySession, id=id)
    if session.status == InventoryStatus.ACTIVE:
        session.status = InventoryStatus.FINISHED
        session.finished_at = timezone.now()
        session.save(update_fields=["status", "finished_at"])
    return redirect("inventory_results", id=session.id)


@login_required
def results_page(request, id):
    """Итог: зелёные / жёлтые / красные и экспорт в Excel."""
    session = get_object_or_404(InventorySession, id=id)

    green = InventoryItem.objects.filter(
        session=session, found_in_db=True
    ).select_related("device__mol", "device__location")
    yellow = InventoryItem.objects.filter(session=session, found_in_db=False)
    red = unscanned_devices(session)

    return render(
        request,
        "inventory/results.html",
        {
            "session": session,
            "stats": session_stats(session),
            "green_items": green,
            "yellow_items": yellow,
            "red_devices": red,
            "inventory_status": InventoryStatus,
        },
    )


@login_required
def export_page(request, id):
    """Скачивание отчёта .xlsx."""
    session = get_object_or_404(InventorySession, id=id)
    data = export_session_xlsx(session)
    filename = f"inventory_{session.id}_{timezone.now():%Y-%m-%d}.xlsx"
    response = HttpResponse(
        data,
        content_type=(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
