import re

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.db.models import Avg, BigIntegerField, Count, F, Q, Sum
from django.db.models.functions import Cast, Round
from django.utils.decorators import method_decorator
from drf_yasg.utils import swagger_auto_schema
from rest_framework import permissions
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.permissions import BasePermission, IsAdminUser, SAFE_METHODS
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from .models import Brand, Category, Order, Product, Shop
from .serializers import (
    BrandSerializer,
    ShopSerializer,
    CategorySerializer,
    ProductSerializer,
    ProductFilterSerializer,
    ShopFilterSerializer,
)


User = get_user_model()


class ProductSearchFilter(SearchFilter):
    # SQLite's LIKE ignores case only for ASCII. iregex also handles Cyrillic.
    lookup_prefixes = {'$': 'iregex'}

    def get_search_terms(self, request):
        return [re.escape(term) for term in super().get_search_terms(request)]


class AdminOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False

        if request.method in SAFE_METHODS:
            return True

        return request.user.is_staff


class ShopViewSet(ModelViewSet):
    queryset = Shop.objects.select_related('owner').order_by('id')
    serializer_class = ShopSerializer
    permission_classes = [permissions.IsAuthenticated]
    search_fields = ['name']
    ordering_fields = ['id', 'name']

    def get_queryset(self):
        queryset = super().get_queryset()

        if self.request.user.is_staff:
            return queryset

        if self.action in ('list', 'retrieve'):
            return queryset.filter(
                Q(is_active=True) | Q(owner_id=self.request.user.pk),
            )

        return queryset.filter(owner_id=self.request.user.pk)

    @transaction.atomic
    def perform_create(self, serializer):
        owner = self.request.user
        if owner.is_staff:
            owner = serializer.validated_data.get('owner', owner)

        owner = User.objects.select_for_update().get(pk=owner.pk)
        if owner.role == User.Role.COURIER:
            raise ValidationError('Курьер не может создавать магазин.')

        serializer.save(owner=owner)
        if owner.role == User.Role.CUSTOMER:
            owner.role = User.Role.SELLER
            owner.save(update_fields=['role'])

    @transaction.atomic
    def perform_update(self, serializer):
        owner = serializer.validated_data.get('owner', serializer.instance.owner)
        owner = User.objects.select_for_update().get(pk=owner.pk)
        if owner.role == User.Role.COURIER:
            raise ValidationError('Курьер не может владеть магазином.')
        shop = serializer.save(owner=owner)
        if shop.owner.role == User.Role.CUSTOMER:
            shop.owner.role = User.Role.SELLER
            shop.owner.save(update_fields=['role'])

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError:
            raise ValidationError(
                'Сначала удали связанные записи.'
            )


@method_decorator(name='list', decorator=swagger_auto_schema(query_serializer=ShopFilterSerializer))
class CategoryViewSet(ModelViewSet):
    queryset = Category.objects.select_related(
        'shop__owner', 'parent',
    ).order_by('id')
    serializer_class = CategorySerializer
    permission_classes = [permissions.IsAuthenticated]
    search_fields = ['name']
    ordering_fields = ['id', 'name']

    def get_queryset(self):
        queryset = super().get_queryset()

        if not self.request.user.is_staff:
            if self.action in ('list', 'retrieve'):
                queryset = queryset.filter(
                    Q(shop__is_active=True)
                    | Q(shop__owner_id=self.request.user.pk),
                )
            else:
                queryset = queryset.filter(shop__owner_id=self.request.user.pk)

        shop = self.request.query_params.get('shop')

        if shop:
            try:
                shop_id = int(shop)
            except ValueError:
                raise ValidationError({'shop': 'Укажи ID числом.'})

            queryset = queryset.filter(shop_id=shop_id)

        return queryset

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError:
            raise ValidationError('Сначала удали связанные записи.')


@method_decorator(
    name='list',
    decorator=swagger_auto_schema(
        query_serializer=ProductFilterSerializer,
        operation_description='Сортировка: ordering=-id, effective_price или -effective_price. '
        'effective_price учитывает скидку и округление до дирамов.',
    ),
)
class ProductViewSet(ModelViewSet):
    queryset = Product.objects.select_related(
        'shop__owner', 'category__shop__owner', 'category__parent', 'brand',
    ).prefetch_related('review_set__user').order_by('id')
    serializer_class = ProductSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [ProductSearchFilter, OrderingFilter]
    search_fields = ['$name', '$description', '$shop__name', '$category__name', '$brand__name']
    ordering_fields = ['id', 'name', 'price', 'effective_price']

    def get_queryset(self):
        queryset = super().get_queryset()

        if not self.request.user.is_staff:
            if self.action in ('list', 'retrieve'):
                queryset = queryset.filter(
                    Q(is_active=True, shop__is_active=True)
                    | Q(shop__owner_id=self.request.user.pk),
                )
            else:
                queryset = queryset.filter(shop__owner_id=self.request.user.pk)

        filters = ProductFilterSerializer(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        values = filters.validated_data
        if 'shop' in values:
            queryset = queryset.filter(shop_id=values['shop'])
        if 'category' in values:
            queryset = queryset.filter(category_id=values['category'])
        if values.get('catalog'):
            queryset = queryset.filter(is_active=True, shop__is_active=True)
        if values.get('in_stock'):
            queryset = queryset.filter(stock__gt=0)
        if values.get('mine'):
            queryset = queryset.filter(shop__owner_id=self.request.user.pk)

        ordering = self.request.query_params.get('ordering', '').split(',')
        if any(field.strip().lstrip('-') == 'effective_price' for field in ordering):
            price_in_cents = Cast(Round(F('price') * 100), BigIntegerField())
            queryset = queryset.annotate(
                effective_price=Cast(
                    (price_in_cents * (100 - F('discount')) + 50) / 100,
                    BigIntegerField(),
                ),
            )

        return queryset

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError:
            raise ValidationError('Сначала удали связанные записи.')


class BrandViewSet(ModelViewSet):
    queryset = Brand.objects.all().order_by('id')
    serializer_class = BrandSerializer
    permission_classes = [AdminOrReadOnly]
    search_fields = ['name']
    ordering_fields = ['id', 'name']

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError:
            raise ValidationError('Сначала удали связанные записи.')


class StatsView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        users = User.objects.annotate(
            shops_count=Count('shop', distinct=True),
            products_count=Count('shop__product', distinct=True),
        )
        shops = Shop.objects.annotate(
            products_count=Count('product'),
            active_products_count=Count(
                'product', filter=Q(product__is_active=True),
            ),
            total_stock=Sum('product__stock', default=0),
        )
        categories = Category.objects.annotate(
            products_count=Count('product'),
        )
        overall = Product.objects.aggregate(
            products=Count('id'),
            active_products=Count(
                'id', filter=Q(is_active=True, shop__is_active=True),
            ),
            total_stock=Sum('stock', default=0),
            average_price=Avg('price', default=0),
        )
        overall['users'] = User.objects.count()
        overall['shops'] = Shop.objects.count()
        overall['categories'] = Category.objects.count()
        overall['brands'] = Brand.objects.count()
        overall['orders'] = Order.objects.count()

        return Response({
            'overall': overall,
            'per_user': list(users.order_by('id').values(
                'id', 'username', 'role', 'shops_count', 'products_count',
            )),
            'per_shop': list(shops.order_by('id').values(
                'id', 'name', 'owner__username', 'products_count',
                'active_products_count', 'total_stock',
            )),
            'per_category': list(categories.order_by('id').values(
                'id', 'name', 'shop__name', 'products_count',
            )),
            'roles': list(User.objects.values('role').annotate(
                count=Count('id'),
            ).order_by('role')),
        })
