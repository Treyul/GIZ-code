from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework import permissions
from rest_framework.routers import DefaultRouter
from drf_yasg.views import get_schema_view
from drf_yasg import openapi
from .adminops import (
    BlacklistedTokenAdminOpsViewSet,
    CreditTransactionAdminOpsViewSet,
    DeviceDiagnosticAdminOpsViewSet,
    EmailVerificationTokenAdminOpsViewSet,
    EnergyTokenAdminOpsViewSet,
    GroupAdminOpsViewSet,
    MeterAdminOpsViewSet,
    MeterAlertAdminOpsViewSet,
    MeterEventAdminOpsViewSet,
    OutstandingTokenAdminOpsViewSet,
    PasswordResetTokenAdminOpsViewSet,
    PaymentAdminOpsViewSet,
    TelemetryAggregateAdminOpsViewSet,
    TelemetryDataAdminOpsViewSet,
    UserAdminOpsViewSet,
)
from .views import (
    AlertsStatsView,
    ComprehensiveStatsView,
    DiagnosticsStatsView,
    FinancialStatsView,
    MeterDetailsStatsView,
    MetersStatsView,
    PaymentsStatsView,
    TelemetryStatsView,
    UserDetailsStatsView,
    UsersStatsView,
)

admin_ops_router = DefaultRouter()
admin_ops_router.register(r'groups', GroupAdminOpsViewSet, basename='adminops-groups')
admin_ops_router.register(r'users', UserAdminOpsViewSet, basename='adminops-users')
admin_ops_router.register(r'email-verification-tokens', EmailVerificationTokenAdminOpsViewSet, basename='adminops-email-verification-tokens')
admin_ops_router.register(r'password-reset-tokens', PasswordResetTokenAdminOpsViewSet, basename='adminops-password-reset-tokens')
admin_ops_router.register(r'meters', MeterAdminOpsViewSet, basename='adminops-meters')
admin_ops_router.register(r'meter-alerts', MeterAlertAdminOpsViewSet, basename='adminops-meter-alerts')
admin_ops_router.register(r'meter-events', MeterEventAdminOpsViewSet, basename='adminops-meter-events')
admin_ops_router.register(r'payments', PaymentAdminOpsViewSet, basename='adminops-payments')
admin_ops_router.register(r'credit-transactions', CreditTransactionAdminOpsViewSet, basename='adminops-credit-transactions')
admin_ops_router.register(r'telemetry-datas', TelemetryDataAdminOpsViewSet, basename='adminops-telemetry-datas')
admin_ops_router.register(r'telemetry-aggregates', TelemetryAggregateAdminOpsViewSet, basename='adminops-telemetry-aggregates')
admin_ops_router.register(r'device-diagnostics', DeviceDiagnosticAdminOpsViewSet, basename='adminops-device-diagnostics')
admin_ops_router.register(r'energy-tokens', EnergyTokenAdminOpsViewSet, basename='adminops-energy-tokens')
admin_ops_router.register(r'outstanding-tokens', OutstandingTokenAdminOpsViewSet, basename='adminops-outstanding-tokens')
admin_ops_router.register(r'blacklisted-tokens', BlacklistedTokenAdminOpsViewSet, basename='adminops-blacklisted-tokens')

schema_view = get_schema_view(
    openapi.Info(
        title="Smart Energy Logger API",
        default_version='v1',
        description="API documentation for Smart DC Energy Logger + PAYGo System",
        terms_of_service="https://www.example.com/terms/",
        contact=openapi.Contact(email="support@smartenergy.com"),
        license=openapi.License(name="MIT License"),
    ),
    public=True,
    permission_classes=(permissions.AllowAny,),
)

urlpatterns = [
    path('admin/', admin.site.urls),

    # API endpoints
    path('api/stats/comprehensive/', ComprehensiveStatsView.as_view(), name='comprehensive-stats'),
    path('api/stats/users/', UsersStatsView.as_view(), name='users-stats'),
    path('api/stats/meters/', MetersStatsView.as_view(), name='meters-stats'),
    path('api/stats/payments/', PaymentsStatsView.as_view(), name='payments-stats'),
    path('api/stats/alerts/', AlertsStatsView.as_view(), name='alerts-stats'),
    path('api/stats/telemetry/', TelemetryStatsView.as_view(), name='telemetry-stats'),
    path('api/stats/financial/', FinancialStatsView.as_view(), name='financial-stats'),
    path('api/stats/diagnostics/', DiagnosticsStatsView.as_view(), name='diagnostics-stats'),
    path('api/stats/user-details/', UserDetailsStatsView.as_view(), name='user-details-stats'),
    path('api/stats/meter-details/', MeterDetailsStatsView.as_view(), name='meter-details-stats'),
    path('api/users/', include('users.urls')),
    path('api/meters/', include('meters.urls')),
    path('api/telemetry/', include('telemetry.urls')),
    path('api/payments/', include('payments.urls')),
    path('api/tokens/', include('tokens.urls')),
    path('api/adminops/', include(admin_ops_router.urls)),
]

if settings.DEBUG or settings.ENABLE_API_DOCS:
    urlpatterns += [
        path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
        path('redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),
    ]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

admin.site.site_header = "Smart Energy Logger Administration"
admin.site.site_title = "Smart Energy Logger Admin"
admin.site.index_title = "Welcome to Smart Energy Logger Administration"
