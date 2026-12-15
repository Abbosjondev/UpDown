from django.db import models


class PublicCheck(models.Model):
    """Landingdagi ommaviy tekshiruv natijasi (faqat domenning bosh sahifasi saqlanadi)."""

    host = models.CharField(max_length=253)
    up = models.BooleanField()
    status_code = models.SmallIntegerField(null=True, blank=True)
    response_time_ms = models.IntegerField(default=0)
    ip = models.GenericIPAddressField(null=True, blank=True)
    country = models.CharField(max_length=2, blank=True, default='')
    city = models.CharField(max_length=100, blank=True, default='')
    org = models.CharField(max_length=200, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['host', '-created_at'])]

    def __str__(self) -> str:
        return f'{self.host} -> {self.status_code}'
