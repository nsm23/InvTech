from django.urls import path
from . import views_pages

urlpatterns = [
    path("", views_pages.index, name="inventory_index"),
    path("<int:id>/scan/", views_pages.scan_page, name="inventory_scan"),
    path("<int:id>/scan/submit/", views_pages.scan_ajax,
         name="inventory_scan_ajax"),
    path("<int:id>/finish/", views_pages.finish_page, name="inventory_finish"),
    path("<int:id>/results/", views_pages.results_page, name="inventory_results"),
    path("<int:id>/export/", views_pages.export_page, name="inventory_export"),
]
