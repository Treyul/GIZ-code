# Generated migration for LoadSwitchAuditLog model

from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone
import uuid


class Migration(migrations.Migration):

    dependencies = [
        ('meters', '0005_alter_meter_billing_mode'),
        ('users', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='LoadSwitchAuditLog',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('action', models.CharField(choices=[('ON', 'Load Switch ON'), ('OFF', 'Load Switch OFF')], help_text='Load switch action', max_length=10)),
                ('status', models.CharField(choices=[('PENDING', 'Pending'), ('SUCCESS', 'Success'), ('FAILED', 'Failed')], default='PENDING', max_length=20)),
                ('reason', models.TextField(blank=True, help_text='Reason for load switch')),
                ('mqtt_topic', models.CharField(blank=True, help_text='MQTT topic used for control', max_length=255)),
                ('mqtt_payload', models.JSONField(blank=True, default=dict, help_text='MQTT payload sent')),
                ('error_message', models.TextField(blank=True)),
                ('initiated_at', models.DateTimeField(auto_now_add=True)),
                ('completed_at', models.DateTimeField(blank=True, null=True)),
                ('metadata', models.JSONField(blank=True, default=dict)),
                ('meter', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='load_switch_logs', to='meters.meter')),
                ('triggered_by', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='load_switches', to='users.user')),
            ],
            options={
                'db_table': 'load_switch_audit_logs',
                'ordering': ['-initiated_at'],
            },
        ),
        migrations.AddIndex(
            model_name='loadswitchauditlog',
            index=models.Index(fields=['meter', '-initiated_at'], name='load_switc_meter_id_initiated_idx'),
        ),
        migrations.AddIndex(
            model_name='loadswitchauditlog',
            index=models.Index(fields=['status'], name='load_switc_status_idx'),
        ),
        migrations.AddIndex(
            model_name='loadswitchauditlog',
            index=models.Index(fields=['action'], name='load_switc_action_idx'),
        ),
        migrations.AddIndex(
            model_name='loadswitchauditlog',
            index=models.Index(fields=['triggered_by'], name='load_switc_trigger_idx'),
        ),
    ]
