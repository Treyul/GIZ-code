from django.urls import path
from .views import (
    TelemetryDataListView, TelemetryDataCreateView,
    TelemetryLatestView, TelemetryStatsView,
    MqttTelemetryListView,
    DeviceDiagnosticListView, DeviceDiagnosticCreateView,
    telemetry_export
)

app_name = 'telemetry'

urlpatterns = [
    # Telemetry data - static paths first
    path('mqtt/', MqttTelemetryListView.as_view(), name='telemetry-mqtt-list'),
    path('ingest/', TelemetryDataCreateView.as_view(), name='telemetry-ingest'),
    path('diagnostics/ingest/', DeviceDiagnosticCreateView.as_view(), name='diagnostics-ingest'),
    
    # Dynamic paths last
    path('<uuid:meter_id>/', TelemetryDataListView.as_view(), name='telemetry-list'),
    path('<uuid:meter_id>/latest/', TelemetryLatestView.as_view(), name='telemetry-latest'),
    path('<uuid:meter_id>/stats/', TelemetryStatsView.as_view(), name='telemetry-stats'),
    path('<uuid:meter_id>/export/', telemetry_export, name='telemetry-export'),
    path('<uuid:meter_id>/diagnostics/', DeviceDiagnosticListView.as_view(), name='diagnostics-list'),
]