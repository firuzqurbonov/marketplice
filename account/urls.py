from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView

from .views import CurrentUserView, RegisterView, ProfileView, UserListView, UserDetailView


urlpatterns = [
    path('register/', RegisterView.as_view()),
    path('login/', TokenObtainPairView.as_view()),
    path('me/', CurrentUserView.as_view()),
    path('profile/', ProfileView.as_view()),
    path('users/', UserListView.as_view()),
    path('users/<int:pk>/', UserDetailView.as_view()),
]
