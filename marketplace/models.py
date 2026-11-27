from django.conf import settings
from django.db import models
from account.models import CustomUser


class Shop(models.Model):
    owner = models.ForeignKey(
        CustomUser,
        on_delete=models.PROTECT,
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True, null=True)
    logo = models.ImageField(
        upload_to='shops/', max_length=255, blank=True, null=True,
    )
    is_active = models.BooleanField(default=True)


class Category(models.Model):
    shop = models.ForeignKey(Shop, on_delete=models.PROTECT)
    parent = models.ForeignKey(
        'self',
        on_delete=models.PROTECT,
        blank=True,
        null=True,
    )
    name = models.CharField(max_length=100)
    image = models.ImageField(
        upload_to='categories/', max_length=255, blank=True, null=True,
    )


class Brand(models.Model):
    name = models.CharField(max_length=100, unique=True)
    logo = models.ImageField(
        upload_to='brands/', max_length=255, blank=True, null=True,
    )


class Product(models.Model):
    shop = models.ForeignKey(Shop, on_delete=models.PROTECT)
    category = models.ForeignKey(Category, on_delete=models.PROTECT)
    brand = models.ForeignKey(
        Brand,
        on_delete=models.PROTECT,
        blank=True,
        null=True,
    )
    name = models.CharField(max_length=200)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    discount = models.IntegerField(default=0)
    stock = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    image = models.ImageField(upload_to='products/', max_length=255)


class Cart(models.Model):
    user = models.OneToOneField(
        CustomUser,
        on_delete=models.PROTECT,
    )
    created_at = models.DateTimeField(auto_now_add=True)


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.PROTECT)
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    quantity = models.IntegerField(default=1)


class Favorite(models.Model):
    user = models.ForeignKey(
        CustomUser,
        on_delete=models.PROTECT,
    )
    product = models.ForeignKey(Product, on_delete=models.PROTECT)


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending'
        PAID = 'paid'
        SHIPPING = 'shipping'
        DELIVERED = 'delivered'
        RECEIVED = 'received'
        CANCELLED = 'cancelled'

    user = models.ForeignKey(
        CustomUser,
        on_delete=models.PROTECT,
    )
    status = models.CharField(max_length=30, default='pending')
    total_price = models.DecimalField(max_digits=12, decimal_places=2)
    address = models.TextField()
    phone = models.CharField(max_length=20)
    created_at = models.DateTimeField(auto_now_add=True)


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.PROTECT)
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    quantity = models.IntegerField(default=1)
    price = models.DecimalField(max_digits=10, decimal_places=2)


class Payment(models.Model):
    order = models.ForeignKey(Order, on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    method = models.CharField(max_length=30)
    status = models.CharField(max_length=30, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)


class Review(models.Model):
    user = models.ForeignKey(
        CustomUser,
        on_delete=models.PROTECT,
    )
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    rating = models.IntegerField()
    comment = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Delivery(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending'
        IN_TRANSIT = 'in_transit'
        DELIVERED = 'delivered'

    order = models.ForeignKey(Order, on_delete=models.PROTECT)
    courier = models.ForeignKey(
        CustomUser,
        on_delete=models.PROTECT,
        blank=True,
        null=True,
    )
    status = models.CharField(max_length=30, default='pending')
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
    )
    delivered_at = models.DateTimeField(blank=True, null=True)
