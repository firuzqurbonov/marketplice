from decimal import Decimal

from drf_yasg.utils import swagger_serializer_method
from rest_framework import serializers

from couriers.serializers import DeliverySerializer
from marketplace.models import (
    Cart, CartItem, Favorite, Order, OrderItem, Payment, Product,
)
from marketplace.serializers import ProductSerializer

from .models import Wallet, WalletTransaction


class WalletSerializer(serializers.ModelSerializer):
    user = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = Wallet
        fields = ('id', 'user', 'balance')
        read_only_fields = fields


class WalletTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = WalletTransaction
        fields = ('id', 'order', 'amount', 'type', 'created_at')
        read_only_fields = fields


class TopUpSerializer(serializers.Serializer):
    amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal('0.01'),
    )


class CartItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    product_id = serializers.PrimaryKeyRelatedField(
        source='product', queryset=Product.objects.filter(
            is_active=True, shop__is_active=True,
        ), write_only=True,
    )
    quantity = serializers.IntegerField(
        min_value=1, max_value=2147483647, required=False,
    )

    class Meta:
        model = CartItem
        fields = ('id', 'product', 'product_id', 'quantity')

    def validate(self, attrs):
        product = attrs.get('product', getattr(self.instance, 'product', None))
        quantity = attrs.get('quantity', getattr(self.instance, 'quantity', 1))
        if not product.is_active or not product.shop.is_active:
            raise serializers.ValidationError({'product_id': 'Товар недоступен.'})
        if quantity > product.stock:
            raise serializers.ValidationError({'quantity': 'Недостаточно товара.'})
        items = CartItem.objects.filter(
            cart__user=self.context['request'].user, product=product,
        )
        if self.instance:
            items = items.exclude(pk=self.instance.pk)
        if items.exists():
            raise serializers.ValidationError({
                'product_id': 'Товар уже в корзине. Измени количество.',
            })
        return attrs


class CartSerializer(serializers.ModelSerializer):
    user = serializers.CharField(source='user.username', read_only=True)
    items = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ('id', 'user', 'items', 'created_at')

    def get_items(self, obj):
        return CartItemSerializer(
            obj.cartitem_set.all(), many=True, context=self.context,
        ).data


class FavoriteSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    product_id = serializers.PrimaryKeyRelatedField(
        source='product', queryset=Product.objects.filter(
            is_active=True, shop__is_active=True,
        ), write_only=True,
    )

    class Meta:
        model = Favorite
        fields = ('id', 'product', 'product_id')

    def validate_product_id(self, value):
        if Favorite.objects.filter(
            user=self.context['request'].user, product=value,
        ).exists():
            raise serializers.ValidationError('Товар уже в избранном.')
        return value


class OrderItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)

    class Meta:
        model = OrderItem
        fields = ('id', 'product', 'quantity', 'price')
        read_only_fields = fields


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = ('id', 'amount', 'method', 'status', 'created_at')
        read_only_fields = fields


class OrderPaymentSerializer(PaymentSerializer):
    class Meta(PaymentSerializer.Meta):
        ref_name = None


class OrderDeliverySerializer(DeliverySerializer):
    class Meta(DeliverySerializer.Meta):
        ref_name = None


class OrderSerializer(serializers.ModelSerializer):
    user = serializers.CharField(source='user.username', read_only=True)
    status = serializers.ChoiceField(choices=Order.Status.choices, read_only=True)
    items = OrderItemSerializer(source='orderitem_set', many=True, read_only=True)
    delivery = serializers.SerializerMethodField()
    payment = serializers.SerializerMethodField()
    allowed_actions = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = (
            'id', 'user', 'status', 'total_price', 'address', 'phone',
            'items', 'payment', 'delivery', 'allowed_actions', 'created_at',
        )
        read_only_fields = fields

    @swagger_serializer_method(serializer_or_field=OrderDeliverySerializer(allow_null=True))
    def get_delivery(self, obj):
        delivery = obj.delivery_set.order_by('id').first()
        if delivery:
            return OrderDeliverySerializer(delivery, context=self.context).data
        return None

    @swagger_serializer_method(serializer_or_field=OrderPaymentSerializer(allow_null=True))
    def get_payment(self, obj):
        payment = obj.payment_set.order_by('id').first()
        if payment:
            return OrderPaymentSerializer(payment, context=self.context).data
        return None

    @swagger_serializer_method(serializer_or_field=serializers.ListField(
        child=serializers.ChoiceField(choices=('receive', 'review_courier')),
    ))
    def get_allowed_actions(self, obj):
        if obj.status == Order.Status.DELIVERED and obj.delivery_set.filter(
            status=Delivery.Status.DELIVERED,
        ).exists():
            return ['receive']
        if obj.status == Order.Status.RECEIVED and obj.delivery_set.filter(
            courier__isnull=False,
        ).exists():
            return ['review_courier']
        return []


class CheckoutSerializer(serializers.Serializer):
    address = serializers.CharField()
    phone = serializers.CharField(max_length=20)
