from django.urls import path

from .views import (
    CourierDeliveryListView, CourierJoinView, CourierListView, CourierProfileView,
    CourierReviewListView, DeliveryAcceptView, DeliveryDeliverView,
)


urlpatterns = [
    path('', CourierListView.as_view()),
    path('join/', CourierJoinView.as_view()),
    path('profile/', CourierProfileView.as_view()),
    path('deliveries/', CourierDeliveryListView.as_view()),
    path('deliveries/<int:pk>/accept/', DeliveryAcceptView.as_view()),
    path('deliveries/<int:pk>/deliver/', DeliveryDeliverView.as_view()),
    path('reviews/', CourierReviewListView.as_view()),
]
