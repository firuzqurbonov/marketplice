from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from marketplace.models import Order


class Wallet(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
    )
    balance = models.DecimalField(
        max_digits=12, decimal_places=2, default=0,
        validators=[MinValueValidator(0)],
    )


class WalletTransaction(models.Model):
    class Type(models.TextChoices):
        TOP_UP = 'top_up'
        PURCHASE = 'purchase'

    wallet = models.ForeignKey(Wallet, on_delete=models.PROTECT)
    order = models.ForeignKey(
        Order, on_delete=models.PROTECT, blank=True, null=True,
    )
    amount = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)],
    )
    type = models.CharField(max_length=20, choices=Type.choices)
    created_at = models.DateTimeField(auto_now_add=True)
