from django.core.management.base import BaseCommand
from meters.models import Meter
from users.models import User
import csv


class Command(BaseCommand):
    help = 'Import meters from CSV file'
    
    def add_arguments(self, parser):
        parser.add_argument('csv_file', type=str, help='Path to CSV file')
    
    def handle(self, *args, **options):
        csv_file = options['csv_file']
        
        try:
            with open(csv_file, 'r') as file:
                reader = csv.DictReader(file)
                created_count = 0
                error_count = 0
                
                for row in reader:
                    try:
                        user = User.objects.get(email=row['user_email'])
                        
                        meter, created = Meter.objects.get_or_create(
                            serial_number=row['serial_number'],
                            defaults={
                                'user': user,
                                'billing_mode': row.get('billing_mode', 'ENERGY'),
                                'device_model': row.get('device_model', 'Smart-DC-Logger-v1'),
                            }
                        )
                        
                        if created:
                            created_count += 1
                            self.stdout.write(
                                self.style.SUCCESS(f'Created meter: {meter.serial_number}')
                            )
                        else:
                            self.stdout.write(
                                self.style.WARNING(f'Meter already exists: {meter.serial_number}')
                            )
                    
                    except User.DoesNotExist:
                        error_count += 1
                        self.stdout.write(
                            self.style.ERROR(f'User not found: {row["user_email"]}')
                        )
                    except Exception as e:
                        error_count += 1
                        self.stdout.write(
                            self.style.ERROR(f'Error processing row: {str(e)}')
                        )
                
                self.stdout.write(
                    self.style.SUCCESS(f'\nImport completed: {created_count} created, {error_count} errors')
                )
        
        except FileNotFoundError:
            self.stdout.write(
                self.style.ERROR(f'File not found: {csv_file}')
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Error reading file: {str(e)}')
            )