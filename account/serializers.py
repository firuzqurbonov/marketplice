from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import serializers

from .models import Profile
from couriers.models import CourierProfile
from customers.models import Wallet
from marketplace.models import Cart, Delivery, Shop


User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = (
            'id', 'username', 'email', 'password', 'role',
            'is_active', 'created_at',
        )
        extra_kwargs = {'password': {'write_only': True}}
        read_only_fields = ('id', 'created_at', 'role', 'is_active')

    @transaction.atomic
    def create(self, validated_data):
        user = User.objects.create_user(**validated_data)
        Profile.objects.create(user=user)
        Wallet.objects.create(user=user)
        Cart.objects.create(user=user)
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        if password is not None:
            instance.set_password(password)
        instance.save()
        return instance


class ProfileSerializer(serializers.ModelSerializer):
    user = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = Profile
        fields = (
            'id', 'user', 'first_name', 'last_name', 'phone',
            'avatar', 'address',
        )
        read_only_fields = ('user',)


class UserAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = (
            'id', 'username', 'email', 'role', 'is_active',
            'is_staff', 'is_superuser', 'created_at',
        )
        read_only_fields = ('id', 'is_staff', 'is_superuser', 'created_at')

    @transaction.atomic
    def update(self, instance, validated_data):
        instance = User.objects.select_for_update().get(pk=instance.pk)
        if 'role' in validated_data:
            if (
                validated_data['role'] == User.Role.COURIER
                and Shop.objects.filter(owner=instance).exists()
            ):
                raise serializers.ValidationError({
                    'role': 'Владелец магазина не может одновременно быть курьером.',
                })
            if (
                validated_data['role'] != User.Role.COURIER
                and Delivery.objects.filter(
                    courier=instance, status='in_transit',
                ).exists()
            ):
                raise serializers.ValidationError({
                    'role': 'Курьер должен сначала завершить доставку.',
                })
            instance.is_staff = validated_data['role'] == User.Role.ADMIN
            if not instance.is_staff:
                instance.is_superuser = False

        user = super().update(instance, validated_data)
        if user.role == User.Role.COURIER:
            CourierProfile.objects.get_or_create(user=user)
        return user
