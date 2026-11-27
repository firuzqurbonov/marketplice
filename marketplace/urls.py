from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    BrandViewSet, CategoryViewSet, ProductViewSet, ShopViewSet, StatsView,
)


router = DefaultRouter()

router.register('shops', ShopViewSet, basename='shop')
router.register('categories', CategoryViewSet, basename='category')
router.register('products', ProductViewSet, basename='product')
router.register('brands', BrandViewSet, basename='brand')

urlpatterns = router.urls + [
    path('stats/', StatsView.as_view()),
]
