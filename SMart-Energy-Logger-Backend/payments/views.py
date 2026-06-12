from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from django.db.models import Sum, Count, Avg
from django.utils import timezone
from django.conf import settings
from datetime import datetime
from decimal import Decimal, ROUND_DOWN
from .models import Payment, CreditTransaction, InstallmentPlan
from .serializers import (
    PaymentSerializer, PaymentInitiateSerializer,
    CreditTransactionSerializer, PaymentStatsSerializer,
    InstallmentPlanSerializer, InstallmentPlanCreateUpdateSerializer,
    InstallmentPaymentInitiateSerializer, PaymentQuoteSerializer
)
from .mpesa_integration import initiate_mpesa_payment, query_mpesa_payment
from meters.models import Meter
from tokens.models import EnergyToken
from tokens.generator import generate_openpaygo_token
from telemetry.mqtt_client import mqtt_client
from users.permissions import IsOwnerOrAdmin, IsAdmin
from utils.notifications import send_payment_confirmation
import logging

logger = logging.getLogger(__name__)


def _extract_callback_metadata(stk_callback):
    metadata_items = stk_callback.get('CallbackMetadata', {}).get('Item', [])
    metadata_map = {}

    for item in metadata_items:
        name = item.get('Name')
        if name:
            metadata_map[name] = item.get('Value')

    return metadata_map


def _parse_mpesa_transaction_date(raw_value):
    if not raw_value:
        return None

    try:
        parsed = datetime.strptime(str(raw_value), '%Y%m%d%H%M%S')
        return timezone.make_aware(parsed, timezone.get_current_timezone())
    except ValueError:
        return None


def _is_multiple(amount, step):
    amount_cents = int(round(float(amount) * 100))
    step_cents = int(round(float(step) * 100))
    if step_cents <= 0:
        return True
    return amount_cents % step_cents == 0


def _build_purchase_preview(meter, amount):
    amount = Decimal(str(amount)).quantize(Decimal('0.01'), rounding=ROUND_DOWN)
    token_type = 'TIME' if meter.billing_mode == 'TIME' else 'ENERGY'

    preview = {
        'meter_id': str(meter.id),
        'meter_serial': meter.serial_number,
        'billing_mode': meter.billing_mode,
        'amount': float(amount),
        'token_type': token_type,
    }

    if token_type == 'TIME':
        rate_per_hour = Decimal(str(meter.time_rate or 0))
        preview['rate_per_hour'] = float(rate_per_hour)
        if rate_per_hour > 0:
            estimated_minutes = ((amount / rate_per_hour) * Decimal('60')).quantize(
                Decimal('0.01'),
                rounding=ROUND_DOWN,
            )
            preview['estimated_time_minutes'] = float(estimated_minutes)
            preview['estimated_time_hours'] = float((estimated_minutes / Decimal('60')).quantize(Decimal('0.01'), rounding=ROUND_DOWN))
        else:
            preview['estimated_time_minutes'] = 0.0
            preview['estimated_time_hours'] = 0.0
    else:
        rate_per_kwh = Decimal(str(meter.energy_rate or 0))
        preview['rate_per_kwh'] = float(rate_per_kwh)
        if rate_per_kwh > 0:
            estimated_kwh = (amount / rate_per_kwh).quantize(Decimal('0.0001'), rounding=ROUND_DOWN)
            preview['estimated_energy_kwh'] = float(estimated_kwh)
        else:
            preview['estimated_energy_kwh'] = 0.0

    return preview


def _validate_amount_for_meter_mode(meter, amount):
    if meter.billing_mode == 'INSTALLMENT':
        return False, 'Installment meters do not accept token/time prepaid payments.'

    if meter.billing_mode == 'TIME':
        min_amount = settings.TOKEN_TIME_PRICE
        if float(amount) < float(min_amount):
            return (
                False,
                f"Minimum time-based payment is KES {min_amount:.0f} "
                f"for {settings.TOKEN_TIME_MINUTES} minutes"
            )

        if not _is_multiple(amount, settings.TOKEN_TIME_PRICE):
            return (
                False,
                f"Time-based payments must be in KES {settings.TOKEN_TIME_PRICE:.0f} increments"
            )

        return True, None

    min_amount = settings.TOKEN_ENERGY_PRICE
    if float(amount) < float(min_amount):
        return False, f"Minimum energy token payment is KES {min_amount:.0f}"

    if not _is_multiple(amount, settings.TOKEN_ENERGY_PRICE):
        return False, f"Energy token payments must be in KES {settings.TOKEN_ENERGY_PRICE:.0f} increments"

    return True, None


def _publish_payment_to_mqtt(payment, token):
    topic_template = getattr(settings, 'MQTT_CONTROL_TOPIC_TEMPLATE', None)
    if not topic_template:
        return False

    topic = topic_template.replace('{serial_number}', payment.meter.serial_number)
    payload = {
        'command': 'payment_credit_applied',
        'payment_id': str(payment.id),
        'payment_reference': payment.reference_number,
        'meter_id': str(payment.meter.id),
        'meter_serial': payment.meter.serial_number,
        'billing_mode': payment.meter.billing_mode,
        'amount_paid': float(payment.amount),
        'token_code': token.token_code,
        'token_type': token.token_type,
        'token_value': float(token.value),
        'completed_at': payment.completed_at.isoformat() if payment.completed_at else timezone.now().isoformat(),
        'purchase_preview': _build_purchase_preview(payment.meter, payment.amount),
    }
    return mqtt_client.publish(topic, payload)


def _publish_token_to_dclogger_topic(payment, token):
    """Publish token information to DClogger/token MQTT topic"""
    topic = 'DClogger/token'
    
    # Prepare payload based on token type
    if token.token_type == 'TIME':
        payload = {
            'meter_serial': payment.meter.serial_number,
            'meter_id': str(payment.meter.id),
            'token_code': token.token_code,
            'token_type': 'TIME',
            'time_bought_minutes': float(token.value),
            'amount_paid': float(payment.amount),
            'payment_id': str(payment.id),
            'payment_reference': payment.reference_number,
            'timestamp': timezone.now().isoformat(),
        }
    else:  # ENERGY type
        payload = {
            'meter_serial': payment.meter.serial_number,
            'meter_id': str(payment.meter.id),
            'token_code': token.token_code,
            'token_type': 'ENERGY',
            'energy_bought_kwh': float(token.value),
            'amount_paid': float(payment.amount),
            'payment_id': str(payment.id),
            'payment_reference': payment.reference_number,
            'timestamp': timezone.now().isoformat(),
        }
    
    try:
        result = mqtt_client.publish(topic, payload)
        if result:
            logger.info(f"Token published to {topic} for meter {payment.meter.serial_number}")
        else:
            logger.warning(f"Failed to publish token to {topic} for meter {payment.meter.serial_number}")
        return result
    except Exception as e:
        logger.error(f"Error publishing token to {topic}: {str(e)}")
        return False


def _generate_and_apply_payment_token(payment):
    generated_by = f"payment:{payment.id}"

    existing_token = EnergyToken.objects.filter(
        meter=payment.meter,
        generated_by=generated_by,
    ).order_by('-generated_at').first()

    if existing_token:
        if existing_token.status != 'APPLIED':
            if not existing_token.apply_token():
                raise ValueError('Failed to apply existing payment token')
        return existing_token

    token_code = generate_openpaygo_token(
        serial_number=payment.meter.serial_number,
        value=float(payment.amount),
        token_type='TIME' if payment.meter.billing_mode == 'TIME' else 'ENERGY'
    )

    token = EnergyToken.objects.create(
        meter=payment.meter,
        token_code=token_code,
        token_type='TIME' if payment.meter.billing_mode == 'TIME' else 'ENERGY',
        value=payment.amount,
        generated_by=generated_by,
    )

    if not token.apply_token():
        raise ValueError('Failed to apply generated payment token')

    return token


def _ensure_credit_transaction(payment):
    existing = CreditTransaction.objects.filter(
        payment=payment,
        transaction_type='PURCHASE',
    ).exists()

    if existing:
        return

    CreditTransaction.objects.create(
        meter=payment.meter,
        payment=payment,
        transaction_type='PURCHASE',
        amount=payment.amount,
        balance_before=payment.meter.credit_balance - payment.amount,
        balance_after=payment.meter.credit_balance,
        description='Credit purchase via M-Pesa (auto token applied)'
    )


def _complete_payment_and_load_token(payment):
    was_completed = payment.status == 'COMPLETED'

    if not was_completed:
        payment.mark_as_completed()

    token = _generate_and_apply_payment_token(payment)
    _ensure_credit_transaction(payment)
    mqtt_published = False
    token_mqtt_published = False
    if not was_completed:
        mqtt_published = _publish_payment_to_mqtt(payment, token)
        if not mqtt_published:
            logger.warning(
                "Payment completed but MQTT publish failed for %s (%s)",
                payment.reference_number,
                payment.meter.serial_number,
            )
        
        # Publish token information to DClogger/token topic
        token_mqtt_published = _publish_token_to_dclogger_topic(payment, token)
        if not token_mqtt_published:
            logger.warning(
                "Payment completed but token MQTT publish to DClogger/token failed for %s (%s)",
                payment.reference_number,
                payment.meter.serial_number,
            )

    return token, not was_completed, mqtt_published


def _complete_installment_payment(payment):
    was_completed = payment.status == 'COMPLETED'
    if not was_completed:
        payment.mark_as_completed()

    if payment.installment_plan:
        payment.installment_plan.refresh_status()

    return None, not was_completed, False


def _complete_payment_by_purpose(payment):
    if payment.purpose == 'INSTALLMENT':
        return _complete_installment_payment(payment)
    return _complete_payment_and_load_token(payment)


class PaymentQuoteView(APIView):
    """
    Preview what a user is buying for a given amount.
    TIME meters -> estimated time
    ENERGY meters -> estimated energy (kWh equivalent)
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = PaymentQuoteSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        meter = get_object_or_404(Meter, pk=serializer.validated_data['meter_id'])
        amount = serializer.validated_data['amount']

        if request.user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != request.user:
            return Response(
                {'error': 'You do not have permission to preview payment for this meter'},
                status=status.HTTP_403_FORBIDDEN
            )

        is_valid_amount, amount_error = _validate_amount_for_meter_mode(meter, amount)
        if not is_valid_amount:
            return Response({'error': amount_error}, status=status.HTTP_400_BAD_REQUEST)

        return Response({
            'message': 'Payment quote generated successfully',
            'quote': _build_purchase_preview(meter, amount),
        }, status=status.HTTP_200_OK)


class PaymentListView(generics.ListAPIView):
    serializer_class = PaymentSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        
        if user.role in ['ADMIN', 'TECHNICIAN']:
            return Payment.objects.all().select_related('user', 'meter')
        
        return Payment.objects.filter(user=user).select_related('meter')


class PaymentDetailView(generics.RetrieveAPIView):
    queryset = Payment.objects.all()
    serializer_class = PaymentSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrAdmin]


class PaymentInitiateView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request):
        serializer = PaymentInitiateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        meter_id = serializer.validated_data['meter_id']
        amount = serializer.validated_data['amount']
        phone_number = serializer.validated_data['phone_number']
        
        # Get meter and verify ownership
        meter = get_object_or_404(Meter, pk=meter_id)

        if meter.billing_mode == 'INSTALLMENT':
            return Response(
                {'error': 'This meter uses installment payments. Use /api/payments/installments/initiate/ instead.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        
        if request.user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != request.user:
            return Response(
                {'error': 'You do not have permission to make payments for this meter'},
                status=status.HTTP_403_FORBIDDEN
            )

        is_valid_amount, amount_error = _validate_amount_for_meter_mode(meter, amount)
        if not is_valid_amount:
            return Response({'error': amount_error}, status=status.HTTP_400_BAD_REQUEST)
        
        # Create payment record
        payment = Payment.objects.create(
            user=request.user,
            meter=meter,
            amount=amount,
            payment_method='MPESA',
            purpose='TOKEN',
            mpesa_phone_number=phone_number,
            reference_number=Payment.generate_reference(),
            description=f'Credit purchase for meter {meter.serial_number}'
        )
        
        # Initiate M-Pesa payment
        try:
            result = initiate_mpesa_payment(
                phone_number=phone_number,
                amount=float(amount),
                reference=payment.reference_number
            )
            
            if result.get('success'):
                payment.mpesa_transaction_id = result.get('checkout_request_id')
                payment.mpesa_merchant_request_id = result.get('merchant_request_id', '')
                payment.save(update_fields=['mpesa_transaction_id', 'mpesa_merchant_request_id'])
                
                return Response({
                    'message': 'Payment initiated successfully. Please complete on your phone.',
                    'payment_id': str(payment.id),
                    'reference': payment.reference_number,
                    'checkout_request_id': result.get('checkout_request_id'),
                    'billing_mode': meter.billing_mode,
                    'quote': _build_purchase_preview(meter, amount),
                }, status=status.HTTP_201_CREATED)
            else:
                payment.mark_as_failed()
                return Response({
                    'error': 'Failed to initiate payment',
                    'details': result.get('error')
                }, status=status.HTTP_400_BAD_REQUEST)
        
        except Exception as e:
            logger.error(f"Payment initiation error: {str(e)}")
            payment.mark_as_failed()
            return Response({
                'error': 'Payment initiation failed'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class PaymentCallbackView(APIView):
    """M-Pesa callback endpoint"""
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        try:
            data = request.data
            logger.info(f"M-Pesa callback received: {data}")
            
            # Extract payment information from callback
            stk_callback = data.get('Body', {}).get('stkCallback', {})
            result_code = stk_callback.get('ResultCode')
            result_desc = stk_callback.get('ResultDesc', '')
            checkout_request_id = stk_callback.get('CheckoutRequestID')
            merchant_request_id = stk_callback.get('MerchantRequestID', '')
            
            if not checkout_request_id:
                logger.error("Missing CheckoutRequestID in callback")
                return Response({'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)
            
            # Find payment
            try:
                payment = Payment.objects.get(mpesa_transaction_id=checkout_request_id)
            except Payment.DoesNotExist:
                logger.error(f"Payment not found for CheckoutRequestID: {checkout_request_id}")
                return Response({'status': 'error'}, status=status.HTTP_404_NOT_FOUND)
            
            payment.mpesa_result_code = str(result_code) if result_code is not None else ''
            payment.mpesa_result_desc = result_desc or ''
            if merchant_request_id:
                payment.mpesa_merchant_request_id = merchant_request_id

            # Process callback
            if str(result_code) == '0':  # Success
                metadata = _extract_callback_metadata(stk_callback)
                receipt_number = metadata.get('MpesaReceiptNumber')
                transaction_date = _parse_mpesa_transaction_date(metadata.get('TransactionDate'))

                if receipt_number:
                    payment.mpesa_receipt_number = receipt_number
                if transaction_date:
                    payment.mpesa_transaction_date = transaction_date
                if metadata.get('PhoneNumber'):
                    payment.mpesa_phone_number = str(metadata.get('PhoneNumber'))

                payment.save(update_fields=[
                    'mpesa_result_code',
                    'mpesa_result_desc',
                    'mpesa_merchant_request_id',
                    'mpesa_receipt_number',
                    'mpesa_transaction_date',
                    'mpesa_phone_number',
                ])
                token, was_just_completed, mqtt_published = _complete_payment_by_purpose(payment)
                
                # Send confirmation notification
                if was_just_completed:
                    try:
                        send_payment_confirmation(payment.user, payment)
                    except Exception as e:
                        logger.error(f"Failed to send payment confirmation: {str(e)}")
                
                if payment.purpose == 'INSTALLMENT':
                    logger.info(f"Installment payment completed: {payment.reference_number}")
                else:
                    logger.info(
                        f"Payment completed: {payment.reference_number}, token auto-applied: {token.token_code}, mqtt_published={mqtt_published}"
                    )
            else:
                payment.save(update_fields=['mpesa_result_code', 'mpesa_result_desc', 'mpesa_merchant_request_id'])
                payment.mark_as_failed()
                logger.warning(f"Payment failed: {payment.reference_number}, ResultCode: {result_code}")
            
            return Response({'status': 'success'}, status=status.HTTP_200_OK)
        
        except Exception as e:
            logger.error(f"Error processing M-Pesa callback: {str(e)}")
            return Response({'status': 'error'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class CreditTransactionListView(generics.ListAPIView):
    serializer_class = CreditTransactionSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        meter_id = self.request.query_params.get('meter_id')
        
        if meter_id:
            meter = get_object_or_404(Meter, pk=meter_id)
            
            # Check permissions
            if user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != user:
                return CreditTransaction.objects.none()
            
            return CreditTransaction.objects.filter(meter=meter)
        
        # Show all transactions for admin/technician, only own for customers
        if user.role in ['ADMIN', 'TECHNICIAN']:
            return CreditTransaction.objects.all().select_related('meter', 'payment', 'created_by')
        
        return CreditTransaction.objects.filter(meter__user=user).select_related('meter', 'payment')


class PaymentStatsView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        user = request.user
        meter_id = request.query_params.get('meter_id')
        
        if meter_id:
            meter = get_object_or_404(Meter, pk=meter_id)
            
            # Check permissions
            if user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != user:
                return Response(
                    {'error': 'You do not have permission to view these statistics'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            payments = Payment.objects.filter(meter=meter, status='COMPLETED')
        else:
            if user.role in ['ADMIN', 'TECHNICIAN']:
                payments = Payment.objects.filter(status='COMPLETED')
            else:
                payments = Payment.objects.filter(user=user, status='COMPLETED')
        
        stats = payments.aggregate(
            total_payments=Sum('amount'),
            payment_count=Count('id'),
            average_payment=Avg('amount')
        )
        
        last_payment = payments.order_by('-completed_at').first()
        
        data = {
            'total_payments': stats['total_payments'] or 0,
            'payment_count': stats['payment_count'],
            'last_payment_date': last_payment.completed_at if last_payment else None,
            'average_payment': stats['average_payment'] or 0
        }
        
        serializer = PaymentStatsSerializer(data)
        return Response(serializer.data)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def check_payment_status(request):
    """Check payment status"""
    checkout_request_id = request.data.get('checkout_request_id')
    
    if not checkout_request_id:
        return Response(
            {'error': 'checkout_request_id is required'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    try:
        payment = Payment.objects.get(mpesa_transaction_id=checkout_request_id)
        
        # Check permissions
        if request.user.role not in ['ADMIN', 'TECHNICIAN'] and payment.user != request.user:
            return Response(
                {'error': 'You do not have permission to check this payment'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Query M-Pesa if still pending
        if payment.status == 'PENDING':
            result = query_mpesa_payment(checkout_request_id)
            if result.get('success'):
                payment.mpesa_result_code = str(result.get('result_code') or '')
                payment.mpesa_result_desc = result.get('result_desc') or ''
                payment.save(update_fields=['mpesa_result_code', 'mpesa_result_desc'])

                if str(result.get('result_code')) == '0':
                    _complete_payment_by_purpose(payment)
        
        serializer = PaymentSerializer(payment)
        return Response(serializer.data)
    
    except Payment.DoesNotExist:
        return Response(
            {'error': 'Payment not found'},
            status=status.HTTP_404_NOT_FOUND
        )


class InstallmentPlanListView(generics.ListAPIView):
    serializer_class = InstallmentPlanSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = InstallmentPlan.objects.all().select_related('meter', 'meter__user')

        if user.role not in ['ADMIN', 'TECHNICIAN']:
            queryset = queryset.filter(meter__user=user)

        status_filter = self.request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter.upper())

        return queryset


class InstallmentPlanUpsertView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAdmin]

    def post(self, request):
        serializer = InstallmentPlanCreateUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        meter = get_object_or_404(Meter, pk=serializer.validated_data['meter_id'])

        plan, _ = InstallmentPlan.objects.update_or_create(
            meter=meter,
            defaults={
                'total_cost': serializer.validated_data['total_cost'],
                'initial_deposit': serializer.validated_data['initial_deposit'],
                'term_days': serializer.validated_data['term_days'],
                'start_date': serializer.validated_data.get('start_date') or timezone.now().date(),
                'created_by': request.user,
                'status': 'ACTIVE',
                'completed_at': None,
            }
        )

        if meter.billing_mode != 'INSTALLMENT':
            meter.billing_mode = 'INSTALLMENT'
        meter.energy_rate = 0
        meter.time_rate = 0
        meter.credit_balance = 0
        meter.save(update_fields=['billing_mode', 'energy_rate', 'time_rate', 'credit_balance'])

        return Response({
            'message': 'Installment plan saved successfully',
            'plan': InstallmentPlanSerializer(plan).data,
        })


class InstallmentPlanDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, meter_id):
        meter = get_object_or_404(Meter, pk=meter_id)
        if request.user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != request.user:
            return Response({'error': 'You do not have permission to view this plan'}, status=status.HTTP_403_FORBIDDEN)

        plan = get_object_or_404(InstallmentPlan, meter=meter)
        return Response(InstallmentPlanSerializer(plan).data)


class InstallmentPaymentInitiateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = InstallmentPaymentInitiateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        meter = get_object_or_404(Meter, pk=serializer.validated_data['meter_id'])
        amount = serializer.validated_data['amount']
        phone_number = serializer.validated_data['phone_number']

        if request.user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != request.user:
            return Response(
                {'error': 'You do not have permission to make payments for this meter'},
                status=status.HTTP_403_FORBIDDEN,
            )

        if meter.billing_mode != 'INSTALLMENT':
            return Response(
                {'error': 'This meter is not installment-based'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        plan = get_object_or_404(InstallmentPlan, meter=meter)
        plan.refresh_status()

        if plan.status == 'COMPLETED':
            return Response(
                {'error': 'Installment plan is already fully paid. No more payments are required.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        remaining = plan.remaining_amount
        if amount > remaining:
            return Response(
                {'error': f'Amount exceeds remaining installment balance of KES {remaining}'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        paid_count = plan.installment_payments.filter(status='COMPLETED').count()
        if paid_count == 0 and amount < plan.initial_deposit:
            return Response(
                {'error': f'Initial deposit must be at least KES {plan.initial_deposit}'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        payment = Payment.objects.create(
            user=request.user,
            meter=meter,
            amount=amount,
            payment_method='MPESA',
            purpose='INSTALLMENT',
            installment_plan=plan,
            mpesa_phone_number=phone_number,
            reference_number=Payment.generate_reference(),
            description=f'Installment payment for meter {meter.serial_number}',
        )

        try:
            result = initiate_mpesa_payment(
                phone_number=phone_number,
                amount=float(amount),
                reference=payment.reference_number,
            )

            if result.get('success'):
                payment.mpesa_transaction_id = result.get('checkout_request_id')
                payment.mpesa_merchant_request_id = result.get('merchant_request_id', '')
                payment.save(update_fields=['mpesa_transaction_id', 'mpesa_merchant_request_id'])

                return Response({
                    'message': 'Installment payment initiated successfully. Complete it on your phone.',
                    'payment_id': str(payment.id),
                    'reference': payment.reference_number,
                    'checkout_request_id': result.get('checkout_request_id'),
                    'remaining_amount_before_payment': remaining,
                }, status=status.HTTP_201_CREATED)

            payment.mark_as_failed()
            return Response({'error': 'Failed to initiate installment payment', 'details': result.get('error')}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"Installment payment initiation error: {str(e)}")
            payment.mark_as_failed()
            return Response({'error': 'Installment payment initiation failed'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
