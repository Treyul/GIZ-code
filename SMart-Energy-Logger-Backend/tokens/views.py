from decimal import Decimal, ROUND_DOWN
from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from django.conf import settings
from django.db.models import Sum
from .models import EnergyToken
from .serializers import (
    EnergyTokenSerializer, TokenGenerateSerializer, TokenApplySerializer
)
from .generator import generate_openpaygo_token
from meters.models import Meter, MeterTokenBalance
from users.permissions import IsOwnerOrAdmin, IsTechnician
from telemetry.mqtt_client import mqtt_client
import logging

logger = logging.getLogger(__name__)


def _is_multiple(amount, step):
    amount_cents = int(round(float(amount) * 100))
    step_cents = int(round(float(step) * 100))
    if step_cents <= 0:
        return True
    return amount_cents % step_cents == 0


def _is_valid_token_amount(value):
    minimum_unit = Decimal(str(settings.TOKEN_MINIMUM_UNIT or 0.1))
    if minimum_unit <= 0:
        return True
    value = Decimal(str(value))
    return (value % minimum_unit) == 0


def _build_token_quote(meter, amount, token_type):
    amount = Decimal(str(amount)).quantize(Decimal('0.0001'), rounding=ROUND_DOWN)
    result = {
        'meter_id': str(meter.id),
        'meter_serial': meter.serial_number,
        'amount': float(amount),
        'token_type': token_type,
        'minimum_unit': float(settings.TOKEN_MINIMUM_UNIT),
        'minimum_price': float(settings.TOKEN_TIME_PRICE if token_type == 'TIME' else settings.TOKEN_ENERGY_PRICE),
    }

    if token_type == 'TIME':
        rate = Decimal(str(meter.time_rate or 0))
        if rate > 0:
            estimated_minutes = (amount / rate) * Decimal('60')
            result['estimated_time_minutes'] = float(estimated_minutes.quantize(Decimal('0.01'), rounding=ROUND_DOWN))
        else:
            result['estimated_time_minutes'] = 0.0
    else:
        rate = Decimal(str(meter.energy_rate or 0))
        if rate > 0:
            estimated_kwh = amount / rate
            result['estimated_energy_kwh'] = float(estimated_kwh.quantize(Decimal('0.0001'), rounding=ROUND_DOWN))
        else:
            result['estimated_energy_kwh'] = 0.0

    return result


def _publish_token_to_device(meter, token):
    topic_template = getattr(settings, 'MQTT_CONTROL_TOPIC_TEMPLATE', None)
    if not topic_template:
        return False
    topic = topic_template.replace('{serial_number}', meter.serial_number)
    payload = {
        'command': 'publish_token',
        'token_code': token.token_code,
        'token_type': token.token_type,
        'value': float(token.value),
        'generated_at': token.generated_at.isoformat(),
    }
    return mqtt_client.publish(topic, payload)


def _create_token(meter, value, token_type, generated_by):
    token_code = generate_openpaygo_token(
        serial_number=meter.serial_number,
        value=float(value),
        token_type=token_type
    )

    token = EnergyToken.objects.create(
        meter=meter,
        token_code=token_code,
        token_type=token_type,
        value=value,
        generated_by=generated_by
    )

    logger.info(f"Token generated: {token_code} for meter {meter.serial_number}")
    return token


class TokenListView(generics.ListAPIView):
    serializer_class = EnergyTokenSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        meter_id = self.request.query_params.get('meter_id')
        
        if meter_id:
            meter = get_object_or_404(Meter, pk=meter_id)
            
            # Check permissions
            if user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != user:
                return EnergyToken.objects.none()
            
            return EnergyToken.objects.filter(meter=meter)
        
        # Show all tokens for admin/technician, only own for customers
        if user.role in ['ADMIN', 'TECHNICIAN']:
            return EnergyToken.objects.all().select_related('meter')
        
        return EnergyToken.objects.filter(meter__user=user).select_related('meter')


class TokenGenerateView(APIView):
    """Generate new token for a meter"""
    permission_classes = [permissions.IsAuthenticated, IsTechnician]
    
    def post(self, request):
        serializer = TokenGenerateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        meter_id = serializer.validated_data['meter_id']
        value = serializer.validated_data['value']
        token_type = serializer.validated_data['token_type']

        if token_type == 'TIME':
            if float(value) < float(settings.TOKEN_TIME_PRICE):
                return Response(
                    {
                        'error': (
                            f"Minimum time-based token is KES {settings.TOKEN_TIME_PRICE:.0f} "
                            f"for {settings.TOKEN_TIME_MINUTES} minutes"
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
        else:
            if float(value) < float(settings.TOKEN_ENERGY_PRICE):
                return Response(
                    {'error': f"Minimum energy token value is KES {settings.TOKEN_ENERGY_PRICE:.0f}"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if not _is_valid_token_amount(value):
            return Response(
                {'error': f"Token value must be a multiple of {settings.TOKEN_MINIMUM_UNIT}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        meter = get_object_or_404(Meter, pk=meter_id)

        if token_type == 'TIME':
            if not meter.time_rate or meter.time_rate <= 0:
                return Response(
                    {'error': 'Time rate not configured for this meter. Please contact administrator.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        else:
            if not meter.energy_rate or meter.energy_rate <= 0:
                return Response(
                    {'error': 'Energy rate not configured for this meter. Please contact administrator.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if meter.billing_mode == 'INSTALLMENT':
            return Response(
                {'error': 'Installment-based meters do not use tokens.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        
        # Generate token code using OpenPAYGo algorithm with encrypted metadata
        token_data = generate_openpaygo_token(
            serial_number=meter.serial_number,
            value=float(value),
            token_type=token_type
        )
        
        # Create token record with encrypted metadata
        token = EnergyToken.objects.create(
            meter=meter,
            token_code=token_data['token_code'],
            token_type=token_type,
            value=value,
            generated_by=request.user.email
        )
        
        # Store encrypted data in metadata
        token.metadata = {
            'encrypted_data': token_data['encrypted_data'],
            'checksum': token_data['checksum'],
        }
        token.save(update_fields=['metadata'])
        
        logger.info(f"Token generated: {token_data['token_code']} for meter {meter.serial_number}")
        
        return Response({
            'message': 'Token generated successfully',
            'token': EnergyTokenSerializer(token).data
        }, status=status.HTTP_201_CREATED)


class TokenPublishView(APIView):
    """Generate and optionally publish token to device control channel."""
    permission_classes = [permissions.IsAuthenticated, IsTechnician]

    def post(self, request):
        serializer = TokenGenerateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        meter = get_object_or_404(Meter, pk=serializer.validated_data['meter_id'])
        value = serializer.validated_data['value']
        token_type = serializer.validated_data['token_type']

        if token_type == 'TIME':
            if float(value) < float(settings.TOKEN_TIME_PRICE):
                return Response(
                    {
                        'error': (
                            f"Minimum time-based token is KES {settings.TOKEN_TIME_PRICE:.0f} "
                            f"for {settings.TOKEN_TIME_MINUTES} minutes"
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if not meter.time_rate or meter.time_rate <= 0:
                return Response(
                    {'error': 'Time rate not configured for this meter. Please contact administrator.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        else:
            if float(value) < float(settings.TOKEN_ENERGY_PRICE):
                return Response(
                    {'error': f"Minimum energy token value is KES {settings.TOKEN_ENERGY_PRICE:.0f}"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if not meter.energy_rate or meter.energy_rate <= 0:
                return Response(
                    {'error': 'Energy rate not configured for this meter. Please contact administrator.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if not _is_valid_token_amount(value):
            return Response(
                {'error': f"Token value must be a multiple of {settings.TOKEN_MINIMUM_UNIT}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if meter.billing_mode == 'INSTALLMENT':
            return Response(
                {'error': 'Installment-based meters do not use tokens.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        token = _create_token(meter, value, token_type, request.user.email)
        published = _publish_token_to_device(meter, token)

        return Response({
            'message': 'Token generated successfully',
            'published': published,
            'token': EnergyTokenSerializer(token).data
        }, status=status.HTTP_201_CREATED)


class TokenQuoteView(APIView):
    """Quote estimated token output for a meter and amount."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = TokenGenerateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        meter = get_object_or_404(Meter, pk=serializer.validated_data['meter_id'])
        value = serializer.validated_data['value']
        token_type = serializer.validated_data['token_type']

        if token_type == 'TIME':
            if float(value) < float(settings.TOKEN_TIME_PRICE):
                return Response(
                    {
                        'error': (
                            f"Minimum time-based token is KES {settings.TOKEN_TIME_PRICE:.0f} "
                            f"for {settings.TOKEN_TIME_MINUTES} minutes"
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if not meter.time_rate or meter.time_rate <= 0:
                return Response(
                    {'error': 'Time rate not configured for this meter. Please contact administrator.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        else:
            if float(value) < float(settings.TOKEN_ENERGY_PRICE):
                return Response(
                    {'error': f"Minimum energy token value is KES {settings.TOKEN_ENERGY_PRICE:.0f}"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if not meter.energy_rate or meter.energy_rate <= 0:
                return Response(
                    {'error': 'Energy rate not configured for this meter. Please contact administrator.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if not _is_valid_token_amount(value):
            return Response(
                {'error': f"Token value must be a multiple of {settings.TOKEN_MINIMUM_UNIT}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if meter.billing_mode == 'INSTALLMENT':
            return Response(
                {'error': 'Installment-based meters do not use tokens.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        quote = _build_token_quote(meter, value, token_type)
        return Response(quote, status=status.HTTP_200_OK)


class TokenApplyView(APIView):
    """Deprecated manual token apply endpoint."""
    permission_classes = [permissions.AllowAny]  # Devices need to access this
    
    def post(self, request):
        return Response(
            {
                'success': False,
                'error': 'Manual token application has been disabled. Tokens are now auto-generated and auto-applied after successful payment.'
            },
            status=status.HTTP_410_GONE,
        )


class TokenVerifyView(APIView):
    """Verify if a token is valid without applying it"""
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        token_code = request.data.get('token_code')
        serial_number = request.data.get('serial_number')
        
        if not token_code or not serial_number:
            return Response({
                'error': 'token_code and serial_number are required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Verify token using OpenPAYGo algorithm
        from .generator import verify_openpaygo_token
        
        is_valid, value, token_type = verify_openpaygo_token(
            token_code=token_code,
            serial_number=serial_number
        )
        
        if is_valid:
            return Response({
                'valid': True,
                'value': value,
                'token_type': token_type
            })
        else:
            return Response({
                'valid': False
            })


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated, IsOwnerOrAdmin])
def token_history(request, meter_id):
    """Get token history for a meter"""
    meter = get_object_or_404(Meter, pk=meter_id)
    
    # Check permissions
    if request.user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != request.user:
        return Response(
            {'error': 'You do not have permission to view this data'},
            status=status.HTTP_403_FORBIDDEN
        )
    
    tokens = EnergyToken.objects.filter(meter=meter).order_by('-generated_at')
    
    # Filter by status
    status_filter = request.query_params.get('status')
    if status_filter:
        tokens = tokens.filter(status=status_filter.upper())
    
    serializer = EnergyTokenSerializer(tokens, many=True)
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated, IsOwnerOrAdmin])
def token_balance(request, meter_id):
    """Get token balance summary for a meter"""
    meter = get_object_or_404(Meter, pk=meter_id)
    
    if request.user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != request.user:
        return Response(
            {'error': 'You do not have permission to view this data'},
            status=status.HTTP_403_FORBIDDEN
        )
    
    credit_total = MeterTokenBalance.objects.filter(meter=meter, entry_type='CREDIT').aggregate(total=Sum('amount'))['total'] or 0
    debit_total = MeterTokenBalance.objects.filter(meter=meter, entry_type='DEBIT').aggregate(total=Sum('amount'))['total'] or 0

    return Response({
        'meter_id': str(meter.id),
        'meter_serial': meter.serial_number,
        'credit_balance': float(meter.credit_balance),
        'total_credited': float(credit_total),
        'total_debited': float(debit_total),
        'calculated_balance': float((credit_total or 0) - (debit_total or 0)),
    })