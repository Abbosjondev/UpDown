from django.conf import settings
from rest_framework import serializers

from .models import Monitor, PingLog
from .scheduling import parse_schedule
from .validators import UnsafeURLError, assert_safe_url


class MonitorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Monitor
        fields = (
            'id', 'name', 'url', 'method', 'body', 'headers', 'schedule', 'timeout', 'is_active',
            'last_status', 'consecutive_failures', 'last_checked_at', 'owner', 'created_at',
        )
        read_only_fields = ('owner', 'last_status', 'consecutive_failures', 'last_checked_at', 'created_at')

    def validate_timeout(self, value):
        if value < 1 or value > 60:
            raise serializers.ValidationError('Timeout 1 dan 60 soniyagacha bo\'lishi kerak.')
        return value

    @staticmethod
    def _normalize_url(value: str) -> str:
        return value.strip().rstrip('/').lower()

    def validate_url(self, value):
        try:
            assert_safe_url(value)
        except UnsafeURLError as exc:
            raise serializers.ValidationError(str(exc))
        return value

    def validate_schedule(self, value):
        try:
            parse_schedule(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc))
        return value.strip()

    def validate_headers(self, value):
        if not isinstance(value, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in value.items()
        ):
            raise serializers.ValidationError('Headers {"nom": "qiymat"} ko\'rinishidagi obyekt bo\'lishi kerak.')
        return value

    def validate_body(self, value):
        if not isinstance(value, (dict, list)):
            raise serializers.ValidationError('Body JSON obyekt yoki massiv bo\'lishi kerak.')
        return value

    def validate(self, attrs):
        method = attrs.get('method', getattr(self.instance, 'method', Monitor.HttpMethod.GET))
        body = attrs.get('body', getattr(self.instance, 'body', None))
        if method in (Monitor.HttpMethod.GET, Monitor.HttpMethod.HEAD) and body:
            raise serializers.ValidationError({'body': f'{method} so\'rovda body bo\'lishi mumkin emas.'})

        # Bir xil manzil + metod bilan ikkinchi monitor ochib bo'lmaydi (boshqa metod/jadval bilan - mumkin).
        url = attrs.get('url', getattr(self.instance, 'url', None))
        if url is not None:
            wanted = (self._normalize_url(url), method)
            others = Monitor.objects.filter(owner=self.context['request'].user)
            if self.instance is not None:
                others = others.exclude(pk=self.instance.pk)
            if any((self._normalize_url(u), m) == wanted for u, m in others.values_list('url', 'method')):
                raise serializers.ValidationError({'url': 'Bu manzil va so\'rov turi bilan monitor allaqachon mavjud.'})

        if self.instance is None:
            owner = self.context['request'].user
            if Monitor.objects.filter(owner=owner).count() >= settings.MAX_MONITORS_PER_USER:
                raise serializers.ValidationError(
                    f'Monitorlar soni limitga yetdi (maksimum {settings.MAX_MONITORS_PER_USER}).'
                )
        return attrs


class PingLogSerializer(serializers.ModelSerializer):
    # Muvaffaqiyat qoidasi tasks.py va stats bilan bir xil: HTTP status < 400.
    status = serializers.SerializerMethodField()

    class Meta:
        model = PingLog
        fields = ('id', 'status', 'status_code', 'response_time_ms', 'error_message', 'created_at')

    def get_status(self, obj) -> str:
        return 'UP' if obj.status_code is not None and obj.status_code < 400 else 'DOWN'
