from django.contrib import admin

from .models import Monitor, PingLog


@admin.register(Monitor)
class MonitorAdmin(admin.ModelAdmin):
    list_display = ('name', 'url', 'owner', 'schedule', 'last_status', 'consecutive_failures', 'is_active')
    list_filter = ('last_status', 'is_active', 'method')
    search_fields = ('name', 'url', 'owner__username')
    readonly_fields = ('last_status', 'consecutive_failures', 'last_checked_at', 'created_at')


@admin.register(PingLog)
class PingLogAdmin(admin.ModelAdmin):
    list_display = ('monitor', 'status_code', 'response_time_ms', 'created_at')
    list_filter = ('status_code',)
    search_fields = ('monitor__name', 'error_message')
    readonly_fields = ('monitor', 'status_code', 'response_time_ms', 'error_message', 'created_at')
