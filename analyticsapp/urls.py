from django.urls import path
from .views import OverviewView, InsightsView, HistoryTemplateView, HistoryUploadView

urlpatterns = [
    path('overview/', OverviewView.as_view(), name='analytics-overview'),
    path('insights/', InsightsView.as_view(), name='analytics-insights'),
    path('history/template/', HistoryTemplateView.as_view(),
         name='analytics-history-template'),
    path('history/upload/', HistoryUploadView.as_view(),
         name='analytics-history-upload'),
]
