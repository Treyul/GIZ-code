#!/usr/bin/env bash
set -euo pipefail

pip install -r requirements.txt
python manage.py migrate

# Create or update an admin account for first-time access.
ADMIN_USERNAME="${ADMIN_USERNAME:-admin}"
ADMIN_EMAIL="${ADMIN_EMAIL:-admin@smartenergy.local}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-Admin2026Temp99}"

python manage.py shell <<'PY'
import os
from django.contrib.auth import get_user_model

username = os.environ['ADMIN_USERNAME']
email = os.environ['ADMIN_EMAIL']
password = os.environ['ADMIN_PASSWORD']

User = get_user_model()
user, created = User.objects.get_or_create(
	username=username,
	defaults={
		'email': email,
		'is_staff': True,
		'is_superuser': True,
		'is_active': True,
	},
)

user.email = email
user.is_staff = True
user.is_superuser = True
user.is_active = True
user.set_password(password)
user.save()

print('Admin user created' if created else 'Admin user updated')
PY

python manage.py collectstatic --noinput
