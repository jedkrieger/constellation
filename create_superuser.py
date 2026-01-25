#!/usr/bin/env python3
"""
Script to create a Django superuser non-interactively.
This bypasses the TTY requirement of the createsuperuser management command.
"""
import os
import django

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'constellation.settings')
django.setup()

from django.contrib.auth import get_user_model

User = get_user_model()

# Create superuser with default credentials
username = 'admin'
email = 'admin@example.com'
password = 'admin123'

if not User.objects.filter(username=username).exists():
    User.objects.create_superuser(username, email, password)
    print("✓ Superuser created successfully!")
    print(f"  Username: {username}")
    print(f"  Email: {email}")
    print(f"  Password: {password}")
    print("\nIMPORTANT: Change this password after your first login for security!")
else:
    print(f"Superuser '{username}' already exists")
