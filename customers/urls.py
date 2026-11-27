from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    CartItemViewSet, CartView, CheckoutView, CourierReviewViewSet,
    FavoriteViewSet, OrderDetailView, OrderListView, OrderReceiveView,
    ReviewViewSet, WalletHistoryView, WalletTopUpView, WalletView,
)


router = DefaultRouter()
router.register('cart/items', CartItemViewSet, basename='customer-cart-item')
router.register('favorites', FavoriteViewSet, basename='customer-favorite')
router.register('reviews', ReviewViewSet, basename='customer-review')
router.register('courier-reviews', CourierReviewViewSet, basename='customer-courier-review')

urlpatterns = [
    path('wallet/', WalletView.as_view()),
    path('wallet/top-up/', WalletTopUpView.as_view()),
    path('wallet/history/', WalletHistoryView.as_view()),
    path('cart/', CartView.as_view()),
    path('checkout/', CheckoutView.as_view()),
    path('orders/', OrderListView.as_view()),
    path('orders/<int:pk>/', OrderDetailView.as_view()),
    path('orders/<int:pk>/receive/', OrderReceiveView.as_view()),
] + router.urls
