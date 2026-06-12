from django.contrib.auth.models import Group
from rest_framework import permissions, serializers, viewsets
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from meters.models import Meter, MeterAlert, MeterEvent
from payments.models import CreditTransaction, Payment
from telemetry.models import DeviceDiagnostic, TelemetryAggregate, TelemetryData
from tokens.models import EnergyToken
from users.models import EmailVerificationToken, PasswordResetToken, User


class IsRoleAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == 'ADMIN')


class UserAdminOpsSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, allow_blank=False)

    class Meta:
        model = User
        fields = '__all__'

    def create(self, validated_data):
        password = validated_data.pop('password', None)
        user = User(**validated_data)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save()
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        for key, value in validated_data.items():
            setattr(instance, key, value)
        if password:
            instance.set_password(password)
        instance.save()
        return instance


class GroupAdminOpsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Group
        fields = '__all__'


class MeterAdminOpsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Meter
        fields = '__all__'


class MeterAlertAdminOpsSerializer(serializers.ModelSerializer):
    class Meta:
        model = MeterAlert
        fields = '__all__'


class MeterEventAdminOpsSerializer(serializers.ModelSerializer):
    class Meta:
        model = MeterEvent
        fields = '__all__'


class PaymentAdminOpsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = '__all__'


class CreditTransactionAdminOpsSerializer(serializers.ModelSerializer):
    class Meta:
        model = CreditTransaction
        fields = '__all__'


class TelemetryDataAdminOpsSerializer(serializers.ModelSerializer):
    class Meta:
        model = TelemetryData
        fields = '__all__'


class TelemetryAggregateAdminOpsSerializer(serializers.ModelSerializer):
    class Meta:
        model = TelemetryAggregate
        fields = '__all__'


class DeviceDiagnosticAdminOpsSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeviceDiagnostic
        fields = '__all__'


class EnergyTokenAdminOpsSerializer(serializers.ModelSerializer):
    class Meta:
        model = EnergyToken
        fields = '__all__'


class EmailVerificationTokenAdminOpsSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmailVerificationToken
        fields = '__all__'


class PasswordResetTokenAdminOpsSerializer(serializers.ModelSerializer):
    class Meta:
        model = PasswordResetToken
        fields = '__all__'


class OutstandingTokenAdminOpsSerializer(serializers.ModelSerializer):
    class Meta:
        model = OutstandingToken
        fields = '__all__'


class BlacklistedTokenAdminOpsSerializer(serializers.ModelSerializer):
    class Meta:
        model = BlacklistedToken
        fields = '__all__'


class BaseAdminOpsViewSet(viewsets.ModelViewSet):
    permission_classes = [IsRoleAdmin]


class GroupAdminOpsViewSet(BaseAdminOpsViewSet):
    queryset = Group.objects.all().order_by('-id')
    serializer_class = GroupAdminOpsSerializer


class UserAdminOpsViewSet(BaseAdminOpsViewSet):
    queryset = User.objects.all().order_by('-date_joined')
    serializer_class = UserAdminOpsSerializer


class EmailVerificationTokenAdminOpsViewSet(BaseAdminOpsViewSet):
    queryset = EmailVerificationToken.objects.all().order_by('-created_at')
    serializer_class = EmailVerificationTokenAdminOpsSerializer


class PasswordResetTokenAdminOpsViewSet(BaseAdminOpsViewSet):
    queryset = PasswordResetToken.objects.all().order_by('-created_at')
    serializer_class = PasswordResetTokenAdminOpsSerializer


class MeterAdminOpsViewSet(BaseAdminOpsViewSet):
    queryset = Meter.objects.all().order_by('-created_at')
    serializer_class = MeterAdminOpsSerializer


class MeterAlertAdminOpsViewSet(BaseAdminOpsViewSet):
    queryset = MeterAlert.objects.all().order_by('-created_at')
    serializer_class = MeterAlertAdminOpsSerializer


class MeterEventAdminOpsViewSet(BaseAdminOpsViewSet):
    queryset = MeterEvent.objects.all().order_by('-timestamp')
    serializer_class = MeterEventAdminOpsSerializer


class PaymentAdminOpsViewSet(BaseAdminOpsViewSet):
    queryset = Payment.objects.all().order_by('-created_at')
    serializer_class = PaymentAdminOpsSerializer


class CreditTransactionAdminOpsViewSet(BaseAdminOpsViewSet):
    queryset = CreditTransaction.objects.all().order_by('-timestamp')
    serializer_class = CreditTransactionAdminOpsSerializer


class TelemetryDataAdminOpsViewSet(BaseAdminOpsViewSet):
    queryset = TelemetryData.objects.all().order_by('-server_timestamp')
    serializer_class = TelemetryDataAdminOpsSerializer


class TelemetryAggregateAdminOpsViewSet(BaseAdminOpsViewSet):
    queryset = TelemetryAggregate.objects.all().order_by('-period_start')
    serializer_class = TelemetryAggregateAdminOpsSerializer


class DeviceDiagnosticAdminOpsViewSet(BaseAdminOpsViewSet):
    queryset = DeviceDiagnostic.objects.all().order_by('-timestamp')
    serializer_class = DeviceDiagnosticAdminOpsSerializer


class EnergyTokenAdminOpsViewSet(BaseAdminOpsViewSet):
    queryset = EnergyToken.objects.all().order_by('-generated_at')
    serializer_class = EnergyTokenAdminOpsSerializer


class OutstandingTokenAdminOpsViewSet(BaseAdminOpsViewSet):
    queryset = OutstandingToken.objects.all().order_by('-created_at')
    serializer_class = OutstandingTokenAdminOpsSerializer


class BlacklistedTokenAdminOpsViewSet(BaseAdminOpsViewSet):
    queryset = BlacklistedToken.objects.all().order_by('-blacklisted_at')
    serializer_class = BlacklistedTokenAdminOpsSerializer
