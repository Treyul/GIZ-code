from rest_framework import serializers
from django.utils import timezone
from .models import Meter, MeterEvent, MeterAlert, MeterTokenBalance
from users.models import User
from users.serializers import UserProfileSerializer


class MeterSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)
    user_email = serializers.EmailField(source='user.email', read_only=True)
    user_phone = serializers.CharField(source='user.phone_number', read_only=True)
    is_online = serializers.SerializerMethodField()
    installment_status = serializers.CharField(source='installment_plan.status', read_only=True)
    installment_total_cost = serializers.DecimalField(source='installment_plan.total_cost', max_digits=12, decimal_places=2, read_only=True)
    installment_initial_deposit = serializers.DecimalField(source='installment_plan.initial_deposit', max_digits=12, decimal_places=2, read_only=True)
    installment_term_days = serializers.IntegerField(source='installment_plan.term_days', read_only=True)
    installment_total_paid = serializers.DecimalField(source='installment_plan.total_paid', max_digits=12, decimal_places=2, read_only=True)
    installment_remaining_amount = serializers.DecimalField(source='installment_plan.remaining_amount', max_digits=12, decimal_places=2, read_only=True)
    installment_progress_percent = serializers.FloatField(source='installment_plan.progress_percent', read_only=True)
    
    class Meta:
        model = Meter
        fields = '__all__'
        read_only_fields = (
            'id', 'total_energy_consumed', 'total_time_used',
            'is_connected', 'last_seen', 'created_at', 'updated_at'
        )
    
    def get_is_online(self, obj):
        """Check if device is online (last seen within 5 minutes)"""
        if not obj.last_seen:
            return False
        from django.utils import timezone
        return (timezone.now() - obj.last_seen).total_seconds() < 300

    def to_representation(self, instance):
        data = super().to_representation(instance)

        if instance.billing_mode == 'INSTALLMENT':
            # Installment meters are ownership plans, not prepaid credit meters.
            data['energy_rate'] = None
            data['time_rate'] = None
            data['credit_balance'] = None
            data['total_energy_consumed'] = None
            data['total_time_used'] = None

        return data


class MeterCreateSerializer(serializers.ModelSerializer):
    owner_name = serializers.CharField(write_only=True, required=False, allow_blank=False)
    total_cost = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True)
    initial_deposit = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True)
    term_days = serializers.IntegerField(required=False, allow_null=True)
    start_date = serializers.DateField(required=False, allow_null=True)

    class Meta:
        model = Meter
        fields = (
            'serial_number', 'user', 'owner_name', 'billing_mode', 'energy_rate', 'time_rate',
            'device_model',
            'total_cost', 'initial_deposit', 'term_days', 'start_date'
        )

    def _resolve_user(self, attrs):
        if attrs.get('user'):
            return attrs['user']

        owner_name = attrs.pop('owner_name', None)
        if not owner_name:
            raise serializers.ValidationError({'user': 'Either user or owner_name is required.'})

        owner_name = owner_name.strip()
        candidates = User.objects.filter(email__iexact=owner_name)

        if ' ' in owner_name:
            first_name, last_name = owner_name.split(' ', 1)
            candidates = candidates | User.objects.filter(first_name__iexact=first_name, last_name__iexact=last_name)
        else:
            candidates = candidates | User.objects.filter(first_name__iexact=owner_name) | User.objects.filter(last_name__iexact=owner_name)

        candidates = candidates.distinct()
        if candidates.count() == 1:
            attrs['user'] = candidates.first()
            return attrs['user']

        if candidates.count() > 1:
            raise serializers.ValidationError({'owner_name': 'Multiple users match this name. Please use the user id.'})

        raise serializers.ValidationError({'owner_name': 'No user matches this name.'})

    def validate(self, attrs):
        billing_mode = attrs.get('billing_mode', 'ENERGY')

        self._resolve_user(attrs)

        if billing_mode == 'INSTALLMENT':
            missing_fields = []
            for field in ('total_cost', 'initial_deposit', 'term_days'):
                if attrs.get(field) in (None, ''):
                    missing_fields.append(field)

            if missing_fields:
                raise serializers.ValidationError({
                    field: 'This field is required for installment meters.'
                    for field in missing_fields
                })

            if attrs['initial_deposit'] > attrs['total_cost']:
                raise serializers.ValidationError({
                    'initial_deposit': 'Initial deposit cannot exceed total cost.'
                })

        return attrs

    def create(self, validated_data):
        total_cost = validated_data.pop('total_cost', None)
        initial_deposit = validated_data.pop('initial_deposit', None)
        term_days = validated_data.pop('term_days', None)
        start_date = validated_data.pop('start_date', None)
        validated_data.pop('owner_name', None)

        meter = super().create(validated_data)

        if meter.billing_mode == 'INSTALLMENT':
            from payments.models import InstallmentPlan

            request = self.context.get('request')
            created_by = getattr(request, 'user', None) if request else None

            InstallmentPlan.objects.create(
                meter=meter,
                total_cost=total_cost,
                initial_deposit=initial_deposit,
                term_days=term_days,
                start_date=start_date or timezone.now().date(),
                created_by=created_by if getattr(created_by, 'is_authenticated', False) else None,
            )

            meter.energy_rate = 0
            meter.time_rate = 0
            meter.credit_balance = 0
            meter.save(update_fields=['energy_rate', 'time_rate', 'credit_balance'])

        return meter


class MeterUpdateSerializer(serializers.ModelSerializer):
    owner_name = serializers.CharField(write_only=True, required=False, allow_blank=False)

    class Meta:
        model = Meter
        fields = (
            'user', 'owner_name', 'billing_mode', 'energy_rate', 'time_rate', 'status',
            'gps_latitude', 'gps_longitude'
        )

    def validate(self, attrs):
        if attrs.get('user'):
            attrs.pop('owner_name', None)
            return attrs

        owner_name = attrs.pop('owner_name', None)
        if not owner_name:
            return attrs

        owner_name = owner_name.strip()
        candidates = User.objects.filter(email__iexact=owner_name)

        if ' ' in owner_name:
            first_name, last_name = owner_name.split(' ', 1)
            candidates = candidates | User.objects.filter(first_name__iexact=first_name, last_name__iexact=last_name)
        else:
            candidates = candidates | User.objects.filter(first_name__iexact=owner_name) | User.objects.filter(last_name__iexact=owner_name)

        candidates = candidates.distinct()
        if candidates.count() == 1:
            attrs['user'] = candidates.first()
            return attrs

        if candidates.count() > 1:
            raise serializers.ValidationError({'owner_name': 'Multiple users match this name. Please use the user id.'})

        raise serializers.ValidationError({'owner_name': 'No user matches this name.'})


class MeterEventSerializer(serializers.ModelSerializer):
    meter_serial = serializers.CharField(source='meter.serial_number', read_only=True)
    
    class Meta:
        model = MeterEvent
        fields = '__all__'
        read_only_fields = ('id', 'timestamp')


class MeterAlertSerializer(serializers.ModelSerializer):
    meter_serial = serializers.CharField(source='meter.serial_number', read_only=True)
    user_email = serializers.EmailField(source='meter.user.email', read_only=True)
    
    class Meta:
        model = MeterAlert
        fields = '__all__'
        read_only_fields = ('id', 'created_at', 'acknowledged_at', 'resolved_at')


class MeterStatsSerializer(serializers.Serializer):
    """Serializer for meter statistics"""
    total_energy = serializers.DecimalField(max_digits=15, decimal_places=3, allow_null=True)
    total_time = serializers.DecimalField(max_digits=15, decimal_places=2, allow_null=True)
    credit_balance = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
    status = serializers.CharField()
    is_online = serializers.BooleanField()
    last_payment = serializers.DateTimeField(allow_null=True)
    total_payments = serializers.DecimalField(max_digits=15, decimal_places=2)
    installment_status = serializers.CharField(allow_null=True, required=False)
    installment_total_cost = serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True, required=False)
    installment_initial_deposit = serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True, required=False)
    installment_total_paid = serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True, required=False)
    installment_remaining_amount = serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True, required=False)
    installment_progress_percent = serializers.FloatField(allow_null=True, required=False)


class MeterTokenBalanceSerializer(serializers.ModelSerializer):
    meter_serial = serializers.CharField(source='meter.serial_number', read_only=True)
    token_code = serializers.CharField(source='token.token_code', read_only=True, allow_null=True)

    class Meta:
        model = MeterTokenBalance
        fields = '__all__'
        read_only_fields = ('id', 'created_at')


class LoadSwitchAuditLogSerializer(serializers.ModelSerializer):
    meter_serial = serializers.CharField(source='meter.serial_number', read_only=True)
    triggered_by_name = serializers.CharField(source='triggered_by.get_full_name', read_only=True, allow_null=True)
    triggered_by_email = serializers.EmailField(source='triggered_by.email', read_only=True, allow_null=True)
    duration_seconds = serializers.SerializerMethodField()
    
    class Meta:
        from .models import LoadSwitchAuditLog
        model = LoadSwitchAuditLog
        fields = [
            'id', 'meter_serial', 'action', 'status', 'triggered_by_name', 'triggered_by_email',
            'reason', 'mqtt_topic', 'mqtt_payload', 'error_message', 'initiated_at', 'completed_at',
            'duration_seconds', 'metadata'
        ]
        read_only_fields = ['id', 'initiated_at', 'completed_at']
    
    def get_duration_seconds(self, obj):
        """Calculate duration of load switch operation"""
        if obj.initiated_at and obj.completed_at:
            delta = obj.completed_at - obj.initiated_at
            return delta.total_seconds()
        return None