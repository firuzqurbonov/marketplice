from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import F, Q
from django.shortcuts import get_object_or_404
from drf_yasg.utils import swagger_auto_schema
from rest_framework import generics, permissions
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from couriers.models import CourierReview
from couriers.serializers import CourierReviewSerializer
from marketplace.api_errors import BusinessError, business_error_response
from marketplace.models import (
    Cart, CartItem, Delivery, Favorite, Order, OrderItem, Payment, Product, Review,
)
from marketplace.serializers import ReviewSerializer

from .models import Wallet, WalletTransaction
from .serializers import (
    CartItemSerializer, CartSerializer, CheckoutSerializer, FavoriteSerializer,
    OrderSerializer, TopUpSerializer, WalletSerializer, WalletTransactionSerializer,
)


class WalletView(generics.RetrieveAPIView):
    serializer_class = WalletSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        wallet, _ = Wallet.objects.get_or_create(user=self.request.user)
        return wallet


class WalletTopUpView(APIView):


    permission_classes = [permissions.IsAuthenticated]

    @swagger_auto_schema(
        operation_summary='Учебное пополнение кошелька',
        request_body=TopUpSerializer, responses={200: WalletSerializer},
    )
    @transaction.atomic
    def post(self, request):
        serializer = TopUpSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        amount = serializer.validated_data['amount']
        wallet, _ = Wallet.objects.get_or_create(user=request.user)
        updated = Wallet.objects.filter(
            pk=wallet.pk, balance__lte=Decimal('9999999999.99') - amount,
        ).update(balance=F('balance') + amount)
        if not updated:
            raise ValidationError({'amount': 'Превышен максимальный баланс.'})
        WalletTransaction.objects.create(
            wallet=wallet, amount=amount, type=WalletTransaction.Type.TOP_UP,
        )
        wallet.refresh_from_db()
        return Response(WalletSerializer(wallet).data)


class WalletHistoryView(generics.ListAPIView):
    serializer_class = WalletTransactionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return WalletTransaction.objects.filter(
            wallet__user_id=self.request.user.pk,
        ).order_by('-id')


class CartView(generics.RetrieveAPIView):
    serializer_class = CartSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        cart, _ = Cart.objects.get_or_create(user=self.request.user)
        return cart


class CartItemViewSet(ModelViewSet):
    serializer_class = CartItemSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return CartItem.objects.filter(
            cart__user_id=self.request.user.pk,
        ).select_related('product__shop').order_by('id')

    def perform_create(self, serializer):
        cart, _ = Cart.objects.get_or_create(user=self.request.user)
        serializer.save(cart=cart)


class FavoriteViewSet(ModelViewSet):
    serializer_class = FavoriteSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ['get', 'post', 'delete', 'head', 'options']

    def get_queryset(self):
        return Favorite.objects.filter(
            user_id=self.request.user.pk,
        ).select_related('product__shop').order_by('-id')

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class CheckoutView(APIView):

    permission_classes = [permissions.IsAuthenticated]

    @swagger_auto_schema(
        operation_summary='Купить товары из корзины',
        request_body=CheckoutSerializer,
        responses={
            201: OrderSerializer,
            400: business_error_response(
                'cart_empty, invalid_quantity, product_unavailable, invalid_price, '
                'out_of_stock, order_total_limit, insufficient_balance, cart_changed. '
                'Ошибки полей address и phone возвращаются по именам полей.',
            ),
        },
    )
    @transaction.atomic
    def post(self, request):
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cart, _ = Cart.objects.get_or_create(user=request.user)
        cart = Cart.objects.select_for_update().get(pk=cart.pk)
        items = list(cart.cartitem_set.select_for_update().order_by('id'))
        if not items:
            raise BusinessError('cart_empty', 'Корзина пустая.')

        quantities = {}
        for item in items:
            if item.quantity < 1:
                raise BusinessError('invalid_quantity', 'Количество товара должно быть положительным.')
            quantities[item.product_id] = quantities.get(item.product_id, 0) + item.quantity

        products = Product.objects.select_for_update().select_related('shop').filter(
            pk__in=quantities,
        ).order_by('id')
        lines = []
        total = Decimal('0.00')
        for product in products:
            quantity = quantities[product.pk]
            if not product.is_active or not product.shop.is_active:
                raise BusinessError('product_unavailable', f'Товар «{product.name}» недоступен.')
            if product.price < 0 or not 0 <= product.discount <= 100:
                raise BusinessError('invalid_price', f'У товара «{product.name}» неверная цена или скидка.')
            if product.stock < quantity:
                raise BusinessError('out_of_stock', f'Недостаточно товара «{product.name}».')
            price = (
                product.price * (100 - product.discount) / 100
            ).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            total += price * quantity
            lines.append((product, quantity, price))

        if total > Decimal('9999999999.99'):
            raise BusinessError('order_total_limit', 'Превышена максимальная сумма заказа.')
        wallet, _ = Wallet.objects.get_or_create(user=request.user)
        if not Wallet.objects.filter(
            pk=wallet.pk, balance__gte=total,
        ).update(balance=F('balance') - total):
            raise BusinessError('insufficient_balance', 'Недостаточно денег в кошельке.')

        for product, quantity, price in lines:
            updated = Product.objects.filter(
                pk=product.pk, stock__gte=quantity, is_active=True,
                shop__is_active=True, price=product.price, discount=product.discount,
            ).update(stock=F('stock') - quantity)
            if not updated:
                raise BusinessError('cart_changed', 'Товар изменился. Проверь корзину и повтори покупку.')

        order = Order.objects.create(
            user=request.user, status='paid', total_price=total,
            **serializer.validated_data,
        )
        for product, quantity, price in lines:
            OrderItem.objects.create(
                order=order, product=product, quantity=quantity, price=price,
            )
        Payment.objects.create(
            order=order, amount=total, method='wallet', status='paid',
        )
        WalletTransaction.objects.create(
            wallet=wallet, order=order, amount=total,
            type=WalletTransaction.Type.PURCHASE,
        )
        Delivery.objects.create(order=order)
        cart.cartitem_set.all().delete()
        return Response(OrderSerializer(order, context={'request': request}).data, status=201)


class OrderListView(generics.ListAPIView):
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Order.objects.filter(user_id=self.request.user.pk).order_by('-id')


class OrderDetailView(generics.RetrieveAPIView):
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Order.objects.filter(user_id=self.request.user.pk)


class OrderReceiveView(APIView):
    """Покупатель подтверждает: «Получил заказ»."""

    permission_classes = [permissions.IsAuthenticated]

    @swagger_auto_schema(
        operation_summary='Покупатель: получил заказ',
        responses={
            200: OrderSerializer,
            400: business_error_response('order_not_delivered'),
            404: 'Заказ не найден.',
        },
    )
    @transaction.atomic
    def post(self, request, pk):
        order = get_object_or_404(
            Order.objects.select_for_update(), pk=pk, user=request.user,
        )
        if order.status != 'delivered' or not Delivery.objects.filter(
            order=order, status='delivered',
        ).exists():
            raise BusinessError('order_not_delivered', 'Курьер ещё не отметил заказ доставленным.')
        order.status = 'received'
        order.save(update_fields=['status'])
        return Response(OrderSerializer(order, context={'request': request}).data)


class ReviewViewSet(ModelViewSet):
    serializer_class = ReviewSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = Review.objects.select_related('user', 'product').order_by('-id')
        if self.action in ('list', 'retrieve'):
            queryset = queryset.filter(
                Q(product__is_active=True, product__shop__is_active=True)
                | Q(user_id=self.request.user.pk),
            )
        else:
            queryset = queryset.filter(user_id=self.request.user.pk)
        product = self.request.query_params.get('product')
        if product:
            try:
                queryset = queryset.filter(product_id=int(product))
            except ValueError:
                raise ValidationError({'product': 'Укажи ID числом.'})
        return queryset

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class CourierReviewViewSet(ModelViewSet):
    serializer_class = CourierReviewSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return CourierReview.objects.filter(
            user_id=self.request.user.pk,
        ).select_related('user', 'delivery__courier', 'delivery__order').order_by('-id')

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
