from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):

    list_display = ('username', 'first_name', 'phone_number', 'telegram_id', 'is_bot_active', 'is_staff')
    search_fields = ('username', 'first_name', 'phone_number', 'telegram_id')
    fieldsets = UserAdmin.fieldsets + (  # type: ignore
        ('Telegram', {'fields': ('telegram_id', 'phone_number', 'is_bot_active')}),
    )
