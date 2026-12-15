from django.urls import path

from .views import BoardView, CheckView

urlpatterns = [
    path('check/', CheckView.as_view(), name='public_check'),
    path('board/', BoardView.as_view(), name='public_board'),
]
