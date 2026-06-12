from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from django.db.models import Avg, Max, Min, Sum, Count
from django.utils import timezone
from datetime import timedelta
from .models import TelemetryData, TelemetryAggregate, DeviceDiagnostic
from .serializers import (
    TelemetryDataSerializer, TelemetryDataCreateSerializer,
    TelemetryAggregateSerializer, DeviceDiagnosticSerializer,
    TelemetryStatsSerializer
)
from meters.models import Meter
from users.permissions import IsOwnerOrAdmin
import logging

logger = logging.getLogger(__name__)


class TelemetryDataListView(generics.ListAPIView):
    serializer_class = TelemetryDataSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrAdmin]
    
    def get_queryset(self):
        meter_id = self.kwargs.get('meter_id')
        meter = get_object_or_404(Meter, pk=meter_id)
        
        # Check permissions
        if self.request.user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != self.request.user:
            return TelemetryData.objects.none()
        
        queryset = TelemetryData.objects.filter(meter=meter)
        
        # Filter by date range
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        
        if start_date:
            queryset = queryset.filter(server_timestamp__gte=start_date)
        if end_date:
            queryset = queryset.filter(server_timestamp__lte=end_date)
        
        return queryset.select_related('meter')


class MqttTelemetryListView(generics.ListAPIView):
    """List telemetry entries received through MQTT."""
    serializer_class = TelemetryDataSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = TelemetryData.objects.filter(ingest_source='MQTT').select_related('meter', 'meter__user')
        user = self.request.user

        if user.role not in ['ADMIN', 'TECHNICIAN']:
            queryset = queryset.filter(meter__user=user)

        meter_id = self.request.query_params.get('meter_id')
        if meter_id:
            queryset = queryset.filter(meter_id=meter_id)

        return queryset


class TelemetryDataCreateView(generics.CreateAPIView):
    """Endpoint for devices to send telemetry data"""
    serializer_class = TelemetryDataCreateSerializer
    permission_classes = [permissions.AllowAny]  # Device authentication handled separately
    
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        
        try:
            serializer.is_valid(raise_exception=True)
            self.perform_create(serializer)
            
            return Response({
                'status': 'success',
                'message': 'Telemetry data received'
            }, status=status.HTTP_201_CREATED)
        
        except Meter.DoesNotExist:
            return Response({
                'status': 'error',
                'message': 'Invalid serial number'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        except Exception as e:
            logger.error(f"Error processing telemetry data: {str(e)}")
            return Response({
                'status': 'error',
                'message': 'Failed to process telemetry data'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class TelemetryLatestView(APIView):
    """Get latest telemetry reading for a meter"""
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrAdmin]
    
    def get(self, request, meter_id):
        meter = get_object_or_404(Meter, pk=meter_id)
        
        # Check permissions
        if request.user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != request.user:
            return Response(
                {'error': 'You do not have permission to view this data'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        latest = TelemetryData.objects.filter(meter=meter).order_by('-server_timestamp').first()
        
        if not latest:
            return Response(
                {'message': 'No telemetry data available'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        serializer = TelemetryDataSerializer(latest)
        return Response(serializer.data)


class TelemetryStatsView(APIView):
    """Get aggregated statistics for a meter"""
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrAdmin]
    
    def get(self, request, meter_id):
        meter = get_object_or_404(Meter, pk=meter_id)
        
        # Check permissions
        if request.user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != request.user:
            return Response(
                {'error': 'You do not have permission to view this data'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        period = request.query_params.get('period', 'daily')
        
        # Get date range
        end_date = timezone.now()
        if period == 'hourly':
            start_date = end_date - timedelta(hours=24)
        elif period == 'daily':
            start_date = end_date - timedelta(days=30)
        elif period == 'weekly':
            start_date = end_date - timedelta(weeks=12)
        elif period == 'monthly':
            start_date = end_date - timedelta(days=365)
        else:
            start_date = end_date - timedelta(days=30)
        
        # Get aggregates
        aggregates = TelemetryAggregate.objects.filter(
            meter=meter,
            period=period.upper(),
            period_start__gte=start_date
        ).order_by('period_start')
        
        # If no aggregates, calculate from raw data
        if not aggregates.exists():
            telemetry = TelemetryData.objects.filter(
                meter=meter,
                server_timestamp__gte=start_date
            ).aggregate(
                avg_voltage=Avg('voltage'),
                avg_current=Avg('current'),
                avg_power=Avg('power'),
                total_energy=Sum('energy'),
                max_power=Max('power'),
                sample_count=Count('id')
            )
            
            stats = {
                'period': period,
                'avg_voltage': telemetry['avg_voltage'] or 0,
                'avg_current': telemetry['avg_current'] or 0,
                'avg_power': telemetry['avg_power'] or 0,
                'total_energy': telemetry['total_energy'] or 0,
                'max_power': telemetry['max_power'] or 0,
                'sample_count': telemetry['sample_count']
            }
            
            serializer = TelemetryStatsSerializer(stats)
            return Response(serializer.data)
        
        serializer = TelemetryAggregateSerializer(aggregates, many=True)
        return Response(serializer.data)


class DeviceDiagnosticListView(generics.ListAPIView):
    serializer_class = DeviceDiagnosticSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrAdmin]
    
    def get_queryset(self):
        meter_id = self.kwargs.get('meter_id')
        meter = get_object_or_404(Meter, pk=meter_id)
        
        # Check permissions
        if self.request.user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != self.request.user:
            return DeviceDiagnostic.objects.none()
        
        return DeviceDiagnostic.objects.filter(meter=meter)


class DeviceDiagnosticCreateView(generics.CreateAPIView):
    """Endpoint for devices to send diagnostic data"""
    serializer_class = DeviceDiagnosticSerializer
    permission_classes = [permissions.AllowAny]


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated, IsOwnerOrAdmin])
def telemetry_export(request, meter_id):
    """Export telemetry data as CSV"""
    import csv
    from django.http import HttpResponse
    
    meter = get_object_or_404(Meter, pk=meter_id)
    
    # Check permissions
    if request.user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != request.user:
        return Response(
            {'error': 'You do not have permission to export this data'},
            status=status.HTTP_403_FORBIDDEN
        )
    
    # Get date range
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    
    queryset = TelemetryData.objects.filter(meter=meter)
    
    if start_date:
        queryset = queryset.filter(server_timestamp__gte=start_date)
    if end_date:
        queryset = queryset.filter(server_timestamp__lte=end_date)
    
    # Create CSV response
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="telemetry_{meter.serial_number}.csv"'
    
    writer = csv.writer(response)
    writer.writerow([
        'Timestamp', 'Voltage (V)', 'Current (A)', 'Power (W)',
        'Energy (kWh)', 'Temperature (°C)', 'Humidity (%)', 'Pressure',
        'Battery Voltage (V)', 'Load Status'
    ])
    
    for data in queryset:
        writer.writerow([
            data.server_timestamp,
            data.voltage,
            data.current,
            data.power,
            data.energy,
            data.temperature,
            data.humidity,
            data.pressure,
            data.battery_voltage,
            'Connected' if data.load_status else 'Disconnected'
        ])
    
    return response