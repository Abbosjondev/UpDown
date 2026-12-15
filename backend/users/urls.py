from django.urls import path

from users.views import TelegramOTPLoginView

urlpatterns = [
    path('auth/telegram-otp/', TelegramOTPLoginView.as_view(), name='telegram_otp_login'),
]
