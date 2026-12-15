from django.contrib import admin
from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse
from django.urls import include, path

from users.views import ThrottledTokenObtainPairView, ThrottledTokenRefreshView


def health(request):
    """Docker/proksi healthcheck: baza va kesh (Redis) ishlayaptimi."""
    try:
        connection.ensure_connection()
        cache.set('health', 1, 5)
    except Exception:
        return JsonResponse({'status': 'error'}, status=503)
    return JsonResponse({'status': 'ok'})


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/health/', health),
    path('api/v1/auth/token/', ThrottledTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/v1/auth/token/refresh/', ThrottledTokenRefreshView.as_view(), name='token_refresh'),
    path('api/v1/bot/', include('tgbot.urls')),
    path('api/v1/public/', include('checker.urls')),
    path('api/v1/', include('monitors.urls')),
    path('api/v1/', include('users.urls')),
]
