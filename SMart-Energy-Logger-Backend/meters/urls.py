from django.urls import path
from .views import (
    MeterListCreateView, MeterDetailView, MeterStatsView,
    MeterEventListView, MeterAlertListView, MeterAlertDetailView,
    MeterAlertAcknowledgeView, MeterAlertResolveView,
    MeterLoadControlView, MeterTokenBalanceListView, LoadSwitchHistoryView, 
    LoadControlOnView, LoadControlOffView, meter_search
)
from .analytics import MeterAnalyticsView, MeterChartDataView, DataExportView

app_name = 'meters'

urlpatterns = [
    path('', MeterListCreateView.as_view(), name='meter-list-create'),
    path('search/', meter_search, name='meter-search'),
    path('<uuid:pk>/', MeterDetailView.as_view(), name='meter-detail'),
    path('<uuid:pk>/stats/', MeterStatsView.as_view(), name='meter-stats'),
    path('<uuid:meter_id>/events/', MeterEventListView.as_view(), name='meter-events'),
    path('<uuid:meter_id>/token-balance/', MeterTokenBalanceListView.as_view(), name='meter-token-balance'),
    path('<uuid:pk>/load-control/', MeterLoadControlView.as_view(), name='meter-load-control'),
    
    # Load Control ON/OFF endpoints
    path('<uuid:meter_id>/load/on/', LoadControlOnView.as_view(), name='meter-load-on'),
    path('<uuid:meter_id>/load/off/', LoadControlOffView.as_view(), name='meter-load-off'),
    path('<uuid:meter_id>/load-history/', LoadSwitchHistoryView.as_view(), name='meter-load-history'),
    
    # Analytics and Data Visualization
    path('<uuid:meter_id>/analytics/', MeterAnalyticsView.as_view(), name='meter-analytics'),
    path('<uuid:meter_id>/chart-data/', MeterChartDataView.as_view(), name='meter-chart-data'),
    
    # Data Export
    path('<uuid:meter_id>/export/', DataExportView.as_view(), name='meter-export'),
    
    # Alerts
    path('alerts/', MeterAlertListView.as_view(), name='alert-list'),
    path('alerts/<uuid:pk>/', MeterAlertDetailView.as_view(), name='alert-detail'),
    path('alerts/<uuid:pk>/acknowledge/', MeterAlertAcknowledgeView.as_view(), name='alert-acknowledge'),
    path('alerts/<uuid:pk>/resolve/', MeterAlertResolveView.as_view(), name='alert-resolve'),
]