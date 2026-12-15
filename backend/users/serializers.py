from django.conf import settings
from rest_framework import serializers


class TelegramOTPVerifySerializer(serializers.Serializer):
    code = serializers.CharField(required=True)

    def validate_code(self, value: str) -> str:
        value = value.strip()
        if not value.isdigit() or len(value) != settings.OTP_LENGTH:
            raise serializers.ValidationError(f'Kod {settings.OTP_LENGTH} ta raqamdan iborat bo\'lishi kerak.')
        return value
