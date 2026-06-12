from rest_framework import serializers
from .models import TelemetryData, TelemetryAggregate, DeviceDiagnostic


class TelemetryDataSerializer(serializers.ModelSerializer):
    meter_serial = serializers.CharField(source='meter.serial_number', read_only=True)
    
    class Meta:
        model = TelemetryData
        fields = '__all__'
        read_only_fields = ('id', 'server_timestamp')


class TelemetryDataCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating telemetry data (from device)"""
    serial_number = serializers.CharField(write_only=True)
    power = serializers.DecimalField(max_digits=10, decimal_places=2, required=False)
    energy = serializers.DecimalField(max_digits=12, decimal_places=3, required=False)
    temperature = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, allow_null=True)
    humidity = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, allow_null=True)
    pressure = serializers.DecimalField(max_digits=7, decimal_places=2, required=False, allow_null=True)
    
    class Meta:
        model = TelemetryData
        fields = (
            'serial_number', 'voltage', 'current', 'power', 'energy',
            'temperature', 'humidity', 'pressure', 'battery_voltage', 'battery_percentage',
            'load_status', 'device_uptime', 'gps_latitude', 'gps_longitude',
            'signal_strength', 'firmware_version', 'device_timestamp'
        )
    
    def create(self, validated_data):
        from meters.models import Meter
        
        serial_number = validated_data.pop('serial_number')
        meter = Meter.objects.get(serial_number=serial_number)
        
        telemetry = TelemetryData.objects.create(
            meter=meter,
            ingest_source='API',
            **validated_data
        )
        
        # Update meter's last seen
        meter.update_last_seen()
        
        # Update meter's GPS if provided
        if validated_data.get('gps_latitude') and validated_data.get('gps_longitude'):
            meter.gps_latitude = validated_data['gps_latitude']
            meter.gps_longitude = validated_data['gps_longitude']
            meter.save(update_fields=['gps_latitude', 'gps_longitude'])
        
        return telemetry


class TelemetryAggregateSerializer(serializers.ModelSerializer):
    meter_serial = serializers.CharField(source='meter.serial_number', read_only=True)
    
    class Meta:
        model = TelemetryAggregate
        fields = '__all__'


class DeviceDiagnosticSerializer(serializers.ModelSerializer):
    meter_serial = serializers.CharField(source='meter.serial_number', read_only=True)
    
    class Meta:
        model = DeviceDiagnostic
        fields = '__all__'
        read_only_fields = ('id', 'timestamp')


class TelemetryStatsSerializer(serializers.Serializer):
    """Serializer for telemetry statistics"""
    period = serializers.CharField()
    avg_voltage = serializers.DecimalField(max_digits=6, decimal_places=2)
    avg_current = serializers.DecimalField(max_digits=8, decimal_places=3)
    avg_power = serializers.DecimalField(max_digits=10, decimal_places=2)
    total_energy = serializers.DecimalField(max_digits=12, decimal_places=3)
    max_power = serializers.DecimalField(max_digits=10, decimal_places=2)
    sample_count = serializers.IntegerField()