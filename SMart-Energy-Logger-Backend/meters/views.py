from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from django.db.models import Q, Sum
from django.utils import timezone
from .models import Meter, MeterEvent, MeterAlert, MeterTokenBalance, LoadSwitchAuditLog
from .serializers import (
    MeterSerializer, MeterCreateSerializer, MeterUpdateSerializer,
    MeterEventSerializer, MeterAlertSerializer, MeterStatsSerializer,
    MeterTokenBalanceSerializer, LoadSwitchAuditLogSerializer
)
from .load_control import LoadControlService
from users.permissions import IsOwnerOrAdmin, IsAdmin, IsTechnician
from payments.models import Payment
import logging

logger = logging.getLogger(__name__)


class MeterListCreateView(generics.ListCreateAPIView):
    serializer_class = MeterSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        
        # Admins and technicians can see all meters
        if user.role in ['ADMIN', 'TECHNICIAN']:
            return Meter.objects.all().select_related('user')
        
        # Customers only see their own meters
        return Meter.objects.filter(user=user).select_related('user')
    
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return MeterCreateSerializer
        return MeterSerializer
    
    def perform_create(self, serializer):
        # Only admins can create meters
        if self.request.user.role != 'ADMIN':
            raise permissions.PermissionDenied("Only administrators can create meters")
        
        serializer.save()
        logger.info(f"New meter created: {serializer.instance.serial_number}")


class MeterDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Meter.objects.all()
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrAdmin]
    
    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return MeterUpdateSerializer
        return MeterSerializer
    
    def perform_destroy(self, instance):
        # Only admins can delete meters
        if self.request.user.role != 'ADMIN':
            raise permissions.PermissionDenied("Only administrators can delete meters")
        
        logger.info(f"Meter deleted: {instance.serial_number}")
        instance.delete()


class MeterStatsView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrAdmin]
    
    def get(self, request, pk):
        meter = get_object_or_404(Meter, pk=pk)
        
        # Check permissions
        if request.user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != request.user:
            return Response(
                {'error': 'You do not have permission to view this meter'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Get payment statistics
        payments = Payment.objects.filter(meter=meter, status='COMPLETED')
        total_payments = payments.aggregate(total=Sum('amount'))['total'] or 0
        last_payment = payments.order_by('-created_at').first()

        is_online = (timezone.now() - meter.last_seen).total_seconds() < 300 if meter.last_seen else False

        if meter.billing_mode == 'INSTALLMENT':
            plan = getattr(meter, 'installment_plan', None)
            stats = {
                'total_energy': None,
                'total_time': None,
                'credit_balance': None,
                'status': meter.status,
                'is_online': is_online,
                'last_payment': last_payment.created_at if last_payment else None,
                'total_payments': total_payments,
                'installment_status': plan.status if plan else None,
                'installment_total_cost': plan.total_cost if plan else None,
                'installment_initial_deposit': plan.initial_deposit if plan else None,
                'installment_total_paid': plan.total_paid if plan else None,
                'installment_remaining_amount': plan.remaining_amount if plan else None,
                'installment_progress_percent': plan.progress_percent if plan else None,
            }
        else:
            stats = {
                'total_energy': meter.total_energy_consumed,
                'total_time': meter.total_time_used,
                'credit_balance': meter.credit_balance,
                'status': meter.status,
                'is_online': is_online,
                'last_payment': last_payment.created_at if last_payment else None,
                'total_payments': total_payments,
            }
        
        serializer = MeterStatsSerializer(stats)
        return Response(serializer.data)


class MeterEventListView(generics.ListAPIView):
    serializer_class = MeterEventSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrAdmin]
    
    def get_queryset(self):
        meter_id = self.kwargs.get('meter_id')
        meter = get_object_or_404(Meter, pk=meter_id)
        
        # Check permissions
        if self.request.user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != self.request.user:
            return MeterEvent.objects.none()
        
        return MeterEvent.objects.filter(meter=meter)


class MeterTokenBalanceListView(generics.ListAPIView):
    serializer_class = MeterTokenBalanceSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrAdmin]

    def get_queryset(self):
        meter_id = self.kwargs.get('meter_id')
        meter = get_object_or_404(Meter, pk=meter_id)

        if self.request.user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != self.request.user:
            return MeterTokenBalance.objects.none()

        queryset = MeterTokenBalance.objects.filter(meter=meter)

        source = self.request.query_params.get('source')
        if source:
            queryset = queryset.filter(source=source.upper())

        entry_type = self.request.query_params.get('entry_type')
        if entry_type:
            queryset = queryset.filter(entry_type=entry_type.upper())

        return queryset.select_related('meter', 'token', 'telemetry')


class MeterAlertListView(generics.ListAPIView):
    serializer_class = MeterAlertSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        
        if user.role in ['ADMIN', 'TECHNICIAN']:
            queryset = MeterAlert.objects.all()
        else:
            queryset = MeterAlert.objects.filter(meter__user=user)
        
        # Filter by resolved status
        is_resolved = self.request.query_params.get('resolved')
        if is_resolved is not None:
            queryset = queryset.filter(is_resolved=is_resolved.lower() == 'true')
        
        return queryset.select_related('meter', 'meter__user')


class MeterAlertDetailView(generics.RetrieveUpdateAPIView):
    queryset = MeterAlert.objects.all()
    serializer_class = MeterAlertSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrAdmin]


class MeterAlertAcknowledgeView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrAdmin]
    
    def post(self, request, pk):
        alert = get_object_or_404(MeterAlert, pk=pk)
        
        # Check permissions
        if request.user.role not in ['ADMIN', 'TECHNICIAN'] and alert.meter.user != request.user:
            return Response(
                {'error': 'You do not have permission to acknowledge this alert'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        alert.acknowledge()
        
        return Response({
            'message': 'Alert acknowledged successfully',
            'alert': MeterAlertSerializer(alert).data
        })


class MeterAlertResolveView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsTechnician]
    
    def post(self, request, pk):
        alert = get_object_or_404(MeterAlert, pk=pk)
        alert.resolve()
        
        return Response({
            'message': 'Alert resolved successfully',
            'alert': MeterAlertSerializer(alert).data
        })


class MeterLoadControlView(APIView):
    """Remote load control with MQTT and audit logging"""
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request, pk):
        meter = get_object_or_404(Meter, pk=pk)
        
        # Check permissions - owner or admin/technician
        if request.user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != request.user:
            return Response(
                {'error': 'Not authorized'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        action = request.data.get('action', '').upper()
        reason = request.data.get('reason', '')
        
        if action not in ['ON', 'OFF']:
            return Response(
                {'error': 'Invalid action. Use "ON" or "OFF"'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            # Use LoadControlService to send command via MQTT
            audit_log = LoadControlService.send_load_command(
                meter=meter,
                action=action,
                user=request.user,
                reason=reason
            )
            
            serializer = LoadSwitchAuditLogSerializer(audit_log)
            return Response(serializer.data, status=status.HTTP_200_OK)
        
        except Exception as e:
            logger.error(f"Load control error: {str(e)}")
            return Response(
                {'error': f'Failed to control load: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class LoadControlOnView(APIView):
    """Switch load ON"""
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request, meter_id):
        meter = get_object_or_404(Meter, pk=meter_id)
        
        # Check permissions
        if request.user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != request.user:
            return Response(
                {'error': 'Not authorized'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        reason = request.data.get('reason', '')
        
        try:
            audit_log = LoadControlService.send_load_command(
                meter=meter,
                action='ON',
                user=request.user,
                reason=reason
            )
            serializer = LoadSwitchAuditLogSerializer(audit_log)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            logger.error(f"Load control ON error: {str(e)}")
            return Response(
                {'error': f'Failed to switch load ON: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class LoadControlOffView(APIView):
    """Switch load OFF"""
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request, meter_id):
        meter = get_object_or_404(Meter, pk=meter_id)
        
        # Check permissions
        if request.user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != request.user:
            return Response(
                {'error': 'Not authorized'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        reason = request.data.get('reason', '')
        
        try:
            audit_log = LoadControlService.send_load_command(
                meter=meter,
                action='OFF',
                user=request.user,
                reason=reason
            )
            serializer = LoadSwitchAuditLogSerializer(audit_log)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            logger.error(f"Load control OFF error: {str(e)}")
            return Response(
                {'error': f'Failed to switch load OFF: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class LoadSwitchHistoryView(generics.ListAPIView):
    """Get load switch history for a meter"""
    serializer_class = LoadSwitchAuditLogSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        meter_id = self.kwargs.get('meter_id')
        meter = get_object_or_404(Meter, pk=meter_id)
        
        # Check permissions
        user = self.request.user
        if user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != user:
            return LoadSwitchAuditLog.objects.none()
        
        return LoadSwitchAuditLog.objects.filter(meter=meter).select_related('triggered_by')


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def meter_search(request):
    """Search meters by serial number or user"""
    query = request.query_params.get('q', '')
    user = request.user
    
    if user.role in ['ADMIN', 'TECHNICIAN']:
        meters = Meter.objects.filter(
            Q(serial_number__icontains=query) |
            Q(user__email__icontains=query) |
            Q(user__first_name__icontains=query) |
            Q(user__last_name__icontains=query)
        ).select_related('user')
    else:
        meters = Meter.objects.filter(
            user=user
        ).filter(serial_number__icontains=query)
    
    serializer = MeterSerializer(meters, many=True)
    return Response(serializer.data)