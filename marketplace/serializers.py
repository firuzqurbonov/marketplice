from rest_framework import serializers
from django.contrib.auth import get_user_model
from drf_yasg.utils import swagger_serializer_method

from .models import (
    Brand, Cart, CartItem, Category, Delivery, Favorite, Order,
    OrderItem, Payment, Product, ProductImage, Review, Shop,
)


User = get_user_model()


class ShopFilterSerializer(serializers.Serializer):
    shop = serializers.IntegerField(required=False, min_value=1, help_text='ID магазина')


class ProductFilterSerializer(ShopFilterSerializer):
    category = serializers.IntegerField(required=False, min_value=1, help_text='ID категории')
    catalog = serializers.BooleanField(required=False, help_text='Только активные товары открытых магазинов')
    in_stock = serializers.BooleanField(required=False, help_text='Только товары в наличии')
    mine = serializers.BooleanField(required=False, help_text='Только товары моих магазинов')


class ShopSerializer(serializers.ModelSerializer):
    owner = serializers.CharField(source='owner.username', read_only=True)
    owner_id = serializers.PrimaryKeyRelatedField(
        source='owner', queryset=User.objects.all(),
        required=False,
    )

    class Meta:
        model = Shop
        fields = (
            'id', 'owner', 'owner_id', 'name', 'description', 'logo', 'is_active',
        )
        read_only_fields = ('owner',)

    def validate_owner_id(self, value):
        if not self.context['request'].user.is_staff:
            raise serializers.ValidationError(
                'Только администратор может назначать владельца магазина.'
            )
        if value.role == User.Role.COURIER:
            raise serializers.ValidationError(
                'Курьер не может одновременно владеть магазином.'
            )
        return value


class CategorySerializer(serializers.ModelSerializer):
    shop = ShopSerializer(read_only=True)
    shop_id = serializers.PrimaryKeyRelatedField(
        source='shop',
        queryset=Shop.objects.all(),
        write_only=True,
    )
    parent = serializers.SerializerMethodField()
    parent_id = serializers.PrimaryKeyRelatedField(
        source='parent',
        queryset=Category.objects.all(),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = Category
        fields = ('id', 'shop', 'shop_id', 'parent', 'parent_id', 'name', 'image')

    @swagger_serializer_method(serializer_or_field=serializers.CharField(allow_null=True))
    def get_parent(self, obj):
        if obj.parent:
            return obj.parent.name
        return None

    def validate(self, attrs):
        shop = attrs.get('shop', getattr(self.instance, 'shop', None))
        parent = attrs.get(
            'parent', getattr(self.instance, 'parent', None),
        )
        user = self.context['request'].user

        if not user.is_staff and shop.owner_id != user.id:
            raise serializers.ValidationError({
                'shop_id': 'Это не твой магазин.',
            })

        if self.instance and shop.id != self.instance.shop_id:
            raise serializers.ValidationError({
                'shop_id': 'Нельзя переносить категорию в другой магазин.',
            })

        if parent and parent.shop_id != shop.id:
            raise serializers.ValidationError({
                'parent_id': 'Родительская категория должна быть из этого магазина.',
            })

        visited = set()
        if self.instance:
            visited.add(self.instance.id)

        while parent:
            if parent.id in visited:
                raise serializers.ValidationError({
                    'parent_id': 'Категории не должны образовывать круг.',
                })
            visited.add(parent.id)
            parent = parent.parent

        return attrs


class BrandSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ('id', 'name', 'logo')


class ReviewSerializer(serializers.ModelSerializer):
    user = serializers.CharField(source='user.username', read_only=True)
    product = serializers.CharField(source='product.name', read_only=True)
    product_id = serializers.PrimaryKeyRelatedField(
        source='product', queryset=Product.objects.all(), write_only=True,
    )
    rating = serializers.IntegerField(min_value=1, max_value=5)

    class Meta:
        model = Review
        fields = (
            'id', 'user', 'product', 'product_id',
            'rating', 'comment', 'created_at',
        )

    def validate(self, attrs):
        product = attrs.get('product', getattr(self.instance, 'product', None))
        user = self.context['request'].user
        if self.instance and product.pk != self.instance.product_id:
            raise serializers.ValidationError({
                'product_id': 'Нельзя переносить отзыв на другой товар.',
            })
        if not OrderItem.objects.filter(
            product=product, order__user=user,
            order__status__in=('paid', 'shipping', 'delivered', 'received'),
        ).exists():
            raise serializers.ValidationError({
                'product_id': 'Отзыв можно оставить после покупки товара.',
            })
        reviews = Review.objects.filter(user=user, product=product)
        if self.instance:
            reviews = reviews.exclude(pk=self.instance.pk)
        if reviews.exists():
            raise serializers.ValidationError({
                'product_id': 'Ты уже оставил отзыв об этом товаре.',
            })
        return attrs


class ProductSerializer(serializers.ModelSerializer):
    shop = ShopSerializer(read_only=True)
    category = CategorySerializer(read_only=True)
    brand = BrandSerializer(read_only=True)
    reviews = ReviewSerializer(source='review_set', many=True, read_only=True)
    price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0)
    discount = serializers.IntegerField(min_value=0, max_value=100, required=False)
    stock = serializers.IntegerField(
        min_value=0, max_value=2147483647, required=False,
    )

    shop_id = serializers.PrimaryKeyRelatedField(
        source='shop',
        queryset=Shop.objects.all(),
        write_only=True,
    )
    category_id = serializers.PrimaryKeyRelatedField(
        source='category',
        queryset=Category.objects.all(),
        write_only=True,
    )
    brand_id = serializers.PrimaryKeyRelatedField(
        source='brand',
        queryset=Brand.objects.all(),
        write_only=True,
        required=False,
        allow_null=True,
    )

    class Meta:
        model = Product
        fields = (
            'id', 'shop', 'shop_id', 'category', 'category_id',
            'brand', 'brand_id', 'name', 'description',
            'price', 'discount', 'stock', 'is_active', 'reviews', 'created_at',
        )

    def validate(self, attrs):
        shop = attrs.get('shop', getattr(self.instance, 'shop', None))
        category = attrs.get(
            'category', getattr(self.instance, 'category', None),
        )
        user = self.context['request'].user

        if not user.is_staff and shop.owner_id != user.id:
            raise serializers.ValidationError({
                'shop_id': 'Это не твой магазин.',
            })

        if category.shop_id != shop.id:
            raise serializers.ValidationError({
                'category_id': 'Выбери категорию этого магазина.',
            })

        return attrs


class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ('id', 'product', 'image')


class CartSerializer(serializers.ModelSerializer):
    class Meta:
        model = Cart
        fields = ('id', 'user', 'created_at')


class CartItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = CartItem
        fields = ('id', 'cart', 'product', 'quantity')


class FavoriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Favorite
        fields = ('id', 'user', 'product')


class OrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = (
            'id', 'user', 'status', 'total_price', 'address',
            'phone', 'created_at',
        )


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = ('id', 'order', 'product', 'quantity', 'price')


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = ('id', 'order', 'amount', 'method', 'status', 'created_at')


class DeliverySerializer(serializers.ModelSerializer):
    class Meta:
        model = Delivery
        fields = ('id', 'order', 'courier', 'status', 'price', 'delivered_at')
