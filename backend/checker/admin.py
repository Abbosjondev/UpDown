from django.contrib import admin

from .models import PublicCheck


@admin.register(PublicCheck)
class PublicCheckAdmin(admin.ModelAdmin):
    list_display = ('host', 'up', 'status_code', 'response_time_ms', 'ip', 'country', 'created_at')
    list_filter = ('up', 'country')
    search_fields = ('host', 'ip')
    readonly_fields = [f.name for f in PublicCheck._meta.fields]
