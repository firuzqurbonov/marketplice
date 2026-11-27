"""Isolated UI test API. Never connects to the project's normal database."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'server.settings')

from django.conf import settings

database = ROOT / 'frontend' / '.qa' / 'test.sqlite3'
database.parent.mkdir(exist_ok=True)
settings.DATABASES['default']['NAME'] = database
settings.CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}
settings.ALLOWED_HOSTS = ['127.0.0.1', 'localhost', 'testserver']
settings.MEDIA_ROOT = database.parent / 'media'

import django
django.setup()
from django.contrib.auth import get_user_model
from django.core.management import call_command
from account.models import Profile
from customers.models import Wallet
from couriers.models import CourierProfile
from marketplace.models import Brand, Cart, Category, Product, Shop

call_command('migrate', verbosity=0)
User = get_user_model()
password = 'FrontendQA2026!'
for username, role in [('qa_buyer', 'customer'), ('qa_seller', 'seller'), ('qa_courier', 'courier'), ('qa_admin', 'admin')]:
    user, created = User.objects.get_or_create(username=username, defaults={'email': f'{username}@example.com', 'role': role, 'is_staff': role == 'admin'})
    if created:
        user.set_password(password)
        user.save()
    Profile.objects.get_or_create(user=user, defaults={'first_name': 'Алекс', 'last_name': 'Тестовый', 'address': 'Душанбе, улица Рудаки, 10', 'phone': '+992900000000'})
    Wallet.objects.get_or_create(user=user, defaults={'balance': '10000.00'})
    Cart.objects.get_or_create(user=user)
    if role == 'courier':
        CourierProfile.objects.get_or_create(user=user)

seller = User.objects.get(username='qa_seller')
shop, _ = Shop.objects.get_or_create(owner=seller, name='Технологии рядом', defaults={'description': 'Техника для вашего дня'})
for name, category_name, price, discount, brand_name in [
    ('Samsung Galaxy A55', 'Смартфоны', '3500.00', 10, 'Samsung'),
    ('Наушники Sound One', 'Аудио', '450.00', 15, 'Sound One'),
    ('Ноутбук Air 14', 'Ноутбуки', '6500.00', 5, 'Air'),
    ('Футболка Everyday', 'Одежда', '150.00', 0, 'Everyday'),
    ('Наушники Studio Pro', 'Аудио', '890.00', 0, 'Sound One'),
    ('Смартфон Pixel', 'Смартфоны', '4200.00', 12, 'Pixel'),
]:
    category, _ = Category.objects.get_or_create(shop=shop, name=category_name)
    brand, _ = Brand.objects.get_or_create(name=brand_name)
    Product.objects.get_or_create(shop=shop, name=name, defaults={'category': category, 'brand': brand, 'description': 'Тестовый товар для проверки интерфейса в отдельной базе.', 'price': price, 'discount': discount, 'stock': 20})

print('Isolated frontend QA API ready on port 8012.', flush=True)
call_command('runserver', '127.0.0.1:8012', use_reloader=False)
