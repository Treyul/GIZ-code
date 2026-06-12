from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model

User = get_user_model()


class Command(BaseCommand):
    help = 'Create a superuser with predefined credentials'
    
    def handle(self, *args, **options):
        email = 'admin@smartenergy.com'
        phone_number = '+254700000000'
        password = 'Admin@123'
        
        if User.objects.filter(email=email).exists():
            self.stdout.write(self.style.WARNING(f'Superuser {email} already exists'))
            return
        
        user = User.objects.create_superuser(
            email=email,
            phone_number=phone_number,
            first_name='Admin',
            last_name='User',
            password=password
        )
        
        self.stdout.write(self.style.SUCCESS(f'Superuser created successfully: {email}'))
        self.stdout.write(self.style.SUCCESS(f'Password: {password}'))