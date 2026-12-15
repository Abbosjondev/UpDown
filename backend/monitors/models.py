from django.conf import settings
from django.db import models


class Monitor(models.Model):

    class HttpMethod(models.TextChoices):
        GET = 'GET', 'GET'
        POST = 'POST', 'POST'
        PUT = 'PUT', 'PUT'
        PATCH = 'PATCH', 'PATCH'
        DELETE = 'DELETE', 'DELETE'
        HEAD = 'HEAD', 'HEAD'

    class MonitorStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        UP = 'UP', 'Up'
        DOWN = 'DOWN', 'Down'

    name = models.CharField(max_length=50)
    url = models.URLField()
    method = models.CharField(max_length=10, choices=HttpMethod.choices, default=HttpMethod.GET)
    body = models.JSONField(default=dict, blank=True)
    headers = models.JSONField(default=dict, blank=True)
    schedule = models.CharField(max_length=50)
    last_status = models.CharField(max_length=20, choices=MonitorStatus.choices, default=MonitorStatus.PENDING)
    consecutive_failures = models.PositiveSmallIntegerField(default=0)
    last_checked_at = models.DateTimeField(null=True, blank=True)
    timeout = models.IntegerField(default=3)
    is_active = models.BooleanField(default=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='monitors')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.name


class PingLog(models.Model):
    monitor = models.ForeignKey(Monitor, on_delete=models.CASCADE, related_name='logs', db_index=True)
    status_code = models.SmallIntegerField(null=True, blank=True, db_index=True)
    response_time_ms = models.IntegerField(null=True, blank=True)
    error_message = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['monitor', '-created_at']),
        ]

    def __str__(self) -> str:
        return f'{self.monitor.name} -> {self.status_code}'
