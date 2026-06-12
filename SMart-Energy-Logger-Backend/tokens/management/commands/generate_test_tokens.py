from django.core.management.base import BaseCommand
from tokens.models import EnergyToken
from tokens.generator import generate_openpaygo_token
from meters.models import Meter


class Command(BaseCommand):
    help = 'Generate test tokens for all meters'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--count',
            type=int,
            default=5,
            help='Number of tokens to generate per meter'
        )
        parser.add_argument(
            '--value',
            type=float,
            default=100.0,
            help='Token value'
        )
    
    def handle(self, *args, **options):
        count_per_meter = options['count']
        value = options['value']
        
        meters = Meter.objects.filter(status='ACTIVE')
        total_generated = 0
        
        for meter in meters:
            for i in range(count_per_meter):
                token_code = generate_openpaygo_token(
                    serial_number=meter.serial_number,
                    value=value,
                    token_type='ENERGY'
                )
                
                token = EnergyToken.objects.create(
                    meter=meter,
                    token_code=token_code,
                    token_type='ENERGY',
                    value=value,
                    generated_by='test_command'
                )
                
                self.stdout.write(
                    self.style.SUCCESS(
                        f'Generated token for {meter.serial_number}: {token_code}'
                    )
                )
                
                total_generated += 1
        
        self.stdout.write(
            self.style.SUCCESS(f'\nTotal tokens generated: {total_generated}')
        )