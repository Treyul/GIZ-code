from datetime import timedelta

from django.db.models import Avg, Count, Q, Sum
from django.db.models.functions import TruncMonth, TruncQuarter, TruncYear
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from meters.models import Meter, MeterAlert
from payments.models import Payment
from telemetry.models import TelemetryData
from tokens.models import EnergyToken
from users.models import User


class IsRoleAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == 'ADMIN')


class BaseStatsView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsRoleAdmin]

    period_days = {
        'daily': 1,
        'weekly': 7,
        'monthly': 30,
        'quarterly': 90,
        'half_yearly': 180,
        'yearly': 365,
    }
    include_aliases = {
        'user': 'users',
        'meter': 'meters',
        'payment': 'payments',
        'alert': 'alerts',
        'financials': 'financial',
        'diagnostic': 'diagnostics',
        'user_detail': 'user_details',
        'user_details': 'user_details',
        'user-details': 'user_details',
        'meter_detail': 'meter_details',
        'meter_details': 'meter_details',
        'meter-details': 'meter_details',
    }

    def get_period_and_bounds(self, request):
        time_period = request.query_params.get('time_period') or request.query_params.get('period') or 'monthly'
        days_back = self.period_days.get(time_period, self.period_days['monthly'])
        now = timezone.now()
        period_start = now - timedelta(days=days_back)
        return time_period, period_start, now

    def get_include_sections(self, request, default_sections):
        raw_sections = request.query_params.getlist('include') or default_sections
        expanded_sections = []
        for raw_section in raw_sections:
            if isinstance(raw_section, str) and ',' in raw_section:
                expanded_sections.extend(part.strip() for part in raw_section.split(',') if part.strip())
            else:
                expanded_sections.append(raw_section)

        normalized_sections = []
        for section in expanded_sections:
            normalized = str(section).strip().lower().replace(' ', '_')
            normalized = self.include_aliases.get(normalized, normalized)
            normalized_sections.append(normalized)

        return normalized_sections

    def _aggregate_by_field(self, queryset, field_name):
        return dict(queryset.values_list(field_name).annotate(count=Count(field_name)).order_by('-count'))

    def _calculate_health_score(self, alerts_count, anomalies_count, telemetry_count):
        if telemetry_count == 0:
            return 100

        alert_penalty = min(alerts_count * 5, 50)
        anomaly_penalty = min(anomalies_count * 2, 30)

        return max(0, 100 - alert_penalty - anomaly_penalty)


class ComprehensiveStatsView(BaseStatsView):
    def get(self, request):
        include_sections = self.get_include_sections(
            request,
            ['users', 'meters', 'payments', 'alerts', 'telemetry'],
        )
        period, period_start, now = self.get_period_and_bounds(request)

        users_qs = User.objects.all()
        meters_qs = Meter.objects.all()
        payments_qs = Payment.objects.all()
        alerts_qs = MeterAlert.objects.all()
        telemetry_qs = TelemetryData.objects.all()
        tokens_qs = EnergyToken.objects.all()

        data = {}

        if 'users' in include_sections:
            data['users'] = self._get_user_stats(users_qs, period_start)

        if 'meters' in include_sections:
            data['meters'] = self._get_meter_stats(meters_qs, telemetry_qs, period_start)

        if 'payments' in include_sections:
            data['payments'] = self._get_payment_stats(payments_qs, period_start)

        if 'alerts' in include_sections:
            data['alerts'] = self._get_alert_stats(alerts_qs, period_start)

        if 'telemetry' in include_sections:
            data['telemetry'] = self._get_telemetry_stats(telemetry_qs, period_start)

        if 'financial' in include_sections:
            data['financial'] = self._get_financial_stats(payments_qs, period)

        if 'diagnostics' in include_sections:
            data['diagnostics'] = self._get_diagnostic_stats(alerts_qs, telemetry_qs, period_start)

        if 'user_details' in include_sections:
            data['user_details'] = self._get_user_details(users_qs, meters_qs, payments_qs, period_start)

        if 'meter_details' in include_sections:
            data['meter_details'] = self._get_meter_details(meters_qs, telemetry_qs, tokens_qs, period_start)

        return Response(data, status=status.HTTP_200_OK)

    def _get_user_stats(self, users_qs, period_start):
        total_users = users_qs.count()
        active_users = users_qs.filter(is_active=True).count()
        verified_users = users_qs.filter(is_verified=True).count()

        new_users = users_qs.filter(date_joined__gte=period_start).count()
        active_recent = users_qs.filter(last_login__gte=period_start).count()
        dormant_users = users_qs.filter(
            Q(last_login__lt=period_start) | Q(last_login__isnull=True),
            is_active=True,
        ).count()

        return {
            'total_count': total_users,
            'active_count': active_users,
            'verified_count': verified_users,
            'new_users_period': new_users,
            'active_users_period': active_recent,
            'dormant_users': dormant_users,
            'by_role': {
                'ADMIN': users_qs.filter(role='ADMIN').count(),
                'CUSTOMER': users_qs.filter(role='CUSTOMER').count(),
                'TECHNICIAN': users_qs.filter(role='TECHNICIAN').count(),
            },
            'by_location': self._aggregate_by_field(users_qs, 'county'),
        }

    def _get_meter_stats(self, meters_qs, telemetry_qs, period_start):
        total_meters = meters_qs.count()
        active_meters = meters_qs.filter(status='ACTIVE').count()

        period_telemetry = telemetry_qs.filter(server_timestamp__gte=period_start)
        total_energy = period_telemetry.aggregate(total=Sum('energy'))['total'] or 0
        avg_power = period_telemetry.aggregate(avg=Avg('power'))['avg'] or 0

        return {
            'total_count': total_meters,
            'active_count': active_meters,
            'inactive_count': total_meters - active_meters,
            'total_energy_consumed_period': float(total_energy),
            'average_power_period': float(avg_power),
            'by_status': {
                'ACTIVE': active_meters,
                'INACTIVE': total_meters - active_meters,
            },
            'by_location': self._aggregate_by_field(meters_qs, 'location'),
            'by_billing_mode': {
                'TOKEN': meters_qs.filter(billing_mode='TOKEN').count(),
                'INSTALLMENT': meters_qs.filter(billing_mode='INSTALLMENT').count(),
            },
        }

    def _get_payment_stats(self, payments_qs, period_start):
        period_payments = payments_qs.filter(created_at__gte=period_start)

        return {
            'total_count': payments_qs.count(),
            'period_count': period_payments.count(),
            'total_amount': float(payments_qs.aggregate(total=Sum('amount'))['total'] or 0),
            'period_amount': float(period_payments.aggregate(total=Sum('amount'))['total'] or 0),
            'average_amount': float(payments_qs.aggregate(average=Avg('amount'))['average'] or 0),
            'by_status': {
                'COMPLETED': payments_qs.filter(status='COMPLETED').count(),
                'PENDING': payments_qs.filter(status='PENDING').count(),
                'FAILED': payments_qs.filter(status='FAILED').count(),
            },
            'by_method': {
                'MPESA': payments_qs.filter(payment_method='MPESA').count(),
                'BANK_TRANSFER': payments_qs.filter(payment_method='BANK').count(),
                'CARD': payments_qs.filter(payment_method='CARD').count(),
                'CASH': payments_qs.filter(payment_method='CASH').count(),
            },
        }

    def _get_alert_stats(self, alerts_qs, period_start):
        period_alerts = alerts_qs.filter(created_at__gte=period_start)

        return {
            'total_count': alerts_qs.count(),
            'period_count': period_alerts.count(),
            'active_count': alerts_qs.filter(is_resolved=False).count(),
            'resolved_count': alerts_qs.filter(is_resolved=True).count(),
            'by_severity': {
                'CRITICAL': alerts_qs.filter(severity='CRITICAL').count(),
                'HIGH': alerts_qs.filter(severity='WARNING').count(),
                'MEDIUM': alerts_qs.filter(severity='INFO').count(),
                'LOW': 0,
            },
        }

    def _get_telemetry_stats(self, telemetry_qs, period_start):
        period_telemetry = telemetry_qs.filter(server_timestamp__gte=period_start)

        return {
            'total_count': telemetry_qs.count(),
            'period_count': period_telemetry.count(),
            'avg_voltage': float(telemetry_qs.aggregate(value=Avg('voltage'))['value'] or 0),
            'avg_current': float(telemetry_qs.aggregate(value=Avg('current'))['value'] or 0),
            'avg_power': float(telemetry_qs.aggregate(value=Avg('power'))['value'] or 0),
            'total_energy': float(telemetry_qs.aggregate(value=Sum('energy'))['value'] or 0),
            'period_avg_voltage': float(period_telemetry.aggregate(value=Avg('voltage'))['value'] or 0),
            'period_avg_current': float(period_telemetry.aggregate(value=Avg('current'))['value'] or 0),
            'period_avg_power': float(period_telemetry.aggregate(value=Avg('power'))['value'] or 0),
            'period_total_energy': float(period_telemetry.aggregate(value=Sum('energy'))['value'] or 0),
        }

    def _get_financial_stats(self, payments_qs, period):
        if period == 'monthly':
            trunc_func = TruncMonth
        elif period == 'quarterly':
            trunc_func = TruncQuarter
        elif period == 'yearly':
            trunc_func = TruncYear
        else:
            trunc_func = TruncMonth

        financial_data = payments_qs.filter(status='COMPLETED').annotate(
            period=trunc_func('created_at')
        ).values('period').annotate(
            total_amount=Sum('amount'),
            count=Count('id')
        ).order_by('period')

        return list(financial_data)

    def _get_diagnostic_stats(self, alerts_qs, telemetry_qs, period_start):
        period_alerts = alerts_qs.filter(created_at__gte=period_start)
        period_telemetry = telemetry_qs.filter(server_timestamp__gte=period_start)

        normal_voltage_min, normal_voltage_max = 200, 260
        normal_current_max = 50

        anomalies = period_telemetry.filter(
            Q(voltage__lt=normal_voltage_min) | Q(voltage__gt=normal_voltage_max) |
            Q(current__gt=normal_current_max)
        ).count()

        period_alert_count = period_alerts.count()
        telemetry_count = period_telemetry.count()

        return {
            'alerts_period': period_alert_count,
            'anomalies_detected': anomalies,
            'system_health_score': self._calculate_health_score(period_alert_count, anomalies, telemetry_count),
        }

    def _get_user_details(self, users_qs, meters_qs, payments_qs, period_start):
        user_details = []
        for user in users_qs:
            user_meters = meters_qs.filter(user=user)
            user_payments = payments_qs.filter(user=user, created_at__gte=period_start)

            user_details.append({
                'user_id': str(user.id),
                'name': user.get_full_name(),
                'email': user.email,
                'role': user.role,
                'location': user.location or f"{user.county}, {user.sub_county}",
                'meters_owned': user_meters.count(),
                'active_meters': user_meters.filter(status='ACTIVE').count(),
                'total_payments_period': user_payments.count(),
                'total_amount_paid_period': float(user_payments.aggregate(total=Sum('amount'))['total'] or 0),
                'last_login': user.last_login.isoformat() if user.last_login else None,
            })

        return user_details

    def _get_meter_details(self, meters_qs, telemetry_qs, tokens_qs, period_start):
        meter_details = []
        for meter in meters_qs:
            meter_telemetry = telemetry_qs.filter(meter=meter, server_timestamp__gte=period_start)
            meter_tokens = tokens_qs.filter(meter=meter, generated_at__gte=period_start)

            total_energy = meter_telemetry.aggregate(total=Sum('energy'))['total'] or 0
            avg_power = meter_telemetry.aggregate(avg=Avg('power'))['avg'] or 0

            meter_details.append({
                'meter_id': str(meter.id),
                'serial_number': meter.serial_number,
                'status': meter.status,
                'location': meter.location,
                'billing_mode': meter.billing_mode,
                'credit_balance': float(meter.credit_balance),
                'total_energy_consumed_period': float(total_energy),
                'average_power_period': float(avg_power),
                'tokens_generated_period': meter_tokens.count(),
                'total_token_value_period': float(meter_tokens.aggregate(total=Sum('value'))['total'] or 0),
            })

        return meter_details


class UsersStatsView(ComprehensiveStatsView):
    def get(self, request):
        _, period_start, _ = self.get_period_and_bounds(request)
        data = self._get_user_stats(User.objects.all(), period_start)
        return Response(data, status=status.HTTP_200_OK)


class MetersStatsView(ComprehensiveStatsView):
    def get(self, request):
        _, period_start, _ = self.get_period_and_bounds(request)
        data = self._get_meter_stats(Meter.objects.all(), TelemetryData.objects.all(), period_start)
        return Response(data, status=status.HTTP_200_OK)


class PaymentsStatsView(ComprehensiveStatsView):
    def get(self, request):
        _, period_start, _ = self.get_period_and_bounds(request)
        data = self._get_payment_stats(Payment.objects.all(), period_start)
        return Response(data, status=status.HTTP_200_OK)


class AlertsStatsView(ComprehensiveStatsView):
    def get(self, request):
        _, period_start, _ = self.get_period_and_bounds(request)
        data = self._get_alert_stats(MeterAlert.objects.all(), period_start)
        return Response(data, status=status.HTTP_200_OK)


class TelemetryStatsView(ComprehensiveStatsView):
    def get(self, request):
        _, period_start, _ = self.get_period_and_bounds(request)
        data = self._get_telemetry_stats(TelemetryData.objects.all(), period_start)
        return Response(data, status=status.HTTP_200_OK)


class FinancialStatsView(ComprehensiveStatsView):
    def get(self, request):
        period, _, _ = self.get_period_and_bounds(request)
        data = self._get_financial_stats(Payment.objects.all(), period)
        return Response(data, status=status.HTTP_200_OK)


class DiagnosticsStatsView(ComprehensiveStatsView):
    def get(self, request):
        _, period_start, _ = self.get_period_and_bounds(request)
        data = self._get_diagnostic_stats(MeterAlert.objects.all(), TelemetryData.objects.all(), period_start)
        return Response(data, status=status.HTTP_200_OK)


class UserDetailsStatsView(ComprehensiveStatsView):
    def get(self, request):
        _, period_start, _ = self.get_period_and_bounds(request)
        data = self._get_user_details(User.objects.all(), Meter.objects.all(), Payment.objects.all(), period_start)
        return Response(data, status=status.HTTP_200_OK)


class MeterDetailsStatsView(ComprehensiveStatsView):
    def get(self, request):
        _, period_start, _ = self.get_period_and_bounds(request)
        data = self._get_meter_details(Meter.objects.all(), TelemetryData.objects.all(), EnergyToken.objects.all(), period_start)
        return Response(data, status=status.HTTP_200_OK)
