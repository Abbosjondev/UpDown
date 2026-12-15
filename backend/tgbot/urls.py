from django.urls import path

from tgbot.views import telegram_webhook

urlpatterns = [
    path('webhook/', telegram_webhook)
]
