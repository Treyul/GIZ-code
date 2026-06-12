# Generated migration for EnergyToken metadata field

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('tokens', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='energytoken',
            name='metadata',
            field=models.JSONField(blank=True, default=dict, help_text='Encrypted token data and checksum'),
        ),
    ]
