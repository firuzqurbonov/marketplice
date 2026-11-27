from django.db.models import Avg
from rest_framework import serializers

from marketplace.models import Delivery

from .models import CourierProfile, CourierReview


class CourierReviewSerializer(serializers.ModelSerializer):
    user = serializers.CharField(source='user.username', read_only=True)
    courier = serializers.CharField(
        source='delivery.courier.username', read_only=True,
    )
    delivery_id = serializers.PrimaryKeyRelatedField(
        source='delivery', queryset=Delivery.objects.all(), write_only=True,
    )

    class Meta:
        model = CourierReview
        fields = (
            'id', 'user', 'courier', 'delivery_id',
            'rating', 'comment', 'created_at',
        )

    def validate(self, attrs):
        delivery = attrs.get(
            'delivery', getattr(self.instance, 'delivery', None),
        )
        if self.instance and delivery.pk != self.instance.delivery_id:
            raise serializers.ValidationError({
                'delivery_id': 'Нельзя переносить отзыв на другую доставку.',
            })
        if delivery.order.user_id != self.context['request'].user.pk:
            raise serializers.ValidationError({
                'delivery_id': 'Это не твой заказ.',
            })
        if delivery.order.status != 'received' or not delivery.courier_id:
            raise serializers.ValidationError({
                'delivery_id': 'Сначала подтверди получение заказа.',
            })
        reviews = CourierReview.objects.filter(delivery=delivery)
        if self.instance:
            reviews = reviews.exclude(pk=self.instance.pk)
        if reviews.exists():
            raise serializers.ValidationError({
                'delivery_id': 'Ты уже оставил отзыв об этой доставке.',
            })
        return attrs


class CourierProfileSerializer(serializers.ModelSerializer):
    user = serializers.SerializerMethodField()
    average_rating = serializers.SerializerMethodField()

    class Meta:
        model = CourierProfile
        fields = ('id', 'user', 'is_available', 'average_rating')

    def get_user(self, obj):
        return {'id': obj.user_id, 'username': obj.user.username}

    def get_average_rating(self, obj):
        return CourierReview.objects.filter(
            delivery__courier=obj.user,
        ).aggregate(rating=Avg('rating'))['rating']

    def validate_is_available(self, value):
        if value and Delivery.objects.filter(
            courier=self.context['request'].user, status='in_transit',
        ).exists():
            raise serializers.ValidationError(
                'Сначала заверши текущую доставку.'
            )
        return value


class DeliverySerializer(serializers.ModelSerializer):
    customer = serializers.CharField(source='order.user.username', read_only=True)
    courier = serializers.CharField(
        source='courier.username', read_only=True, allow_null=True,
    )
    address = serializers.CharField(source='order.address', read_only=True)
    phone = serializers.CharField(source='order.phone', read_only=True)

    class Meta:
        model = Delivery
        fields = (
            'id', 'order', 'customer', 'courier', 'address', 'phone',
            'status', 'price', 'delivered_at',
        )
        read_only_fields = fields
