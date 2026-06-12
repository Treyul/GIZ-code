from rest_framework import serializers
from .models import EnergyToken


class EnergyTokenSerializer(serializers.ModelSerializer):
    meter_serial = serializers.CharField(source='meter.serial_number', read_only=True)
    is_valid = serializers.BooleanField(read_only=True)
    
    class Meta:
        model = EnergyToken
        fields = '__all__'
        read_only_fields = ('id', 'token_code', 'status', 'generated_at', 'applied_at')


class TokenGenerateSerializer(serializers.Serializer):
    meter_id = serializers.UUIDField()
    value = serializers.DecimalField(max_digits=12, decimal_places=4, min_value=0.1)
    token_type = serializers.ChoiceField(choices=['ENERGY', 'TIME'], default='ENERGY')
    
    def validate_value(self, value):
        if value <= 0:
            raise serializers.ValidationError("Value must be greater than zero")
        return value


class TokenApplySerializer(serializers.Serializer):
    token_code = serializers.CharField(max_length=20)
    serial_number = serializers.CharField(max_length=100)
    
    def validate_token_code(self, value):
        # Remove any spaces or dashes
        return value.replace(' ', '').replace('-', '').upper()