from django.contrib.auth import get_user_model
from django.db.models import Exists, OuterRef
from rest_framework import generics, permissions

from marketplace.models import Shop
from .models import Profile
from .serializers import (
    CurrentUserSerializer, RegisterSerializer, ProfileSerializer, UserAdminSerializer,
)


User = get_user_model()


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]


class CurrentUserView(generics.RetrieveAPIView):
    serializer_class = CurrentUserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return User.objects.annotate(
            has_shop=Exists(Shop.objects.filter(owner_id=OuterRef('pk'))),
        ).get(pk=self.request.user.pk)


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = ProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        profile, _ = Profile.objects.get_or_create(
            user=self.request.user,
        )
        return profile


class UserListView(generics.ListAPIView):
    queryset = User.objects.all().order_by('id')
    serializer_class = UserAdminSerializer
    permission_classes = [permissions.IsAdminUser]


class UserDetailView(generics.RetrieveUpdateAPIView):
    queryset = User.objects.all()
    serializer_class = UserAdminSerializer
    permission_classes = [permissions.IsAdminUser]
