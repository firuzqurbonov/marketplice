from drf_yasg import openapi
from rest_framework import serializers
from rest_framework.exceptions import ValidationError


class BusinessError(ValidationError):
    def __init__(self, code, detail):
        super().__init__({'code': code, 'detail': detail})


class BusinessErrorSerializer(serializers.Serializer):
    code = serializers.CharField()
    detail = serializers.CharField()


def business_error_response(description):
    return openapi.Response(description, BusinessErrorSerializer)
