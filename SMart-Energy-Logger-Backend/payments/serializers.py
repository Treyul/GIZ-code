from rest_framework import serializers
from .models import Payment, CreditTransaction, InstallmentPlan


class PaymentSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)
    meter_serial = serializers.CharField(source='meter.serial_number', read_only=True)
    
    class Meta:
        model = Payment
        fields = '__all__'
        read_only_fields = (
            'id', 'reference_number', 'mpesa_transaction_id',
            'mpesa_merchant_request_id', 'mpesa_receipt_number',
            'mpesa_result_code', 'mpesa_result_desc', 'mpesa_transaction_date',
            'completed_at', 'created_at', 'updated_at'
        )


class PaymentInitiateSerializer(serializers.Serializer):
    meter_id = serializers.UUIDField()
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0.01)
    phone_number = serializers.CharField(max_length=15)
    
    def validate_amount(self, value):
        if value < 5:
            raise serializers.ValidationError("Minimum payment amount is KES 5")
        if value > 50000:
            raise serializers.ValidationError("Maximum payment amount is KES 50,000")
        return value
    
    def validate_phone_number(self, value):
        # Validate Kenyan phone number format
        import re
        pattern = r'^(254|\+254|0)?[17]\d{8}$'
        if not re.match(pattern, value):
            raise serializers.ValidationError("Invalid phone number format")
        
        # Normalize to 254XXXXXXXXX format
        if value.startswith('+'):
            value = value[1:]
        elif value.startswith('0'):
            value = '254' + value[1:]
        elif not value.startswith('254'):
            value = '254' + value
        
        return value


class PaymentQuoteSerializer(serializers.Serializer):
    meter_id = serializers.UUIDField()
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=1)

    def validate_amount(self, value):
        if value < 5:
            raise serializers.ValidationError("Minimum payment amount is KES 5")
        if value > 50000:
            raise serializers.ValidationError("Maximum payment amount is KES 50,000")
        return value


class CreditTransactionSerializer(serializers.ModelSerializer):
    meter_serial = serializers.CharField(source='meter.serial_number', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True, allow_null=True)
    
    class Meta:
        model = CreditTransaction
        fields = '__all__'
        read_only_fields = ('id', 'timestamp')


class PaymentStatsSerializer(serializers.Serializer):
    """Serializer for payment statistics"""
    total_payments = serializers.DecimalField(max_digits=15, decimal_places=2)
    payment_count = serializers.IntegerField()
    last_payment_date = serializers.DateTimeField(allow_null=True)
    average_payment = serializers.DecimalField(max_digits=10, decimal_places=2)


class InstallmentPlanSerializer(serializers.ModelSerializer):
    meter_serial = serializers.CharField(source='meter.serial_number', read_only=True)
    user_email = serializers.EmailField(source='meter.user.email', read_only=True)
    total_paid = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    remaining_amount = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    progress_percent = serializers.FloatField(read_only=True)

    class Meta:
        model = InstallmentPlan
        fields = '__all__'
        read_only_fields = ('id', 'status', 'completed_at', 'created_at', 'updated_at', 'created_by')


class InstallmentPlanCreateUpdateSerializer(serializers.Serializer):
    meter_id = serializers.UUIDField()
    total_cost = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=1)
    initial_deposit = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)
    term_days = serializers.IntegerField(min_value=1)
    start_date = serializers.DateField(required=False)

    def validate(self, attrs):
        total_cost = attrs.get('total_cost')
        initial_deposit = attrs.get('initial_deposit')
        if initial_deposit > total_cost:
            raise serializers.ValidationError({'initial_deposit': 'Initial deposit cannot exceed total cost'})
        return attrs


class InstallmentPaymentInitiateSerializer(serializers.Serializer):
    meter_id = serializers.UUIDField()
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=1)
    phone_number = serializers.CharField(max_length=15)

    def validate_phone_number(self, value):
        import re
        pattern = r'^(254|\+254|0)?[17]\d{8}$'
        if not re.match(pattern, value):
            raise serializers.ValidationError('Invalid phone number format')

        if value.startswith('+'):
            value = value[1:]
        elif value.startswith('0'):
            value = '254' + value[1:]
        elif not value.startswith('254'):
            value = '254' + value

        return value
