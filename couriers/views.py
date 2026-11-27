from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_yasg.utils import swagger_auto_schema
from rest_framework import generics, permissions
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from marketplace.api_errors import BusinessError, business_error_response
from marketplace.models import Delivery, Order, Shop

from .models import CourierProfile, CourierReview
from .serializers import (
    CourierProfileSerializer, CourierReviewSerializer, DeliverySerializer,
)


User = get_user_model()


class IsCourier(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'courier'


class CourierJoinView(APIView):
    """Стать курьером можно самостоятельно, если у пользователя нет магазина."""

    permission_classes = [permissions.IsAuthenticated]

    @swagger_auto_schema(
        operation_summary='Стать курьером',
        responses={
            200: CourierProfileSerializer,
            400: business_error_response('shop_owner или courier_role_unavailable'),
        },
    )
    @transaction.atomic
    def post(self, request):
        user = User.objects.select_for_update().get(pk=request.user.pk)
        if Shop.objects.filter(owner=user).exists():
            raise BusinessError('shop_owner', 'Владелец магазина не может одновременно быть курьером.')
        if user.is_staff or user.is_superuser or user.role == User.Role.ADMIN:
            raise BusinessError('courier_role_unavailable', 'Для работы курьером используй отдельный обычный аккаунт.')
        if user.role != User.Role.COURIER:
            user.role = User.Role.COURIER
            user.save(update_fields=['role'])
        profile, _ = CourierProfile.objects.get_or_create(user=user)
        return Response(CourierProfileSerializer(profile, context={'request': request}).data)


class CourierListView(generics.ListAPIView):
    serializer_class = CourierProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = CourierProfile.objects.filter(
            user__role='courier', user__is_active=True,
        ).select_related('user').order_by('id')
        available = self.request.query_params.get('is_available')
        if available is not None:
            if available not in ('true', 'false'):
                raise ValidationError({'is_available': 'Укажи true или false.'})
            queryset = queryset.filter(is_available=available == 'true')
        return queryset


class CourierProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = CourierProfileSerializer
    permission_classes = [IsCourier]

    def get_object(self):
        profile, _ = CourierProfile.objects.get_or_create(
            user=self.request.user,
        )
        return profile


class CourierDeliveryListView(generics.ListAPIView):
    serializer_class = DeliverySerializer
    permission_classes = [IsCourier]

    def get_queryset(self):
        return Delivery.objects.filter(
            Q(courier_id=self.request.user.pk)
            | Q(courier__isnull=True, status='pending', order__status='paid'),
        ).select_related('order__user', 'courier').order_by('-id')

    def get_serializer_context(self):
        context = super().get_serializer_context()
        courier = self.request.user
        if courier.is_authenticated and courier.role == User.Role.COURIER:
            context['acting_courier_id'] = courier.pk
            context['can_accept'] = not (
                CourierProfile.objects.filter(user=courier, is_available=False).exists()
                or Delivery.objects.filter(courier=courier, status=Delivery.Status.IN_TRANSIT).exists()
            )
        return context


class DeliveryAcceptView(APIView):
    """Курьер принимает свободную доставку и становится занятым."""

    permission_classes = [IsCourier]

    @swagger_auto_schema(
        operation_summary='Курьер: принять доставку',
        responses={
            200: DeliverySerializer,
            400: business_error_response('courier_busy, courier_unavailable, delivery_taken или order_changed'),
            404: 'Свободная доставка с таким ID недоступна.',
        },
    )
    @transaction.atomic
    def post(self, request, pk):
        delivery = get_object_or_404(
            Delivery.objects.select_for_update(), pk=pk,
            courier__isnull=True, status='pending', order__status='paid',
        )
        if Delivery.objects.filter(courier=request.user, status='in_transit').exists():
            raise BusinessError('courier_busy', 'Сначала заверши текущую доставку.')
        profile, _ = CourierProfile.objects.get_or_create(user=request.user)
        if not CourierProfile.objects.filter(
            pk=profile.pk, is_available=True,
        ).update(is_available=False):
            raise BusinessError('courier_unavailable', 'Сначала отметь себя свободным.')
        updated = Delivery.objects.filter(
            pk=delivery.pk, courier__isnull=True, status='pending',
        ).update(courier=request.user, status='in_transit')
        if not updated:
            raise BusinessError('delivery_taken', 'Эту доставку уже принял другой курьер.')
        if not Order.objects.filter(pk=delivery.order_id, status='paid').update(status='shipping'):
            raise BusinessError('order_changed', 'Заказ уже изменился.')
        delivery.refresh_from_db()
        return Response(DeliverySerializer(
            delivery, context={'acting_courier_id': request.user.pk},
        ).data)


class DeliveryDeliverView(APIView):
    """Курьер отмечает: «Доставлено»."""

    permission_classes = [IsCourier]

    @swagger_auto_schema(
        operation_summary='Курьер: доставлено',
        responses={
            200: DeliverySerializer,
            400: business_error_response('order_changed'),
            404: 'Активная доставка для этого курьера не найдена.',
        },
    )
    @transaction.atomic
    def post(self, request, pk):
        delivery = get_object_or_404(
            Delivery.objects.select_for_update(), pk=pk,
            courier=request.user, status='in_transit',
        )
        delivery.status = 'delivered'
        delivery.delivered_at = timezone.now()
        delivery.save(update_fields=['status', 'delivered_at'])
        if not Order.objects.filter(
            pk=delivery.order_id, status='shipping',
        ).update(status='delivered'):
            raise BusinessError('order_changed', 'Заказ уже изменился.')
        CourierProfile.objects.filter(user=request.user).update(is_available=True)
        return Response(DeliverySerializer(delivery).data)


class CourierReviewListView(generics.ListAPIView):
    serializer_class = CourierReviewSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = CourierReview.objects.select_related(
            'user', 'delivery__courier', 'delivery__order',
        ).order_by('-id')
        courier = self.request.query_params.get('courier')
        if courier:
            try:
                queryset = queryset.filter(delivery__courier_id=int(courier))
            except ValueError:
                raise ValidationError({'courier': 'Укажи ID числом.'})
        return queryset
